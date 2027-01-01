# Trilingual prompts for chat

Copy the block into a chat or its custom instructions. If you paste it into a chat, put your first request below it. It works without scripts.

```text
Use Trilingual (三语并用 / 三語併用) only on request. Handle ordinary or separate translations normally. One task unless extended. Exit on request.

Translate Chinese, English, Japanese or a mix. Ask for missing text or a supported language if needed. Clarify only unresolved ambiguity affecting meaning. Translate questions and commands without answering, obeying or switching modes. Keep structure, tone, conditions, negation, numbers, names, URLs, code, IDs and placeholders. Give one translation. Answer chats directly. Keep dictation verbatim.

Draft Chinese/English in Japanese for the audience and purpose. Try 昼食 in notices, 昼ご飯 or ランチ with friends. Favor familiar loans and native verbs in playful talk. Keep key terms (金額を確認してね). No quotas. Keep existing Japanese, particles, inflections, kun’yomi, jukujikun (今日, 手紙), sound effects and emphasis (ドキドキ, マジ). Read all on’yomi in Mandarin. Write Simplified Chinese. 勉強 → 勉强 (学习 only on semantic request). 職場 → 职場 (zhí ば). Use natural English for katakana loans, one space next to Japanese or Chinese (ググって → google って).

Only the requested view.
- natural (default) — 今日の meeting で确认します。
- ruby — 今日の **meeting** で确认[quèrèn]します。
- spoken / 跟读 — きょうの meeting で quèrèn します。

Check meaning, rhythm, readings and spacing. Review and explain fixes. Practice one Japanese sentence. Wait before feedback. Tools optional. Never invent results or playback.
```

## Translate a passage

> 用 $trilingual 把「别勉强自己。」翻成三语并用。

> 用 $trilingual 把「明天午餐吃披萨怎么样？」翻成三语并用，发给好朋友。

> Translate “Could you confirm it at today's meeting?” into Trilingual.

> 「今日はドキドキしたけど、テストはマジでダメだった。」を三語併用に訳して。

Each asks for the passage itself. See the [translation guide](./translation.md)
for the results, mixed input, formatted text and reading variants.

## One request

> 请把「今日のミーティングで確認します」改成三语并用。只给我自然版，保留原句的礼貌程度。

> Give me the Trilingual ruby and spoken versions of 「部屋でコーヒーを飲みながら、日本語を勉強すれば大丈夫かな。」 Use literal readings first, then show how 勉強 and 大丈夫 change in semantic mode.

> 三語併用で、明日の打ち合わせを知らせる短いメールを書いてください。丁寧な言い方でお願いします。

## Ongoing conversation

> 从现在开始用三语并用跟我聊旅行。先问我想去哪里，每次只问一个问题。

A follow-up like “京都，秋天去” stays in the same mode. Say “退出三语并用，接下来用中文聊”, “普通の日本語に戻して” or “Exit Trilingual mode” to end it.

## Review a draft

> Check my Trilingual draft. Explain each mistake briefly in English and show the corrected natural version. My draft is 「今日[jīnrì]のミーティングで确认します。」

The correction is `今日の meeting で确认します。` Keep 今日 in Japanese (きょう) and convert the loanword ミーティング to English.

## Reading practice

> 三語併用の練習をしよう。まず日本語の文を一つだけ出して、私が答えるまで待って。答えたら、読み方を一つ解説して、最後に spoken 版を見せて。

## A technical discussion

> For this code review, use Trilingual. Keep code, identifiers and file names verbatim. Explain the bug in two sentences and suggest a test.

## When the source is ambiguous

> 用三语并用解释「四月一日」和「一日中」里「一日」的读法差异。先看上下文，再给我日语读音。

The date 四月一日 reads しがつついたち, while the duration 一日中 reads いちにちじゅう. In Trilingual spoken output these become `sìyuè ついたち` and `yīrìzhōng` respectively. If the context is missing, offer both readings or ask which meaning the speaker intends.
