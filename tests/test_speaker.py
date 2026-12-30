"""Check the whole-utterance cosine metric without a model or external dependencies."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock
import wave

from tools.voice import measure_speaker as speaker


class SpeakerTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        self.manifest = root / "manifest.json"
        self.items = []
        for i, category in enumerate(("a", "b", "a")):
            item = dict(id=str(i), category=category)
            for side in ("before", "after"):
                name = f"{i}-{side}.wav"
                with wave.open(str(root / name), "wb") as dst:
                    dst.setparams((1, 2, 24000, 0, "NONE", ""))
                    dst.writeframes(b"\x00\x40" * 240)
                item[side] = dict(file=name)
            self.items.append(item)

    def measure(self, extractor):
        self.manifest.write_text(json.dumps(dict(items=self.items)), encoding="utf-8")
        return speaker.measure(self.manifest, extractor)

    def test_unequal_groups_and_normalized_within_version_cosines(self):
        extractor = Mock()
        x, y = [2] + [0] * 191, [0, 3] + [0] * 190
        # Before is X, Y, X. After is X, X, X.
        extractor.compute.side_effect = [x, x, y, x, x, x]
        result = self.measure(extractor)
        self.assertEqual(result["whole_wav_count"], 6)
        self.assertEqual(result["category_counts"], {"a": 2, "b": 1})
        self.assertEqual(result["all_pairs"]["pairs"], 3)
        self.assertAlmostEqual(result["all_pairs"]["before"], 1 / 3)
        self.assertEqual(result["within_categories"]["before"], 1)
        self.assertEqual(result["across_categories"],
                         dict(pairs=2, before=0, after=1, after_minus_before=1))
        extractor.create_stream.return_value.accept_waveform.assert_called_with(24000, [0.5] * 240)

    def test_pooled_languages_exclude_separators_and_compare_within_version(self):
        for item in self.items:
            for version in speaker.VERSIONS:
                item[version]["segments"] = [
                    dict(lang="zh-CN", phonemes="x", start_ms=0, end_ms=4),
                    dict(lang="en-US", phonemes="y", start_ms=6, end_ms=10)]
        extractor = Mock()
        x, y = [2] + [0] * 191, [0, 3] + [0] * 190
        extractor.compute.side_effect = [x, y, y, y]
        report = speaker.pool_languages(self.manifest.parent, self.items, extractor)
        self.assertEqual(report["seconds"]["after"], {"zh-CN": 0.012, "en-US": 0.012})
        self.assertEqual(report["cosine"], [dict(languages=["en-US", "zh-CN"], before=0, after=1)])
        self.items[0]["after"]["segments"][0]["end_ms"] = 7
        with self.assertRaisesRegex(ValueError, "offsets"):
            speaker.pool_languages(self.manifest.parent, self.items, extractor)

    def test_reject_reused_id_or_file(self):
        self.items[1]["id"] = self.items[0]["id"]
        with self.assertRaises(ValueError):
            self.measure(Mock())
        self.items[1]["id"] = "1"
        self.items[1]["before"] = self.items[0]["before"]
        with self.assertRaises(ValueError):
            self.measure(Mock())

    def test_reject_external_path_and_unknown_model(self):
        self.items[0]["before"]["file"] = "../outside.wav"
        with self.assertRaises(ValueError):
            self.measure(Mock())
        with self.assertRaises(ValueError):
            speaker.load_extractor(self.manifest)

    def test_reject_silent_audio_and_invalid_vectors(self):
        with self.assertRaises(ValueError):
            speaker.embed(Mock(), [0] * 240)
        for vector in ([1], [0] * 192, [float("nan")] * 192):
            extractor = Mock()
            extractor.compute.return_value = vector
            with self.assertRaises(ValueError):
                speaker.embed(extractor, [1] * 240)
