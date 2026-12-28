# Trilingual Edge Cases & Minefields

This field guide covers the five linguistic traps that break naive Japanese-to-Trilingual conversion. Always check these before outputting Trilingual text.

## 1. 熟字訓 (Jukujikun) — Looks Like Kango, Reads Pure Japanese

Jukujikun are multi-kanji words whose reading belongs to the whole native Japanese word rather than individual on'yomi. **Keep them Japanese.**

| Kanji | True Reading (JA) | Wrong Chinese Trap | Meaning |
| --- | --- | --- | --- |
| 今日 | きょう | ~~jīnrì~~ | today |
| 明日 | あした | ~~míngrì~~ | tomorrow |
| 昨日 | きのう | ~~zuórì~~ | yesterday |
| 今年 | ことし | ~~jīnnián~~ | this year |
| 部屋 | へや | ~~bùwū~~ | room |
| 友達 | ともだち | ~~yǒudá~~ | friend |
| 大人 | おとな | ~~dàrén~~ | adult |
| 一人 / 二人 | ひとり / ふたり | ~~yīrén / èrrén~~ | one / two people |
| 笑顔 | えがお | ~~xiàoyán~~ | smile |
| 眼鏡 | めがね | ~~yǎnjìng~~ | glasses |
| 時計 | とけい | ~~shíjì~~ | watch / clock |
| 田舎 | いなか | ~~tiánshè~~ | countryside |
| 真面目 | まじめ | ~~zhēnmiànmù~~ | serious / earnest |
| 流石 | さすが | ~~liúshí~~ | as expected |
| 土産 | みやげ | ~~tǔchǎn~~ | souvenir |
| 梅雨 | つゆ | ~~méiyǔ~~ | rainy season |
| 紅葉 | もみじ | ~~hóngyè~~ | autumn leaves |
| 素敵 / 可愛い | すてき / かわいい | ~~sùdí / kě'ài~~ | lovely / cute (ateji) |

**Special exception — Foreign Ateji Kanji:** `珈琲` (`コーヒー`), `煙草` (`タバコ`), `倶楽部` (`クラブ`), `硝子` (`ガラス`), `麦酒` (`ビール`) are kanji spellings of foreign katakana loanwords → convert to English (`coffee`, `tobacco`, `club`, `glass`, `beer`).

## 2. 訓読み熟語 (Kun'yomi Compounds) — Native Japanese in Kanji Clothing

Two kanji side by side do NOT automatically mean on'yomi! If both kanji are read with Japanese kun'yomi, **keep them Japanese.**

- `手紙` (`てがみ`, letter — NOT Chinese `shǒuzhǐ` toilet paper!)
- `気持ち` (`きもち`, feeling)
- `食べ物` / `飲み物` / `買い物` / `物語` / `建物`
- `入り口` / `出口` / `売り切れ` / `待ち合わせ` / `引き出し`
- `考え方` / `やり方` / `使い方` / `読み方` / `書き方` / `仕組み`
- `打ち合わせ` / `問い合わせ` / `締め切り` / `取り組み` / `見直し`
- `名前` (`なまえ`), `言葉` (`ことば`), `仕事` (`しごと`), `相手` (`あいて`), `仲間` (`なかま`)
- Compound kun'yomi verbs with okurigana: `見直す`, `思い出す`, `書き込む`, `受け取る`, `立ち上げる`, `下がる`.

## 3. 重箱読み & 湯桶読み (Mixed Readings: On+Kun / Kun+On)

Words that mix one Chinese on'yomi kanji and one Japanese kun'yomi kanji:

| Word | Pattern | Japanese Reading | `split` Mode *(default)* | `keep-ja` Mode |
| --- | --- | --- | --- | --- |
| 場所 | kun + on (湯桶) | ば + しょ | `場`[JA] + `所[suǒ]`[ZH] | `場所` |
| 職場 | on + kun (重箱) | しょく + ば | `职[zhí]`[ZH] + `場`[JA] | `職場` |
| 現場 | on + kun (重箱) | げん + ば | `现[xiàn]`[ZH] + `場`[JA] | `現場` |
| 番組 | on + kun (重箱) | ばん + ぐみ | `番[fān]`[ZH] + `組`[JA] | `番組` |
| 荷物 | kun + on (湯桶) | に + もつ | `荷`[JA] + `物[wù]`[ZH] | `荷物` |
| 毎年 | on + kun (重箱) | まい + とし | `每[měi]`[ZH] + `年`[JA] | `毎年` |
| 手順 | kun + on (湯桶) | て + じゅん | `手`[JA] + `顺[shùn]`[ZH] | `手順` |
| 試合 | on + kun (重箱) | し + あい | `试[shì]`[ZH] + `合`[JA] | `試合` |
| 誕生日 | on + kun | たんじょう + び | `诞生[dànshēng]`[ZH] + `日`[JA] | `誕生日` |

## 4. 同形異義語 (Sino-Japanese False Friends)

On'yomi compounds whose meaning diverges between Japanese and Mandarin. Follow the user's `--false-friends` policy:

- **`literal` (default — strict rule):** Literally pronounce the kanji in Mandarin while preserving the Japanese meaning. This creates the iconic, playful Trilingual flavor.
- **`semantic` (comprehension-first):** Substitute the natural Mandarin word with the same meaning.

| Japanese | JP Meaning | `literal` Mode | `semantic` Mode |
| --- | --- | --- | --- |
| 勉強 | study | `勉强[miǎnqiǎng]` | `学习[xuéxí]` |
| 大丈夫 | okay / safe | `大丈夫[dàzhàngfu]` | `没问题[méiwèntí]` |
| 遠慮 | hold back politely | `远虑[yuǎnlǜ]` | `客气[kèqi]` |
| 邪魔 | disturb / intrude | `邪魔[xiémó]` | `打扰[dǎrǎo]` |
| 結構 | quite / fine / enough | `结构[jiégòu]` | `挺好[tǐnghǎo]` |
| 検討 | consider / review | `检讨[jiǎntǎo]` | `评估[pínggū]` |
| 迷惑 | trouble / nuisance | `迷惑[míhuò]` | `麻烦[máfan]` |
| 階段 | stairs | `阶段[jiēduàn]` | `楼梯[lóutī]` |
| 怪我 | injury | `怪我[guàiwǒ]` | `受伤[shòushāng]` |
| 喧嘩 | fight / quarrel | `喧哗[xuānhuá]` | `吵架[chǎojià]` |
| 残業 | overtime | `残业[cányè]` | `加班[jiābān]` |
| 出張 | business trip | `出张[chūzhāng]` | `出差[chūchāi]` |
| 宿題 | homework | `宿题[sùtí]` | `作业[zuòyè]` |
| 結束 | unity / solidarity | `结束[jiéshù]` | `团结[tuánjié]` |
| 便宜 | convenience | `便宜[biànyí]` | `便利[biànlì]` |
| 余裕 | spare room / easy | `余裕[yúyù]` | `轻松[qīngsōng]` |

## 5. Katakana Traps: Wasei-eigo vs Non-English Loanwords vs Native Katakana

### A. MUST STAY JAPANESE (Never Convert to English)
- **Onomatopoeia & mimetics:** `ドキドキ`, `ワクワク`, `バタバタ`, `ギリギリ`, `キラキラ`, `モヤモヤ`, `スッキリ`, `ニコニコ`, `ゴロゴロ`, `ペラペラ`, `サクサク`, `コツコツ`, `サクッと`, `パッと`, `ガッカリ`, `ビックリ`, `アッサリ`, `ピッタリ`, `バッチリ`.
- **Emphatic native Japanese / slang:** `ダメ`, `マジ`, `ヤバい`, `ウザい`, `キモい`, `ムリ`, `アリ/ナシ`, `コレ/ソレ/アレ`, `ゴミ`, `カギ`, `メガネ`, `ガチ`, `ネタ`, `ツッコミ`, `ボケ`, `ノリ`, `メッチャ`, `ホント`.
- **Native Japanese animals/plants/culture in katakana:** `ネコ`, `イヌ`, `サクラ`, `マグロ`, `ワサビ`, `ネギ`, `オニギリ`, `ウドン`, `ソバ`, `マッチャ`, `オンセン`.

### B. Wasei-eigo & Abbreviations (Map to Idiomatic English)
- `スマホ` → `smartphone`, `パソコン` → `PC`, `ノートパソコン` → `laptop`
- `コンビニ` → `convenience store`, `エアコン` → `air conditioner`, `プレゼン` → `presentation`
- `テンション` → `mood` *(NOT tension)*, `コンセント` → `power outlet` *(NOT consent)*, `マンション` → `apartment` *(NOT mansion)*
- `ドンマイ` → `no worries`, `マイペース` → `at my own pace`, `リベンジ` → `rematch`, `ワンチャン` → `maybe`

### C. Non-English Katakana Loanwords (Map to English)
- `パン` (PT) → `bread`, `アルバイト / バイト` (DE) → `part-time job`, `アンケート` (FR) → `survey`, `テーマ` (DE) → `theme`, `エネルギー` (DE) → `energy`, `リュック` (DE) → `backpack`, `カルテ` (DE) → `medical chart`.
