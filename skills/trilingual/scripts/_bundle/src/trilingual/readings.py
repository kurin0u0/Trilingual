"""Optional speech plan. Text conversion and legacy SSML keep their original contracts."""

from __future__ import annotations

import re
from dataclasses import replace

from .lexicon import Lexicon
from .models import ConvertOptions, Stratum, Token
from .segmenter import segment
from .tts import _group_for_tts

# Fold Latin text, digits and the separator in Ａ．Ｓ．Ｒ． one code point at a time.
WIDTH = {ord(c) + 0xFEE0: c for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789."}

# Be conservative with all-caps words. NASA, RAM, SOX and unfamiliar names go to the
# English word reader. Explicit hyphens avoid the English article 'a' in "A S R".
_INITIALISMS = frozenset("""
    AI API ASR CPU CSS CSV DNA FAQ GPU GPT HTML HTTP HTTPS IP IT JSONL
    LLM ML NLP OK PC PDF SDK SOS SQL SSH SSML STT TTS UK UI URL USB UX XML
""".split())
_EN_WORD = re.compile(r"(?<![A-Za-z0-9])(?:[A-Z](?:\.[A-Z])+|[A-Z]{2,5})(?![A-Za-z0-9])")
# A foreign noun followed by は + a negative form of 要る can be
# misread as the verb 入る when the Japanese span is analyzed alone.
_NEED = re.compile(r"^(\s*)は(?=い(?:らな(?:い|く|かった|けれ)|りません))")
_ITSU = re.compile(r"何時(?=も|でも|だって|までも|になく|にも増して|にか(?:[。！？?!]|$))")
_CLOCK = re.compile(r"何時(?=です|でした|でしょう|だ(?:っけ|った|ろう|[。！？?!]|$)|なの|から|まで|ごろ|頃|に|[?？])")
_DEMONSTRATIVE = re.compile(r"[这那](?:[一两三四五六七八九十]?个|些)")
_DURATION = re.compile(r"だけ|ずつ|あたり|につき|かか|で(?:完成|完了|終|でき)")
_END = re.compile(r"[。！？!?,，、.;；:：][」』”\")]*\s*$")

# Phrase readings for Mandarin prose, independent of Japanese lexical meanings.
_MANDARIN_RULES = (
    (re.compile(r"(还)(?=钱|款|债|书|贷|信用卡)|(?<=[偿归返])(还)"), "huán"),
    (re.compile(r"(?:还|又|总|就|都|我|你|他|她|您|我们|你们|他们|今天|明天|现在|这件事)"
                r"(得)(?=去|先|再|把|做|等|走|重新|赶|加班|开会|准备|上班|确认|完成)"), "děi"),
)


def _spell(match: re.Match) -> str:
    word = match[0].replace(".", "")
    return "-".join(word) if word in _INITIALISMS else match[0]


def _context_tokens(text: str, tokens: list[Token]) -> list[Token]:
    """Disambiguate spoken Japanese before grouping, scoped to this occurrence."""
    result = []
    pos = i = 0
    while i < len(tokens):
        t = tokens[i]
        if (t.surface == "何" and t.unresolved and i + 1 < len(tokens)
                and tokens[i + 1].surface == "時" and tokens[i + 1].confidence == "heuristic"
                and (_CLOCK.match(text, pos) or _ITSU.match(text, pos))):
            kana = "いつ" if _ITSU.match(text, pos) else "ナンジ"
            t = Token("何時", Stratum.JA_KUN, "何時", reading_ja=kana)
            i += 1
        elif (t.unresolved and (word := _DEMONSTRATIVE.match(text, pos))
              and all(part.unresolved and len(part.surface) == 1
                      for part in tokens[i:i + len(word[0])])):
            # Only combine unrecognized characters. A lexicon entry takes precedence.
            t = Token(word[0], Stratum.ZH_ONYOMI, word[0], zh_simp=word[0], confidence="heuristic")
            i += len(word[0]) - 1
        elif (t.surface == "晚" and t.unresolved and
              (text[pos-1:pos] in ("昨", "今", "明") or text.startswith("晚上", pos))):
            # Simplified Mandarin 晚 can sit next to a kana particle. Keep 晩 distinct.
            t = replace(t, stratum=Stratum.ZH_ONYOMI, zh_simp="晚", unresolved=False)
        elif (t.surface == "一日" and t.reading_ja == "ついたち" and not text[:pos].endswith("月")
              and (text[:pos].endswith(("あと", "もう", "丸", "たった", "残り"))
                   or _DURATION.match(text, pos + 2))):
            t = replace(t, reading_ja="いちにち")
        result.append(t)
        pos += len(t.surface)
        i += 1
    return result


def _japanese(text: str, follows_word: bool) -> str:
    # Isolated JA spans lose their left context at a language switch. Don't
    # split initial kana in はじめます, へや, はまださん or after a full stop.
    value = _CLOCK.sub("ナンジ", _ITSU.sub("いつ", text))
    if follows_word:
        value = re.sub(r"^(\s*)は(?=まだ(?:です|だ|[、。！？?!]|$)|ナンジ|なんじ)", r"\1は ", value)
        value = re.sub(r"^(\s*)へ(?=は|行|いき|いこう|向|むか|帰|かえ)", r"\1エ ", value)
    return value


def _mandarin_terms(text: str) -> list[dict]:
    # Constrain the matched character only. The rest stays with the phrase reader.
    terms = []
    for pattern, pinyin in _MANDARIN_RULES:
        for match in pattern.finditer(text):
            group = match.lastindex
            terms.append(dict(start=match.start(group), text=match[group], pinyin=pinyin))
    return sorted(terms, key=lambda term: term["start"])


def apply_readings(spans: list[dict]) -> list[dict]:
    """Apply contextual defaults to validated speech spans. Explicit readings win."""
    result = []
    previous = ""
    for span in spans:
        entry = span.copy()
        text = entry["text"].translate(WIDTH)
        if not any(key in entry for key in ("reading", "pinyin", "terms")):
            if entry["bucket"] == "en":
                reading = _EN_WORD.sub(_spell, text)
                unknown = [m[0] for m in _EN_WORD.finditer(text)
                           if m[0].replace(".", "") not in _INITIALISMS]
                if unknown:
                    entry.setdefault("warning", "Check English pronunciation of " + ", ".join(unknown))
            elif entry["bucket"] == "ja":
                dotted = re.search(r"(?:[A-Z]\.){2,}\s*$", previous)
                continues = bool(previous.strip()) and (not _END.search(previous) or bool(dotted))
                reading = _japanese(text, continues)
                switched = continues and result[-1]["bucket"] in ("en", "zh")
                if switched and _NEED.match(text):
                    reading = _NEED.sub(r"\1は ", reading, count=1)
                    entry.setdefault("warning", "Assuming は + 要る after a language switch. Check if 入る was intended.")
                elif switched and re.match(r"^\s*は(?:どれ|けさ(?:です|でした|だ|[。！？?!]|$))", text):
                    reading = re.sub(r"^(\s*)は", r"\1わ ", reading, count=1)
                elif switched and re.fullmatch(r"\s*は\s*[。！？.?!…]+[」』”\")]*\s*", text):
                    # Cutlet treats an isolated は？ as the interjection ha.
                    reading = text.replace("は", "わ", 1)
            else:
                reading = text
                terms = _mandarin_terms(text)
                if terms:
                    entry["terms"] = terms
            if reading != text:
                entry["reading"] = reading
        result.append(entry)
        previous = text
    return result


def to_reading_plan(text: str, options: ConvertOptions | None = None,
                    lexicon: Lexicon | None = None) -> list[dict]:
    """Keep source positions, word readings and punctuation through language switches."""
    opts = options or ConvertOptions()
    opts.validate()
    # Fold only word-internal apostrophes before tokenization. Both substitutions
    # preserve character positions, so surface slices still use the original text.
    normalized = re.sub(r"(?<=[A-Za-z])[’‘](?=[A-Za-z])", "'", text.translate(WIDTH))
    tokens = _context_tokens(normalized, segment(normalized, options=opts, lexicon=lexicon))
    spans = []
    cursor = 0
    for speech, members in _group_for_tts(tokens):
        source = "".join(t.surface for t in members)
        end = cursor + len(source)
        if normalized[cursor:end] != source:
            raise ValueError("Lexicon parts do not match the source text.")
        entry = dict(speech.to_dict(), surface=text[cursor:end], source_start=cursor, source_end=end)
        cursor = end
        unresolved = [t.surface for t in members if t.unresolved]
        if unresolved:
            entry["warning"] = "Check the pronunciation of " + ", ".join(unresolved)
        if speech.bucket == "zh":
            terms = []
            offset = 0
            for token in members:
                chunk = token.zh_simp or token.output
                # A character-by-character guess such as 银行 = yínxíng must
                # not overrule the Mandarin phrase reader (yínháng).
                if token.pinyin and token.confidence == "lexicon":
                    terms.append(dict(start=offset, text=chunk, pinyin=token.pinyin))
                offset += len(chunk)
            if terms:
                entry["terms"] = terms
        spans.append(entry)
    if cursor != len(text):
        raise ValueError("Incomplete source positions. Check the lexicon parts.")
    if (len(spans) == 1 and "ついたち" in spans[0]["text"]
            and normalized.strip(' \t\r\n　。！？，、.,!?「」『』（）()“”"') == "一日"):
        spans[0]["warning"] = "一日 defaults to ついたち (first of the month). A duration is いちにち."
    return apply_readings(spans)
