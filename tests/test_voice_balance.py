"""Paired speech rate and speaker controls."""

from importlib.util import find_spec
import unittest

from tools.voice import speech_edges


@unittest.skipUnless(find_spec("numpy"), "optional numeric dependency")
class SpeechEdgesTests(unittest.TestCase):
    def test_limits_and_internal_pauses(self):
        import numpy as np

        # A soft final consonant must remain, even if separated from the loudest part.
        pcm = np.repeat([0.] * 16 + [1.] * 10 + [0.] * 36 + [0.01] + [0.] * 14, 240)
        original = pcm.copy()
        self.assertEqual(speech_edges.activity_bounds(pcm), (16 * 240, 63 * 240))
        start, stop = speech_edges.guarded_bounds(pcm)
        self.assertEqual((start, stop), (10 * 240, 75 * 240))
        np.testing.assert_array_equal(pcm, original)
        self.assertEqual(speech_edges.activity_bounds(pcm[start:stop]), (6 * 240, 53 * 240))

    def test_caps_and_partial_last_frame(self):
        pcm = [0.] * 24000 + [1.] * 240 + [0.] * 24000
        self.assertEqual(speech_edges.guarded_bounds(pcm), (2880, len(pcm) - 2880))
        pcm.append(0.01)
        self.assertEqual(speech_edges.activity_bounds(pcm), (24000, len(pcm)))
        self.assertEqual(speech_edges.guarded_bounds(pcm), (2880, len(pcm)))
        self.assertEqual(speech_edges.guarded_bounds([1.]), (0, 1))
        self.assertEqual(speech_edges.guarded_bounds([32767] * 241), (0, 241))

    def test_compact_is_an_exact_slice_and_keeps_gaps(self):
        import numpy as np

        samples = np.repeat([0] * 15 + [3000] * 11 + [0] * 6 + [-32768] * 14 + [0] * 30, 240)
        raw = samples.astype("<i2").tobytes()
        spans = [dict(start_ms=110, end_ms=260), dict(start_ms=320, end_ms=760)]
        adjusted, pcm = speech_edges.compact_recording(spans, raw)
        self.assertEqual(pcm, raw[90*48:-120*48])
        self.assertEqual(adjusted, [dict(start_ms=20, end_ms=170), dict(start_ms=230, end_ms=550)])
        self.assertEqual(spans[0]["start_ms"], 110)
        missing = [dict(start_ms=0, end_ms=50), spans[1]]
        self.assertEqual(speech_edges.compact_recording(missing, raw), (missing, raw))

    def test_reject_invalid_audio(self):
        for bad in ([], [0.0], [float("nan")], [[1.0]]):
            with self.assertRaises(ValueError):
                speech_edges.activity_bounds(bad)

    def test_rebase_preserves_internal_intervals(self):
        from dataclasses import dataclass
        import numpy as np
        from tools.voice import prosody

        @dataclass(frozen=True)
        class Time:
            phoneme: str
            start: float
            end: float

        pcm = np.repeat([0.] * 20 + [0.8] * 12 + [0.] * 20 + [0.5] * 10 + [0.] * 25, 240)
        times = [Time("a", 0.15, 0.32), Time(" ", 0.32, 0.52), Time("b", 0.52, 0.72)]
        trimmed, shifted = prosody.trim_edges(pcm, times)
        np.testing.assert_array_equal(trimmed, pcm[2880:-2880])
        self.assertEqual([t.phoneme for t in shifted], ["a", " ", "b"])
        for a, b in zip(times, shifted):
            self.assertAlmostEqual(a.end - a.start, b.end - b.start)
            self.assertAlmostEqual(b.start, a.start - 0.12)
        padded = [Time("s", 0.01, 0.03), *times]
        self.assertIs(prosody.trim_edges(pcm, padded)[0], pcm)

    def test_english_budget_per_word(self):
        import numpy as np
        from tools.voice import prosody

        parts = [dict(bucket="en", phonemes="ˈæt fˈi"), dict(bucket="ja", phonemes="wa")]
        durations = np.ones(2 + len("ˈæt fˈi wa"), dtype=np.int64)
        before = prosody.english_floor(parts, durations, 0.95)
        after = prosody.english_floor(parts, durations, 0.95, balanced=True)
        self.assertEqual((before - 1).sum(), 6)
        self.assertEqual((after - 1).sum(), 4)
        self.assertEqual(np.flatnonzero(after > 1).tolist(), [2, 5])


class BalanceTests(unittest.TestCase):
    def test_cli_is_opt_in(self):
        from tools.voice import synthesize
        import subprocess
        import sys

        for extra in ([], ["--baseline"], ["--prosody"], ["--clarity"], ["--voice", "am_michael"]):
            argv = [sys.executable, synthesize.__file__, "--balanced", *extra]
            if extra:
                argv.extend(["--output", "unused.wav"])
            result = subprocess.run(argv, input=b"", capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn(b"--balanced", result.stderr.splitlines()[-1])

    def test_pinned_pairs(self):
        from pathlib import Path
        from tools.voice import compare_prosody, synthesize

        path = Path(compare_prosody.__file__).with_name("balance_cases.json")
        rows = compare_prosody.load_cases(path, compare_prosody.BALANCE)
        self.assertEqual(len(rows), 18)
        self.assertEqual(len({item["source"] for item in rows}), 18)
        self.assertEqual([item["id"] for item in rows], [f"R{i:02d}" for i in range(1, 19)])
        for item in rows:
            plan = synthesize.plan("auto", item["source"])
            self.assertEqual(sum(s["bucket"] == "en" for s in plan), 1)

    def test_compact_has_a_separate_confirmation_set(self):
        from pathlib import Path
        from tools.voice import compare_prosody, synthesize

        path = Path(compare_prosody.__file__).with_name("compact_cases.json")
        rows = compare_prosody.load_cases(path, compare_prosody.COMPACT)
        self.assertEqual(len(rows), 12)
        self.assertEqual(len({row["source"] for row in rows}), 12)
        for row in rows:
            languages = {s["bucket"] for s in synthesize.plan("auto", row["source"])}
            self.assertEqual(languages, {"zh", "ja"} if row["category"] == "zh-ja" else {"zh", "ja", "en"})

    def test_telemetry_disabled_before_first_runtime_import(self):
        import builtins
        import os
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from tools.voice import synthesize

        original = builtins.__import__

        def stop_at_runtime(name, *args, **kwargs):
            if name == "onnxruntime" or name.startswith("kokoro_onnx"):
                self.assertEqual(os.environ.get("ORT_DISABLE_TELEMETRY"), "1")
                raise ImportError("reached runtime")
            return original(name, *args, **kwargs)

        with TemporaryDirectory() as folder, patch.dict(os.environ, ORT_DISABLE_TELEMETRY="0"):
            for name in ("kokoro-v1.0.onnx", "voices-v1.0.bin"):
                Path(folder, name).touch()
            with patch("builtins.__import__", stop_at_runtime), self.assertRaisesRegex(ImportError, "reached runtime"):
                synthesize.load_model(Path(folder))
