"""Unit tests for the Trilingual linter and flow scorer."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from trilingual import ConvertOptions, Lexicon, convert, lint


class LinterTests(unittest.TestCase):
    def test_exact_lint_results_shared_with_studio(self) -> None:
        tests = Path(__file__).resolve().parent
        cases = json.loads((tests / "lint_parity.json").read_text(encoding="utf-8"))
        lines = (tests.parent / "eval/golden_cases.jsonl").read_text(encoding="utf-8").splitlines()
        rows = (json.loads(line) for line in lines if line.strip() and not line.lstrip().startswith("#"))
        golden = {row["id"]: row["input"] for row in rows}
        for case in cases:
            with self.subTest(case=case["id"]):
                report = lint(case["input"] if "input" in case else golden[case["id"]])
                self.assertEqual(report.passed, case["passed"])
                self.assertEqual(report.score, case["score"])
                self.assertCountEqual([issue.code for issue in report.issues], case["codes"])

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
        for text in ("寝る。", "行く。", "寒い。", "今日だ。", "見た。", "見て。",
                     "報告書こ！", "报告[bàogào]書こ！", "書こ", "外そ！", "表そ？"):
            with self.subTest(text=text):
                report = lint(text)
                self.assertTrue(report.passed)
                self.assertGreater(report.ja_hits, 0)
        for text in ("今天。", "It is cold.", "今天 meeting。", "报告こ！", "報告書。", "こ！", "そ？"):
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

    def test_headcount_ordinal_requires_the_complete_literal_pair(self) -> None:
        for script in ("simplified", "shinjitai"):
            for mode, reading in (("split", "míng め"), ("keep-ja", "めいめ"), ("literal-on", "míng mù")):
                opts = ConvertOptions(mixed=mode, script=script, pinyin="inline")
                for line in ("3名目から追加料金がかかります。", "３名目以降は有料です。", "三名目の参加者です。"):
                    result = convert(line, opts)
                    self.assertIn(reading, result.spoken)
                    for marked in (result.ruby, result.natural):
                        self.assertTrue(lint(marked).passed, marked)
                self.assertIn("míng mùbiāo", convert("参加者は30名目標です。", opts).spoken)
                self.assertIn("míngmù", convert("この名目は何ですか。", opts).spoken)
        for bad in (
            "目[mù]を通してください。", "3 名[míng]目[mū]からです。", "3名[mīng]目[mù]からです。",
            "三名目[mù]からです。", "3名(míng)目[mù]からです。", "3名[míng]目[mù]標です。",
            "この名[míng]目[mù]を読んで。", "3 名[míng]目[mù]の方は目[mù]を閉じて。",
        ):
            self.assertIn("WRONG_JUKUJIKUN_PINYIN", {i.code for i in lint(bad).issues}, bad)

    def test_compounds_cannot_mask_a_longer_japanese_word(self) -> None:
        text = "今朝[zhāo]ご饭[fàn]と相手[shǒu]順[shùn]です。"
        errors = [i.span for i in lint(text).issues if i.code == "WRONG_JUKUJIKUN_PINYIN"]
        self.assertEqual(errors, ["今朝[zhāo]", "相手[shǒu]"])

    def test_recipient_suffix_is_not_the_native_noun(self) -> None:
        for spelling in ("受取人", "受け取り人", "受取り人"):
            sentence = f"午後3時に{spelling}を確認してね。"
            result = convert(sentence, ConvertOptions(pinyin="inline", script="shinjitai"))
            for annotated in (result.ruby, result.natural):
                self.assertTrue(lint(annotated).passed, annotated)
            for bad in ("[rěn]", "(rèn)", "（rénn）"):
                report = lint(f"{spelling}{bad}です。")
                self.assertFalse(report.passed)
                error, = [i for i in report.issues if i.severity == "error"]
                self.assertIn("rén", error.suggestion)
                self.assertNotIn("ひと", error.message + error.suggestion)
            self.assertTrue(lint(spelling + "数[rénshù]です。").passed)
            self.assertFalse(lint(spelling + "[rén]数です。").passed)
        self.assertFalse(lint("受取[shòuqǔ]人[rén]数です。").passed)
        text = "受け取り人[rén]と人[rén]と受取り人(rěn)と受け取り、人[rén]です。"
        errors = [i.span for i in lint(text).issues if i.code == "WRONG_JUKUJIKUN_PINYIN"]
        self.assertEqual(errors, ["人[rén]", "人(rěn)", "人[rén]"])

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

    def test_annotated_kango_cover_nested_words(self) -> None:
        opts = ConvertOptions(script="shinjitai", pinyin="inline", format="html")
        for surface in ("開発中", "自然言語処理"):
            result = convert(f"この app は{surface}です。", opts)
            for text in (result.natural, result.ruby, result.rendered):
                with self.subTest(text=text):
                    self.assertNotIn("SHINJITAI_UNANNOTATED_KANGO", {i.code for i in lint(text).issues})

    def test_kango_annotations_only_cover_their_own_occurrence(self) -> None:
        for text in ("開発と開発[kāifā]です。", "開発会議[huìyì]です。", "開発中 （kāifāzhōng）と開発です。"):
            with self.subTest(text=text):
                warnings = [i.span for i in lint(text).issues if i.code == "SHINJITAI_UNANNOTATED_KANGO"]
                self.assertEqual(warnings, ["開発"])

    def test_long_kango_only_deduct_once(self) -> None:
        for word in ("会議中", "開発中", "自然言語処理"):
            with self.subTest(word=word):
                report = lint(f"{word}です。")
                self.assertEqual(report.score, 92)
                self.assertEqual([i.span for i in report.issues], [word])
        report = lint("会議中止です。")
        self.assertEqual([i.span for i in report.issues], ["会議"])
        report = lint("会議中と会議です。")
        self.assertCountEqual([i.span for i in report.issues], ["会議中", "会議"])
        self.assertEqual(report.score, 84)

    def test_false_friend_notes_ignore_nested_words_in_both_scripts(self) -> None:
        for word in ("勉強", "勉强", "検討", "检讨"):
            with self.subTest(word=word):
                report = lint(f"{word}中です。")
                self.assertEqual([i.span for i in report.issues if i.code == "FALSE_FRIEND_NOTE"], [word + "中"])
                report = lint(f"{word}中と{word}です。")
                notes = [i.span for i in report.issues if i.code == "FALSE_FRIEND_NOTE"]
                self.assertCountEqual(notes, [word + "中", word])


if __name__ == "__main__":
    unittest.main()
