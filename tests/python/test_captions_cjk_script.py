"""captions.py aligns a Chinese or Japanese script character by character; whitespace splitting used to hand
align() one giant token per sentence, so every comparison failed and the script scored as stale."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))

from captions import MIN_MATCH_RATIO, align, align_script, export_subtitles, script_tokens, to_remotion  # noqa: E402

SCRIPT = "規格書到手，3D 配置提案還要等建模師排期？CAD 學習曲線陡，客戶等不起。"
HEARD = ["規", "格", "書", "到", "手", "3D", "配", "置", "提", "案", "還", "要", "等",
         "建", "模", "師", "排", "期", "CAD", "學", "習", "曲", "線", "陡", "客", "戶",
         "等", "不", "起"]


def heard(words):
    return [{"w": word, "s": float(i), "e": i + 0.4} for i, word in enumerate(words)]


class CjkScriptTokensTest(unittest.TestCase):
    def test_each_cjk_character_is_its_own_token_and_latin_runs_stay_whole(self):
        self.assertEqual(
            script_tokens("匯入 3D 規格書"),
            ["匯", "入", "3D", "規", "格", "書"],
        )

    def test_latin_glued_to_cjk_stays_one_token_for_the_latin_part(self):
        self.assertEqual(script_tokens("排期？CAD 學習")[-4:], ["期？", "CAD", "學", "習"])

    def test_grouped_words_keep_spacing_punctuation_and_timing(self):
        text = "「東京。」模型，3D 配置！"
        words, ratio = align_script(text, heard(["東京", "模型", "3D", "配置"]))
        self.assertEqual(ratio, 1)
        self.assertEqual(words[1]["s"], 0.2)
        self.assertEqual("".join(w["text"] for w in to_remotion(words)), text)
        self.assertEqual(script_tokens("(規格)的"), ["(規", "格)", "的"])
        self.assertEqual(script_tokens("R & D"), ["R", "&", "D"])

    def test_subtitle_exports_keep_script_spacing_and_measure_visible_text(self):
        text = "用CAD。「東京」 3D 配置！"
        words, _ = align_script(text, heard(["用", "CAD", "東京", "3D", "配置"]))
        for fmt in ("srt", "vtt"):
            for style in ("words", "reading"):
                output = export_subtitles(to_remotion(words), format=fmt, style=style,
                                          max_line=11, max_lines=1)
                self.assertIn("用CAD。", output)
                self.assertIn("「東京」 3D 配置！", output)
        self.assertEqual(script_tokens("用.NET開発"), ["用", ".NET", "開", "発"])
        self.assertEqual(script_tokens("か\u3099く"), ["が", "く"])

    def test_tokens_are_never_empty(self):
        self.assertEqual(script_tokens("   \n\t "), [])


class CjkAlignTest(unittest.TestCase):
    def test_a_chinese_script_matches_its_transcript_word_for_word(self):
        timed, ratio = align(script_tokens(SCRIPT), heard(HEARD))
        self.assertGreaterEqual(ratio, MIN_MATCH_RATIO)
        # Every character carries the transcript's timing, none interpolated from scratch
        self.assertEqual([w["s"] for w in timed], [float(i) for i in range(len(HEARD))])

    def test_a_chinese_script_of_another_recording_scores_below_the_warning_limit(self):
        other = "今天山上下雪了，工廠的管線也要檢查。"
        _, ratio = align(script_tokens(SCRIPT), heard(list(other)))
        self.assertLess(ratio, MIN_MATCH_RATIO)


if __name__ == "__main__":
    unittest.main()
