"""Unit tests for the Trilingual linter and flow scorer."""

from __future__ import annotations

import unittest

from trilingual.linter import lint


class LinterTests(unittest.TestCase):
    def test_valid_trilingual_passes_with_high_score(self) -> None:
        rep = lint("今日の meeting で、新しい project の schedule を确认して、bug を直します。")
        self.assertTrue(rep.passed)
        self.assertGreaterEqual(rep.score, 95)
        self.assertGreater(rep.ja_hits, 0)
        self.assertGreater(rep.zh_hits, 0)
        self.assertGreater(rep.en_hits, 0)

    def test_missing_japanese_backbone_fails(self) -> None:
        rep = lint("今天我们在 meeting 里面讨论了 project 的 schedule。")
        self.assertFalse(rep.passed)
        codes = {i.code for i in rep.issues}
        self.assertIn("MISSING_JA_BACKBONE", codes)

    def test_leaked_katakana_fails_while_onomatopoeia_passes(self) -> None:
        bad = lint("今日のミーティングでバグを确认する。")
        self.assertFalse(bad.passed)
        self.assertIn("LEAKED_KATAKANA_LOANWORD", {i.code for i in bad.issues})

        good = lint("ちょっとバタバタしてるけど、bug を确认してスッキリした！")
        self.assertTrue(good.passed)
        self.assertNotIn("LEAKED_KATAKANA_LOANWORD", {i.code for i in good.issues})

    def test_wrong_jukujikun_pinyin_fails(self) -> None:
        rep = lint("今日(jīnrì)の meeting で部屋[bùwū]を确认する。")
        self.assertFalse(rep.passed)
        wrong = [i for i in rep.issues if i.code == "WRONG_JUKUJIKUN_PINYIN"]
        self.assertEqual(len(wrong), 2)


if __name__ == "__main__":
    unittest.main()
