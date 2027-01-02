import json
import shutil
from pathlib import Path
from unittest.mock import patch
import tempfile
import unittest
import sys

import numpy as np
from PIL import Image
from PIL.PngImagePlugin import PngInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import gpu_s1 as s1
import gpu_canary as trial
import blender_film_check as film_check


class Film(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.frames = self.root / "frames"
        self.frames.mkdir()
        metadata = PngInfo()
        metadata.add(b"sRGB", bytes([0]))
        for i in range(1, 7):
            Image.new("RGB", (16, 16), (i * 32, 0, 0)).save(self.frames / f"{i:06}.png", dpi=(72, 72), pnginfo=metadata)

    def test_interruption_does_not_change_originals(self):
        before = s1.freeze(self.frames, 6)
        for count, expected in ((1, [1, 2]), (3, [5, 6])):
            self.assertEqual(s1.replay(self.frames, 6, [16, 16], count), expected)
            self.assertEqual(before, s1.freeze(self.frames, 6))
        (self.frames / "007.png").touch()
        with self.assertRaises(ValueError):
            s1.freeze(self.frames, 6)

    def test_bad_pixels_and_sound(self):
        black = Image.new("RGB", (16, 16))
        with self.assertRaises(ValueError):
            s1.compare(black, Image.new("RGB", black.size, "white"), 1)
        signal = np.random.default_rng(42).normal(size=8000)
        self.assertAlmostEqual(s1.correlation(signal, signal), 1)
        for bad in (np.zeros_like(signal), np.roll(signal, 333), -signal):
            with self.assertRaises(ValueError):
                s1.correlation(signal, bad)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required")
    def test_silent_film_against_frozen_reference(self):
        from cloud_render import film
        reference = self.root / "control"
        shutil.copytree(self.frames, reference)
        digest = s1.freeze(reference, 6)
        movie = self.root / "test.mp4"
        film(self.frames, dict(first=1, last=6, fps=30), movie)

        def verify():
            return film_check.check(reference, digest, self.frames, movie, count=6, size=[16, 16], fps=30)

        self.assertEqual(verify()["png_worst_mae"], 0)
        shutil.copyfile(self.frames / "000001.png", self.frames / "000002.png")
        with self.assertRaisesRegex(ValueError, "Frame 2"):
            verify()
        shutil.copyfile(self.frames / "000001.png", reference / "000002.png")
        with self.assertRaisesRegex(ValueError, "Reference changed"):
            verify()


class Deadline(unittest.TestCase):
    def test_loss_before_boot(self):
        with tempfile.TemporaryDirectory() as d:
            journal = Path(d) / "trial.db"
            result = trial.loss_drill(journal)
            self.assertEqual(result["status"], "simulated_settled")
            self.assertFalse(result["live_enabled"])
            with self.assertRaises(FileExistsError):
                trial.loss_drill(journal)

    def test_broken_provider_promises(self):
        for fault in (dict(boot_deadline=901), dict(disk_delay=None), dict(disk_delay=60),
                      dict(bill=None), dict(bill=100001)):
            with self.subTest(fault=fault), tempfile.TemporaryDirectory() as d, self.assertRaises(ValueError):
                trial.loss_drill(Path(d) / "trial.db", **fault)

    def test_expiry_alone_never_settles(self):
        for changes in (dict(stopped_s=None), dict(stopped_s=901), dict(storage_deleted_s=None),
                        dict(storage_deleted_s=961), dict(final_bill_micros=None),
                        dict(final_bill_micros=-1), dict(final_bill_micros=100001),
                        dict(compute_deleted_s=961)):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                evidence = dict(stopped_s=900, compute_deleted_s=905, storage_deleted_s=940, final_bill_micros=85000)
                trial.check_loss(evidence | changes)


class Regressions(unittest.TestCase):
    def test_duplicated_timestamp_despite_matching_stream_average(self):
        video = dict(codec_type="video", width=1920, height=1080, avg_frame_rate="24/1",
                     sample_aspect_ratio="1:1", color_range="tv", color_primaries="bt709",
                     color_space="bt709", color_transfer="bt709", codec_name="h264", pix_fmt="yuv420p", start_time="0", duration="22.5")
        audio = dict(codec_type="audio", codec_name="aac", channels=1, start_time="0", duration="22.5")
        pts = [dict(pts_time=str(i / 24)) for i in range(540)]
        pts[5] = pts[4]
        replies = [json.dumps(dict(streams=[video, audio])), json.dumps(dict(frames=pts))]
        with patch.object(s1.subprocess, "check_output", side_effect=replies), self.assertRaisesRegex(ValueError, "cadence"):
            s1.check_movie(Path("movie.mp4"), Path("sound.wav"), Path("frames"))

    def test_partial_damage_and_level(self):
        image = Image.new("RGB", (1920, 1080))
        damaged = image.copy()
        damaged.paste("white", (0, 0, 16, 16))
        with self.assertRaises(ValueError):
            s1.compare(image, damaged, 1)
        signal = np.random.default_rng(42).normal(size=80000)
        muted = signal.copy()
        muted[2000:4000] = 0
        for bad in (signal * .01, muted):
            with self.assertRaises(ValueError):
                s1.correlation(signal, bad)
