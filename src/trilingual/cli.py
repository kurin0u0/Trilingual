"""Command-line interface for the Trilingual toolkit."""

from __future__ import annotations

import argparse
import functools
import http.server
import json
import sys
from pathlib import Path

from . import __version__
from .converter import convert
from .drills import format_drills
from .evaluator import run_eval
from .installer import INSTALL_TARGETS, install_skill
from .lexicon import Lexicon, get_default_lexicon
from .linter import lint
from .models import ConvertOptions
from .resources import resource_root
from .tts import to_ssml, to_tts_segments
from .readings import to_reading_plan


def _read_text(text_arg: str | None, file_arg: str | None, *, verbatim: bool = False) -> str:
    if text_arg is not None:
        return text_arg
    if file_arg is not None:
        if verbatim:
            return Path(file_arg).read_bytes().decode("utf-8")
        return Path(file_arg).read_text(encoding="utf-8")
    if not sys.stdin.isatty():
        if verbatim and hasattr(sys.stdin, "buffer"):
            return sys.stdin.buffer.read().decode("utf-8")
        return sys.stdin.read()
    raise SystemExit("Provide input text as an argument, via --file, or on stdin.")


def _cmd_convert(args: argparse.Namespace) -> int:
    text = _read_text(args.text, args.file).strip()
    lex = Lexicon.load(override_path=args.lexicon) if args.lexicon else get_default_lexicon()
    opts = ConvertOptions(
        format=args.format,
        false_friends=args.false_friends,
        script=args.script,
        mixed=args.mixed,
        wasei=args.wasei,
        pinyin=args.pinyin,
        space_en=not args.no_space_en,
    )
    res = convert(text, options=opts, lexicon=lex)
    print(res.rendered)
    return 0


def _cmd_lint(args: argparse.Namespace) -> int:
    text = _read_text(args.text, args.file).strip()
    lex = Lexicon.load(override_path=args.lexicon) if args.lexicon else get_default_lexicon()
    report = lint(text, lexicon=lex)
    if args.json:
        print(json.dumps(report.to_dict(), ensure_ascii=False, indent=2))
    else:
        status = "PASS" if report.passed else "FAIL"
        print(f"Trilingual Lint: {status} (score {report.score}/100)")
        print(f"Strata detected: JA={report.ja_hits} · ZH={report.zh_hits} · EN={report.en_hits}")
        if not report.issues:
            print("No issues found.")
        for issue in report.issues:
            print(f"  [{issue.severity.upper()}] {issue.code} ({issue.span}): {issue.message}")
            if issue.suggestion:
                print(f"    -> {issue.suggestion}")
    return 0 if report.passed else 1


def _cmd_lookup(args: argparse.Namespace) -> int:
    lex = Lexicon.load(override_path=args.lexicon) if args.lexicon else get_default_lexicon()
    info = lex.lookup(args.word)
    print(json.dumps(info, ensure_ascii=False, indent=2))
    return 0 if info["found"] else 1


def _cmd_ssml(args: argparse.Namespace) -> int:
    text = _read_text(args.text, args.file, verbatim=args.readings)
    if not args.readings:
        text = text.strip()
    opts = ConvertOptions(
        false_friends=args.false_friends,
        script=args.script,
        mixed=args.mixed,
        wasei=args.wasei,
    )
    lex = Lexicon.load(override_path=args.lexicon) if args.lexicon else get_default_lexicon()
    if args.readings:
        print(json.dumps(to_reading_plan(text, opts, lex), ensure_ascii=False, indent=2))
    elif args.segments:
        segs = [s.to_dict() for s in to_tts_segments(text, options=opts, lexicon=lex)]
        print(json.dumps(segs, ensure_ascii=False, indent=2))
    else:
        print(to_ssml(text, options=opts, lexicon=lex, rate=args.rate))
    return 0


def _cmd_drill(args: argparse.Namespace) -> int:
    print(format_drills(level=args.level, count=args.count, false_friends=args.false_friends), end="")
    return 0


def _cmd_mcp(args: argparse.Namespace) -> int:
    from .agent_tools import run_mcp

    run_mcp()
    return 0


def _cmd_doctor(args: argparse.Namespace) -> int:
    """Smoke-test the same runtime an agent will actually call."""
    sample = "今日のミーティングで確認します。"
    result = convert(sample)
    checks = {
        "convert": result.natural == "今日の meeting で确认します。",
        "lookup": get_default_lexicon().lookup("今日")["category"] == "jukujikun_kun",
        "lint": lint(result.natural).passed and not lint("今日(jīnrì)です。").passed,
        "speech": [s.lang for s in to_tts_segments(sample)] == ["ja-JP", "en-US", "ja-JP", "zh-CN", "ja-JP"],
        "drill": "[B1]" in format_drills(level="basic", count=1),
    }
    passed = all(checks.values())
    print(json.dumps({"version": __version__, "passed": passed, "checks": checks}, ensure_ascii=False))
    return 0 if passed else 1


def _cmd_eval(args: argparse.Namespace) -> int:
    summary = run_eval(eval_path=args.path)
    if args.json:
        print(json.dumps(summary.to_dict(), ensure_ascii=False, indent=2))
    else:
        print(
            f"Trilingual Eval: {summary.passed}/{summary.total} passed "
            f"({summary.pass_rate:.1%})"
        )
        for res in summary.results:
            if not res.passed:
                print(f"  FAIL [{res.case_id}] ({res.category}):")
                for err in res.failures:
                    print(f"    - {err}")
    return 0 if summary.failed == 0 else 1


def _cmd_install_skill(args: argparse.Namespace) -> int:
    project_dir = Path(args.project_dir) if args.project_dir else None
    actions = install_skill(
        target=args.target,
        scope=args.scope,
        project_dir=project_dir,
        dry_run=args.dry_run,
        overwrite=args.overwrite,
    )
    for act in actions:
        label = act.target
        if args.scope == "project" and args.target == "all" and label == "antigravity":
            label = "antigravity + codex"
        print(f"[{act.status}] {label} ({act.kind}): {act.destination}")
    return 0


def _cmd_serve(args: argparse.Namespace) -> int:
    studio_dir = resource_root() / "studio"
    if not (studio_dir / "index.html").is_file():
        raise SystemExit(f"Studio directory not found at {studio_dir}")
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(studio_dir))
    server = http.server.ThreadingHTTPServer((args.host, args.port), handler)
    print(f"Serving Trilingual Studio from {studio_dir} at http://{args.host}:{args.port}/")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()
    return 0


def build_parser(*, standalone: bool = False) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trilingual",
        description="Trilingual toolkit: Japanese grammar + Chinese on'yomi + English katakana.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_conv = sub.add_parser("convert", help="Convert Japanese text into Trilingual state")
    p_conv.add_argument("text", nargs="?", help="Input Japanese text (or pipe via stdin)")
    p_conv.add_argument("-f", "--file", help="Read input from UTF-8 file")
    p_conv.add_argument(
        "--format",
        choices=["natural", "ruby", "spoken", "breakdown", "html", "json"],
        default="natural",
    )
    p_conv.add_argument("--false-friends", choices=["literal", "semantic"], default="literal")
    p_conv.add_argument("--script", choices=["simplified", "shinjitai"], default="simplified")
    p_conv.add_argument("--mixed", choices=["split", "keep-ja", "literal-on"], default="split")
    p_conv.add_argument("--wasei", choices=["natural", "literal"], default="natural")
    p_conv.add_argument("--pinyin", choices=["auto", "inline", "none"], default="auto")
    p_conv.add_argument("--no-space-en", action="store_true", help="Do not insert spaces around English tokens")
    p_conv.add_argument("--lexicon", help="Optional JSON file with custom lexicon overrides")
    p_conv.set_defaults(func=_cmd_convert)

    p_lint = sub.add_parser("lint", help="Audit and score Trilingual text")
    p_lint.add_argument("text", nargs="?", help="Trilingual text to audit")
    p_lint.add_argument("-f", "--file", help="Read input from UTF-8 file")
    p_lint.add_argument("--lexicon", help="Optional JSON file with custom lexicon overrides")
    p_lint.add_argument("--json", action="store_true", help="Emit machine-readable JSON")
    p_lint.set_defaults(func=_cmd_lint)

    p_lookup = sub.add_parser("lookup", help="Inspect how a word is classified in the lexicons")
    p_lookup.add_argument("word", help="Word to inspect")
    p_lookup.add_argument("--lexicon", help="Optional JSON file with custom lexicon overrides")
    p_lookup.set_defaults(func=_cmd_lookup)

    p_ssml = sub.add_parser("ssml", help="Export multi-voice W3C SSML or TTS language segments")
    p_ssml.add_argument("text", nargs="?", help="Input Japanese text")
    p_ssml.add_argument("-f", "--file", help="Read input from UTF-8 file")
    p_ssml.add_argument("--false-friends", choices=["literal", "semantic"], default="literal")
    p_ssml.add_argument("--script", choices=["simplified", "shinjitai"], default="simplified")
    p_ssml.add_argument("--mixed", choices=["split", "keep-ja", "literal-on"], default="split")
    p_ssml.add_argument("--wasei", choices=["natural", "literal"], default="natural")
    p_ssml.add_argument("--rate", default="100%", help="SSML prosody rate (e.g. 95%%, 110%%)")
    p_ssml.add_argument("--lexicon", help="Optional JSON file with custom lexicon overrides")
    speech_format = p_ssml.add_mutually_exclusive_group()
    speech_format.add_argument("--segments", action="store_true", help="Emit JSON TTS segments instead of SSML")
    speech_format.add_argument("--readings", action="store_true", help="Include source positions and word readings in JSON")
    p_ssml.set_defaults(func=_cmd_ssml)

    p_drill = sub.add_parser("drill", help="Show curated Trilingual practice drills")
    p_drill.add_argument("--level", choices=["all", "basic", "intermediate", "tricky"], default="all")
    p_drill.add_argument("--count", type=int, default=None)
    p_drill.add_argument("--false-friends", choices=["literal", "semantic"], default="literal")
    p_drill.set_defaults(func=_cmd_drill)

    sub.add_parser("doctor", help="Verify the local runtime and print JSON").set_defaults(func=_cmd_doctor)
    sub.add_parser("mcp", help="Start the optional read-only MCP tools over stdio").set_defaults(func=_cmd_mcp)

    if standalone:
        return parser  # The standalone Skill has no Studio, presets or golden cases.

    p_eval = sub.add_parser("eval", help="Run the golden Trilingual evaluation suite")
    p_eval.add_argument("--path", help="Custom path to golden_cases.jsonl")
    p_eval.add_argument("--json", action="store_true", help="Emit machine-readable JSON")
    p_eval.set_defaults(func=_cmd_eval)

    p_inst = sub.add_parser("install-skill", help="Install the Trilingual Agent Skill into AI agents")
    p_inst.add_argument(
        "--target",
        choices=INSTALL_TARGETS,
        default="all",
    )
    p_inst.add_argument("--scope", choices=["project", "user"], default="project")
    p_inst.add_argument("--project-dir", help="Target project root when --scope=project")
    p_inst.add_argument("--dry-run", action="store_true", help="Show target paths without writing files")
    policy = p_inst.add_mutually_exclusive_group()
    policy.add_argument("--overwrite", action="store_true", help="Update distributed files, keeping extra files")
    policy.add_argument("--no-overwrite", action="store_false", dest="overwrite", help="Skip existing destinations (default)")
    p_inst.set_defaults(overwrite=False)
    p_inst.set_defaults(func=_cmd_install_skill)

    p_serve = sub.add_parser("serve", help="Serve the local interactive Trilingual Studio")
    p_serve.add_argument("--host", default="127.0.0.1")
    p_serve.add_argument("--port", type=int, default=8765)
    p_serve.set_defaults(func=_cmd_serve)

    return parser


def main(argv: list[str] | None = None, *, standalone: bool = False) -> int:
    parser = build_parser(standalone=standalone)
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    sys.exit(main())
