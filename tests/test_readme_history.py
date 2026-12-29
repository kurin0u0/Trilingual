"""Keep the localized update histories aligned without prescribing their wording."""

from unittest import TestCase

from tools.docs.check_docs import HISTORY_HEADINGS, check_histories


def histories():
    texts = {}
    for index, (name, heading) in enumerate(HISTORY_HEADINGS.items()):
        model = "(Astra)" if not index else "（Astra）"
        texts[name] = (
            f"## Intro\n\n## {heading}\n\n"
            f"### 2026-12-29 · Update {index}{model}\n\n"
            "Added speech. [#6](https://github.com/kurin0u0/Trilingual/issues/6)\n\n"
            f"### 2026-12-29 · Earlier {index}{model}\n\n"
            "Added CLI. [#4](https://github.com/kurin0u0/Trilingual/pull/4)\n"
        )
    return texts


class ReadmeHistoryTests(TestCase):
    def test_localized_titles_and_multiple_entries_per_day(self):
        self.assertEqual(check_histories(histories()), [])

    def test_missing_or_malformed_history(self):
        for old, new in [
            ("## Update history", "## Other"),
            ("### 2026-12-29", "### 2026-02-30"),
            ("### 2026-12-29", "### 2026-12-28"),
            ("(Astra)", ""),
            ("Added speech.", ""),
            ("[#6]", "[#5]"),
            ("/issues/6", "/issues/5"),
            ("### 2026-12-29", "## 2026-12-29"),
        ]:
            with self.subTest(new=new):
                texts = histories()
                texts["README.md"] = texts["README.md"].replace(old, new, 1)
                self.assertTrue(check_histories(texts))

    def test_valid_but_different_model_reference_order_or_entry_count(self):
        for old, new in [
            ("Astra", "Neon"),
            ("issues/6", "pull/6"),
            ("12-29", "12-30"),
            ("### 2026-12-29 · Earlier", "Earlier"),
        ]:
            with self.subTest(new=new):
                texts = histories()
                texts["README.ja.md"] = texts["README.ja.md"].replace(old, new, 1)
                self.assertTrue(check_histories(texts))
