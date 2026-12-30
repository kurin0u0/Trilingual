"""The tone experiment must not change the timeline or synthesize another take."""

from importlib.util import find_spec
import unittest

from tools.voice import timbre


@unittest.skipUnless(find_spec("numpy"), "optional numeric dependency")
class TimbreTests(unittest.TestCase):
    def setUp(self):
        import numpy as np

        self.parts = [dict(start_ms=10, end_ms=110, lang="ja-JP"),
                      dict(start_ms=135, end_ms=235, lang="en-US")]
        x = np.full(240 * 25, 5, dtype="<i2")
        t = np.arange(2400) / 24000
        x[240:2640] = 1300 * np.sin(2 * np.pi * 450 * t)
        x[3240:5640] = 6500 * np.sin(2 * np.pi * 1250 * t)
        self.pcm = x.tobytes()

    def test_boundaries_and_gaps_untouched(self):
        import numpy as np

        result = timbre.align(self.parts, self.pcm)
        self.assertEqual(len(result), len(self.pcm))
        self.assertEqual(result, timbre.align(self.parts, self.pcm))
        for a, b in [(0, 241), (2639, 3241), (5639, 6000)]:
            self.assertEqual(result[2*a:2*b], self.pcm[2*a:2*b])
        def jump(raw):
            x = np.frombuffer(raw, dtype="<i2").astype(float)
            return np.linalg.norm(x[3240:5640]) / np.linalg.norm(x[240:2640])
        self.assertLess(jump(result), jump(self.pcm))

    def test_bypass_without_two_usable_languages_or_headroom(self):
        for change in (dict(lang="ja-JP"), dict(end_ms=195)):
            parts = [self.parts[0], dict(self.parts[1], **change)]
            self.assertEqual(timbre.align(parts, self.pcm), self.pcm)
        for raw in (bytes(len(self.pcm)), b"\0\x80" + self.pcm[2:]):
            self.assertEqual(timbre.align(self.parts, raw), raw)

    def test_reject_bad_offsets(self):
        for start, end in [(109, 235), (135, 251), (135.5, 240), (135, 135)]:
            parts = [self.parts[0], dict(self.parts[1], start_ms=start, end_ms=end)]
            with self.assertRaises(ValueError):
                timbre.align(parts, self.pcm)


class LevelTests(unittest.TestCase):
    def test_low_energy_frames_and_partial_frame(self):
        from tools.voice.measure_timbre import active_db

        self.assertAlmostEqual(active_db([0]*240 + [16384]), -6.0206, places=4)
        with self.assertRaises(ValueError):
            active_db([0]*300)

    def test_gap_integrity(self):
        from unittest.mock import patch
        from tools.voice import measure_timbre as measure

        spans = [dict(start_ms=0, end_ms=2, lang="zh-CN"),
                 dict(start_ms=3, end_ms=5, lang="en-US")]
        clip = dict(segments=spans, file="example.wav")
        item = dict(id="1", before=clip, after=clip)
        a = [20]*48 + [0]*24 + [40]*48
        b = [30]*48 + [0]*24 + [30]*48
        with patch.object(measure.speaker, "read_audio", side_effect=[a, b]):
            diff, = measure.changes(item, None)
            self.assertAlmostEqual(diff["before"], 6.0206, places=4)
            self.assertEqual(diff["after"], 0)
        b[55] = 5
        with patch.object(measure.speaker, "read_audio", side_effect=[a, b]):
            with self.assertRaisesRegex(ValueError, "outside"):
                measure.changes(item, None)
