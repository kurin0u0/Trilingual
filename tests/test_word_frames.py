"""Safety checks for the independent English timing and stress controls."""

import unittest

from tools.voice.word_frames import Grid, edit


def letter(symbol):
    return {"I": "ˈI", "P": "pˈi", "T": "tˈi", "F": "ˈɛf", "A": "ˈA", "Q": "kjˈu"}[symbol], None


def english(text, **fields):
    return dict(bucket="en", text=text, **fields)


class FrameTests(unittest.TestCase):
    def test_invalid_grid(self):
        for phones, frames in [("", ()), ("a", (1, 2)), ("a", (0,)), ("a", (True,)), ("a", (1.0,))]:
            with self.assertRaises(ValueError):
                Grid(phones, frames)

    def test_only_incomplete_initialisms_with_a_budget(self):
        for spelling, original, target in [("I-P", "Ipˈi", "ˈI pˈi"), ("I-T", "Itˈi", "ˈI tˈi"),
                                           ("F-A-Q", "ˈɛfəkjˈu", "ˈɛf ˈA kjˈu")]:
            base = Grid(original + ",", (3,) * len(original) + (6,))
            part = english(spelling.replace("-", "") + "，", reading=spelling + "，")
            new, why = edit(part, base, "stress", letter)
            self.assertEqual((why, new.phones, new.frames[-1]), ("edited", target + ",", 6))
            self.assertEqual(sum(new.frames), sum(base.frames))
            self.assertEqual(edit(part, new, "stress", None)[0], new)
            tiny = Grid(original, (1,) * len(original))
            self.assertEqual(edit(part, tiny, "stress", letter)[0], tiny)

    def test_no_change_to_pronouns_negation_or_complete_spellings(self):
        for text, phones in [("I", "I"), ("I can't swim", "I kˈænt swˈɪm"), ("don't", "dˈOnt"),
                             ("A-P-I", "ˈApˈiˈI"), ("AI", "ˈAˈI"), ("I-P address", "Ipˈi ædrˈɛs")]:
            base = Grid(phones, (2,) * len(phones))
            for mode in ("stress", "duration"):
                self.assertIs(edit(english(text), base, mode, None)[0], base)
        base = Grid("wa", (2, 3))
        self.assertIs(edit({"bucket": "ja", "text": "は"}, base, "duration", None)[0], base)

    def test_explicit_hyphen_and_negative_words_are_protected(self):
        for text in ("no", "Not", "never", "none", "cannot", "nor", "nobody", "whom", "them", "us"):
            base = Grid("nˈO", (3, 3, 4))
            self.assertIs(edit(english(text), base, "duration", None)[0], base)
        grid = Grid("Ipˈi", (3, 2, 3, 6))
        for part in (english("I-P"), english("I-Z"), english("X-Y", reading="X-Y"), english("IP", reading="I-T")):
            self.assertIs(edit(part, grid, "stress", letter)[0], grid)
        dotted = english("I.P.", reading="I-P.")
        self.assertEqual(edit(dotted, grid, "stress", letter)[1], "edited")

    def test_one_frame_to_the_stressed_vowel_only(self):
        base = Grid("tˈim!", (3, 3, 4, 3, 9))
        new, why = edit(english("team!"), base, "duration", None)
        self.assertEqual((new.phones, why), (base.phones, "edited"))
        self.assertEqual(new.frames, (3, 2, 5, 3, 9))
        self.assertEqual(sum(base.frames), sum(new.frames))
        for counts in [(3, 1, 3, 3), (3, 3, 5, 4), (7, 4, 3, 5)]:
            word = Grid("tˈim", counts)
            self.assertIs(edit(english("team"), word, "duration", None)[0], word)
        with self.assertRaises(ValueError):
            edit(english("team"), base, "unknown", None)
