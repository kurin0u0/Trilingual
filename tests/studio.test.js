// Exercise the offline page's public controls without a browser or any npm packages.
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const { test } = require("node:test");
const vm = require("node:vm");

const readStudio = file => readFileSync(join(__dirname, "../studio", file), "utf8");
const html = readStudio("index.html");
const bundle = readStudio("lexicon_bundle.js");
const script = html.match(/<script>([\s\S]*?)<\/script>/)[1];

const localVoice = lang => ({ lang, localService: true });

function studio(voices = ["ja-JP", "en-US", "zh-HK", "zh-CN"].map(localVoice)) {
  const elements = {};
  for (const [, id] of html.matchAll(/\bid="([^"]+)"/g)) {
    elements[id] = {
      value: "", style: {},
      addEventListener(name, handler) { this[name] = handler; },
      set(value) { this.value = value; this.input({ target: this }); },
    };
  }
  elements.optScript.value = "simplified";
  elements.optRate.value = "1.0";
  const spoken = [];
  const context = vm.createContext({
    document: {
      getElementById: id => elements[id],
      querySelectorAll: () => [],
      querySelector: () => null,
    },
    window: { speechSynthesis: {
      getVoices: () => voices,
      speak: u => spoken.push(u),
      cancel() {},
    } },
    SpeechSynthesisUtterance: class { constructor(text) { this.text = text; } },
    navigator: { clipboard: { writeText: async () => {} } },
    setTimeout() {},
  });
  vm.runInContext(bundle, context);
  vm.runInContext(script, context);
  return { ...elements, spoken };
}

test("lint and conversion agree on complete compounds, unknown words and Japanese endings", () => {
  const ui = studio();
  ui.inputJa.set("今日のコードレビューでググってみた。");
  assert.match(ui.richOutput.innerHTML, />code<.*>review<.*>google<.*>ってみた</);
  ui.lintInput.set("今日のコードレビューで確認する。");
  assert.match(ui.lintScoreBox.innerHTML, /^FAIL/);
  assert.match(ui.lintIssues.innerHTML, /LEAKED_KATAKANA_LOANWORD.*コードレビュー.*code review/);
  for (const sample of ["ドキドキした。", "モフモフだ。", "バスケットボールを見る。", "寝る。", "見た。", "見て。", "寒くてフルフル震えた。"]) {
    ui.lintInput.set(sample);
    assert.match(ui.lintScoreBox.innerHTML, /^PASS/, sample);
  }
  ui.inputJa.set("寒くてフルフル震えた。");
  assert.match(ui.spokenOutput.textContent, /フルフル/);
  ui.lintInput.set("今天讨论了 project。");
  assert.match(ui.lintIssues.innerHTML, /MISSING_JA_BACKBONE/);
  ui.lintInput.set("  ");
  assert.match(ui.lintScoreBox.textContent, /^FAIL · Flow Score 0\/100/);
  assert.match(ui.lintIssues.innerHTML, /EMPTY_INPUT/);
});

test("unknown kanji do not hide later jukujikun, and long runs remain intact", () => {
  const ui = studio();
  ui.inputJa.set("龘".repeat(1000) + "今日の" + "バグ".repeat(1000) + "。");
  assert.match(ui.spokenOutput.textContent, /きょうの bug /);
  assert.equal(ui.spokenOutput.textContent.match(/龘/g).length, 1000);
  assert.equal(ui.spokenOutput.textContent.match(/bug/g).length, 1000);
});

test("SSML preserves punctuation, spacing and escaping and updates with text and rate", () => {
  const ui = studio();
  ui.inputJa.set("「今日の A & B」は確認済み。");
  ui.btnCopySSML.click();
  assert.match(ui.ssmlOutput.textContent, /ja-JP">「きょうの /);
  assert.match(ui.ssmlOutput.textContent, /en-US">A &amp; B」/);
  ui.optRate.set("0.95");
  assert.match(ui.ssmlOutput.textContent, /<prosody rate="95%">/);
  ui.inputJa.set("明日です。🌟");
  assert.match(ui.ssmlOutput.textContent, /あしたです。🌟/);
  assert.match(ui.richOutput.innerHTML, />🌟</);
  assert.doesNotMatch(ui.ssmlOutput.textContent, /きょう/);
  ui.inputJa.set("何ですか。何が何だ。");
  assert.match(ui.ssmlOutput.textContent, /なんですか。なにがなんだ。/);
  ui.inputJa.set("今日\u0001です。");
  assert.match(ui.ssmlOutput.textContent, /Cannot export SSML/);
});

test("speech follows language order and cancelled callbacks cannot restart a queue", () => {
  const ui = studio();
  ui.inputJa.set("今日のミーティングで確認する。");
  ui.btnSpeak.click();
  assert.equal(ui.spoken[0].lang, "ja-JP");
  ui.spoken[0].onend();
  assert.equal(ui.spoken[1].lang, "en-US");
  ui.btnStop.click();
  ui.spoken[1].onerror({ error: "interrupted" });
  assert.equal(ui.spoken.length, 2);
  ui.inputJa.set("確認です。");
  ui.btnSpeak.click();
  assert.equal(ui.spoken[2].voice.lang, "zh-CN");
  ui.inputJa.set("明日です。");
  ui.spoken[2].onend();
  assert.equal(ui.spoken.length, 3);
});

test("speech prefers a local language match over an exact remote voice", () => {
  const british = localVoice("en-GB");
  const ui = studio([{ lang: "en-US", localService: false }, british]);
  ui.inputJa.set("ミーティング");
  ui.btnSpeak.click();
  assert.equal(ui.spoken.length, 1);
  assert.equal(ui.spoken[0].voice, british);
});

test("speech requires a confirmed local voice for every language before speaking", () => {
  for (const [voices, missing] of [
    [[], "ja-JP"],
    [[{lang: "ja-JP", localService: false}], "ja-JP"],
    [[{lang: "ja-JP"}, localVoice("en-US"), localVoice("zh-CN")], "ja-JP"],
    [[localVoice("ja-JP"), localVoice("en-US"), {lang: "zh-CN", localService: false}], "zh-CN"],
  ]) {
    const ui = studio(voices);
    ui.inputJa.set("今日のミーティングで確認する。");
    ui.btnSpeak.click();
    assert.equal(ui.spoken.length, 0);
    assert.match(ui.copyStatus.textContent, /local voice/i);
    assert.ok(ui.copyStatus.textContent.includes(missing));
  }
});

test("literal-on gives kanji Mandarin readings but leaves kana in Japanese", () => {
  const ui = studio();
  ui.optMixed.value = "literal-on";
  ui.inputJa.set("職場の朝ご飯");
  assert.match(ui.spokenOutput.textContent, /zhí chǎng の zhāo ご fàn/);
  assert.match(ui.ssmlOutput.textContent, /zh-CN">职场<.*zh-CN">朝<.*ja-JP">ご<.*zh-CN">饭</);
  ui.optMixed.value = "keep-ja";
  ui.inputJa.set("職場の朝ご飯");
  assert.match(ui.spokenOutput.textContent, /しょくばのあさごはん/);
});

test("only complete literal-on annotations bypass the kun reading warning", () => {
  const ui = studio();
  ui.lintInput.set("手(shǒu)顺(shùn)と手[shǒu]順[shùn]と朝[zhāo]ご饭[fàn]です。");
  assert.match(ui.lintScoreBox.innerHTML, /^PASS/);
  ui.lintInput.set("手(shǒu)顺(shùn)と手(shǒu)と手[shǒu]顺[shūn]と今日(jīnrì)です。");
  assert.equal(ui.lintIssues.innerHTML.match(/WRONG_JUKUJIKUN_PINYIN/g).length, 3);
  ui.lintInput.set("今朝[zhāo]ご饭[fàn]と相手[shǒu]順[shùn]です。");
  assert.equal(ui.lintIssues.innerHTML.match(/WRONG_JUKUJIKUN_PINYIN/g).length, 2);
});

test("native verbs, nouns, suffixes and adjacent Japanese expressions keep their readings", () => {
  const ui = studio();
  for (const [input, reading] of [
    ["話します。", "はなします。"], ["話した", "はなした"], ["話して", "はなして"],
    ["その話しか知らない。", "そのはなししか知らない。"],
    ["その訳さえ分からない。", "そのわけさえ分からない。"],
    ["その訳しか知らない。", "そのわけしか知らない。"],
    ["話しかけた。", "はなしかけた。"],
    ["話をした", "はなしをした"], ["中に入る", "なかに入る"], ["見直そう", "見直そう"],
    ["目を通してください。", "めをとおしてください。"],
    ["ドキドキワクワクする。", "ドキドキワクワクする。"], ["マジダメだ。", "マジダメだ。"],
  ]) {
    ui.inputJa.set(input);
    assert.ok(ui.spokenOutput.textContent.endsWith("\n" + reading), input);
    assert.ok(ui.ssmlOutput.textContent.includes('ja-JP">' + reading + '</lang>'), input);
  }
  ui.inputJa.set("開発中のアプリです。");
  assert.match(ui.spokenOutput.textContent, /kāifāzhōng の app/);
  assert.match(ui.ssmlOutput.textContent, /zh-CN">开发中</);
  ui.inputJa.set("通じる");
  assert.match(ui.ssmlOutput.textContent, /zh-CN">通<.*ja-JP">じる</);
});

test("annotated 訳す is a verb, while 訳がある uses the Japanese noun", () => {
  const ui = studio();
  for (const text of ["译[yì]す。", "訳[yì]す。", "この文を訳(yì)す。", "译(yì)す。"]) {
    ui.lintInput.set(text);
    assert.match(ui.lintScoreBox.innerHTML, /^PASS/, text);
  }
  for (const text of ["訳[yì]がある。", "訳[yī]す。", "訳[yì]しか知らない。", "その訳(yì)さえ分からない。"]) {
    ui.lintInput.set(text);
    assert.match(ui.lintIssues.innerHTML, /WRONG_JUKUJIKUN_PINYIN/);
  }
});
