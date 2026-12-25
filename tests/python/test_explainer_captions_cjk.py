"""concept-explainer-short's gen_captions.py cuts text written without spaces (Chinese, Japanese) into captions;
it used to split the script at spaces only, so a Chinese scene was a single caption."""
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[2] / "templates" / "concept-explainer-short" / "gen_captions.py"

ZH = "这条片子是AI写代码做的，每一帧都由程序算出来。"


def load():
    spec = importlib.util.spec_from_file_location("ces_gen_captions", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    with mock.patch.dict(sys.modules, {"whisper": types.ModuleType("whisper")}):   # not in the base requirements
        spec.loader.exec_module(module)
    return module


gen = load()


def heard(*words, step=0.2):
    return [{"w": w, "s": round(i * step, 3), "e": round((i + 1) * step, 3)} for i, w in enumerate(words)]


def captions(text, words, max_words=3, max_chars=22):
    script = gen.pieces(text)
    timed = gen.align([p["w"] for p in script], gen.split_heard(words))
    return gen.chunk([{**p, **t} for p, t in zip(script, timed)], max_words, max_chars)


class CjkCaptions(unittest.TestCase):
    def test_a_sentence_without_spaces_becomes_several_captions_with_its_text_unchanged(self):
        out = captions(ZH, heard(*"这条片子是", "AI", *"写代码做的每一帧都由程序算出来"))
        self.assertEqual([c["text"] for c in out], ["这条片子是", "AI写代码做的，", "每一帧都由程", "序算出来。"])
        self.assertEqual("".join(c["text"] for c in out), ZH)

    def test_a_caption_ends_at_punctuation_and_never_starts_with_it(self):
        for c in captions("好，我们开始。第一步：打开文件！", heard(*"好我们开始第一步打开文件")):
            self.assertNotIn(c["text"][0], "，。：！")
            self.assertFalse(any(m in c["text"][:-1] for m in "，。：！"), c["text"])

    def test_one_character_before_a_pause_joins_the_caption_before_it(self):
        self.assertEqual([c["text"] for c in captions("一二三四五六七。", heard(*"一二三四五六七"))], ["一二三四五六七。"])

    def test_max_chars_counts_a_character_as_two(self):
        out = captions("一二三四五六七八九十", heard(*"一二三四五六七八九十"), max_words=9, max_chars=8)
        self.assertEqual([c["text"] for c in out], ["一二三四", "五六七八", "九十"])

    def test_times_come_from_the_characters_whisper_heard(self):
        # whisper returns two characters as one word, and mishears one
        out = captions("今天天气很好。", heard("今天", "天气", "狠", "好", step=0.4))
        self.assertEqual(out[0]["start"], 0.0)
        self.assertAlmostEqual(out[-1]["end"], 1.6)
        timed = gen.align([p["w"] for p in gen.pieces("今天天气很好。")],
                          gen.split_heard(heard("今天", "天气", "狠", "好", step=0.4)))
        self.assertAlmostEqual(timed[2]["s"], 0.4)   # the second 天 of 今天天气 starts with 天气
        self.assertAlmostEqual(timed[4]["s"], 0.8)   # 很, heard as 狠, is placed between its neighbours

    def test_letters_outside_ascii_are_matched(self):
        self.assertEqual(gen.norm("Über,"), "über")
        self.assertNotEqual(gen.norm("你"), gen.norm("好"))


class SpacedText(unittest.TestCase):
    def test_text_with_spaces_is_cut_as_before(self):
        text = "Every frame here is computed by code, not drawn by hand - really."
        words = heard(*text.split())
        old, cur = [], []
        for w in text.split():   # the rule before this change
            if cur and (len(cur) >= 3 or len(" ".join(cur + [w])) > 22):
                old.append(" ".join(cur))
                cur = []
            cur.append(w)
        self.assertEqual([c["text"] for c in captions(text, words)], old + [" ".join(cur)])


if __name__ == "__main__":
    unittest.main()
