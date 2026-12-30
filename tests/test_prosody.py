"""Independent checks for the experimental controls and the blinded listening form."""

import json
from importlib.util import find_spec
import os
from pathlib import Path
import random
from tempfile import TemporaryDirectory
import unittest

from tools.voice import blind, compare_prosody, prosody, synthesize as speech


class ProsodyTests(unittest.TestCase):
    def test_boundary_indices_account_for_pad_and_internal_spaces(self):
        parts = [dict(text="code review", bucket="en", phonemes="ab cd"),
                 dict(text="は、", bucket="ja", phonemes="wa,"),
                 dict(text="确认", bucket="zh", phonemes="qu"),
                 dict(text="test", bucket="en", phonemes="tt")]
        joins = prosody.boundaries(parts)
        self.assertEqual([(b.index, b.kind) for b in joins],
                         [(6, "attached"), (10, "punctuation"), (13, "switch")])

    def test_punctuation_on_either_side_of_an_external_segment(self):
        left = dict(text="test", phonemes="tˈɛst", bucket="en")
        right = dict(text="終わり", phonemes="owaɾi", bucket="ja")
        for key in ("text", "reading", "phonemes"):
            for parts in ((left, {**right, key: " 「 、終わり"}),
                          ({**left, key: "test， 」 "}, right)):
                with self.subTest(parts=parts):
                    index = 1 + len(parts[0]["phonemes"])
                    self.assertEqual(prosody.boundaries(parts), [prosody.Boundary(index, "punctuation")])

    def test_holdout_is_frozen(self):
        cases = compare_prosody.load_cases(Path(compare_prosody.__file__).with_name("holdout.json"))
        self.assertEqual(len(cases), 30)
        self.assertEqual(len({i["source"] for i in cases}), 30)
        self.assertEqual(sum(i["negative"] for i in cases), 9)
        for case in cases:
            plan = speech.plan("auto", case["source"])
            self.assertGreaterEqual(len({s["bucket"] for s in plan}), 2)
            self.assertEqual("".join(s["surface"] for s in plan), case["source"])

    @unittest.skipUnless(find_spec("numpy"), "optional numeric dependency")
    def test_speaker_reference_and_bounded_changes(self):
        import numpy as np

        table = np.arange(510 * 256, dtype=np.float32).reshape(510, 1, 256)
        old = table.copy()
        a, b = (prosody.anchored_style(table, length) for length in (12, 115))
        np.testing.assert_array_equal(table, old)
        np.testing.assert_array_equal(a[:, :128], b[:, :128])
        np.testing.assert_array_equal(a[:, 128:], old[11, :, 128:])
        caps = prosody.duration_caps(13, [prosody.Boundary(3, "attached"),
                                          prosody.Boundary(6, "punctuation"),
                                          prosody.Boundary(9, "switch")], 0.95)
        self.assertEqual(np.flatnonzero(caps < 1000).tolist(), [3, 9])
        self.assertEqual((caps[3], caps[9]), (1, 2))
        durations = np.array([1, 6, 1, 6, 1])
        pitch = np.r_[np.full(14, 110.), 0., 0., np.full(14, 155.)]
        for kind in ("same", "punctuation"):
            np.testing.assert_array_equal(prosody.pitch_gain(pitch, durations, [prosody.Boundary(2, kind)]), 1.)
        punctuated = prosody.boundaries([
            dict(text="a", phonemes="a", bucket="en"),
            dict(text=" ，你好", phonemes="ni", bucket="zh"),
        ])
        self.assertTrue((prosody.duration_caps(4, punctuated, 0.95) == np.iinfo(np.int64).max).all())
        np.testing.assert_array_equal(prosody.pitch_gain(pitch, durations, punctuated), 1.)
        gain = prosody.pitch_gain(pitch, durations, [prosody.Boundary(2, "switch")])
        self.assertTrue(gain[13] > 1 > gain[16])
        self.assertLessEqual(float(abs(12 * np.log2(gain)).max()), 0.75001)
        np.testing.assert_array_equal(gain[[0, 14, 15, -1]], 1.)
        with self.assertRaises(ValueError):
            prosody.pitch_gain(pitch[:-1], durations, [])

    @unittest.skipUnless(os.getenv("TRILINGUAL_KOKORO_DIR") and find_spec("onnx"), "optional prosody model")
    def test_real_prosody(self):
        with TemporaryDirectory() as tmp:
            bad = Path(tmp, "unsupported.onnx")
            bad.write_bytes(b"unexpected")
            with self.assertRaisesRegex(ValueError, "hash"):
                prosody.session_bytes(bad)
        model = speech.load_model(Path(os.environ["TRILINGUAL_KOKORO_DIR"]), prosody=True)
        parts = speech.phonemize(speech.plan("auto", "今日のテストは完了しました。"),
                                 speech.frontends(), model.tokenizer.vocab)
        timed, pcm = speech.render(parts, model, speech.DEFAULT_VOICE, 0.95, prosody=True)
        self.assertGreater(len(pcm), 4800)
        self.assertEqual([s["phonemes"] for s in timed], [s["phonemes"] for s in parts])
        self.assertLessEqual(timed[2]["start_ms"] - timed[1]["end_ms"], 26)


class BlindTests(unittest.TestCase):
    def test_design_reverses_each_pair_and_balances_position(self):
        a, b = [dict(pairs) for pairs in blind.design(30, random.Random(41))]
        self.assertEqual(list(a.values()).count("A"), 15)
        self.assertTrue(all(a[i] != b[i] for i in range(30)))
        self.assertNotEqual(list(a), list(b))

    def test_forms_hide_reference_and_score_partial_ballots(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            items = []
            for i in range(2):
                item = dict(id=f"H{i}", category="private-category", source="private-text",
                            focus="hidden-target", expected="hidden-reading", negative=False)
                for side, sample in (("before", 8000), ("after", 4000)):
                    filename = f"H{i}-{side}.wav"
                    speech.save_wav(root / filename, sample.to_bytes(2, "little") * 2400)
                    item[side] = dict(file=filename)
                items.append(item)
            manifest = root / "manifest.json"
            manifest.write_text(json.dumps(dict(items=items)), encoding="utf-8")
            out = root / "forms"
            blind.create_forms(manifest, out)
            keys = json.loads((out / "key.json").read_text(encoding="utf-8"))
            self.assertEqual(len(keys), 2)
            html = (out / "listen-1.html").read_text(encoding="utf-8")
            self.assertNotIn("第三阶段", html)
            self.assertEqual(html.count("data:audio/wav;base64,"), 4)
            for label in ("private-text", "hidden-target", "hidden-reading", "H1-after.wav"):
                self.assertNotIn(label, html)
            session = next(iter(keys))
            ballot = dict(session=session, answers=[
                dict(id=q, voice=ref["enhanced"], flow="tie", pause="unsure", overall="",
                     heardA="one", heardB="two", notes="") for q, ref in keys[session].items()])
            result = blind.score(keys, ballot)
            for label, outcome in (("voice", "after"), ("flow", "tie"), ("pause", "unsure"),
                                   ("overall", "missing")):
                self.assertEqual(result["totals"][label][outcome], 2)
            with self.assertRaises(ValueError):
                blind.score(keys, dict(ballot, session="other"))
            with self.assertRaises(ValueError):
                blind.score(keys, dict(ballot, answers=ballot["answers"][:1] * 2))

    def test_rms_match_and_local_files_only(self):
        a, b = blind.level_pair([4000, -4000], [2000, -2000])
        self.assertEqual(list(a), [2000, -2000])
        self.assertEqual(a, b)
        with self.assertRaises(ValueError):
            blind.read_audio(Path.cwd(), "../outside.wav")
