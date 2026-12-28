"""Unit tests for the Trilingual linter and flow scorer."""

from __future__ import annotations

import unittest

from trilingual import ConvertOptions, Lexicon, convert, lint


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

    def test_short_japanese_inflections_supply_a_backbone(self) -> None:
        for text in ("寝る。", "行く。", "寒い。", "今日だ。", "見た。", "見て。"):
            with self.subTest(text=text):
                report = lint(text)
                self.assertTrue(report.passed)
                self.assertGreater(report.ja_hits, 0)
        for text in ("今天。", "It is cold.", "今天 meeting。"):
            with self.subTest(text=text):
                self.assertIn("MISSING_JA_BACKBONE", {i.code for i in lint(text).issues})

    def test_leaked_compounds_report_once_per_complete_run(self) -> None:
        report = lint("このコードレビューはどうですか。")
        self.assertFalse(report.passed)
        self.assertEqual(report.score, 75)
        self.assertEqual(len(report.issues), 1)
        issue = report.issues[0]
        self.assertEqual(issue.code, "LEAKED_KATAKANA_LOANWORD")
        self.assertEqual(issue.span, "コードレビュー")
        self.assertIn("code review", issue.suggestion)

        for word in ("バスケットボール", "コードレビューズ", "パンパン", "モフモフ", "フルフル", "カタカナ", "サクッと"):
            with self.subTest(word=word):
                self.assertTrue(lint(f"これは{word}です。").passed)

    def test_leaked_katakana_fails_while_onomatopoeia_passes(self) -> None:
        bad = lint("今日のミーティングでバグを确认する。")
        self.assertFalse(bad.passed)
        self.assertIn("LEAKED_KATAKANA_LOANWORD", {i.code for i in bad.issues})

        good = lint("ちょっとバタバタしてるけど、bug を确认してスッキリした！")
        self.assertTrue(good.passed)
        self.assertNotIn("LEAKED_KATAKANA_LOANWORD", {i.code for i in good.issues})

    def test_only_fully_annotated_mixed_words_are_exempt(self) -> None:
        lex = Lexicon.load()
        for script in ("simplified", "shinjitai"):
            opts = ConvertOptions(mixed="literal-on", script=script, pinyin="inline")
            for surface in lex.mixed_readings:
                with self.subTest(surface=surface, script=script):
                    result = convert(f"今日の{surface}です。", opts, lex)
                    for annotated in (result.ruby, result.natural):
                        self.assertTrue(lint(annotated, lex).passed, annotated)

        text = "手(shǒu)顺(shùn)と手(shǒu)と手[shǒu]顺[shūn]と今日(jīnrì)です。"
        errors = [i.span for i in lint(text).issues if i.code == "WRONG_JUKUJIKUN_PINYIN"]
        self.assertEqual(errors, ["手(shǒu)", "手[shǒu]", "今日(jīnrì)"])

    def test_compounds_cannot_mask_a_longer_japanese_word(self) -> None:
        text = "今朝[zhāo]ご饭[fàn]と相手[shǒu]順[shùn]です。"
        errors = [i.span for i in lint(text).issues if i.code == "WRONG_JUKUJIKUN_PINYIN"]
        self.assertEqual(errors, ["今朝[zhāo]", "相手[shǒu]"])

    def test_annotated_verb_and_noun_readings(self) -> None:
        for script in ("simplified", "shinjitai"):
            opts = ConvertOptions(script=script, pinyin="inline")
            for surface in ("訳す。", "この文を訳す。"):
                result = convert(surface, opts)
                for annotated in (result.natural, result.ruby):
                    self.assertTrue(lint(annotated).passed, annotated)
        for text in ("訳[yì]がある。", "訳[yī]す。", "その訳[yì]しか知らない。", "訳(yì)さえ分からない。"):
            self.assertIn("WRONG_JUKUJIKUN_PINYIN", {i.code for i in lint(text).issues})

    def test_wrong_jukujikun_pinyin_fails(self) -> None:
        rep = lint("今日(jīnrì)の meeting で部屋[bùwū]を确认する。")
        self.assertFalse(rep.passed)
        wrong = [i for i in rep.issues if i.code == "WRONG_JUKUJIKUN_PINYIN"]
        self.assertEqual(len(wrong), 2)


if __name__ == "__main__":
    unittest.main()
