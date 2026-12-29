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

    def test_reject_invalid_audio(self):
        for bad in ([], [0.0], [float("nan")], [[1.0]]):
            with self.assertRaises(ValueError):
                speech_edges.activity_bounds(bad)
