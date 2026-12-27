"""Multi-voice TTS segment exporter and W3C SSML generator for Trilingual speech."""

from __future__ import annotations

from xml.sax.saxutils import escape as xml_escape

from .converter import convert
from .lexicon import Lexicon
from .models import ConvertOptions, Stratum, Token, TtsSegment

_LANG_MAP = {
    "ja": "ja-JP",
    "zh": "zh-CN",
    "en": "en-US",
}


def _flatten_for_tts(tokens: list[Token]) -> list[tuple[str, str]]:
    """Expand mixed-reading tokens into atomic (bucket, spoken_text) pairs."""
    pairs: list[tuple[str, str]] = []
    for tok in tokens:
        if tok.stratum == Stratum.MIXED_READING and tok.subtokens:
            for st in tok.subtokens:
                bucket = st.stratum.language_bucket
                text = st.output if bucket == "zh" else (st.reading_ja or st.output)
                pairs.append((bucket, text))
            continue
        bucket = tok.stratum.language_bucket
        if bucket == "ja":
            # Prefer kana reading for jukujikun/kun so Japanese TTS never guesses on'yomi
            text = tok.reading_ja if tok.stratum == Stratum.JA_JUKUJIKUN and tok.reading_ja else tok.output
            pairs.append(("ja", text))
        elif bucket == "zh":
            pairs.append(("zh", tok.zh_simp or tok.output))
        elif bucket == "en":
            pairs.append(("en", tok.en or tok.output))
        else:
            pairs.append(("punct", tok.output))
    return pairs


def to_tts_segments(
    text: str,
    options: ConvertOptions | None = None,
    lexicon: Lexicon | None = None,
) -> list[TtsSegment]:
    """Produce merged consecutive language-tagged spans ready for multi-voice TTS."""
    result = convert(text, options=options, lexicon=lexicon)
    raw_pairs = _flatten_for_tts(result.tokens)

    segments: list[TtsSegment] = []
    for bucket, chunk in raw_pairs:
        if not chunk:
            continue
        if bucket == "punct":
            if segments:
                segments[-1].text += chunk
            else:
                segments.append(TtsSegment(lang=_LANG_MAP["ja"], text=chunk, bucket="ja"))
            continue

        lang = _LANG_MAP[bucket]
        if segments and segments[-1].bucket == bucket:
            if bucket == "en" and not segments[-1].text.endswith(" ") and not chunk.startswith(" "):
                segments[-1].text += " " + chunk
            else:
                segments[-1].text += chunk
        else:
            segments.append(TtsSegment(lang=lang, text=chunk, bucket=bucket))
    return segments


def to_ssml(
    text: str,
    options: ConvertOptions | None = None,
    lexicon: Lexicon | None = None,
    rate: str = "100%",
) -> str:
    """Export standards-compliant W3C SSML switching ja-JP, zh-CN, and en-US seamlessly."""
    segments = to_tts_segments(text, options=options, lexicon=lexicon)
    inner_parts: list[str] = []
    for seg in segments:
        escaped = xml_escape(seg.text)
        inner_parts.append(f'<lang xml:lang="{seg.lang}">{escaped}</lang>')
    body = "".join(inner_parts)
    if rate != "100%":
        body = f'<prosody rate="{xml_escape(rate)}">{body}</prosody>'
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="ja-JP">\n'
        f"  {body}\n"
        "</speak>"
    )
