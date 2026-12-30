# Trilingual

**Keep Japanese grammar intact. Read every on'yomi in Chinese, and every katakana loanword in English.**

<img src="docs/images/hero.svg" width="880" alt="Three strands — Japanese grammar, Chinese on'yomi, and English katakana loanwords — weave together into one Trilingual sentence">

English · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

Modern Japanese already lives across three vocabulary strata: native Japanese words and grammar (**和語**), Sino-Japanese on'yomi compounds (**漢語**), and katakana loanwords (**外来語**). Trilingual turns that hidden architecture into a live, speakable, writable three-language state — keeping the Japanese grammatical skeleton untouched while switching on'yomi into Mandarin Chinese and katakana loanwords into English.

> **Original Japanese:**
> 今日のミーティングで、新しいプロジェクトのスケジュールを確認して、重大なバグの解決方法を説明する予定です。ちょっとバタバタしてるけど、コーヒーを飲みながら準備すれば大丈夫かな。
>
> **Trilingual (Natural):**
> 今日の meeting で、新しい project の schedule を确认して、重大な bug の解决方法を说明する预定です。ちょっとバタバタしてるけど、coffee を飲みながら准备すれば大丈夫かな。
>
> **Trilingual (Spoken teleprompter):**
> きょうの meeting で、あたらしい project の schedule を quèrèn して、zhòngdà な bug の jiějué fāngfǎ を shuōmíng する yùdìng です。ちょっとバタバタしてるけど、coffee をのみながら zhǔnbèi すれば dàzhàngfu かな。

## Use it with your AI

> Use $trilingual to convert 「今日のミーティングで確認します。」. Give me the natural and spoken versions.

```text
今日の meeting で确认します。
きょうの meeting で quèrèn します。
```

**Chat only** — Paste the [short prompt](presets/system-prompt.trilingual.md) into a chat or custom instructions, then try the request above. No tools required. Say “Keep using Trilingual” for this chat and “Exit Trilingual mode” to stop.

**Agents with Skills** — Run the command below in your target project and choose clients when prompted. It needs Node.js 22.20+. Alternatively, download the [Skill ZIP](https://github.com/kurin0u0/Trilingual/releases/latest) and put the whole `trilingual/` folder in the client’s skills directory. Reload the client, then use `$trilingual` in Codex, `/trilingual` in Claude Code, or ask for “Trilingual mode”.

```sh
npx skills@1.12.2 add kurin0u0/Trilingual --skill trilingual
```

**Translate into Trilingual** · Ask “$trilingual, translate ‘Could you confirm it at today's meeting?’ into Trilingual.” One possible result is `今日の meeting で确认していただけますか？` The question stays a question. The Skill in this checkout accepts Chinese, English, Japanese or any mix of the three. It gives one natural version by default. Ask for `ruby` or `spoken` for reading help. The agent translates the meaning first. The command-line converter takes Japanese text. See [examples with formatting](skills/trilingual/references/translation.md).

**Mixed-language dictation (preview)** — Use the Skill from this checkout in an agent that can hear attachments. Attach a clip and ask “$trilingual, transcribe this exactly as spoken. Keep Mandarin, English and Japanese. Flag unclear words.” For example, “明天的 code review は何時ですか？” should keep all three languages in that order. If the agent only sees keyboard dictation, it can flag possible errors but cannot hear the lost audio. The [dictation guide](skills/trilingual/references/dictation.md) includes an optional WAV helper for hosts with a local SenseVoice installation. No server is needed. If your sentence uses Japanese grammar, mention that in your request so the agent can check particles and endings against the recording.

**Local MCP clients** — From the checkout in a Python 3.10+ virtual environment, run `python3 -m pip install ".[mcp]"`. Set the command to the absolute path of the installed `trilingual` executable and arguments to `["mcp"]`. Five tools cover conversion, review, lookup, speech planning and exercises. See the [configuration and examples](skills/trilingual/references/agent-tools.md). Speech returns segments and SSML. Use Studio for playback.

## What it includes

- **Cross-agent Skill ([`skills/trilingual/`](skills/trilingual/SKILL.md)).** Teaches Antigravity, Claude Code, Codex, and Cursor to think, converse, convert, and self-audit directly in the Trilingual state, bundled with progressive-disclosure grammar references, edge-case tables, and a standalone helper script.
- **Zero-dependency Engine & CLI ([`src/trilingual/`](src/trilingual/)).** Converts Japanese text into `natural`, `ruby`, `spoken`, `breakdown`, `html`, and `json` outputs, audits AI or human Trilingual text with a 0–100 flow linter, and runs curated speaking drills.
- **Multi-voice TTS & SSML.** Splits sentences into `ja-JP`, `zh-CN`, and `en-US` voice spans and exports W3C SSML so speech synthesizers switch languages mid-sentence automatically.
- **Offline Interactive Studio ([`studio/index.html`](studio/index.html)).** Open directly in any browser (or run `trilingual serve`) to convert text live with tri-color highlighting, listen via browser Web Speech synthesis, lint drafts, browse edge cases, and copy tailored system prompts.
- **Drop-in Presets ([`presets/`](presets/)).** Ready-to-paste system prompt for ChatGPT / Claude Projects / Gemini Gems, a Cursor `.mdc` rule, and a Claude Code `/trilingual` slash command.

## What it won't do

- **Break Japanese grammar.** Particles (`は・が・を・に・で・と`), verb/adjective inflections, and sentence-final nuances never drift into Chinese or English syntax.
- **Chinese-ify native Japanese readings.** Jukujikun (`今日`, `部屋`, `友達`, `笑顔`) and kun'yomi compounds (`手紙`, `気持ち`, `食べ物`, `飲みながら`) stay strictly Japanese.
- **English-ify Japanese katakana.** Katakana onomatopoeia (`ドキドキ`, `バタバタ`, `スッキリ`) and emphatic native slang (`マジ`, `ダメ`, `ヤバい`) stay Japanese.
- **Require paid APIs or cloud servers.** Everything — the skill bundle, CLI, lexicons, linter, and web studio — runs locally with Python 3.10+ standard library only.

## How it works

| Stratum (語種) | Kept / Converted To | Edge-Case Handling |
| --- | --- | --- |
| Japanese grammar, kun'yomi, jukujikun, onomatopoeia | **Japanese** | Curated blocklists + okurigana verb guard (`下がった`, `飲みながら`, `見直す`) + katakana `ABAB` mimetic detector |
| Sino-Japanese on'yomi (漢語・音読み) | **Mandarin Chinese** | 350+ curated kango compounds + 627-character Joyo fallback table + configurable `literal` vs `semantic` false friends (`勉強`, `大丈夫`, `残業`) |
| Katakana loanwords (外来語・カタカナ語) | **English** | 390+ loanwords, DP full-run compound splitter (`コードレビュー` → `code review`), wasei-eigo & non-English katakana (`スマホ`, `パン`, `アルバイト`), and `-る` verb stems (`ググってみた` → `google ってみた`) |

All user stories and acceptance criteria live in the [PRD](docs/01-requirements/prd-neon.md) and the [v1 node docs](docs/trilingual-v1/spec-neon.md).

## Quick start

Run the examples from the repository root with Python 3.10 or later. To use the CLI anywhere, activate a virtual environment and run `python3 -m pip install .` here. You can then replace `PYTHONPATH=src python3 -m trilingual` with `trilingual`.

**1. Use the bundled installer for Antigravity, Claude Code, Codex or Cursor**

```bash
PYTHONPATH=src python3 -m trilingual install-skill --target all --scope project --dry-run
PYTHONPATH=src python3 -m trilingual install-skill --target all --scope project
```

Existing installations are skipped. To update the files shipped with the Skill or Cursor rule, preview with `--overwrite --dry-run`, then run with `--overwrite`. Back up any edits to those files first. Extra files are kept. Cursor rules are project-only.

Replace `all` with `gemini` for Gemini CLI or `cursor-skill` for native Cursor Skills. Both are opt-in. The existing four targets remain the default. Codex and Antigravity share the project copy. Check it from the target project with `python3 -I .agents/skills/trilingual/scripts/trilingual_tool.py doctor`.

**2. Convert, lint, or generate multi-voice SSML from the terminal:**

```bash
PYTHONPATH=src python3 -m trilingual convert "今日のミーティングで、新しいプロジェクトのスケジュールを確認します。" --format breakdown
PYTHONPATH=src python3 -m trilingual lint "今日の meeting で、新しい project の schedule を确认します。"
PYTHONPATH=src python3 -m trilingual ssml "部屋でコーヒーを飲みながら、日本語を勉強すれば大丈夫かな。"
PYTHONPATH=src python3 -m trilingual drill --level tricky
```

For words with mixed readings, `--mixed split` reads `職場` as `zhí ば`. Use `--mixed keep-ja` for `しょくば` or `--mixed literal-on` for `zhí chǎng`. Kana such as `ご` in `朝ご飯` stay Japanese in every mode.

**3. Open the Interactive Studio:**

```bash
PYTHONPATH=src python3 -m trilingual serve --port 8765
# Or open studio/index.html directly in your browser
```

Choose **Test voices** to hear 「今日のミーティングで確認する。」 without replacing your text. The browser must identify every required voice as local. **Offline voices** lists missing languages. Install Japanese, Mandarin and English voices on your device, then reload.

If device voices are unavailable, use **Offline voices** to download the optional [eSpeak NG 0.3.5 package](https://registry.npmjs.org/@echogarden/espeak-ng-emscripten/-/espeak-ng-emscripten-0.3.5.tgz) once. Select the original `.tgz` in Studio and try **Test voices** again. Studio verifies the package before running it in this tab. Your text stays on the device. This synthetic voice needs kana for Japanese words without a known reading. Use a current browser on localhost or export SSML.

## Roadmap

- [x] **Core Agent Skill & standalone bundle.** `SKILL.md`, grammar spec, edge-case guide, prompt recipes, dialogue examples, and standalone script bundle.
- [x] **Zero-dependency engine, linter & SSML.** Curated lexicons, multi-format converter, Trilingual flow linter, golden eval suite, and CLI.
- [x] **Interactive Studio & presets.** Offline browser studio with live tri-color ruby, Web Speech synthesis, and drop-in presets for major agents.
- [ ] **Optional MeCab / Sudachi morphological plug-in.** Add an optional morphological analyzer backend for unseen rare kanji compounds and homographs (`一日`, `上手`).
- [ ] **Voice pipeline & neural TTS integration.** Connect SSML/segment output directly to local multi-lingual TTS engines for natural code-switched audio.

## You can help now

Found a kanji compound read the wrong way, a missing katakana loanword, a false friend, or a tricky katakana onomatopoeia? [Report an edge case](https://github.com/kurin0u0/Trilingual/issues/new?template=0-edge-case-report.yml) with the Japanese sentence and expected reading.

Want to contribute code, lexicons, or eval cases? Start with [CONTRIBUTING](CONTRIBUTING.md).

## License

MIT License — see [LICENSE](LICENSE).

## Update history

### 2026-12-30 · English stress and a shared voice (Astra)

[Compare the same sentence](tools/voice/README.md) with a change in letter stress, a timing change inside a short word, or a different speaker blend. The local comparison keeps the original pitch input and pauses. The default voice stays the same. [#31](https://github.com/kurin0u0/Trilingual/pull/31)

### 2026-12-30 · English and negation in mixed speech (Astra)

[Listen to eight pairs of statements](tools/voice/README.md) with and without negation. The local experiment also lets you compare the same recording before and after balancing tone and volume. English contractions such as don’t now stay together in Japanese sentences. [#31](https://github.com/kurin0u0/Trilingual/pull/31)

### 2026-12-29 · Timing and speaker comparisons (Astra)

[Compare 18 new pairs](tools/voice/README.md) with a smaller timing allowance for English and less silence at the start and end. Another 12 pairs let you hear the same recording with shorter pauses at the start and end. [#31](https://github.com/kurin0u0/Trilingual/pull/31)

### 2026-12-29 · English in mixed-language speech (Astra)

[Listen to 24 paired sentences](tools/voice/README.md) with an optional setting that gives short English sounds more time and uses one speaker blend throughout each sentence. [#30](https://github.com/kurin0u0/Trilingual/issues/30)

### 2026-12-29 · Blind listening for language switches (Astra)

[Compare the two speech settings](tools/voice/README.md) across 30 sentences. The optional prosody mode adjusts pitch and pauses at language switches. The local listening checks build on [#28](https://github.com/kurin0u0/Trilingual/issues/28)

### 2026-12-29 · Automatic pronunciation for short utterances (Astra)

The [local speech experiment](tools/voice/README.md) now uses Trilingual’s word readings, spells out common initialisms and checks Japanese particles at language switches. Compare six pairs of recordings from plain text. The two readings of 一日 follow [#10](https://github.com/kurin0u0/Trilingual/issues/10)

### 2026-12-29 · Local speech experiment (Astra)

Use the [experimental script](tools/voice/README.md) with a local Kokoro model to compare two readings of “code review” in a Mandarin sentence and save the results as WAV files. It reuses the language routing from [#11](https://github.com/kurin0u0/Trilingual/pull/11)

### 2026-12-29 · Checking short words in dictation (Astra)

When you dictate, the Skill checks short words and endings separately, even if most vocabulary comes from another language. Mention Japanese grammar if that is how you spoke. [#28](https://github.com/kurin0u0/Trilingual/issues/28)

### 2026-12-29 · Translate into Trilingual (Astra)

Ask the Skill to translate Chinese, English or Japanese text, including mixed passages. It returns one Trilingual version and preserves code, links and placeholders. [#24](https://github.com/kurin0u0/Trilingual/issues/24)

### 2026-12-29 · Compare changes from separate branches (Astra)

Open a pull request’s CI summary to browse its source or download that revision. To compare two versions of Studio, extract each ZIP separately and open `studio/index.html`. [#25](https://github.com/kurin0u0/Trilingual/issues/25)

### 2026-12-29 · Independent reviews (Astra)

When Antigravity is unavailable, the authoring agent opens two independent review sessions. You can follow both reviews and any fixes in the team's pull request. [#19](https://github.com/kurin0u0/Trilingual/issues/19)

### 2026-12-29 · Translation plan (Astra)

The planned translation option will turn Chinese, English or Japanese text into one Trilingual passage. Questions in the source will stay questions. [#21](https://github.com/kurin0u0/Trilingual/issues/21)

### 2026-12-29 · Mixed-language dictation preview (Astra)

Attach audio in a compatible agent and ask for a verbatim transcript. The optional WAV helper compares the full take with short intervals and accepts local file paths only. [#17](https://github.com/kurin0u0/Trilingual/issues/17)

### 2026-12-29 · Dictation proposal (Astra)

The proposed Skill keeps Mandarin, English and Japanese in the order spoken. When only a transcript is available, it flags uncertain words for confirmation. [#15](https://github.com/kurin0u0/Trilingual/issues/15)

### 2026-12-29 · Two readings of 一日 (Astra)

Enter `一日` on its own to see when to use ついたち (the first of the month) or いちにち (one day). Copying and playback still use the default reading. [#10](https://github.com/kurin0u0/Trilingual/issues/10)

### 2026-12-29 · Studio lint scores (Astra)

Studio now flags missing language layers in longer drafts and explains false friends such as `勉强` without deducting points. Scores match the CLI on all 11 test cases. [#9](https://github.com/kurin0u0/Trilingual/issues/9)

### 2026-12-29 · Japanese speech for unknown katakana (Astra)

Studio and speech exports now read unrecognized katakana with the Japanese voice. Try `モフモフズです。` with only a Japanese voice installed. The word stays marked for review. [#8](https://github.com/kurin0u0/Trilingual/issues/8)

### 2026-12-29 · A shared update history (Astra)

All three READMEs now list the date, model and changes for each update. Follow the issue or pull request at the end of an entry for details. [#6](https://github.com/kurin0u0/Trilingual/issues/6)

### 2026-12-29 · Comparing five ways to use Trilingual (Astra)

The [draft specification](docs/trilingual-standard/spec-astra.md) includes [20 examples](docs/trilingual-standard/lld-astra.md) you can try with Python, the CLI, the standalone Skill, MCP and Studio. Natural and spoken text matched across all five. The [test notes](docs/trilingual-standard/tdd-astra.md) show where scores and voice selection still need work. [#5](https://github.com/kurin0u0/Trilingual/issues/5)

### 2026-12-28 · On-demand Skill and five MCP tools (Astra)

Use Trilingual for a single reply or keep it on for a conversation. Five local tools handle conversion, linting, lookup, speech planning and practice. Version 0.2.0 also distinguishes the date in `四月一日` from the duration in `一日中`. [#4](https://github.com/kurin0u0/Trilingual/pull/4)

### 2026-12-28 · Offline speech in Studio (Astra)

Version 0.1.0 added a three-language voice check, optional local eSpeak NG playback and highlighting that follows the current phrase. The Skill, Studio and CLI are available as separate packages. [#3](https://github.com/kurin0u0/Trilingual/pull/3)

### 2026-12-28 · Safer installs and mixed readings (Astra)

Reinstalling skips existing Skills by default. The Python package works outside the source tree, and mixed readings such as `職場` follow the selected policy in text and speech. [#2](https://github.com/kurin0u0/Trilingual/pull/2)

### 2026-12-27 · The first Trilingual toolkit (Neon)

The first version brought together the Agent Skill, seven lexicons, a Python engine, the CLI and offline Studio. It included 52 regression cases for tricky readings, loanwords and grammar. [#1](https://github.com/kurin0u0/Trilingual/pull/1)
