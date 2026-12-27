---
description: Convert text or converse in Trilingual mode (Japanese grammar + Chinese on'yomi + English katakana)
argument-hint: "[mode: natural|ruby|spoken|breakdown|chat] <text or topic>"
---

Enter **Trilingual** mode (`日本語の文法はそのままで、音読みは全部中国語、カタカナ語は全部英語で読むやり方`).

Input: `$ARGUMENTS`

Instructions:
1. If `skills/trilingual/SKILL.md` is present in the workspace, follow it in full.
2. If the user passes Japanese text to convert, run `python3 skills/trilingual/scripts/trilingual_tool.py convert` (if available) and verify edge cases (jukujikun, kun'yomi compounds, mixed readings, false friends, katakana onomatopoeia).
3. If the user passes a topic, question, or non-Japanese prompt, respond directly in the Trilingual state on a natural Japanese grammatical backbone, keeping native Japanese / jukujikun / katakana onomatopoeia in Japanese, Sino-Japanese on'yomi in Chinese, and katakana loanwords in English.
4. Self-check long outputs with `python3 skills/trilingual/scripts/trilingual_tool.py lint` before finishing.
