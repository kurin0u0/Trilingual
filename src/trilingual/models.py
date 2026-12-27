"""Core data models for the Trilingual engine."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any


class Stratum(str, Enum):
    """Linguistic stratum of a token in the Trilingual three-layer model."""

    JA_GRAMMAR = "ja_grammar"
    JA_KUN = "ja_kun"
    JA_JUKUJIKUN = "ja_jukujikun"
    JA_KATA_NATIVE = "ja_kata_native"
    ZH_ONYOMI = "zh_onyomi"
    ZH_FALSE_FRIEND = "zh_false_friend"
    EN_KATAKANA = "en_katakana"
    EN_WASEI = "en_wasei"
    MIXED_READING = "mixed_reading"
    FOREIGN_LATIN = "foreign_latin"
    PUNCT = "punct"

    @property
    def language_bucket(self) -> str:
        """Broad language bucket used for stats and TTS voice routing."""
        if self in {
            Stratum.JA_GRAMMAR,
            Stratum.JA_KUN,
            Stratum.JA_JUKUJIKUN,
            Stratum.JA_KATA_NATIVE,
        }:
            return "ja"
        if self in {Stratum.ZH_ONYOMI, Stratum.ZH_FALSE_FRIEND}:
            return "zh"
        if self in {Stratum.EN_KATAKANA, Stratum.EN_WASEI, Stratum.FOREIGN_LATIN}:
            return "en"
        if self == Stratum.MIXED_READING:
            return "mixed"
        return "punct"


@dataclass(frozen=True)
class ConvertOptions:
    """Configuration options controlling Trilingual conversion and rendering."""

    format: str = "natural"  # natural | ruby | spoken | breakdown | html | json
    false_friends: str = "literal"  # literal | semantic
    script: str = "simplified"  # simplified | shinjitai
    mixed: str = "split"  # split | keep-ja | literal-on
    wasei: str = "natural"  # natural | literal
    pinyin: str = "auto"  # auto | inline | none
    space_en: bool = True

    def validate(self) -> None:
        valid_formats = {"natural", "ruby", "spoken", "breakdown", "html", "json"}
        valid_ff = {"literal", "semantic"}
        valid_scripts = {"simplified", "shinjitai"}
        valid_mixed = {"split", "keep-ja", "literal-on"}
        valid_wasei = {"natural", "literal"}
        valid_pinyin = {"auto", "inline", "none"}

        if self.format not in valid_formats:
            raise ValueError(f"Unsupported format: {self.format!r}. Choose from {sorted(valid_formats)}")
        if self.false_friends not in valid_ff:
            raise ValueError(f"Unsupported false_friends policy: {self.false_friends!r}")
        if self.script not in valid_scripts:
            raise ValueError(f"Unsupported script policy: {self.script!r}")
        if self.mixed not in valid_mixed:
            raise ValueError(f"Unsupported mixed policy: {self.mixed!r}")
        if self.wasei not in valid_wasei:
            raise ValueError(f"Unsupported wasei policy: {self.wasei!r}")
        if self.pinyin not in valid_pinyin:
            raise ValueError(f"Unsupported pinyin policy: {self.pinyin!r}")


@dataclass
class Token:
    """A single segmented and classified unit of text."""

    surface: str
    stratum: Stratum
    output: str
    reading_ja: str = ""
    pinyin: str = ""
    en: str = ""
    zh_simp: str = ""
    note: str = ""
    unresolved: bool = False
    confidence: str = "lexicon"  # lexicon | heuristic | passthrough
    subtokens: list[Token] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "surface": self.surface,
            "stratum": self.stratum.value,
            "language": self.stratum.language_bucket,
            "output": self.output,
        }
        if self.reading_ja:
            data["reading_ja"] = self.reading_ja
        if self.pinyin:
            data["pinyin"] = self.pinyin
        if self.en:
            data["en"] = self.en
        if self.zh_simp:
            data["zh_simp"] = self.zh_simp
        if self.note:
            data["note"] = self.note
        if self.unresolved:
            data["unresolved"] = True
        if self.confidence != "lexicon":
            data["confidence"] = self.confidence
        if self.subtokens:
            data["subtokens"] = [st.to_dict() for st in self.subtokens]
        return data


@dataclass
class StratumStats:
    """Breakdown of language strata across non-punctuation tokens."""

    ja_tokens: int = 0
    zh_tokens: int = 0
    en_tokens: int = 0
    total_content_tokens: int = 0
    unresolved_tokens: int = 0

    @property
    def ja_ratio(self) -> float:
        return round(self.ja_tokens / self.total_content_tokens, 3) if self.total_content_tokens else 0.0

    @property
    def zh_ratio(self) -> float:
        return round(self.zh_tokens / self.total_content_tokens, 3) if self.total_content_tokens else 0.0

    @property
    def en_ratio(self) -> float:
        return round(self.en_tokens / self.total_content_tokens, 3) if self.total_content_tokens else 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "ja_tokens": self.ja_tokens,
            "zh_tokens": self.zh_tokens,
            "en_tokens": self.en_tokens,
            "total_content_tokens": self.total_content_tokens,
            "unresolved_tokens": self.unresolved_tokens,
            "ja_ratio": self.ja_ratio,
            "zh_ratio": self.zh_ratio,
            "en_ratio": self.en_ratio,
        }


@dataclass
class TtsSegment:
    """A single language-tagged span ready for multi-voice TTS or SSML."""

    lang: str  # ja-JP | zh-CN | en-US
    text: str
    bucket: str  # ja | zh | en

    def to_dict(self) -> dict[str, str]:
        return asdict(self)


@dataclass
class ConvertResult:
    """Complete result of converting Japanese text into Trilingual state."""

    source: str
    rendered: str
    natural: str
    ruby: str
    spoken: str
    html: str
    tokens: list[Token]
    stats: StratumStats
    warnings: list[str]
    options: ConvertOptions

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "rendered": self.rendered,
            "natural": self.natural,
            "ruby": self.ruby,
            "spoken": self.spoken,
            "html": self.html,
            "stats": self.stats.to_dict(),
            "warnings": self.warnings,
            "options": asdict(self.options),
            "tokens": [t.to_dict() for t in self.tokens],
        }


@dataclass(frozen=True)
class LintIssue:
    """Single lint finding on a piece of Trilingual text."""

    code: str
    severity: str  # error | warning | info
    span: str
    message: str
    suggestion: str = ""

    def to_dict(self) -> dict[str, str]:
        return asdict(self)


@dataclass
class LintReport:
    """Audit report evaluating whether text cleanly embodies the Trilingual state."""

    text: str
    passed: bool
    score: int
    issues: list[LintIssue]
    ja_hits: int
    zh_hits: int
    en_hits: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "score": self.score,
            "ja_hits": self.ja_hits,
            "zh_hits": self.zh_hits,
            "en_hits": self.en_hits,
            "issues": [issue.to_dict() for issue in self.issues],
        }
