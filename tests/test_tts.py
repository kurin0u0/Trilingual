"""Unit tests for multi-voice TTS segmenting and W3C SSML export."""

from __future__ import annotations

import unittest
import xml.etree.ElementTree as ET

from trilingual import ConvertOptions, convert, to_ssml, to_tts_segments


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

    def test_unresolved_katakana_only_change_voice_routing(self) -> None:
        for text, word in [
            ("バスケットボールを見る。", "バスケットボール"),
            ("モフモフズです。", "モフモフズ"),
            ("これは「モフモフズ」です。", "モフモフズ"),
        ]:
            with self.subTest(text=text):
                result = convert(text)
                self.assertEqual(result.natural, text)
                unknown, = [token for token in result.tokens if token.unresolved]
                self.assertEqual((unknown.surface, unknown.stratum.value), (word, "en_katakana"))
                self.assertEqual([s.to_dict() for s in to_tts_segments(text)],
                                 [{"lang": "ja-JP", "text": text, "bucket": "ja"}])
                root = ET.fromstring(to_ssml(text))
                self.assertEqual([(s.get("{http://www.w3.org/XML/1998/namespace}lang"), s.text)
                                  for s in root], [("ja-JP", text)])
        self.assertEqual([(s.lang, s.text) for s in to_tts_segments("コードレビューとモフモフズのパン。")],
                         [("en-US", "code review"), ("ja-JP", "とモフモフズの"), ("en-US", "bread。")])

    def test_opening_punctuation_follows_the_first_spoken_language(self) -> None:
        for src, lang, text in [
            ("「確認」", "zh-CN", "「确认」"), ("   ミーティング", "en-US", "   meeting"),
            ("「コードレビュー」", "en-US", "「code review」"), ("「」", "ja-JP", "「」"),
        ]:
            self.assertEqual([(s.lang, s.text) for s in to_tts_segments(src)], [(lang, text)])
            self.assertEqual(ET.fromstring(to_ssml(src))[0].text, text)

    def test_pasted_simplified_kango_keep_their_mandarin_voice(self) -> None:
        for src in ("今日のミーティングで確認します。", "手紙で問題を解決します。"):
            natural = convert(src).natural
            self.assertEqual(convert(natural).natural, natural)
            self.assertEqual(
                [(s.lang, s.text.strip()) for s in to_tts_segments(natural)],
                [(s.lang, s.text.strip()) for s in to_tts_segments(src)],
            )

    def test_chuu_does_not_consume_the_next_compound(self) -> None:
        for stem, cn in [("会議", "会议"), ("開発", "开发"), ("検討", "检讨"), ("勉強", "勉强")]:
            for form in (stem, cn):
                for word in ("中断", "中止", "中心", "中継"):
                    with self.subTest(form=form, word=word):
                        text = form + word + "です。"
                        segs = to_tts_segments(text)
                        self.assertEqual([t.surface for t in convert(text).tokens][:2], [form, word])
                        self.assertEqual([(s.bucket, s.text) for s in segs],
                                         [("zh", cn + word.replace("継", "继")), ("ja", "です。")])
                self.assertEqual(to_tts_segments(form + "中です。")[0].text, cn + "中")
        self.assertEqual(convert("集中力").tokens[0].surface, "集中")
        self.assertEqual(convert("部屋の中に").spoken, "へやのなかに")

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

    def test_inflected_stems_nouns_and_sino_japanese_suffixes(self) -> None:
        for source, spoken in [
            ("話します。", "はなします。"), ("話した", "はなした"), ("話して", "はなして"),
            ("その話しか知らない。", "そのはなししか知らない。"),
            ("その訳さえ分からない。", "そのわけさえ分からない。"),
            ("その訳しか知らない。", "そのわけしか知らない。"),
            ("話しかけた。", "はなしかけた。"),
            ("話をした", "はなしをした"), ("中に入る", "なかに入る"), ("見直そう", "見直そう"),
            ("目を通してください。", "めをとおしてください。"),
            ("ドキドキワクワクする。", "ドキドキワクワクする。"), ("マジダメだ。", "マジダメだ。"),
        ]:
            with self.subTest(source=source):
                self.assertEqual(convert(source).spoken, spoken)
                segs = to_tts_segments(source)
                self.assertEqual([(s.bucket, s.text) for s in segs], [("ja", spoken)])
                self.assertEqual(ET.fromstring(to_ssml(source))[0].text, spoken)
        self.assertEqual(to_tts_segments("日本語で話します。")[-1].text, "ではなします。")
        self.assertEqual(to_tts_segments("通じる")[0].bucket, "zh")
        self.assertEqual(convert("開発中").spoken, "kāifāzhōng")
        self.assertEqual(ET.fromstring(to_ssml("開発中のアプリです。"))[0].text, "开发中")
        self.assertTrue(convert("マジダメズ").tokens[0].unresolved)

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
