"""Diagnostic contracts. No model, weights, audio device or network required."""

from array import array
from copy import deepcopy
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from tools.voice import check_contrast as probe
from tools.voice import compare_prosody, synthesize


def pair():
    result = []
    for i, (yes, no) in enumerate([("要", "不要"), ("不要", "要")]):
        parts = [dict(lang="zh-CN", text=yes, start_ms=0, end_ms=60),
                 dict(lang="en-US", text="IP", start_ms=65, end_ms=100)]
        result.append(dict(id=str(i), category="zh", focus="IP", negative=bool(i),
                           cue=yes, opposite=no, cue_index=0,
                           before=dict(segments=parts), after=dict(segments=deepcopy(parts))))
    return result


class ContrastTests(unittest.TestCase):
    def test_only_count_the_reference_phrase(self):
        self.assertEqual(probe.verdict("鉴别吧", "先别拔", "先拔"), "unknown")
        self.assertEqual(probe.verdict("不 要", "要", "不要"), "opposite")
        self.assertEqual(probe.verdict("不要，还是要", "不要", "要"), "conflict")
        self.assertEqual(probe.verdict("は読みません", "読みません", "読みます"), "target")
        with self.assertRaises(ValueError):
            probe.verdict("不", "不 ", "不")

    def test_bad_pairs_and_shifting_offsets(self):
        probe.validate(pair())
        for changes in (dict(negative=True), dict(cue_index=1), dict(focus="AI"), dict(opposite="")):
            cases = pair()
            cases[0].update(changes)
            with self.assertRaises(ValueError):
                probe.validate(cases)
        cases = pair()
        cases[1]["after"]["segments"][0]["end_ms"] -= 1
        with self.assertRaises(ValueError):
            probe.validate(cases)

    def test_same_samples_in_different_decoding_contexts(self):
        cases = pair()
        samples = array("h", [7]) * 2400
        pool = {key: key for key in ("auto", "en", "zh")}
        rows = []
        for item in cases:
            with patch.object(probe.en, "decode", side_effect=lambda lang, pcm, key: dict(text="要 I P")) as call:
                output = probe.analyze(item, item["before"], samples, pool)
                self.assertEqual([c.args[0] for c in call.call_args_list], ["auto", "en", "en", "zh", "zh"])
                for i in (0, 1, 3):
                    self.assertIs(call.call_args_list[i].args[1], samples)
                english = call.call_args_list[2].args[1]
                self.assertEqual(english[3600:-3600], samples[65*24:])
                self.assertEqual(sum(english[:3600]) + sum(english[-3600:]), 0)
                self.assertTrue(all(c.args[2] is None for c in call.call_args_list))
                rows.append(dict(before=output, after=output))
        summary = probe.summarize(rows)["before"]["local"]
        self.assertEqual(summary["pairs"], 0)
        self.assertEqual(summary["polarity"], {"target": 1, "opposite": 1})
        self.assertEqual(summary["english"], 2)
        with self.assertRaises(ValueError):
            probe.cut(samples, dict(start_ms=5, end_ms=101))

    def test_pinned_contrasts_and_automatic_language_plans(self):
        path = Path(compare_prosody.__file__).with_name("contrast_cases.json")
        items = compare_prosody.load_cases(path, compare_prosody.CONTRAST)
        self.assertEqual(len(items), 16)
        self.assertEqual(len({r["focus"] for r in items}), 8)
        for row in items:
            spans = synthesize.plan("auto", row["source"])
            self.assertEqual({s["bucket"] for s in spans}, {"ja", "en", "zh"})
            row.update(before=dict(segments=spans), after=dict(segments=spans))
        probe.validate(items)

    def test_timbre_is_opt_in(self):
        for args in ([], ["--baseline"], ["--compact"], ["--balanced"], ["--prosody"],
                     ["--clarity"], ["--voice", "am_michael"]):
            options = [*args, "--output", "unused.wav"] if args else []
            p = subprocess.run([sys.executable, synthesize.__file__, "--timbre", *options],
                               input=b"", capture_output=True)
            self.assertEqual(p.returncode, 2)
            self.assertIn(b"--timbre", p.stderr.splitlines()[-1])
