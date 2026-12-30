"""Contract of the separate local comparison CLI."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.voice import compare_locked as compare, check_contrast, synthesize as speech


class CaseTests(unittest.TestCase):
    def test_one_sentence_needs_no_annotations(self):
        text = "今日は IP を確認する。"
        self.assertEqual(compare.cases(text), [{"id": "single", "source": text}])
        for invalid in ("", "   "):
            with self.assertRaises(ValueError):
                compare.cases(invalid)
        for invalid in (-1, 2**32):
            with self.assertRaisesRegex(ValueError, "Seed"):
                compare.run(Path("."), Path("."), invalid, text)

    def test_new_pairs_cover_both_languages(self):
        cases = compare.cases(None)
        self.assertEqual(len({row["source"] for row in cases}), 20)
        self.assertEqual(len({row["focus"] for row in cases}), 10)
        self.assertEqual(sum(row["category"] == "ja" for row in cases), 10)
        for row in cases:
            parts = speech.plan("auto", row["source"])
            for s in parts:
                s["phonemes"] = "placeholder"
            row["before"] = row["after"] = dict(segments=parts)
        check_contrast.validate(cases)

    def test_existing_destination_protected(self):
        with TemporaryDirectory() as folder:
            p = Path(folder)
            with self.assertRaises(FileExistsError):
                compare.run(p, p, 701, "test")
            self.assertEqual(list(p.iterdir()), [])
