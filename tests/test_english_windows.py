"""Exercise the paired SenseVoice diagnostic without a model or ffmpeg."""

from array import array
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from tools.voice import check_english as probe
from tools.voice.synthesize import save_wav


def clip(text="team", **options):
    span = dict(text=text, lang="en-US", start_ms=20, end_ms=150, source_start=0)
    span.update(options)
    return dict(file="take.wav", segments=[span])


class EnglishWindowsTests(unittest.TestCase):
    def test_matching_uses_whole_words_and_preserves_script_barriers(self):
        positives = [("AI", "试试Ａ.Ｉ。"), ("PDF", "p d f file"), ("PDF", "pd f"),
                     ("URL", "u rl"), ("cafe", "café"),
                     ("lunch", "Lunch shot"), ("code review", "the code-review!"), ("don't", "don’t")]
        negatives = [("AI", "train"), ("team", "teams"), ("team", "tea m"), ("hotel", "hot el"),
                     ("link", "li nk"), ("code review", "codereview"), ("it", "site"), ("AI", "AのI"),
                     ("code review", "code revision"), ("code review", "code和review")]
        for ref, text in positives + negatives:
            with self.subTest(ref=ref, text=text):
                self.assertEqual(probe.matches(probe.english_key(ref), text), (ref, text) in positives)
        for ref in ("", "日本語", "AのI"):
            with self.assertRaises(ValueError):
                probe.english_key(ref)

    def test_negation_counts_only_explicitly_marked_sentences(self):
        rows = [dict(id="n", negative=True, before=dict(whole=dict(text="しないで")),
                     after=dict(whole=dict(text="して"))), dict(id="skip", negative=False)]
        self.assertEqual(probe.negation_flags(rows), dict(total=1, before=dict(present=1, missing=[]),
                                                         after=dict(present=0, missing=["n"])))
        for text in ("不能", "haven't", "いらない"):
            self.assertTrue(probe.cues(text))
        self.assertFalse(probe.cues("notes for Nora"))

    def test_pairs_share_one_target(self):
        self.assertEqual(probe.english_index(dict(before=clip(), after=clip(start_ms=50))), 0)
        multiple = dict(segments=clip()["segments"] * 2)
        with self.assertRaises(ValueError):
            probe.english_index(dict(before=multiple, after=multiple))
        for changed in (clip("other"), clip(lang="ja-JP"), clip(source_start=2), clip(phonemes="x")):
            with self.assertRaises(ValueError):
                probe.english_index(dict(before=clip(), after=changed))

    def test_windows_clamp_before_padding_and_decode_with_separate_languages(self):
        samples = array("h", [1]) * (200 * 24)
        calls = []

        def decode(engine, pcm, key):
            calls.append((engine, pcm))
            return dict(hit=True)

        with patch.object(probe, "read_audio", return_value=samples), patch.object(probe, "decode", decode):
            result = probe.measure(clip(), None, 0, "team", "auto", "en")
        self.assertEqual(calls[0], ("auto", samples))
        pad = array("h", [0]) * (150 * 24)
        self.assertEqual(calls[1:], [("en", pad + samples[20*24:150*24] + pad),
                                     ("en", pad + samples + pad), ("en", pad + samples + pad)])
        self.assertEqual(result["lead100_tail100"]["start_ms"], 0)
        self.assertEqual(result["lead55_tail50"]["end_ms"], 200)

    def test_asymmetric_margins_retain_real_samples(self):
        samples = array("h", [1]) * (500 * 24)
        with (patch.object(probe, "read_audio", return_value=samples),
              patch.object(probe, "decode", return_value={})):
            windows = probe.measure(clip(start_ms=150, end_ms=300), None, 0, "team", "auto", "en")
        self.assertEqual(windows["lead55_tail50"], dict(start_ms=95, end_ms=350))
        self.assertEqual(windows["lead100_tail100"], dict(start_ms=50, end_ms=400))

    def test_bad_boundaries_and_parent_traversal_fail(self):
        with TemporaryDirectory() as tmp, patch.object(probe, "decode", return_value={}):
            folder = Path(tmp).resolve()
            save_wav(folder / "take.wav", b"\1\0" * 4800)
            for start, end in ((-1, 150), (20, 20), (10, 201), (True, 150)):
                with self.assertRaises(ValueError):
                    probe.measure(clip(start_ms=start, end_ms=end), folder, 0, "team", None, None)
            with self.assertRaises(ValueError):
                probe.measure({**clip(), "file": "../take.wav"}, folder, 0, "team", None, None)

    def test_whole_transcripts_without_english_are_excluded_from_counts(self):
        ja = clip("はい", lang="ja-JP")
        pairs = [dict(id="one", before=ja, after=ja), dict(id="two", before=clip(), after=clip())]
        with (TemporaryDirectory() as tmp,
              patch.object(probe.dictate, "load_recognizer", return_value=None),
              patch.object(probe.dictate, "decode", side_effect=[("はい", "ja")] * 2
                           + [("steam", "en")] * 4 + [("team", "en")] * 4),
              patch.object(probe.subprocess, "run", return_value=Mock(stdout=b"\1\0")),
              patch.object(probe.subprocess, "check_output", return_value="ffmpeg"),
              patch.object(probe, "digest", return_value="digest"),
              patch.object(probe, "version", return_value="test")):
            manifest = Path(tmp, "manifest.json")
            manifest.write_text(json.dumps(dict(items=pairs)), encoding="utf-8")
            save_wav(Path(tmp, "take.wav"), b"\1\0" * 4800)
            report = probe.check(manifest, Path(tmp))
        self.assertIsNone(report["items"][0]["after"]["whole"]["hit"])
        for result in report["summary"].values():
            self.assertEqual(result["total"], 1)
            self.assertEqual(result["gained"], 1)
            self.assertEqual(result["before"]["hits"], 0)
            self.assertEqual(result["after"]["hits"], 1)
        self.assertIsNone(probe.stats([], "whole")["after"]["rate"])
