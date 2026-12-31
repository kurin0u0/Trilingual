# Trilingual Grammar Specification

This reference defines the exact linguistic mechanics of the **Trilingual** state:

> **日本語の文法はそのままで、音読みは全部中国語、カタカナ語は全部英語で読むやり方**

## 1. Structural Principle: Matrix Language Frame

Linguistically, Trilingual is a disciplined **Matrix Language Frame** code-switching grammar:

- **Matrix Language (Grammar Backbone):** Japanese (SOV word order, head-final clauses, agglutinative verb/adjective inflection, particles, auxiliaries, topic-comment structure, and sentence-final discourse markers).
- **Embedded Stratum 1 (Sino-Japanese On'yomi → Mandarin):** Every lexical morpheme whose standard Japanese reading is **音読み (on'yomi)** switches into Mandarin Chinese phonology (and optionally Simplified Chinese script).
- **Embedded Stratum 2 (Katakana Loanwords → English):** Every lexical morpheme written in katakana that originates as a **外来語 (foreign loanword)** switches into English.

Everything outside those two embedded strata — native Japanese **和語 (wago)**, **訓読み (kun'yomi)**, **熟字訓 (jukujikun)**, grammatical particles, inflections, and Japanese **オノマトペ (onomatopoeia)** — remains Japanese.

## 2. Layer 1 — Japanese Backbone (Stays Japanese)

Always preserve in Japanese:

1. **Particles (助詞):** `は`, `が`, `を`, `に`, `で`, `と`, `へ`, `から`, `まで`, `より`, `も`, `の`, `や`, `か`, `ね`, `よ`, `よね`, `かな`, `じゃん`, `けど`, `のに`, `ので`, `って`, `だけ`, `しか`, `など`.
2. **Verbal & Adjectival Inflection (活用・助動詞):** `〜する`, `〜して`, `〜した`, `〜しない`, `〜できる`, `〜たい`, `〜ている / 〜てる`, `〜ちゃう / 〜ちゃった`, `〜られる`, `〜させる`, `〜すれば`, `〜ながら`, `〜です`, `〜ます`, `〜だった`, `〜じゃない`.
3. **Native Japanese Function Words & Pronouns:** `これ・それ・あれ`, `ここ・そこ`, `私・僕・君・彼・彼女・誰・何`, `ちょっと`, `もう`, `まだ`, `やっぱり`, `とても`, `すごく`, `もし`, `だから`, `でも`, `それで`.
4. **Kun'yomi Verbs, Adjectives, and Nouns:** `食べる`, `飲む`, `行く`, `見る`, `言う`, `思う`, `書く`, `読む`, `作る`, `使う`, `新しい`, `難しい`, `嬉しい`, `楽しい`, `手紙(てがみ)`, `気持ち(きもち)`, `食べ物(たべもの)`.
5. **Jukujikun & Ateji:** `今日(きょう)`, `明日(あした)`, `昨日(きのう)`, `部屋(へや)`, `友達(ともだち)`, `大人(おとな)`, `笑顔(えがお)`, `眼鏡(めがね)`, `真面目(まじめ)`, `流石(さすが)`.
6. **Japanese Onomatopoeia & Emphatic Katakana:** `ドキドキ`, `ワクワク`, `バタバタ`, `ギリギリ`, `スッキリ`, `モヤモヤ`, `マジ`, `ダメ`, `ヤバい`, `ゴミ`, `メガネ`.

## 3. Layer 2 — Chinese On'yomi (音読み → Mandarin)

Convert to Mandarin Chinese:

1. **Sino-Japanese Compounds (漢語熟語):**
   - `会議` → `会议(huìyì)`, `確認` → `确认(quèrèn)`, `解決方法` → `解决方法(jiějué fāngfǎ)`, `環境` → `环境(huánjìng)`.
2. **サ変動詞 (`on'yomi + する`):**
   - Switch the stem to Mandarin; keep Japanese `する` and all its conjugations intact!
   - `確認してください` → `确认(quèrèn)してください`
   - `準備しておけば` → `准备(zhǔnbèi)しておけば`
   - `説明できなかった` → `说明(shuōmíng)できなかった`
3. **1-Kanji On'yomi `-じる / -ずる / -する` Verbs:**
   - `信じる` → `信(xìn)じる`, `感じる` → `感(gǎn)じる`, `訳す` → `译(yì)す`, `関する` → `关(guān)する`.
4. **形容動詞 (`on'yomi + な / に / だ`):**
   - `重要な` → `重要(zhòngyào)な`, `簡単な` → `简单(jiǎndān)な`, `便利な` → `便利(biànlì)な`, `元気に` → `元气(yuánqì)に`.
   - Note: kun'yomi `な`-adjectives (`静かな`, `確かな`, `穏やかな`, `豊かな`) stay Japanese!
5. **On'yomi Suffixes (`-的`, `-化`, `-性`, `-感`, `-中`, `-後`):**
   - `基本的に` → `基本的(jīběnde)に` (or `基本(jīběn)的に` if keeping `的` as Japanese grammar glue)
   - `自動化する` → `自动化(zìdònghuà)する`
   - `開発中` → `开发中(kāifāzhōng)`
6. **Polite Prefix `ご` + On'yomi:**
   - Keep `ご` as Japanese honorific grammar; convert the kango stem: `ご確認` → `ご确认(quèrèn)`, `ご連絡` → `ご连络(liánluò)`.
   - In `晩ご飯`, both 晩 and 飯 are on’yomi. Read `wǎn ご fàn`. In `昼ご飯`, 昼 is native, giving `ひるご fàn`. Compare `昼食` (`zhòushí`) and `昼飯` (`ひるめし`).
7. **Counters & Numerals:**
   - Keep digits in the written form. Read a clock hour like `3時` as `sānshí`. Keep `その時` as `そのとき`.
   - Native kun'yomi counters (`一つ`, `二つ`, `一人`, `二人`, `三日`) stay Japanese.
   - Sino-Japanese counters (`1回`, `3分`, `5時間`, `2番`) may switch to Mandarin in strict reading or stay natural digits in written form.

## 4. Layer 3 — English Katakana (カタカナ語 → English)

Convert to English:

1. **Direct English Loanwords:**
   - `ミーティング` → `meeting`, `スケジュール` → `schedule`, `バグ` → `bug`, `コーヒー` → `coffee`.
   - Insert a single ASCII space around English words adjacent to CJK/kana (`今日の meeting で`), never before/after CJK punctuation (`、`, `。`, `！`, `？`, `「`, `」`).
2. **Compound Katakana Loanwords:**
   - `コードレビュー` → `code review`, `テストケース` → `test case`, `プルリクエスト` → `pull request`, `プロジェクトマネージャー` → `project manager`.
3. **Katakana Verbs (`katakana + する` and `katakana + る`):**
   - `デプロイする` → `deploy する`
   - `リファクタリングした` → `refactoring した` (or `refactor した`)
   - `ググってみた` → `google ってみた`
   - `バグってる` → `bug ってる`
   - `メモっておく` → `memo っておく`
   - **Rule:** Keep the English base/gerund form natural while letting Japanese grammar handle tense, voice, and polarity! Never double-conjugate English + Japanese awkwardly (`deployed した` → prefer `deploy した`).
4. **Wasei-eigo & Abbreviations (`--wasei`):**
   - `natural` *(default)*: Use real idiomatic English (`スマホ` → `smartphone`, `パソコン` → `PC`, `ノートパソコン` → `laptop`, `コンビニ` → `convenience store`, `コンセント` → `power outlet`, `テンション` → `mood`, `マンション` → `apartment`).
   - `literal`: Keep closer to the Japanese coinage (`note PC`, `tension`, `mansion`) when preserving Japanese wordplay.
5. **Non-English Katakana Loanwords:**
   - Because the motto says "カタカナ語は全部英語で読む", non-English Western loanwords in katakana (`パン` ← PT, `アルバイト` ← DE, `アンケート` ← FR, `テーマ` ← DE, `エネルギー` ← DE, `リュック` ← DE) map to their standard English equivalents (`bread`, `part-time job`, `survey`, `theme`, `energy`, `backpack`).

## 5. Register & Tone Guide

A speaker's relationship with the listener affects vocabulary and sentence
endings. Pay attention to what the listener must do. A friendly voice can
give a precise warning. A formal announcement can use a native verb.

When translating from Chinese or English, compare ways to ask for test
results after a test ends.

- **Procedure** · `test 终了后、结果を送信してください。`
- **Polite request** · `test が終わったら、结果を送ってください。`
- **Friendly reminder** · `test が終わったら、结果を送ってね！`

Only the request ending changes between the last two. In all three,
結果 is `jiéguǒ`. A Japanese source keeps the original wording. If it
already says 送信してね, read `sòngxìn してね`. For a technical report,
keep the author's だ・である style. See the [translation guide](./translation.md)
for the same invitation in three settings.
