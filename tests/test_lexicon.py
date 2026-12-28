"""Lexicon integrity, deduplication, and custom override tests."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from trilingual.lexicon import Lexicon, default_lexicon_dir


class LexiconTests(unittest.TestCase):
    def test_no_duplicate_surfaces_or_cross_table_conflicts(self) -> None:
        base = default_lexicon_dir()
        entry_files = [
            "jukujikun_kun.json",
            "mixed_readings.json",
            "false_friends.json",
            "kango_onyomi.json",
            "katakana_english.json",
            "katakana_keep_ja.json",
        ]
        seen_by_file: dict[str, set[str]] = {}
        for name in entry_files:
            data = json.loads((base / name).read_text(encoding="utf-8"))
            surfaces: set[str] = set()
            for entry in data["entries"]:
                surface = entry["surface"]
                self.assertNotIn(surface, surfaces, f"Duplicate surface {surface!r} in {name}")
                surfaces.add(surface)
            seen_by_file[name] = surfaces

        names = list(seen_by_file.keys())
        for i, first in enumerate(names):
            for second in names[i + 1 :]:
                overlap = seen_by_file[first] & seen_by_file[second]
                self.assertFalse(overlap, f"Overlap between {first} and {second}: {sorted(overlap)}")

    def test_lookup_categories(self) -> None:
        lex = Lexicon.load()
        self.assertEqual(lex.lookup("今日")["category"], "jukujikun_kun")
        self.assertEqual(lex.lookup("職場")["category"], "mixed_readings")
        self.assertEqual(lex.lookup("勉強")["category"], "false_friends")
        self.assertEqual(lex.lookup("確認")["category"], "kango_onyomi")
        self.assertEqual(lex.lookup("ドキドキ")["category"], "katakana_keep_ja")
        self.assertEqual(lex.lookup("ミーティング")["category"], "katakana_english")
        self.assertEqual(lex.lookup("自動生成")["category"], "kanji_onyomi_fallback")
        self.assertFalse(lex.lookup("謎の未知語")["found"])

    def test_custom_override_lexicon(self) -> None:
        override = {
            "katakana_english": [{"surface": "クーベルネティス", "en": "Kubernetes", "origin": "en"}],
            "kango_onyomi": [{"surface": "仮設", "reading": "かせつ", "zh_simp": "假设", "pinyin": "jiǎshè"}],
        }
        with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8", delete=False) as tf:
            json.dump(override, tf, ensure_ascii=False)
            tmp_path = Path(tf.name)
        try:
            lex = Lexicon.load(override_path=tmp_path)
            self.assertEqual(lex.lookup("クーベルネティス")["entry"]["en"], "Kubernetes")
            self.assertEqual(lex.lookup("仮設")["entry"]["pinyin"], "jiǎshè")
        finally:
            tmp_path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
