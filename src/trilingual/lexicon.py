"""Lexicon loader and longest-match index for Trilingual linguistic data."""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import cached_property
from itertools import chain
from pathlib import Path
from typing import Any

from .resources import resource_root


def default_lexicon_dir() -> Path:
    return resource_root() / "data" / "lexicons"


@dataclass
class Lexicon:
    """In-memory indexed linguistic lexicons for Trilingual conversion and linting."""

    jukujikun_kun: dict[str, dict[str, Any]]
    mixed_readings: dict[str, dict[str, Any]]
    false_friends: dict[str, dict[str, Any]]
    kango_onyomi: dict[str, dict[str, Any]]
    kanji_chars: dict[str, tuple[str, str]]
    katakana_english: dict[str, dict[str, Any]]
    katakana_keep_ja: dict[str, dict[str, Any]]
    max_surface_len: int
    all_surfaces: dict[str, str]

    @cached_property
    def simplified_kango(self) -> dict[str, dict[str, Any]]:
        """Recognize pasted Mandarin spellings without shadowing Japanese entries."""
        aliases = {}
        seen = set(self.all_surfaces)
        for source, entry in chain(self.kango_onyomi.items(), self.false_friends.items()):
            spelling = entry.get("zh_simp") or entry.get("literal_zh", "")
            if len(spelling) < 2 or len(spelling) != len(source):
                continue
            if spelling in seen:
                aliases.pop(spelling, None)  # A collision is not a reliable reading.
            else:
                aliases[spelling] = entry
                seen.add(spelling)
        return aliases

    @classmethod
    def load(
        cls,
        lexicon_dir: Path | str | None = None,
        override_path: Path | str | None = None,
    ) -> Lexicon:
        base = Path(lexicon_dir) if lexicon_dir else default_lexicon_dir()

        def read_entries(filename: str) -> dict[str, dict[str, Any]]:
            raw = json.loads((base / filename).read_text(encoding="utf-8"))
            return {entry["surface"]: entry for entry in raw.get("entries", [])}

        jukujikun_kun = read_entries("jukujikun_kun.json")
        mixed_readings = read_entries("mixed_readings.json")
        false_friends = read_entries("false_friends.json")
        kango_onyomi = read_entries("kango_onyomi.json")
        katakana_english = read_entries("katakana_english.json")
        katakana_keep_ja = read_entries("katakana_keep_ja.json")

        chars_raw = json.loads((base / "kanji_onyomi_chars.json").read_text(encoding="utf-8"))
        kanji_chars: dict[str, tuple[str, str]] = {
            ch: (pair[0], pair[1]) for ch, pair in chars_raw.get("chars", {}).items()
        }

        if override_path is not None:
            override = json.loads(Path(override_path).read_text(encoding="utf-8"))
            for key, target in [
                ("jukujikun_kun", jukujikun_kun),
                ("mixed_readings", mixed_readings),
                ("false_friends", false_friends),
                ("kango_onyomi", kango_onyomi),
                ("katakana_english", katakana_english),
                ("katakana_keep_ja", katakana_keep_ja),
            ]:
                for entry in override.get(key, []):
                    target[entry["surface"]] = entry
            for ch, pair in override.get("kanji_chars", {}).items():
                kanji_chars[ch] = (pair[0], pair[1])

        # Priority map when constructing unified surface index:
        # curated keep-lists & special categories take precedence over general kango/katakana.
        all_surfaces: dict[str, str] = {}
        for category, table in [
            ("kango_onyomi", kango_onyomi),
            ("katakana_english", katakana_english),
            ("false_friends", false_friends),
            ("mixed_readings", mixed_readings),
            ("jukujikun_kun", jukujikun_kun),
            ("katakana_keep_ja", katakana_keep_ja),
        ]:
            for surface in table:
                all_surfaces[surface] = category

        max_len = max((len(s) for s in all_surfaces), default=1)
        return cls(
            jukujikun_kun=jukujikun_kun,
            mixed_readings=mixed_readings,
            false_friends=false_friends,
            kango_onyomi=kango_onyomi,
            kanji_chars=kanji_chars,
            katakana_english=katakana_english,
            katakana_keep_ja=katakana_keep_ja,
            max_surface_len=max_len,
            all_surfaces=all_surfaces,
        )

    def lookup(self, word: str) -> dict[str, Any]:
        """Inspect how a single word is classified across all lexicons."""
        if word in self.jukujikun_kun:
            return {"found": True, "category": "jukujikun_kun", "entry": self.jukujikun_kun[word]}
        if word in self.mixed_readings:
            return {"found": True, "category": "mixed_readings", "entry": self.mixed_readings[word]}
        if word in self.false_friends:
            return {"found": True, "category": "false_friends", "entry": self.false_friends[word]}
        if word in self.kango_onyomi:
            return {"found": True, "category": "kango_onyomi", "entry": self.kango_onyomi[word]}
        if word in self.simplified_kango:
            entry = self.simplified_kango[word]
            category = "false_friends" if "literal_zh" in entry else "kango_onyomi"
            return {"found": True, "category": category, "entry": entry}
        if word in self.katakana_keep_ja:
            return {"found": True, "category": "katakana_keep_ja", "entry": self.katakana_keep_ja[word]}
        if word in self.katakana_english:
            return {"found": True, "category": "katakana_english", "entry": self.katakana_english[word]}
        if len(word) >= 2 and all(ch in self.kanji_chars for ch in word):
            zh_simp = "".join(self.kanji_chars[ch][0] for ch in word)
            pinyin = "".join(self.kanji_chars[ch][1] for ch in word)
            return {
                "found": True,
                "category": "kanji_onyomi_fallback",
                "entry": {
                    "surface": word,
                    "zh_simp": zh_simp,
                    "pinyin": pinyin,
                    "note": "Composed from character-level Joyo kanji on'yomi table",
                },
            }
        return {"found": False, "category": "unknown", "entry": {"surface": word}}


_DEFAULT_LEXICON: Lexicon | None = None


def get_default_lexicon() -> Lexicon:
    """Return a cached instance of the default bundled lexicon."""
    global _DEFAULT_LEXICON
    if _DEFAULT_LEXICON is None:
        _DEFAULT_LEXICON = Lexicon.load()
    return _DEFAULT_LEXICON
