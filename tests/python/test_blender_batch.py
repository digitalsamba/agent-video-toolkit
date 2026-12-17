"""Small offline compiler and worker proof, no cloud key required."""
from contextlib import contextmanager
import json
from pathlib import Path
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch, Mock

from test_blender_job import fixture, RenderJob
from blender_batch import worker_session, request, prepare, SecureRental
from blender_session import Local
import blender_render
from PIL import Image


def config():
    args = fixture()
    return dict(project="offline", execution=args["execution"], toolkit_revision="test",
                image_sha256="b"*64, independence="independent")


def tiny_spec():
    return dict(fps=24, resolution="96x64", engine="cycles", samples=80,
                cast=[dict(id="dev")], shots=[dict(id="wide", dur=0.125, type="wide"),
                                              dict(id="face", dur=0.125, type="closeup")])


@unittest.skipUnless(blender_render.installed_blender(), "Blender required")
class LocalReferenceTests(unittest.TestCase):
    def test_prepare_and_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp)/"spec.json"
            src.write_text(json.dumps({**tiny_spec(), "transparent": True}))
            root = Path(tmp)/"job"
            job = prepare(src, root, config())
            self.assertTrue((root/"still_points.json").is_file())
            self.assertFalse((root/"silent.mp4").exists())
            with worker_session(job, root, root, Local(), time.monotonic()+120, reference=True) as worker:
                with self.assertRaisesRegex(ValueError, "CPU"):
                    worker.render(request(job, 1))
                for n, camera in [(5, "face"), (1, "wide"), (5, "face")]:
                    msg = request(job, n, local_reference=True)
                    data = worker.render(msg)
                    self.assertEqual((data["camera"], data["samples"], data["denoise"]), (camera, 80, True))
                    with Image.open(data["path"]) as img:
                        self.assertEqual((img.mode, img.size), ("RGBA", (96, 64)))
                        img.load()
                for key, value in (("seed", 7), ("expected_camera", "wide"), ("build", "bad")):
                    with self.assertRaises(ValueError):
                        worker.render({**msg, key:value})
                msg["settings"]["motion_blur"] = not msg["settings"]["motion_blur"]
                with self.assertRaises(ValueError):
                    worker.render(msg)


class RentalTests(unittest.TestCase):
    def test_lifecycle(self):
        args = fixture()
        args["execution"]["gpu"] = "4090"
        job = RenderJob.resolve(**args, frames=[1])
        options = SimpleNamespace(gpu="4090", image="example@sha256:"+"b"*64,
                                  **{k:args["execution"][k] for k in (
                                      "max_seconds","max_hourly_usd","budget_usd","project_budget_usd")},
                                  provision_timeout=120)
        events = []

        @contextmanager
        def lease(*args):
            events.append("allocate")
            try:
                yield Mock()
            finally:
                events.append("delete")

        with patch("blender_pod.lease", lease), patch("blender_batch.Worker") as worker:
            proc = worker.return_value
            proc.start.return_value = dict(blender="5.3.0", build="02f0899d78e3", device="OPTIX configured: 4090")
            rental = SecureRental(options, Path("."), Path("."))
            with rental.open(job) as handle:
                handle.render(request(job, 1))
            self.assertEqual(events, ["allocate","delete"])
            proc.render.assert_called_once()
            proc.close.assert_called_once()
            proc.start.return_value["device"] = "CPU"
            with self.assertRaises(ValueError), rental.open(job):
                pass
            proc.start.side_effect = TimeoutError
            with self.assertRaises(TimeoutError), rental.open(job):
                pass
            self.assertEqual(events, ["allocate","delete"]*3)
            options.max_seconds += 1
            with self.assertRaises(ValueError), rental.open(job):
                pass
            self.assertEqual(len(events), 6)
