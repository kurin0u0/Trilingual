"""Unit tests for multi-voice TTS segmenting and W3C SSML export."""

from __future__ import annotations

import unittest
import xml.etree.ElementTree as ET

from trilingual import ConvertOptions, to_ssml, to_tts_segments


class TtsTests(unittest.TestCase):
    def test_segments_merge_and_tag_languages(self) -> None:
        segs = to_tts_segments("今日のミーティングで計画を確認します。")
        langs = [s.lang for s in segs]
        self.assertIn("ja-JP", langs)
        self.assertIn("en-US", langs)
        self.assertIn("zh-CN", langs)
        # Jukujikun 今日 should expand to kana きょう for Japanese TTS
        self.assertTrue(segs[0].text.startswith("きょう"))
        self.assertEqual(to_tts_segments("A\nB")[0].text, "A\nB")

    def test_ssml_is_valid_xml_with_escaping_and_rate(self) -> None:
        xml_str = to_ssml("A & B のバグを確認する。", rate="95%")
        root = ET.fromstring(xml_str)
        self.assertTrue(root.tag.endswith("speak"))
        self.assertIn('rate="95%"', xml_str)
        self.assertIn("A &amp; B", xml_str)

    def test_readings_and_mixed_words_follow_the_voice_language(self) -> None:
        opts = ConvertOptions(script="shinjitai")
        segments = to_tts_segments("「手紙を職場で」", options=opts)
        self.assertEqual(
            [(s.bucket, s.text) for s in segments],
            [("ja", "「てがみを"), ("zh", "职"), ("ja", "ばで」")],
        )
        kept = to_tts_segments("職場", options=ConvertOptions(mixed="keep-ja"))
        self.assertEqual(kept[0].text, "しょくば")
        self.assertEqual(to_tts_segments("何ですか。何が何だ。")[0].text, "なんですか。なにがなんだ。")

    def test_rate_and_xml_character_validation(self) -> None:
        for rate in ("slow", "+10%", "99.5%"):
            root = ET.fromstring(to_ssml("今日", rate=rate))
            self.assertEqual(root[0].attrib["rate"], rate)
        for rate in ('95"%', "quick", "100%\n"):
            with self.assertRaisesRegex(ValueError, "rate"):
                to_ssml("今日", rate=rate)
        with self.assertRaisesRegex(ValueError, "XML"):
            to_ssml("きょう\x00です")


if __name__ == "__main__":
    unittest.main()
