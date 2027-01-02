"""Synthetic public animation transcripts. No Blender install, network, GPU or provider required."""

import base64
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "examples/blender-studio"))
import eevee_kitchen as kitchen


class TexturedAnimation(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.enterContext(patch.object(kitchen, "FRAMES", [440, 441, 442]))
        self.challenge = "a" * 32
        self.meta = dict(renderer="Metal API", vendor="Apple M4", backend="METAL", challenge=self.challenge,
                         version="5.3.0", build="02f0899d78e3", engine="BLENDER_EEVEE", samples=16,
                         textures=2, lights=8)
        self.images = []
        for n in kitchen.FRAMES:
            image = Image.new("RGB", (960, 540), (40, 40, 40))
            image.putpixel((n, 100), (155, 40, 40))
            stream = io.BytesIO()
            image.save(stream, format="PNG")
            self.images.append(dict(frame=n, png=base64.b64encode(stream.getvalue()).decode(),
                                    sha256=hashlib.sha256(stream.getvalue()).hexdigest()))
        self.refs = []
        result = self.verify("local")
        self.assertFalse(result["graphics_verified"])
        self.refs.append((self.root / "local", result["fingerprint"]))
        self.meta.update(renderer="NVIDIA GeForce RTX 4090", vendor="NVIDIA Corporation", backend="VULKAN")

    def verify(self, name="remote"):
        records = [("READY", dict(device="eevee", blender="5.3.0")), ("CARD", dict(name=self.meta["renderer"]))]
        records += [("FRAME", dict(frame=n, s=.25)) for n in kitchen.FRAMES]
        records += [("END", {}), ("KITCHEN", self.meta)]
        records += [("IMAGE", image) for image in self.images]
        log = self.root / "transcript"
        log.write_text("".join(f"CLOUD-{key} {json.dumps(item)}\n" for key, item in records))
        return kitchen.verify(log, self.challenge, self.root / name, self.refs)

    def test_require_every_reference(self):
        first = self.verify()
        self.assertTrue(first["graphics_verified"])
        self.assertEqual(first["valid_draws"], 3)
        self.refs.append((self.root / "remote", first["fingerprint"]))
        self.assertEqual(len(self.verify("second")["comparisons"]), 2)
        (self.root / "remote/000441.png").write_bytes(b"damage")
        with self.assertRaisesRegex(ValueError, "Reference changed"):
            self.verify("damaged")

    def test_tiny_pose_swap_fails_even_within_pixel_limits(self):
        a, b = self.images[:2]
        self.images[:2] = [dict(b, frame=440), dict(a, frame=441)]
        with self.assertRaisesRegex(ValueError, r"wrong_pose.*440, 441"):
            self.verify()
        self.assertFalse((self.root / "remote").exists())

    def test_wrong_device_missing_lighting_and_stale_challenge(self):
        for key, value in [("renderer", "llvmpipe"), ("lights", 0), ("textures", 0), ("challenge", "f" * 32)]:
            with self.subTest(key=key), patch.dict(self.meta, {key: value}), self.assertRaises(ValueError):
                self.verify()
        with patch.dict(self.images[0], {"sha256": "0"*64}), self.assertRaisesRegex(ValueError, "digest"):
            self.verify()
        self.images.pop()
        with self.assertRaisesRegex(ValueError, "complete animation"):
            self.verify()

    def test_worker_command(self):
        cmd = kitchen.command("scene.blend", self.challenge)
        self.assertLess(cmd.index("--disable-autoexec"), cmd.index("scene.blend"))
        self.assertTrue(all(len(arg) <= 900 for arg in cmd))
        with self.assertRaises(ValueError):
            kitchen.command("scene.blend", "invalid")
