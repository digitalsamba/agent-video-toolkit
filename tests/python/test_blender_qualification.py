"""Public Cycles reference checks and EEVEE hardware controls. No cloud calls."""

import base64
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "examples/blender-studio"), str(ROOT / "tools")]
import eevee_probe
import blender_frame_check
import test_blender_vast
from blender_job import RenderJob


class Qualification(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_reference_is_bound_to_frames_and_scene(self):
        t = test_blender_vast.Trial()
        self.addCleanup(t.doCleanups)
        t.setUp()
        t.sequence([1, 2, 3, 4])
        job = RenderJob(t.job.read_text())
        for n in range(1, 6):
            (self.root / f"{n:06}.png").write_bytes(t.case.storage.png)
        fingerprint = blender_frame_check.fingerprint(job, self.root)
        t.attempt(15, t.attempt(15)["approval"])
        journal = t.run / "state.sqlite"
        result = blender_frame_check.check(job, self.root, fingerprint, journal)
        self.assertEqual(result["verified"], [1, 2, 3, 4])
        self.assertEqual(result["worst_tile"], 0)
        self.assertFalse(result["live_qualified"])
        for doc in (dict(t.doc, frames=[2, 3, 4, 5]), dict(t.doc, picture=dict(t.doc["picture"], samples=99))):
            self.assertNotEqual(fingerprint, blender_frame_check.fingerprint(RenderJob(json.dumps(doc)), self.root))
        Image.new("RGB", (64, 32), "white").save(self.root / "000002.png")
        with self.assertRaisesRegex(ValueError, "changed"):
            blender_frame_check.check(job, self.root, fingerprint, journal)
        with self.assertRaisesRegex(ValueError, "Frame 2"):
            blender_frame_check.check(job, self.root, blender_frame_check.fingerprint(job, self.root), journal)

    def transcript(self, renderer="NVIDIA GeForce RTX 4090", backend="OPENGL"):
        images = []
        for x in (40, 88):
            image = Image.new("RGB", (128, 128))
            ImageDraw.Draw(image).rectangle((x - 16, 48, x + 15, 79), fill="red")
            buf = io.BytesIO()
            image.save(buf, format="PNG")
            images.append(dict(png=base64.b64encode(buf.getvalue()).decode(),
                               sha256=hashlib.sha256(buf.getvalue()).hexdigest()))
        return [("READY", dict(device="eevee", blender="5.3.0")), ("CARD", dict(name=renderer)),
                ("FRAME", dict(frame=1)), ("FRAME", dict(frame=2)), ("END", {}),
                ("PROBE", dict(engine="BLENDER_EEVEE", version="5.3.0", build="02f0899d78e3",
                               images=images, renderer=renderer, vendor="NVIDIA Corporation", backend=backend))]

    def verify(self, records):
        path = self.root / "probe.log"
        path.write_text("".join(f"CLOUD-{key} {json.dumps(value)}\n" for key, value in records))
        return eevee_probe.verify(path)

    def test_require_two_correct_eevee_draws_and_hardware(self):
        self.assertTrue(all(len(arg) <= 900 for arg in eevee_probe.command("a" * 32)))
        self.assertTrue(self.verify(self.transcript())["graphics_verified"])
        for name in ("llvmpipe", "Metal API", "NVIDIA GeForce RTX 4090 software"):
            self.assertFalse(self.verify(self.transcript(name))["graphics_verified"])
        self.assertFalse(self.verify(self.transcript(backend="METAL"))["graphics_verified"])
        stale = self.transcript()
        stale[-1][1]["challenge"] = "a" * 32
        with self.assertRaisesRegex(ValueError, "challenge"):
            self.verify(stale)
        self.assertTrue(eevee_probe.verify(self.root / "probe.log", "a" * 32)["graphics_verified"])
        with self.assertRaises(ValueError):
            eevee_probe.command("unexpected")
        records = self.transcript()
        with self.assertRaises(ValueError):
            self.verify(records + records)
        with self.assertRaises(ValueError):
            self.verify(records[:-1])
        images = records[-1][1]["images"]
        images[1] = images[0].copy()
        with self.assertRaisesRegex(ValueError, "pixels"):
            self.verify(records)
        images[1]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "digest"):
            self.verify(records)
