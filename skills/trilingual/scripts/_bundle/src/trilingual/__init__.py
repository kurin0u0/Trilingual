"""Trilingual: Japanese grammar + Chinese on'yomi + English katakana."""

from .converter import convert
from .lexicon import Lexicon, get_default_lexicon
from .linter import lint
from .models import ConvertOptions, ConvertResult, LintIssue, LintReport, Stratum, StratumStats, Token, TtsSegment
from .segmenter import segment
from .readings import to_reading_plan
from .tts import to_ssml, to_tts_segments

__version__ = "0.2.0"

__all__ = [
    "__version__",
    "ConvertOptions",
    "ConvertResult",
    "Lexicon",
    "LintIssue",
    "LintReport",
    "Stratum",
    "StratumStats",
    "Token",
    "TtsSegment",
    "convert",
    "get_default_lexicon",
    "lint",
    "segment",
    "to_reading_plan",
    "to_ssml",
    "to_tts_segments",
]
