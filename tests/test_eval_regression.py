"""Regression test running the golden Trilingual evaluation benchmark."""

from __future__ import annotations

import unittest

from trilingual.evaluator import run_eval


class GoldenEvalRegressionTests(unittest.TestCase):
    def test_all_golden_cases_pass(self) -> None:
        summary = run_eval()
        self.assertGreaterEqual(summary.total, 50)
        if summary.failed:
            details = "\n".join(
                f"  [{r.case_id}] ({r.category}): {'; '.join(r.failures)}"
                for r in summary.results
                if not r.passed
            )
            self.fail(f"{summary.failed}/{summary.total} golden eval cases failed:\n{details}")


if __name__ == "__main__":
    unittest.main()
