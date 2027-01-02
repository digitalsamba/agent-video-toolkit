"""Public diagnostic transcript checks. No cloud API or graphics driver required."""
import base64
import hashlib
import json
from pathlib import Path
import sys
import subprocess
import io
from PIL import Image
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import unreal_benchmark as benchmark


class Graphics(unittest.TestCase):
    def setUp(self):
        self.log = Path(self.enterContext(tempfile.TemporaryDirectory())) / "probe.log"
        raw = (Path(__file__).resolve().parents[2] / "examples/unreal-studio/vulkan-4090.png").read_bytes()
        gpu = "NVIDIA GeForce RTX 4090"
        draw = dict(device=gpu, backend="Vulkan", hardware=True, translated=False,
                    png=base64.b64encode(raw).decode(), sha256=hashlib.sha256(raw).hexdigest())
        self.rows = [
            dict(phase="boot"), dict(smi=f"{gpu}, 595.112.07, 24564 MiB"),
            dict(vulkaninfo=0, devices=[gpu]),
            dict(adapter=gpu, vendor=0x10DE, kind="DiscreteGPU", backend="Vulkan"),
            dict(draw=0, **draw), dict(draw=1, **draw), dict(phase="finished"),
        ]

    def check(self, rows):
        self.log.write_text("Other output\n" + "".join("U8 " + json.dumps(row) + "\n" for row in rows))
        return benchmark.graphics_report(self.log)

    def test_pair_is_only_graphics_evidence(self):
        result = self.check(self.rows)
        self.assertTrue(result["graphics_verified"])
        self.assertEqual(result["valid_draws"], 2)
        self.assertTrue(result["reference_png_identical"])
        self.assertEqual(result["reference_max_channel_delta"], 0)
        self.assertFalse(result["unreal_verified"])

    def test_repeatable_draws_must_also_match_secure_pixels(self):
        for green in (128, 129):
            buf = io.BytesIO()
            with Image.open(io.BytesIO(base64.b64decode(self.rows[4]["png"]))) as image:
                image.putpixel((64, 64), (255, green, 0, 255))
                image.save(buf, format="PNG")
            raw = buf.getvalue()
            for draw in self.rows[4:6]:
                draw.update(png=base64.b64encode(raw).decode(), sha256=hashlib.sha256(raw).hexdigest())
            result = self.check(self.rows)
            self.assertFalse(result["reference_png_identical"])
            self.assertEqual(result["reference_max_channel_delta"], green - 127)
            self.assertEqual(result["graphics_verified"], green == 128)

    def test_compute_without_vulkan(self):
        result = self.check(self.rows[:2] + [dict(vulkaninfo=1), dict(failure="vulkaninfo"), self.rows[-1]])
        self.assertTrue(result["compute_visible"])
        self.assertFalse(result["graphics_verified"])
        self.assertIn("vulkaninfo", result["reason"])

    def test_vast_driver_present_but_loader_missing_xext(self):
        self.rows[2].update(devices=["llvmpipe"], icds=["nvidia_icd.json"],
                            errors=["ERROR: libXext.so.6: cannot open shared object file"])
        self.rows[3].update(backend="OpenGL", kind="Unknown")
        result = self.check(self.rows)
        self.assertTrue(result["compute_visible"])
        self.assertFalse(result["graphics_verified"])
        self.assertIn("libxext6", result["reason"])
        self.rows[2].update(errors=[])
        self.rows.insert(2, dict(xext=True, egl=True, nvidia_glx=False))
        self.assertIn("NVIDIA GLX", self.check(self.rows)["reason"])
        self.rows.insert(3, dict(native_libraries=[], nvidia_manifest=False))
        self.assertIn("EGL and GLX", self.check(self.rows)["reason"])

    def test_require_matching_native_draws(self):
        for index, changes in [(1, dict(smi="other")), (2, dict(devices=["llvmpipe"])),
                               (3, dict(kind="CPU")), (3, dict(vendor=65541)), (4, dict(hardware=False)),
                               (5, dict(draw=0)), (5, dict(translated=True)), (5, dict(device="other"))]:
            rows = self.rows.copy()
            rows[index] = dict(rows[index], **changes)
            result = self.check(rows)
            self.assertFalse(result["graphics_verified"])
            self.assertTrue(result["reason"])
        self.assertFalse(self.check(self.rows[:5] + self.rows[-1:])["graphics_verified"])

    def test_mixed_or_damaged_records(self):
        for rows in [self.rows * 2, self.rows[:-1], self.rows[1:]]:
            with self.assertRaises(ValueError):
                self.check(rows)
        self.rows[5]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "digest"):
            self.check(self.rows)

    def test_truncated_image_with_matching_digest(self):
        raw = base64.b64decode(self.rows[4]["png"])[:-12]
        for draw in self.rows[4:6]:
            draw.update(png=base64.b64encode(raw).decode(), sha256=hashlib.sha256(raw).hexdigest())
        with self.assertRaisesRegex(ValueError, "complete"):
            self.check(self.rows)

    def test_setup_errors_and_adjacent_cpu(self):
        for step in ("index", "loader", "wgpu", "import"):
            result = self.check(self.rows[:2] + [dict(failure=step), self.rows[-1]])
            self.assertIn(step, result["reason"])
        cpu = [dict(adapter="llvmpipe", backend="Vulkan", kind="CPU"), dict(failure="draw")]
        self.assertTrue(self.check(self.rows[:-1] + cpu + self.rows[-1:])["graphics_verified"])
        self.assertFalse(self.check(self.rows[:-1] + cpu[1:] + self.rows[-1:])["graphics_verified"])

    def test_differing_valid_images_and_cli(self):
        command = [sys.executable, benchmark.__file__, "graphics-report", str(self.log)]
        self.check(self.rows)
        self.assertEqual(subprocess.run(command, capture_output=True).returncode, 0)
        buf = io.BytesIO()
        with Image.open(io.BytesIO(base64.b64decode(self.rows[5]["png"]))) as image:
            image.putpixel((0, 0), (1, 0, 64, 255))
            image.save(buf, format="PNG", compress_level=0)
        raw = buf.getvalue()
        self.rows[5].update(sha256=hashlib.sha256(raw).hexdigest(), png=base64.b64encode(raw).decode())
        self.assertIn("different", self.check(self.rows)["reason"])
        self.assertEqual(subprocess.run(command, capture_output=True).returncode, 1)


class PublicPlan(unittest.TestCase):
    def test_vast_payload_is_fixed_and_public(self):
        import zlib
        path = Path(__file__).resolve().parents[2] / "examples/unreal-studio/vast_probe.py"
        plan = json.loads(subprocess.check_output([sys.executable, str(path)]))
        request = plan["public_probe"]
        self.assertFalse(plan["provisioning_enabled"])
        self.assertFalse(plan["graphics_verified"])
        self.assertFalse(plan["unreal_verified"])
        self.assertIn("graphics", request["env"])
        self.assertRegex(request["image"], r"^docker.io/library/python@sha256:[a-f0-9]{64}$")
        self.assertEqual(request["args"][:6], ["timeout", "-k", "5", "240", "python", "-c"])
        source = zlib.decompress(base64.b64decode("".join(request["args"][7:]), validate=True))
        compile(source, "<vast-public-probe>", "exec")
        self.assertIn(b'"libxext6"', source)
        self.assertIn(b'lib("libGLX_nvidia.so.0")', source)
        self.assertIn(b"for n in range(2)", source)
        self.assertIn(b"def draw(adapter):", source)
        self.assertNotIn(b"VAST_API_KEY", source)
        self.assertNotIn(b"UnrealEditor", source)
        encoded = json.dumps(request, sort_keys=True, separators=(",", ":")).encode()
        self.assertEqual(hashlib.sha256(encoded).hexdigest(), plan["sha256"])
