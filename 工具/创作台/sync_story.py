#!/usr/bin/env python3
"""Compile 《见仙·山门》 Single-Source Markdown scripts (M01-M06.md) into story.json, HTML, and production sheets."""

from __future__ import annotations

import argparse
from collections import deque
import json
from pathlib import Path
import re
import sys
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
STORY_DIR = ROOT / "故事" / "山门" / "新版"
STORY_JSON = STORY_DIR / "山门全篇.story.json"
STORY_HTML = STORY_DIR / "山门全篇.html"

ACT_FILE_RE = re.compile(r"^M(\d{2,})_(.+)\.md$")
ACT_HEADING_RE = re.compile(r"^#\s+M(\d+)\s*《([^》]+)》")
NODE_HEADING_RE = re.compile(r"^###\s+(节点|启瞳|互动|坏结局|结局)\s+`([a-z0-9._]+)`\s*[｜|·:-]\s*(.+?)\s*$")
META_BULLET_RE = re.compile(r"^-\s*\*\*(时空|出场|连戏|前置|备注|判词|当下|仙路|羁绊|暗涌|时限|环境|画面)\*\*[：:]\s*(.+?)\s*$")
PROMPT_RE = re.compile(r"^>\s*\*\*情境\*\*[：:]\s*(.+?)\s*$")
CHOICE_OPT_RE = re.compile(
    r"^-\s*(?:\[IF\s+([^\]]+)\]\s*)?\*\*选项\s*([A-Z0-9]+)\*\*[：:]\s*「([^」]+)」\s*→\s*`([a-z0-9._]+)`"
    r"(?:（写入\s*`([^`]+)`）)?\s*$"
)
EYE_OPT_RE = re.compile(
    r"^-\s*(?:\[IF\s+([^\]]+)\]\s*)?\*\*(启瞳|敛目)\*\*[：:]\s*「([^」]+)」\s*→\s*`([a-z0-9._]+)`"
    r"(?:（写入\s*`([^`]+)`）)?\s*$"
)
BEAT_START_RE = re.compile(r"^(\d+)\.\s*(.*)$")
DIALOGUE_RE = re.compile(r"^\s*-\s*(?:\[IF\s+([^\]]+)\]\s*)?\*\*([^*]+)\*\*[：:]\s*(.+?)\s*$")
VISUAL_RE = re.compile(r"^\s*(?:\[IF\s+([^\]]+)\]\s*)?(?:△\s*)?(.+?)\s*$")
JUMP_INLINE_RE = re.compile(r"^→\s*\*\*跳转\*\*[：:]\s*`([a-z0-9._]+)`\s*$")
JUMP_HEADER_RE = re.compile(r"^→\s*\*\*跳转\*\*[：:]?\s*$")
JUMP_COND_RE = re.compile(r"^\s*-\s*\[IF\s+([^\]]+)\]\s*→\s*`([a-z0-9._]+)`\s*$")
REWIND_RE = re.compile(r"^↺\s*\*\*回退\*\*[：:]\s*「([^」]+)」\s*→\s*`([a-z0-9._]+)`\s*$")
COND_ATOM_RE = re.compile(r"^([a-zA-Z0-9_]+)\s*(==|!=)\s*([a-zA-Z0-9_]+)$")

KIND_MAP = {
    "节点": "scene",
    "启瞳": "active_eye",
    "互动": "choice",
    "坏结局": "bad_end",
    "结局": "end",
}

HTML_SHELL_PREFIX = """<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>见仙 · 山门 v5.0 全篇联玩</title><style>
*{box-sizing:border-box}
body{background:#14171d;color:#e9e5db;font:17px/1.8 system-ui,-apple-system,"Microsoft YaHei",sans-serif;margin:0;display:flex;min-height:100vh}
aside{width:310px;flex-shrink:0;background:#1b1f27;border-right:1px solid #2d3442;display:flex;flex-direction:column;height:100vh;position:sticky;top:0;z-index:20;transition:margin-left .2s ease}
body.hide-toc aside{margin-left:-310px}
.toc-head{padding:14px 14px 10px;border-bottom:1px solid #2b3240;background:#181c24}
.toc-brand{font-size:15px;font-weight:700;color:#e5bf83;display:flex;justify-content:space-between;align-items:center;margin-bottom:8px}
.toc-search{width:100%;background:#12151b;color:#e9e5db;border:1px solid #394252;border-radius:6px;padding:6px 10px;font-size:13px;outline:none}
.toc-search:focus{border-color:#d4a44c}
.act-tabs{display:flex;gap:4px;flex-wrap:wrap;margin-top:8px}
.act-tab{padding:2px 8px;font-size:12px;border-radius:4px;background:#262c38;border:1px solid #3a4354;color:#b6aea1;margin:0;cursor:pointer}
.act-tab.active,.act-tab:hover{background:#3d311c;border-color:#d4a44c;color:#f5d99e}
.toc-list{flex:1;overflow-y:auto;padding:8px 10px 24px}
.toc-act-title{font-size:12px;font-weight:700;color:#9aa3b2;padding:10px 6px 4px;letter-spacing:.5px;border-bottom:1px solid #262c37;margin-bottom:4px}
.toc-item{display:flex;align-items:center;gap:7px;width:100%;padding:6px 8px;margin:2px 0;border-radius:6px;background:transparent;border:1px solid transparent;color:#cfc9bc;font-size:13.5px;line-height:1.4;text-align:left;cursor:pointer}
.toc-item:hover{background:#252b36;border-color:#384152}
.toc-item.active{background:#332917;border-color:#d4a44c;color:#fbe5b6;font-weight:600}
.toc-item.visited .toc-name::after{content:" ✓";color:#7fa87f;font-size:11px;font-weight:400}
.badge{font-size:11px;padding:1px 5px;border-radius:4px;flex-shrink:0;font-weight:600}
.b-scene{background:#28313e;color:#9db2ce}
.b-active_eye{background:#463312;color:#f3c368;border:1px solid #8a6523}
.b-choice{background:#2a382f;color:#93cfa6}
.b-bad_end{background:#422124;color:#e88c92}
.b-end{background:#3b2c44;color:#dbb0f2}
.toc-name{flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.toc-id{font-size:11px;color:#788191;font-family:ui-monospace,Consolas,monospace}
.workspace{flex:1;min-width:0;display:flex;flex-direction:column}
main{width:100%;max-width:840px;margin:0 auto;padding:22px 28px 48px}
header{display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;color:#b6aea1;font-size:14px;padding-bottom:12px;border-bottom:1px solid #262c37}
.toolbar{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
h1{font-size:26px;margin:16px 0 6px;color:#f2ede2}
h2{font-size:21px;margin:12px 0 8px;color:#ebd3a7}
.node-meta-bar{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin:6px 0 12px;font-size:13px;color:#9ea6b4}
.node-code{font-family:ui-monospace,Consolas,monospace;background:#222731;padding:2px 7px;border-radius:4px;color:#c8b28a}
.variant-bar{background:#1e232d;border:1px solid #323b4b;border-radius:8px;padding:8px 12px;margin:8px 0 14px;font-size:13px;display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.variant-select{background:#13171e;color:#f0dfbc;border:1px solid #596579;border-radius:5px;padding:4px 8px;font-size:13px;max-width:100%}
.setting{color:#b6aea1;font-size:14.5px;margin-bottom:8px}
.beat-divider{font-size:12px;color:#8d96a5;margin:18px 0 4px;font-weight:600}
.visual{color:#d7cebb;background:#222730;border-left:3px solid #b79c6d;padding:13px 15px;margin:12px 0;white-space:pre-wrap;border-radius:0 6px 6px 0}
.eye-box{background:linear-gradient(145deg,#252015,#1b1f27);border:1.5px solid #d4a44c;border-radius:10px;padding:16px;margin:16px 0;box-shadow:0 0 22px rgba(212,164,76,.18)}
.eye-env{color:#e6c27a;font-size:14px;margin-bottom:8px}
.timer-track{height:6px;background:#313744;border-radius:4px;overflow:hidden;margin:12px 0 6px}
.timer-fill{height:100%;background:linear-gradient(90deg,#e8bd6b,#c87d28);width:100%;transition:width .05s linear}
.timer-label{font-size:13px;color:#d6b980;display:flex;justify-content:space-between}
.line{margin:11px 0;padding-left:2px}
.speaker{color:#e5bf83;font-weight:bold}
button{font:inherit;color:#e9e5db;background:#2d3542;border:1px solid #5c6778;border-radius:8px;padding:10px 15px;cursor:pointer;margin:6px 0;text-align:left}
button:hover{background:#3c4758}
button:disabled{opacity:.42;cursor:default}
.btn-eye{background:linear-gradient(90deg,#4a3714,#332610);border:1.5px solid #e0ad4e;color:#f8e3b4;font-weight:600;box-shadow:0 0 14px rgba(224,173,78,.24)}
.btn-eye:hover{background:linear-gradient(90deg,#5c4519,#423114)}
.btn-mini{padding:4px 10px;font-size:13px;margin:0;border-radius:6px}
.btn-mini.on{background:#3c3019;border-color:#d4a44c;color:#f7dfa8}
.options{margin-top:14px}
.options button{display:block;width:100%}
nav{display:flex;gap:10px;flex-wrap:wrap;margin-top:18px;padding-top:12px;border-top:1px solid #262c37}
small{color:#9ca3af}
dt{color:#e5bf83;margin-top:12px;font-weight:bold}
dd{margin-left:0}
#progress{font-size:13px;color:#b6aea1}
.backdrop{display:none}
@media(max-width:900px){
  aside{position:fixed;left:0;top:0;bottom:0;box-shadow:6px 0 24px rgba(0,0,0,.5)}
  body.hide-toc aside{margin-left:-320px}
  body:not(.hide-toc) .backdrop{display:block;position:fixed;inset:0;background:rgba(0,0,0,.5);z-index:15}
  main{padding:16px}
}
</style><body>
<aside id="sidebar">
  <div class="toc-head">
    <div class="toc-brand"><span>📜 分幕与场次目录</span><button id="close-toc" class="btn-mini" title="收起目录">✕</button></div>
    <input id="toc-search" class="toc-search" type="search" placeholder="搜索场次标题或节点 ID (如 m02.trial)…">
    <div id="act-tabs" class="act-tabs"></div>
  </div>
  <div id="toc-list" class="toc-list"></div>
</aside>
<div id="backdrop" class="backdrop"></div>
<div class="workspace"><main>
  <header>
    <div class="toolbar">
      <button id="toggle-toc" class="btn-mini on">☰ 章节目录</button>
      <span>见仙 · 山门 v5.0</span>
    </div>
    <div class="toolbar">
      <button id="toggle-full" class="btn-mini" title="切换整场一次展开或逐段点击">📖 整场展开：关</button>
      <button id="toggle-timer" class="btn-mini"></button>
      <span id="progress"></span>
    </div>
  </header>
  <h1 id="title"></h1>
  <div id="meta-bar" class="node-meta-bar"></div>
  <div id="variant-bar" class="variant-bar" style="display:none"></div>
  <div id="body"></div>
  <div class="options" id="options"></div>
  <nav>
    <button id="back">← 上一段</button>
    <button id="prev-node">上一场</button>
    <button id="next-node">下一场</button>
    <button id="restart">从头开始</button>
  </nav>
  <small style="display:block;margin-top:12px">自动保存阅读进度（刷新不丢失） · 支持左侧目录跳读、同场多分支变体切换与键盘 ← → 翻页</small>
</main></div>
<script>const story="""

HTML_SHELL_MID = """;const toc="""

HTML_SHELL_SUFFIX = """;
const SAVE_KEY="beyondsight_shanmen_reader_v5";
const BADGE_TEXT={scene:"剧情",active_eye:"👁️启瞳",choice:"◆抉择",bad_end:"☠坏结局",end:"★主结局"};
const TAG_NAMES={given:"白日献符",hidden:"袖藏残符",trace:"查兽栏线",herb:"护药圃线",flag_night_route_yes:"摸清暗道",flag_night_route_no:"当场抓贼",expose:"北岸指穴",hide:"北岸敛目",safe:"严家轻视",warn:"严家盯防",fatal:"灭口死局",saved:"周野保手",crippled:"周野废手",pei_pact_yes:"问剑暗盟",pei_pact_no:"未结剑盟",solid:"夺芝有丹",none:"无芝缺丹",solo:"孤剑三连",pei:"裴照雪线",qin:"秦晚线",su:"苏禾线",heart:"生死交心",secret:"藏天独潜",open:"开道渡人"};
const nodes=Object.fromEntries(story.nodes.map(n=>[n.id,n]));
const variantsBySource={};
for(const n of story.nodes){
  if(n.id.endsWith(".retry"))continue;
  const s=n.sourceNode||n.id;
  (variantsBySource[s]||(variantsBySource[s]=[])).push(n);
}
const tocIndexById=Object.fromEntries(toc.map((t,i)=>[t.id,i]));
let id=story.start,beat=0,trail=[],seen=new Set(),visitedSources=new Set(),autoTimer=true,fullScene=false,actFilter=0,searchQuery="",timerId=null;
const el=x=>document.getElementById(x);
function stopTimer(){if(timerId){clearInterval(timerId);timerId=null}}
function add(parent,tag,text,cls){const n=document.createElement(tag);if(text)n.textContent=text;if(cls)n.className=cls;parent.append(n);return n}
function formatVariantLabel(expId,srcId){
  if(expId===srcId)return "默认主线状态";
  const suffix=expId.slice(srcId.length+1);
  if(!suffix)return "默认主线状态";
  const parts=suffix.split(".");
  return parts.map((p,i)=>p==="ally"?(i>0&&["pei","qin","su"].includes(parts[i-1])?"共犯同盟":"守剑结义"):(TAG_NAMES[p]||p)).join(" · ");
}
function pickBestVariant(srcId){
  const list=variantsBySource[srcId];
  if(!list||!list.length)return nodes[srcId]?srcId:story.start;
  if(list.length===1)return list[0].id;
  const cur=nodes[id];
  const curParts=cur&&cur.sourceNode?new Set(cur.id.slice(cur.sourceNode.length+1).split(".").filter(Boolean)):new Set();
  let best=list[0],bestScore=-1;
  for(const cand of list){
    const parts=cand.id.slice(srcId.length+1).split(".").filter(Boolean);
    let score=0;
    for(const p of parts)if(curParts.has(p))score+=2;
    if(score>bestScore){bestScore=score;best=cand;}
  }
  return best.id;
}
function saveState(){
  try{
    const cur=nodes[id];
    localStorage.setItem(SAVE_KEY,JSON.stringify({id,sourceNode:cur?cur.sourceNode:id,beat,autoTimer,fullScene,seen:[...seen],visited:[...visitedSources]}));
    if(cur&&cur.sourceNode)history.replaceState(null,"","#"+cur.sourceNode);
  }catch(e){}
}
function loadState(){
  try{
    const raw=localStorage.getItem(SAVE_KEY);
    if(raw){
      const s=JSON.parse(raw);
      if(typeof s.autoTimer==="boolean")autoTimer=s.autoTimer;
      if(typeof s.fullScene==="boolean")fullScene=s.fullScene;
      if(Array.isArray(s.seen))seen=new Set(s.seen);
      if(Array.isArray(s.visited))visitedSources=new Set(s.visited);
      if(s.id&&nodes[s.id]){id=s.id;beat=s.beat||0;}
      else if(s.sourceNode&&variantsBySource[s.sourceNode]){id=pickBestVariant(s.sourceNode);beat=0;}
    }
    const hash=decodeURIComponent((location.hash||"").replace(/^#/,"")).trim();
    if(hash){
      if(nodes[hash]){id=hash;beat=0;}
      else if(variantsBySource[hash]){id=pickBestVariant(hash);beat=0;}
    }
    const n=nodes[id];
    if(n&&n.beats&&beat>=n.beats.length)beat=0;
  }catch(e){}
}
function buildActTabs(){
  const box=el("act-tabs");
  box.replaceChildren();
  const allBtn=add(box,"button","全部","act-tab"+(actFilter===0?" active":""));
  allBtn.onclick=()=>{actFilter=0;buildActTabs();renderToc();};
  for(const a of story.acts){
    const b=add(box,"button","M"+a.id,"act-tab"+(actFilter===a.id?" active":""));
    b.title="第"+a.id+"幕 · "+a.title;
    b.onclick=()=>{
      actFilter=actFilter===a.id?0:a.id;
      buildActTabs();
      renderToc();
    };
  }
}
function renderToc(){
  const box=el("toc-list");
  box.replaceChildren();
  const curSrc=nodes[id]?nodes[id].sourceNode:id;
  const q=searchQuery.toLowerCase();
  let lastAct=-1;
  for(const item of toc){
    if(actFilter!==0&&item.act!==actFilter)continue;
    if(q&&!item.title.toLowerCase().includes(q)&&!item.id.toLowerCase().includes(q))continue;
    if(item.act!==lastAct){
      lastAct=item.act;
      const actObj=story.acts.find(a=>a.id===item.act);
      add(box,"div","第 "+item.act+" 幕 · "+(actObj?actObj.title:""),"toc-act-title");
    }
    const row=add(box,"button","","toc-item"+(item.id===curSrc?" active":"")+(visitedSources.has(item.id)?" visited":""));
    row.dataset.src=item.id;
    add(row,"span",BADGE_TEXT[item.kind]||"节点","badge b-"+item.kind);
    add(row,"span",item.title,"toc-name");
    add(row,"span",item.id.replace(/^m0\\d\\./,""),"toc-id");
    row.onclick=()=>{
      jumpToSource(item.id);
      if(window.innerWidth<=900)document.body.classList.add("hide-toc");
    };
  }
  const activeEl=box.querySelector(".toc-item.active");
  if(activeEl)activeEl.scrollIntoView({block:"nearest"});
}
function jumpToSource(srcId){
  stopTimer();
  const target=pickBestVariant(srcId);
  if(target!==id)trail.push({id,beat});
  id=target;beat=0;
  render();
}
function advance(next,nextBeat=0){
  stopTimer();
  trail.push({id,beat});
  id=next;beat=nextBeat;
  window.scrollTo({top:0,behavior:"instant"});
  render();
}
function btn(text,fn,cls){const n=add(el("options"),"button",text,cls);n.onclick=fn;return n}
function syncTopButtons(){
  el("toggle-timer").textContent=autoTimer?"⏱ 启瞳5s：开":"⏱ 启瞳5s：停";
  el("toggle-timer").classList.toggle("on",autoTimer);
  el("toggle-full").textContent=fullScene?"📖 整场展开：开":"📖 整场展开：关";
  el("toggle-full").classList.toggle("on",fullScene);
}
function renderBeatBlock(parent,b,idx,total,showHeader){
  if(showHeader)add(parent,"div","段落 "+(idx+1)+" / "+total,"beat-divider");
  if(b.visual)add(parent,"div",b.visual,"visual");
  for(const d of b.dialogue){
    const line=add(parent,"div","","line");
    add(line,"span",d.speaker+"：","speaker");
    add(line,"span",d.text);
  }
}
function render(){
  stopTimer();
  syncTopButtons();
  const n=nodes[id],body=el("body"),metaBar=el("meta-bar"),varBar=el("variant-bar");
  if(!n){id=story.start;beat=0;return render();}
  const curSrc=n.sourceNode||n.id;
  visitedSources.add(curSrc);
  body.replaceChildren();
  el("options").replaceChildren();
  metaBar.replaceChildren();
  varBar.replaceChildren();
  const totalEnds=story.nodes.filter(x=>x.type==="end").length;
  el("progress").textContent="主结局 "+seen.size+"/"+totalEnds;
  el("back").disabled=trail.length===0;
  const curTocIdx=tocIndexById[curSrc]??-1;
  el("prev-node").disabled=curTocIdx<=0;
  el("next-node").disabled=curTocIdx<0||curTocIdx>=toc.length-1;
  const actNum=n.act||(toc[curTocIdx]?toc[curTocIdx].act:6);
  const actObj=story.acts.find(a=>a.id===actNum);
  el("title").textContent=n.type==="end"?n.title:"第 "+actNum+" 幕 · "+(actObj?actObj.title:"");
  add(metaBar,"span","节点："+curSrc,"node-code");
  if(curTocIdx>=0)add(metaBar,"span","全剧进度 "+(curTocIdx+1)+" / "+toc.length);
  const vars=variantsBySource[curSrc]||[];
  if(vars.length>1){
    varBar.style.display="flex";
    add(varBar,"span","🔀 同场路线变体（"+vars.length+"）：");
    const sel=add(varBar,"select","","variant-select");
    for(const v of vars){
      const opt=add(sel,"option",formatVariantLabel(v.id,curSrc));
      opt.value=v.id;
      if(v.id===id)opt.selected=true;
    }
    sel.onchange=()=>{stopTimer();id=sel.value;beat=0;render();};
  }else{
    varBar.style.display="none";
  }
  if(n.type==="scene"){
    add(body,"h2",n.title);
    if(n.setting)add(body,"div",n.setting,"setting");
    if(fullScene){
      n.beats.forEach((b,idx)=>renderBeatBlock(body,b,idx,n.beats.length,n.beats.length>1));
      btn("继续下一场 →",()=>advance(n.next));
    }else{
      const b=n.beats[beat]||n.beats[0];
      renderBeatBlock(body,b,beat,n.beats.length,false);
      add(body,"small","场内段落 "+(beat+1)+" / "+n.beats.length);
      btn(beat+1<n.beats.length?"继续下一段 ("+(beat+2)+"/"+n.beats.length+") →":"进入下一场 →",()=>beat+1<n.beats.length?advance(id,beat+1):advance(n.next));
    }
  }else if(n.type==="choice"&&n.presentation==="active_eye"){
    add(body,"h2","◈ 灵目感应 · "+n.title);
    const box=add(body,"div","","eye-box");
    if(n.env)add(box,"div","【"+n.env+"】","eye-env");
    add(box,"div",n.prompt,"visual");
    const totalMs=n.timeoutMs||5000;
    const track=add(box,"div","","timer-track"),fill=add(track,"div","","timer-fill"),trow=add(box,"div","","timer-label"),tl=add(trow,"span","动态启瞳窗口"),tr=add(trow,"span",(totalMs/1000).toFixed(1)+"s");
    let defNext=n.choices[n.choices.length-1].next;
    for(const x of n.choices){
      const isEye=x.role==="eye";
      if(x.role==="hold")defNext=x.next;
      btn((isEye?"👁️ 【启瞳】":"【敛目】")+x.text,()=>advance(x.next),isEye?"btn-eye":"");
    }
    if(autoTimer){
      const t0=performance.now();
      timerId=setInterval(()=>{
        const rem=Math.max(0,totalMs-(performance.now()-t0));
        fill.style.width=(rem/totalMs*100).toFixed(1)+"%";
        tr.textContent=(rem/1000).toFixed(1)+"s";
        if(rem<=0){stopTimer();advance(defNext);}
      },50);
    }else{
      tr.textContent="已暂停(手动选择)";
    }
  }else if(n.type==="choice"){
    add(body,"h2","◆ 你的决定 · "+(n.title||""));
    add(body,"p",n.prompt);
    for(const x of n.choices)btn(x.text,()=>advance(x.next));
  }else{
    seen.add(id);
    el("progress").textContent="主结局 "+seen.size+"/"+totalEnds;
    add(body,"p",n.summary,"visual");
    const dl=add(body,"dl","");
    for(const [k,t] of [["immediate","当下"],["short","仙路"],["mid","羁绊"],["long","暗涌"]]){
      add(dl,"dt",t);
      add(dl,"dd",n.outcomes[k]);
    }
    btn("从头体验另一条路线",reset);
  }
  saveState();
  renderToc();
}
function reset(){stopTimer();id=story.start;beat=0;trail=[];render()}
el("toggle-toc").onclick=()=>{
  document.body.classList.toggle("hide-toc");
  el("toggle-toc").classList.toggle("on",!document.body.classList.contains("hide-toc"));
};
el("close-toc").onclick=()=>{document.body.classList.add("hide-toc");el("toggle-toc").classList.remove("on");};
el("backdrop").onclick=()=>{document.body.classList.add("hide-toc");el("toggle-toc").classList.remove("on");};
el("toc-search").oninput=e=>{searchQuery=e.target.value||"";renderToc();};
el("toggle-timer").onclick=()=>{autoTimer=!autoTimer;render()};
el("toggle-full").onclick=()=>{fullScene=!fullScene;beat=0;render()};
el("restart").onclick=reset;
el("back").onclick=()=>{stopTimer();if(trail.length){const p=trail.pop();id=p.id;beat=p.beat;render()}};
el("prev-node").onclick=()=>{
  const curSrc=nodes[id]?nodes[id].sourceNode:id;
  const idx=tocIndexById[curSrc]??-1;
  if(idx>0)jumpToSource(toc[idx-1].id);
};
el("next-node").onclick=()=>{
  const curSrc=nodes[id]?nodes[id].sourceNode:id;
  const idx=tocIndexById[curSrc]??-1;
  if(idx>=0&&idx<toc.length-1)jumpToSource(toc[idx+1].id);
};
document.addEventListener("keydown",e=>{
  if(e.target.tagName==="INPUT"||e.target.tagName==="SELECT")return;
  const n=nodes[id];
  if(e.key==="ArrowRight"&&n&&n.type==="scene"){
    e.preventDefault();
    if(fullScene||beat+1>=n.beats.length)advance(n.next);
    else advance(id,beat+1);
  }else if(e.key==="ArrowLeft"&&trail.length){
    e.preventDefault();
    el("back").click();
  }
});
if(window.innerWidth<=900)document.body.classList.add("hide-toc");
loadState();
buildActTabs();
render();
</script></body></html>"""


def extract_vars_from_cond(cond: str | None) -> set[str]:
    if not cond:
        return set()
    result: set[str] = set()
    for part in re.split(r"[&|]", cond):
        token = part.strip()
        if not token:
            continue
        m = COND_ATOM_RE.fullmatch(token)
        if not m:
            raise ValueError(f"Invalid condition expression: {cond!r}")
        result.add(m.group(1))
    return result


def eval_cond(cond: str | None, state: dict[str, str]) -> bool:
    if not cond:
        return True
    or_groups = [g.strip() for g in cond.split("|") if g.strip()]
    for group in or_groups:
        ok = True
        for atom in [a.strip() for a in group.split("&") if a.strip()]:
            m = COND_ATOM_RE.fullmatch(atom)
            if not m:
                raise ValueError(f"Invalid condition atom: {atom!r}")
            key, op, val = m.groups()
            cur = state.get(key)
            if op == "==" and cur != val:
                ok = False
                break
            if op == "!=" and cur == val:
                ok = False
                break
        if ok:
            return True
    return False


def cond_possibly_true(cond: str | None, partial_state: dict[str, str]) -> bool:
    """Return True if `cond` is not contradicted by known bindings in `partial_state`."""
    if not cond:
        return True
    for group in [g.strip() for g in cond.split("|") if g.strip()]:
        possible = True
        for atom in [a.strip() for a in group.split("&") if a.strip()]:
            m = COND_ATOM_RE.fullmatch(atom)
            if not m:
                continue
            key, op, val = m.groups()
            if key not in partial_state:
                continue
            cur = partial_state[key]
            if op == "==" and cur != val:
                possible = False
                break
            if op == "!=" and cur == val:
                possible = False
                break
        if possible:
            return True
    return False


def parse_assignments(raw: str | None) -> dict[str, str]:
    if not raw:
        return {}
    updates: dict[str, str] = {}
    for item in raw.split(","):
        piece = item.strip()
        if not piece:
            continue
        if "=" not in piece:
            raise ValueError(f"Invalid assignment: {raw!r}")
        k, v = [x.strip() for x in piece.split("=", 1)]
        updates[k] = v
    return updates


def parse_beat_line(text: str, beat: dict[str, Any]) -> None:
    stripped = text.strip()
    if not stripped:
        return
    d_match = DIALOGUE_RE.match(text)
    if d_match:
        cond, speaker, line_text = d_match.groups()
        beat["dialogues"].append({"cond": cond, "speaker": speaker.strip(), "text": line_text.strip()})
        return
    v_match = VISUAL_RE.match(text)
    if v_match:
        cond, vis_text = v_match.groups()
        beat["visuals"].append({"cond": cond, "text": vis_text.strip()})


def parse_markdown_acts(story_dir: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    script_files = sorted(
        (p for p in story_dir.iterdir() if p.is_file() and ACT_FILE_RE.fullmatch(p.name)),
        key=lambda p: int(ACT_FILE_RE.fullmatch(p.name).group(1)),
    )
    if not script_files:
        raise FileNotFoundError(f"No Mxx_*.md master scripts found in {story_dir}")

    acts: list[dict[str, Any]] = []
    raw_nodes: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for path in script_files:
        file_match = ACT_FILE_RE.fullmatch(path.name)
        act_num = int(file_match.group(1))
        act_title = file_match.group(2)
        act_summary = ""
        lines = path.read_text(encoding="utf-8-sig").splitlines()

        current: dict[str, Any] | None = None
        current_beat: dict[str, Any] | None = None
        in_jump_block = False

        for lineno, raw_line in enumerate(lines, start=1):
            line = raw_line.rstrip()
            stripped = line.strip()

            if current is None:
                h_match = ACT_HEADING_RE.match(stripped)
                if h_match:
                    act_num = int(h_match.group(1))
                    act_title = h_match.group(2).strip()
                    continue
                if stripped.startswith(">") and not act_summary:
                    act_summary = stripped.lstrip(">").strip()
                    continue

            n_match = NODE_HEADING_RE.match(stripped)
            if n_match:
                kind_cn, node_id, title = n_match.groups()
                if node_id in seen_ids:
                    raise ValueError(f"Duplicate node ID {node_id!r} at {path.name}:{lineno}")
                seen_ids.add(node_id)
                current = {
                    "id": node_id,
                    "kind": KIND_MAP[kind_cn],
                    "kindCn": kind_cn,
                    "act": act_num,
                    "file": path.name,
                    "line": lineno,
                    "title": title.strip(),
                    "setting": "",
                    "cast": [],
                    "continuity": "",
                    "precond": None,
                    "note": "",
                    "verdict": "",
                    "prompt": "",
                    "env": "",
                    "timeoutMs": 5000,
                    "beats": [],
                    "options": [],
                    "jumps": [],
                    "rewind": None,
                    "outcomes": {},
                }
                raw_nodes.append(current)
                current_beat = None
                in_jump_block = False
                continue

            if current is None or not stripped or stripped == "---":
                if stripped == "---":
                    in_jump_block = False
                continue

            if in_jump_block:
                jc_match = JUMP_COND_RE.match(line)
                if jc_match:
                    cond, target = jc_match.groups()
                    current["jumps"].append({"cond": cond.strip(), "next": target})
                    continue
                in_jump_block = False

            ji_match = JUMP_INLINE_RE.match(stripped)
            if ji_match:
                current["jumps"].append({"cond": None, "next": ji_match.group(1)})
                current_beat = None
                continue

            if JUMP_HEADER_RE.match(stripped):
                in_jump_block = True
                current_beat = None
                continue

            rw_match = REWIND_RE.match(stripped)
            if rw_match:
                btn_text, target = rw_match.groups()
                current["rewind"] = {"text": btn_text.strip(), "next": target}
                current_beat = None
                continue

            if current["kind"] == "choice":
                p_match = PROMPT_RE.match(stripped)
                if p_match:
                    current["prompt"] = p_match.group(1)
                    continue
                opt_match = CHOICE_OPT_RE.match(stripped)
                if opt_match:
                    cond, code, opt_text, target, assign_raw = opt_match.groups()
                    current["options"].append({
                        "cond": cond.strip() if cond else None,
                        "code": code,
                        "role": "option",
                        "text": opt_text.strip(),
                        "next": target,
                        "writes": parse_assignments(assign_raw),
                    })
                    continue

            if current["kind"] == "active_eye":
                eo_match = EYE_OPT_RE.match(stripped)
                if eo_match:
                    cond, action_cn, opt_text, target, assign_raw = eo_match.groups()
                    is_eye = action_cn == "启瞳"
                    current["options"].append({
                        "cond": cond.strip() if cond else None,
                        "code": "EYE" if is_eye else "HOLD",
                        "role": "eye" if is_eye else "hold",
                        "text": opt_text.strip(),
                        "next": target,
                        "writes": parse_assignments(assign_raw),
                    })
                    continue

            meta_match = META_BULLET_RE.match(stripped)
            if meta_match and current_beat is None:
                key, val = meta_match.groups()
                if key == "时空":
                    current["setting"] = val
                elif key == "出场":
                    current["cast"] = [
                        re.sub(r"（[^）]*）", "", c).strip()
                        for c in re.split(r"[、，,/]", val)
                        if c.strip()
                    ]
                elif key == "连戏":
                    current["continuity"] = val
                elif key == "前置":
                    current["precond"] = val.strip("` ").strip()
                elif key == "备注":
                    current["note"] = val
                elif key == "判词":
                    current["verdict"] = val
                elif key == "当下":
                    current["outcomes"]["immediate"] = val
                elif key == "仙路":
                    current["outcomes"]["short"] = val
                elif key == "羁绊":
                    current["outcomes"]["mid"] = val
                elif key == "暗涌":
                    current["outcomes"]["long"] = val
                elif key == "时限":
                    sec_m = re.search(r"(\d+(?:\.\d+)?)", val)
                    if sec_m:
                        current["timeoutMs"] = round(float(sec_m.group(1)) * 1000)
                elif key == "环境":
                    current["env"] = val
                elif key == "画面":
                    current["prompt"] = re.sub(r"^△\s*", "", val).strip()
                continue

            if current["kind"] in ("scene", "bad_end"):
                b_match = BEAT_START_RE.match(stripped)
                if b_match:
                    num = int(b_match.group(1))
                    rest = b_match.group(2)
                    current_beat = {"num": num, "visuals": [], "dialogues": []}
                    current["beats"].append(current_beat)
                    if rest:
                        parse_beat_line(rest, current_beat)
                    continue
                if current_beat is None:
                    current_beat = {"num": 1, "visuals": [], "dialogues": []}
                    current["beats"].append(current_beat)
                parse_beat_line(line, current_beat)

        acts.append({"id": act_num, "title": act_title, "summary": act_summary, "file": path.name})

    return acts, raw_nodes


def node_direct_vars(node: dict[str, Any]) -> set[str]:
    used = set()
    used |= extract_vars_from_cond(node.get("precond"))
    for beat in node.get("beats", []):
        for v in beat["visuals"]:
            used |= extract_vars_from_cond(v["cond"])
        for d in beat["dialogues"]:
            used |= extract_vars_from_cond(d["cond"])
    for opt in node.get("options", []):
        used |= extract_vars_from_cond(opt["cond"])
    for jmp in node.get("jumps", []):
        used |= extract_vars_from_cond(jmp["cond"])
    return used


def prune_state_for_node(
    start_id: str,
    state: dict[str, str],
    node_map: dict[str, dict[str, Any]],
) -> dict[str, str]:
    """Keep only state keys that can actually influence `start_id` or a reachable downstream node."""
    if not state:
        return {}
    relevant: set[str] = set()
    queue = deque([(start_id, frozenset(state.items()))])
    visited: set[tuple[str, frozenset[tuple[str, str]]]] = set()

    while queue:
        nid, cur_items = queue.popleft()
        if (nid, cur_items) in visited:
            continue
        visited.add((nid, cur_items))
        cur_state = dict(cur_items)
        node = node_map[nid]

        for var in node_direct_vars(node):
            if var in cur_state:
                relevant.add(var)

        if node["kind"] in ("choice", "active_eye"):
            for opt in node["options"]:
                if not cond_possibly_true(opt["cond"], cur_state):
                    continue
                next_state = dict(cur_state)
                for k in opt["writes"]:
                    next_state.pop(k, None)
                queue.append((opt["next"], frozenset(next_state.items())))
        elif node["kind"] == "scene":
            for jmp in node["jumps"]:
                if not cond_possibly_true(jmp["cond"], cur_state):
                    continue
                queue.append((jmp["next"], cur_items))
        elif node["kind"] == "bad_end" and node.get("rewind"):
            queue.append((node["rewind"]["next"], cur_items))

    return {k: v for k, v in sorted(state.items()) if k in relevant}


def format_expanded_id(base_id: str, state: dict[str, str]) -> str:
    if not state:
        return base_id
    order = [
        "fire_talisman",
        "route_m01",
        "flag_night_route",
        "eye_stance",
        "suspicion",
        "zhou_arm",
        "pei_pact",
        "leverage",
        "sword_style",
        "heroine_route",
        "bond_tone",
        "dao_choice",
    ]
    parts = []
    for k in order:
        if k in state:
            parts.append(f"{k}_{state[k]}" if state[k] in ("yes", "no") else state[k])
    for k in sorted(state):
        if k not in order:
            parts.append(f"{k}_{state[k]}")
    return f"{base_id}.{'.'.join(parts)}"


def estimate_seconds(visual: str, dialogues: list[dict[str, str]]) -> int:
    chars = len(visual) + sum(len(d["text"]) for d in dialogues)
    return max(12, min(60, round(chars / 4.5)))


def validate_and_compile(story_dir: Path = STORY_DIR) -> tuple[dict[str, Any], dict[str, Any]]:
    acts, raw_nodes = parse_markdown_acts(story_dir)
    node_map = {n["id"]: n for n in raw_nodes}
    start_id = raw_nodes[0]["id"]

    # Validate all target references exist in raw_nodes
    for node in raw_nodes:
        if node["kind"] == "scene" and not node["jumps"]:
            raise ValueError(f"Scene node {node['id']} ({node['file']}) has no outgoing 跳转")
        if node["kind"] in ("choice", "active_eye") and not node["options"]:
            raise ValueError(f"Interactive node {node['id']} ({node['file']}) has no 选项/启瞳")
        if node["kind"] == "active_eye":
            roles = {o["role"] for o in node["options"]}
            if roles != {"eye", "hold"}:
                raise ValueError(f"Active-eye node {node['id']} must define both 启瞳 and 敛目 branches")
        if node["kind"] == "bad_end" and not node["rewind"]:
            raise ValueError(f"Bad-end node {node['id']} ({node['file']}) has no 回退")
        if node["kind"] == "end":
            for req_key in ("immediate", "short", "mid", "long"):
                if req_key not in node["outcomes"]:
                    raise ValueError(f"End node {node['id']} missing outcome {req_key}")
        for jmp in node["jumps"]:
            if jmp["next"] not in node_map:
                raise ValueError(f"Node {node['id']} jumps to missing target {jmp['next']!r}")
        for opt in node["options"]:
            if opt["next"] not in node_map:
                raise ValueError(f"Interactive {node['id']} option {opt['code']} points to missing {opt['next']!r}")
        if node["rewind"] and node["rewind"]["next"] not in node_map:
            raise ValueError(f"Bad-end {node['id']} rewinds to missing {node['rewind']['next']!r}")

    compiled_nodes: list[dict[str, Any]] = []
    compiled_ids: set[str] = set()
    touched_raw: set[str] = set()

    initial_state = prune_state_for_node(start_id, {}, node_map)
    start_exp_id = format_expanded_id(start_id, initial_state)
    queue: deque[tuple[str, tuple[tuple[str, str], ...], str | None]] = deque(
        [(start_id, tuple(sorted(initial_state.items())), None)]
    )
    queued_keys: set[tuple[str, tuple[tuple[str, str], ...], str | None]] = set(queue)
    choice_history_by_key: dict[tuple[str, tuple[tuple[str, str], ...], str | None], dict[str, str]] = {
        (start_id, tuple(sorted(initial_state.items())), None): {}
    }

    while queue:
        cur_qkey = queue.popleft()
        nid, state_tuple, caller_choice_exp_id = cur_qkey
        cur_choice_hist = choice_history_by_key.get(cur_qkey, {})
        state = dict(state_tuple)
        raw = node_map[nid]
        touched_raw.add(nid)

        if raw["kind"] == "end":
            exp_id = nid
        elif raw["kind"] == "bad_end" and caller_choice_exp_id:
            suffix = caller_choice_exp_id[len(raw["rewind"]["next"]):].lstrip(".")
            exp_id = f"{nid}.{suffix}" if suffix else nid
        else:
            exp_id = format_expanded_id(nid, state)

        if exp_id in compiled_ids:
            continue
        compiled_ids.add(exp_id)

        if raw["kind"] == "scene":
            beats_out = []
            for beat in raw["beats"]:
                vis_parts = [v["text"] for v in beat["visuals"] if eval_cond(v["cond"], state)]
                dlg_parts = [
                    {"speaker": d["speaker"], "text": d["text"]}
                    for d in beat["dialogues"]
                    if eval_cond(d["cond"], state)
                ]
                if not vis_parts and not dlg_parts:
                    continue
                visual_str = "\n".join(vis_parts)
                beats_out.append({
                    "visual": visual_str,
                    "dialogue": dlg_parts,
                    "seconds": estimate_seconds(visual_str, dlg_parts),
                })
            if not beats_out:
                raise ValueError(f"Scene {nid} under state {state} produced 0 active beats")

            matched_next = None
            for jmp in raw["jumps"]:
                if eval_cond(jmp["cond"], state):
                    matched_next = jmp["next"]
                    break
            if not matched_next:
                raise ValueError(f"Scene {nid} has no matching jump under state {state}")

            next_raw = node_map[matched_next]
            if next_raw["kind"] == "bad_end":
                rw_caller = cur_choice_hist.get(next_raw["rewind"]["next"])
                next_state = prune_state_for_node(matched_next, state, node_map)
                next_key = (matched_next, tuple(sorted(next_state.items())), rw_caller)
                if next_key not in queued_keys:
                    queued_keys.add(next_key)
                    choice_history_by_key[next_key] = dict(cur_choice_hist)
                    queue.append(next_key)
                if rw_caller:
                    suffix = rw_caller[len(next_raw["rewind"]["next"]):].lstrip(".")
                    next_exp_id = f"{matched_next}.{suffix}" if suffix else matched_next
                else:
                    next_exp_id = format_expanded_id(matched_next, next_state)
            else:
                next_state = prune_state_for_node(matched_next, state, node_map)
                next_key = (matched_next, tuple(sorted(next_state.items())), None)
                if next_key not in queued_keys:
                    queued_keys.add(next_key)
                    choice_history_by_key[next_key] = dict(cur_choice_hist)
                    queue.append(next_key)
                next_exp_id = matched_next if next_raw["kind"] == "end" else format_expanded_id(matched_next, next_state)
            compiled_nodes.append({
                "id": exp_id,
                "type": "scene",
                "act": raw["act"],
                "sourceNode": nid,
                "title": raw["title"],
                "setting": raw["setting"].replace(" ｜ ", " · "),
                "beats": beats_out,
                "next": next_exp_id,
            })

        elif raw["kind"] in ("choice", "active_eye"):
            choices_out = []
            for idx, opt in enumerate(raw["options"], start=1):
                if not eval_cond(opt["cond"], state):
                    continue
                target_id = opt["next"]
                target_raw = node_map[target_id]
                merged_state = {**state, **opt["writes"]}
                if target_raw["kind"] == "bad_end":
                    target_key = (target_id, state_tuple, exp_id)
                    suffix = exp_id[len(target_raw["rewind"]["next"]):].lstrip(".")
                    target_exp_id = f"{target_id}.{suffix}" if suffix else target_id
                else:
                    pruned = prune_state_for_node(target_id, merged_state, node_map)
                    target_key = (target_id, tuple(sorted(pruned.items())), None)
                    target_exp_id = target_id if target_raw["kind"] == "end" else format_expanded_id(target_id, pruned)

                if target_key not in queued_keys:
                    queued_keys.add(target_key)
                    next_hist = dict(cur_choice_hist)
                    next_hist[nid] = exp_id
                    choice_history_by_key[target_key] = next_hist
                    queue.append(target_key)

                item = {
                    "id": f"opt_{opt['code'].lower()}_{idx}",
                    "text": opt["text"],
                    "next": target_exp_id,
                }
                if raw["kind"] == "active_eye":
                    item["role"] = opt["role"]
                choices_out.append(item)
            if not choices_out:
                raise ValueError(f"Interactive {nid} under state {state} has 0 available options")

            c_payload: dict[str, Any] = {
                "id": exp_id,
                "type": "choice",
                "act": raw["act"],
                "sourceNode": nid,
                "title": raw["title"],
                "prompt": raw["prompt"],
                "choices": choices_out,
            }
            if raw["kind"] == "active_eye":
                c_payload["presentation"] = "active_eye"
                c_payload["timeoutMs"] = raw["timeoutMs"]
                c_payload["env"] = raw["env"]
            compiled_nodes.append(c_payload)

        elif raw["kind"] == "bad_end":
            beats_out = []
            for beat in raw["beats"]:
                vis_parts = [v["text"] for v in beat["visuals"] if eval_cond(v["cond"], state)]
                dlg_parts = [
                    {"speaker": d["speaker"], "text": d["text"]}
                    for d in beat["dialogues"]
                    if eval_cond(d["cond"], state)
                ]
                if vis_parts or dlg_parts:
                    visual_str = "\n".join(vis_parts)
                    beats_out.append({
                        "visual": visual_str,
                        "dialogue": dlg_parts,
                        "seconds": estimate_seconds(visual_str, dlg_parts),
                    })
            if raw["verdict"] and beats_out:
                beats_out[-1]["visual"] = f"{beats_out[-1]['visual']}\n【判词】{raw['verdict']}"
            retry_id = f"{exp_id}.retry"
            rewind_raw = raw["rewind"]["next"]
            rewind_target = caller_choice_exp_id or cur_choice_hist.get(rewind_raw) or start_exp_id
            compiled_nodes.append({
                "id": exp_id,
                "type": "scene",
                "act": raw["act"],
                "sourceNode": nid,
                "title": raw["title"],
                "setting": raw["setting"].replace(" ｜ ", " · "),
                "beats": beats_out,
                "next": retry_id,
            })
            compiled_nodes.append({
                "id": retry_id,
                "type": "choice",
                "act": raw["act"],
                "sourceNode": nid,
                "title": raw["title"],
                "prompt": f"达成坏结局：{raw['verdict'] or raw['title']}",
                "choices": [{"id": "retry", "text": raw["rewind"]["text"], "next": rewind_target}],
            })

        elif raw["kind"] == "end":
            compiled_nodes.append({
                "id": exp_id,
                "type": "end",
                "sourceNode": nid,
                "title": raw["title"].replace("：", " · ", 1),
                "summary": raw["verdict"],
                "outcomes": raw["outcomes"],
            })

    unreachable = [n["id"] for n in raw_nodes if n["id"] not in touched_raw]
    if unreachable:
        raise ValueError(f"Unreachable Markdown nodes detected: {unreachable}")

    all_compiled_ids = {n["id"] for n in compiled_nodes}
    for cn in compiled_nodes:
        if "next" in cn and cn["next"] not in all_compiled_ids:
            raise ValueError(f"Compiled node {cn['id']} points to missing next {cn['next']!r}")
        for ch in cn.get("choices", []):
            if ch["next"] not in all_compiled_ids:
                raise ValueError(f"Compiled choice {cn['id']} option points to missing {ch['next']!r}")

    story_payload = {
        "format": "beyondsight.text-story",
        "version": 1,
        "id": "mountain.m01_m06",
        "title": "见仙·山门",
        "status": "v5.0_single_source_master",
        "start": format_expanded_id(start_id, initial_state),
        "acts": [{"id": a["id"], "title": a["title"]} for a in acts],
        "nodes": compiled_nodes,
    }

    stats = {
        "acts": len(acts),
        "raw_nodes": len(raw_nodes),
        "raw_scenes": sum(n["kind"] == "scene" for n in raw_nodes),
        "raw_active_eyes": sum(n["kind"] == "active_eye" for n in raw_nodes),
        "raw_choices": sum(n["kind"] == "choice" for n in raw_nodes),
        "raw_bad_ends": sum(n["kind"] == "bad_end" for n in raw_nodes),
        "raw_endings": sum(n["kind"] == "end" for n in raw_nodes),
        "compiled_nodes": len(compiled_nodes),
        "dialogue_lines": sum(len(b["dialogues"]) for n in raw_nodes for b in n["beats"]),
        "beats": sum(len(n["beats"]) for n in raw_nodes),
    }
    return story_payload, {"stats": stats, "acts": acts, "raw_nodes": raw_nodes}


def compile_workspace(workspace: Path = ROOT, write_files: bool = True) -> dict[str, Any]:
    story_dir = workspace / "故事" / "山门" / "新版"
    story_payload, meta = validate_and_compile(story_dir)
    if write_files:
        json_text = json.dumps(story_payload, ensure_ascii=False, indent=2) + "\n"
        (story_dir / "山门全篇.story.json").write_text(json_text, encoding="utf-8")
        compact_json = json.dumps(story_payload, ensure_ascii=False, separators=(",", ":"))
        toc_payload = [
            {"id": rn["id"], "act": rn["act"], "kind": rn["kind"], "title": rn["title"]}
            for rn in meta["raw_nodes"]
        ]
        compact_toc = json.dumps(toc_payload, ensure_ascii=False, separators=(",", ":"))
        html_text = f"{HTML_SHELL_PREFIX}{compact_json}{HTML_SHELL_MID}{compact_toc}{HTML_SHELL_SUFFIX}\n"
        (story_dir / "山门全篇.html").write_text(html_text, encoding="utf-8")
    return meta["stats"]


def export_production_sheets(workspace: Path = ROOT) -> tuple[Path, Path]:
    story_dir = workspace / "故事" / "山门" / "新版"
    _, meta = validate_and_compile(story_dir)
    raw_nodes = meta["raw_nodes"]

    breakdown_lines = [
        "# 《见仙·山门》全剧场记与分镜段落总表（由唯一底稿自动导出）",
        "",
        "| 幕 | 节点 ID | 类型 | 标题 | 时空 / 环境 | 出场角色 | 连戏锚点 | 段数 | 台词数 |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    vo_by_speaker: dict[str, list[str]] = {}

    for n in raw_nodes:
        dlg_count = sum(len(b["dialogues"]) for b in n["beats"])
        cast_str = "、".join(n["cast"]) if n["cast"] else "—"
        loc_str = n["setting"] or n["env"] or "—"
        breakdown_lines.append(
            f"| M0{n['act']} | `{n['id']}` | {n['kindCn']} | {n['title']} | "
            f"{loc_str} | {cast_str} | {n['continuity'] or '—'} | "
            f"{len(n['beats'])} | {dlg_count} |"
        )
        for b in n["beats"]:
            for d in b["dialogues"]:
                spk = d["speaker"]
                cond_prefix = f"[IF {d['cond']}] " if d["cond"] else ""
                vo_by_speaker.setdefault(spk, []).append(
                    f"- `M0{n['act']} · {n['id']} · 段{b['num']}`：{cond_prefix}{d['text']}"
                )

    breakdown_path = story_dir / "导出_全剧场记与分镜总表.md"
    breakdown_path.write_text("\n".join(breakdown_lines) + "\n", encoding="utf-8")

    vo_lines = ["# 《见仙·山门》分角色配音台本（由唯一底稿自动导出）", ""]
    for spk, entries in sorted(vo_by_speaker.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        vo_lines.append(f"## {spk}（共 {len(entries)} 句）")
        vo_lines.append("")
        vo_lines.extend(entries)
        vo_lines.append("")

    vo_path = story_dir / "导出_分角色配音台本.md"
    vo_path.write_text("\n".join(vo_lines), encoding="utf-8")
    return breakdown_path, vo_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compile 《见仙·山门》 Single-Source Markdown scripts.")
    parser.add_argument("--check", action="store_true", help="Validate syntax and reachability without writing files.")
    parser.add_argument("--export-sheets", action="store_true", help="Export breakdown and VO Markdown sheets.")
    args = parser.parse_args(argv)

    stats = compile_workspace(ROOT, write_files=not args.check)
    mode = "校验通过" if args.check else "编译同步完成"
    print(
        f"[{mode}] 分幕={stats['acts']} | 底稿节点={stats['raw_nodes']} "
        f"(剧情={stats['raw_scenes']}, 启瞳={stats['raw_active_eyes']}, 互动={stats['raw_choices']}, "
        f"坏结局={stats['raw_bad_ends']}, 主结局={stats['raw_endings']}) | "
        f"画面段={stats['beats']} | 台词={stats['dialogue_lines']} | 展开联玩节点={stats['compiled_nodes']}"
    )
    if args.export_sheets:
        b_path, v_path = export_production_sheets(ROOT)
        print(f"[导出完成] {b_path.relative_to(ROOT)} , {v_path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
