"""Landscape cut-downs keep a matching picture and still fit other shapes."""
import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
import cutdown


class LandscapeTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def plan(self, *args):
        stream = io.StringIO()
        with redirect_stdout(stream):
            self.assertEqual(cutdown.main([*args, '--dry-run', '--json']), 0)
        return json.loads(stream.getvalue())

    def test_landscape_clip_with_caption_and_corner_mark(self):
        video = self.root / 'talk.mp4'
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=black:s=320x180:r=10:d=3',
                        '-c:v', 'libx264', str(video)], check=True)
        logo = self.root / 'mark.png'
        Image.new('RGB', (64, 64), 'magenta').save(logo)
        subs = self.root / 'talk.srt'
        subs.write_text('1\n00:00:01,000 --> 00:00:02,000\nLandscape\n', encoding='utf-8')
        args = ['-i', str(video), '-f', '16:9', '--segment', '1-2', '--subtitles', str(subs),
                '--subtitle-plate', '#ff00ff', '--logo', str(logo)]
        plan = self.plan(*args)
        output = plan['outputs'][0]
        self.assertTrue(any('enlarges' in w for w in plan['warnings']))
        self.assertNotIn('boxblur', ' '.join(output['command']))
        self.assertEqual(output['subtitles']['cues'], 1)
        self.assertEqual(cutdown.main(args), 0)
        result = self.root / 'talk-16x9.mp4'
        frame = subprocess.check_output(['ffmpeg', '-v', 'error', '-ss', '0.7', '-i', str(result),
                                         '-frames:v', '1', '-f', 'image2pipe', '-vcodec', 'png', '-'])
        with Image.open(io.BytesIO(frame)) as image:
            self.assertEqual(image.size, (1920, 1080))
            self.assertGreater(image.getpixel((1800, 120))[0], 150)
            self.assertGreater(image.crop((400, 540, 1520, 1080)).getextrema()[0][1], 150)

    def test_four_by_three_still_honours_the_selected_mode(self):
        source = cutdown.Source(640, 480, 1, '30', False, None)
        for mode, expected in [('blur', 'boxblur'), ('pad', 'pad=1920:1080'),
                               ('crop', 'crop=1920:1080'), ('track', 'crop@TRACKLABEL')]:
            with self.subTest(mode=mode):
                graph = cutdown.reframe_filter(source, *cutdown.FORMATS['16:9'], mode, .5, 1, 'black')
                self.assertIn(expected, graph)
                self.assertEqual('boxblur' in graph, mode == 'blur')
