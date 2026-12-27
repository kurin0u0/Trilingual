"""Japanese script & morphological segmenter and Trilingual stratum classifier."""

from __future__ import annotations

import re
from typing import Any

from .lexicon import Lexicon, get_default_lexicon
from .models import ConvertOptions, Stratum, Token

# Character range helpers
_KANJI_RE = re.compile(r"[\u4E00-\u9FFF\u3400-\u4DBF々]")
_KATA_RE = re.compile(r"[\u30A1-\u30FA\u30FC]")  # Katakana + prolonged sound mark ー
_HIRA_RE = re.compile(r"[\u3041-\u3096\u309D-\u309F]")
_LATIN_NUM_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_./:+#'-]*")
_SPACE_PUNCT_RE = re.compile(r"[\s、。，．！？!?,.;:：；「」『』（）()［］\[\]【】…—―・\-\"'’”“\n\r\t]+")

# 1-kanji Sino-Japanese stems that take -じる / -ずる / -する as on'yomi verbs
_ONE_KANJI_ONYOMI_VERB_STEMS: dict[str, tuple[str, str]] = {
    "信": ("信", "xìn"),
    "感": ("感", "gǎn"),
    "案": ("案", "àn"),
    "論": ("论", "lùn"),
    "演": ("演", "yǎn"),
    "禁": ("禁", "jìn"),
    "通": ("通", "tōng"),
    "応": ("应", "yìng"),
    "生": ("生", "shēng"),
    "命": ("命", "mìng"),
    "訳": ("译", "yì"),
    "関": ("关", "guān"),
    "対": ("对", "duì"),
    "属": ("属", "shǔ"),
    "達": ("达", "dá"),
    "要": ("要", "yào"),
    "愛": ("爱", "ài"),
    "略": ("略", "lüè"),
    "察": ("察", "chá"),
    "発": ("发", "fā"),
    "接": ("接", "jiē"),
    "化": ("化", "huà"),
    "題": ("题", "tí"),
}

_ONYOMI_VERB_ENDINGS = (
    "じる", "じて", "じた", "じない", "じます", "じられ", "じさせ", "じよう", "じれ",
    "ずる", "じて", "じた", "ぜず",
    "する", "して", "した", "しない", "します", "され", "させ", "しよう", "すれば", "せず", "す",
)

# Hiragana that commonly follow bare nouns/kango (particles, copula, suru, na-adj)
_GRAMMAR_FOLLOWERS = (
    "は", "が", "を", "に", "で", "と", "も", "の", "へ", "や", "か", "ね", "よ", "な", "だ",
    "です", "ます", "する", "して", "した", "しない", "します", "され", "させ", "でき", "すれば",
    "じゃ", "では", "から", "まで", "より", "けど", "けれど", "ので", "のに", "って", "だけ",
    "しか", "ほど", "など", "なら", "かも", "かな", "じゃん", "たい", "そう", "っぽい", "ごと",
)

# Hiragana verb inflections valid after katakana -ru verb stems (e.g. ググる, バグってる)
_KATA_RU_INFLECTIONS = (
    "ってる", "ってた", "って", "った", "っちゃう", "っちゃった",
    "る", "らない", "ります", "り", "れば", "ろう", "られ", "らせ",
)

# Foreign ateji kanji that correspond to katakana loanwords
_FOREIGN_ATEJI: dict[str, tuple[str, str]] = {
    "珈琲": ("coffee", "Ateji kanji for コーヒー (coffee)"),
    "煙草": ("tobacco", "Ateji kanji for タバコ (tobacco)"),
    "倶楽部": ("club", "Ateji kanji for クラブ (club)"),
    "硝子": ("glass", "Ateji kanji for ガラス (glass)"),
    "麦酒": ("beer", "Ateji kanji for ビール (beer)"),
}


def _is_kanji(ch: str) -> bool:
    return bool(_KANJI_RE.match(ch))


def _is_kata(ch: str) -> bool:
    return bool(_KATA_RE.match(ch))


def _is_hira(ch: str) -> bool:
    return bool(_HIRA_RE.match(ch))


def _is_katakana_onomatopoeia(run: str) -> bool:
    """Heuristic for unseen Japanese katakana onomatopoeia (ABAB, AッBリ, etc.)."""
    n = len(run)
    if n == 4 and run[:2] == run[2:]:
        return True
    if n == 6 and run[:3] == run[3:]:
        return True
    if n == 4 and run[1] == "ッ" and run[3] in ("リ", "ト"):
        return True
    if n == 3 and run[1] == "ッ" and run[2] == "ト":
        return True
    return False


def _starts_with_grammar_follower(rest: str) -> bool:
    if not rest:
        return True
    ch = rest[0]
    if not _is_hira(ch):
        return True
    # Reject verb okurigana sequences that happen to start with a particle character (e.g. 下がった, 変わった)
    for okuri in (
        "がった", "がって", "がる", "がり", "がらない", "がります", "がれ",
        "かった", "かって", "かる", "かり",
        "なった", "なって", "なる", "なり", "ならない", "なります",
        "まった", "まって", "まる", "まり",
        "わった", "わって", "わる", "わり",
        "った", "って", "てい", "てる",
    ):
        if rest.startswith(okuri):
            return False
    return any(rest.startswith(g) for g in _GRAMMAR_FOLLOWERS)


def _partition_katakana(run: str, lexicon: Lexicon) -> list[str] | None:
    """Partition a compound katakana run completely into >=2 lexicon entries."""
    n = len(run)
    # DP storing best split (fewest pieces) for prefix run[:i]
    dp: list[list[str] | None] = [None] * (n + 1)
    dp[0] = []
    for i in range(n):
        if dp[i] is None:
            continue
        for j in range(i + 2, n + 1):
            piece = run[i:j]
            if piece in lexicon.katakana_english:
                cand = dp[i] + [piece]
                if dp[j] is None or len(cand) < len(dp[j]):
                    dp[j] = cand
    if dp[n] is not None and len(dp[n]) >= 2:
        return dp[n]
    return None


def _make_katakana_token(surface: str, entry: dict[str, Any], options: ConvertOptions) -> Token:
    origin = entry.get("origin", "en")
    if entry.get("keep_ja_in_strict"):
        return Token(
            surface=surface,
            stratum=Stratum.JA_KATA_NATIVE,
            output=surface,
            reading_ja=surface,
            note=entry.get("note", ""),
        )
    if options.wasei == "literal" and entry.get("literal_en"):
        en = entry["literal_en"]
    else:
        en = entry["en"]
    stratum = Stratum.EN_WASEI if origin != "en" else Stratum.EN_KATAKANA
    note = entry.get("note", "")
    if origin not in ("en", "wasei") and not note:
        note = f"Non-English katakana loanword ({origin}) mapped to English"
    elif origin == "wasei" and not note:
        note = "Wasei-eigo / Japanese abbreviation"
    return Token(
        surface=surface,
        stratum=stratum,
        output=en,
        reading_ja=surface,
        en=en,
        note=note,
    )


def _make_kango_token(surface: str, entry: dict[str, Any], options: ConvertOptions) -> Token:
    zh_simp = entry["zh_simp"]
    out = zh_simp if options.script == "simplified" else surface
    return Token(
        surface=surface,
        stratum=Stratum.ZH_ONYOMI,
        output=out,
        reading_ja=entry.get("reading", ""),
        pinyin=entry["pinyin"],
        zh_simp=zh_simp,
        note=entry.get("note", ""),
    )


def _make_false_friend_token(surface: str, entry: dict[str, Any], options: ConvertOptions) -> Token:
    if options.false_friends == "semantic":
        zh = entry["semantic_zh"]
        pinyin = entry["semantic_pinyin"]
        out = zh
        note = f"False friend (semantic mode): JP '{entry['jp_meaning_en']}' -> {zh} (literal on'yomi: {entry['literal_zh']})"
    else:
        zh = entry["literal_zh"]
        pinyin = entry["literal_pinyin"]
        out = zh if options.script == "simplified" else surface
        note = f"False friend (literal on'yomi): JP means '{entry['jp_meaning_en']}' ({entry['jp_meaning_zh']})"
    return Token(
        surface=surface,
        stratum=Stratum.ZH_FALSE_FRIEND,
        output=out,
        reading_ja=entry.get("reading", ""),
        pinyin=pinyin,
        zh_simp=zh,
        note=note,
    )


def _make_mixed_token(surface: str, entry: dict[str, Any], options: ConvertOptions) -> Token:
    if options.mixed == "keep-ja":
        return Token(
            surface=surface,
            stratum=Stratum.JA_KUN,
            output=surface,
            reading_ja=entry.get("reading", ""),
            note=f"Mixed reading ({entry['pattern']}) kept in Japanese",
        )
    subtokens: list[Token] = []
    parts_out: list[str] = []
    pinyin_parts: list[str] = []
    for part in entry["parts"]:
        if part["type"] == "on" or options.mixed == "literal-on":
            zh_simp = part.get("zh_simp", part["surface"])
            py = part.get("pinyin", "")
            p_out = zh_simp if options.script == "simplified" else part["surface"]
            subtokens.append(
                Token(
                    surface=part["surface"],
                    stratum=Stratum.ZH_ONYOMI,
                    output=p_out,
                    reading_ja=part.get("reading", ""),
                    pinyin=py,
                    zh_simp=zh_simp,
                )
            )
            parts_out.append(p_out)
            if py:
                pinyin_parts.append(py)
        else:
            subtokens.append(
                Token(
                    surface=part["surface"],
                    stratum=Stratum.JA_KUN,
                    output=part["surface"],
                    reading_ja=part.get("reading", ""),
                )
            )
            parts_out.append(part["surface"])
    return Token(
        surface=surface,
        stratum=Stratum.MIXED_READING,
        output="".join(parts_out),
        reading_ja=entry.get("reading", ""),
        pinyin=" / ".join(pinyin_parts),
        note=entry.get("note", f"Mixed reading ({entry['pattern']})"),
        subtokens=subtokens,
    )


def segment(
    text: str,
    options: ConvertOptions | None = None,
    lexicon: Lexicon | None = None,
) -> list[Token]:
    """Segment Japanese input text into Trilingual-classified tokens."""
    opts = options or ConvertOptions()
    lex = lexicon or get_default_lexicon()
    tokens: list[Token] = []
    n = len(text)
    i = 0

    while i < n:
        ch = text[i]

        # 1. Punctuation / whitespace
        m_punct = _SPACE_PUNCT_RE.match(text, i)
        if m_punct:
            span = m_punct.group(0)
            tokens.append(Token(surface=span, stratum=Stratum.PUNCT, output=span, confidence="passthrough"))
            i = m_punct.end()
            continue

        # 2. Existing Latin words / numbers
        m_latin = _LATIN_NUM_RE.match(text, i)
        if m_latin:
            span = m_latin.group(0)
            tokens.append(
                Token(
                    surface=span,
                    stratum=Stratum.FOREIGN_LATIN,
                    output=span,
                    en=span,
                    confidence="passthrough",
                )
            )
            i = m_latin.end()
            continue

        # 3. Foreign ateji kanji (e.g., 珈琲 -> coffee)
        ateji_hit = None
        for ateji_surface in _FOREIGN_ATEJI:
            if text.startswith(ateji_surface, i):
                ateji_hit = ateji_surface
                break
        if ateji_hit:
            en, note = _FOREIGN_ATEJI[ateji_hit]
            tokens.append(
                Token(
                    surface=ateji_hit,
                    stratum=Stratum.EN_KATAKANA,
                    output=en,
                    en=en,
                    note=note,
                )
            )
            i += len(ateji_hit)
            continue

        # 4. Contiguous Katakana run (handles whole-run lookup, -ru verbs, DP compound split, onomatopoeia)
        if _is_kata(ch):
            j = i
            while j < n and _is_kata(text[j]):
                j += 1
            run = text[i:j]
            rest = text[j:]

            # Check if katakana + trailing hiragana is in katakana_keep_ja (e.g. サクッと, パッと)
            matched_keep = None
            for extra in (2, 1):
                cand = text[i : min(n, j + extra)]
                if cand in lex.katakana_keep_ja:
                    matched_keep = cand
                    break
            if matched_keep:
                entry = lex.katakana_keep_ja[matched_keep]
                tokens.append(
                    Token(
                        surface=matched_keep,
                        stratum=Stratum.JA_KATA_NATIVE,
                        output=matched_keep,
                        reading_ja=matched_keep,
                        note=entry.get("note", "Katakana native Japanese"),
                    )
                )
                i += len(matched_keep)
                continue

            # Exact whole-run katakana_keep_ja
            if run in lex.katakana_keep_ja:
                entry = lex.katakana_keep_ja[run]
                tokens.append(
                    Token(
                        surface=run,
                        stratum=Stratum.JA_KATA_NATIVE,
                        output=run,
                        reading_ja=run,
                        note=entry.get("note", "Katakana native Japanese"),
                    )
                )
                i = j
                continue

            # Exact whole-run katakana_english (including verb_ru stems like バグ, ググ, メモ)
            if run in lex.katakana_english:
                entry = lex.katakana_english[run]
                tokens.append(_make_katakana_token(run, entry, opts))
                i = j
                continue

            # Compound katakana split (e.g. プロジェクトマネージャー, テストケース, コードレビュー)
            pieces = _partition_katakana(run, lex)
            if pieces:
                for piece in pieces:
                    tokens.append(_make_katakana_token(piece, lex.katakana_english[piece], opts))
                i = j
                continue

            # Heuristic unseen onomatopoeia (ABAB, AッBリ)
            if _is_katakana_onomatopoeia(run):
                tokens.append(
                    Token(
                        surface=run,
                        stratum=Stratum.JA_KATA_NATIVE,
                        output=run,
                        reading_ja=run,
                        note="Detected katakana onomatopoeia/mimetic (kept Japanese)",
                        confidence="heuristic",
                    )
                )
                i = j
                continue

            # Check verb_ru stem prefix only when immediately followed by valid Japanese verb inflection
            verb_hit = None
            if any(rest.startswith(end) for end in _KATA_RU_INFLECTIONS) and run in lex.katakana_english:
                verb_hit = run
            if verb_hit:
                tokens.append(_make_katakana_token(verb_hit, lex.katakana_english[verb_hit], opts))
                i = j
                continue

            # Unresolved katakana loanword (kept intact and flagged for LLM / custom lexicon)
            tokens.append(
                Token(
                    surface=run,
                    stratum=Stratum.EN_KATAKANA,
                    output=run,
                    reading_ja=run,
                    note="Unresolved katakana loanword: translate to English in Agent Skill or add to lexicon",
                    unresolved=True,
                    confidence="heuristic",
                )
            )
            i = j
            continue

        # 5. Multi-script curated match (e.g., お土産, やり方, 新しい, 締め切り, 問い合わせ, 朝ご飯)
        matched_multi = False
        max_try = min(lex.max_surface_len, n - i)
        for length in range(max_try, 1, -1):
            cand = text[i : i + length]
            if cand in lex.jukujikun_kun:
                entry = lex.jukujikun_kun[cand]
                kind = entry.get("kind", "kun_compound")
                stratum = Stratum.JA_JUKUJIKUN if kind in ("jukujikun", "ateji") else Stratum.JA_KUN
                tokens.append(
                    Token(
                        surface=cand,
                        stratum=stratum,
                        output=cand,
                        reading_ja=entry.get("reading", ""),
                        note=entry.get("note", ""),
                    )
                )
                i += length
                matched_multi = True
                break
            if cand in lex.mixed_readings:
                tokens.append(_make_mixed_token(cand, lex.mixed_readings[cand], opts))
                i += length
                matched_multi = True
                break
            if cand in lex.false_friends:
                tokens.append(_make_false_friend_token(cand, lex.false_friends[cand], opts))
                i += length
                matched_multi = True
                break
            if cand in lex.kango_onyomi:
                tokens.append(_make_kango_token(cand, lex.kango_onyomi[cand], opts))
                i += length
                matched_multi = True
                break
        if matched_multi:
            continue

        # 6. Kanji handling (single kanji & unseen multi-kanji runs)
        if _is_kanji(ch):
            j = i
            while j < n and _is_kanji(text[j]):
                j += 1
            run = text[i:j]
            rest = text[j:]

            # 6a. Single kanji
            if len(run) == 1:
                # 1-kanji on'yomi -じる / -ずる / -する verbs (e.g. 信じる, 感じる, 訳す, 関する)
                if run in _ONE_KANJI_ONYOMI_VERB_STEMS and any(rest.startswith(e) for e in _ONYOMI_VERB_ENDINGS):
                    zh_simp, py = _ONE_KANJI_ONYOMI_VERB_STEMS[run]
                    out = zh_simp if opts.script == "simplified" else run
                    tokens.append(
                        Token(
                            surface=run,
                            stratum=Stratum.ZH_ONYOMI,
                            output=out,
                            pinyin=py,
                            zh_simp=zh_simp,
                            note="Single-kanji on'yomi verb stem",
                        )
                    )
                    i = j
                    continue

                # Single kanji followed by okurigana (NOT a particle/copula) -> kun'yomi verb/adj stem
                if rest and _is_hira(rest[0]) and not _starts_with_grammar_follower(rest):
                    tokens.append(
                        Token(
                            surface=run,
                            stratum=Stratum.JA_KUN,
                            output=run,
                            note="Kanji stem with Japanese okurigana (kun'yomi)",
                            confidence="heuristic",
                        )
                    )
                    i = j
                    continue

                # Single kanji in curated kango_onyomi (e.g. 本, 駅, 線, 点, 的, 化) when followed by grammar/punct
                if run in lex.kango_onyomi and _starts_with_grammar_follower(rest):
                    tokens.append(_make_kango_token(run, lex.kango_onyomi[run], opts))
                    i = j
                    continue

                # Single kanji in jukujikun_kun (e.g. 私, 人, 心, 水, 時間-less 時)
                if run in lex.jukujikun_kun:
                    entry = lex.jukujikun_kun[run]
                    tokens.append(
                        Token(
                            surface=run,
                            stratum=Stratum.JA_KUN,
                            output=run,
                            reading_ja=entry.get("reading", ""),
                            note=entry.get("note", ""),
                        )
                    )
                    i = j
                    continue

                # Default single kanji -> keep Japanese (conservative: avoid turning rare kun kanji into Chinese)
                tokens.append(
                    Token(
                        surface=run,
                        stratum=Stratum.JA_KUN,
                        output=run,
                        confidence="heuristic",
                    )
                )
                i = j
                continue

            # 6b. Multi-kanji run not matched whole by step 5
            # Guard: compound kun'yomi verb stem followed by okurigana (e.g. 見直す, 思い出す, 書き込む)
            if rest and _is_hira(rest[0]) and not _starts_with_grammar_follower(rest):
                tokens.append(
                    Token(
                        surface=run,
                        stratum=Stratum.JA_KUN,
                        output=run,
                        note="Compound kanji stem with okurigana (kun'yomi verb/adjective)",
                        confidence="heuristic",
                    )
                )
                i = j
                continue

            # Try greedy decomposition inside the kanji run (e.g., 状態管理 -> 状態 + 管理, 達成感 -> 達成 + 感)
            sub_idx = 0
            run_len = len(run)
            while sub_idx < run_len:
                sub_matched = False
                for sub_l in range(run_len - sub_idx, 1, -1):
                    piece = run[sub_idx : sub_idx + sub_l]
                    if piece in lex.jukujikun_kun:
                        e = lex.jukujikun_kun[piece]
                        st = Stratum.JA_JUKUJIKUN if e.get("kind") in ("jukujikun", "ateji") else Stratum.JA_KUN
                        tokens.append(Token(surface=piece, stratum=st, output=piece, reading_ja=e.get("reading", ""), note=e.get("note", "")))
                        sub_idx += sub_l
                        sub_matched = True
                        break
                    if piece in lex.mixed_readings:
                        tokens.append(_make_mixed_token(piece, lex.mixed_readings[piece], opts))
                        sub_idx += sub_l
                        sub_matched = True
                        break
                    if piece in lex.false_friends:
                        tokens.append(_make_false_friend_token(piece, lex.false_friends[piece], opts))
                        sub_idx += sub_l
                        sub_matched = True
                        break
                    if piece in lex.kango_onyomi:
                        tokens.append(_make_kango_token(piece, lex.kango_onyomi[piece], opts))
                        sub_idx += sub_l
                        sub_matched = True
                        break
                if sub_matched:
                    continue

                # Check remaining unmatched kanji slice, stopping before any later curated entry
                next_curated = run_len
                for probe in range(sub_idx + 1, run_len):
                    found_later = False
                    for pl in range(run_len - probe, 1, -1):
                        cand_later = run[probe : probe + pl]
                        if (
                            cand_later in lex.jukujikun_kun
                            or cand_later in lex.mixed_readings
                            or cand_later in lex.false_friends
                            or cand_later in lex.kango_onyomi
                        ):
                            found_later = True
                            break
                    if found_later:
                        next_curated = probe
                        break

                rem = run[sub_idx:next_curated]
                if len(rem) == 1 and rem in lex.kango_onyomi:
                    tokens.append(_make_kango_token(rem, lex.kango_onyomi[rem], opts))
                    sub_idx += 1
                    continue

                if len(rem) >= 2 and all(c in lex.kanji_chars for c in rem):
                    zh_simp = "".join(lex.kanji_chars[c][0] for c in rem)
                    pinyin = "".join(lex.kanji_chars[c][1] for c in rem)
                    out = zh_simp if opts.script == "simplified" else rem
                    tokens.append(
                        Token(
                            surface=rem,
                            stratum=Stratum.ZH_ONYOMI,
                            output=out,
                            pinyin=pinyin,
                            zh_simp=zh_simp,
                            note="On'yomi compound inferred via Joyo kanji character table",
                            confidence="heuristic",
                        )
                    )
                    sub_idx = next_curated
                    continue

                # Fallback single char inside compound
                c = run[sub_idx]
                if c in lex.kanji_chars and run_len >= 2:
                    zh_simp, py = lex.kanji_chars[c]
                    out = zh_simp if opts.script == "simplified" else c
                    tokens.append(
                        Token(
                            surface=c,
                            stratum=Stratum.ZH_ONYOMI,
                            output=out,
                            pinyin=py,
                            zh_simp=zh_simp,
                            note="Single kanji inside compound inferred via character table",
                            confidence="heuristic",
                        )
                    )
                else:
                    tokens.append(
                        Token(
                            surface=c,
                            stratum=Stratum.JA_KUN,
                            output=c,
                            unresolved=True,
                            confidence="heuristic",
                        )
                    )
                sub_idx += 1

            i = j
            continue

        # 7. Hiragana & remaining Japanese grammar text
        j = i
        while j < n and _is_hira(text[j]):
            # Stop early if a multi-script lexicon entry starts at j (e.g. お土産, やり方)
            if j > i:
                stop_here = False
                for length in range(min(lex.max_surface_len, n - j), 1, -1):
                    cand = text[j : j + length]
                    if cand in lex.jukujikun_kun or cand in lex.mixed_readings:
                        stop_here = True
                        break
                if stop_here:
                    break
            j += 1
        if j > i:
            span = text[i:j]
            tokens.append(
                Token(
                    surface=span,
                    stratum=Stratum.JA_GRAMMAR,
                    output=span,
                    reading_ja=span,
                )
            )
            i = j
            continue

        # 8. Any other symbol/character
        tokens.append(Token(surface=ch, stratum=Stratum.PUNCT, output=ch, confidence="passthrough"))
        i += 1

    return tokens
