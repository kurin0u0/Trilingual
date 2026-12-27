# Trilingual Examples Across Registers

Real-world demonstrations showing how Japanese grammar, Chinese on'yomi, and English katakana weave together across six styles.

## 1. Engineering Standup (Tech + Everyday)

- **Original JA:**
  今日のミーティングで、新しいプロジェクトのスケジュールを確認して、重大なバグの解決方法を説明する予定です。ちょっとバタバタしてるけど、コーヒーを飲みながら準備すれば大丈夫かな。
- **Natural (`literal`):**
  今日の meeting で、新しい project の schedule を确认して、重大な bug の解决方法を说明する预定です。ちょっとバタバタしてるけど、coffee を飲みながら准备すれば大丈夫かな。
- **Ruby (`literal`):**
  今日の **meeting** で、新しい **project** の **schedule** を确认[quèrèn]して、重大[zhòngdà]な **bug** の解决方法[jiějué fāngfǎ]を说明[shuōmíng]する预定[yùdìng]です。ちょっとバタバタしてるけど、**coffee** を飲みながら准备[zhǔnbèi]すれば大丈夫[dàzhàngfu]かな。
- **Spoken:**
  きょうの meeting で、あたらしい project の schedule を quèrèn して、zhòngdà な bug の jiějué fāngfǎ を shuōmíng する yùdìng です。ちょっとバタバタしてるけど、coffee を飲みながら zhǔnbèi すれば dàzhàngfu かな。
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
  へやで coffee を飲みながら、Rìběnyǔ を miǎnqiǎng すれば dàzhàngfu かな。
- **Spoken (`semantic`):**
  へやで coffee を飲みながら、Rìběnyǔ を xuéxí すれば méiwèntí かな。

## 4. Errands & Commute (Mixed Readings + Non-English Katakana)

- **Original JA:**
  職場の場所を確認してから、手紙と荷物を準備して、コンビニでパンを買った。
- **Natural (`mixed=split`):**
  职場の場所を确认してから、手紙と荷物を准备して、convenience store で bread を買った。
- **Ruby (`mixed=split`):**
  职[zhí]場の場所[suǒ]を确认[quèrèn]してから、手紙と荷物[wù]を准备[zhǔnbèi]して、**convenience store** で **bread** を買った。
- **Spoken (`mixed=split`):**
  zhí ばのば suǒ を quèrèn してから、てがみとに wù を zhǔnbèi して、convenience store で bread を買った。
- **Traps handled:** `職場` (`zhí`+`ば`), `場所` (`ば`+`suǒ`), `荷物` (`に`+`wù`), `手紙` (`てがみ` kun'yomi → JA!), `コンビニ` (wasei → `convenience store`), `パン` (Portuguese → `bread`).

## 5. Multi-Turn Trilingual Dialogue

> **A:** 今日の code review、もう完了した？ちょっと schedule がギリギリなんだよね。
> **B:** うん、さっき feedback を全部确认して、簡単な refactoring も完了したよ！ただ、一つだけ微妙な bug が残ってて、いま原因を调查してるところ。
> **A:** マジか、それは大変だね。無理しないで、coffee でも飲みながら休憩しよう。必要なら私も協力するよ！
> **B:** ありがとう！じゃあ 10 分だけ relax してから、一緒に解决方法を商谈しよう。

## 6. Technical Design Summary (Formal Written Style)

- **Original JA:**
  このツールは、日本語の文法を維持したまま、音読みを中国語へ、カタカナ語を英語へ自動変換するエージェントスキルです。
- **Natural:**
  この tool は、日本语の文法を维持したまま、音读を中国语へ、カタカナ语を英语へ自动变换する agent skill です。
- **Spoken:**
  この tool は、Rìběnyǔ の wénfǎ を wéichí したまま、yīndú を Zhōngguóyǔ へ、カタカナ yǔ を Yīngyǔ へ zìdòng biànhuàn する agent skill です。
