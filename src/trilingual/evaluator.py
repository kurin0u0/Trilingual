"""Golden evaluation benchmark runner for Trilingual conversion and linting."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .converter import convert
from .linter import lint
from .models import ConvertOptions


@dataclass
class EvalCaseResult:
    case_id: str
    category: str
    kind: str
    passed: bool
    failures: list[str]


@dataclass
class EvalSummary:
    total: int
    passed: int
    failed: int
    pass_rate: float
    results: list[EvalCaseResult]

    def to_dict(self) -> dict[str, Any]:
        return {
            "total": self.total,
            "passed": self.passed,
            "failed": self.failed,
            "pass_rate": round(self.pass_rate, 4),
            "failures": [
                {"id": r.case_id, "category": r.category, "errors": r.failures}
                for r in self.results
                if not r.passed
            ],
        }


def default_eval_path() -> Path:
    here = Path(__file__).resolve()
    candidates = [
        here.parents[2] / "eval" / "golden_cases.jsonl",
        Path.cwd() / "eval" / "golden_cases.jsonl",
    ]
    for path in candidates:
        if path.is_file():
            return path
    raise FileNotFoundError("Could not locate eval/golden_cases.jsonl")


def run_eval(eval_path: Path | str | None = None) -> EvalSummary:
    """Execute all golden conversion and lint benchmark cases."""
    path = Path(eval_path) if eval_path else default_eval_path()
    results: list[EvalCaseResult] = []

    for line_no, raw_line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        case = json.loads(line)
        case_id = case.get("id", f"L{line_no}")
        category = case.get("category", "general")
        kind = case.get("kind", "convert")
        failures: list[str] = []

        if kind == "convert":
            opt_data = case.get("options", {})
            opts = ConvertOptions(**opt_data)
            res = convert(case["input"], options=opts)
            if "expect_natural" in case and res.natural != case["expect_natural"]:
                failures.append(f"natural mismatch: got {res.natural!r}, want {case['expect_natural']!r}")
            for sub in case.get("must_contain", []):
                if sub not in res.rendered:
                    failures.append(f"rendered missing {sub!r} (got {res.rendered!r})")
            for sub in case.get("must_not_contain", []):
                if sub in res.rendered:
                    failures.append(f"rendered unexpectedly contained {sub!r} (got {res.rendered!r})")
            for sub in case.get("spoken_must_contain", []):
                if sub not in res.spoken:
                    failures.append(f"spoken missing {sub!r} (got {res.spoken!r})")
            for sub in case.get("spoken_must_not_contain", []):
                if sub in res.spoken:
                    failures.append(f"spoken unexpectedly contained {sub!r} (got {res.spoken!r})")
            if "expect_unresolved" in case and res.stats.unresolved_tokens != case["expect_unresolved"]:
                failures.append(
                    f"unresolved_tokens={res.stats.unresolved_tokens}, want {case['expect_unresolved']}"
                )
        elif kind == "lint":
            rep = lint(case["input"])
            if "expect_passed" in case and rep.passed != case["expect_passed"]:
                failures.append(f"lint passed={rep.passed}, want {case['expect_passed']} (issues={rep.issues})")
            codes = {issue.code for issue in rep.issues}
            for code in case.get("expect_codes", []):
                if code not in codes:
                    failures.append(f"missing lint code {code!r} (got {sorted(codes)})")
            if "min_score" in case and rep.score < case["min_score"]:
                failures.append(f"score={rep.score} < min_score={case['min_score']}")
            if "max_score" in case and rep.score > case["max_score"]:
                failures.append(f"score={rep.score} > max_score={case['max_score']}")
        else:
            failures.append(f"unknown eval kind: {kind!r}")

        results.append(
            EvalCaseResult(
                case_id=case_id,
                category=category,
                kind=kind,
                passed=not failures,
                failures=failures,
            )
        )

    total = len(results)
    passed = sum(1 for r in results if r.passed)
    failed = total - passed
    return EvalSummary(
        total=total,
        passed=passed,
        failed=failed,
        pass_rate=(passed / total) if total else 0.0,
        results=results,
    )
