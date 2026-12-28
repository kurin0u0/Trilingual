# Trilingual examples

Return the requested form only. These examples show several forms side by side for comparison.

## 1. Engineering Standup (Tech + Everyday)

- **Original JA:**
  今日のミーティングで、新しいプロジェクトのスケジュールを確認して、重大なバグの解決方法を説明する予定です。ちょっとバタバタしてるけど、コーヒーを飲みながら準備すれば大丈夫かな。
- **Natural (`literal`):**
  今日の meeting で、新しい project の schedule を确认して、重大な bug の解决方法を说明する预定です。ちょっとバタバタしてるけど、coffee を飲みながら准备すれば大丈夫かな。
- **Ruby (`literal`):**
  今日の **meeting** で、新しい **project** の **schedule** を确认[quèrèn]して、重大[zhòngdà]な **bug** の解决方法[jiějué fāngfǎ]を说明[shuōmíng]する预定[yùdìng]です。ちょっとバタバタしてるけど、**coffee** を飲みながら准备[zhǔnbèi]すれば大丈夫[dàzhàngfu]かな。
- **Spoken:**
  きょうの meeting で、あたらしい project の schedule を quèrèn して、zhòngdà な bug の jiějué fāngfǎ を shuōmíng する yùdìng です。ちょっとバタバタしてるけど、coffee をのみながら zhǔnbèi すれば dàzhàngfu かな。
- **Traps handled:** `今日` (jukujikun → JA), `新しい` & `飲みながら` (kun'yomi → JA), `バタバタ` (onomatopoeia → JA), `大丈夫` (false friend → literal `dàzhàngfu`, or `没问题` in semantic mode).

## 2. Debugging Victory (Casual Slang + Katakana `-る` Verb)

- **Original JA:**
  マジでドキドキしたけど、エラーをググってみたらアッサリ解決できてスッキリした！
- **Natural:**
  マジでドキドキしたけど、error を google ってみたらアッサリ解决できてスッキリした！
- **Spoken:**
  マジでドキドキしたけど、error を google ってみたらアッサリ jiějué できてスッキリした！
- **Traps handled:** `マジ`, `ドキドキ`, `アッサリ`, `スッキリ` all stay Japanese; `ググってみたら` splits cleanly into `google ってみたら`.

## 3. Cafe Study Session (False Friends: Literal vs Semantic)

- **Original JA:**
  部屋でコーヒーを飲みながら、日本語を勉強すれば大丈夫かな。
- **Natural (`literal`):**
  部屋で coffee を飲みながら、日本语を勉强すれば大丈夫かな。
- **Natural (`semantic`):**
  部屋で coffee を飲みながら、日本语を学习すれば没问题かな。
- **Spoken (`literal`):**
  へやで coffee をのみながら、Rìběnyǔ を miǎnqiǎng すれば dàzhàngfu かな。
- **Spoken (`semantic`):**
  へやで coffee をのみながら、Rìběnyǔ を xuéxí すれば méiwèntí かな。

## 4. Errands & Commute (Mixed Readings + Non-English Katakana)

- **Original JA:**
  職場の場所を確認してから、手紙と荷物を準備して、コンビニでパンを買った。
- **Natural (`mixed=split`):**
  职場の場所を确认してから、手紙と荷物を准备して、convenience store で bread を買った。
- **Ruby (`mixed=split`):**
  职[zhí]場の場所[suǒ]を确认[quèrèn]してから、手紙と荷物[wù]を准备[zhǔnbèi]して、**convenience store** で **bread** を買った。
- **Spoken (`mixed=split`):**
  zhí ばのば suǒ を quèrèn してから、てがみとに wù を zhǔnbèi して、convenience store で bread をかった。
- **Traps handled:** `職場` (`zhí`+`ば`), `場所` (`ば`+`suǒ`), `荷物` (`に`+`wù`), `手紙` (`てがみ` kun'yomi → JA!), `コンビニ` (wasei → `convenience store`), `パン` (Portuguese → `bread`).

## 5. Starting and ending a conversation

> **User** これから三語併用で話そう。明日のミーティングで何を説明する？
>
> **Assistant** 新しい project の schedule を说明するよ。
>
> **User** ちょっとドキドキするね。
>
> **Assistant** うん。でも、资料を确认しておけば大丈夫だよ。
>
> **User** 普通の日本語に戻して。何を確認するの？
>
> **Assistant** プロジェクトのスケジュールを確認するよ。

## 6. Technical Design Summary (Formal Written Style)

- **Original JA:**
  このツールは、日本語の文法を維持したまま、音読みを中国語に、外来語を英語に変換します。
- **Natural:**
  この tool は、日本语の文法を维持したまま、音读を中国语に、外来语を英语に变换します。
- **Spoken:**
  この tool は、Rìběnyǔ の wénfǎ を wéichí したまま、yīndú を Zhōngguóyǔ に、wàiláiyǔ を Yīngyǔ に biànhuàn します。
