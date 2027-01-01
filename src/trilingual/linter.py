"""Linter and quality auditor for Trilingual text (human or AI-generated)."""

from __future__ import annotations

import re
from collections.abc import Collection, Iterator

from .lexicon import Lexicon, get_default_lexicon
from .models import ConvertOptions, LintIssue, LintReport, Stratum
from .segmenter import (
    CARVE_RE, COMPOUND_BOUNDARY_RE, KATA_RUN_RE, MEAL_VERB_RE, NATIVE_ACTION_RE, PER_PERSON_RE,
    REVIEW_PREDICATE_RE, REVIEW_PREDICATE_STEMS,
    compound_continuation, extended_kango, has_s_verb_ending, is_person_ordinal, make_mixed_token, segment, segment_katakana,
)

_HIRA_RE = re.compile(r"[\u3041-\u3096]")
_CJK_RE = re.compile(r"[\u4E00-\u9FFF]")
_LATIN_WORD_RE = re.compile(r"\b[A-Za-z][A-Za-z'-]{1,}\b")
_JA_GRAMMAR_RE = re.compile(
    r"(?:は|が|を|に|で|と|の|も|へ|から|まで|けど|のに|ので|です|ます|する|して|した|しない|できる|だった|ている|てる|ちゃう|かな|じゃん|だよね|ですね|ですよ|ながら|すれば|なら|ない|だ|人[ \t　]?当り"
    # 書け is imperative. A colloquial volitional can drop う. Require a matching
    # stem and a sentence end so a bare こ or そ cannot pass as a verb.
    r"|(?:書[けこ]|[外表]そ)(?=$|[。．.!?！？…」』])"
    r"|(?<=[\u3400-\u4DBF\u4E00-\u9FFF])[うくぐすつぬぶむるいたて])"
)
# Pattern matching explicit pinyin annotations like 今日(jīnrì) or 部屋[bùwū]
_PINYIN_ANNO_RE = re.compile(
    r"([\u4E00-\u9FFF]{1,4})\s*[\(\[（]([a-zA-Zāáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜü'\s]+)[\)\]）]"
)
_ANNOTATION_START_RE = re.compile(r"\s*[(\[（<]")


def _mixed_annotations(text: str, lex: Lexicon) -> list[str]:
    """Recognize exact, fully annotated compounds in either display script."""
    forms: set[str] = set()
    for left, right in ("()", "[]"):
        if text.count(left) < 2:
            continue
        for script in ("simplified", "shinjitai"):
            opts = ConvertOptions(script=script, mixed="literal-on")
            for surface, entry in lex.mixed_readings.items():
                parts = make_mixed_token(surface, entry, opts).subtokens
                # Validate recipient suffixes at their exact positions below.
                # A literal-on prefix must never mask the 人 in 人混み.
                if parts and parts[-1].surface in ("人", "人数"):
                    continue
                if sum(bool(p.pinyin) for p in parts) < 2:
                    continue
                word = "".join(
                    f"{p.output}{left}{p.pinyin}{right}" if p.pinyin else p.output
                    for p in parts
                )
                forms.add(word)
    # Check 土曜日中 before its shorter prefix 土曜日 in either notation.
    return sorted(forms, key=len, reverse=True)


def _longest_matches(text: str, words: Collection[str], lex: Lexicon) -> Iterator[re.Match[str]]:
    """Match whole entries left to right, preferring 会議中 over its prefix 会議."""
    present = sorted((w for w in words if w and w in text), key=len, reverse=True)
    if present:
        patterns = []
        for word in present:
            suffix = len(word) >= 3 and COMPOUND_BOUNDARY_RE.search(word) and word[:-1] in words
            boundary = rf"(?!{compound_continuation(word, lex).pattern})" if suffix else ""
            patterns.append(re.escape(word) + boundary)
        yield from re.finditer("|".join(patterns), text)


def lint(text: str, lexicon: Lexicon | None = None) -> LintReport:
    """Audit text claiming to be in Trilingual state and compute a flow score (0-100)."""
    lex = lexicon or get_default_lexicon()
    issues: list[LintIssue] = []

    stripped = text.strip()
    if not stripped:
        return LintReport(
            text=text,
            passed=False,
            score=0,
            issues=[LintIssue("EMPTY_INPUT", "error", "", "Input text is empty.")],
            ja_hits=0,
            zh_hits=0,
            en_hits=0,
        )

    # 1. Check Japanese grammatical backbone (Rule #1: 日本語の文法はそのままで)
    grammar_text = _PINYIN_ANNO_RE.sub(r"\1", stripped)
    ja_grammar_matches = _JA_GRAMMAR_RE.findall(grammar_text)
    hira_count = len(_HIRA_RE.findall(stripped))
    ja_hits = len(ja_grammar_matches)
    if ja_hits == 0 and hira_count < 2:
        issues.append(
            LintIssue(
                code="MISSING_JA_BACKBONE",
                severity="error",
                span=stripped[:40],
                message="No Japanese grammatical backbone detected (particles, auxiliaries, or hiragana inflections).",
                suggestion="Keep Japanese sentence structure, particles (は/が/を/に/で/と), and verb/copula endings (する/です/ます/けど).",
            )
        )

    # 2. Detect leaked katakana loanwords that should have been converted to English
    options = ConvertOptions()
    for m in KATA_RUN_RE.finditer(stripped):
        parts = segment_katakana(m, lex, options)
        if not any(part.en for part in parts):
            continue
        word = m.group()
        replacement = " ".join(part.output for part in parts)
        issues.append(
            LintIssue(
                code="LEAKED_KATAKANA_LOANWORD",
                severity="error",
                span=word,
                message=f"Katakana loanword '{word}' was not converted to English.",
                suggestion=f"Replace '{word}' with '{replacement}'.",
            )
        )

    # 3. Detect jukujikun or kun'yomi wrongly annotated with Mandarin Pinyin (e.g., 今日(jīnrì), 部屋[bùwū])
    # Check clock 時, activity 中, vessel 船 and recipient 人 in context.
    # Standalone 時 (とき), 中 (なか) and 人 (ひと) do not take Mandarin.
    on_readings = {}
    recipients = {}
    headcounts = {}
    population = {}
    # A pinyin annotation must not consume the native stem in 数えて or 長く.
    native_stems = {}
    method_suffixes = set()
    if grammar_text != stripped:
        end = 0
        # Recover native stems in e.g. 报告书[bàogàoshū]いちゃまずい
        # and 洋服见[jiàn]ない without moving annotation spans.
        reading_text = re.sub(r"(服装?)见", r"\1見", grammar_text)
        reading_text = re.sub(r"书(?=[ぁ-ゖ])", "書", reading_text).replace("翌日发", "翌日発")
        for token in segment(reading_text, options, lex):
            end += len(token.surface)
            if token.surface.endswith("人口") and token.pinyin:
                population[end - 1] = ""  # 人 cannot take an annotation by itself.
                population[end] = token.pinyin
            elif token.surface.endswith("人") and PER_PERSON_RE.match(reading_text, end - len(token.surface)):
                headcounts[end] = token.pinyin
            elif ((token.surface.endswith("時") and token.surface[:-1].isdecimal())
                    or (token.surface == "中" and token.pinyin)):
                on_readings[end - 1] = token.pinyin
            elif (token.surface.endswith("船") and token.pinyin and "船" in lex.kanji_chars
                  and token.pinyin.endswith(lex.kanji_chars["船"][1])):
                on_readings[end - 1] = lex.kanji_chars["船"][1]
            elif token.surface == "力" and token.pinyin == "lì" and token.reading_ja == "りき":
                on_readings[end - 1] = token.pinyin
            elif token.surface.endswith("方") and token.reading_ja.endswith("かた"):
                method_suffixes.add(end - 1)
            elif token.stratum == Stratum.JA_KUN and len(token.surface) == 1:
                if (token.reading_ja == "さま"
                        or (token.reading_ja and (token.surface in REVIEW_PREDICATE_STEMS or token.surface in ("力", "位", "見", "刻")))
                        or (not token.unresolved and NATIVE_ACTION_RE.match(reading_text, end - 1))):
                    native_stems[end] = token
            elif token.subtokens:
                suffix = token.subtokens[-1]
                if suffix.surface in ("人", "人数") and suffix.pinyin:
                    # An annotation after just 人 in 人数 is incomplete.
                    for pos in range(end - len(suffix.surface) + 1, end + 1):
                        recipients[pos] = suffix
    annotation_length = 0
    forms = _mixed_annotations(stripped, lex)
    mixed_end = 0
    for m in _PINYIN_ANNO_RE.finditer(stripped):
        word_start = m.start() - annotation_length
        annotation_length += len(m[0]) - len(m[1])
        kanji_word, anno = m.group(1), m.group(2).strip()
        # The annotation regex sees 受取人, but just 人 after 受け取り.
        word_end = word_start + len(kanji_word)
        # The annotation may include an unannotated 方 before the
        # next word, e.g. 書き方正解[zhèngjiě]. Do not read 方 as fāng.
        if word_end in population:
            if not population[word_end] or anno != population[word_end]:
                issues.append(LintIssue(
                    code="WRONG_JUKUJIKUN_PINYIN", severity="error", span=m.group(0),
                    message="Read 人口 as one word before the headcount.",
                ))
            continue
        if word_end in headcounts:
            expected = headcounts[word_end]
            if not expected or anno != expected:
                issues.append(LintIssue(
                    code="WRONG_JUKUJIKUN_PINYIN", severity="error", span=m.group(0),
                    message=f"Read the whole headcount as {expected}." if expected else
                            "Keep the native reading of 一人 or 二人 without pinyin.",
                ))
            continue
        if word_start in method_suffixes and anno.startswith("fāng") and not kanji_word.startswith("方方"):
            issues.append(LintIssue(
                code="WRONG_JUKUJIKUN_PINYIN", severity="error", span=m.group(0),
                message="Keep the suffix 方 in Japanese (かた).",
            ))
            continue
        # The final character may start 長生き, 数日, or another word.
        if (kanji_word in ("審査員長", "审查员长", "審査員数", "审查员数", "審査数", "审查数")
                and (compound_continuation(kanji_word, lex).match(grammar_text, word_end)
                     or REVIEW_PREDICATE_RE.match(("数" if kanji_word.endswith("数") else "長") + grammar_text[word_end:]))):
            issues.append(LintIssue(
                code="WRONG_JUKUJIKUN_PINYIN", severity="error", span=m.group(0),
                message="The final character starts the next word. Annotate the preceding term separately.",
            ))
            continue
        if kanji_word.endswith("力") and on_readings.get(word_end - 1) == "lì" and anno != "lì":
            issues.append(LintIssue(
                code="WRONG_JUKUJIKUN_PINYIN", severity="error", span=m.group(0),
                message="Annotate the verb stem 力 separately as 力[lì].",
            ))
            continue
        if word_end in native_stems:
            stem = native_stems[word_end]
            issues.append(LintIssue(
                code="WRONG_JUKUJIKUN_PINYIN", severity="error", span=m.group(0),
                message=f"'{stem.surface}' takes a native Japanese reading here.",
                suggestion=f"Keep '{stem.surface}' in Japanese" + (f" ({stem.reading_ja})." if stem.reading_ja else "."),
            ))
            continue
        suffix = recipients.get(word_end)
        # 人数[rénshù] must not consume the 数 in 受取人 + 数学.
        if not suffix and kanji_word.endswith("人数"):
            suffix = recipients.get(word_end - 1)
        if suffix:
            if not kanji_word.endswith(suffix.surface) or anno != suffix.pinyin:
                issues.append(LintIssue(
                    code="WRONG_JUKUJIKUN_PINYIN",
                    severity="error",
                    span=m.group(0),
                    message=f"The recipient suffix {suffix.surface} takes Mandarin {suffix.pinyin}.",
                    suggestion=f"Annotate the whole suffix as {suffix.surface}[{suffix.pinyin}].",
                ))
            continue
        if m.start() < mixed_end:
            continue
        # Match only at the start of a complete annotation. For example, 朝
        # inside 今朝[zhāo] must not hide an incorrect reading of 今朝.
        form = next((word for word in forms if stripped.startswith(word, m.start())), None)
        if form:
            mixed_end = m.start() + len(form)
            continue
        # This contextual mixed word is not a static 名目 lexicon entry.
        # Only the converter's complete literal-on pair licenses 目[mù].
        if (kanji_word == "目" and is_person_ordinal(grammar_text, word_start - 1)
                and stripped.endswith(("名[míng]目[mù]", "名(míng)目(mù)"), 0, m.end())):
            continue
        if kanji_word.endswith("名目") and is_person_ordinal(grammar_text, word_end - 2):
            kanji_word = "目"  # No separate reading on 名, so the pair is incomplete.
        if kanji_word == "訳" and anno == "yì" and has_s_verb_ending(stripped, m.end()):
            continue
        if kanji_word in ("時", "中", "船") and on_readings.get(word_start) == anno:
            continue
        # Without a recipient at this position, 人 belongs to the next word.
        if kanji_word == "受取人":
            kanji_word = "人"
        if kanji_word in lex.jukujikun_kun:
            entry = lex.jukujikun_kun[kanji_word]
            issues.append(
                LintIssue(
                    code="WRONG_JUKUJIKUN_PINYIN",
                    severity="error",
                    span=m.group(0),
                    message=f"'{kanji_word}' is {entry.get('kind', 'kun/jukujikun')} ({entry.get('reading', '')}), not on'yomi; do not read it in Chinese ('{anno}').",
                    suggestion=f"Keep '{kanji_word}' in Japanese ({entry.get('reading', '')}).",
                )
            )

    # 4. Warn once per unannotated Shinjitai kango with a distinct Simplified form.
    unannotated = set()
    # Skip internal overlaps such as 文書 in 注文書 and 注文 + 書いた.
    for m in _longest_matches(stripped, lex.kango_onyomi.keys() | lex.false_friends.keys(), lex):
        word = m.group()
        if word == "時刻" and CARVE_RE.match(stripped, m.start()):
            continue
        if (len(word) >= 3 and word[:-1] in lex.kango_onyomi
                and REVIEW_PREDICATE_RE.match(stripped, m.end() - 1)):
            word = word[:-1]
        # 配達料[pèidáliào] covers the entire word, including 配達.
        if (len(word) >= 2 and word == m.group() and _ANNOTATION_START_RE.match(stripped, m.end() + 1)
                and extended_kango(stripped, m.start(), stripped[m.start():m.end() + 1], lex, options)):
            continue
        if not _ANNOTATION_START_RE.match(stripped, m.start() + len(word)):
            unannotated.add(word)
    for surface, entry in lex.kango_onyomi.items():
        if len(surface) >= 2 and surface != entry["zh_simp"] and surface in unannotated:
            issues.append(
                LintIssue(
                    code="SHINJITAI_UNANNOTATED_KANGO",
                    severity="warning",
                    span=surface,
                    message=f"On'yomi kango '{surface}' appears in Japanese Shinjitai without Pinyin annotation.",
                    suggestion=f"Use Simplified '{entry['zh_simp']}' or annotate as '{surface}[{entry['pinyin']}]' so readers hear the Chinese reading.",
                )
            )

    # 5. Gentle info notes on false friends present in literal mode
    forms = lex.false_friends.keys() | {entry["literal_zh"] for entry in lex.false_friends.values()}
    matched = set()
    for match in _longest_matches(stripped, forms, lex):
        word = match.group()
        # 注文書いた is 注文 + 書いた. Explain the order, not a form.
        if word[:-1] in forms and REVIEW_PREDICATE_RE.match(stripped, match.end() - 1):
            word = word[:-1]
        matched.add(word)
    for surface, entry in lex.false_friends.items():
        lit = entry["literal_zh"]
        if (lit in matched or surface in matched) and lit != entry["semantic_zh"]:
            span = lit if lit in matched else surface
            issues.append(
                LintIssue(
                    code="FALSE_FRIEND_NOTE",
                    severity="info",
                    span=span,
                    message=f"False friend '{span}' (JP means '{entry['jp_meaning_en']}'; semantic CN: '{entry['semantic_zh']}').",
                    suggestion="Fine in literal mode; swap to semantic Chinese if targeting clarity for Chinese listeners.",
                )
            )

    # 6. Estimate ZH and EN stratum presence
    zh_hits = 0
    kango_text = CARVE_RE.sub(" ", MEAL_VERB_RE.sub(" ", stripped))
    for surface, entry in lex.kango_onyomi.items():
        if len(surface) >= 2 and (entry["zh_simp"] in kango_text or surface in kango_text):
            zh_hits += 1
    for surface, entry in lex.false_friends.items():
        if entry["literal_zh"] in stripped or entry["semantic_zh"] in stripped or surface in stripped:
            zh_hits += 1
    zh_hits += len(_PINYIN_ANNO_RE.findall(stripped))

    # Count English words excluding pinyin inside () or []
    without_pinyin_brackets = _PINYIN_ANNO_RE.sub(r"\1", stripped)
    en_words = _LATIN_WORD_RE.findall(without_pinyin_brackets)
    en_hits = len(en_words)

    # Check if a long utterance lacks trilingual mix (only warning, not error, since short sentences might only use 2 strata)
    if len(stripped) >= 25 and (zh_hits == 0 or en_hits == 0):
        missing = []
        if zh_hits == 0:
            missing.append("Chinese on'yomi (漢語)")
        if en_hits == 0:
            missing.append("English katakana loanwords (外来語)")
        issues.append(
            LintIssue(
                code="LOW_TRILINGUAL_DENSITY",
                severity="warning",
                span=stripped[:40],
                message=f"Text is missing: {', '.join(missing)}.",
                suggestion="To create a vivid trilingual state, naturally weave in both Sino-Japanese on'yomi and katakana-origin English terms on a Japanese grammatical frame.",
            )
        )

    # Scoring (start at 100, deduct for errors & warnings)
    score = 100
    for issue in issues:
        if issue.severity == "error":
            score -= 25
        elif issue.severity == "warning":
            score -= 8
    score = max(0, min(100, score))
    passed = not any(issue.severity == "error" for issue in issues)

    return LintReport(
        text=text,
        passed=passed,
        score=score,
        issues=issues,
        ja_hits=ja_hits,
        zh_hits=zh_hits,
        en_hits=en_hits,
    )
