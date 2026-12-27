"""Unit tests for Japanese morphological segmentation and Trilingual stratum classification."""

from __future__ import annotations

import unittest

from trilingual.models import ConvertOptions, Stratum
from trilingual.segmenter import segment


class SegmenterTests(unittest.TestCase):
    def test_jukujikun_and_kun_stay_japanese(self) -> None:
        toks = segment("今日、部屋で友達と手紙を書いた。")
        by_surf = {t.surface: t for t in toks}
        self.assertEqual(by_surf["今日"].stratum, Stratum.JA_JUKUJIKUN)
        self.assertEqual(by_surf["部屋"].stratum, Stratum.JA_JUKUJIKUN)
        self.assertEqual(by_surf["友達"].stratum, Stratum.JA_JUKUJIKUN)
        self.assertEqual(by_surf["手紙"].stratum, Stratum.JA_KUN)

    def test_okurigana_verb_not_misread_as_particle(self) -> None:
        toks = segment("テンションが下がったから見直す。")
        by_surf = {t.surface: t for t in toks}
        self.assertEqual(by_surf["テンション"].output, "mood")
        self.assertEqual(by_surf["下"].stratum, Stratum.JA_KUN)
        self.assertEqual(by_surf["下"].reading_ja, "")
        self.assertEqual(by_surf["見直"].stratum, Stratum.JA_KUN)

    def test_single_kanji_onyomi_verbs(self) -> None:
        toks = segment("自分を信じて変化を感じる。")
        by_surf = {t.surface: t for t in toks}
        self.assertEqual(by_surf["信"].stratum, Stratum.ZH_ONYOMI)
        self.assertEqual(by_surf["信"].pinyin, "xìn")
        self.assertEqual(by_surf["感"].stratum, Stratum.ZH_ONYOMI)
        self.assertEqual(by_surf["感"].pinyin, "gǎn")

    def test_katakana_compound_split_and_unknown_guard(self) -> None:
        toks_known = segment("コードレビューとテストケース")
        outputs = [t.output for t in toks_known if t.stratum != Stratum.JA_GRAMMAR]
        self.assertEqual(outputs, ["code", "review", "test", "case"])

        toks_unknown = segment("バスケットボールを見る")
        kata = toks_unknown[0]
        self.assertEqual(kata.surface, "バスケットボール")
        self.assertTrue(kata.unresolved)
        self.assertEqual(kata.output, "バスケットボール")

    def test_katakana_onomatopoeia_known_and_unseen(self) -> None:
        toks = segment("バタバタしてるけどモフモフのネコでスッキリ！")
        by_surf = {t.surface: t for t in toks}
        for word in ("バタバタ", "モフモフ", "ネコ", "スッキリ"):
            self.assertEqual(by_surf[word].stratum, Stratum.JA_KATA_NATIVE)
            self.assertFalse(by_surf[word].unresolved)

    def test_mixed_reading_split_vs_keep(self) -> None:
        toks_split = segment("職場の場所", options=ConvertOptions(mixed="split"))
        self.assertEqual(toks_split[0].stratum, Stratum.MIXED_READING)
        self.assertEqual(len(toks_split[0].subtokens), 2)
        self.assertEqual(toks_split[0].subtokens[0].stratum, Stratum.ZH_ONYOMI)
        self.assertEqual(toks_split[0].subtokens[1].stratum, Stratum.JA_KUN)

        toks_keep = segment("職場の場所", options=ConvertOptions(mixed="keep-ja"))
        self.assertEqual(toks_keep[0].stratum, Stratum.JA_KUN)
        self.assertEqual(toks_keep[0].output, "職場")


if __name__ == "__main__":
    unittest.main()
