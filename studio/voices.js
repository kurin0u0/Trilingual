// Local speech only. The optional engine is supplied by the user, never fetched by Studio.
"use strict";

const voiceLabels = { "ja-JP": "Japanese", "zh-CN": "Mandarin", "en-US": "English" };

function findDeviceVoice(voices, lang) {
  const local = voices.filter(v => v.localService === true && v.lang);
  const tag = v => v.lang.toLowerCase().replace(/_/g, "-");
  const exact = local.find(v => tag(v) === lang.toLowerCase());
  if (exact) return exact;
  if (lang === "zh-CN") {
    // Hong Kong and Macau voices are often Cantonese, even when labelled "zh".
    return local.find(v => /^(?:zh|cmn)-hans(?:-cn)?$|^cmn-cn$/.test(tag(v)))
      || local.find(v => /^(?:zh|cmn)(?:-(?:hans|hant))?(?:-(?:cn|sg|tw))?$/.test(tag(v)));
  }
  return local.find(v => tag(v).split("-")[0] === lang.slice(0, 2));
}

// Only the byte-for-byte npm release of @echogarden/espeak-ng-emscripten@0.3.5
// may reach the decompressor or module loader. Never unpack user paths to disk.
async function loadVoicePack(file) {
  if (!window.crypto?.subtle || typeof DecompressionStream === "undefined") {
    throw new Error("Use a current browser on localhost to load eSpeak NG.");
  }
  const invalid = "Invalid voice pack. Select the original eSpeak NG 0.3.5 .tgz.";
  if (file.size !== 12528264) throw new Error(invalid);
  const bytes = await file.arrayBuffer();
  const hash = await crypto.subtle.digest("SHA-256", bytes);
  const hex = Array.from(new Uint8Array(hash), x => x.toString(16).padStart(2, "0")).join("");
  if (hex !== "6b0bac048e123de9a690e3fe79346ed377c18797e9b09c3e0d8761a3ac00abe6") {
    throw new Error(invalid);
  }

  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"));
  const tar = new Uint8Array(await new Response(stream).arrayBuffer());
  const field = (i, size) => new TextDecoder().decode(tar.subarray(i, i + size)).split("\0")[0];
  let code, data;
  for (let offset = 0; tar[offset];) {
    const name = field(offset, 100);
    const size = parseInt(field(offset + 124, 12), 8);
    offset += 512;
    if (name === "package/espeak-ng.js") code = tar.subarray(offset, offset + size);
    if (name === "package/espeak-ng.data") data = tar.buffer.slice(offset, offset + size);
    offset += Math.ceil(size / 512) * 512;
  }
  if (!code || !data) throw new Error(invalid);
  const url = URL.createObjectURL(new Blob([code], { type: "text/javascript" }));
  try {
    const { default: create } = await import(url);
    const module = await create({ getPreloadedPackage: () => data });
    const engine = new module.eSpeakNGWorker();
    for (const voice of ["ja", "cmn", "en-us"]) {
      if (engine.set_voice(voice) !== 0) throw new Error(invalid);
    }
    return engine;
  } finally {
    URL.revokeObjectURL(url);
  }
}

function synthesize(engine, context, seg, rate) {
  const voice = { "ja-JP": "ja", "zh-CN": "cmn", "en-US": "en-us" }[seg.lang];
  if (engine.set_voice(voice) !== 0) throw new Error("Voice unavailable");
  engine.set_rate(Math.round(150 * rate));
  const chunks = [];
  let length = 0;
  // eSpeak accepts control codes and inline speech markup. Pass plain text only.
  engine.synthesize(seg.text.replace(/[\x00-\x1f<>\[\]]/g, " "), pcm => {
    chunks.push(pcm);
    length += pcm.length;
  });
  const audio = context.createBuffer(1, length, engine.get_samplerate());
  const samples = audio.getChannelData(0);
  let i = 0;
  for (const chunk of chunks) for (const sample of chunk) samples[i++] = sample / 32768;
  if (!samples.some(x => x !== 0)) throw new Error("No audio");
  return audio;
}

// Keep browser utterances short without splitting surrogate pairs. SSML keeps
// the original, merged segments, including quotes and whitespace.
function speechChunks(segments) {
  const queue = [];
  for (const seg of segments) {
    const chars = Array.from(seg.text);
    // Space alone must not highlight a token across a chunk boundary.
    const ids = [];
    for (const piece of seg.pieces) {
      for (const ch of piece.text) ids.push(/\s/.test(ch) ? null : piece.id);
    }
    for (let start = 0; start < chars.length;) {
      let end = Math.min(start + 80, chars.length);
      if (end < chars.length) {
        let boundary = end;
        while (boundary > start && !/[\s、。！？,.!?]/.test(chars[boundary - 1])) boundary--;
        if (boundary > start) end = boundary;
      }
      const text = chars.slice(start, end).join("");
      if (/[\p{L}\p{N}]/u.test(text)) {
        const indices = new Set(ids.slice(start, end));
        indices.delete(null);
        queue.push({ lang: seg.lang, text, indices });
      }
      start = end;
    }
  }
  return queue;
}

function createVoicePlayer() {
  const byId = id => document.getElementById(id);
  const status = byId("speechStatus");
  const mode = byId("voiceMode");
  const file = byId("voiceFile");
  const system = window.speechSynthesis;
  let engine, context, active, timeout;

  function deviceVoices() {
    try {
      return typeof SpeechSynthesisUtterance === "undefined" ? [] : system?.getVoices() || [];
    } catch { return []; }
  }
  function refresh() {
    const voices = deviceVoices();
    const missing = [], names = [];
    for (const [lang, label] of Object.entries(voiceLabels)) {
      const v = findDeviceVoice(voices, lang);
      if (!v) missing.push(label);
      names.push(label + " · " + (v ? v.name || v.lang : "missing"));
    }
    byId("voiceNames").textContent = names.join(" / ");
    byId("voiceSummary").textContent = mode.value === "pack" ? "eSpeak NG ready"
      : missing.length ? "Missing " + missing.join(", ") : "All three ready";
    if (!active) status.textContent = "";
  }

  function clearHighlight() {
    document.querySelectorAll(".speaking").forEach(el => el.classList.remove("speaking"));
  }
  function stop() {
    const old = active;
    active = null; // cancel() may itself trigger end/error.
    clearTimeout(timeout);
    clearHighlight();
    status.textContent = "";
    if (old?.source) old.source.stop();
    if (old?.utterance) {
      try { system.cancel(); } catch { status.textContent = "Device speech unavailable."; }
    }
  }

  function speak(segments, test = false) {
    stop();
    const usePack = mode.value === "pack";
    const voices = deviceVoices();
    const selected = new Map();
    if (usePack) {
      // eSpeak's Japanese dictionary expects kana. Keep the display and SSML intact.
      segments = segments.map(s => s.lang === "ja-JP"
        ? { ...s, text: s.text.replaceAll("下がった", "さがった") } : s);
      const unknown = segments.find(s => s.lang === "ja-JP" && /\p{Script=Han}/u.test(s.text));
      if (unknown) {
        status.textContent = "eSpeak NG needs kana for this Japanese text: " + unknown.text.slice(0, 50);
        return;
      }
    }
    const queue = speechChunks(segments);
    if (!queue.length) { status.textContent = "Enter some text to speak."; return; }
    if (!usePack) {
      for (const { lang } of queue) {
        if (!selected.has(lang)) selected.set(lang, findDeviceVoice(voices, lang));
      }
      const missing = Array.from(selected).filter(([, v]) => !v).map(([lang]) => lang);
      if (missing.length) {
        byId("voiceDetails").open = true;
        status.textContent = "No local voice available for " + missing.join(", ") +
          ". Retry after voices load, install device voices or load eSpeak NG.";
        return;
      }
    }
    let index = 0;
    function next() {
      clearTimeout(timeout);
      clearHighlight();
      const seg = queue[index++];
      if (!seg) {
        active = null;
        status.textContent = test ? "Test finished · Japanese → English → Japanese → Mandarin → Japanese" : "Finished";
        return;
      }
      const current = active = {};
      const rate = Number(byId("optRate").value) || 1;
      const start = () => {
        if (active !== current) return;
        status.textContent = (test ? "Test · " : "") + voiceLabels[seg.lang] +
          " · " + index + "/" + queue.length + " · " + seg.text;
        if (!test) for (const id of seg.indices) {
          document.querySelector(`#richOutput [data-idx="${id}"]`)?.classList.add("speaking");
        }
      };
      const end = () => { if (active === current) next(); };
      const fail = reason => {
        if (active !== current) return;
        stop();
        status.textContent = `Cannot speak ${seg.lang} (${reason}). Check your voices and retry.`;
      };
      timeout = setTimeout(() => fail("timeout"), 15000 + seg.text.length * 1200 / rate);
      try {
        if (usePack) {
          context ||= new AudioContext();
          context.resume().then(() => {
            if (active !== current) return;
            const source = context.createBufferSource();
            source.buffer = synthesize(engine, context, seg, rate);
            source.connect(context.destination);
            source.onended = end;
            source.start(context.currentTime + (index === 1 ? 0 : 0.06));
            current.source = source;
            start();
          }).catch(() => fail("audio unavailable"));
        } else {
          const u = current.utterance = new SpeechSynthesisUtterance(seg.text);
          u.voice = selected.get(seg.lang);
          u.lang = u.voice.lang.replace(/_/g, "-");
          u.rate = rate;
          u.onstart = start;
          u.onend = end;
          u.onerror = e => fail(e.error);
          system.speak(u);
        }
      } catch { fail("playback unavailable"); }
    }
    next();
  }

  file.addEventListener("change", async () => {
    const pack = file.files[0];
    if (!pack) return;
    stop();
    file.disabled = true;
    byId("packStatus").textContent = "Verifying eSpeak NG…";
    try {
      engine = await loadVoicePack(pack);
      stop();
      byId("packOption").disabled = false;
      mode.value = "pack";
      byId("packStatus").textContent = "eSpeak NG loaded for this tab. Press Test voices.";
      refresh();
    } catch (err) {
      byId("packStatus").textContent = err.message;
      file.disabled = false;
      file.value = "";
    }
  });
  mode.addEventListener("change", () => { stop(); refresh(); });
  system?.addEventListener?.("voiceschanged", refresh);
  window.addEventListener?.("pagehide", stop);
  refresh(); // Warm up async voice lists without playing anything.
  return { stop, speak };
}
