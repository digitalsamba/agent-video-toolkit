"""captions.py matches script words to heard words in any alphabet; it used to keep only a-z, 0-9 and the apostrophe,
so every Russian, Greek or Hindi word compared as equal to every other."""
import sys
import unicodedata
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))

from captions import MIN_MATCH_RATIO, align  # noqa: E402

SCRIPTS = {
    "English": ("Choose the best frames, then save.", "Snow fell in the mountains today."),
    "Russian": ("Выберите лучшие кадры, затем сохраните.", "Сегодня в горах выпал снег."),
    "Greek": ("Διάλεξε τα καλύτερα πλάνα, μετά αποθήκευσε.", "Σήμερα χιόνισε πολύ στα βουνά."),
    "Hindi": ("सबसे अच्छे दृश्य चुनें, फिर सहेजें।", "आज पहाड़ों पर बर्फ गिरी।"),
}


def heard(words):
    return [{"w": word, "s": float(i), "e": i + 0.5} for i, word in enumerate(words)]


class AlignTest(unittest.TestCase):
    def test_a_word_only_the_transcript_has_does_not_shift_the_words_after_it(self):
        for language, (script, other) in SCRIPTS.items():
            with self.subTest(language):
                words = script.split()
                timed, _ = align(words, heard([other.split()[0], *words]))
                self.assertEqual([w["s"] for w in timed], [float(i + 1) for i in range(len(words))])

    def test_a_script_of_another_recording_scores_below_the_warning_limit(self):
        for language, (script, other) in SCRIPTS.items():
            with self.subTest(language):
                self.assertLess(align(script.split(), heard(other.split()))[1], MIN_MATCH_RATIO)

    def test_decomposed_accents_match_composed_ones(self):
        words = "Später öffnen wir das Menü.".split()
        decomposed = [unicodedata.normalize("NFD", word) for word in words]
        self.assertEqual(align(decomposed, heard(words))[1], 1.0)


if __name__ == "__main__":
    unittest.main()
