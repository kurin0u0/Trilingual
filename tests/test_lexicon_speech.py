"""Optional coverage of the built-in Mandarin readings, without audio inference."""

from importlib.util import find_spec
import os
import re
import unicodedata
import unittest

from tools.voice import synthesize as speech
from trilingual.lexicon import Lexicon
from trilingual.segmenter import _ONE_KANJI_ONYOMI_VERB_STEMS


def builtin_readings():
    """Include both policies and every annotated part, even when normally kept Japanese."""
    lex = Lexicon.load()
    for surface, entry in lex.kango_onyomi.items():
        yield "kango", surface, entry["zh_simp"], entry["pinyin"]
    for surface, entry in lex.false_friends.items():
        for policy in ("literal", "semantic"):
            yield policy, surface, entry[f"{policy}_zh"], entry[f"{policy}_pinyin"]
    for surface, entry in lex.mixed_readings.items():
        for field in ("parts", "literal_parts"):
            for part in entry.get(field, []):
                if part["type"] == "on" or "pinyin" in part:
                    yield field, surface, part["zh_simp"], part["pinyin"]
    for surface, (text, marked) in lex.kanji_chars.items():
        yield "character", surface, text, marked
    for surface, (text, marked) in _ONE_KANJI_ONYOMI_VERB_STEMS.items():
        yield "verb stem", surface, text, marked


class LexiconSpeechTests(unittest.TestCase):
    @unittest.skipUnless(os.getenv("TRILINGUAL_KOKORO_DIR") and find_spec("pypinyin"),
                         "optional local voice dependencies")
    def test_all_readings_preserve_tones_and_produce_supported_phonemes(self):
        speech.disable_telemetry()
        from kokoro_onnx.config import DEFAULT_VOCAB
        from pypinyin.contrib.tone_convert import to_tone

        engines = speech.frontends()
        for source, surface, text, marked in builtin_readings():
            with self.subTest(source=source, surface=surface, text=text, marked=marked):
                numbered = speech.numbered_pinyin(text, marked)
                syllables = numbered.split(" ")
                self.assertEqual(len(syllables), len(text))
                for syllable in syllables:
                    self.assertRegex(syllable, r"^[a-zü]+[1-5]$")
                expected = re.sub(r"[\s'’]", "", unicodedata.normalize("NFC", marked).lower())
                self.assertEqual("".join(map(to_tone, syllables)), expected)
                span = {"lang": "zh-CN", "bucket": "zh", "text": text, "pinyin": numbered}
                parts = speech.phonemize([span], engines, DEFAULT_VOCAB)
                self.assertTrue(parts[0]["phonemes"])
