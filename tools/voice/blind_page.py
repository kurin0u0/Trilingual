#!/usr/bin/env python3
"""Build a standalone, offline listening questionnaire using only Python stdlib."""
import array
import base64
import io
import json
import math
import sys
import wave


def embed(samples, rate=24000):
    """Store mono PCM as a metadata-free WAV plus peaks for the seek bar."""
    n = len(samples)
    if not n:
        raise ValueError("Empty audition clip.")
    data = array.array("h", samples)
    if sys.byteorder != "little":
        data.byteswap()
    output = io.BytesIO()
    with wave.open(output, "wb") as dest:
        dest.setparams((1, 2, rate, n, "NONE", "not compressed"))
        dest.writeframes(data.tobytes())
    bins = min(n, 180)
    edges = [n * k // bins for k in range(bins + 1)]
    peaks = [max(map(abs, samples[start:end])) for start, end in zip(edges, edges[1:])]
    top = max(peaks) or 1
    return dict(src="data:audio/wav;base64," + base64.b64encode(output.getvalue()).decode(),
                sec=n / rate, wave=[round(17 * math.sqrt(p / top)) for p in peaks])


def page(session, items):
    """Only anonymous IDs and embedded sounds reach the listener."""
    payload = json.dumps(dict(session=session, items=items),
                         ensure_ascii=True, separators=(',', ':')).replace('<', r'\u003c')
    return PAGE.replace('%%PAYLOAD%%', payload)


PAGE = r'''<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; media-src data:; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:">
<title>语音盲听 · Trilingual</title>
<style>
:root{--bg:#f5f6f6;--ink:#172c35;--muted:#576d76;--border:#dde4e6;--soft:#f3f6f6;--accent:#006e66;--tint:#e4f4ef;--paper:#fff;--wide:1072px;--rad:16px;--edge:clamp(16px,4vw,50px);color-scheme:light}
*{box-sizing:border-box}
html{scroll-padding-block:20px 96px}
body{margin:0;color:var(--ink);background:var(--bg);font-family:system-ui,"PingFang SC","Microsoft YaHei","Noto Sans CJK SC",sans-serif;font-size:14px;line-height:1.55;font-variant-numeric:tabular-nums}
h1,h2,p{margin:0}h1{font-size:20px}h2{font-size:16px}button,input,textarea{font:inherit;color:inherit}button,summary,label.choice,input[type=range]{cursor:pointer;touch-action:manipulation}
button,.button{background:var(--paper);display:inline-flex;align-items:center;justify-content:center;gap:7px;padding:0 16px;font-weight:600;min-height:40px;border:1px solid var(--border);border-radius:10px;white-space:nowrap;transition:background .15s,border-color .15s}
button:hover:enabled,.choice:hover span{border-color:#92b3b1;background:#f1f9f7}
button:disabled{opacity:.48;cursor:default}
button.solid{background:var(--ink);border-color:var(--ink);color:white}
button.solid:hover{background:#294753;border-color:#294753}
button.go,.choice input:checked+span{color:white;background:var(--accent);border-color:var(--accent)}
button.go:enabled:hover{background:#005952}
button.flat{background:none;border:0;color:var(--muted);padding:0 8px}
button.flat:hover:enabled{color:var(--accent);background:#e9f4f2}
svg.icon{width:18px;height:18px;flex:none;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
:focus-visible,.choice input:focus-visible+span{outline:3px solid #2878bf;outline-offset:3px}
.vh,.choice input{position:absolute;width:1px;height:1px;clip-path:inset(50%);overflow:hidden;white-space:nowrap}
.inner,main{max-width:calc(var(--wide) + 2 * var(--edge));margin:auto;padding-inline:var(--edge)}
header{border-bottom:1px solid var(--border);background:var(--paper)}
header .inner,.line,.brand,.tools,.count,.group,.legend,.save,.navbuttons,.notehead{display:flex;align-items:center}
header .inner,.line,.count{justify-content:space-between;gap:12px}
header .inner{min-height:72px}.brand{gap:12px}.mark{color:var(--accent);width:32px;height:32px}
.phase{color:var(--muted);border-left:1px solid #cfdadc;padding-left:14px;font-size:13px}
.tools{gap:20px}.save{font-size:13px;color:var(--muted);gap:5px}.save .icon{color:var(--accent);width:16px}
main{display:grid;grid-template-columns:232px minmax(0,1fr);gap:24px;padding-top:26px;padding-bottom:28px}
.panel{border-radius:var(--rad);border:1px solid var(--border);background:var(--paper);box-shadow:0 2px 4px rgba(14,45,53,.018)}
aside{align-self:start;position:sticky;top:22px}.panel.progress{padding:20px}
.count strong{font-size:16px}.count span{font-size:13px;color:var(--muted)}#done{color:var(--accent);font-size:16px}
.meter{background:#e9eeef;border-radius:5px;margin-top:13px;height:6px}
#bar{background:var(--accent);height:100%;border-radius:5px;transition:width .2s}
#grid{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:9px 6px;margin:22px 0 16px}
#grid button{font-size:13px;border:1px solid transparent;background:var(--soft);min-height:34px;border-radius:8px;font-weight:500;padding:0;position:relative}
#grid button.ok{color:#016057;background:var(--tint)}
#grid button:hover{border-color:var(--accent)}
#grid button[aria-current]{color:white;background:var(--ink)}
.legend{font-size:12px;gap:13px;color:var(--muted)}
.legend span{display:inline-flex;align-items:center;gap:5px}
.legend span:before{content:"";display:inline-block;width:10px;height:10px;border-radius:3px;background:#ebefef}
.legend span:first-child:before{background:var(--ink)}.legend span:nth-child(2):before{background:#c6ebe0}
#skip{margin-top:19px;width:100%;font-size:13px;min-height:38px}
.tip{color:var(--muted);font-size:13px;line-height:1.8;padding:18px 6px;display:flex;gap:8px;align-items:flex-start}
.tip .icon{margin-top:3px}
#expand,.mob{display:none}
.question{min-width:0}
section.panel{padding:18px 24px;margin-bottom:16px}
.group{gap:10px}
.group h2{font-size:20px;letter-spacing:.02em}
#pair{color:var(--accent);border-color:#c6dedb;background:#f1faf7;font-size:14px;min-height:38px}
#pair:hover{background:#def5ed}
#players{margin-top:10px}
.track{display:grid;grid-template-columns:26px 42px 1fr 91px 38px;align-items:center;gap:14px;padding:11px 0}
.track+.track{border-top:1px solid #edf0f1;padding-bottom:2px}
.letter{font-weight:700;font-size:20px;text-align:center}
.play{border-radius:50%;padding:0;height:42px;width:42px}
.play .icon{width:21px;height:21px}
.play[aria-pressed="true"]{background:var(--accent);border-color:var(--accent)}
.time{font-variant-numeric:tabular-nums;font-size:13px;white-space:nowrap;color:var(--muted);text-align:right}
.waveform{position:relative;height:42px;min-width:0;--p:0%}
.wave{position:absolute;left:0;top:3px;width:100%;height:36px;color:#90a6ae;pointer-events:none}
.wave .heard{color:var(--accent);clip-path:inset(0 calc(100% - var(--p)) 0 0)}
.waveform input{position:absolute;inset:0;margin:0;opacity:0;width:100%;height:100%;z-index:2}
.waveform:focus-within{outline:2px solid var(--accent);outline-offset:2px}
.waveform:after{content:"";position:absolute;width:2px;height:90%;top:5%;border-radius:2px;background:var(--accent);left:var(--p);transform:translateX(-1px);pointer-events:none}
.hint{font-size:13px;color:var(--muted);font-weight:400}
#scores{margin-top:10px}
.row{display:grid;grid-template-columns:minmax(230px,2.45fr) repeat(4,minmax(0,1fr));align-items:center;gap:8px;padding:8px 0}
.row:last-child{border-top:1px solid #e8eeee;margin-top:6px;padding:14px 0 2px}
.row b{font-size:15px}.row .hint{font-size:12px;line-height:1.5}
.choice{position:relative}
.choice span{background:#fafbfc;width:100%;min-height:39px;font-weight:550;padding:0 4px;font-size:14px}
.notehead{gap:12px;flex-wrap:wrap}.fields{margin:14px 0 7px;display:grid;grid-template-columns:1fr 1fr;gap:14px}
.field{display:flex;flex-direction:column;gap:6px;min-width:0}
.field span{font-size:13px;font-weight:600}
textarea{border:1px solid #d6dfe2;width:100%;border-radius:9px;padding:9px 12px;background:#fbfcfc;display:block;resize:vertical;min-height:54px;font-size:14px;line-height:1.55}
textarea::placeholder{color:#637982}
textarea:focus{background:#fff;outline:2px solid var(--accent);outline-offset:0}
details{padding-top:2px;font-size:13px}
summary{display:inline-flex;align-items:center;gap:6px;list-style:none;color:var(--accent);font-weight:600;min-height:30px}
summary::-webkit-details-marker{display:none}
summary:before{content:"+";font-size:18px;font-weight:400;line-height:1}
details[open] summary:before{content:"−"}
details textarea{margin-top:6px}
section.last{margin-bottom:0;padding-bottom:12px}
footer{position:sticky;bottom:0;display:flex;align-items:center;justify-content:space-between;gap:8px;padding:16px 0 max(14px,env(safe-area-inset-bottom));background:var(--bg);z-index:4}
.navbuttons{gap:10px}.navbuttons button{min-width:108px;min-height:44px}
#ratingState{color:var(--muted);font-size:13px}
#notify{position:fixed;bottom:88px;left:50%;transform:translateX(-50%);background:var(--ink);color:white;padding:12px 20px;box-shadow:0 2px 12px #0002;max-width:90vw;width:max-content;z-index:9;border-radius:10px}
#notify:empty{display:none}
@media(max-width:980px){
  :root{--edge:22px}main{grid-template-columns:200px minmax(0,1fr);gap:16px}
  .panel.progress{padding:15px}#grid{gap:7px 5px}.legend{gap:7px}
  section.panel{padding-inline:18px}.row{grid-template-columns:minmax(190px,2.25fr) repeat(4,minmax(61px,1fr));gap:6px}
  .track{gap:10px;grid-template-columns:20px 42px 1fr 86px 34px}
}
@media(max-width:790px){
  :root{--edge:16px}main{display:block;padding-top:15px;padding-bottom:0}aside{position:static;margin-bottom:12px}
  .tip,.phase{display:none}.panel.progress{padding:12px 16px}.count{justify-content:flex-start;gap:10px}
  .count strong,.count #done{font-size:14px}#expand{display:inline-flex;margin-left:auto;font-size:13px;min-height:32px;padding:0}
  #expand[aria-expanded="true"] svg{transform:rotate(180deg)}
  #jump:not(.open){display:none}#grid button{min-height:40px}#grid{grid-template-columns:repeat(6,minmax(0,1fr));gap:7px;margin:14px 0}
  .meter{margin-top:7px;height:5px}#skip{margin-top:12px}
  header .inner{min-height:62px}.brand{gap:7px}.mark{width:27px;height:27px}h1{font-size:18px}
  .tools{gap:12px}#export{font-size:13px;padding:0 12px;min-height:38px}.save{font-size:12px}
  .group h2{font-size:18px}section.panel{margin-bottom:12px}section.last{margin-bottom:0}
  textarea{font-size:16px}footer{padding-top:12px}
}
@media(max-width:575px){
  :root{--edge:12px;--rad:13px}.wide{display:none}.mob{display:inline-flex}.save{white-space:nowrap}.save .icon{display:none}
  #export{padding:0 10px;gap:5px}.tools{gap:9px}.panel.progress{padding:7px 14px 12px}.meter{margin-top:4px}
  section.panel{padding:14px}#pair{padding:0 10px;min-height:40px;font-size:13px}
  .track{gap:8px;grid-template-columns:16px 40px minmax(0,1fr) 48px 30px;padding:8px 0}
  .track .play{width:40px;height:40px}.letter{font-size:17px}.time{white-space:normal;line-height:1.35;font-size:12px}.time span{display:block}
  .track button.flat{padding:0;min-width:30px}#players{margin-top:4px}
  #scores{margin-top:3px}.row,.row:last-child{grid-template-columns:repeat(4,1fr);padding:9px 0 5px;gap:6px;margin-top:0;border:0}
  .row .desc{grid-column:1/-1;display:flex;align-items:baseline;gap:8px;flex-wrap:wrap}
  .row b{font-size:14px}.choice span{min-height:40px;font-size:13px}
  .hint{font-size:12px}.fields{grid-template-columns:1fr;gap:10px;margin-top:12px}.notehead{gap:5px 10px}
  .navbuttons{gap:6px}.navbuttons button{padding:0 10px;min-width:86px;gap:3px}#ratingState{font-size:12px}
}
@media(max-width:360px){.tools{gap:5px}.brand{gap:4px}.mark{width:21px}.row .desc{gap:1px 6px}.navbuttons button{min-width:70px;padding:0 6px}.track{gap:5px}.line{gap:5px}}
@media(prefers-reduced-motion:reduce){*{transition:none!important}}
@media(forced-colors:active){.choice input:checked+span,#grid button[aria-current]{outline:3px solid Highlight}.choice input:checked+span:before{content:"✓"}}
</style>
</head>
<body>
<svg aria-hidden="true" style="position:absolute;width:0;height:0" xmlns="http://www.w3.org/2000/svg">
<defs>
<symbol id="download" viewBox="0 0 24 24"><path d="M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5"/></symbol>
<symbol id="headphones" viewBox="0 0 24 24"><path d="M3 15v-3a9 9 0 0 1 18 0v3"/><rect x="3" y="12" width="5" height="8" rx="2"/><rect x="16" y="12" width="5" height="8" rx="2"/></symbol>
<symbol id="check" viewBox="0 0 24 24"><path d="m5 12 5 5L20 6"/></symbol>
<symbol id="chevron" viewBox="0 0 24 24"><path d="m6 9 6 6 6-6"/></symbol>
<symbol id="left" viewBox="0 0 24 24"><path d="m14 6-6 6 6 6"/></symbol>
<symbol id="right" viewBox="0 0 24 24"><path d="m10 6 6 6-6 6"/></symbol>
<symbol id="start" viewBox="0 0 24 24"><path d="M7 5v14l12-7Z" fill="currentColor"/></symbol>
<symbol id="pause" viewBox="0 0 24 24"><path d="M8 5v14M16 5v14" stroke-width="4"/></symbol>
<symbol id="stop" viewBox="0 0 24 24"><rect x="6" y="6" width="12" height="12" rx="1" fill="currentColor"/></symbol>
<symbol id="replay" viewBox="0 0 24 24"><path d="M4 10a8 8 0 1 1 1 7M4 4v6h6"/></symbol>
</defs></svg>
<header><div class="inner">
<div class="brand">
<svg class="mark" viewBox="0 0 32 32" aria-hidden="true"><path d="M3 13v6M9.5 7v18M16 3v26M22.5 10v12M29 14v4" stroke="currentColor" stroke-width="3.7" stroke-linecap="round"/></svg>
<h1>语音盲听</h1><span class="phase">三语对照</span></div>
<div class="tools"><span class="save" id="save"></span>
<button class="solid" id="export" title="导出全部答题记录为 JSON"><svg class="icon" aria-hidden="true"><use href="#download"/></svg>导出答卷</button>
</div></div></header>
<main>
<aside>
<div class="panel progress">
<div class="count"><strong>已完成</strong><span><b id="done">0</b> / <span id="total"></span> 组</span>
<button id="expand" class="flat" aria-controls="jump" aria-expanded="false">题号<svg class="icon" aria-hidden="true"><use href="#chevron"/></svg></button></div>
<div class="meter"><div id="bar"></div></div>
<nav id="jump" aria-label="选择题组">
<div id="grid"></div>
<div class="legend"><span>当前</span><span>已完成</span><span>未完成</span></div>
<button id="skip">跳到未完成组<svg class="icon" aria-hidden="true"><use href="#right"/></svg></button>
</nav></div>
<p class="tip"><svg class="icon" aria-hidden="true"><use href="#headphones"/></svg>建议戴上耳机，用相同音量比较两段语音。可反复播放。</p>
</aside>
<div class="question">
<section class="panel" aria-labelledby="position">
<div class="line"><div class="group"><h2 id="position" tabindex="-1" aria-live="polite"></h2></div><button id="pair"></button></div>
<div id="players"></div>
</section>
<section class="panel" aria-labelledby="compare">
<div class="line"><h2 id="compare">听感比较</h2><span class="hint">每项选出表现更好的一段</span></div>
<div id="scores"></div>
</section>
<section class="panel last" aria-labelledby="transcribe">
<div class="notehead"><h2 id="transcribe">听到的内容</h2><span class="hint">选填，可写整句、关键词或否定词</span></div>
<div class="fields">
<label class="field"><span>语音 A</span><textarea id="heardA" rows="2" placeholder="你在 A 中听到了什么？" spellcheck="false"></textarea></label>
<label class="field"><span>语音 B</span><textarea id="heardB" rows="2" placeholder="你在 B 中听到了什么？" spellcheck="false"></textarea></label>
</div>
<details id="noteBox"><summary>补充备注</summary>
<textarea id="notes" aria-label="补充备注" rows="2" placeholder="其他听感或不确定的地方" spellcheck="false"></textarea></details>
</section>
<footer><span id="ratingState" aria-live="polite"></span>
<div class="navbuttons"><button id="prev"><svg class="icon" aria-hidden="true"><use href="#left"/></svg>上一组</button><button class="go" id="next"></button></div>
</footer>
</div></main>
<div id="notify" role="status"></div>
<script id="data" type="application/json">%%PAYLOAD%%</script>
<script>
'use strict';
const $=id=>document.getElementById(id);
const {session,items}=JSON.parse($('data').textContent);
$('data').remove();
const key='blind-listen-v1:'+session;
const icon=name=>'<svg aria-hidden="true" class="icon"><use href="#'+name+'"/></svg>';
const criteria=[
  ['voice','音色一致性','切换语言时像不像同一个人'],
  ['flow','语调衔接','切换语言时语调是否自然'],
  ['pause','停顿','停顿的位置和时长是否合适'],
  ['overall','整体偏好','综合来看，你更喜欢哪一段']
];
const options={A:'A', B:'B', tie:'差不多', unsure:'听不准'};
const fields=['heardA','heardB','notes'];
let index=0, restored=false, unsaved=false, timer, pairing=false;
const answers=items.map(({id})=>({id,voice:'',flow:'',pause:'',overall:'',heardA:'',heardB:'',notes:''}));
function notify(msg){
  clearTimeout(timer);
  $('notify').textContent=msg;
  timer=setTimeout(()=>$('notify').textContent='',3200);
}
try {
  const stored=JSON.parse(localStorage.getItem(key));
  if(stored && stored.answers?.length===items.length && stored.answers.every((r,i)=>r.id===items[i].id)){
    for(const [i,a] of answers.entries()){
      const old=stored.answers[i];
      for(const [k] of criteria) if(Object.hasOwn(options,old[k])) a[k]=old[k];
      for(const k of fields) if(typeof old[k]==='string')a[k]=old[k];
    }
    if(Number.isInteger(stored.index) && items[stored.index])index=stored.index;
    restored=true;
  }
} catch {}
function save(){
  try {
    localStorage.setItem(key, JSON.stringify({answers,index}));
    $('save').innerHTML=icon('check')+'已存本机';
    unsaved=false;
  } catch {
    $('save').textContent='请及时导出';
    unsaved=true;
  }
}
window.addEventListener('beforeunload',e=>{if(unsaved){e.preventDefault();e.returnValue=true}});
function output(){
  const file=new Blob([JSON.stringify({session,answers},null,2)],{type:'application/json;charset=utf-8'});
  const a=document.createElement('a');
  a.href=URL.createObjectURL(file);
  a.download='blind-answers-'+new Date().toISOString().slice(0,19).replace(/[:T]/g,'-')+'.json';
  document.body.append(a);a.click();a.remove();
  setTimeout(()=>URL.revokeObjectURL(a.href),30000);
  unsaved=false;
  const n=answers.filter(complete).length;
  notify('已生成答卷，完成 '+n+' / '+items.length+' 组。请保留下载的 JSON 文件。');
}
$('export').onclick=output;
const number=n=>String(n).padStart(2,'0');
const time=n=>Math.floor(n/60)+':'+number(Math.floor(n%60));
const tracks=[];
function status(){
  $('pair').innerHTML=pairing?icon('stop')+'停止连播':icon('start')+'连播 A → B';
  for(const t of tracks){
    const playing=!t.audio.paused;
    t.btn.innerHTML=icon(playing?'pause':'start');
    t.btn.setAttribute('aria-label',(playing?'暂停 ':'播放 ')+t.name);
    t.btn.setAttribute('aria-pressed',String(playing));
  }
}
function stop(){
  pairing=false;
  for(const t of tracks)t.audio.pause();
  status();
}
function play(t,reset=false,both=false){
  for (const other of tracks) if(other!==t)other.audio.pause();
  if(reset || t.audio.ended || t.audio.currentTime>=t.sec)t.audio.currentTime=0;
  pairing=both;
  t.audio.play().catch(e=>{
    if(e.name!=='AbortError'){
      stop();
      notify('播放失败，请用浏览器打开此文件后重试。');
    }
  });
  status();
}
function paint(t){
  const pos=t.audio.currentTime||0;
  t.range.value=pos;
  t.range.setAttribute('aria-valuetext',pos.toFixed(1)+' 秒，共 '+t.sec.toFixed(1)+' 秒');
  t.wave.style.setProperty('--p',Math.min(100,100*pos/t.sec)+'%');
  t.time.innerHTML=time(pos)+' <span>/ '+time(t.sec)+'</span>';
}
function update(t){
  paint(t);
  if(!t.audio.paused)t.frame=requestAnimationFrame(()=>update(t));
}
for(const name of ['A','B']){
  const el=document.createElement('div');
  el.className='track';
  el.innerHTML='<span class="letter">'+name+'</span><button class="solid play"></button>'+
    '<div class="waveform"><svg class="wave" aria-hidden="true" preserveAspectRatio="none"></svg><input type="range" min="0" step="0.01" value="0" aria-label="语音 '+name+' 播放位置"></div>'+
    '<span class="time"></span><button class="flat" aria-label="重播 '+name+'" title="重播 '+name+'">'+icon('replay')+'</button>';
  $('players').append(el);
  const t={name,audio:new Audio(),btn:el.querySelector('.play'),range:el.querySelector('input'),wave:el.querySelector('.waveform'),time:el.querySelector('.time')};
  tracks.push(t);
  t.btn.onclick=()=>t.audio.paused?play(t):stop();
  el.querySelector('.flat').onclick=()=>play(t,true);
  t.range.oninput=()=>{
    if(tracks.some(o=>o!==t&&!o.audio.paused))stop();
    t.audio.currentTime=Number(t.range.value);
    paint(t);
  };
  t.audio.onplay=()=>{cancelAnimationFrame(t.frame);update(t);status()};
  t.audio.onpause=()=>{cancelAnimationFrame(t.frame);paint(t);status()};
  t.audio.onseeked=()=>paint(t);
  t.audio.onended=()=>{
    if(!t.audio.ended)return;
    if(pairing&&t===tracks[0])play(tracks[1],true,true);
    else {pairing=false;status()}
  };
}
$('pair').onclick=()=>{
  if(pairing){stop();return}
  tracks[1].audio.currentTime=0;
  play(tracks[0],true,true);
};
function loadMedia(t,media){
  const {sec,wave,src}=media;
  t.sec=sec;t.range.max=sec;
  t.audio.src=src;
  t.audio.load();
  const svg=t.wave.querySelector('svg');
  svg.setAttribute('viewBox','0 0 '+(wave.length*3)+' 36');
  const d=wave.map((h,i)=>'M'+(3*i+1.5)+' '+(18-h)+'v'+(2*h+0.1)).join('');
  const path=' stroke="currentColor" stroke-linecap="round" stroke-width="1.8" d="'+d+'"/>';
  svg.innerHTML='<path'+path+'<path class="heard"'+path;
  paint(t);
}
const inputs=[];
for(const [k,title,description] of criteria){
  const row=document.createElement('div');
  row.className='row';row.setAttribute('role','radiogroup');
  row.setAttribute('aria-labelledby','desc-'+k);
  row.innerHTML='<div class="desc" id="desc-'+k+'"><b>'+title+'</b><div class="hint">'+description+'</div></div>';
  for(const [value,label] of Object.entries(options)){
    const choice=document.createElement('label');
    choice.className='choice';
    choice.innerHTML='<input type="radio" name="'+k+'" value="'+value+'"><span class="button">'+label+'</span>';
    const input=choice.firstChild;
    input.onchange=()=>{answers[index][k]=value;save();progress()};
    inputs.push(input);
    row.append(choice);
  }
  $('scores').append(row);
}
for(const k of fields)$(k).oninput=()=>{answers[index][k]=$(k).value;save()};
const buttons=items.map((item,i)=>{
  const b=document.createElement('button');
  b.textContent=number(i+1);
  b.onclick=()=>show(i);
  $('grid').append(b);
  return b;
});
$('total').textContent=items.length;
const count=a=>criteria.filter(([k])=>a[k]).length;
const complete=a=>count(a)===criteria.length;
function progress(){
  const n=answers.filter(complete).length;
  $('done').textContent=n;
  $('bar').style.width=(100*n/items.length)+'%';
  buttons.forEach((b,i)=>{
    const ok=complete(answers[i]);
    b.classList.toggle('ok',ok);
    if(i===index)b.setAttribute('aria-current','step');else b.removeAttribute('aria-current');
    b.setAttribute('aria-label','第 '+(i+1)+' 组，'+(ok?'已完成':'未完成'));
  });
  $('skip').disabled=n===items.length;
  $('ratingState').textContent='本组已评 '+count(answers[index])+' / 4 项';
  $('prev').disabled=index===0;
  $('next').innerHTML=index<items.length-1?'下一组'+icon('right'):n===items.length?'导出答卷'+icon('download'):'查看未完成'+icon('right');
}
function expand(flag){
  $('expand').setAttribute('aria-expanded',String(flag));
  $('jump').classList.toggle('open',flag);
}
$('expand').onclick=()=>expand(!$('jump').classList.contains('open'));
function show(i,initial=false){
  stop();
  index=i;
  expand(false);
  $('position').textContent='第 '+number(index+1)+' 组';
  for(const t of tracks)loadMedia(t,items[index][t.name.toLowerCase()]);
  for(const radio of inputs)radio.checked=answers[index][radio.name]===radio.value;
  for(const k of fields)$(k).value=answers[index][k];
  $('noteBox').open=!!answers[index].notes;
  progress();save();
  if(!initial){
    window.scrollTo(0,0);
    $('position').focus({preventScroll:true});
  }
}
function skip(){
  for(let k=1;k<=items.length;k++){
    const i=(index+k)%items.length;
    if(!complete(answers[i])){
      if(i===index)notify('只剩本组尚未评完。也可以直接导出答卷。');
      show(i);return;
    }
  }
  output();
}
$('skip').onclick=skip;
$('prev').onclick=()=>show(index-1);
$('next').onclick=()=>index<items.length-1?show(index+1):skip();
show(index,true);
if(restored)notify('已恢复本机保存的答题进度');
</script>
</body>
</html>
'''
