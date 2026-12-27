"""Unit tests for multi-voice TTS segmenting and W3C SSML export."""

from __future__ import annotations

import unittest
import xml.etree.ElementTree as ET

from trilingual.tts import to_ssml, to_tts_segments


class TtsTests(unittest.TestCase):
    def test_segments_merge_and_tag_languages(self) -> None:
        segs = to_tts_segments("今日のミーティングで計画を確認します。")
        langs = [s.lang for s in segs]
        self.assertIn("ja-JP", langs)
        self.assertIn("en-US", langs)
        self.assertIn("zh-CN", langs)
        # Jukujikun 今日 should expand to kana きょう for Japanese TTS
        self.assertTrue(segs[0].text.startswith("きょう"))

    def test_ssml_is_valid_xml_with_escaping_and_rate(self) -> None:
        xml_str = to_ssml("A & B のバグを確認する。", rate="95%")
        root = ET.fromstring(xml_str)
        self.assertTrue(root.tag.endswith("speak"))
        self.assertIn('rate="95%"', xml_str)
        self.assertIn("A &amp; B", xml_str)


if __name__ == "__main__":
    unittest.main()
