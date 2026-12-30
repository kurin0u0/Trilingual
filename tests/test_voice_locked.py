"""The comparison uses the phase-four grid and the same noise in every arm."""

from importlib.util import find_spec
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools.voice.word_frames import Grid

if find_spec("numpy"):
    import numpy as np
    from tools.voice import locked


@unittest.skipUnless(find_spec("numpy"), "optional numeric dependency")
class LockedTests(unittest.TestCase):
    def test_unknown_voice_table_rejected_before_loading_runtime(self):
        with TemporaryDirectory() as folder:
            Path(folder, "voices-v1.0.bin").write_bytes(b"unknown")
            with self.assertRaisesRegex(ValueError, "voice table hash"):
                locked.load(Path(folder))

    def test_grids_and_separators(self):
        scheme = locked.Plan([Grid("a", (2,)), Grid("b", (3,))], (4, 1, 5),
                             np.zeros((1, 256)), np.ones((1, 30)), ["reference"]*2)
        self.assertEqual(scheme.sequence(), "a b")
        self.assertEqual(scheme.duration().tolist(), [4, 2, 1, 3, 5])
        self.assertEqual(scheme.trace()["phones"], ["a", "b"])
        scheme.separators = (1, 1)
        with self.assertRaises(ValueError):
            scheme.duration()

    def test_non_target_spans_gaps_and_zero_padding_stay_exact(self):
        original = np.full(4800, 0.2, np.float32)
        original[2400:2880] = 0
        candidate = np.full(4320, 0.7, np.float32)
        index = np.arange(len(candidate)), np.flatnonzero(original)
        spans = [dict(start_ms=1, end_ms=41), dict(start_ms=61, end_ms=193)]
        result = locked.combine(spans, original, index, candidate, ["reference", "edited"])
        self.assertTrue(np.array_equal(result[:61*24], original[:61*24]))
        self.assertTrue(np.all(result[2400:2880] == 0))
        self.assertAlmostEqual(result[3600], 0.7)
        self.assertTrue(np.array_equal(result[193*24:], original[193*24:]))
        self.assertEqual(len(locked.pcm(result, spans)), len(original)*2)
        with self.assertRaises(ValueError):
            locked.pcm(original, [dict(start_ms=100, end_ms=120)])

    def test_oversize_edit_reverts(self):
        en = dict(bucket="en", reading="I-P", text="IP")
        base = locked.Plan([Grid("a"*505, (2,)*505), Grid("Ipˈi", (3, 2, 3, 6))],
                           (2, 1, 1), np.ones((1, 256)), np.ones((1, 2056)), ["reference"]*2)
        alt = locked.change(None, [{"bucket": "ja"}, en], base, "stress",
                            lambda c: ("ˈI" if c == "I" else "pˈi", None))
        self.assertEqual(alt.sequence(), base.sequence())
        self.assertEqual(alt.reasons, ["symbol_limit"]*2)

    @unittest.skipUnless(os.getenv("TRILINGUAL_KOKORO_DIR") and find_spec("onnx"), "optional Kokoro model")
    def test_locked_model(self):
        from tools.voice import synthesize as speech
        model = locked.load(Path(os.environ["TRILINGUAL_KOKORO_DIR"]))
        engines = speech.frontends()
        parts = speech.phonemize(speech.plan("auto", "今天改 IP，いいよね？"), engines, model.tokenizer.vocab)
        base = locked.predict(model, parts)
        raw = locked.decode(model, base, 17)
        spans, audio, index = locked.timeline(parts, base, raw)
        self.assertTrue(np.array_equal(audio, locked.combine(spans, audio, index, raw, ["speaker"]*len(parts))))
        for mode in ("stress", "speaker"):
            alt = locked.change(model, parts, base, mode, engines["en"])
            self.assertEqual(alt.separators, base.separators)
            self.assertTrue(np.array_equal(alt.style[:, 128:], base.style[:, 128:]))
            self.assertIs(alt.pitch, base.pitch)
            self.assertEqual([sum(x.frames) for x in base.spans], [sum(x.frames) for x in alt.spans])
            if mode == "speaker":
                self.assertEqual(base.spans, alt.spans)
                self.assertFalse(np.array_equal(alt.style[:, :128], base.style[:, :128]))
            else:
                self.assertIn("edited", alt.reasons)
                self.assertTrue(np.array_equal(alt.style, base.style))
            decoded = locked.decode(model, alt, 17)
            out = locked.combine(spans, audio, index, decoded, alt.reasons)
            self.assertNotEqual(locked.pcm(audio, spans), locked.pcm(out, spans))
            for left, right in zip(spans, spans[1:]):
                gap = slice(left["end_ms"]*24, right["start_ms"]*24)
                self.assertTrue(np.array_equal(audio[gap], out[gap]))
        self.assertTrue(np.array_equal(raw, locked.decode(model, base, 17)))
        base.pitch[0, 0] = np.nan
        with self.assertRaisesRegex(ValueError, "locked inputs"):
            locked.decode(model, base, 17)
