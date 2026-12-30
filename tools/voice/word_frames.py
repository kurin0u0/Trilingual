"""Budget-neutral English experiments. No model or recognition dependencies."""

from __future__ import annotations

from dataclasses import dataclass
import re

from trilingual.readings import _INITIALISMS

_NEGATIVES = frozenset("no not never none nor nobody cannot hardly barely rarely seldom nope nah".split())
_PRONOUNS = frozenset("""
    i me my mine we us our ours you your yours he him his she her hers it its they them their theirs
    who whom whose what which that this those these myself itself
""".split())
_PUNCT = re.compile(r"""^([.,?!:;"()]*)([^.,?!:;"()]+)([.,?!:;"()]*)$""")
_VOWELS = frozenset("AIWYQOaɑæɐəɚɛeɜɪiʊuoɔʌ")


@dataclass(frozen=True)
class Grid:
    phones: str
    frames: tuple[int, ...]

    def __post_init__(self):
        if (not self.phones or len(self.phones) != len(self.frames)
                or any(type(n) is not int or n < 1 for n in self.frames)):
            raise ValueError("Expected a positive frame count per symbol.")


def _spell(letters, engine, budget):
    # Get a real letter name, including A rather than the indefinite article.
    names = [engine(c)[0] for c in letters]
    if any(not name or name.count("ˈ") != 1 or " " in name for name in names):
        return None
    phones = " ".join(names)
    # One frame per symbol, two per stressed nucleus. Allocate the rest
    # to the nuclei then the consonants, in order of relative need.
    weights = [1 if c in " ˈˌ" else 4 if phones[i-1:i] == "ˈ" else 2 for i, c in enumerate(phones)]
    frames = [2 if w == 4 else 1 for w in weights]
    if sum(frames) > budget:
        return None
    for _ in range(budget - sum(frames)):
        dest = max(range(len(weights)), key=lambda i: weights[i] / (frames[i] + 1))
        frames[dest] += 1
    return Grid(phones, tuple(frames))


def _lengthen(word):
    # Transfer one 25 ms frame from a multi-frame stress marker. Do not
    # take frames from a consonant, another vowel or an adjacent space.
    if word.phones.count("ˈ") != 1 or sum(word.frames) > 18:
        return None
    i = word.phones.index("ˈ")
    if (i + 1 == len(word.phones) or word.phones[i+1] not in _VOWELS
            or word.frames[i] <= 1 or word.frames[i+1] >= 5):
        return None
    frames = list(word.frames)
    frames[i] -= 1
    frames[i+1] += 1
    return Grid(word.phones, tuple(frames))


def edit(part, grid, mode, engine):
    """Change an isolated word, retaining punctuation and total frames."""
    if mode not in ("stress", "duration"):
        raise ValueError("Unknown word experiment.")
    if part["bucket"] != "en":
        return grid, "not_english"
    match = _PUNCT.fullmatch(grid.phones)
    if not match:
        return grid, "not_one_word"
    start, end = match.span(2)
    word = Grid(match[2], grid.frames[start:end])
    trim = ' \t\n.,?!:;"()、。，！？：；「」“”'
    text = part.get("reading", part["text"]).strip(trim)
    if mode == "stress":
        source = part["text"].strip(trim).replace(".", "")
        if "reading" not in part or source not in _INITIALISMS or text != "-".join(source):
            return grid, "not_spelled"
        letters = text.replace("-", "")
        if word.phones.count("ˈ") >= len(letters):
            return grid, "already_stressed"
        updated = _spell(letters, engine, sum(word.frames))
    else:
        if text.casefold() in _NEGATIVES:
            return grid, "negation"
        if text.casefold() in _PRONOUNS:
            return grid, "pronoun"
        if not re.fullmatch(r"[A-Za-z]{2,6}", text) or text.isupper() or " " in word.phones:
            return grid, "not_short_word"
        updated = _lengthen(word)
    if updated is None:
        return grid, "no_safe_transfer"
    result = Grid(match[1] + updated.phones + match[3],
                  grid.frames[:start] + updated.frames + grid.frames[end:])
    if sum(result.frames) != sum(grid.frames):
        raise ValueError("Word edit moved a boundary.")
    return result, "edited"
