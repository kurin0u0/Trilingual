"""Multi-voice TTS segment exporter and W3C SSML generator for Trilingual speech."""

from __future__ import annotations

import re
from collections.abc import Iterator
from xml.sax.saxutils import escape as xml_escape

from .segmenter import segment
from .lexicon import Lexicon
from .models import ConvertOptions, Stratum, Token, TtsSegment

_RATE = re.compile(r"(?:[+-]?[0-9]+(?:\.[0-9]+)?%|x-slow|slow|medium|fast|x-fast|default)")
_INVALID_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")

_LANG_MAP = {
    "ja": "ja-JP",
    "zh": "zh-CN",
    "en": "en-US",
}


def _flatten_for_tts(tokens: list[Token]) -> Iterator[tuple[Token, str, str]]:
    """Expand mixed-reading tokens into atomic (token, bucket, spoken_text) triples."""
    for token in tokens:
        for part in token.subtokens or [token]:
            # An unresolved loanword still contains Japanese text, not an English translation.
            if part.unresolved and part.stratum == Stratum.EN_KATAKANA:
                yield part, "ja", part.surface
                continue
            bucket = part.stratum.language_bucket
            # Voice input is independent of the display script.
            reading = {"ja": part.reading_ja, "zh": part.zh_simp, "en": part.en}.get(bucket)
            yield part, bucket, reading or part.output


def to_tts_segments(
    text: str,
    options: ConvertOptions | None = None,
    lexicon: Lexicon | None = None,
) -> list[TtsSegment]:
    """Produce merged consecutive language-tagged spans ready for multi-voice TTS."""
    opts = options or ConvertOptions()
    opts.validate()
    tokens = segment(text, options=opts, lexicon=lexicon)
    return [span for span, _ in _group_for_tts(tokens)]


def _group_for_tts(tokens: list[Token]) -> Iterator[tuple[TtsSegment, list[Token]]]:
    """Keep the originating morphemes for callers that also need pronunciation hints."""
    members: list[Token] = []
    current = None  # Give opening quotes and spaces to the first spoken language.
    pieces: list[str] = []
    for part, bucket, chunk in _flatten_for_tts(tokens):
        if not chunk:
            continue
        if bucket != "punct" and bucket != current:
            if current and pieces:
                yield TtsSegment(lang=_LANG_MAP[current], text="".join(pieces), bucket=current), members
                pieces.clear()
                members = []
            current = bucket
        elif bucket == "en" and pieces and not pieces[-1][-1].isspace() and not chunk[0].isspace():
            pieces.append(" ")
        pieces.append(chunk)
        members.append(part)
    if pieces:
        current = current or "ja"
        yield TtsSegment(lang=_LANG_MAP[current], text="".join(pieces), bucket=current), members


def to_ssml(
    text: str,
    options: ConvertOptions | None = None,
    lexicon: Lexicon | None = None,
    rate: str = "100%",
) -> str:
    """Export standards-compliant W3C SSML switching ja-JP, zh-CN, and en-US seamlessly."""
    if not _RATE.fullmatch(rate):
        raise ValueError("Invalid SSML rate. Use a percentage (95%) or a speed such as slow.")
    segments = to_tts_segments(text, options=options, lexicon=lexicon)
    inner_parts: list[str] = []
    for seg in segments:
        if _INVALID_XML.search(seg.text):
            raise ValueError("Speech text contains characters forbidden in XML 1.0.")
        escaped = xml_escape(seg.text)
        inner_parts.append(f'<lang xml:lang="{seg.lang}">{escaped}</lang>')
    body = "".join(inner_parts)
    if rate != "100%":
        body = f'<prosody rate="{rate}">{body}</prosody>'
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="ja-JP">\n'
        f"  {body}\n"
        "</speak>"
    )
