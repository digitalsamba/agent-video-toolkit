"""No network or rental. Disconnect one local client during the middle edit."""
import base64
from contextlib import nullcontext
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import threading
import os
import unittest
from unittest.mock import Mock, patch

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "examples/blender-studio"), str(ROOT / "lib/blender")]
import warm_kitchen as warm
import market_worker
from market_worker import warm_evidence


def fake_channel(reference, *, restart=False):
    channel = Mock()
    channel.key = "job"
    channel.end = 600
    channel.db.clock.return_value = 10
    channel.watchdog.poll.return_value = None
    channel.store._attempt_key.side_effect = lambda token: token
    channel._target.side_effect = lambda key: dict(Key=key)
    channel._sign.side_effect = lambda action, key, **params: key
    channel.requests = []
    items = {}

    def send(key, message):
        if "request" in message:
            i = len(channel.requests)
            assert message["warm_probe"] and message["request"] == warm.request(i)
            channel.requests.append(message["token"])
            data = (reference / f"{i}.png").read_bytes()
            info = dict(pid=42)
            result = dict(pid=42, engine="CYCLES", resolution=[1280, 720, 100], samples=12,
                          camera="T6_sip", render_s=0.1, gpu_contexts=["blender"])
            session = "b" * 32 if restart and i == 2 else "a" * 32
            report = warm_evidence(info, result, session, i + 1)
            report.update(monitor="complete", observation="sampled", peak_sm=45)
            items[message["reply"]] = dict(frame=443, sha=hashlib.sha256(data).hexdigest(),
                                           size=len(data), warm=report)
        else:
            assert message["token"] == channel.requests[-1]
            items[message["output"]] = (reference / f"{len(channel.requests)-1}.png").read_bytes()

    channel._write.side_effect = send
    channel._read.side_effect = items.get
    channel.client.get_object.side_effect = lambda Key: {"Body": io.BytesIO(items[Key])}
    return channel


class Warm(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for i, value in enumerate([20, 40, 60, 80, 20]):
            Image.new("RGB", (1280, 720), (value, 30, 50)).save(self.folder / f"{i}.png")
        self.expected = [warm.sha(self.folder / f"{i}.png") for i in range(5)]

    def test_reconnect_without_resubmit(self):
        channel = fake_channel(self.folder)
        result = warm.run(channel, self.folder, self.folder / "result", self.expected)
        self.assertEqual(len(set(channel.requests)), 5)
        self.assertEqual(len(channel.requests), 5)
        self.assertEqual([r["reconnected"] for r in result], [False, False, True, False, False])
        self.assertEqual(channel.store.revoke.call_count, 20)
        self.assertEqual([warm.request(i)["edits"].get("T6_sip.lens") for i in range(5)],
                         [None, 35, 43, 65, None])

    def test_restarted_worker_cannot_supply_edit(self):
        channel = fake_channel(self.folder, restart=True)
        with self.assertRaisesRegex(ValueError, "restarted"):
            warm.run(channel, self.folder, self.folder / "result", self.expected)
        self.assertEqual(channel._sign.call_count, 5)
        self.assertEqual(channel.store.revoke.call_count, 12)

    def test_stop_if_guard_exits_or_references_change(self):
        channel = fake_channel(self.folder)
        with self.assertRaisesRegex(ValueError, "changed"):
            warm.run(channel, self.folder, self.folder / "result", [])
        channel.watchdog.poll.return_value = 1
        with self.assertRaises(TimeoutError):
            warm.run(channel, self.folder, self.folder / "result", self.expected)
        channel._write.assert_not_called()

    def test_client_timeout_and_guard_deadline(self):
        event = threading.Event()
        client = Mock()
        client.stdout.readline.side_effect = lambda _: event.wait(1)
        try:
            with self.assertRaises(TimeoutError):
                warm.handshake(client, 0.01)
        finally:
            event.set()
        channel = fake_channel(self.folder)
        channel.db.clock.side_effect = [10, 191]
        with self.assertRaises(TimeoutError):
            warm.exchange(channel, 0, None, self.folder)
        channel._write.assert_not_called()
        self.assertEqual(channel.store.revoke.call_count, 4)

    def test_corrupt_png_and_cleanup_error(self):
        channel = fake_channel(self.folder)
        channel.client.get_object.side_effect = lambda **kw: {"Body": io.BytesIO(b"wrong")}
        with self.assertRaisesRegex(ValueError, "Bad image transfer"):
            warm.exchange(channel, 0, None, self.folder)
        self.assertEqual(channel.store.revoke.call_count, 4)
        channel = fake_channel(self.folder)
        channel.store.revoke.side_effect = [None, None, OSError(), None]
        channel.watchdog.poll.return_value = 1
        with self.assertRaises(OSError):
            warm.exchange(channel, 0, None, self.folder)
        self.assertEqual(channel.store.revoke.call_count, 4)

    def test_worker_loop_keeps_one_session_across_edits(self):
        source = b"fixture"
        info = dict(device="CUDA configured: NVIDIA GeForce RTX 4090", pid=42,
                    build="test", blender="5.3.0")
        spec = dict(blend="scene.blend", version="5.3.0", build="test",
                    files={"scene.blend": dict(url="asset", sha=hashlib.sha256(source).hexdigest())})
        reads = [io.BytesIO(json.dumps(spec).encode()), io.BytesIO(source)]
        responses = [info]
        for i in range(5):
            token = f"op{i}"
            task = dict(request=warm.request(i), warm_probe=True, token=token, reply="reply")
            reads.extend(io.BytesIO(json.dumps(item).encode()) for item in
                         (task, dict(token=token, output="output")))
            responses.append(dict(pid=42, engine="CYCLES", resolution=[1280,720,100], samples=12,
                                  camera="T6_sip", render_s=1, gpu_contexts=["blender"],
                                  image=base64.b64encode(b"fixture").decode()))
        reads.append(RuntimeError("end of drill"))
        proc = Mock()
        proc.stdout = iter(b"STUDIO " + json.dumps(row).encode() + b"\n" for row in responses)
        with (patch.dict(os.environ, CR_TASK="task", CR_INPUTS="inputs", CR_SECONDS="180"),
              patch.object(market_worker.urllib.request, "urlopen", side_effect=reads),
              patch.object(market_worker.subprocess, "Popen", return_value=nullcontext(proc)) as start,
              patch.object(market_worker, "warm_monitor", side_effect=lambda *args: nullcontext(
                  dict(monitor="complete", observation="sampled", peak_sm=39))),
              patch.object(market_worker, "upload") as send,
              self.assertRaisesRegex(RuntimeError, "end of drill")):
            market_worker.run()
        start.assert_called_once()
        self.assertEqual(proc.stdin.write.call_count, 5)
        rows = [json.loads(c.args[1])["warm"] for c in send.call_args_list if c.args[0] == "reply"]
        self.assertEqual([r["ordinal"] for r in rows], [1, 2, 3, 4, 5])
        self.assertEqual(len({r["session"] for r in rows}), 1)
        self.assertEqual([r["peak_sm"] for r in rows], [39] * 5)

    def test_compute_samples_are_process_specific(self):
        rows = "# gpu pid type sm mem command\n0 55 C 90 2 blender\n0 42 C 80 4 other\n0 42 C - 0 blender"
        self.assertEqual(market_worker.compute_sample(rows, 42), ("no_percentage", None))
        self.assertEqual(market_worker.compute_sample(rows, 88), ("pid_mismatch", None))
        self.assertEqual(market_worker.compute_sample("", 42), ("no_blender", None))
        self.assertEqual(market_worker.compute_sample(rows + "\n0 42 C 0 1 blender", 42), ("sampled", 0))
        self.assertEqual(market_worker.compute_sample(rows + "\n0 42 C 26 1 blender\n0 42 C 140 1 blender", 42), ("sampled", 26))
        with patch.object(market_worker.subprocess, "Popen", side_effect=FileNotFoundError):
            with market_worker.warm_monitor(42, {}) as evidence:
                pass
            self.assertEqual(evidence, dict(monitor="unavailable", observation="unavailable", peak_sm=None))

    def test_monitor_does_not_hold_up_fast_edits(self):
        monitor = Mock()
        monitor.communicate.side_effect = [market_worker.subprocess.TimeoutExpired("probe", 0.25),
                                           ("0 42 C 19 1 blender", None)]
        with patch.object(market_worker.subprocess, "Popen", return_value=monitor):
            with market_worker.warm_monitor(42, {}) as evidence:
                pass
        monitor.kill.assert_called_once()
        self.assertEqual(evidence, dict(monitor="partial", observation="sampled", peak_sm=19))

    def test_stalled_monitor_cannot_mask_render_failure(self):
        monitor = Mock()
        monitor.communicate.side_effect = market_worker.subprocess.TimeoutExpired("probe", 2)
        with patch.object(market_worker.subprocess, "Popen", return_value=monitor):
            with market_worker.warm_monitor(42, {}) as evidence:
                pass
            self.assertEqual(evidence["monitor"], "unavailable")
            with self.assertRaisesRegex(ValueError, "draw failed"):
                with market_worker.warm_monitor(42, {}):
                    raise ValueError("draw failed")

    def test_bad_evidence(self):
        with self.assertRaises(ValueError):
            warm_evidence(dict(pid=10), dict(pid=11, engine="CYCLES", camera=warm.CAMERA,
                                              resolution=[1280, 720, 100], samples=12, render_s=1), "a" * 32, 1)
        report = dict(session="a" * 32, pid=42, ordinal=1, context=True, render_s=1, camera="T6_sip",
                      monitor="complete", observation="sampled", peak_sm=10)
        for field in (dict(ordinal=2), dict(render_s=float("nan")), dict(camera="other"), dict(pid=False),
                      dict(peak_sm=101), dict(monitor="unavailable"), dict(observation="pid_mismatch")):
            with self.assertRaises(ValueError):
                warm.validate(dict(size=80, sha="a" * 64, frame=443, warm={**report, **field}), 0, None)
