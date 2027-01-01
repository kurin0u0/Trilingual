// Exercise the offline page's public controls without a browser or any npm packages.
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const { test } = require("node:test");
const vm = require("node:vm");

const readStudio = file => readFileSync(join(__dirname, "../studio", file), "utf8");
const html = readStudio("index.html");
const bundle = readStudio("lexicon_bundle.js");
const voiceScript = readStudio("voices.js");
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
  const copied = [];
  const timers = new Set();
  const highlights = new Set();
  const token = id => ({ classList: {
    add: () => highlights.add(id), remove: () => highlights.delete(id),
  } });
  const context = vm.createContext({
    document: {
      getElementById: id => elements[id],
      querySelectorAll: sel => sel === ".speaking" ? [...highlights].map(token) : [],
      querySelector(sel) {
        const match = sel.match(/data-idx="([0-9-]+)"/);
        return match ? token(match[1]) : null;
      },
    },
    window: { speechSynthesis: {
      getVoices: () => voices,
      speak: u => spoken.push(u),
      cancel() {},
      addEventListener(name, handler) { this[name] = handler; },
    } },
    SpeechSynthesisUtterance: class { constructor(text) { this.text = text; } },
    navigator: { clipboard: { writeText: async text => { copied.push(text); } } },
    setTimeout(fn) { timers.add(fn); return fn; },
    clearTimeout(fn) { timers.delete(fn); },
  });
  vm.runInContext(bundle, context);
  vm.runInContext(voiceScript, context);
  vm.runInContext(script, context);
  return { ...elements, spoken, copied, timers, highlights, system: context.window.speechSynthesis };
}

test("read the calendar date and the all-day expression differently", () => {
  const ui = studio();
  ui.inputJa.set("四月一日は一日中です。");
  assert.match(ui.spokenOutput.textContent, /sìyuè ついたちは yīrìzhōng です。$/);
  assert.match(ui.ssmlOutput.textContent, /zh-CN">一日中<\/lang>/);
  ui.inputJa.set("四月一日中に確認します。");
  assert.match(ui.spokenOutput.textContent, /sìyuè ついたち zhōng に quèrèn します。$/);
  assert.match(ui.ssmlOutput.textContent, /ja-JP">ついたち<\/lang>/);
  ui.inputJa.set("四月一日中止");
  assert.match(ui.spokenOutput.textContent, /sìyuè ついたち zhōngzhǐ$/);
  ui.inputJa.set("一日中雨でした。");
  assert.match(ui.spokenOutput.textContent, /yīrìzhōng あめでした。$/);
});

test("lint and conversion agree on complete compounds, unknown words and Japanese endings", () => {
  const ui = studio();
  ui.inputJa.set("今日のコードレビューでググってみた。");
  assert.match(ui.richOutput.innerHTML, />code<.*>review<.*>google<.*>ってみた</);
  ui.lintInput.set("今日のコードレビューで確認する。");
  assert.match(ui.lintScoreBox.innerHTML, /^FAIL/);
  assert.match(ui.lintIssues.innerHTML, /LEAKED_KATAKANA_LOANWORD.*コードレビュー.*code review/);
  for (const sample of ["ドキドキした。", "モフモフだ。", "バスケットボールを見る。", "寝る。", "見た。", "見て。", "寒くてフルフル震えた。",
                        "報告書こ！", "报告[bàogào]書こ！", "書こ", "外そ！", "表そ？"]) {
    ui.lintInput.set(sample);
    assert.match(ui.lintScoreBox.innerHTML, /^PASS/, sample);
  }
  ui.inputJa.set("寒くてフルフル震えた。");
  assert.match(ui.spokenOutput.textContent, /フルフル/);
  for (const sample of ["今天讨论了 project。", "报告こ！", "報告書。", "こ！", "そ？"]) {
    ui.lintInput.set(sample);
    assert.match(ui.lintIssues.innerHTML, /MISSING_JA_BACKBONE/);
  }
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
    assert.match(ui.speechStatus.textContent, /local voice/i);
    assert.ok(ui.speechStatus.textContent.includes(missing));
  }
});

test("the meal prefix stays Japanese between two Mandarin readings", () => {
  const ui = studio();
  ui.inputJa.set("朝食、昼食、夕食、夜食、朝飯、昼飯、晩飯");
  assert.match(ui.spokenOutput.textContent, /zhāoshí、zhòushí、ゆう shí、yèshí、あさめし、ひるめし、wǎn めし$/);
  ui.inputJa.set("ご飯、朝ご飯、昼ご飯、晩ご飯");
  assert.match(ui.spokenOutput.textContent, /ご fàn、あさご fàn、ひるご fàn、wǎn ご fàn$/);
  ui.inputJa.set("晩ご飯");
  assert.match(ui.ssmlOutput.textContent, /zh-CN">晚<.*ja-JP">ご<.*zh-CN">饭</);
  ui.optMixed.value = "keep-ja";
  ui.inputJa.set("晩ご飯");
  assert.match(ui.spokenOutput.textContent, /ばんごはん$/);
});

test("native 食 verb inflections take precedence over meal nouns", () => {
  const ui = studio();
  ui.optRuby.checked = true;
  for (const phrase of ["朝食べた", "昼食べよう", "夜食べないで", "夕食う", "朝食いたい",
                        "昼食った", "夜食ってから", "昼食わない", "夜食える", "昼食おう",
                        "夜食らう", "夜食らった", "夜食らわない", "昼食っといて", "夜食らっちゃった", "昼食らって", "夜食らえば",
                        "朝食む", "昼食んで", "夜食まない", "朝食みながら"]) {
    ui.inputJa.set(phrase);
    assert.ok(ui.spokenOutput.textContent.endsWith(phrase));
    assert.doesNotMatch(ui.richOutput.innerHTML, /<ruby/);
    assert.doesNotMatch(ui.ssmlOutput.textContent, /zh-CN/);
  }
  ui.inputJa.set("夜食らったパンチが痛い。");
  assert.doesNotMatch(ui.ssmlOutput.textContent, /zh-CN/);
  ui.lintInput.set("夜食らった punch があまりにも痛かったから、もういやだよ。");
  assert.match(ui.lintIssues.innerHTML, /LOW_TRILINGUAL_DENSITY/);
  ui.inputJa.set("夜食らしい。昼食まで");
  assert.match(ui.spokenOutput.textContent, /yèshí らしい。zhòushí まで$/);
  ui.inputJa.set("パンは朝食べる。朝食べたパン");
  assert.match(ui.spokenOutput.textContent, /bread は朝食べる。朝食べた bread$/);
  ui.lintInput.set("朝食べた bread はとってもおいしかったから、また食べたいです。");
  assert.match(ui.lintIssues.innerHTML, /LOW_TRILINGUAL_DENSITY/);
  ui.lintInput.set("昼食を食べるなら、おいしい bread をまた食べたいです。");
  assert.doesNotMatch(ui.lintIssues.innerHTML, /LOW_TRILINGUAL_DENSITY/);
  ui.inputJa.set("朝食おいしいね！昼食いかがですか？夜食って何？");
  assert.match(ui.spokenOutput.textContent, /zhāoshí おいしいね！zhòushí いかがですか？yèshí って/);
  ui.inputJa.set("朝食を食べる。昼食を食べる。");
  assert.match(ui.spokenOutput.textContent, /zhāoshí を食べる。zhòushí を食べる。$/);
  assert.match(ui.richOutput.innerHTML, /昼食<rt>zhòushí</);
});

test("invitations and reminders preserve the language of each reading", () => {
  const ui = studio();
  ui.optRuby.checked = true;
  ui.inputJa.set("カジュアルな服でいいよ！");
  assert.match(ui.spokenOutput.textContent, /casual な fú でいいよ！$/);
  assert.match(ui.richOutput.innerHTML, /服<rt>fú</);
  assert.match(ui.ssmlOutput.textContent, /en-US">casual<.*ja-JP">な<.*zh-CN">服<.*ja-JP">でいいよ！</);
  ui.inputJa.set("服部さんの服");
  assert.match(ui.ssmlOutput.textContent, /ja-JP">はっとりさんの<.*zh-CN">服</);
  ui.lintInput.set("午後[wǔhòu]3時[sānshí]に受け取り人[rén]と受取り人(rén)を確認してね。");
  assert.doesNotMatch(ui.lintIssues.innerHTML, /WRONG_JUKUJIKUN_PINYIN/);
  ui.lintInput.set("受け取り人[rén]と人[rén]と受取り人(rěn)と受け取り、人[rén]です。");
  assert.equal(ui.lintIssues.innerHTML.match(/WRONG_JUKUJIKUN_PINYIN/g).length, 3);
  ui.inputJa.set("審査が終わったら");
  assert.match(ui.spokenOutput.textContent, /shěnchá が終わったら$/);
  ui.inputJa.set("土曜日に");
  assert.match(ui.ssmlOutput.textContent, /zh-CN">土曜<.*ja-JP">びに</);
  for (const recipient of ["受取人", "受け取り人", "受取り人"]) {
    ui.inputJa.set(recipient + "を確認してね。");
    assert.match(ui.spokenOutput.textContent, /うけとり rén を quèrèn してね。$/);
    assert.match(ui.ssmlOutput.textContent, /ja-JP">うけとり<.*zh-CN">人<.*ja-JP">を<.*zh-CN">确认</);
  }
});

test("recipient readings stop before native words starting with 人", () => {
  const ui = studio();
  ui.optRuby.checked = true;
  for (const stem of ["受け取り", "受取り", "受取"]) {
    for (const [word, reading] of [["人混み", "ひとごみ"], ["人ごみ", "ひとごみ"],
                                   ["人づて", "ひとづて"], ["人しれず", "ひとしれず"],
                                   ["人差し指", "ひとさしゆび"], ["人通り", "ひとどおり"]]) {
      ui.inputJa.set(stem + word);
      assert.ok(ui.ssmlOutput.textContent.includes('ja-JP">うけとり' + reading + '<'));
      assert.doesNotMatch(ui.richOutput.innerHTML, /<rt>rén/);
      ui.lintInput.set(stem + "人[rén]" + word.slice(1) + "です。");
      assert.match(ui.lintIssues.innerHTML, /WRONG_JUKUJIKUN_PINYIN/);
    }
    for (const word of ["人知れず", "人づかい", "人まね", "人となりを知った。", "人でなしと呼ばれた。"]) {
      ui.inputJa.set(stem + word);
      assert.doesNotMatch(ui.ssmlOutput.textContent, /zh-CN/);
    }
    ui.inputJa.set(stem + "人用");
    assert.match(ui.spokenOutput.textContent, /うけとり rén yòng/);
  }
});

test("recipient annotations require the recipient at the original position", () => {
  const ui = studio();
  ui.optRuby.checked = true;
  for (const [stem, literal] of [["受取", "受取[shòuqǔ]"], ["受取り", "受[shòu]取[qǔ]り"],
                                  ["受け取り", "受[shòu]け取[qǔ]り"]]) {
    for (const tail of ["宛てに送る。", "払いです。", "向けの案内です。", "さんです。", "となります。", "となりたい。", "でなければ",
                        "これでいい？", "こちらで合っていますか？", "って誰？", "すらいない。", "あてです。", "です。"]) {
      ui.inputJa.set(stem + "人" + tail);
      assert.match(ui.spokenOutput.textContent, /うけとり rén /);
      assert.match(ui.ssmlOutput.textContent, /zh-CN">人</);
      for (const prefix of [stem, literal]) {
        ui.lintInput.set(prefix + "人[rén]" + tail);
        assert.match(ui.lintScoreBox.innerHTML, /^PASS/);
      }
    }
    for (const tail of ["混みです。", "知れず。", "差し指です。", "づてに聞く。", "となりを知った。", "でなしと呼ばれた。"]) {
      const bad = "荷物を" + literal + "人[rén]" + tail;
      for (const line of [bad, bad.replaceAll("[", "(").replaceAll("]", ")")]) {
        ui.lintInput.set(line);
        assert.match(ui.lintIssues.innerHTML, /WRONG_JUKUJIKUN_PINYIN/);
      }
    }
  }
});

test("unknown 人 compounds with okurigana stay separate from recipient suffixes", () => {
  const ui = studio();
  for (const stem of ["受け取り", "受取り", "受取"]) {
    for (const word of ["人任せにした。", "人並みに暮らしたい。", "人嫌い", "人使いが荒い", "人捜しに出た。"]) {
      ui.inputJa.set(stem + word);
      assert.doesNotMatch(ui.ssmlOutput.textContent, /zh-CN/);
      ui.lintInput.set(stem + "人[rén]" + word.slice(1));
      assert.match(ui.lintIssues.innerHTML, /WRONG_JUKUJIKUN_PINYIN/);
    }
    for (const tail of ["宛て", "払い", "向け", "控え", "扱い", "持ち", "渡し", "選び", "ご本人",
                        "を確認する", "書いてね", "決めてね", "教えてね", "選んでね", "間違えた"]) {
      ui.inputJa.set(stem + "人" + tail);
      assert.match(ui.spokenOutput.textContent, /うけとり rén /);
      ui.lintInput.set(stem + "人[rén]" + tail);
      assert.doesNotMatch(ui.lintIssues.innerHTML, /WRONG_JUKUJIKUN_PINYIN/);
    }
  }
});

test("helping a recipient keeps たすけ distinct from the noun ひとだすけ", () => {
  const ui = studio();
  ui.optRuby.checked = true;
  for (const stem of ["受取", "受取り", "受け取り"]) {
    for (const tail of ["てあげて。", "られますか？", "出して。", "だして。", "起こす。", "合った。",
                         "るよ。", "なかった。", "にくい。", "といてね。", "よう！"]) {
      for (const particle of ["", "を"]) {
        ui.inputJa.set(stem + "人" + particle + "助け" + tail);
        assert.ok(ui.spokenOutput.textContent.endsWith("うけとり rén " + particle + "たすけ" + tail));
        assert.match(ui.richOutput.innerHTML, /人<rt>rén</);
        assert.ok(ui.ssmlOutput.textContent.includes('zh-CN">人</lang><lang xml:lang="ja-JP">' + particle + "たすけ" + tail));
        ui.lintInput.set(stem + "人[rén]" + particle + "助け" + tail);
        assert.match(ui.lintScoreBox.innerHTML, /^PASS/);
        ui.lintInput.set(stem + "人[rěn]" + particle + "助け" + tail);
        assert.match(ui.lintScoreBox.innerHTML, /^FAIL/);
      }
    }
    for (const tail of ["助けをした。", "助けになった。", "助けしてる。", "だすけのつもり。", "まねしてるよ。", "騒がせな話。"]) {
      ui.inputJa.set(stem + "人" + tail);
      assert.match(ui.spokenOutput.textContent, /うけとりひと/);
      ui.lintInput.set(stem + "人[rén]" + tail);
      assert.match(ui.lintScoreBox.innerHTML, /^FAIL/);
    }
    for (const tail of ["探し出して。", "さがしだして。", "助けに来て。", "助けねば。", "まねてみた。", "騒がせないで。", "さわがせた。", "まかせてね。", "たすけてね。"]) {
      ui.inputJa.set(stem + "人" + tail);
      assert.match(ui.spokenOutput.textContent, /うけとり rén /);
    }
  }
  ui.inputJa.set("荷物を受け取り人助けをした。");
  assert.match(ui.spokenOutput.textContent, /うけとりひとだすけをした。$/);
});

test("plain 人 before 助けて and voiced 人助け have distinct readings", () => {
  const ui = studio();
  ui.optRuby.checked = true;
  for (const prefix of ["この", "その", "あの", "困っている"]) {
    for (const particle of ["", "を"]) {
      for (const ending of ["てください！", "てあげて。", "たい。", "られませんか？", "に来たよ。", "出して！", "出そう。"]) {
        const line = prefix + "人" + particle + "助け" + ending;
        const spoken = prefix + "ひと" + particle + "たすけ" + ending;
        ui.inputJa.set(line);
        assert.ok(ui.spokenOutput.textContent.endsWith(spoken), line);
        assert.ok(ui.ssmlOutput.textContent.includes('ja-JP">' + spoken + '</lang>'));
        assert.doesNotMatch(ui.richOutput.innerHTML, /<rt>/);
        ui.lintInput.set(line.replace("人", "人[rén]"));
        assert.match(ui.lintScoreBox.innerHTML, /^FAIL/);
      }
    }
  }
  for (const tail of ["をした。", "になった。", "です。", "してる。", "ってなに？"]) {
    ui.inputJa.set("人助け" + tail);
    assert.ok(ui.spokenOutput.textContent.endsWith("ひとだすけ" + tail));
  }
  for (const tail of ["だそうです。", "だそうだ。", "だそうな。", "だそうなんです。", "だそうで、", "だしまた"]) {
    ui.inputJa.set("彼の趣味は人助け" + tail);
    assert.ok(ui.spokenOutput.textContent.endsWith("ひとだすけ" + tail), tail);
    assert.ok(ui.ssmlOutput.textContent.includes("ひとだすけ" + tail + "</lang>"));
    ui.lintInput.set("受け取り人[rén]助け" + tail);
    assert.match(ui.lintScoreBox.innerHTML, /^FAIL/);
  }
  for (const tail of ["だそうよ。", "だそうね。", "だそうよね。", "だそう。", "だそうですよ。"]) {
    ui.inputJa.set("彼の趣味は人助け" + tail);
    assert.ok(ui.spokenOutput.textContent.endsWith("ひとだすけ" + tail));
    assert.ok(ui.ssmlOutput.textContent.includes("ひとだすけ" + tail + "</lang>"));
  }
  for (const tail of ["出そう。", "だそう！", "だそうか？", "だそうよ。", "だそうね。", "だそうとした。", "だそっか？", "だしました。"]) {
    ui.inputJa.set("この人助け" + tail);
    assert.ok(ui.spokenOutput.textContent.endsWith("このひとたすけ" + tail), tail);
    ui.lintInput.set("受け取り人[rén]助け" + tail);
    assert.match(ui.lintScoreBox.innerHTML, /^PASS/);
  }
  ui.inputJa.set("この人助けて。受取人助けて。人助けをした。");
  assert.match(ui.spokenOutput.textContent, /このひとたすけて。うけとり rén たすけて。ひとだすけをした。$/);
});

test("an invitation to help a described person can omit を", () => {
  const ui = studio();
  for (const prefix of ["あそこにいる", "目の前の", "泣きそうな", "おぼれかけた", "助けを求める", "倒れていた",
                        "水に落ちた", "困った", "声を上げて叫ぶ", "向こうの", "泳げない", "まずは目の前の"]) {
    for (const tail of ["だそう。", "だそうよ。", "だそうね。"]) {
      ui.inputJa.set(prefix + "人を助け" + tail);
      const explicit = ui.spokenOutput.textContent;
      ui.inputJa.set(prefix + "人助け" + tail);
      assert.ok(ui.spokenOutput.textContent.endsWith("ひとたすけ" + tail), prefix);
      assert.equal(ui.spokenOutput.textContent, explicit.replace("ひとをたすけ", "ひとたすけ"));
      assert.ok(ui.ssmlOutput.textContent.includes("ひとたすけ" + tail + "</lang>"));
      ui.lintInput.set(prefix + "人[rén]助け" + tail);
      assert.match(ui.lintScoreBox.innerHTML, /^FAIL/);
    }
  }
  for (const prefix of ["", "彼の趣味は", "それは彼の", "これはただの", "あれは立派な", "彼の趣味はちょっとした", "趣味は小さな"]) {
    ui.inputJa.set(prefix + "人助けだそうよ。");
    assert.ok(ui.spokenOutput.textContent.endsWith("ひとだすけだそうよ。"));
  }
});

test("reported help follows the clause even with long modifiers", () => {
  const ui = studio();
  for (const prefix of ["これはお金をかけずにできる", "これは、道具もお金もかけずに誰でもできる",
                        "それは時間をかけずに、遠くからでも無理なくできる",
                        "彼の趣味は週末に仲間と集まって街で続けている",
                       "これは1,000円から誰でも始められる", "これは以前からやっていて、今でも続けている",
                       "これは毎日遠くからでも仲間と一緒に行える", "これはこれからも無理なく続けられる",
                       "これはスマホがあれば今すぐ始められる", "これは遠くから仲間と続けている", "これは" + "とても".repeat(20) + "小さな"]) {
    ui.inputJa.set(prefix + "人助けだそうよ。");
    assert.ok(ui.spokenOutput.textContent.endsWith("ひとだすけだそうよ。"), prefix);
    assert.ok(ui.ssmlOutput.textContent.includes("ひとだすけだそうよ。</lang>"));
    ui.lintInput.set(prefix + "人[rén]助けだそうよ。");
    assert.match(ui.lintScoreBox.innerHTML, /^FAIL/);
  }
  for (const prefix of ["これは何？", "これは別の話だ。", "これは終わり、", "仕事が終わったら、",
                        "これが終わったら", "それはともかく", "これは後でいいから",
                       "それは無理だよ！", "これは見本\n", "これは「", "彼の趣味は人助けだそうよ。"]) {
    ui.inputJa.set(prefix + "あそこにいる人助けだそうよ。");
    assert.ok(ui.spokenOutput.textContent.endsWith("ひとたすけだそうよ。"), prefix);
    assert.ok(ui.ssmlOutput.textContent.includes("ひとたすけだそうよ。</lang>"));
  }
});

test("a prior topic cannot turn the recipient into a voiced 人助け noun", () => {
  const ui = studio();
  ui.optRuby.checked = true;
  for (const prefix of ["これが終わればまずは", "これは後回しにして、まずは", "これが済めば", "それはさておき、",
                       "これは終わったので", "これは片付いたから", "これは終わったんだから", "それが済んだら"]) {
    for (const stem of ["受取", "受取り", "受け取り"]) {
      for (const particle of ["", "を"]) {
        const line = prefix + stem + "人" + particle + "助けだそうよ。";
        ui.inputJa.set(line);
        assert.ok(ui.spokenOutput.textContent.endsWith("うけとり rén " + particle + "たすけだそうよ。"), line);
        assert.ok(ui.richOutput.innerHTML.includes("人<rt>rén</rt>"));
        assert.ok(ui.ssmlOutput.textContent.includes('zh-CN">人</lang><lang xml:lang="ja-JP">' + particle + "たすけだそうよ。</lang>"));
        ui.lintInput.set(line.replace("人", "人[rén]"));
        assert.match(ui.lintScoreBox.innerHTML, /^PASS/);
        ui.lintInput.set(line.replace("人", "人[rěn]"));
        assert.match(ui.lintScoreBox.innerHTML, /^FAIL/);
      }
    }
    for (const person of ["この人", "目の前の人", "あそこにいる人", "助けを求める人"]) {
      ui.inputJa.set(prefix + person + "助けだそうよ。");
      assert.ok(ui.spokenOutput.textContent.endsWith("ひとたすけだそうよ。"), prefix + person);
    }
  }
});

test("ならでは keeps the topic while a real conditional ends it", () => {
  const ui = studio();
  for (const prefix of ["これは彼ならではの", "これは彼ならではの発想で続けている",
                        "それは学生ならではの方法で行う", "彼ならではの"]) {
    for (const tail of ["だそうよ。", "だそうね。"]) {
      ui.inputJa.set(prefix + "人助け" + tail);
      assert.ok(ui.spokenOutput.textContent.endsWith("ひとだすけ" + tail), prefix);
      assert.ok(ui.ssmlOutput.textContent.includes("ひとだすけ" + tail + "</lang>"));
    }
  }
  for (const prefix of ["これが最後の機会なら", "これが最後の機会ならば", "これは彼ならではの仕事だけど"]) {
    ui.inputJa.set(prefix + "助けを求める人助けだそうよ。");
    assert.ok(ui.spokenOutput.textContent.endsWith("ひとたすけだそうよ。"), prefix);
    assert.ok(ui.ssmlOutput.textContent.includes("ひとたすけだそうよ。</lang>"));
  }
});

test("particle とか after a noun and contracted ておく have different readings", () => {
  const ui = studio();
  ui.optRuby.checked = true;
  ui.inputJa.set("彼の趣味は人助けとかなんだって。");
  assert.ok(ui.spokenOutput.textContent.endsWith("ひとだすけとかなんだって。"));
  ui.inputJa.set("人助けとかなら私にもできる。");
  assert.match(ui.spokenOutput.textContent, /ひとだすけとかなら/);
  for (const ending of ["とか。", "とかね。", "とかなら", "とかなあ。", "とかなんですか？", "とかせずに",
                        "とこの仕事", "とくらべる", "とこういう活動", "とこういった話", "といたわり", "とけんか"]) {
    ui.inputJa.set("人助け" + ending);
    assert.match(ui.spokenOutput.textContent, /ひとだすけ/);
    assert.match(ui.ssmlOutput.textContent, /ja-JP">ひとだすけ/);
    for (const word of ["人助け", "人探し"]) {
      ui.inputJa.set("受け取り" + word + ending);
      assert.doesNotMatch(ui.richOutput.innerHTML, /人<rt>rén/);
    }
  }
  ui.inputJa.set("人助けとかな。");
  assert.ok(ui.spokenOutput.textContent.endsWith("ひとだすけとかな。"));
  ui.inputJa.set("人助けとかねぇ。");
  assert.ok(ui.spokenOutput.textContent.endsWith("ひとだすけとかねぇ。"));
  ui.inputJa.set("この人助けとかねえ。");
  assert.ok(ui.spokenOutput.textContent.endsWith("このひとたすけとかねえ。"));
  for (const ending of ["とかなきゃ。", "とかないと。", "とかなくて", "とかなければ", "とかねば", "とかな！", "とけそう？", "とくには",
                        "とかんと。", "とかなあかん。", "とかねえと。", "ときたい。", "ときます。", "といた。", "といてね。", "とくよ。", "とけば", "とこう。", "とこっか？"]) {
    ui.inputJa.set("この人助け" + ending);
    assert.ok(ui.spokenOutput.textContent.endsWith("このひとたすけ" + ending), ending);
    ui.inputJa.set("受取人助け" + ending);
    assert.ok(ui.spokenOutput.textContent.endsWith("うけとり rén たすけ" + ending), ending);
    assert.ok(ui.ssmlOutput.textContent.includes('ja-JP">たすけ' + ending + "</lang>"));
    ui.lintInput.set("受取人[rén]助け" + ending);
    assert.match(ui.lintScoreBox.innerHTML, /^PASS/);
    ui.inputJa.set("受取人探し" + ending);
    assert.match(ui.richOutput.innerHTML, /人<rt>rén/);
  }
});

test("noun particle に and verbal purpose or difficulty have different readings", () => {
  const ui = studio();
  ui.optRuby.checked = true;
  for (const line of ["趣味の人助けに来た。", "彼の人助けに行こう。", "いつもの人助けにきた。", "人助けにくわしい。",
                      "人助けにくたびれた。", "人助けにいくら使った？", "人助けにきたいしている。"]) {
    ui.inputJa.set(line);
    assert.match(ui.spokenOutput.textContent, /ひとだすけ/, line);
    assert.match(ui.ssmlOutput.textContent, /ひとだすけ/, line);
  }
  for (const tail of ["に行く。", "に来た。", "に来ちゃった。", "にきた。", "にきたい。", "にいこう。",
                    "にくい。", "にくければ", "にくそう。", "にくかった。"]) {
    ui.inputJa.set("困っている人助け" + tail);
    assert.ok(ui.spokenOutput.textContent.endsWith("ひとたすけ" + tail), tail);
    for (const stem of ["受取", "受取り", "受け取り"]) {
      ui.inputJa.set(stem + "人助け" + tail);
      assert.ok(ui.spokenOutput.textContent.endsWith("うけとり rén たすけ" + tail), tail);
      assert.ok(ui.ssmlOutput.textContent.includes('ja-JP">たすけ' + tail + "</lang>"));
      ui.lintInput.set(stem + "人[rén]助け" + tail);
      assert.match(ui.lintScoreBox.innerHTML, /^PASS/);
      ui.inputJa.set(stem + "人探し" + tail);
      assert.match(ui.richOutput.innerHTML, /人<rt>rén/);
    }
  }
  ui.lintInput.set("受け取り人[rén]助けにくわしい。");
  assert.doesNotMatch(ui.lintScoreBox.innerHTML, /^PASS/);
});

test("kana motion verbs keep the recipient before another word", () => {
  const ui = studio();
  ui.optRuby.checked = true;
  for (const tail of ["にいくつもりです。", "にいくべきだ。", "にくるはずです。", "にくるまで待って。",
                      "にくるまい。", "にくるまいし。", "にくるまいと", "にくるまえに。", "にくるつもり？", "にいくしかない。", "にくるしかない。", "にいくらしい。",
                      "に来るの？", "に来んの？", "に行きゃいい。", "にくんの？", "にこんの？", "にこれる？", "にこねえ？"]) {
    for (const recipient of ["受取人", "受取り人", "受け取り人"]) {
      for (const verb of ["助け", "探し", "さがし"]) {
        ui.inputJa.set(recipient + "を" + verb + tail);
        const speech = ui.spokenOutput.textContent.replace(" rén を", " rén ");
        ui.inputJa.set(recipient + verb + tail);
        assert.equal(ui.spokenOutput.textContent, speech);
        assert.ok(ui.ssmlOutput.textContent.includes('ja-JP">' + speech.split(" rén ")[1] + "</lang>"));
        assert.match(ui.richOutput.innerHTML, /人<rt>rén/);
        ui.lintInput.set(recipient + "[rén]" + verb + tail);
        assert.match(ui.lintScoreBox.innerHTML, /^PASS/);
      }
    }
  }
  for (const tail of ["にいくつも", "にいくら使った？", "にくるまを出した。", "にくるしむ。", "にくるしかった。", "にこんなに"]) {
    ui.inputJa.set("人助け" + tail);
    assert.match(ui.spokenOutput.textContent, /^ひとだすけ/m);
  }
});

test("the noun くるまいす keeps 人助け intact after 受け取り", () => {
  const ui = studio();
  ui.optRuby.checked = true;
  for (const tail of ["にくるまいすを使う。", "にくるまいすが必要だ。", "にくるまイスを届けた。"]) {
    ui.inputJa.set("人助け" + tail);
    assert.match(ui.spokenOutput.textContent, /^ひとだすけ/m);
    for (const stem of ["受取", "受取り", "受け取り"]) {
      const line = "荷物を" + stem + "人助け" + tail;
      ui.inputJa.set(line);
      assert.match(ui.spokenOutput.textContent, /うけとりひとだすけ/);
      assert.match(ui.ssmlOutput.textContent, /うけとりひとだすけ/);
      assert.doesNotMatch(ui.richOutput.innerHTML, /人<rt>rén/);
      ui.lintInput.set(line.replace("人", "人[rén]"));
      assert.match(ui.lintIssues.innerHTML, /WRONG_JUKUJIKUN_PINYIN/);
    }
  }
});

test("receiving something and acting on a person can omit the comma", () => {
  const ui = studio();
  ui.optRuby.checked = true;
  for (const stem of ["受け取り", "受取り"]) {
    for (const [object, tail] of [["荷物", "を助けた。"], ["手紙", "の優しさを知った。"],
                                  ["本", "の気持ちを考えた。"], ["地図", "に道を聞いた。"]]) {
      const left = object + "を" + stem;
      ui.inputJa.set(left + "、人" + tail);
      const speech = ui.spokenOutput.textContent.replace("、", "");
      ui.inputJa.set(left + "人" + tail);
      assert.equal(ui.spokenOutput.textContent, speech);
      assert.match(ui.spokenOutput.textContent, /うけとりひと/);
      assert.match(ui.ssmlOutput.textContent, /うけとりひと/);
      ui.lintInput.set(left + "人[rén]" + tail);
      assert.match(ui.lintIssues.innerHTML, /WRONG_JUKUJIKUN_PINYIN/);
    }
  }
  for (const line of ["受け取り人を確認した。", "受け取り人の名前を聞いた。", "荷物を受け取り人に渡した。",
                      "荷物を受け取り人の家に届けた。", "荷物を受け取り人に渡し、手紙を読んだ。"]) {
    ui.inputJa.set(line);
    assert.match(ui.richOutput.innerHTML, /人<rt>rén/);
  }
});

test("a modified object after a map stays inside the second clause", () => {
  const ui = studio();
  ui.optRuby.checked = true;
  for (const stem of ["受け取り", "受取り"]) {
    for (const object of ["駅の場所", "駅までの道", "駅への行き方", "近くの店", "いちばん近い出口",
                          "駅から港までの行き方", "駅に行く方法", "バスの乗り方", "手紙の送り方"]) {
      const line = "地図を" + stem + "人に" + object + "を聞いた。";
      ui.inputJa.set(line.replace("人に", "、人に"));
      const speech = ui.spokenOutput.textContent.replace("、", "");
      ui.inputJa.set(line);
      assert.equal(ui.spokenOutput.textContent, speech, line);
      assert.match(ui.spokenOutput.textContent, /うけとりひとに/);
      assert.match(ui.ssmlOutput.textContent, /うけとりひとに/);
      ui.lintInput.set(line.replace("人", "人[rén]"));
      assert.match(ui.lintIssues.innerHTML, /WRONG_JUKUJIKUN_PINYIN/);
    }
    for (const tail of ["に渡し手紙を送った。", "に渡して領収書をもらった。", "に届けたら連絡をください。",
                        "に送った後で箱を捨てた。", "に渡すことを伝えた。", "の家へ届けて手紙を読んだ。",
                        "に渡した。駅の場所を聞いた。", "に渡してから手紙を読んだ。"]) {
      const line = "荷物を" + stem + "人" + tail;
      ui.inputJa.set(line);
      assert.match(ui.richOutput.innerHTML, /人<rt>rén/, line);
      ui.lintInput.set(line.replace("人", "人[rén]"));
      assert.match(ui.lintScoreBox.innerHTML, /^PASS/, line);
    }
  }
});

test("いくじ and いくばくか after a noun are distinct from いく before じかん", () => {
  const ui = studio();
  for (const tail of ["にいくじが必要だ。", "にいくばくかのお金を使った。", "にいくぶん慣れた。",
                      "にいくども参加した。", "にいくにんもの大人が来た。"]) {
    for (const prefix of ["", "荷物を受け取り"]) {
      ui.inputJa.set(prefix + "人助け" + tail);
      assert.match(ui.spokenOutput.textContent, /ひとだすけ/);
      assert.match(ui.ssmlOutput.textContent, /ひとだすけ/);
      ui.lintInput.set(prefix + "人[rén]助け" + tail);
      assert.match(ui.lintIssues.innerHTML, /WRONG_JUKUJIKUN_PINYIN/);
    }
  }
  for (const tail of ["にいくじかんだ。", "にいくじゅんびをする。", "にいくじゃん。", "にいくつもり。", "にいくどころじゃない。"]) {
    ui.inputJa.set("受取人助け" + tail);
    assert.ok(ui.spokenOutput.textContent.endsWith("うけとり rén たすけ" + tail));
  }
});

test("らしい and みたい follow native nouns without starting a predicate", () => {
  const ui = studio();
  ui.optRuby.checked = true;
  for (const stem of ["受け取り", "受取り", "受取"]) {
    for (const noun of ["人さらい", "人探し", "人さがし", "人違い", "人あしらい", "人任せ", "人でなし"]) {
      for (const ending of ["らしい男から逃げた。", "らしくない。", "みたいな仕事を始めた。", "みたくない。", "っぽい。"]) {
        const line = "荷物を" + stem + noun + ending;
        ui.inputJa.set(line);
        assert.doesNotMatch(ui.richOutput.innerHTML, /人<rt>rén/, line);
        assert.doesNotMatch(ui.ssmlOutput.textContent, /zh-CN">人<\/lang>/);
        ui.lintInput.set(line.replace("人", "人[rén]"));
        assert.match(ui.lintIssues.innerHTML, /WRONG_JUKUJIKUN_PINYIN/, line);
      }
    }
    for (const verb of ["探してね。", "探した。", "探したい。", "違います。", "さがしながら", "探し続ける。",
                        "探しまわる。", "探し当てた。", "探し求めて。", "探しつづけた。"]) {
      ui.inputJa.set(stem + "人" + verb);
      assert.match(ui.richOutput.innerHTML, /人<rt>rén/);
    }
  }
});

test("compound predicates after a recipient can omit を", () => {
  const ui = studio();
  ui.optRuby.checked = true;
  for (const form of ["受取人", "受取り人", "受け取り人"]) {
    for (const stem of ["探し", "さがし"]) {
      for (const tail of ["つかれた。", "あるいたよ。", "あぐねている。", "疲れました。", "歩いた。", "あぐねた。",
                          "まどった。", "わびていた。", "つかれない。", "つかれるよ。", "歩きます。", "あきた。"]) {
        ui.inputJa.set(form + "を" + stem + tail);
        const expected = ui.spokenOutput.textContent.replace(" rén を", " rén ");
        ui.inputJa.set(form + stem + tail);
        assert.equal(ui.spokenOutput.textContent, expected, form + stem + tail);
        assert.match(ui.ssmlOutput.textContent, /zh-CN">人<[/]lang>/);
        ui.lintInput.set(form + "[rén]" + stem + tail);
        assert.match(ui.lintScoreBox.innerHTML, /^PASS/);
      }
      for (const tail of ["みたいだった。", "らしくなった。", "をしている。", "してみた。", "に疲れた。",
                          "にあきた。", "のためだ。", "だってできる。", "するつもり。", "までした。", "ごっこをした。", "ばっかりしてた。"]) {
        ui.inputJa.set("荷物を" + form + stem + tail);
        assert.doesNotMatch(ui.richOutput.innerHTML, /人<rt>rén/);
      }
    }
  }
});

test("an apparent conditional inside the next object is not a delivery", () => {
  const ui = studio();
  ui.optRuby.checked = true;
  for (const stem of ["受け取り", "受取り"]) {
    const left = "荷物を" + stem;
    for (const obj of ["だらしなさ", "だらしないところ", "たらい回し", "いたらなさ", "あたたかさ"]) {
      const line = left + "人の" + obj + "を知った。";
      ui.inputJa.set(line.replace("人の", "、人の"));
      const expected = ui.spokenOutput.textContent.replace("、", "");
      ui.inputJa.set(line);
      assert.equal(ui.spokenOutput.textContent, expected, line);
      assert.match(ui.ssmlOutput.textContent, /うけとりひとの/);
      ui.lintInput.set(line.replace("人", "人[rén]"));
      assert.match(ui.lintIssues.innerHTML, /WRONG_JUKUJIKUN_PINYIN/);
    }
    for (const tail of ["に渡したら電話をください。", "に送ったので伝票を捨てた。", "に届けたあと手紙を読んだ。"]) {
      ui.inputJa.set(left + "人" + tail);
      assert.match(ui.richOutput.innerHTML, /人<rt>rén/);
    }
  }
});

const readingCases = require("./reading_parity.json");

test("productive compounds keep the last reading in the same voice", () => {
  const ui = studio();
  ui.optRuby.checked = true;
  for (const [source, simple, py] of readingCases.compounds) {
    for (const word of [source, simple]) {
      ui.inputJa.set(word + "です。");
      assert.ok(ui.spokenOutput.textContent.endsWith(py + " です。"), word);
      assert.ok(ui.richOutput.innerHTML.includes(simple + "<rt>" + py + "</rt>"), word);
      assert.ok(ui.ssmlOutput.textContent.includes('zh-CN">' + simple + '</lang>'), word);
      ui.lintInput.set(word + "[" + py + "]です。");
      assert.match(ui.lintScoreBox.innerHTML, /^PASS/, word);
      assert.doesNotMatch(ui.lintIssues.innerHTML, /SHINJITAI_UNANNOTATED_KANGO/, word);
    }
  }
  for (const tail of readingCases.rikimu) {
    ui.inputJa.set("審査力" + tail);
    assert.match(ui.richOutput.innerHTML, /审查<rt>shěnchá<\/rt>/, tail);
    assert.match(ui.richOutput.innerHTML, /力<rt>lì<\/rt>/, tail);
    ui.lintInput.set("審査[shěnchá]力[lì]" + tail);
    assert.match(ui.lintScoreBox.innerHTML, /^PASS/, tail);
    ui.lintInput.set("審査力[shěnchálì]" + tail);
    assert.match(ui.lintIssues.innerHTML, /WRONG_JUKUJIKUN_PINYIN/, tail);
  }
  ui.inputJa.set("力を抜いて。");
  assert.doesNotMatch(ui.richOutput.innerHTML, /力<rt>lì/);
  ui.inputJa.set("審査力を高める。");
  assert.match(ui.richOutput.innerHTML, /审查力<rt>shěnchálì/);
  for (const [line, reading] of readingCases.methods) {
    ui.inputJa.set(line);
    assert.ok(ui.spokenOutput.textContent.includes(reading), line);
    assert.ok(ui.ssmlOutput.textContent.includes(reading), line);
    assert.doesNotMatch(ui.richOutput.innerHTML, /<rt>fāng/, line);
    const index = line.indexOf("方") + 2;
    ui.lintInput.set(line.slice(0, index) + "[fāng]" + line.slice(index));
    assert.match(ui.lintIssues.innerHTML, /WRONG_JUKUJIKUN_PINYIN/, line);
  }
  for (const [word, kana] of readingCases.native) {
    ui.inputJa.set(word);
    assert.ok(ui.spokenOutput.textContent.endsWith(kana), word);
    if (word.includes("見") && word.includes("服")) {
      for (const stem of ["見", "见"]) {
        ui.lintInput.set(word.replace("見", stem + "[jiàn]"));
        assert.match(ui.lintIssues.innerHTML, /WRONG_JUKUJIKUN_PINYIN/, word);
      }
    }
  }
  for (const prefix of ["郵便", "新聞"]) {
    ui.inputJa.set(prefix + "配達人に電話した。");
    assert.ok(ui.richOutput.innerHTML.includes("配达人<rt>pèidárén</rt>"), prefix);
  }
});

test("omitted particles keep nominal and verbal readings distinct", () => {
  const ui = studio();
  ui.optRuby.checked = true;
  for (const [line, native] of readingCases.carve) {
    for (const script of ["simplified", "shinjitai"]) {
      ui.optScript.value = script;
      ui.inputJa.set(line);
      assert.ok(ui.spokenOutput.textContent.includes(native ? "とききざ" : "shíkè"), line);
      assert.equal(ui.ssmlOutput.textContent.includes("とききざ"), native, line);
      if (!native) assert.match(ui.ssmlOutput.textContent, /zh-CN">[^<]*时刻<\/lang>/, line);
      const marked = ui.richOutput.innerHTML.replaceAll("<rt>", "[").replaceAll("</rt>", "]").replace(/<[^>]+>/g, "");
      ui.lintInput.set(marked);
      assert.match(ui.lintScoreBox.innerHTML, /^PASS/, marked);
      if (native) {
        ui.lintInput.set(line);
        assert.doesNotMatch(ui.lintIssues.innerHTML, /'時刻' appears/, line);
      }
      for (const spelling of ["時刻", "时刻"]) {
        ui.lintInput.set(line.replace("時刻", spelling + "[shíkè]"));
        assert.equal(ui.lintScoreBox.innerHTML.startsWith("PASS"), !native, line);
      }
    }
  }
  for (const prefix of ["", "南極", "海洋"]) {
    for (const script of ["simplified", "shinjitai"]) {
      ui.optScript.value = script;
      ui.inputJa.set(prefix + "調査船で働いています。");
      const marked = ui.richOutput.innerHTML.replaceAll("<rt>", "[").replaceAll("</rt>", "]").replace(/<[^>]+>/g, "");
      assert.ok(marked.includes("船[chuán]"), marked);
      assert.ok(ui.ssmlOutput.textContent.includes("调查船"));
      ui.lintInput.set(marked);
      assert.match(ui.lintScoreBox.innerHTML, /^PASS/, marked);
      ui.lintInput.set(marked.replace("船[chuán]", "船[chuǎn]"));
      assert.match(ui.lintIssues.innerHTML, /WRONG_JUKUJIKUN_PINYIN/);
    }
  }
  for (const topic of ["社員旅行", "社員旅行は", "海外旅行", "修学旅行"]) {
    for (const script of ["simplified", "shinjitai"]) {
      ui.optScript.value = script;
      ui.inputJa.set(topic + "船で行く？それとも飛行機で行く？");
      const marked = ui.richOutput.innerHTML.replaceAll("<rt>", "[").replaceAll("</rt>", "]").replace(/<[^>]+>/g, "");
      assert.ok(marked.includes("船で"), marked);
      assert.ok(ui.spokenOutput.textContent.includes("ふねで"));
      assert.ok(ui.ssmlOutput.textContent.includes("ふねで"));
      ui.lintInput.set(marked);
      assert.match(ui.lintScoreBox.innerHTML, /^PASS/, marked);
      ui.lintInput.set(marked.replace("船", "船[chuán]"));
      assert.match(ui.lintIssues.innerHTML, /WRONG_JUKUJIKUN_PINYIN/);
    }
  }
  for (const [noun, particle, verb, alias, py] of readingCases.bare_verbs) {
    for (const part of ["", particle]) {
      for (const script of ["simplified", "shinjitai"]) {
        const line = noun + part + verb;
        ui.optScript.value = script;
        ui.inputJa.set(line);
        const marked = ui.richOutput.innerHTML.replaceAll("<rt>", "[").replaceAll("</rt>", "]").replace(/<[^>]+>/g, "");
        assert.ok(marked.endsWith(part + verb), marked);
        assert.ok(ui.spokenOutput.textContent.includes(part + verb.slice(0, 2)), line);
        assert.ok(ui.ssmlOutput.textContent.includes('ja-JP">' + part + verb.slice(0, 2)), line);
        ui.lintInput.set(marked);
        assert.match(ui.lintScoreBox.innerHTML, /^PASS/, marked);
        for (const stem of [verb[0], alias]) {
          ui.lintInput.set(marked.slice(0, -verb.length) + stem + "[" + py + "]" + verb.slice(1));
          assert.match(ui.lintIssues.innerHTML, /WRONG_JUKUJIKUN_PINYIN/, line);
        }
      }
    }
  }
  ui.optScript.value = "simplified";
  for (const [line, spoken, ruby] of readingCases.boundaries) {
    ui.inputJa.set(line);
    assert.ok(ui.spokenOutput.textContent.includes(spoken), line);
    if (line.startsWith("審査員数")) {
      for (const count of ["審査員数", "审查员数"]) {
        ui.lintInput.set(count + "[shěncháyuánshù]" + line.slice(4));
        assert.equal(ui.lintScoreBox.innerHTML.startsWith("PASS"), spoken.includes("yuánshù"), line);
      }
    }
    if (line.startsWith("審査員長")) {
      for (const title of ["審査員長", "审查员长"]) {
        ui.lintInput.set(title + "[shěncháyuánzhǎng]" + line.slice(4));
        assert.equal(ui.lintScoreBox.innerHTML.startsWith("PASS"), spoken.includes("zhǎng"), line);
      }
    }
    if (ruby) {
      const marked = ui.richOutput.innerHTML.replaceAll("<rt>", "[").replaceAll("</rt>", "]").replace(/<[^>]+>/g, "");
      assert.ok(marked.includes(ruby), line);
      ui.lintInput.set(marked);
      assert.match(ui.lintScoreBox.innerHTML, /^PASS/, line);
    } else {
      const [stem, marked] = line.includes("力") ? ["力", "力[lì]"] : ["量", "量[liàng]"];
      ui.lintInput.set(line.replace(stem, marked));
      assert.match(ui.lintIssues.innerHTML, /WRONG_JUKUJIKUN_PINYIN/, line);
      assert.doesNotMatch(ui.richOutput.innerHTML, /[力量]<rt>/, line);
    }
  }
});

test("distinguish an explicit departure point from a quoted timetable", () => {
  const ui = studio();
  ui.optRuby.checked = true;
  for (const [line, verb] of readingCases.departures) {
    for (const script of ["simplified", "shinjitai"]) {
      ui.optScript.value = script;
      ui.inputJa.set(line);
      const noun = script === "simplified" ? "翌日发" : "翌日発";
      assert.ok(ui.spokenOutput.textContent.includes(verb ? "yìrì たって" : "yìrìfā って"), line);
      const marked = ui.richOutput.innerHTML.replaceAll("<rt>", "[").replaceAll("</rt>", "]").replace(/<[^>]+>/g, "");
      assert.ok(marked.includes(verb ? "翌日[yìrì]発って" : noun + "[yìrìfā]って"), line);
      const prefix = line.includes("結局翌日") ? "结局" : "";
      assert.ok(ui.ssmlOutput.textContent.includes('zh-CN">' + prefix + (verb ? "翌日" : "翌日发") + "</lang>"), line);
      assert.ok(ui.ssmlOutput.textContent.includes('ja-JP">' + (verb ? "たって" : "って")), line);
      ui.lintInput.set(marked);
      assert.match(ui.lintScoreBox.innerHTML, /^PASS/, line);
      if (verb) {
        ui.lintInput.set(marked.replace("翌日[yìrì]発", noun + "[yìrìfā]"));
        assert.match(ui.lintIssues.innerHTML, /WRONG_JUKUJIKUN_PINYIN/, line);
      }
    }
  }
});

test("inflected or independent kana can follow the same kanji", () => {
  const ui = studio();
  ui.optRuby.checked = true;
  for (const [word, spoken, surface, py, tails] of readingCases.phrases) {
    for (const tail of tails) {
      ui.inputJa.set(word + tail);
      assert.ok(ui.spokenOutput.textContent.includes(spoken), word + tail);
      assert.ok(ui.richOutput.innerHTML.includes("<rt>" + py + "</rt>"), word + tail);
      const annotated = {報告書:"报告书[bàogàoshū]", 注文書:"注文书[zhùwénshū]", 翌日発:"翌日发[yìrìfā]"};
      if (annotated[word]) {
        ui.lintInput.set(annotated[word] + tail);
        if (word === surface) assert.match(ui.lintScoreBox.innerHTML, /^PASS/, word + tail);
        else assert.match(ui.lintIssues.innerHTML, /WRONG_JUKUJIKUN_PINYIN/, word + tail);
      }
      if (word === "報告書" && tail.startsWith("いち")) {
        const natural = ui.richOutput.innerHTML.replace(/<rt>.*?<\/rt>/g, "").replace(/<[^>]+>/g, "");
        const verb = surface === "報告";
        assert.ok(natural.startsWith(verb ? "报告書" : "报告书"), word + tail);
        assert.ok(ui.ssmlOutput.textContent.includes(verb ? 'zh-CN">报告</lang>' : 'zh-CN">报告书</lang>'), word + tail);
        assert.ok(ui.ssmlOutput.textContent.includes(verb ? 'ja-JP">かいち' : 'ja-JP">いち'), word + tail);
      }
      ui.lintInput.set(surface + "[" + py + "]" + word.slice(surface.length) + tail);
      assert.match(ui.lintScoreBox.innerHTML, /^PASS/, word + tail);
      if (word !== surface) {
        ui.lintInput.set(word + "[" + py + "]" + tail);
        assert.match(ui.lintIssues.innerHTML, /WRONG_JUKUJIKUN_PINYIN/, word + tail);
      }
    }
  }
});

test("activity or role after receiving preserves native nouns and the contrastive copula", () => {
  const ui = studio();
  for (const line of readingCases.help) {
    ui.inputJa.set(line);
    assert.ok(ui.spokenOutput.textContent.includes("ひとたすけ"), line);
    assert.ok(ui.ssmlOutput.textContent.includes("ひとたすけ"), line);
  }
  for (const line of readingCases.activity) {
    ui.inputJa.set(line);
    assert.ok(ui.spokenOutput.textContent.includes("ひとだすけ"), line);
    assert.ok(ui.ssmlOutput.textContent.includes("ひとだすけ"), line);
    ui.lintInput.set(line.replace("人", "人[rén]"));
    assert.match(ui.lintIssues.innerHTML, /WRONG_JUKUJIKUN_PINYIN/, line);
  }
  for (const stem of ["受取", "受取り", "受け取り"]) {
    for (const [term, simple, reading, tail] of readingCases.number_terms) {
      const line = stem + "人" + term + tail;
      ui.inputJa.set(line);
      assert.ok(ui.spokenOutput.textContent.includes("うけとり rén " + reading), line);
      assert.ok(ui.ssmlOutput.textContent.includes('zh-CN">人' + simple + '</lang>'), line);
      ui.lintInput.set(stem + "人[rén]" + simple + "[" + reading + "]" + tail);
      assert.match(ui.lintScoreBox.innerHTML, /^PASS/, line);
      ui.lintInput.set(stem + "人数[rénshù]" + term.slice(1) + tail);
      assert.match(ui.lintIssues.innerHTML, /WRONG_JUKUJIKUN_PINYIN/, line);
    }
    for (const tail of readingCases.role) {
      const line = stem + "人" + tail;
      ui.inputJa.set(line);
      assert.ok(ui.spokenOutput.textContent.includes("うけとり rén "), line);
      assert.ok(ui.ssmlOutput.textContent.includes('zh-CN">人</lang>'), line);
      ui.lintInput.set(stem + "人[rén]" + tail);
      assert.match(ui.lintScoreBox.innerHTML, /^PASS/, line);
      ui.lintInput.set(stem + "人[rěn]" + tail);
      assert.match(ui.lintIssues.innerHTML, /WRONG_JUKUJIKUN_PINYIN/, line);
    }
    for (const tail of ["でなしと呼ばれた。", "でなしになった。", "でなしに会った。"]) {
      ui.inputJa.set(stem + "人" + tail);
      assert.ok(ui.spokenOutput.textContent.includes("うけとりひとでなし"), stem + tail);
    }
  }
});

test("independent clause after receiving keeps native 人 even without a second object", () => {
  const ui = studio();
  ui.optRuby.checked = true;
  for (const [line, recipient] of readingCases.modified) {
    ui.inputJa.set(line);
    assert.equal(ui.spokenOutput.textContent.includes("うけとり rén "), recipient, line);
    assert.equal(ui.ssmlOutput.textContent.includes("うけとりひと"), !recipient, line);
    // A raw コピー triggers the loanword check. Test the recipient in the rendered line too.
    const marked = ui.richOutput.innerHTML.replaceAll("<rt>", "[").replaceAll("</rt>", "]").replace(/<[^>]+>/g, "");
    assert.equal(marked.includes("人[rén]"), recipient, line);
    ui.lintInput.set(recipient ? marked : marked.replace("人", "人[rén]"));
    assert.equal(ui.lintScoreBox.innerHTML.startsWith("PASS"), recipient, line);
    ui.lintInput.set(line.replace("人", "人[rén]"));
    assert.equal(ui.lintIssues.innerHTML.includes("WRONG_JUKUJIKUN_PINYIN"), !recipient, line);
    if (!ui.lintIssues.innerHTML.includes("LEAKED_KATAKANA_LOANWORD")) {
      assert.equal(ui.lintScoreBox.innerHTML.startsWith("PASS"), recipient, line);
    }
  }
  for (const key of ["independent", "recipient"]) {
    const recipient = key === "recipient";
    for (const stem of ["受け取り", "受取り"]) {
      for (const tail of readingCases[key]) {
        const line = "手紙を" + stem + "人" + tail;
        ui.inputJa.set(line);
        assert.equal(ui.spokenOutput.textContent.includes("うけとり rén "), recipient, line);
        assert.equal(ui.ssmlOutput.textContent.includes('zh-CN">人</lang>'), recipient, line);
        ui.lintInput.set(line.replace("人", "人[rén]"));
        assert.equal(ui.lintScoreBox.innerHTML.startsWith("PASS"), recipient, line);
      }
    }
  }
});

test("delivery terms keep the complete Mandarin suffix and native destinations", () => {
  const ui = studio();
  ui.optRuby.checked = true;
  for (const [term, simple, py] of [["配達", "配达", "pèidá"], ["配送", "配送", "pèisòng"], ["発送", "发送", "fāsòng"],
                                     ["転送", "转送", "zhuǎnsòng"], ["郵送", "邮送", "yóusòng"], ["送付", "送付", "sòngfù"]]) {
    for (const [suffix, zh, reading, tail] of [["料", "料", "liào", "を確認してください。"], ["費", "费", "fèi", "は？"],
                                              ["員", "员", "yuán", "が来た。"], ["中", "中", "zhōng", "です。"],
                                              ["後", "后", "hòu", "に連絡してください。"], ["時", "时", "shí", "に確認します。"]]) {
      for (const word of [term + suffix, simple + zh]) {
        ui.inputJa.set(word + tail);
        assert.ok(ui.spokenOutput.textContent.includes(py + reading + " "), word);
        assert.ok(ui.richOutput.innerHTML.includes(simple + zh + "<rt>" + py + reading), word);
        assert.ok(ui.ssmlOutput.textContent.includes('zh-CN">' + simple + zh + '</lang>'), word);
        ui.lintInput.set(simple + zh + "[" + py + reading + "]" + tail);
        assert.match(ui.lintScoreBox.innerHTML, /^PASS/, word);
        ui.lintInput.set(word + "[" + py + reading + "]です。");
        assert.doesNotMatch(ui.lintIssues.innerHTML, /SHINJITAI_UNANNOTATED_KANGO/, word);
      }
    }
    ui.inputJa.set(term + "費や配送費");
    assert.ok(ui.spokenOutput.textContent.endsWith(py + "fèi や pèisòngfèi"), term);
    ui.inputJa.set(term + "数えて");
    assert.ok(ui.spokenOutput.textContent.endsWith(py + " かぞえて"), term);
    for (const [native, reading] of [["先", "さき"], ["元", "もと"], ["の後", "のあと"], ["の時", "のとき"]]) {
      ui.inputJa.set(term + native + "です。");
      assert.ok(ui.spokenOutput.textContent.endsWith(py + " " + reading + "です。"), term + native);
    }
    for (const next of ["中止", "後半", "時間", "料金", "費用"]) {
      ui.inputJa.set(term + next + "です。");
      assert.ok(ui.richOutput.innerHTML.includes(simple + "<rt>" + py + "</rt>"), term + next);
    }
  }
  ui.inputJa.set("部屋の中、その時");
  assert.match(ui.spokenOutput.textContent, /へやのなか、そのとき/);
});

test("the full noun 時計 after a delivery verb is not a clause link", () => {
  const ui = studio();
  ui.optRuby.checked = true;
  for (const stem of ["受け取り", "受取り"]) {
    for (const verb of ["送る", "渡す", "渡した", "届ける", "転送した", "郵送する"]) {
      const left = "手紙を" + stem;
      for (const noun of ["時計", "腕時計", "時刻表", "時代物", "時間割", "前売り券", "後輩の手紙"]) {
        const line = left + "人に" + verb + noun + "を見た。";
        ui.inputJa.set(line.replace("人に", "、人に"));
        const expected = ui.spokenOutput.textContent.replace("、", "");
        ui.inputJa.set(line);
        assert.equal(ui.spokenOutput.textContent, expected, line);
        assert.match(ui.ssmlOutput.textContent, /うけとりひと/);
        ui.lintInput.set(line.replace("人", "人[rén]"));
        assert.match(ui.lintIssues.innerHTML, /WRONG_JUKUJIKUN_PINYIN/);
      }
      ui.inputJa.set(left + "人に" + verb + "時に伝票を見せた。");
      assert.match(ui.richOutput.innerHTML, /人<rt>rén/);
    }
  }
  ui.inputJa.set("手紙を受け取り人に送る時計を修理した。");
  assert.match(ui.spokenOutput.textContent, /うけとりひとに送るとけいを/);
});

test("a delivery can modify the second object without ending the clause", () => {
  const ui = studio();
  ui.optRuby.checked = true;
  for (const stem of ["受け取り", "受取り"]) {
    const left = "荷物を" + stem;
    for (const marker of ["の", "に"]) {
      for (const verb of ["渡す", "渡した", "送る", "送った", "届けた", "預ける", "郵送した", "わたした", "送ってくれた", "送る予定の"]) {
        const line = left + "人" + marker + verb + "手紙を読んだ。";
        ui.inputJa.set(left + "、人" + marker + verb + "手紙を読んだ。");
        const expected = ui.spokenOutput.textContent.replace("、", "");
        ui.inputJa.set(line);
        assert.equal(ui.spokenOutput.textContent, expected, line);
        assert.match(ui.ssmlOutput.textContent, /うけとりひと/);
        ui.lintInput.set(line.replace("人", "人[rén]"));
        assert.match(ui.lintIssues.innerHTML, /WRONG_JUKUJIKUN_PINYIN/);
      }
    }
    for (const tail of ["に送ったので伝票を捨てた。", "の家へ渡しに行って手紙を読んだ。", "に渡す前に手紙を入れた。",
                        "に送ることを伝えた。", "に発送する前に箱を見た。",
                        "に郵送した直後に電話をした。", "に转送した直后に电话をした。", "の家に届けたら手紙を読んだ。", "に送ってくれたので礼を言った。"]) {
      const line = left + "人" + tail;
      ui.inputJa.set(line);
      assert.match(ui.richOutput.innerHTML, /人<rt>rén/, line);
      ui.lintInput.set(line.replace("人", "人[rén]"));
      assert.match(ui.lintScoreBox.innerHTML, /^PASS/);
    }
  }
  for (const [verb, simplified, reading] of [["配達", "配达", "pèidá"], ["配送", "配送", "pèisòng"], ["送付", "送付", "sòngfù"],
                                            ["郵送", "邮送", "yóusòng"], ["転送", "转送", "zhuǎnsòng"], ["発送", "发送", "fāsòng"]]) {
    ui.inputJa.set("荷物を受け取り人に" + verb + "した翌日に電話をした。");
    assert.ok(ui.spokenOutput.textContent.includes("rén に " + reading + " した yìrì"));
    ui.lintInput.set("荷物を受け取り人[rén]に" + simplified + "[" + reading + "]した翌日[yìrì]に电话をした。");
    assert.match(ui.lintScoreBox.innerHTML, /^PASS/);
  }
});

test("the second verb of 探し歩いちゃった can take a contracted auxiliary", () => {
  const ui = studio();
  for (const form of ["受取人", "受け取り人", "受取り人"]) {
    for (const stem of ["探し", "さがし"]) {
      for (const tail of ["疲れちゃった。", "歩いちゃった。", "つかれちゃうよ。", "あるいちまった。", "あぐねちゃって。",
                          "疲れちまった。", "歩いちゃって。", "歩いてしまった。", "疲れてしまった。", "歩きたかった。",
                          "歩き回った。", "あるきまわった。", "疲れ果てた。", "つかれはてた。", "あるき回っていた。"]) {
        ui.inputJa.set(form + "を" + stem + tail);
        const expected = ui.spokenOutput.textContent.replace(" rén を", " rén ");
        ui.inputJa.set(form + stem + tail);
        assert.equal(ui.spokenOutput.textContent, expected, form + stem + tail);
        assert.match(ui.ssmlOutput.textContent, /zh-CN">人<[/]lang>/);
        ui.lintInput.set(form + "[rén]" + stem + tail);
        assert.match(ui.lintScoreBox.innerHTML, /^PASS/);
        ui.lintInput.set(form + "[rěn]" + stem + tail);
        assert.match(ui.lintIssues.innerHTML, /WRONG_JUKUJIKUN_PINYIN/);
      }
    }
  }
});

test("activity suffixes and copulas preserve the search noun", () => {
  const ui = studio();
  ui.optRuby.checked = true;
  for (const prefix of ["", "荷物を受け取り", "手紙を受取り"]) {
    for (const noun of ["人探し", "人さがし"]) {
      for (const tail of ["中だった。", "中です。", "中に", "中止です。", "済みだった。", "済みでした。",
                          "中じゃなかった。", "ずみだった。", "役だった。", "役じゃなかった。", "役になった。", "好きになった。", "中の話をした。"]) {
        const line = prefix + noun + tail;
        ui.inputJa.set(line);
        assert.match(ui.spokenOutput.textContent, /ひとさがし/, line);
        ui.lintInput.set(line.replace("人", "人[rén]"));
        assert.match(ui.lintIssues.innerHTML, /WRONG_JUKUJIKUN_PINYIN/, line);
      }
      ui.inputJa.set(prefix + noun + "中だった。");
      assert.match(ui.spokenOutput.textContent, /ひとさがし zhōng だった。/);
      assert.match(ui.ssmlOutput.textContent, /zh-CN">中<[/]lang>/);
      ui.lintInput.set(prefix + noun + "中[zhōng]だった。");
      assert.match(ui.lintScoreBox.innerHTML, /^PASS/);
      ui.lintInput.set(prefix + noun + "中[zhòng]だった。");
      assert.match(ui.lintIssues.innerHTML, /WRONG_JUKUJIKUN_PINYIN/);
      ui.inputJa.set(prefix + noun + "中止です。");
      assert.match(ui.richOutput.innerHTML, /中止<rt>zhōngzhǐ/);
    }
  }
  ui.inputJa.set("部屋の中だった。");
  assert.match(ui.spokenOutput.textContent, /へやのなかだった。/);
  ui.lintInput.set("部屋の中[zhōng]だった。");
  assert.match(ui.lintIssues.innerHTML, /WRONG_JUKUJIKUN_PINYIN/);
});

test("an object can contain a delivery noun instead of a delivery predicate", () => {
  const ui = studio();
  ui.optRuby.checked = true;
  for (const stem of ["受け取り", "受取り"]) {
    const left = "荷物を" + stem;
    for (const obj of ["の送り迎えを手伝った。", "の送り先を調べた。", "に送り状を見せた。", "の送り主を探した。",
                       "に送り迎えを頼んだ。", "に渡し船の場所を聞いた。", "に届け出の方法を聞いた。",
                       "に送り仮名を聞いた。", "におくるみをもらった。", "に送り状番号を聞いた。"]) {
      ui.inputJa.set(left + "、人" + obj);
      const expected = ui.spokenOutput.textContent.replace("、", "");
      ui.inputJa.set(left + "人" + obj);
      assert.equal(ui.spokenOutput.textContent, expected, obj);
      assert.match(ui.ssmlOutput.textContent, /うけとりひと/);
      ui.lintInput.set(left + "人[rén]" + obj);
      assert.match(ui.lintIssues.innerHTML, /WRONG_JUKUJIKUN_PINYIN/);
    }
    for (const tail of ["に渡し手紙を送った。", "に送ったので伝票を捨てた。", "の家に送り領収書をもらった。",
                        "にわたしたら伝票を見せた。", "に送ってから連絡をした。", "に送りました。"]) {
      ui.inputJa.set(left + "人" + tail);
      assert.match(ui.richOutput.innerHTML, /人<rt>rén/, tail);
    }
  }
  ui.inputJa.set("送り迎えと伝票");
  assert.match(ui.spokenOutput.textContent, /おくりむかえと chuánpiào/);
});

test("native methods and formal receipts use distinct whole-word readings", () => {
  const ui = studio();
  ui.optRuby.checked = true;
  for (const [word, reading] of [["行き方", "いきかた"], ["乗り方", "のりかた"], ["送り方", "おくりかた"], ["渡し方", "わたしかた"]]) {
    ui.inputJa.set(word);
    assert.ok(ui.spokenOutput.textContent.endsWith(reading));
    assert.ok(ui.ssmlOutput.textContent.includes('ja-JP">' + reading + '</lang>'));
    assert.doesNotMatch(ui.richOutput.innerHTML, /<rt>/);
  }
  for (const [word, output, reading] of [["領収書", "领收书", "lǐngshōushū"], ["受領書", "受领书", "shòulǐngshū"]]) {
    for (const surface of [word, output]) {
      ui.inputJa.set(surface + "をください。");
      assert.ok(ui.richOutput.innerHTML.includes(output + "<rt>" + reading));
      assert.ok(ui.spokenOutput.textContent.endsWith(reading + " をください。"));
      assert.ok(ui.ssmlOutput.textContent.includes('zh-CN">' + output + '</lang>'));
      ui.lintInput.set(output + "[" + reading + "]をください。");
      assert.match(ui.lintScoreBox.innerHTML, /^PASS/);
    }
    ui.inputJa.set(word + "類");
    assert.match(ui.richOutput.innerHTML, /书类<rt>shūlèi/);
    ui.inputJa.set(word + "いてね。");
    assert.ok(ui.spokenOutput.textContent.endsWith(reading.slice(0, -3) + " かいてね。"));
  }
});

test("ゆくえ is a noun and ゆく can express purpose", () => {
  const ui = studio();
  for (const prefix of ["", "荷物を受け取り"]) {
    const line = prefix + "人助けにゆくえ不明者の情報を使う。";
    ui.inputJa.set(line);
    assert.match(ui.spokenOutput.textContent, /ひとだすけ/);
    assert.match(ui.ssmlOutput.textContent, /ひとだすけ/);
    ui.lintInput.set(line.replace("人", "人[rén]"));
    assert.match(ui.lintIssues.innerHTML, /WRONG_JUKUJIKUN_PINYIN/);
  }
  for (const tail of ["にゆく。", "にゆくつもり？", "にゆくまで", "にゆくよ。"]) {
    ui.inputJa.set("受取人助け" + tail);
    assert.ok(ui.spokenOutput.textContent.endsWith("うけとり rén たすけ" + tail));
  }
});

test("known words and casual verbs after 受取人 do not start native compounds", () => {
  const ui = studio();
  for (const stem of ["受け取り", "受取り", "受取"]) {
    for (const verb of ["確認しといてね。", "変更しといてね。", "書いといてね。", "決めといてね。",
                        "選んどいてね。", "書くの？", "選ぶよ", "決めるよ", "教えといて", "探してね",
                        "変えとこう", "書かなきゃ", "決まった？", "選ぼう", "覚えてる？",
                         "取り消してね", "受け付けたよ"]) {
      ui.inputJa.set(stem + "人" + verb);
      assert.match(ui.spokenOutput.textContent, /うけとり rén /);
      ui.lintInput.set(stem + "人[rén]" + verb);
      assert.doesNotMatch(ui.lintIssues.innerHTML, /WRONG_JUKUJIKUN_PINYIN/);
    }
    ui.inputJa.set(stem + "人確認しといてね。");
    assert.match(ui.spokenOutput.textContent, /うけとり rén quèrèn しといてね。$/);
    assert.match(ui.ssmlOutput.textContent, /ja-JP">うけとり<.*zh-CN">人确认<.*ja-JP">しといてね。</);
    ui.lintInput.set(stem + "人[rén]确认[quèrèn]しといてね。");
    assert.match(ui.lintScoreBox.innerHTML, /^PASS/);
  }
});

test("long kana nouns and unpunctuated clauses after the recipient stay distinct", () => {
  const ui = studio();
  ui.optRuby.checked = true;
  for (const stem of ["受け取り", "受取り", "受取"]) {
    for (const word of ["人あしらいの良い店員", "人さわがせな話", "人づかいの荒い店",
                        "人となりを知る", "人となりがわかる", "人となりこそ", "人でなしと呼ぶ"]) {
      ui.inputJa.set("荷物を" + stem + word);
      assert.doesNotMatch(ui.richOutput.innerHTML, /<rt>rén/);
      ui.lintInput.set("荷物を" + stem + "人[rén]" + word.slice(1));
      assert.match(ui.lintIssues.innerHTML, /WRONG_JUKUJIKUN_PINYIN/);
    }
    ui.inputJa.set(stem + "人あしらい");
    assert.match(ui.spokenOutput.textContent, /うけとりひとあしらい$/);
    ui.inputJa.set(stem + "人さわがせな");
    assert.doesNotMatch(ui.ssmlOutput.textContent, /zh-CN/);
    for (const tail of ["となり配送を待った。", "となり、配送を待った。", "となりメールを待った。", "となり2日が過ぎた。",
                        "となります。", "となりたい。", "おしえてね。", "えらんでね。", "きめといてね。",
                        "かいてください。", "きまってない。", "まちがえないで。",
                        "きめてくださいね。", "おしえるね。", "えらんどくね。", "となりかけた。"]) {
      const prefix = "私は" + stem + "人";
      ui.inputJa.set(prefix + tail);
      assert.match(ui.spokenOutput.textContent, /うけとり rén /);
      assert.match(ui.ssmlOutput.textContent, /zh-CN">人</);
      const annotated = prefix + "[rén]" + tail.replace("メール", " email ");
      ui.lintInput.set(annotated);
      assert.match(ui.lintScoreBox.innerHTML, /^PASS/);
      ui.lintInput.set(annotated.replace("[rén]", "[rěn]"));
      assert.match(ui.lintScoreBox.innerHTML, /^FAIL/);
    }
  }
});

test("recipient before kana predicates and distributive particles keeps its own reading", () => {
  const ui = studio();
  for (const stem of ["受取", "受取り", "受け取り"]) {
    for (const tail of ["きめてもいい？", "えらんでもいい？", "きめていい？", "おしえなさい。", "どうすればいい？",
                        "をきめてもいい？", "さがしてね。", "ちがいます。", "なだけです。", "なんですか？",
                        "さがしにくい。", "さがし直して。", "決め直した。", "まかせやすい。", "となりやすい。",
                        "まかせていい？", "まかせたよ。", "ごとに見る。", "ごとの様式です。", "ごとのようす。",
                        "ごとに分ける。", "ごとの名前です。", "あたりの数です。"]) {
      ui.inputJa.set(stem + "人" + tail);
      assert.match(ui.spokenOutput.textContent, /うけとり rén /);
      assert.match(ui.ssmlOutput.textContent, /ja-JP">うけとり<.*zh-CN">人</);
      ui.lintInput.set(stem + "人[rén]" + tail);
      assert.match(ui.lintScoreBox.innerHTML, /^PASS/);
    }
    for (const [tail, reading] of [["なみの生活を送った。", "なみ"], ["ごとのように話した。", "ごと"],
                                  ["ごとだと思った。", "ごと"], ["ごとみたいに話した。", "ごと"], ["ごとではない。", "ごと"],
                                  ["あたりの良い店員", "あたり"], ["づかいが荒い", "づかい"],
                                  ["みしりの子", "みしり"], ["ちがいでした。", "ちがい"]]) {
      ui.inputJa.set("荷物を" + stem + "人" + tail);
      assert.ok(ui.spokenOutput.textContent.includes("うけとりひと" + reading));
      assert.ok(ui.ssmlOutput.textContent.includes("うけとりひと" + reading));
      ui.lintInput.set("荷物を" + stem + "人[rén]" + tail);
      assert.match(ui.lintIssues.innerHTML, /WRONG_JUKUJIKUN_PINYIN/);
    }
  }
});

test("per recipient and a friendly manner use the same boundary across spellings", () => {
  const ui = studio();
  ui.optRuby.checked = true;
  for (const stem of ["受取", "受取り", "受け取り"]) {
    for (const form of ["あたり", "当たり", "当り"]) {
      ui.inputJa.set(stem + "人" + form + "の金額を確認してね。");
      assert.match(ui.spokenOutput.textContent, /うけとり rén あたりの jīné を quèrèn してね。$/);
      assert.match(ui.richOutput.innerHTML, /人<rt>rén</);
      assert.match(ui.ssmlOutput.textContent, /ja-JP">うけとり<.*zh-CN">人<.*ja-JP">あたりの</);
      const annotated = stem + "人[rén]" + form + "の金额[jīné]を确认[quèrèn]してね。";
      ui.lintInput.set(annotated);
      assert.match(ui.lintScoreBox.innerHTML, /^PASS/);
      ui.lintInput.set(annotated.replace("[rén]", "[rěn]"));
      assert.match(ui.lintScoreBox.innerHTML, /^FAIL/);
      for (const tail of ["の良い人", "がいい人", "の悪さ", "がとてもよかった。"]) {
        const text = "荷物を" + stem + "人" + form + tail;
        ui.inputJa.set(text);
        assert.match(ui.spokenOutput.textContent, /うけとりひとあたり/);
        assert.doesNotMatch(ui.richOutput.innerHTML, /<rt>rén/);
        ui.lintInput.set(text.replace("人", "人[rén]"));
        assert.match(ui.lintIssues.innerHTML, /WRONG_JUKUJIKUN_PINYIN/);
      }
    }
  }
});

test("native adjectives beginning with 人 keep their reading through inflection", () => {
  const ui = studio();
  ui.optRuby.checked = true;
  for (const stem of ["受取", "受取り", "受け取り"]) {
    for (const [word, reading] of [["人なつっこ", "ひとなつっこ"], ["人懐っこ", "ひとなつっこ"],
                                  ["人なつこ", "ひとなつこ"], ["人懐こ", "ひとなつこ"],
                                  ["人恋し", "ひとこいし"], ["人こいし", "ひとこいし"]]) {
      for (const ending of ["い", "く", "かった。", "くない。", "ければ", "さ", "そうだ。", "すぎた。"]) {
        const text = stem + word + ending;
        ui.inputJa.set(text);
        assert.ok(ui.spokenOutput.textContent.endsWith("うけとり" + reading + ending), text);
        assert.doesNotMatch(ui.richOutput.innerHTML, /<rt>rén/);
        assert.doesNotMatch(ui.ssmlOutput.textContent, /zh-CN/);
        ui.lintInput.set(text.replace("人", "人[rén]"));
        assert.match(ui.lintIssues.innerHTML, /WRONG_JUKUJIKUN_PINYIN/);
      }
    }
  }
  ui.inputJa.set("荷物を受け取り人なつっこく笑った。手紙を受け取り人恋しくなった。");
  assert.match(ui.spokenOutput.textContent, /うけとりひとなつっこく.*うけとりひとこいしく/);
});

test("服 takes Mandarin before particles and stays Japanese in 服部", () => {
  const ui = studio();
  for (const tail of ["っていいよね。", "すらない。", "ばかりです。", "しかない。", "くらい"]) {
    ui.inputJa.set("服" + tail);
    assert.ok(ui.spokenOutput.textContent.endsWith("fú " + tail));
    assert.match(ui.ssmlOutput.textContent, /zh-CN">服</);
  }
  ui.inputJa.set("服部です。");
  assert.match(ui.spokenOutput.textContent, /はっとりです。$/);
  ui.inputJa.set("制服部門と洋服部分。衣服、服装、服部門");
  assert.match(ui.spokenOutput.textContent, /zhìfú bùmén と yángfú bùfen。yīfu、fúzhuāng、fú bùmén$/);
  ui.inputJa.set("カジュアルな服ってどう？");
  assert.match(ui.spokenOutput.textContent, /casual な fú ってどう？$/);
  ui.inputJa.set("着て帰ってね。");
  assert.doesNotMatch(ui.ssmlOutput.textContent, /zh-CN/);
});

test("count, deadline and review suffixes respect neighboring words", () => {
  const ui = studio();
  ui.optRuby.checked = true;
  for (const stem of ["受取", "受取り", "受け取り"]) {
    ui.inputJa.set(stem + "人数を確認してね。");
    assert.match(ui.spokenOutput.textContent, /うけとり rénshù を quèrèn してね。$/);
    assert.match(ui.ssmlOutput.textContent, /ja-JP">うけとり<.*zh-CN">人数</);
    ui.lintInput.set(stem + "人[rěn]です。");
    assert.match(ui.lintScoreBox.innerHTML, /^FAIL/);
    assert.match(ui.lintIssues.innerHTML, /rén/);
    assert.doesNotMatch(ui.lintIssues.innerHTML, /ひと/);
    ui.lintInput.set(stem + "人[rén]です。");
    assert.match(ui.lintScoreBox.innerHTML, /^PASS/);
    ui.lintInput.set(stem + "人数[rénshù]です。");
    assert.match(ui.lintScoreBox.innerHTML, /^PASS/);
    ui.lintInput.set(stem + "人[rén]数です。");
    assert.match(ui.lintScoreBox.innerHTML, /^FAIL/);
  }
  for (const day of "月火水木金土日") {
    ui.inputJa.set(day + "曜日中に");
    assert.match(ui.spokenOutput.textContent, /び zhōng に$/);
    assert.match(ui.ssmlOutput.textContent, /ja-JP">び<.*zh-CN">中<.*ja-JP">に</);
    ui.inputJa.set(day + "曜日中止");
    assert.match(ui.tokenRows.innerHTML, />中止</);
  }
  ui.lintInput.set("土曜[tǔyào]日[rì]中[zhōng]に送ってね。");
  assert.match(ui.lintScoreBox.innerHTML, /^PASS/);
  ui.lintInput.set("受取[shòuqǔ]人[rén]数です。");
  assert.match(ui.lintScoreBox.innerHTML, /^FAIL/);
  ui.inputJa.set("審査中、審査後、審査員、審査会");
  assert.match(ui.spokenOutput.textContent, /shěncházhōng、shěncháhòu、shěncháyuán、shěncháhuì$/);
  ui.inputJa.set("审查中、审查后、审查员、审查会");
  assert.match(ui.ssmlOutput.textContent, /zh-CN">审查中、审查后、审查员、审查会</);
  for (const word of ["中止", "後半", "会議"]) {
    ui.inputJa.set("審査" + word);
    assert.ok(ui.tokenRows.innerHTML.includes(">" + word + "<"));
  }
  ui.inputJa.set("審査の中、審査の後");
  assert.match(ui.spokenOutput.textContent, /shěnchá のなか、shěnchá のあと$/);
});

test("counting recipients keeps the verb in Japanese even without を", () => {
  const ui = studio();
  ui.optRuby.checked = true;
  for (const stem of ["受取", "受取り", "受け取り"]) {
    for (const ending of ["えてね。", "え直して。", "えた？", "えられる？", "えらんない。", "えないで。", "えよう。"]) {
      ui.inputJa.set(stem + "人数" + ending);
      assert.ok(ui.spokenOutput.textContent.endsWith("うけとり rén かぞ" + ending));
      assert.match(ui.richOutput.innerHTML, /人<rt>rén</);
      assert.ok(ui.ssmlOutput.textContent.includes('zh-CN">人</lang><lang xml:lang="ja-JP">かぞ' + ending));
      ui.lintInput.set(stem + "人[rén]数" + ending);
      assert.match(ui.lintScoreBox.innerHTML, /^PASS/);
      for (const wrong of ["人数[rénshù]", "人[rén]数[shù]", "人[rěn]数", "人数(rénshù)"]) {
        ui.lintInput.set(stem + wrong + ending);
        assert.match(ui.lintScoreBox.innerHTML, /^FAIL/, wrong);
      }
    }
    for (const tail of ["を確認してね。", "えらんでね。", "が多い。", "って何人？"]) {
      ui.inputJa.set(stem + "人数" + tail);
      assert.match(ui.spokenOutput.textContent, /うけとり rénshù /);
      ui.lintInput.set(stem + "人数[rénshù]" + tail);
      assert.match(ui.lintScoreBox.innerHTML, /^PASS/);
      ui.lintInput.set(stem + "人[rén]数" + tail);
      assert.match(ui.lintScoreBox.innerHTML, /^FAIL/);
    }
    ui.inputJa.set(stem + "人を数えてね。");
    assert.match(ui.spokenOutput.textContent, /うけとり rén をかぞえてね。$/);
  }
  ui.inputJa.set("審査人数えてね。");
  assert.match(ui.spokenOutput.textContent, /shěnchárén かぞえてね。$/);
  ui.inputJa.set("審査員数えた？審査数を確認してね。");
  assert.match(ui.spokenOutput.textContent, /shěncháyuán かぞえた？shěncháshù を quèrèn してね。$/);
  ui.lintInput.set("受取人数[rénshù]を見て、受取人[rén]数えてね。");
  assert.match(ui.lintScoreBox.innerHTML, /^PASS/);
  ui.lintInput.set("受取人数[rénshù]を見て、受取人数[rénshù]えてね。");
  assert.match(ui.lintScoreBox.innerHTML, /^FAIL/);
});

test("review chair title keeps its Mandarin ending unless 長 starts a native adjective", () => {
  const ui = studio();
  ui.optRuby.checked = true;
  for (const noun of ["審査員", "审查员"]) {
    for (const ending of ["く務めてきた。", "い間やった。", "かった。", "ければ", "くない？", "くて", "かろう。", "すぎる。", "過ぎた。"]) {
      for (const particle of ["", "を"]) {
        const line = noun + particle + "長" + ending;
        ui.inputJa.set(line);
        assert.ok(ui.spokenOutput.textContent.includes("shěncháyuán " + particle + "なが"), line);
        assert.match(ui.richOutput.innerHTML, /审查员<rt>shěncháyuán</);
        assert.match(ui.ssmlOutput.textContent, /zh-CN">审查员<.*ja-JP">を?なが/);
        ui.lintInput.set(line);
        assert.doesNotMatch(ui.lintIssues.innerHTML, /<code>審査員長<[/]code>/);
      }
    }
  }
  ui.lintInput.set("審査員[shěncháyuán]長く務めた。");
  assert.match(ui.lintScoreBox.innerHTML, /^PASS/);
  ui.lintInput.set("審査員長[shěncháyuánzhǎng]く務めた。");
  assert.match(ui.lintScoreBox.innerHTML, /^FAIL/);
  ui.lintInput.set("審査員長[shěncháyuánzhǎng]いますか？");
  assert.match(ui.lintScoreBox.innerHTML, /^PASS/);
  ui.inputJa.set("私は審査員長く務めてきた。");
  assert.match(ui.spokenOutput.textContent, /わたしは shěncháyuán ながく務めてきた。$/);
  for (const word of ["審査員長", "审查员长"]) {
    for (const tail of ["です。", "を務めた。", "から", "さん", "さえ", "すら", "くらい", "いますか？", "いる？",
                        "いらっしゃいますか？", "いないよ。", "いつ来る？", "いてくれて", "いまいる？", "いいですか？", "いらないよ。", "くん", "けれど", "ください。"]) {
      ui.inputJa.set(word + tail);
      assert.match(ui.spokenOutput.textContent, /shěncháyuánzhǎng /, tail);
      assert.match(ui.ssmlOutput.textContent, /zh-CN">审查员长</);
      if (word === "審査員長") {
        ui.lintInput.set(word + tail);
        assert.match(ui.lintIssues.innerHTML, /<code>審査員長<[/]code>/);
      }
    }
  }
});

test("chair title stays intact before an honorific or reported words", () => {
  const ui = studio();
  ui.optRuby.checked = true;
  for (const tail of ["いらしたら、教えてください。", "いらしてますか？", "いらっしゃった？", "いわく、",
                      "そう言ってたよ。", "そう思う？", "そういう時は？", "そうおっしゃいました。", "いつもありがとう。",
                     "いちばん先に来た。", "そう言っていました。", "いそがしい？", "くわしいね。",
                     "いってらっしゃい。", "いかなかったの？", "いかがですか？", "いいじゃん。", "いるじゃん。"]) {
    ui.inputJa.set("審査員長" + tail);
    assert.match(ui.spokenOutput.textContent, /shěncháyuánzhǎng /, tail);
    assert.match(ui.richOutput.innerHTML, /审查员长<rt>shěncháyuánzhǎng</);
    assert.match(ui.ssmlOutput.textContent, /zh-CN">审查员长</);
    ui.lintInput.set("審査員長" + tail);
    assert.match(ui.lintIssues.innerHTML, /<code>審査員長<[/]code>/);
    ui.lintInput.set("審査員長[shěncháyuánzhǎng]" + tail);
    assert.match(ui.lintScoreBox.innerHTML, /^PASS/);
  }
  ui.inputJa.set("長いひも");
  assert.ok(ui.spokenOutput.textContent.endsWith("ながいひも"));
  ui.inputJa.set("もう審査員長いらしてますか？");
  assert.match(ui.spokenOutput.textContent, /もう shěncháyuánzhǎng いらしてますか？$/);
  for (const tail of ["いですね。", "いらしい。", "そうです。", "いこと", "くつとめた。", "いね。", "いかな？", "いから。", "いって言った。", "いじゃん。", "いじゃない？"]) {
    ui.inputJa.set("審査員長" + tail);
    assert.match(ui.spokenOutput.textContent, /shěncháyuán なが/);
  }
});

test("length of service before kana verbs keeps 長く in Japanese", () => {
  const ui = studio();
  for (const tail of ["やらない。", "やりたい。", "やりたくない。", "やる。", "やれば", "やろう。", "やってきた。",
                      "つづけたい。", "つづけています。", "つづけてきた。", "つとめました。", "いよう。", "しよう。",
                       "がんばってきた。", "つとまらない。", "まかされている。", "ひきうけてきた。", "つとめあげた。", "ささえてきた。"]) {
    ui.inputJa.set("私も審査員長く" + tail);
    assert.ok(ui.spokenOutput.textContent.endsWith("わたしも shěncháyuán ながく" + tail), tail);
    assert.ok(ui.ssmlOutput.textContent.includes('ja-JP">ながく' + tail + "</lang>"), tail);
    ui.lintInput.set("私も審査員[shěncháyuán]長く" + tail);
    assert.match(ui.lintScoreBox.innerHTML, /^PASS/);
    ui.lintInput.set("私も審査員長[shěncháyuánzhǎng]く" + tail);
    assert.match(ui.lintIssues.innerHTML, /WRONG_JUKUJIKUN_PINYIN/);
  }
  for (const tail of ["くやしいですか？", "くやまないで。", "くれぐれも", "くじを引いて。", "くるかな？", "くれた？", "くわしいね。", "くらいなら"]) {
    ui.inputJa.set("審査員長" + tail);
    assert.match(ui.spokenOutput.textContent, /shěncháyuánzhǎng /, tail);
  }
});

test("document and fee before a kana adverb or adjective keep their last syllable", () => {
  const ui = studio();
  ui.optRuby.checked = true;
  for (const [noun, out, py, tails] of [
    ["審査費", "审查费", "shěncháfèi", ["やすいね。", "やすくなった？", "やすかったよ！", "やすそう。", "やすければ", "やすすぎる。"]],
    ["報告書", "报告书", "bàogàoshū", ["きちんと読んでね。", "きょう出してね。", "きのう出した？", "きれいです。", "きっと届くよ。"]],
  ]) {
    for (const tail of tails) {
      ui.inputJa.set(noun + tail);
      assert.ok(ui.spokenOutput.textContent.includes(py + " "), noun + tail);
      assert.ok(ui.ssmlOutput.textContent.includes('zh-CN">' + out + '</lang>'), noun + tail);
      assert.ok(ui.richOutput.innerHTML.includes(out + "<rt>" + py + "</rt>"), noun + tail);
      ui.lintInput.set(noun + "[" + py + "]" + tail);
      assert.match(ui.lintScoreBox.innerHTML, /^PASS/, tail);
      assert.doesNotMatch(ui.lintIssues.innerHTML, /SHINJITAI_UNANNOTATED_KANGO/, tail);
    }
  }
  for (const tail of ["きたい。", "き直して。", "きはじめた。", "きました。", "きにくい。", "きながら"]) {
    ui.inputJa.set("報告書" + tail);
    assert.match(ui.spokenOutput.textContent, /bàogào かき/, tail);
  }
  for (const tail of ["やす。", "やした。", "やそう。", "やしてね。"]) {
    ui.inputJa.set("審査費" + tail);
    assert.ok(ui.spokenOutput.textContent.endsWith("shěnchá つい" + tail), tail);
  }
});

test("collection and cost after a complete noun have on readings", () => {
  const ui = studio();
  for (const [noun, zh, suffix, py] of [["報告書", "报告书", "集", "jí"], ["審査書", "审查书", "集", "jí"],
                                        ["制服", "制服", "代", "dài"], ["洋服", "洋服", "代", "dài"], ["衣服", "衣服", "代", "dài"]]) {
    for (const form of [noun, zh]) {
      ui.inputJa.set(form + suffix + "を確認してね。");
      assert.ok(ui.spokenOutput.textContent.includes(py + " を"), form);
      assert.ok(ui.ssmlOutput.textContent.includes('zh-CN">' + zh + suffix + '</lang>'), form);
    }
  }
  for (const [line, spoken] of [["洋服代払って。", "yángfú dài 払って。"], ["服代って何？", "fú dài ってなに？"],
                                ["制服代金を", "zhìfú dàijīn を"], ["報告書集計して。", "bàogàoshū jíjì して。"]]) {
    ui.inputJa.set(line);
    assert.ok(ui.spokenOutput.textContent.endsWith(spoken), line);
  }
  for (const line of ["集めてね。", "集うとき", "制服代わりに", "洋服代えて", "報告書集めてね。", "報告書集まった。"]) {
    ui.inputJa.set(line);
    assert.doesNotMatch(ui.spokenOutput.textContent, /dài|jí/, line);
  }
});

test("motion with focus particles keeps the recipient apart from 人助け", () => {
  const ui = studio();
  for (const focus of ["も", "だけ", "は", "だけは", "だけでも", "さえ", "まで", "でも", "こそ", "すら"]) {
    for (const action of ["行った。", "いった。", "来てね。", "きたよ。", "行こう。"]) {
      for (const stem of ["受取", "受取り", "受け取り"]) {
        for (const verb of ["助け", "探し"]) {
          const line = "困っている" + stem + "人" + verb + "に" + focus + action;
          ui.inputJa.set(line.replace("人", "人を"));
          const withParticle = ui.spokenOutput.textContent;
          ui.inputJa.set(line);
          assert.equal(ui.spokenOutput.textContent, withParticle.replace(" rén を", " rén "), line);
          assert.match(ui.spokenOutput.textContent, /うけとり rén /, line);
          assert.ok(ui.ssmlOutput.textContent.includes('zh-CN">人</lang>'), line);
          ui.lintInput.set(line.replace("人", "人[rén]"));
          assert.match(ui.lintScoreBox.innerHTML, /^PASS/, line);
        }
      }
      ui.inputJa.set("趣味の人助けに" + focus + action);
      assert.match(ui.spokenOutput.textContent, /ひとだすけ/);
    }
    for (const tail of ["興味がある。", "参加した。", "詳しい。", "いくらかかる？"]) {
      ui.inputJa.set("荷物を受け取り人助けに" + focus + tail);
      assert.match(ui.spokenOutput.textContent, /うけとりひとだすけ/, tail);
    }
  }
});

test("review fees and on suffixes keep their Mandarin readings without swallowing native verbs", () => {
  const ui = studio();
  ui.optRuby.checked = true;
  for (const spelling of ["審査料", "审查料", "審査費", "审查费"]) {
    ui.inputJa.set(spelling + "を確認してね。");
    const fee = spelling.endsWith("料");
    assert.ok(ui.richOutput.innerHTML.includes(fee ? "审查料<rt>shěncháliào<" : "审查费<rt>shěncháfèi<"));
    assert.match(ui.ssmlOutput.textContent, /zh-CN">审查[料费]<.*ja-JP">を<.*zh-CN">确认</);
  }
  ui.inputJa.set("審査料金、審査費用、審査用、審査員数");
  assert.match(ui.spokenOutput.textContent, /shěncháliàojīn、shěncháfèiyòng、shěnchá yòng、shěncháyuánshù$/);
  ui.inputJa.set("会議費、受取人用");
  assert.match(ui.ssmlOutput.textContent, /zh-CN">会议费、<.*ja-JP">うけとり<.*zh-CN">人用</);
  ui.inputJa.set("審査時、審査時間、審査時点、審査期間中、その時");
  assert.match(ui.spokenOutput.textContent, /shěncháshí、shěnchá shíjiān、shěnchá shídiǎn、shěnchá qījiānzhōng、そのとき$/);
  ui.inputJa.set("土曜日分、意味分からない");
  assert.match(ui.spokenOutput.textContent, /び fēn、.*分からない$/);
  ui.inputJa.set("時間費やした。審査前に審査待ち。");
  assert.match(ui.spokenOutput.textContent, /shíjiān 費やした。shěnchá まえに shěnchá 待ち。$/);
});

test("native 額 and 数 are independent of the preceding adverb", () => {
  const ui = studio();
  ui.optRuby.checked = true;
  ui.inputJa.set("彼は突然額に手を当てた。");
  assert.doesNotMatch(ui.richOutput.innerHTML, /額<rt>/);
  assert.match(ui.ssmlOutput.textContent, /zh-CN">突然<.*ja-JP">額に/);
  ui.inputJa.set("一応数を確認してね。");
  assert.doesNotMatch(ui.richOutput.innerHTML, /数<rt>/);
  assert.match(ui.ssmlOutput.textContent, /zh-CN">一应<.*ja-JP">数を/);
  ui.inputJa.set("実際数を確認した。実際額に手を当てた。");
  assert.doesNotMatch(ui.richOutput.innerHTML, /[数額]<rt>/);
  ui.inputJa.set("審査員数、審査額、審査数");
  assert.match(ui.spokenOutput.textContent, /shěncháyuánshù、shěnchá'é、shěncháshù$/);
});

test("review forms and exclusions stop at the next noun", () => {
  const ui = studio();
  ui.optRuby.checked = true;
  for (const spelling of ["審査書、審査表、審査外", "审查书、审查表、审查外"]) {
    ui.inputJa.set(spelling + "です。");
    assert.match(ui.spokenOutput.textContent, /shěncháshū、shěnchábiǎo、shěncháwài です。$/);
    assert.match(ui.ssmlOutput.textContent, /zh-CN">审查书、审查表、审查外<.*ja-JP">です。</);
    assert.match(ui.richOutput.innerHTML, /审查书<rt>shěncháshū</);
  }
  for (const word of ["書類", "表示", "外部", "内容", "上限", "人数"]) {
    ui.inputJa.set("審査" + word);
    assert.ok(ui.tokenRows.innerHTML.includes(">" + word + "<"));
  }
  ui.inputJa.set("審査書いてね。審査外れた。審査書ください。審査外って");
  assert.match(ui.spokenOutput.textContent, /shěnchá かいてね。shěnchá はずれた。shěncháshū ください。shěncháwài って$/);
  ui.lintInput.set("審査書いてね。審査外れた。");
  assert.match(ui.lintIssues.innerHTML, /<code>審査<\/code>/);
  assert.doesNotMatch(ui.lintIssues.innerHTML, /<code>審査[書外]<\/code>/);
  ui.inputJa.set("審査料金表、審査結果通知書、審査報告書");
  assert.match(ui.ssmlOutput.textContent, /zh-CN">审查料金表、审查结果通知书、审查报告书</);
  ui.inputJa.set("審査料金表示、報告書いてね。報告書ください。");
  assert.match(ui.spokenOutput.textContent, /shěncháliàojīn biǎoshì、bàogào かいてね。bàogàoshū ください。$/);
  ui.inputJa.set("審査の外");
  assert.match(ui.spokenOutput.textContent, /shěnchá のそと$/);
});

test("review order and seal keep the last reading without splitting the next word", () => {
  const ui = studio();
  ui.optRuby.checked = true;
  for (const [word, output, reading] of [
    ["審査順", "审查顺", "shěncháshùn"], ["審査印", "审查印", "shěncháyìn"],
    ["審査歴", "审查历", "shěnchálì"], ["審査局", "审查局", "shěnchájú"],
    ["審査団", "审查团", "shěnchátuán"], ["審査証", "审查证", "shěncházhèng"],
    ["審査代", "审查代", "shěnchádài"], ["審査期", "审查期", "shěncháqī"]
  ]) {
    for (const spelling of [word, output]) {
      ui.inputJa.set(spelling + "に");
      assert.ok(ui.spokenOutput.textContent.endsWith(reading + " に"));
      assert.ok(ui.richOutput.innerHTML.includes(output + "<rt>" + reading + "</rt>"));
      assert.ok(ui.ssmlOutput.textContent.includes('zh-CN">' + output + '<'));
    }
    ui.lintInput.set(word + "です。");
    assert.ok(ui.lintIssues.innerHTML.includes("<code>" + word + "</code>"));
  }
  for (const word of ["順位", "順序", "順番", "印刷", "印象", "印鑑", "歴史", "団体", "証明", "代行", "期間"]) {
    ui.inputJa.set("審査" + word);
    assert.ok(ui.tokenRows.innerHTML.includes(">" + word + "<"), word);
    assert.doesNotMatch(ui.ssmlOutput.textContent, /<lang xml:lang="ja-JP">/);
    ui.lintInput.set("審査" + word);
    assert.ok(!ui.lintIssues.innerHTML.includes("<code>審査" + word[0] + "</code>"));
  }
  ui.inputJa.set("審査順に並べてください。審査印を押してください。");
  assert.match(ui.spokenOutput.textContent, /shěncháshùn に.*shěncháyìn を/);
  for (const [word, reading, tails] of [
    ["審査順", "shěncháshùn", ["教えて。", "決めてね。", "変えたい。"]],
    ["審査印", "shěncháyìn", ["押しといてね。", "下さい。", "付けてね。"]]
  ]) {
    for (const tail of tails) {
      ui.inputJa.set(word + tail);
      assert.ok(ui.spokenOutput.textContent.includes(reading + " "), tail);
      ui.lintInput.set(word + tail);
      assert.ok(ui.lintIssues.innerHTML.includes("<code>" + word + "</code>"));
    }
  }
  ui.inputJa.set("印をつける。");
  assert.doesNotMatch(ui.ssmlOutput.textContent, /zh-CN/);
});

test("review nouns before actions and native stems have distinct voice boundaries", () => {
  const ui = studio();
  ui.optRuby.checked = true;
  for (const [noun, output, reading, tail] of [
    ["審査代", "审查代", "shěnchádài", "払ってね。"],
    ["審査代", "审查代", "shěnchádài", "を払ってね。"],
    ["審査代", "审查代", "shěnchádài", "わかる？"],
    ["審査証", "审查证", "shěncházhèng", "見せてね。"],
    ["審査証", "审查证", "shěncházhèng", "書いてね。"],
    ["審査印", "审查印", "shěncháyìn", "確認しといて。"],
    ["審査順", "审查顺", "shěncháshùn", "変更して。"],
    ["審査歴", "审查历", "shěnchálì", "教えて。"],
    ["審査局", "审查局", "shěnchájú", "探して。"],
    ["審査団", "审查团", "shěnchátuán", "来たよ。"],
    ["審査期", "审查期", "shěncháqī", "決めてね。"],
    ["報告書", "报告书", "bàogàoshū", "送信しました。"],
    ["結果表", "结果表", "jiéguǒbiǎo", "受け取った？"]
  ]) {
    for (const form of [noun, output]) {
      ui.inputJa.set(form + tail);
      assert.ok(ui.spokenOutput.textContent.includes(reading + " "), form + tail);
      assert.ok(ui.richOutput.innerHTML.includes(output + "<rt>" + reading + "</rt>"));
      assert.ok(ui.ssmlOutput.textContent.includes('zh-CN">' + output));
    }
    ui.lintInput.set(noun + tail);
    assert.ok(ui.lintIssues.innerHTML.includes("<code>" + noun + "</code>"));
  }
  for (const [noun, output, reading, stem, kana, endings] of [
    ["審査", "审查", "shěnchá", "代", "か", ["わってくれない？", "われる？", "わりに", "わらない", "わろう", "えた"]],
    ["結果", "结果", "jiéguǒ", "表", "あらわ", ["れてきた。", "れる？", "れなかった", "れそう"]]
  ]) {
    for (const ending of endings) {
      for (const form of [noun, output]) {
        ui.inputJa.set(form + stem + ending);
        assert.ok(ui.spokenOutput.textContent.endsWith(reading + " " + kana + ending));
        assert.ok(ui.richOutput.innerHTML.includes(output + "<rt>" + reading + "</rt>"));
        assert.ok(ui.ssmlOutput.textContent.includes('zh-CN">' + output + '</lang><lang xml:lang="ja-JP">' + kana + ending + '<'));
      }
      ui.lintInput.set(noun + stem + ending);
      assert.ok(ui.lintIssues.innerHTML.includes("<code>" + noun + "</code>"));
      assert.ok(!ui.lintIssues.innerHTML.includes("<code>" + noun + stem + "</code>"));
    }
  }
  ui.inputJa.set("審査証書いてね。審査証書を見せて。");
  assert.match(ui.spokenOutput.textContent, /shěncházhèng かいてね。/);
  assert.match(ui.ssmlOutput.textContent, /zh-CN">审查证书<.*ja-JP">を見せて。</);
  ui.inputJa.set("今日の審査代わってくれない？テストの結果表れてきた。審査代わりにチェックした。");
  assert.match(ui.spokenOutput.textContent, /きょうの shěnchá かわってくれない？test の jiéguǒ あらわれてきた。shěnchá かわりに check した。$/);
});

test("particles after review nouns are distinct from verb endings", () => {
  const ui = studio();
  ui.optRuby.checked = true;
  for (const [word, simplified, pinyin] of [
    ["審査書", "审查书", "shěncháshū"], ["報告書", "报告书", "bàogàoshū"],
    ["審査表", "审查表", "shěnchábiǎo"], ["審査外", "审查外", "shěncháwài"]
  ]) {
    for (const tail of ["しかありません", "すらない", "かな？", "くらい", "けど", "さえ"]) {
      ui.inputJa.set(word + tail);
      assert.ok(ui.spokenOutput.textContent.endsWith(pinyin + " " + tail));
      assert.ok(ui.ssmlOutput.textContent.includes('zh-CN">' + simplified + '<'));
      assert.ok(ui.ssmlOutput.textContent.includes('ja-JP">' + tail + '<'));
      ui.lintInput.set(word + tail);
      assert.ok(ui.lintIssues.innerHTML.includes("<code>" + word + "</code>"));
    }
  }
  ui.inputJa.set("審査書きます。審査書かない。審査書く。審査書けば。審査外さない。審査表した。");
  assert.match(ui.spokenOutput.textContent, /shěnchá かきます。shěnchá かかない。shěnchá かく。shěnchá かけば。shěnchá はずさない。shěnchá あらわした。$/);
});

test("compound verbs and casual contractions keep 書 in the verb", () => {
  const ui = studio();
  ui.optRuby.checked = true;
  for (const ending of ["き終わった？", "きに行く。", "き終えたよ。", "けそう？", "いといてね！", "いちゃった", "くだけ",
                        "きなさい", "き直して", "ければ", "かなくて", "こうよ", "くつもり",
                        "かねばならない。", "かされる", "かざるを得ない", "こ！", "こっか？", "こか？"]) {
    ui.inputJa.set("報告書" + ending);
    assert.match(ui.richOutput.innerHTML, /报告<rt>bàogào</);
    assert.match(ui.spokenOutput.textContent, /bàogào か/);
    assert.match(ui.ssmlOutput.textContent, /zh-CN">报告<.*ja-JP">か/);
    ui.lintInput.set("報告書" + ending);
    assert.ok(ui.lintIssues.innerHTML.includes("<code>報告</code>"));
    assert.ok(!ui.lintIssues.innerHTML.includes("<code>報告書</code>"));
  }
});

test("requests for the report preserve 書 but writing the report keeps the verb", () => {
  const ui = studio();
  ui.optRuby.checked = true;
  for (const tail of ["くんない？", "くんねえ？", "くんないかな？", "こそ", "見せてね。", "送ってください。", "くれない？", "ください。",
                      "いただけますか？", "いただきました。", "下さい。", "頂けますか？", "貰える？", "欲しい",
                      "いただけない？", "いただけず困っています。", "いただけませんか？", "いただけなかった。",
                      "いただければ", "いただけぬ", "いただけなくて", "いただけそうです。"]) {
    ui.inputJa.set("報告書" + tail);
    assert.match(ui.richOutput.innerHTML, /报告书<rt>bàogàoshū</);
    assert.match(ui.ssmlOutput.textContent, /zh-CN">报告书<.*ja-JP">/);
    ui.lintInput.set("報告書" + tail);
    assert.ok(ui.lintIssues.innerHTML.includes("<code>報告書</code>"));
  }
  for (const tail of ["くんだよ。", "くんですか？", "くんなら", "いただけだよ。", "いてください。",
                      "いただけなのに、怒られた。", "いただけなんだ。", "いただけなんです。", "いただけなら"]) {
    ui.inputJa.set("報告書" + tail);
    assert.ok(ui.spokenOutput.textContent.endsWith("bàogào か" + tail));
  }
});

test("morning and meal suffixes leave 中止 and native 中 intact", () => {
  const ui = studio();
  ui.optRuby.checked = true;
  ui.inputJa.set("午前中に");
  assert.match(ui.spokenOutput.textContent, /wǔqiánzhōng に$/);
  assert.match(ui.ssmlOutput.textContent, /zh-CN">午前中<.*ja-JP">に</);
  assert.match(ui.richOutput.innerHTML, /午前中<rt>wǔqiánzhōng</);
  ui.inputJa.set("朝食後、昼食後、夕食後、夜食後");
  assert.match(ui.spokenOutput.textContent, /zhāoshíhòu、zhòushíhòu、ゆう shíhòu、yèshíhòu$/);
  ui.inputJa.set("昼食後半");
  assert.match(ui.tokenRows.innerHTML, />後半</);
  ui.inputJa.set("朝食中、昼食中、夕食中、夜食中、部屋の中");
  assert.match(ui.spokenOutput.textContent, /zhāoshízhōng、zhòushízhōng、ゆう shízhōng、yèshízhōng、へやのなか$/);
  for (const stem of ["午前", "朝食", "昼食", "夕食", "夜食"]) {
    ui.inputJa.set(stem + "中止");
    assert.match(ui.tokenRows.innerHTML, />中止</);
  }
});

test("numeric hours use Mandarin without changing native time or a duration", () => {
  const ui = studio();
  ui.optScript.value = "shinjitai";
  ui.inputJa.set("午後3時です。午前０９時半、12時、24時、その時、3時間、3時計");
  assert.match(ui.spokenOutput.textContent, /wǔhòu sānshí です。wǔqián jiǔshíbàn、shíèrshí、èrshísìshí、そのとき、3 shíjiān、3 とけい$/);
  assert.match(ui.ssmlOutput.textContent, /zh-CN">午后3时<.*ja-JP">です。/);
  ui.inputJa.set("25時、123時、１２３時、A3時、A３時、Ａ３時、Ａ＿３時、A-3時");
  assert.doesNotMatch(ui.spokenOutput.textContent, /shí/);
  ui.lintInput.set("午後[wǔhòu]3時[sānshí]です。午前(wǔqián)１１時(shíyīshí)です。");
  assert.match(ui.lintScoreBox.innerHTML, /^PASS/);
  ui.lintInput.set("3時間[shíjiān]です。3時[sānshí]です。");
  assert.match(ui.lintScoreBox.innerHTML, /^PASS/);
  ui.lintInput.set("3時[sānshí]間です。3時(sānshí)計です。A-3時[sānshí]です。Ａ３時[sānshí]です。Ａ＿３時[sānshí]です。");
  assert.equal(ui.lintIssues.innerHTML.match(/WRONG_JUKUJIKUN_PINYIN/g).length, 5);
  ui.lintInput.set("その時[shí]です。3時[sìshí]です。123時[sānshí]です。");
  assert.equal(ui.lintIssues.innerHTML.match(/WRONG_JUKUJIKUN_PINYIN/g).length, 3);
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

test("only the complete literal pair marks a headcount ordinal", () => {
  const ui = studio();
  ui.optRuby.checked = true;
  for (const script of ["simplified", "shinjitai"]) {
    ui.optScript.value = script;
    for (const [mode, reading] of [["split", "míng め"], ["keep-ja", "めいめ"], ["literal-on", "míng mù"]]) {
      ui.optMixed.value = mode;
      for (const line of ["3名目から追加料金がかかります。", "３名目以降は有料です。", "三名目の参加者です。"]) {
        ui.inputJa.set(line);
        assert.ok(ui.spokenOutput.textContent.includes(reading), line);
        const marked = ui.richOutput.innerHTML.replaceAll("<rt>", "[").replaceAll("</rt>", "]").replace(/<[^>]+>/g, "");
        ui.lintInput.set(marked);
        assert.match(ui.lintScoreBox.innerHTML, /^PASS/, marked);
      }
      ui.inputJa.set("参加者は30名目標です。この名目は何ですか。");
      assert.match(ui.spokenOutput.textContent, /míng mùbiāo.*míngmù/);
    }
  }
  for (const line of ["3 名(míng)目(mù)からです。", "三[sān]名[míng]目[mù]までです。"]) {
    ui.lintInput.set(line);
    assert.match(ui.lintScoreBox.innerHTML, /^PASS/, line);
  }
  for (const line of [
    "目[mù]を通してください。", "3 名[míng]目[mū]からです。", "3名[mīng]目[mù]からです。",
    "三名目[mù]からです。", "3名(míng)目[mù]からです。", "3名[míng]目[mù]標です。",
    "この名[míng]目[mù]を読んで。", "3 名[míng]目[mù]の方は目[mù]を閉じて。",
  ]) {
    ui.lintInput.set(line);
    assert.match(ui.lintIssues.innerHTML, /WRONG_JUKUJIKUN_PINYIN/, line);
  }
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

test("the device test preserves input, waits for a gesture and follows updated rate", () => {
  const voices = [];
  const ui = studio(voices);
  ui.inputJa.set("手紙です。");
  ui.btnTest.click();
  assert.match(ui.speechStatus.textContent, /ja-JP, en-US, zh-CN/);
  voices.push(...["ja_JP", "en-GB", "zh-HK", "cmn-Hans-CN"].map(localVoice));
  ui.system.voiceschanged();
  assert.match(ui.voiceSummary.textContent, /All three/);
  assert.equal(ui.spoken.length, 0);
  ui.btnTest.click();
  for (const [i, [lang, text]] of [
    ["ja-JP", "きょうの"], ["en-GB", "meeting"], ["ja-JP", "で"],
    ["cmn-Hans-CN", "确认"], ["ja-JP", "する。"],
  ].entries()) {
    const u = ui.spoken[i];
    assert.equal(u.lang, lang);
    assert.equal(u.text, text);
    assert.equal(u.rate, i ? 0.85 : 1);
    u.onstart();
    assert.ok(ui.speechStatus.textContent.includes(text));
    ui.optRate.set("0.85");
    u.onend();
  }
  assert.equal(ui.inputJa.value, "手紙です。");
  assert.match(ui.speechStatus.textContent, /Test finished/);
  assert.equal(ui.timers.size, 0);
});

test("Mandarin skips Cantonese and punctuation never requires a separate voice", () => {
  for (const voice of ["zh_CN", "zh-Hans-CN", "cmn", "zh-TW"]) {
    const ui = studio(["zh-HK", "zh-MO", "yue", voice].map(localVoice));
    ui.inputJa.set("「確認」");
    ui.btnSpeak.click();
    assert.equal(ui.spoken[0].voice.lang, voice);
    assert.equal(ui.spoken[0].text, "「确认」");
    assert.match(ui.ssmlOutput.textContent, /zh-CN">「确认」/);
  }
  const ui = studio(["yue-HK", "zh-HK"].map(localVoice));
  ui.inputJa.set("確認");
  ui.btnSpeak.click();
  assert.equal(ui.spoken.length, 0);
  assert.match(ui.speechStatus.textContent, /zh-CN/);
  ui.inputJa.set(" 「 」");
  ui.btnSpeak.click();
  assert.match(ui.speechStatus.textContent, /Enter some text/);
});

test("timeouts, synchronous failures, restarts and late callbacks stop cleanly", () => {
  const ui = studio();
  ui.inputJa.set("今日のミーティングで確認する。");
  ui.btnSpeak.click();
  const old = ui.spoken[0];
  const oldTimer = [...ui.timers][0];
  ui.btnSpeak.click();
  old.onstart();
  old.onend();
  oldTimer();
  assert.equal(ui.spoken.length, 2);
  [...ui.timers][0]();
  assert.match(ui.speechStatus.textContent, /timeout/);
  ui.spoken[1].onend();
  assert.equal(ui.spoken.length, 2);
  ui.system.speak = () => { throw new Error("not allowed"); };
  ui.btnSpeak.click();
  assert.match(ui.speechStatus.textContent, /playback unavailable/);
  assert.equal(ui.timers.size, 0);
});

test("long speech is bounded without changing SSML or losing surrogate pairs", () => {
  const ui = studio();
  const text = "あ".repeat(79) + "🌟" + "い".repeat(100);
  ui.inputJa.set(text);
  ui.btnSpeak.click();
  for (const u of ui.spoken) {
    assert.ok(Array.from(u.text).length <= 80);
    assert.doesNotMatch(u.text, /[\ud800-\udfff]/u);
    u.onend();
  }
  assert.equal(ui.spoken.map(u => u.text).join(""), text);
  assert.ok(ui.ssmlOutput.textContent.includes(text));
});

test("mixed readings use separate highlights and optional voices require verification", async () => {
  const ui = studio();
  ui.inputJa.set("職場");
  assert.match(ui.richOutput.innerHTML, /data-idx="0-0".*data-idx="0-1"/);
  ui.voiceFile.files = [{size: 123}];
  await ui.voiceFile.change();
  assert.ok(ui.packStatus.textContent);
  assert.equal(ui.voiceFile.disabled, false);
  assert.notEqual(ui.voiceMode.value, "pack");
});

test("lint checks whole kango and only exempts each annotated occurrence", () => {
  const ui = studio();
  for (const text of ["開発中[kāifāzhōng]です。", "会議中[huìyìzhōng]です。", "自然言語処理(zìrán yányǔ chǔlǐ)です。", "開発中<rt>kāifāzhōng</rt>です。"]) {
    ui.lintInput.set(text);
    assert.doesNotMatch(ui.lintIssues.innerHTML, /SHINJITAI_UNANNOTATED_KANGO/, text);
  }
  for (const text of ["開発と開発[kāifā]です。", "開発会議[huìyì]です。", "開発中 （kāifāzhōng）と開発です。"]) {
    ui.lintInput.set(text);
    assert.match(ui.lintIssues.innerHTML, /SHINJITAI_UNANNOTATED_KANGO.*<code>開発<\/code>/, text);
    assert.match(ui.lintScoreBox.innerHTML, /^PASS · Flow Score 92\/100/, text);
  }
  ui.lintInput.set("会議中です。");
  assert.match(ui.lintIssues.innerHTML, /<code>会議中<\/code>/);
  assert.match(ui.lintScoreBox.innerHTML, /^PASS · Flow Score 92\/100/);
  ui.lintInput.set("会議中と会議です。");
  assert.match(ui.lintScoreBox.innerHTML, /^PASS · Flow Score 84\/100/);
});

test("pasted Simplified Chinese kango keep Mandarin while jukujikun stay Japanese", () => {
  const ui = studio();
  ui.inputJa.set("今日の meeting で确认します。");
  assert.match(ui.ssmlOutput.textContent, /ja-JP">きょうの .*en-US">meeting .*zh-CN">确认<.*ja-JP">します。/);
  ui.inputJa.set("手紙で问题を解决します。");
  assert.match(ui.ssmlOutput.textContent, /ja-JP">てがみで<.*zh-CN">问题<.*ja-JP">を<.*zh-CN">解决</);
});

test("中 in 中止, 中断 or 中心 begins the next compound, including pasted text", () => {
  const ui = studio();
  for (const [source, expected] of [
    ["会議中止", "会议中止"], ["会议中断", "会议中断"], ["会議中心", "会议中心"],
    ["検討中断", "检讨中断"], ["勉強中断", "勉强中断"], ["检讨中止", "检讨中止"],
    ["開発中継", "开发中继"], ["会議中", "会议中"], ["勉强中", "勉强中"],
  ]) {
    ui.inputJa.set(source + "です。");
    assert.ok(ui.ssmlOutput.textContent.includes('zh-CN">' + expected + '</lang><lang xml:lang="ja-JP">です。'), source);
  }
  ui.lintInput.set("会議中止です。");
  assert.match(ui.lintIssues.innerHTML, /<code>会議<\/code>/);
});

test("long English utterances only highlight tokens in the current chunk", () => {
  const ui = studio();
  ui.inputJa.set("hello ".repeat(15) + "next");
  ui.btnSpeak.click();
  ui.spoken[0].onstart();
  assert.equal(ui.spoken[0].text, "hello ".repeat(13));
  assert.ok(ui.highlights.has("0"));
  assert.ok(!ui.highlights.has("30"));
  ui.spoken[0].onend();
  ui.spoken[1].onstart();
  assert.equal(ui.spoken[1].text, "hello hello next");
  assert.ok(!ui.highlights.has("0"));
  assert.ok(ui.highlights.has("30"));
  ui.spoken[1].onend();
  assert.equal(ui.highlights.size, 0);
});

test("an inserted English space at a chunk boundary does not highlight the next loanword", () => {
  const ui = studio();
  ui.inputJa.set("コーヒー".repeat(15) + "コード");
  ui.btnSpeak.click();
  ui.spoken[0].onstart();
  assert.equal(ui.spoken[0].text, "coffee ".repeat(11));
  assert.equal(ui.highlights.size, 11);
  assert.ok(!ui.highlights.has("11"));
  ui.spoken[0].onend();
  ui.spoken[1].onstart();
  assert.equal(ui.spoken[1].text, "coffee ".repeat(4) + "code");
  assert.equal(ui.highlights.size, 5);
  assert.ok(ui.highlights.has("11"));
});

test("an English identifier filling a whole chunk stops highlighting at the separator", () => {
  const ui = studio();
  ui.inputJa.set("x".repeat(80) + "コード");
  ui.btnSpeak.click();
  ui.spoken[0].onstart();
  assert.deepEqual([...ui.highlights], ["0"]);
  ui.spoken[0].onend();
  ui.spoken[1].onstart();
  assert.equal(ui.spoken[1].text.trim(), "code");
  assert.deepEqual([...ui.highlights], ["1"]);
});

test("unresolved katakana use the Japanese voice without changing conversion or highlighting", () => {
  const ui = studio([localVoice("ja-JP")]);
  for (const text of ["バスケットボールを見る。", "モフモフズです。", "これは「モフモフズ」です。"]) {
    ui.inputJa.set(text);
    assert.match(ui.richOutput.innerHTML, /tok-unresolved/);
    assert.match(ui.tokenRows.innerHTML, /en_katakana/);
    assert.equal(ui.spokenOutput.textContent.split("\n")[1], text);
    assert.ok(ui.ssmlOutput.textContent.includes('<lang xml:lang="ja-JP">' + text + '</lang>'));
    assert.doesNotMatch(ui.ssmlOutput.textContent, /en-US/);
    ui.btnSpeak.click();
    const utterance = ui.spoken.at(-1);
    assert.equal(utterance.lang, "ja-JP");
    assert.equal(utterance.text, text);
    utterance.onstart();
    assert.ok(ui.highlights.size >= 2);
    ui.btnStop.click();
    assert.equal(ui.highlights.size, 0);
  }
  ui.inputJa.set("コードレビューとモフモフズのパン。");
  assert.match(ui.ssmlOutput.textContent, /en-US">code review<.*ja-JP">とモフモフズの<.*en-US">bread。/);
});

test("lint matches Python's exact scores and issue multiplicities on G45–G52 and D1–D3", () => {
  const golden = new Map(readFileSync(join(__dirname, "../eval/golden_cases.jsonl"), "utf8")
    .split("\n").map(line => line.trim()).filter(line => line && !line.startsWith("#"))
    .map(line => JSON.parse(line)).map(row => [row.id, row.input]));
  const ui = studio();
  for (const row of require("./lint_parity.json")) {
    const text = row.input ?? golden.get(row.id);
    ui.lintInput.set(text);
    const box = text.trim() ? ui.lintScoreBox.innerHTML : ui.lintScoreBox.textContent;
    assert.equal(box.split("/100")[0], (row.passed ? "PASS" : "FAIL") + " · Flow Score " + row.score, row.id);
    const codes = [...ui.lintIssues.innerHTML.matchAll(/\] ([A-Z_]+)<\/strong>/g)].map(m => m[1]);
    assert.deepEqual(codes.sort(), [...row.codes].sort(), row.id);
    assert.equal(ui.lintInput.value, text);
  }
});

test("lint counts code points, distinguishes pinyin from English and escapes the original", () => {
  const ui = studio();
  const short = "あ".repeat(23) + "🌸";
  ui.lintInput.set("  " + short + "  ");
  assert.match(ui.lintScoreBox.innerHTML, /^PASS · Flow Score 100\//);
  for (const suffix of ["。", "确认[queren]", "学习 (code)", "确认のcodeです", "确认 codeです", "确认 x-", " code "]) {
    ui.lintInput.set(short + suffix);
    assert.match(ui.lintScoreBox.innerHTML, /^PASS · Flow Score 92\//);
    assert.match(ui.lintIssues.innerHTML, /\[WARNING\] LOW_TRILINGUAL_DENSITY/);
  }
  for (const suffix of ["漢[han] code.", "学习，(code)", "确认 — code!", "确认 code-review", "确认 A-日"]) {
    ui.lintInput.set(short + suffix);
    assert.match(ui.lintScoreBox.innerHTML, /^PASS · Flow Score 100\//, suffix);
  }
  ui.lintInput.set("<b>です</b>" + short);
  assert.doesNotMatch(ui.lintIssues.innerHTML, /<b>/);
  assert.match(ui.lintIssues.innerHTML, /&lt;b&gt;/);
});

test("lint explains each literal false friend once and respects compound boundaries", () => {
  const ui = studio();
  ui.optFF.value = "semantic";
  for (const ending of ["。", "って言っただけ。", "と話したよ。"]) {
    ui.inputJa.set("次は私が注文書くもんね" + ending);
    assert.match(ui.spokenOutput.textContent, /xiàdān かくもんね/);
  }
  for (const form of ["注文書", "注文书"]) {
    ui.inputJa.set(form);
    assert.match(ui.spokenOutput.textContent, /dìngdān$/);
    assert.match(ui.ssmlOutput.textContent, /zh-CN">订单<\/lang>/);
  }
  for (const [text, span, meaning] of [
    ["注文書です。", "注文書", "订单"],
    ["注文書いた。", "注文", "下单"],
    ["勉強と勉强と勉强です。", "勉强", "学习"],
    ["勉強中に勉强中です。", "勉强中", "学习中"],
    ["勉强中止です。", "勉强", "学习"],
  ]) {
    ui.lintInput.set(text);
    assert.match(ui.lintScoreBox.innerHTML, /^PASS · Flow Score 100\//);
    assert.equal(ui.lintIssues.innerHTML.match(/FALSE_FRIEND_NOTE/g)?.length, 1);
    assert.ok(ui.lintIssues.innerHTML.includes("[INFO] FALSE_FRIEND_NOTE</strong> <code>" + span + "</code>"));
    assert.ok(ui.lintIssues.innerHTML.includes(meaning));
  }
});

test("lint uses Python whitespace at the density threshold and around annotations", () => {
  const ui = studio();
  for (const space of ["\u0085", "\u001c", "\u001d", "\u001e", "\u001f", "\u3000"]) {
    ui.lintInput.set(space + "あ".repeat(24) + space);
    assert.match(ui.lintScoreBox.innerHTML, /^PASS · Flow Score 100\//);
    ui.lintInput.set("あ".repeat(22) + "確認" + space + "[que" + space + "ren]");
    assert.match(ui.lintScoreBox.innerHTML, /^PASS · Flow Score 92\//);
    assert.match(ui.lintIssues.innerHTML, /LOW_TRILINGUAL_DENSITY/);
    assert.doesNotMatch(ui.lintIssues.innerHTML, /SHINJITAI_UNANNOTATED_KANGO/);
    ui.lintInput.set("訳[" + space + "yì" + space + "]す。");
    assert.match(ui.lintScoreBox.innerHTML, /^PASS · Flow Score 100\//);
    ui.lintInput.set(space);
    assert.match(ui.lintIssues.innerHTML, /EMPTY_INPUT/);
  }
  ui.lintInput.set("\uFEFF" + "あ".repeat(24));
  assert.match(ui.lintScoreBox.innerHTML, /^PASS · Flow Score 92\//);
  ui.lintInput.set("あ".repeat(22) + "确认\uFEFF[queren]");
  assert.match(ui.lintScoreBox.innerHTML, /^PASS · Flow Score 100\//);
});

test("the 一日 hint explains both readings only for the standalone input", () => {
  const ui = studio();
  assert.equal(ui.dayReadingHint.hidden, true);
  for (const text of ["四月一日中に確認します。", "一日中雨でした。", "一日。", "今日", "\uFEFF一日", "  ", ""]) {
    ui.inputJa.set(" 一日\u3000");
    assert.equal(ui.dayReadingHint.hidden, false);
    ui.inputJa.set(text);
    assert.equal(ui.dayReadingHint.hidden, true, text);
  }
  ui.inputJa.set("\u0085一日\n");
  assert.equal(ui.dayReadingHint.hidden, false);
  const hint = html.match(/role="status" aria-atomic="true">\s*<div id="dayReadingHint"[^>]*hidden>([\s\S]*?)<\/div>/);
  assert.ok(hint);
  assert.match(hint[1], /ついたち.*每月一号.*first day of the month/i);
  assert.match(hint[1], /いちにち.*一天.*one day/i);
});

test("the 一日 hint does not change copies, speech or SSML", () => {
  const ui = studio([localVoice("ja-JP")]);
  ui.inputJa.set("一日");
  assert.equal(ui.dayReadingHint.hidden, false);
  assert.equal(ui.spokenOutput.textContent, "Spoken teleprompter:\nついたち");
  assert.match(ui.ssmlOutput.textContent, /ja-JP">ついたち<\/lang>/);
  assert.doesNotMatch(ui.ssmlOutput.textContent, /いちにち/);
  ui.btnCopyNatural.click();
  ui.btnCopySpoken.click();
  ui.btnCopySSML.click();
  assert.deepEqual(ui.copied, ["一日", "ついたち", ui.ssmlOutput.textContent]);
  ui.btnSpeak.click();
  assert.deepEqual(ui.spoken.map(u => [u.lang, u.text]), [["ja-JP", "ついたち"]]);
});
