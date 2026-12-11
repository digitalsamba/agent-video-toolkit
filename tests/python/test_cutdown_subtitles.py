"""Subtitles burned into a cut-down: --subtitles, on the source's timeline, as plates."""
import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
import cutdown
from cutdown_subtitles import Cue, map_cues, read_cues, wrap

SRT = """1
00:00:01,000 --> 00:00:02,500
First cue,
on two lines.

2
00:00:04,000 --> 00:00:05,500
<i>Second</i> cue &amp; more.
"""


def pixel(video: Path, seconds: float, x: int, y: int) -> tuple[int, int, int]:
    """The colour at one point of the frame at a time."""
    out = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{seconds}', '-i', str(video), '-frames:v', '1',
                          '-vf', f'crop=2:2:{x}:{y},scale=1:1', '-f', 'rawvideo', '-pix_fmt', 'rgb24', 'pipe:1'],
                         check=True, capture_output=True).stdout
    return out[0], out[1], out[2]


def is_magenta(colour: tuple[int, int, int]) -> bool:
    return colour[0] > 100 and colour[2] > 100 and colour[1] < 80


def spans(cues):
    return [(round(cue.start, 3), round(cue.end, 3), cue.text) for cue in cues]


class ReadTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = Path(self.folder.name)

    def tearDown(self):
        self.folder.cleanup()

    def test_an_srt_gives_its_cues_with_lines_joined_and_markup_gone(self):
        path = self.root / 'talk.srt'
        path.write_text(SRT, encoding='utf-8')
        self.assertEqual(spans(read_cues(path)), [(1.0, 2.5, 'First cue, on two lines.'),
                                                  (4.0, 5.5, 'Second cue & more.')])

    def test_a_vtt_reads_the_same_with_or_without_hours(self):
        path = self.root / 'talk.vtt'
        path.write_text('WEBVTT\n\nNOTE made by hand\n\n00:01.000 --> 00:02.500 line:80%\nFirst cue.\n\n'
                        'intro\n01:00:04.000 --> 01:00:05.500\nSecond cue.\n', encoding='utf-8')
        self.assertEqual(spans(read_cues(path)), [(1.0, 2.5, 'First cue.'), (3604.0, 3605.5, 'Second cue.')])

    def test_a_file_without_cues_is_refused(self):
        path = self.root / 'empty.srt'
        path.write_text('nothing here\n', encoding='utf-8')
        with self.assertRaises(ValueError):
            read_cues(path)


class MapTests(unittest.TestCase):
    """The file's times are the source's; the cut-down has its own."""

    cues = [Cue(1.0, 3.0, 'one'), Cue(4.0, 6.0, 'two'), Cue(20.0, 22.0, 'three'), Cue(40.0, 41.0, 'four')]

    def test_a_cue_moves_with_the_range_it_is_in(self):
        mapped, outside = map_cues(self.cues, [(20.0, 30.0), (0.0, 5.0)])
        self.assertEqual(spans(mapped), [(0.0, 2.0, 'three'), (11.0, 13.0, 'one'), (14.0, 15.0, 'two')])
        self.assertEqual(outside, 1)

    def test_a_cue_a_cut_runs_through_is_shown_for_the_part_that_is_kept(self):
        mapped, _ = map_cues(self.cues, [(2.0, 5.0)])
        self.assertEqual(spans(mapped), [(0.0, 1.0, 'one'), (2.0, 3.0, 'two')])

    def test_a_part_too_short_to_read_is_dropped(self):
        mapped, outside = map_cues(self.cues, [(2.9, 4.2)])
        self.assertEqual(mapped, [])
        self.assertEqual(outside, 4)

    def test_a_short_cue_that_is_kept_whole_stays(self):
        mapped, _ = map_cues([Cue(1.0, 1.2, 'yes')], [(0.0, 5.0)])
        self.assertEqual(spans(mapped), [(1.0, 1.2, 'yes')])


class WrapTests(unittest.TestCase):
    """Wrapped again for the frame of the cut-down, by width and not by characters."""

    def test_the_fewest_lines_that_fit_with_the_longest_as_short_as_it_can_be(self):
        words = 'aaaa bb cc dddd'.split()
        self.assertEqual(wrap(words, len, 20), ['aaaa bb cc dddd'])
        self.assertEqual(wrap(words, len, 10), ['aaaa bb', 'cc dddd'])
        self.assertEqual(wrap(words, len, 5), ['aaaa', 'bb cc', 'dddd'])

    def test_a_text_that_needs_too_many_lines_or_has_a_word_too_wide_does_not_fit(self):
        self.assertIsNone(wrap('a b c d e f'.split(), len, 1))
        self.assertIsNone(wrap(['wide', 'wordthatistoolong'], len, 8))


class CommandTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        root = Path(self.folder.name)
        self.video, self.logo, self.srt = root / 'black.mp4', root / 'mark.png', root / 'black.srt'
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=black:s=320x180:r=10:d=6',
                        '-f', 'lavfi', '-i', 'sine=frequency=440:duration=6', '-c:v', 'libx264',
                        '-pix_fmt', 'yuv420p', '-c:a', 'aac', str(self.video)], check=True, capture_output=True)
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=magenta:s=50x50:d=1',
                        '-frames:v', '1', '-pix_fmt', 'rgba', str(self.logo)], check=True, capture_output=True)
        self.srt.write_text(SRT, encoding='utf-8')

    def tearDown(self):
        self.folder.cleanup()

    def plan(self, argv) -> dict:
        stream = io.StringIO()
        with redirect_stdout(stream):
            self.assertEqual(cutdown.main([*argv, '--dry-run', '--json']), 0)
        return json.loads(stream.getvalue())

    def test_the_plan_counts_the_cues_inside_the_cut(self):
        plan = self.plan(['-i', str(self.video), '--subtitles', str(self.srt), '--segment', '0-3'])
        self.assertEqual(plan['outputs'][0]['subtitles']['cues'], 1)
        self.assertEqual(plan['outputs'][0]['subtitles']['outside'], 1)
        self.assertEqual(plan['warnings'], [])

    def test_the_plates_are_one_input_and_stand_clear_of_the_bottom_of_a_vertical_post(self):
        vertical = self.plan(['-i', str(self.video), '--subtitles', str(self.srt)])['outputs'][0]
        command = vertical['command']
        self.assertEqual(command[command.index('subtitles.ffconcat') - 5:command.index('subtitles.ffconcat')],
                         ['-f', 'concat', '-safe', '0', '-i'])
        self.assertIn('[1:v]overlay=x=0:y=H-h-384:', command[command.index('-filter_complex') + 1])
        square = self.plan(['-i', str(self.video), '-f', '1:1', '--subtitles', str(self.srt),
                            '--subtitle-bottom', '40'])['outputs'][0]['command']
        self.assertIn('overlay=x=0:y=H-h-40:', square[square.index('-filter_complex') + 1])

    def test_the_logo_goes_over_the_subtitles(self):
        command = self.plan(['-i', str(self.video), '--subtitles', str(self.srt),
                             '--logo', str(self.logo)])['outputs'][0]['command']
        graph = command[command.index('-filter_complex') + 1]
        self.assertIn('[vcut][1:v]overlay', graph)
        self.assertIn('[subbed][logo0]overlay', graph)
        self.assertIn('[2:v]format=rgba', graph)

    def test_a_cut_with_no_cue_in_it_is_warned_about_and_gets_no_input(self):
        plan = self.plan(['-i', str(self.video), '--subtitles', str(self.srt), '--segment', '2.6-3.9'])
        self.assertNotIn('subtitles.ffconcat', plan['outputs'][0]['command'])
        self.assertEqual(len(plan['warnings']), 1)
        self.assertIn('no cue of the file falls inside the cut', plan['warnings'][0])

    def test_a_missing_file_and_a_font_without_subtitles_are_refused(self):
        self.assertEqual(cutdown.main(['-i', str(self.video), '--subtitles', 'nowhere.srt', '--dry-run']), 1)
        with self.assertRaises(SystemExit):
            cutdown.parse_args(['-i', str(self.video), '--subtitle-font', 'some.ttf'])
        with self.assertRaises(SystemExit):
            cutdown.parse_args(['-i', str(self.video), '--subtitles', str(self.srt), '--subtitle-size', '4'])


class RenderTests(unittest.TestCase):
    """What actually lands in the frame."""

    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        root = Path(cls.folder.name)
        cls.video, cls.srt, cls.out = root / 'black.mp4', root / 'black.srt', root / 'subbed.mp4'
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=black:s=320x180:r=10:d=6',
                        '-f', 'lavfi', '-i', 'sine=frequency=440:duration=6', '-c:v', 'libx264',
                        '-pix_fmt', 'yuv420p', '-c:a', 'aac', str(cls.video)], check=True, capture_output=True)
        cls.srt.write_text(SRT, encoding='utf-8')
        stream = io.StringIO()
        # plate and text in one colour, so that any point of a plate can be asked for it
        with redirect_stdout(stream):
            assert cutdown.main(['-i', str(cls.video), '-f', '1:1', '-o', str(cls.out), '--preset', 'ultrafast',
                                 '--segment', '0-3', '--segment', '3.5-6', '--subtitles', str(cls.srt),
                                 '--subtitle-plate', '#FF00FF', '--subtitle-color', '#FF00FF',
                                 '--subtitle-bottom', '100', '--json']) == 0
        cls.result = json.loads(stream.getvalue())

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def test_a_cue_is_on_screen_for_its_time_and_not_before_or_after(self):
        # the first cue runs 1.0-2.5; the lowest plate sits just above 100px from the bottom
        self.assertFalse(is_magenta(pixel(self.out, 0.5, 540, 950)))
        self.assertTrue(is_magenta(pixel(self.out, 1.6, 540, 950)))
        self.assertFalse(is_magenta(pixel(self.out, 2.8, 540, 950)))

    def test_a_cue_after_a_cut_is_on_screen_at_its_time_in_the_cut_down(self):
        # 4.0-5.5 in the source; half a second was cut out before it
        self.assertFalse(is_magenta(pixel(self.out, 3.3, 540, 950)))
        self.assertTrue(is_magenta(pixel(self.out, 4.2, 540, 950)))
        self.assertFalse(is_magenta(pixel(self.out, 5.3, 540, 950)))

    def test_nothing_is_drawn_below_the_distance_from_the_bottom(self):
        self.assertFalse(is_magenta(pixel(self.out, 1.6, 540, 1000)))

    def test_the_result_says_how_the_subtitles_were_set(self):
        subtitles = self.result['outputs'][0]['subtitles']
        self.assertEqual((subtitles['cues'], subtitles['outside'], subtitles['size']), (2, 0, 48))
        self.assertEqual(self.result['outputs'][0]['duration'], 5.5)

    def test_picture_and_sound_keep_the_length_of_the_cut(self):
        for stream in ('v:0', 'a:0'):
            length = float(subprocess.run(['ffprobe', '-v', 'error', '-select_streams', stream, '-show_entries',
                                           'stream=duration', '-of', 'csv=p=0', str(self.out)],
                                          check=True, capture_output=True, text=True).stdout.strip())
            self.assertAlmostEqual(length, 5.5, delta=0.15)


if __name__ == '__main__':
    unittest.main()
