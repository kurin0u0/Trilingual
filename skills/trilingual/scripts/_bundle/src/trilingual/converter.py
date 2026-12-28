"""Trilingual converter and multi-format renderer (natural, ruby, spoken, breakdown, html, json)."""

from __future__ import annotations

import html as html_lib
import json
import re

from .lexicon import Lexicon, get_default_lexicon
from .models import ConvertOptions, ConvertResult, Stratum, StratumStats, Token
from .segmenter import segment

_LATIN_CHARS = r"A-Za-z0-9āáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜüĀÁǍÀĒÉĚÈĪÍǏÌŌÓǑÒŪÚǓÙǕǗǙǛ"
_ASCII_WORD_RE = re.compile(rf"^(?:\*\*)?[{_LATIN_CHARS}]")
_ASCII_END_RE = re.compile(rf"[{_LATIN_CHARS}](?:\*\*)?$")
_CJK_OR_KANA_RE = re.compile(r"[\u3040-\u30FF\u3400-\u9FFF]")


def _needs_space(prev_text: str, next_text: str, space_en: bool) -> bool:
    """Insert a single clean ASCII space between English/pinyin runs and adjacent CJK/Latin words."""
    if not space_en or not prev_text or not next_text:
        return False
    prev_ch = prev_text[-1]
    next_ch = next_text[0]
    if prev_ch.isspace() or next_ch.isspace():
        return False
    # Never insert spaces adjacent to CJK punctuation
    if prev_ch in "、。，．！？「」『』（）【】・：；" or next_ch in "、。，．！？「」『』（）【】・：；":
        return False
    prev_latin = bool(_ASCII_END_RE.search(prev_text))
    next_latin = bool(_ASCII_WORD_RE.search(next_text))
    prev_cjk = bool(_CJK_OR_KANA_RE.match(prev_ch))
    next_cjk = bool(_CJK_OR_KANA_RE.match(next_ch))
    if prev_latin and next_latin:
        return True
    if (prev_latin and next_cjk) or (prev_cjk and next_latin):
        return True
    return False


def _join_pieces(pieces: list[str], space_en: bool) -> str:
    out: list[str] = []
    for piece in pieces:
        if not piece:
            continue
        if out and _needs_space(out[-1], piece, space_en):
            out.append(" ")
        out.append(piece)
    return "".join(out)


def _render_natural(tokens: list[Token], options: ConvertOptions) -> str:
    pieces: list[str] = []
    for tok in tokens:
        if tok.stratum == Stratum.MIXED_READING and tok.subtokens:
            for st in tok.subtokens:
                if options.pinyin == "inline" and st.pinyin:
                    pieces.append(f"{st.output}({st.pinyin})")
                else:
                    pieces.append(st.output)
        elif options.pinyin == "inline" and tok.stratum in (Stratum.ZH_ONYOMI, Stratum.ZH_FALSE_FRIEND) and tok.pinyin:
            pieces.append(f"{tok.output}({tok.pinyin})")
        else:
            pieces.append(tok.output)
    return _join_pieces(pieces, options.space_en)


def _render_ruby(tokens: list[Token], options: ConvertOptions) -> str:
    pieces: list[str] = []
    for tok in tokens:
        if tok.stratum == Stratum.MIXED_READING and tok.subtokens:
            part_str = []
            for st in tok.subtokens:
                if st.stratum == Stratum.ZH_ONYOMI and st.pinyin:
                    part_str.append(f"{st.output}[{st.pinyin}]")
                else:
                    part_str.append(st.output)
            pieces.append("".join(part_str))
        elif tok.stratum in (Stratum.ZH_ONYOMI, Stratum.ZH_FALSE_FRIEND) and tok.pinyin:
            pieces.append(f"{tok.output}[{tok.pinyin}]")
        elif tok.stratum in (Stratum.EN_KATAKANA, Stratum.EN_WASEI) and not tok.unresolved:
            pieces.append(f"**{tok.output}**")
        else:
            pieces.append(tok.output)
    return _join_pieces(pieces, options.space_en)


def _render_spoken(tokens: list[Token], options: ConvertOptions) -> str:
    """Teleprompter script designed to be read aloud directly in Trilingual flow."""
    pieces: list[str] = []
    for tok in tokens:
        if tok.stratum == Stratum.MIXED_READING and tok.subtokens:
            for st in tok.subtokens:
                if st.stratum == Stratum.ZH_ONYOMI and st.pinyin:
                    pieces.append(st.pinyin)
                else:
                    pieces.append(st.reading_ja or st.output)
        elif tok.stratum in (Stratum.ZH_ONYOMI, Stratum.ZH_FALSE_FRIEND) and tok.pinyin:
            pieces.append(tok.pinyin)
        elif tok.stratum in (Stratum.JA_JUKUJIKUN, Stratum.JA_KUN) and tok.reading_ja:
            pieces.append(tok.reading_ja)
        else:
            pieces.append(tok.output)
    return _join_pieces(pieces, True)


def _render_html(tokens: list[Token], options: ConvertOptions) -> str:
    pieces: list[str] = []
    prev_plain = ""
    for tok in tokens:
        if tok.stratum == Stratum.MIXED_READING and tok.subtokens:
            chunk = []
            plain = ""
            for st in tok.subtokens:
                esc = html_lib.escape(st.output)
                if st.stratum == Stratum.ZH_ONYOMI and st.pinyin:
                    py = html_lib.escape(st.pinyin)
                    chunk.append(f'<ruby class="tri-zh">{esc}<rt>{py}</rt></ruby>')
                else:
                    chunk.append(f'<span class="tri-ja">{esc}</span>')
                plain += st.output
            rendered_tok = f'<span class="tri-mixed" title="{html_lib.escape(tok.note)}">{"".join(chunk)}</span>'
            plain_tok = plain
        elif tok.stratum in (Stratum.ZH_ONYOMI, Stratum.ZH_FALSE_FRIEND):
            cls = "tri-zh tri-ff" if tok.stratum == Stratum.ZH_FALSE_FRIEND else "tri-zh"
            esc = html_lib.escape(tok.output)
            title = f' title="{html_lib.escape(tok.note)}"' if tok.note else ""
            if tok.pinyin:
                py = html_lib.escape(tok.pinyin)
                rendered_tok = f'<ruby class="{cls}"{title}>{esc}<rt>{py}</rt></ruby>'
            else:
                rendered_tok = f'<span class="{cls}"{title}>{esc}</span>'
            plain_tok = tok.output
        elif tok.stratum in (Stratum.EN_KATAKANA, Stratum.EN_WASEI):
            cls = "tri-en tri-unresolved" if tok.unresolved else "tri-en"
            title = f' title="{html_lib.escape(tok.note)}"' if tok.note else ""
            rendered_tok = f'<span class="{cls}"{title}>{html_lib.escape(tok.output)}</span>'
            plain_tok = tok.output
        elif tok.stratum == Stratum.PUNCT:
            rendered_tok = html_lib.escape(tok.output)
            plain_tok = tok.output
        else:
            cls = "tri-ja"
            title = f' title="{html_lib.escape(tok.note)}"' if tok.note else ""
            rendered_tok = f'<span class="{cls}"{title}>{html_lib.escape(tok.output)}</span>'
            plain_tok = tok.output

        if prev_plain and _needs_space(prev_plain, plain_tok, options.space_en):
            pieces.append(" ")
        pieces.append(rendered_tok)
        prev_plain = plain_tok
    return "".join(pieces)


def _compute_stats(tokens: list[Token]) -> StratumStats:
    stats = StratumStats()
    for tok in tokens:
        if tok.stratum == Stratum.PUNCT:
            continue
        if tok.stratum == Stratum.MIXED_READING and tok.subtokens:
            for st in tok.subtokens:
                b = st.stratum.language_bucket
                if b == "ja":
                    stats.ja_tokens += 1
                elif b == "zh":
                    stats.zh_tokens += 1
                elif b == "en":
                    stats.en_tokens += 1
                stats.total_content_tokens += 1
            continue
        b = tok.stratum.language_bucket
        if b == "ja":
            stats.ja_tokens += 1
        elif b == "zh":
            stats.zh_tokens += 1
        elif b == "en":
            stats.en_tokens += 1
        stats.total_content_tokens += 1
        if tok.unresolved:
            stats.unresolved_tokens += 1
    return stats


def _render_breakdown(
    source: str,
    natural: str,
    ruby: str,
    spoken: str,
    tokens: list[Token],
    stats: StratumStats,
    warnings: list[str],
) -> str:
    lines = [
        "### Trilingual Breakdown",
        "",
        f"- **Source (JA):** {source}",
        f"- **Natural:** {natural}",
        f"- **Ruby:** {ruby}",
        f"- **Spoken:** {spoken}",
        f"- **Balance:** JA {stats.ja_ratio:.0%} · ZH {stats.zh_ratio:.0%} · EN {stats.en_ratio:.0%} "
        f"({stats.total_content_tokens} content tokens)",
        "",
        "| Original | Stratum | Output | Reading / Pinyin | Note |",
        "| --- | --- | --- | --- | --- |",
    ]
    for tok in tokens:
        if tok.stratum == Stratum.PUNCT and not tok.surface.strip():
            continue
        reading = tok.pinyin or tok.reading_ja or "—"
        note = tok.note or "—"
        lines.append(
            f"| {tok.surface} | `{tok.stratum.value}` | {tok.output} | {reading} | {note} |"
        )
    if warnings:
        lines.append("")
        lines.append("#### Notes & Warnings")
        for w in warnings:
            lines.append(f"- {w}")
    return "\n".join(lines)


def convert(
    text: str,
    options: ConvertOptions | None = None,
    lexicon: Lexicon | None = None,
) -> ConvertResult:
    """Convert Japanese text into Trilingual state across all representations."""
    opts = options or ConvertOptions()
    opts.validate()
    lex = lexicon or get_default_lexicon()

    tokens = segment(text, options=opts, lexicon=lex)
    stats = _compute_stats(tokens)

    warnings: list[str] = []
    if text.strip() == "一日":
        warnings.append("Ambiguous 一日: ついたち (first of the month) or いちにち (one day). Confirm the context.")
    for tok in tokens:
        if tok.unresolved:
            warnings.append(f"Unresolved token '{tok.surface}' ({tok.stratum.value}): {tok.note or 'add to lexicon or resolve with LLM'}")
        elif tok.stratum == Stratum.ZH_FALSE_FRIEND:
            warnings.append(f"False friend '{tok.surface}': {tok.note}")

    natural = _render_natural(tokens, opts)
    ruby = _render_ruby(tokens, opts)
    spoken = _render_spoken(tokens, opts)
    html_out = _render_html(tokens, opts)

    if opts.format == "natural":
        rendered = natural
    elif opts.format == "ruby":
        rendered = ruby
    elif opts.format == "spoken":
        rendered = spoken
    elif opts.format == "html":
        rendered = html_out
    elif opts.format == "breakdown":
        rendered = _render_breakdown(text, natural, ruby, spoken, tokens, stats, warnings)
    else:
        # The embedded JSON field is a human-readable result, never a recursive payload.
        rendered = natural

    result = ConvertResult(
        source=text,
        rendered=rendered,
        natural=natural,
        ruby=ruby,
        spoken=spoken,
        html=html_out,
        tokens=tokens,
        stats=stats,
        warnings=warnings,
        options=opts,
    )
    if opts.format == "json":
        result.rendered = json.dumps(result.to_dict(), ensure_ascii=False, indent=2)
    return result
