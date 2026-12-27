"""Unit tests for Trilingual multi-format conversion and rendering options."""

from __future__ import annotations

import json
import unittest

from trilingual.converter import convert
from trilingual.models import ConvertOptions


class ConverterTests(unittest.TestCase):
    def test_all_six_formats(self) -> None:
        src = "今日のミーティングで計画を確認します。"
        for fmt in ("natural", "ruby", "spoken", "breakdown", "html", "json"):
            res = convert(src, options=ConvertOptions(format=fmt))
            self.assertTrue(res.rendered.strip(), f"Empty output for format={fmt}")
        json_res = convert(src, options=ConvertOptions(format="json"))
        parsed = json.loads(json_res.rendered)
        self.assertEqual(parsed["source"], src)
        self.assertIn("tokens", parsed)
        self.assertIn("stats", parsed)

    def test_false_friends_literal_vs_semantic(self) -> None:
        src = "日本語を勉強すれば大丈夫かな。"
        lit = convert(src, options=ConvertOptions(false_friends="literal"))
        sem = convert(src, options=ConvertOptions(false_friends="semantic"))
        self.assertIn("勉强", lit.natural)
        self.assertIn("大丈夫", lit.natural)
        self.assertIn("学习", sem.natural)
        self.assertIn("没问题", sem.natural)
        self.assertIn("miǎnqiǎng", lit.spoken)
        self.assertIn("xuéxí", sem.spoken)

    def test_spacing_around_pinyin_english_and_cjk_punctuation(self) -> None:
        src = "今日のミーティング、重大なバグを確認！"
        res = convert(src)
        self.assertEqual(res.natural, "今日の meeting、重大な bug を确认！")
        self.assertIn("zhòngdà な bug を quèrèn！", res.spoken)
        self.assertNotIn("meeting 、", res.natural)
        self.assertNotIn("quèrèn ！", res.spoken)

    def test_invalid_option_raises_value_error(self) -> None:
        with self.assertRaises(ValueError):
            convert("確認", options=ConvertOptions(format="xml"))
        with self.assertRaises(ValueError):
            convert("確認", options=ConvertOptions(false_friends="unknown"))


if __name__ == "__main__":
    unittest.main()
