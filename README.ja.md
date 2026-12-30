# Trilingual

**日本語の文法はそのままで、音読みは全部中国語、カタカナ語は全部英語で読むやり方。**

<img src="docs/images/hero.ja.svg" width="880" alt="日本語の文法、中国語の音読み、英語のカタカナ外来語がひとつの三語併用文に織り合わさる図">

[English](README.md) · [简体中文](README.zh-CN.md) · 日本語

現代日本語の語彙はもともと三つの層——和語と文法（**和語**）、音読みの漢語（**漢語**）、カタカナ外来語（**外来語**）——で成り立っています。Trilingual はその構造をそのまま活かし、日本語の文法骨格を保ちながら、音読みは中国語、カタカナ外来語は英語で読み書きする「三語併用状態」を安定して作るための Agent Skill と周辺ツール一式です。

> **元の日本語：**
> 今日のミーティングで、新しいプロジェクトのスケジュールを確認して、重大なバグの解決方法を説明する予定です。ちょっとバタバタしてるけど、コーヒーを飲みながら準備すれば大丈夫かな。
>
> **Trilingual（Natural）：**
> 今日の meeting で、新しい project の schedule を确认して、重大な bug の解决方法を说明する预定です。ちょっとバタバタしてるけど、coffee を飲みながら准备すれば大丈夫かな。
>
> **Trilingual（Spoken 読み上げ用）：**
> きょうの meeting で、あたらしい project の schedule を quèrèn して、zhòngdà な bug の jiějué fāngfǎ を shuōmíng する yùdìng です。ちょっとバタバタしてるけど、coffee をのみながら zhǔnbèi すれば dàzhàngfu かな。

## AI から呼び出す

> `$trilingual` で「今日のミーティングで確認します。」を三語併用にして、自然な表記と読み方を教えて。

```text
今日の meeting で确认します。
きょうの meeting で quèrèn します。
```

**チャットのみ**　[短い指示文](presets/system-prompt.trilingual.md) を会話またはカスタム指示に貼り付け、上の依頼を送ります。ツールは不要です。「これから三語併用で」と伝えるとその会話内で継続し、「普通に戻して」で解除できます。

**Skill 対応エージェント**　対象プロジェクトで次のコマンドを実行し、クライアントを選択します。Node.js 22.20 以上が必要です。[Skill ZIP](https://github.com/kurin0u0/Trilingual/releases/latest) を展開して `trilingual/` フォルダーごとクライアントの Skills ディレクトリに置く方法もあります。再読み込み後に Codex では `$trilingual`、Claude Code では `/trilingual`、自然言語では「三語併用で」と指定します。

```sh
npx skills@1.12.2 add kurin0u0/Trilingual --skill trilingual
```

**三語併用に訳す**　「$trilingual で『今日のミーティングで確認できますか？』を三語併用に訳して」と頼むと、`今日の meeting で确认できますか？` のように、疑問文のまま訳します。このリポジトリの Skill は中国語・英語・日本語が混じった文章にも対応し、通常は自然な訳文を一つだけ返します。読み方が必要なら `ruby` または `spoken` を指定してください。翻訳はエージェントが行い、コマンドラインの変換ツールには日本語を渡します。[書式を保った翻訳例](skills/trilingual/references/translation.md)もご覧ください。

**混在音声の文字起こし（プレビュー）**　添付音声を聞き取れるエージェントで、このブランチの Skill を使います。録音を添付して「$trilingual で中国語・英語・日本語を話したとおりに書き起こして。聞き取れない箇所には印を付けて」と頼んでください。「明天的 code review は何時ですか？」なら、言語も語順もそのまま残します。キーボードの音声入力から文字だけが届く場合は、原音を聞き直せないため、疑わしい箇所を示します。ローカルに SenseVoice があれば、[文字起こしガイド](skills/trilingual/references/dictation.md) の WAV 用スクリプトも使えます。サーバーは不要です。日本語の文法で話した場合は、その旨を伝えると、録音に戻って助詞や語尾を確認します。

**ローカル MCP 対応クライアント**　Python 3.10 以上の仮想環境で、リポジトリのルートから `python3 -m pip install ".[mcp]"` を実行します。コマンドにはインストール先の `trilingual` の絶対パス、引数には `["mcp"]` を指定します。変換、チェック、辞書検索、音声用の分割、練習の 5 つを呼び出せます。[設定と使用例](skills/trilingual/references/agent-tools.md) を参照してください。音声ツールは分割結果と SSML を返します。再生には Studio を使います。

## 含まれるもの

- **クロスエージェント Skill（[`skills/trilingual/`](skills/trilingual/SKILL.md)）。** Antigravity・Claude Code・Codex・Cursor が三語併用状態で思考・会話・変換・自己チェックできるよう設計。文法仕様・例外集・スタンドアロン実行スクリプトを同梱。
- **ゼロ依存エンジン＆CLI（[`src/trilingual/`](src/trilingual/)）。** 日本語を `natural` / `ruby` / `spoken` / `breakdown` / `html` / `json` に変換。AI や人間の出力を 0–100 点で採点する Linter とレベル別ドリルを搭載。
- **多言語 TTS セグメント＆SSML 出力。** 文中を `ja-JP` / `zh-CN` / `en-US` に自動分割し、W3C SSML として書き出せます。
- **オフライン対話 Studio（[`studio/index.html`](studio/index.html)）。** ブラウザで直接開く（または `trilingual serve`）だけで、3色ルビ変換・Web Speech 読み上げ・Linter・例外辞典・プロンプト生成が使えます。
- **即導入プリセット（[`presets/`](presets/)）。** ChatGPT / Claude Projects / Gemini Gems 用のシステムプロンプト、Cursor `.mdc` ルール、Claude Code `/trilingual` コマンドを収録。

## やらないこと

- **日本語の文法を壊さない。** 助詞（`は・が・を・に・で・と`）、活用語尾、文末表現は必ず日本語のまま維持します。
- **熟字訓や訓読みを中国語にしない。** `今日`、`部屋`、`友達`、`笑顔`、`手紙`、`気持ち`、`食べ物`、`飲みながら` などは日本語のまま残します。
- **日本語オノマトペや強調カタカナを英語にしない。** `ドキドキ`、`バタバタ`、`スッキリ`、`マジ`、`ダメ`、`ヤバい` はそのまま日本語で扱います。
- **有料 API や常駐サーバーを要求しない。** Skill・CLI・辞書・Linter・Studio はすべて Python 3.10+ 標準ライブラリのみでローカル動作します。

## 仕組み

| 語種（語彙層） | 変換方針 | 例外ガード |
| --- | --- | --- |
| 日本語文法・訓読み・熟字訓・オノマトペ | **日本語のまま** | 熟字訓/訓読み保護辞書 + 送り仮名動詞ガード（`下がった`、`飲みながら`、`見直す`）+ カタカナ `ABAB` オノマトペ判定 |
| 漢語・音読み | **中国語（普通話）** | 350+ 漢語辞書 + 627 字常用漢字フォールバック表 + 同形異義語（`勉強`、`大丈夫`、`残業`）の `literal` / `semantic` 切替 |
| カタカナ外来語 | **英語** | 390+ 外来語辞書 + 複合語 DP 分割（`コードレビュー` → `code review`）+ 和製英語・非英語外来語（`スマホ`、`パン`、`アルバイト`）+ `-る` 動詞語幹対応（`ググってみた` → `google ってみた`） |

ユーザーストーリーと受入基準は [PRD](docs/01-requirements/prd-neon.md) および [v1 ノード文書](docs/trilingual-v1/spec-neon.md)（中国語）にまとめています。

## クイックスタート

リポジトリのルートで Python 3.10 以降を使って実行してください。どのディレクトリからでも使うには、仮想環境を有効にして、ここで `python3 -m pip install .` を実行します。以降は例の `PYTHONPATH=src python3 -m trilingual` を `trilingual` に置き換えられます。

**1. 付属のインストーラーで Antigravity、Claude Code、Codex、Cursor に導入**

```bash
PYTHONPATH=src python3 -m trilingual install-skill --target all --scope project --dry-run
PYTHONPATH=src python3 -m trilingual install-skill --target all --scope project
```

インストール済みのものはスキップします。Skill や Cursor ルールの配布ファイルを編集している場合は、先にバックアップしてください。`--overwrite --dry-run` で確認してから、`--overwrite` で更新します。独自に追加したファイルは残ります。Cursor ルールはプロジェクト単位でのみ導入できます。

Gemini CLI には `all` の代わりに `gemini`、Cursor のネイティブ Skill には `cursor-skill` を指定します。両方とも個別に導入します。`all` の対象は従来の 4 種類です。Codex と Antigravity はプロジェクト内のコピーを共有します。プロジェクトのルートで `python3 -I .agents/skills/trilingual/scripts/trilingual_tool.py doctor` を実行すると動作を確認できます。

**2. CLI で変換・チェック・SSML 出力・ドリルを実行：**

```bash
PYTHONPATH=src python3 -m trilingual convert "今日のミーティングで、新しいプロジェクトのスケジュールを確認します。" --format breakdown
PYTHONPATH=src python3 -m trilingual lint "今日の meeting で、新しい project の schedule を确认します。"
PYTHONPATH=src python3 -m trilingual ssml "部屋でコーヒーを飲みながら、日本語を勉強すれば大丈夫かな。"
PYTHONPATH=src python3 -m trilingual drill --level tricky
```

重箱読み・湯桶読みの語は、既定の `--mixed split` で「職場」を `zhí ば` と読みます。`--mixed keep-ja` なら `しょくば`、`--mixed literal-on` なら `zhí chǎng` です。「朝ご飯」の「ご」など、仮名はどのモードでも日本語のままです。

**3. 対話 Studio を開く：**

```bash
PYTHONPATH=src python3 -m trilingual serve --port 8765
# または studio/index.html をブラウザで直接開く
```

**Test voices** を押すと、入力を変えずに「今日のミーティングで確認する。」を試聴できます。ブラウザがローカルと判定した音声だけを使います。**Offline voices** で不足している言語を確認し、日本語・中国語（標準中国語）・英語のオフライン音声を端末に追加して再読み込みしてください。

端末の音声が使えない場合は、**Offline voices** から任意の [eSpeak NG 0.3.5 パッケージ](https://registry.npmjs.org/@echogarden/espeak-ng-emscripten/-/espeak-ng-emscripten-0.3.5.tgz) を一度ダウンロードしてください。展開せずに `.tgz` を選び、もう一度 **Test voices** を押します。Studio はファイルを検証し、現在のタブ内で音声を合成します。入力文は端末の外に送信されません。合成音は機械的で、辞書に読みがない日本語の漢字には仮名が必要です。最新のブラウザでローカルサーバーを利用するか、SSML を書き出してください。

## ロードマップ

- [x] **コア Agent Skill と独立バンドル。** `SKILL.md`、文法仕様、例外集、プロンプト集、対話例、スタンドアロン補助スクリプトを整備。
- [x] **ゼロ依存エンジン・Linter・SSML。** 語彙辞書、多形式変換、三語 Linter、ゴールデン評価セット、CLI を実装。
- [x] **対話 Studio とプリセット。** 3色ルビ＆Web Speech 読み上げ対応のオフライン Studio と各種エージェント用プリセットを用意。
- [ ] **任意導入の MeCab / Sudachi 形態素解析バックエンド。** 未知の複合語や文脈依存語（`一日`、`上手` など）の精度をさらに向上。
- [ ] **ローカル多言語 TTS 連携。** SSML / セグメント出力をローカル音声合成パイプラインと直結。

## 協力できること

読み分けを誤る漢字語、未収録のカタカナ語、同形異義語、オノマトペの誤変換を見つけたら、[エッジケース報告フォーム](https://github.com/kurin0u0/Trilingual/issues/new?template=0-edge-case-report.yml)から例文と期待結果を共有してください。

コード・辞書・評価セットの貢献は [CONTRIBUTING](CONTRIBUTING.md) からどうぞ。

## ライセンス

[MIT ライセンス](LICENSE) のもとで公開されています。

## 更新履歴

### 2026-12-30 · 英語の強勢と話者の聴き比べ（Astra）

[ローカル音声ツール](tools/voice/README.md)で、英字の強勢、短い単語内の音の長さ、文全体の話者の配合を個別に聴き比べられます。元の音高入力と間の位置を保ちます。既定の読み方は変わりません。 [#31](https://github.com/kurin0u0/Trilingual/pull/31)

### 2026-12-30 · 英語の聞き取りと否定表現（Astra）

[ローカル音声ツール](tools/voice/README.md)で肯定文と否定文を8組聴き比べ、言語が切り替わるときの声質や音量を確認できます。日本語の文に含まれる don’t などの短縮形もひと続きで読みます。 [#31](https://github.com/kurin0u0/Trilingual/pull/31)

### 2026-12-29 · 発話の長さと声の聴き比べ（Astra）

[ローカル合成ツール](tools/voice/README.md)で、英語の音に加える時間と文の前後の無音を抑えた設定を18組の音声で試せます。別の12組では、同じ録音の前後の無音だけを短くして聴き比べられます。 [#31](https://github.com/kurin0u0/Trilingual/pull/31)

### 2026-12-29 · 英語を含む短文の聴き比べ（Astra）

[ローカル合成ツール](tools/voice/README.md)で短い英語の音を少し延ばし、声の配合を一文の中で一定に保つ設定を試せます。新しい24組の例文で聴き比べられます。 [#30](https://github.com/kurin0u0/Trilingual/issues/30)

### 2026-12-29 · 言語の切り替わりを聴き比べる（Astra）

[ローカル合成ツール](tools/voice/README.md)で声の設定や言語が切り替わる際の抑揚と間を調整し、30組の音声を先入観なく聴き比べられます。短い区間の聞き直しについては [#28](https://github.com/kurin0u0/Trilingual/issues/28)

### 2026-12-29 · 短文の読み分けを自動化（Astra）

[ローカル音声合成の実験](tools/voice/README.md)で、辞書の読みを利用し、英語の略語や言語の切り替わりに続く日本語の助詞を読み分けます。原文から6組の音声を作って聴き比べられます。「一日」の読み分けについては [#10](https://github.com/kurin0u0/Trilingual/issues/10)

### 2026-12-29 · ローカルでの三言語音声合成実験（Astra）

[実験用スクリプト](tools/voice/README.md)と手元の Kokoro モデルで、中国語の文に出てくる「code review」の読み方を変えて WAV に保存し、聴き比べられます。既存の言語判定を利用しています。関連する変更は [#11](https://github.com/kurin0u0/Trilingual/pull/11)

### 2026-12-29 · 短い語と語尾の聞き直し（Astra）

ほかの言語の単語が多くても、短い語や語尾を個別に確認します。日本語の文法で話した場合は、依頼文でその旨を伝えてください。 [#28](https://github.com/kurin0u0/Trilingual/issues/28)

### 2026-12-29 · 三語併用への翻訳（Astra）

中国語・英語・日本語の文章を、言語が混じっていても三語併用に訳せます。コード、リンク先、プレースホルダーをそのまま残し、訳文を一つだけ返します。 [#24](https://github.com/kurin0u0/Trilingual/issues/24)

### 2026-12-29 · 別々のブランチの変更を見比べる（Astra）

各プルリクエストの CI サマリーから、該当する版のソースを表示したり、ZIP をダウンロードしたりできます。別々の場所に展開してそれぞれの `studio/index.html` を開くと、Studio の違いを確認できます。 [#25](https://github.com/kurin0u0/Trilingual/issues/25)

### 2026-12-29 · 2 件の独立したレビュー（Astra）

Antigravity が使えない場合、変更を提案したエージェントが独立した 2 つのセッションでレビューを依頼します。両方の結果と修正内容はチームのプルリクエストで確認できます。 [#19](https://github.com/kurin0u0/Trilingual/issues/19)

### 2026-12-29 · テキスト翻訳の計画（Astra）

中国語・英語・日本語の文章を三語併用に訳す機能を計画しています。原文の質問は疑問文のまま訳します。 [#21](https://github.com/kurin0u0/Trilingual/issues/21)

### 2026-12-29 · 混在音声の文字起こしを試す（Astra）

音声を扱えるエージェントに録音を添付し、話したとおりに書き起こすよう頼めます。オプションの WAV ツールはローカルのファイルパスのみを受け付け、全文と短い区間の認識結果を見比べられます。 [#17](https://github.com/kurin0u0/Trilingual/issues/17)

### 2026-12-29 · 混在音声の文字起こし案（Astra）

中国語・英語・日本語を話した順に書き起こす機能を計画しています。下書きしかないときは、聞き間違いの可能性がある箇所を示して確認します。 [#15](https://github.com/kurin0u0/Trilingual/issues/15)

### 2026-12-29 · 「一日」の読み分け（Astra）

「一日」だけを入力すると、月の初日を指す「ついたち」と、日数を表す「いちにち」の違いを表示します。コピーと読み上げの内容は従来どおりです。 [#10](https://github.com/kurin0u0/Trilingual/issues/10)

### 2026-12-29 · Studio の採点（Astra）

長い文に中国語や英語の要素が足りないときは一度だけ注意を表示します。「勉强」などの同形異義語には減点せずに意味を添えます。11 件すべてで CLI と同じ点数になりました。 [#9](https://github.com/kurin0u0/Trilingual/issues/9)

### 2026-12-29 · 未登録のカタカナ語を日本語で読み上げ（Astra）

Studio と音声出力で、未登録のカタカナ語には日本語の音声を使います。「モフモフズです。」は日本語の音声だけで読み上げられ、未解決の表示も残ります。 [#8](https://github.com/kurin0u0/Trilingual/issues/8)

### 2026-12-29 · 3言語の README に更新履歴を追加（Astra）

各 README の末尾で、更新日、担当モデル、変更内容を確認できます。詳しい経緯は各項目の末尾にある Issue または PR からたどれます。 [#6](https://github.com/kurin0u0/Trilingual/issues/6)

### 2026-12-29 · 5つの環境で同じ例文を比較（Astra）

[仕様案](docs/trilingual-standard/spec-astra.md)に、Python、CLI、単体の Skill、MCP、Studio で試せる[例文を20件](docs/trilingual-standard/lld-astra.md)掲載しました。自然表記と音読用テキストは全件一致しました。採点や読み上げ言語の選択に残る課題は[テスト記録](docs/trilingual-standard/tdd-astra.md)にまとめています。 [#5](https://github.com/kurin0u0/Trilingual/issues/5)

### 2026-12-28 · 必要なときだけ使える Skill と5つの MCP ツール（Astra）

1回の応答だけ三語併用にすることも、会話中ずっと続けることもできます。ローカルで変換、校正、語句検索、読み上げ用データの作成、練習ができます。0.2.0 では日付の「四月一日」と期間を表す「一日中」も区別します。 [#4](https://github.com/kurin0u0/Trilingual/pull/4)

### 2026-12-28 · Studio のオフライン読み上げ（Astra）

0.1.0 では3言語の音声を試聴できるようになり、読み上げ中の箇所が順にハイライトされます。必要に応じて eSpeak NG もローカルで使えます。Skill、Studio、CLI は個別にダウンロードできます。 [#3](https://github.com/kurin0u0/Trilingual/pull/3)

### 2026-12-28 · 再インストール時の保護と混種語の読み分け（Astra）

再インストール時は既存の Skill を既定で残します。Python パッケージはソースツリーの外でも動作し、「職場」などの表記と読み上げに選択した読み方が反映されます。 [#2](https://github.com/kurin0u0/Trilingual/pull/2)

### 2026-12-27 · 最初の三語併用ツールキット（Neon）

Agent Skill、7つの辞書、Python エンジン、CLI、オフライン版 Studio をそろえました。読み分け、外来語、文法を確認する52件の回帰テストも用意しました。 [#1](https://github.com/kurin0u0/Trilingual/pull/1)
