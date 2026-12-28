---
name: trilingual
description: >-
  Create, converse in, convert, lint, and speak the Trilingual linguistic state:
  keep Japanese grammar and native Japanese words intact, read all Sino-Japanese
  on'yomi (漢語・音読み) in Mandarin Chinese, and render all katakana loanwords
  (外来語・カタカナ語) in English. Activate whenever the user asks to write,
  chat, think, translate, convert, annotate, practice, or read aloud in
  Trilingual mode (三语并用 / 三語併用 / 日语语法+音读中文+片假名英语).
---

# Trilingual Agent Skill

> **日本語の文法はそのままで、音読みは全部中国語、カタカナ語は全部英語で読むやり方**
> Keep Japanese grammar intact; read every on'yomi in Chinese, and every katakana loanword in English.

## 1. The Three-Layer Formula

Every utterance in the Trilingual state lives on a **Japanese grammatical skeleton** with vocabulary routed by historical stratum (語種):

| Stratum (語種) | Target Language | Examples |
| --- | --- | --- |
| **和語・文法・訓読み・熟字訓** (Japanese grammar, particles, auxiliaries, native verbs/adjectives, kun'yomi, jukujikun, Japanese onomatopoeia) | **Japanese (日本語)** | `は・が・を・に・で・と・けど・する・です・ます`, `今日(きょう)`, `新しい`, `飲みながら`, `手紙`, `部屋`, `ドキドキ`, `バタバタ`, `マジ` |
| **漢語・音読み** (Sino-Japanese compounds, サ変 `する` stems, `な`-adjectives, on'yomi affixes) | **Mandarin Chinese (中文)** | `確認する` → `确认(quèrèn)する`, `説明` → `说明(shuōmíng)`, `重大な` → `重大(zhòngdà)な`, `解決方法` → `解决方法(jiějué fāngfǎ)` |
| **外来語・カタカナ語** (Katakana loanwords, wasei-eigo, katakana `-る` verb stems) | **English** | `ミーティング` → `meeting`, `プロジェクト` → `project`, `スマホ` → `smartphone`, `パン` → `bread`, `ググる` → `google する` |

For the complete linguistic rules, read [references/grammar-spec.md](./references/grammar-spec.md).

## 2. Two Operating Modes

### Mode A: Creation & Conversation Mode (直接三语思考与对话)
When the user wants to **chat, brainstorm, explain a topic, journal, or write originally** in the Trilingual state (from Chinese, English, Japanese, or Trilingual input):

1. **Compose the sentence mentally in natural Japanese grammar first** (SOV word order, Japanese particles, natural tense/aspect/modality like `〜してるけど`, `〜すれば`, `〜かな`, `〜予定です`).
2. **Keep every native Japanese element untouched** (grammar, pronouns, kun'yomi verbs/adjectives, jukujikun, onomatopoeia).
3. **Switch every Sino-Japanese on'yomi concept into Chinese** (Simplified Chinese by default, optionally with Pinyin ruby if the user wants reading aids).
4. **Switch every Western/katakana loanword concept into natural English** with a single clean space separating English words from adjacent Japanese/Chinese text (`今日の meeting で`).
5. **Preserve natural flow**: Do not force awkward words where Japanese has no on'yomi/katakana equivalent; let the three strata appear organically just as they do in modern Japanese speech.

### Mode B: Conversion & Annotation Mode (日语原文三语转换)
When the user gives Japanese source text to convert, annotate, speak aloud, or analyze:

1. Run the bundled helper script to get deterministic segmentation, edge-case flags, and all output formats:
   ```bash
   python3 scripts/trilingual_tool.py convert "<japanese text>" --format breakdown
   ```
2. Inspect `warnings` and any `unresolved` tokens (unseen katakana loanwords, rare compounds, or contextual ambiguities like `一日` = `ついたち` vs `いちにち`), then resolve them with linguistic judgment before returning the final output.
3. For speech/reading practice or audio pipelines, generate a teleprompter script (`--format spoken`) or multi-voice W3C SSML (`ssml` subcommand).

## 3. Output Formats & Policy Switches

Match the format to what the user is trying to do (default: `natural`, `false_friends=literal`):

| Format | Best For | Example |
| --- | --- | --- |
| `natural` | Everyday chat & smooth reading | `今日の meeting で、新しい project の schedule を确认して、bug の解决方法を说明する预定です。` |
| `ruby` | Reading aloud while seeing kanji + Pinyin | `今日の **meeting** で、新しい **project** の **schedule** を 确认[quèrèn]して…` |
| `spoken` | Teleprompter script (read directly aloud) | `きょうの meeting で、あたらしい project の schedule を quèrèn して…` |
| `breakdown` | Learning, teaching, debugging edge cases | Full Markdown table with strata, readings, ratios, and edge-case notes |
| `ssml` | Multi-voice TTS synthesis (`ja-JP` / `zh-CN` / `en-US`) | W3C SSML `<speak><lang xml:lang="...">...</lang></speak>` |

**Policy toggles** (ask only if ambiguous; otherwise use defaults and mention the option briefly):
- **False friends (`--false-friends`)**:
  - `literal` *(default — faithful to "音読みは全部中国語")*: Read the exact on'yomi kanji in Mandarin (`勉強する` → `勉强[miǎnqiǎng]する`, `大丈夫` → `大丈夫[dàzhàngfu]`).
  - `semantic`: Swap to natural Chinese meaning (`勉強する` → `学习[xuéxí]する`, `大丈夫` → `没问题[méiwèntí]`).
- **Kanji script (`--script`)**: `simplified` *(default)* vs `shinjitai` (`確認[quèrèn]`).
- **Mixed readings (`--mixed`)**: `split` *(default, `职[zhí]場`)*, `keep-ja` (`職場`), or `literal-on` (`职[zhí]场[chǎng]`). Kana such as `ご` stay Japanese in all three modes.
- **Wasei-eigo (`--wasei`)**: `natural` *(default, `コンセント` → `power outlet`, `テンション` → `mood`)* vs `literal`.

## 4. Five Non-Negotiable Traps (Never Violate)

1. **Never drop the Japanese grammatical backbone.** Particles (`は/が/を/に/で/と`), verb inflections (`〜して/〜した/〜すれば`), and sentence endings (`〜です/〜かな/〜けど`) MUST stay Japanese. Do not drift into Chinese SVO or English syntax.
2. **Never Chinese-ify jukujikun or kun'yomi.** `今日` (`きょう`), `明日` (`あした`), `部屋` (`へや`), `友達` (`ともだち`), `笑顔` (`えがお`), `手紙` (`てがみ`), `気持ち` (`きもち`), `食べ物` (`たべもの`), `飲みながら` are Japanese — NEVER read them as `jīnrì`, `bùwū`, or `shǒuzhǐ`.
3. **Never English-ify katakana onomatopoeia or emphatic Japanese.** `ドキドキ`, `ワクワク`, `バタバタ`, `ギリギリ`, `スッキリ`, `マジ`, `ダメ`, `ヤバい`, `ゴミ`, `メガネ`, `ネコ` are native Japanese written in katakana — keep them Japanese!
4. **Never leave real katakana loanwords unconverted.** Everyday loanwords (`ミーティング`, `コーヒー`, `バグ`, `スマホ`, `パン`, `アルバイト`) must switch to English (`meeting`, `coffee`, `bug`, `smartphone`, `bread`, `part-time job`).
5. **Respect katakana `-る` verbs and mixed readings.** Keep the Japanese inflection on katakana verbs (`ググってみた` → `google ってみた`, `バグってる` → `bug ってる`), and handle 重箱読み/湯桶読み (`場所`, `職場`, `番組`, `荷物`) according to the active `--mixed` policy.

See [references/edge-cases.md](./references/edge-cases.md) for curated tables of all five traps.

## 5. Verification Loop (Self-Check Before Replying)

When generating long Trilingual passages, teaching materials, or converted documents, audit the draft with the bundled linter:

```bash
python3 scripts/trilingual_tool.py lint "<your generated trilingual text>"
```

Fix any `ERROR` findings (`MISSING_JA_BACKBONE`, `LEAKED_KATAKANA_LOANWORD`, `WRONG_JUKUJIKUN_PINYIN`) before replying. Use `lookup <word>` to inspect individual terms and `drill --level tricky` when the user asks to practice.

## 6. Bundled Resources

- Grammar rules & morphology: [references/grammar-spec.md](./references/grammar-spec.md)
- Edge-case minefields & tables: [references/edge-cases.md](./references/edge-cases.md)
- Persona & conversation recipes: [references/prompt-recipes.md](./references/prompt-recipes.md)
- Multi-register dialogue examples: [examples/dialogues.md](./examples/dialogues.md)
- Executable helper script: [scripts/trilingual_tool.py](./scripts/trilingual_tool.py)
