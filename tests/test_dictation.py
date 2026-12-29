"""Offline tests for the Skill's audio path. No ASR weights or microphone required."""

from array import array
import importlib.util
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import wave

from trilingual.installer import install_skill
from trilingual.resources import resource_root


def write_wav(path, samples, rate=16000):
    with wave.open(str(path), "wb") as target:
        target.setparams((1, 2, rate, 0, "NONE", ""))
        target.writeframes(samples)


def sound(ms):
    return array("h", [1024]).tobytes() * (ms * 16)


def quiet(ms):
    return bytes(ms * 32)


class FakeRecognizer:
    """Independent streams with deliberately conflicting whole and local results."""

    def __init__(self, *answers):
        self.answers = iter(answers)
        self.lengths = []

    def create_stream(self):
        def accept(rate, samples):
            assert rate == 16000
            assert max(samples) == 1024 / 32768
            self.lengths.append(len(samples))

        return SimpleNamespace(accept_waveform=accept)

    def decode_stream(self, stream):
        text, lang = next(self.answers)
        stream.result = SimpleNamespace(text=text, lang=lang)


class DictationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.wav = self.root / "-原音 $(echo 1).wav"
        self.model = self.root / "model"
        script = resource_root() / "skills/trilingual/scripts/dictate.py"
        spec = importlib.util.spec_from_file_location("dictate", script)
        self.tool = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.tool)

    def transcribe(self, frames, engine, window=None):
        write_wav(self.wav, frames)
        with patch.object(self.tool, "load_recognizer", return_value=engine) as load:
            report = self.tool.transcribe(self.wav, self.model, window)
        load.assert_called_once_with(self.model)
        return report

    def test_preserves_whole_and_three_ordered_candidates(self):
        engine = FakeRecognizer(("单语粗稿", "<|zh|>"), ("明天的", "<|zh|>"),
                                ("code review", "<|en|>"), ("は何時ですか？", "<|ja|>"))
        data = self.transcribe(quiet(300) + quiet(600).join([sound(500)] * 3), engine)
        self.assertEqual((data["status"], data["strategy"], data["whole"]), ("ok", "pauses", "单语粗稿"))
        self.assertEqual(data["segments"], [
            dict(start_ms=100, end_ms=1000, text="明天的", language_hint="zh"),
            dict(start_ms=1200, end_ms=2100, text="code review", language_hint="en"),
            dict(start_ms=2300, end_ms=3000, text="は何時ですか？", language_hint="ja"),
        ])

    def test_isolated_click_does_not_create_a_spurious_language_switch(self):
        frames = sound(300) + quiet(800) + sound(20) + quiet(800) + sound(300)
        data = self.transcribe(frames, FakeRecognizer(("hi你好", ""), ("hi", "<|en|>"), ("你好", "<|zh|>")))
        self.assertEqual([s["text"] for s in data["segments"]], ["hi", "你好"])

    def test_short_pause_does_not_split_or_change_a_single_language(self):
        engine = FakeRecognizer(("退出三语模式", "<|zh|>"))
        data = self.transcribe(sound(200) + quiet(580) + sound(200), engine)
        self.assertEqual(data["strategy"], "single")
        self.assertEqual(data["segments"][0]["text"], "退出三语模式")
        self.assertEqual(engine.lengths, [980 * 16])

    def test_no_pause_probes_are_not_spliced(self):
        engine = FakeRecognizer(("原稿", ""), ("code", "<|en|>"), ("gold", "<|en|>"), ("はい", "<|ja|>"))
        data = self.transcribe(sound(9000), engine, (1000, 7200))
        self.assertEqual(data["strategy"], "overlap")
        self.assertEqual(data["whole"], "原稿")
        self.assertEqual([(s["start_ms"], s["end_ms"], s["text"]) for s in data["segments"]],
                         [(1000, 5000, "code"), (3000, 7000, "gold"), (5000, 7200, "はい")])

    def test_skips_silent_windows_and_stops_at_first_window_reaching_end(self):
        engine = FakeRecognizer(("hey", ""), ("hey", ""))
        data = self.transcribe(sound(1000) + quiet(8000), engine)
        self.assertEqual(len(data["segments"]), 1)
        self.assertIsNone(data["segments"][0]["language_hint"])
        engine = FakeRecognizer(*[("hey", "")] * 3)
        self.transcribe(sound(6000), engine)
        self.assertEqual(engine.lengths, [96000, 64000, 64000])

    def test_fractional_end_and_blank_decode(self):
        frames = sound(4000) + sound(1)[:2]
        data = self.transcribe(frames, FakeRecognizer(("", ""), ("", ""), ("", "")))
        self.assertEqual(data["status"], "unrecognized")
        end = data["segments"][-1]["end_ms"]
        self.assertEqual(end, 4001)
        engine = FakeRecognizer(("a", "<|en|>"))
        self.transcribe(frames, engine, (3990, end))
        self.assertEqual(engine.lengths, [161])

    def test_silent_selection_does_not_load_model(self):
        write_wav(self.wav, sound(800) + quiet(500))
        with patch.object(self.tool, "load_recognizer") as load:
            data = self.tool.transcribe(self.wav, self.model, (800, 1300))
        load.assert_not_called()
        self.assertEqual(data, dict(status="no_speech", strategy="none", whole="", segments=[]))

    def test_invalid_inputs_are_rejected_before_inference(self):
        with patch.object(self.tool, "load_recognizer") as load:
            for frames, rate in [(b"", 16000), (sound(30001), 16000), (sound(50), 8000)]:
                write_wav(self.wav, frames, rate)
                with self.assertRaises(ValueError):
                    self.tool.transcribe(self.wav, self.model)
            write_wav(self.wav, sound(1000))
            for window in [(-1, 10), (0, 1001), (100, 100), (10, 2)]:
                with self.assertRaises(ValueError):
                    self.tool.transcribe(self.wav, self.model, window)
            self.wav.write_bytes(self.wav.read_bytes()[:-2])
            with self.assertRaises(ValueError):
                self.tool.transcribe(self.wav, self.model)
        load.assert_not_called()

    def test_both_paths_must_be_local_before_any_file_probe(self):
        paths = ("https://files.invalid/speech", "smb://share.invalid/data", "file://remote/a",
                 "//share.invalid/disk/test", r"\\share.invalid\disk\test",
                 r"\\?\UNC\share.invalid\disk\test", r"/\share.invalid\disk")
        with patch.object(Path, "is_file", return_value=False) as probe:
            for path in paths:
                for audio, model in [(Path(path), self.model), (self.wav, Path(path))]:
                    with self.subTest(audio=audio, model=model):
                        with self.assertRaisesRegex(ValueError, "local paths"):
                            self.tool.transcribe(audio, model)
                        probe.assert_not_called()

    def test_bad_frame_alignment_and_byte_rate_fail_before_silence_detection(self):
        write_wav(self.wav, quiet(200))
        good = self.wav.read_bytes()
        for alignment, rate in [(0, 32000), (4, 32000), (2, 64000), (4, 64000)]:
            with self.subTest(alignment=alignment, rate=rate):
                self.wav.write_bytes(good[:28] + rate.to_bytes(4, "little")
                                     + alignment.to_bytes(2, "little") + good[34:])
                with patch.object(self.tool, "load_recognizer") as load:
                    with self.assertRaisesRegex(ValueError, "frame alignment or byte rate"):
                        self.tool.transcribe(self.wav, self.model, (100, 200))
                    load.assert_not_called()
                proc = subprocess.run(
                    [sys.executable, "-ISB", self.tool.__file__, "--window-ms", "100", "200",
                     "--", str(self.wav), str(self.model)], capture_output=True,
                )
                self.assertEqual(proc.returncode, 2)
                self.assertFalse(proc.stdout)
                self.assertIn(b"frame alignment or byte rate", proc.stderr)

    def test_broken_model_tokens_return_a_clean_cli_error(self):
        write_wav(self.wav, sound(400))
        with (patch.object(self.tool, "load_recognizer") as load,
              patch.object(sys, "argv", ["dictate.py", "--", str(self.wav), str(self.model)]),
              patch.object(sys, "stdout", new_callable=StringIO) as stdout,
              patch.object(sys, "stderr", new_callable=StringIO) as stderr):
            load.return_value.decode_stream.side_effect = IndexError("_Map_base::at")
            with self.assertRaises(SystemExit) as failure:
                self.tool.main()
        self.assertEqual(failure.exception.code, 2)
        self.assertFalse(stdout.getvalue())
        self.assertIn("tokens.txt", stderr.getvalue())
        self.assertNotIn("Traceback", stderr.getvalue())
        self.assertNotIn("_Map_base", stderr.getvalue())
        self.assertNotIn(str(self.root), stderr.getvalue())

    def test_requires_whole_pcm16_samples_even_with_metadata(self):
        write_wav(self.wav, quiet(200))
        good = self.wav.read_bytes()
        for problem in (good[:34] + (12).to_bytes(2, "little") + good[36:],
                        good[:40] + (len(good) - 45).to_bytes(4, "little") + good[44:]):
            self.wav.write_bytes(problem)
            with self.subTest(header=problem[:44]), self.assertRaises(ValueError):
                self.tool.transcribe(self.wav, self.model)

        # A padded ancillary chunk can move fmt away from the usual fixed offset.
        chunk = b"JUNK" + (3).to_bytes(4, "little") + b"abc\0"
        size = len(good) + len(chunk) - 8
        self.wav.write_bytes(b"RIFF" + size.to_bytes(4, "little") + good[8:12] + chunk + good[12:])
        self.assertEqual(self.tool.transcribe(self.wav, self.model)["status"], "no_speech")

    def test_installed_skill_works_outside_checkout_without_sdk(self):
        action, = install_skill("antigravity", project_dir=self.root)
        skill = action.destination
        script = skill / "scripts/dictate.py"
        self.assertIn("references/dictation.md", (skill / "SKILL.md").read_text(encoding="utf-8"))
        self.assertTrue((skill / "references/dictation.md").is_file())

        def invoke(*args):
            return subprocess.run([sys.executable, "-ISB", "-X", "utf8", str(script), *args,
                                   "--", self.wav.name, str(self.model)], cwd=self.root,
                                  capture_output=True, encoding="utf-8")

        write_wav(self.wav, quiet(200))
        result = invoke()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["status"], "no_speech")
        write_wav(self.wav, sound(200))
        missing_model = invoke()
        self.assertEqual(missing_model.returncode, 2)
        self.assertIn("model.int8.onnx", missing_model.stderr)
        self.model.mkdir()
        for name in ("model.int8.onnx", "tokens.txt"):
            (self.model / name).write_bytes(b"dummy")
        missing_sdk = invoke()
        self.assertIn("sherpa-onnx", missing_sdk.stderr)
        self.wav.write_bytes(b"not audio")
        for failure in (missing_sdk, missing_model, invoke(), invoke("--window-ms", "0", "oops")):
            self.assertEqual(failure.returncode, 2)
            self.assertFalse(failure.stdout)
            self.assertNotIn("Traceback", failure.stderr)
