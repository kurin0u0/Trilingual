"""Phase 4 is opt-in. Keep the text, punctuation, separators and prosody controls."""

from importlib.util import find_spec
import os
from pathlib import Path
import subprocess
import sys
import unittest

from tools.voice import compare_prosody, prosody, synthesize as speech


class ClarityTests(unittest.TestCase):
    def test_requires_output_and_default_voice(self):
        for args in ([], ["--baseline", "--output", "x"], ["--voice", "other", "--output", "x"],
                     ["--prosody", "--output", "x"]):
            result = subprocess.run([sys.executable, speech.__file__, "--clarity", *args],
                                    input=b"", capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn(b"--clarity", result.stderr.splitlines()[-1])
        with self.assertRaisesRegex(ValueError, "prosody"):
            speech.load_model(Path("."), clarity=True)

    def test_new_cases_are_pinned(self):
        path = Path(compare_prosody.__file__).with_name("clarity_cases.json")
        with self.assertRaises(ValueError):
            compare_prosody.load_cases(path)
        cases = compare_prosody.load_cases(path, compare_prosody.CLARITY)
        self.assertEqual(len(cases), 24)
        self.assertEqual(len({item["source"] for item in cases}), 24)
        for item in cases:
            spans = speech.plan("auto", item["source"])
            self.assertEqual(sum(s["bucket"] == "en" for s in spans), 1)

    @unittest.skipUnless(find_spec("numpy"), "optional numeric dependency")
    def test_word_budget_excludes_marks_separators_and_non_english(self):
        import numpy as np

        parts = [dict(bucket="zh", phonemes="ta"), dict(bucket="en", phonemes="ˈæb kˈit,"),
                 dict(bucket="ja", phonemes="wa")]
        sequence = " ".join(p["phonemes"] for p in parts)
        duration = np.ones(len(sequence) + 2, dtype=np.int64)
        floor = prosody.english_floor(parts, duration, 0.95)
        self.assertEqual(np.flatnonzero(floor > 1).tolist(), [5, 8, 10])
        self.assertEqual(floor[[5, 8, 10]].tolist(), [4, 3, 2])
        self.assertTrue((duration == 1).all())
        self.assertTrue((prosody.english_floor(parts, duration * 5, 0.95) == 1).all())
        self.assertLess((prosody.english_floor(parts, duration, 2) - 1).sum(), (floor - 1).sum())
        with self.assertRaises(ValueError):
            prosody.english_floor(parts, duration[:-1], 0.95)

    @unittest.skipUnless(os.getenv("TRILINGUAL_KOKORO_DIR") and find_spec("onnx"), "optional prosody model")
    def test_real_clarity(self):
        model = speech.load_model(Path(os.environ["TRILINGUAL_KOKORO_DIR"]), prosody=True, clarity=True)
        parts = speech.phonemize(speech.plan("auto", "今天拿到 test 了吗？"),
                                 speech.frontends(), model.tokenizer.vocab)
        timed, pcm = speech.render(parts, model, speech.DEFAULT_VOICE, 0.95, prosody=True)
        self.assertGreater(len(pcm), 4800)
        self.assertEqual([s["phonemes"] for s in timed], [s["phonemes"] for s in parts])
        self.assertLessEqual(timed[1]["start_ms"] - timed[0]["end_ms"], 51)
        with self.assertRaisesRegex(ValueError, "default speaker"):
            speech.render(parts, model, "am_michael", 0.95, prosody=True)
