"""tools/pacing.py counts Chinese and Japanese by character: they put no spaces between words, so a whole sentence
used to count as one word, never got a pace label and never reached --max-wpm."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from pacing import count_words, measure_wpm, pace_label  # noqa: E402

ZH = "这条片子是写代码做的，每一帧都由程序算出来。"   # 20 characters


class CjkPacing(unittest.TestCase):
    def test_two_characters_are_a_word_and_punctuation_is_not_counted(self):
        self.assertEqual(count_words(ZH), 10)
        self.assertEqual(count_words("これはテストです。"), 4)

    def test_latin_words_and_numbers_between_the_characters_count_as_words(self):
        self.assertEqual(count_words("这条片子是AI写代码做的，用了 3 天半。"), 7 + 2)   # 14 characters, AI, 3
        self.assertEqual(count_words("用AI，GPT，和代码"), 2 + 2)   # 4 characters, AI, GPT

    def test_markers_are_still_ignored(self):
        self.assertEqual(count_words("[tone: calm]\n" + ZH + "[pause 1.0s]"), 10)

    def test_the_label_follows_the_characters_a_minute(self):
        self.assertEqual(measure_wpm(ZH, 4.0), 150.0)
        self.assertEqual(pace_label(ZH, 4.0)[1], "ok")      # 300 characters a minute
        self.assertEqual(pace_label(ZH, 3.0)[1], "fast")    # 400
        self.assertEqual(pace_label(ZH, 6.0)[1], "slow")    # 200

    def test_text_with_spaces_counts_as_before(self):
        for text in ("one two three", "Zwei Wörter", "안녕하세요 여러분", "a - b", ""):
            self.assertEqual(count_words(text), len(text.split()))


if __name__ == "__main__":
    unittest.main()
