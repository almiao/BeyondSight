const element = (id) => document.getElementById(id);
const reader = element("reader");
const editor = element("editor");
const docStatus = element("doc-status");

let current;
let saving = false;
let view = "overview";
let statusCache;
let selectedCategory = "角色";
let selectedAsset;
let selectedAngle;
let assetData = [];
let promptVersion;
let promptNewline = "\n";
let savedPrompt = "";
let assetBusy = false;

/* ===== 剧情画布与唯一底稿状态 ===== */
let storyGraph = null;
let canvasLoaded = false;
let canvasSubmode = "graph"; // "graph" | "linear" | "table"
let selectedNodeId = "m01.cold";
let selectedCastFilter = "";
let showDirectorNotes = true;

const routeChoices = {
  "m01.choice.fire": "A",
  "m01.choice": "A",
  "m01.choice.trace": "B",
  "m01.choice.herb": "B",
  "m02.eye.cliff": "EYE",
  "m02.eye.trial": "HOLD",
  "m02.choice.bluff": "B",
  "m02.choice.blind": "B",
  "m03.eye.probe": "EYE",
  "m03.choice.probe_eye": "A",
  "m03.choice.probe_blind": "B",
  "m03.choice.vine": "A",
  "m03.choice.marrow": "A",
  "m04.choice": "A",
  "m04.choice.pei": "A",
  "m04.choice.qin": "A",
  "m04.choice.su": "A",
  "m05.eye.kill": "EYE",
  "m05.choice": "A",
  "m06.eye.final": "EYE",
  "m06.choice.final": "A",
};

const STATE_SEMANTICS = {
  "fire_talisman=given": { short: "当场献符", desc: "坡道交出灰符，当夜秦晚正常传讯协查", tone: "safe" },
  "fire_talisman=hidden": { short: "袖藏残符", desc: "私藏半截灰符，当夜被秦晚点破逼五更自证", tone: "warn" },
  "route_m01=trace": { short: "查兽栏", desc: "获秦晚一阶中品『火盾符』 + 旧兽栏桐油线索", tone: "info" },
  "route_m01=herb": { short: "护药圃", desc: "获苏禾迷兽赤纹芝精粉 + 百草峰灰斑原单", tone: "info" },
  "flag_night_route=yes": { short: "摸清暗道", desc: "隐忍放长线，探明严家三更走竹林暗道私运银药规律", tone: "safe" },
  "flag_night_route=no": { short: "打草惊蛇", desc: "当场抓内鬼解气，但严嵩连夜切割弃子断绝明面线索", tone: "warn" },
  "eye_stance=expose": { short: "留取残牌", desc: "北岸隔雾指穴助裴照雪截获『赤霞』残铁牌（亦令裴留意你耳目过人）", tone: "warn" },
  "eye_stance=hide": { short: "敛芒藏拙", desc: "北岸闭目死护周野不留痕迹，无残牌旁证", tone: "safe" },
  "suspicion=safe": { short: "严家轻视", desc: "装怂藏锋未露知情，严家未派暗哨盯防", tone: "safe" },
  "suspicion=warn": { short: "严家盯防(不可洗白)", desc: "偏殿敲山震虎/夜闯外院/石廊初漏知情引暗哨盯梢；再泄底且无问剑盟必遭灭口", tone: "warn" },
  "suspicion=fatal": { short: "灭口熔断(必死)", desc: "当堂掀破黑桩死证或廊外暗哨偷听下失言检举，无问剑副签将在铁闸被九层严烈截杀【BE1】", tone: "danger" },
  "zhou_arm=saved": { short: "周野保手", desc: "黄金三日内凑齐五十石保住生机，入铸星峰外门内炉赠百炼青钢剑", tone: "safe" },
  "zhou_arm=crippled": { short: "周野废手(不可逆)", desc: "错失黄金三日右臂永废无缘内炉，且身无分文锁死窄台4石独闯项", tone: "danger" },
  "pei_pact=yes": { short: "问剑暗盟", desc: "石廊三尺隔音点破廊外严氏暗哨与乌针毒结盟，震慑严烈不敢在铁闸灭口并改写M04重逢", tone: "safe" },
  "pei_pact=no": { short: "未结剑盟", desc: "未与裴照雪立石廊暗盟，M04寒潭破阵时将受来历考校", tone: "info" },
  "leverage=solid": { short: "夺芝兑丹", desc: "妖窟窄台夺下野生三纹赤纹芝与玉髓，交榜兑出一阶中品《凝气丹》破六层", tone: "safe" },
  "leverage=none": { short: "无芝缺丹(死局)", desc: "窄台退缩无三纹芝兑丹，困守四层触发【BE2 泯然尘泥】", tone: "danger" },
  "sword_style=solo": { short: "孤剑三连", desc: "付4石买断路口独斩凶兽，修成极攻回息三连剑", tone: "info" },
  "sword_style=ally": { short: "守剑结义", desc: "与韩峥平分玉髓习得守剑式，结成过命死盟", tone: "safe" },
  "heroine_route=pei": { short: "裴照雪线", desc: "寒潭破阵清毒 · 半步卸力 · 听雪剑穗", tone: "info" },
  "heroine_route=qin": { short: "秦晚线", desc: "炎窟反猎护桩死士 · 引火破煞 · 赤火红绳", tone: "info" },
  "heroine_route=su": { short: "苏禾线", desc: "孤庐银针平复燥火 · 护脉截气 · 百草护心囊", tone: "info" },
  "bond_tone=heart": { short: "生死交心", desc: "以性命相托，M06初雪夜重逢触发深情回响", tone: "safe" },
  "bond_tone=ally": { short: "共犯同盟", desc: "以利害共乘贼船，M06初雪夜重逢触发默契共犯回响", tone: "info" },
  "dao_choice=secret": { short: "藏天独潜", desc: "修《敛神篇》高台无痕破验身栽赃、片尾金丹上使推演失踪；代价是阿衡断仙途", tone: "warn" },
  "dao_choice=open": { short: "开道渡人", desc: "母气贯入照脉壁渡百名寒门入七峰、高台护碑；代价是被上宗凭古碑气机锁死方位", tone: "danger" },
};

function describeWrite(k, v) {
  return STATE_SEMANTICS[`${k}=${v}`] || { short: `${k}=${v}`, desc: `写入状态 ${k} = ${v}`, tone: "info" };
}

const DOWNSTREAM_NOTES = {
  "fire_talisman=hidden": [
    { nodeId: "m01.night", text: "M01 四更夜：秦晚掷下『过哨火签』点破灰印缺了半截，逼你五更带残符交账自证" },
  ],
  "route_m01=trace": [
    { nodeId: "m02.valley", text: "M02 东药坡：用秦晚所赠一阶中品『火盾符』轰退狂兽冲桥" },
    { nodeId: "m02.choice.bluff", text: "M02 戒律堂（启瞳分支）：解锁『借严嵩靴底桐油红泥请五灵峰合勘』敲山话术" },
  ],
  "route_m01=herb": [
    { nodeId: "m02.valley", text: "M02 东药坡：用苏禾所赠『赤纹芝精粉』迷乱狂兽冲桥" },
    { nodeId: "m02.choice.bluff", text: "M02 戒律堂（启瞳分支）：解锁『借靴底红泥请百草峰开匣合验灰斑原单』话术" },
  ],
  "flag_night_route=yes": [
    { nodeId: "m02.choice.blind", text: "M02 戒律堂（克制不启瞳）：独家解锁『三更赴竹林暗道无痕截走五十石』零暴露完美解！" },
  ],
  "flag_night_route=no": [
    { nodeId: "m02.trial.blind", text: "M02 戒律堂：严嵩已切割外峰弃子，不启瞳则无法靠旧案施压，夜袭外院亦会惹疑" },
  ],
  "eye_stance=expose": [
    { nodeId: "m03.probe", text: "M03 问剑石廊：裴照雪追问北岸隔雾指准暗探换气死角之举" },
    { nodeId: "m06.fall", text: "M06 云阶高台：裴照雪呈上北岸截获的『赤霞』黑火残铁牌并案定罪" },
  ],
  "zhou_arm=saved": [
    { nodeId: "m03.choice.marrow", text: "M03 妖窟窄台：手头余有灵石，解锁『付4石买断路口孤身独斩凶兽』选项" },
    { nodeId: "m03.dan", text: "M03 铸星峰 & M06 初雪夜：周野右手痊愈考入铸星峰外门内炉房，亲手锻打八千锤百炼青钢剑相赠" },
  ],
  "zhou_arm=crippled": [
    { nodeId: "m03.choice.marrow", text: "M03 妖窟窄台：身无分文锁死4石独闯项，只能与韩峥平分或退缩" },
    { nodeId: "m06.sword", text: "M03–M06（不可逆痛感）：周野右臂永废止步外坊打杂，初雪夜仅能左手奉上磨亮旧铁剑" },
  ],
  "pei_pact=yes": [
    { nodeId: "m03.cave_gate", text: "M03 妖窟铁闸：若偏殿误入fatal死局，凭问剑巡狩副签震慑严烈不敢在铁闸灭口、压回warn捡回一命！" },
    { nodeId: "m04.pei", text: "M04 寒潭重逢：裴照雪不再拔剑考校来历，直接默契护短请他指脉逼毒" },
  ],
  "suspicion=warn": [
    { nodeId: "m03.yard", text: "M03 演武坪：戒律堂暗哨全程盯梢（不可靠石廊呕血清零）；石廊若再被廊外暗哨听去检举即入死局" },
  ],
  "suspicion=fatal": [
    { nodeId: "m03.be.hunted", text: "M03 妖窟铁闸（延迟清算）：若石廊未结问剑暗盟，铁闸落锁即遭问剑峰外门九层头牌严烈截杀灭口【BE1】！" },
  ],
  "leverage=none": [
    { nodeId: "m04.be.dust", text: "M04 破境前夕（延迟清算）：无三纹赤纹芝兑《凝气丹》，困守四层吞劣药经脉寸裂【BE2】！" },
  ],
  "leverage=solid": [
    { nodeId: "m03.dan", text: "M03–M04：凭窄台三株三纹赤纹芝兑出《凝气丹》，闭关踏入炼气六层中期顶峰" },
  ],
  "sword_style=solo": [
    { nodeId: "m05.gate", text: "M05 古洞外殿：凭三叠回息剑气孤身震碎毒箭掠入断龙石门" },
    { nodeId: "m06.fall.break", text: "M05 杀严承 & M06 终审台：以霸道极攻『回息三连剑』越阶破敌" },
  ],
  "sword_style=ally": [
    { nodeId: "m05.gate", text: "M05 古洞外殿：死盟兄弟韩峥用肩甲替陆寻硬撞毒箭送其入内殿" },
    { nodeId: "m06.fall.seize", text: "M05 杀严承 & M06 终审台：以『守剑式』粘引反杀，韩峥台下振臂助威" },
  ],
  "heroine_route=pei": [
    { nodeId: "m05.kill.win", text: "M05–M06 斗法：施展裴照雪亲授『半步卸力』破鬼爪与裂风刃" },
    { nodeId: "m06.bond.pei", text: "M06 听剑崖雪月：裴照雪清毒重握右手剑刻痕立约，解锁双主结局" },
  ],
  "heroine_route=qin": [
    { nodeId: "m05.kill.win", text: "M05–M06 斗法：催动『赤火红绳』与『引火破煞』点爆鬼爪与风刃乱流" },
    { nodeId: "m06.bond.qin", text: "M06 五灵峰星火：秦晚烈酒花火对饮护短，解锁双主结局" },
  ],
  "heroine_route=su": [
    { nodeId: "m05.kill.win", text: "M05–M06 斗法：内运苏禾亲授『护脉截气』锁护心脉欺身破敌" },
    { nodeId: "m06.bond.su", text: "M06 百草峰暖灯：医修苏禾清瞳银针守秘，解锁双主结局" },
  ],
  "dao_choice=secret": [
    { nodeId: "m06.fall", text: "M06 守关高台：金丹堂主当堂神识验脉未觉半丝异样，陆寻反催本命玉简爆严嵩气海黑火；阿衡痛断仙途" },
    { nodeId: "m06.coda", text: "M06 片尾惊雷：上宗金丹巡察使首次认出『上古逆仙左目』却彻底丢失坐标，改遣靖法司设问心阵甄别" },
  ],
  "dao_choice=open": [
    { nodeId: "m06.fall", text: "M06 守关高台：陆寻越两阶破器、引爆本命玉简护住山腰古碑与阿衡等百名入峰寒门" },
    { nodeId: "m06.coda", text: "M06 片尾惊雷：金丹巡察使凭子盘录下的冲山古碑同源气机死钉重明宗，密调靖法司三队筑基合围" },
  ],
};

const cam = { x: 0, y: 0, scale: 0.85, dragging: false, startX: 0, startY: 0, moved: false };

function node(tag, text, className) {
  const result = document.createElement(tag);
  if (text !== undefined && text !== null && text !== "") result.textContent = text;
  if (className) result.className = className;
  return result;
}

async function request(path, options) {
  const response = await fetch(path, options);
  const isJson = response.headers.get("Content-Type")?.includes("application/json");
  if (response.status === 401 || (response.status === 404 && !isJson && path.startsWith("/_short_drama/"))) {
    sessionStorage.removeItem("apiBase");
    throw new Error("会话已失效，请从桌面「见仙创作台」重新打开。");
  }
  if (!isJson) throw new Error("创作台后台返回了无效响应，请重新打开创作台。");
  const payload = await response.json();
  if (!response.ok) {
    if (response.status === 409) throw new Error("文件已被其他工具修改。请保留当前编辑内容，关闭后重新读取仓库版本。");
    if (response.status === 404 && /\/api\/assets\?/.test(path)) {
      throw new Error("当前后台版本无法读取资产，请从桌面「见仙创作台」重新打开。");
    }
    throw new Error(payload.error || "读取失败");
  }
  return payload;
}

function api(route, params = {}) {
  const base = sessionStorage.getItem("apiBase");
  if (!base) throw new Error("请从桌面「见仙创作台」重新打开。");
  return `${base}/api/${route}?${new URLSearchParams({ project: "beyondsight", ...params })}`;
}

function documentButton(doc) {
  const button = node("button", doc.title, "document");
  button.type = "button";
  button.onclick = () => openDocument(doc);
  return button;
}

function confirmPrompt() {
  return !assetBusy && (element("asset-prompt").value === savedPrompt ||
    window.confirm("放弃当前角度未保存的提示词？"));
}

/* =========================================================================
   唯一底稿 Markdown 解析引擎（零硬编码剧情，直读 M01-M06.md）
   ========================================================================= */

const KIND_MAP = { "节点": "scene", "启瞳": "active_eye", "互动": "choice", "坏结局": "bad_end", "结局": "end" };

function isInteractiveKind(kind) {
  return kind === "choice" || kind === "active_eye";
}

function parseAssignments(raw) {
  const writes = {};
  if (!raw) return writes;
  for (const part of raw.split(",")) {
    const piece = part.trim();
    if (!piece || !piece.includes("=")) continue;
    const [k, v] = piece.split("=").map((s) => s.trim());
    if (k && v) writes[k] = v;
  }
  return writes;
}

function evalCond(cond, state) {
  if (!cond) return true;
  const orGroups = cond.split("|").map((s) => s.trim()).filter(Boolean);
  for (const group of orGroups) {
    let ok = true;
    for (const atom of group.split("&").map((s) => s.trim()).filter(Boolean)) {
      const m = atom.match(/^([a-zA-Z0-9_]+)\s*(==|!=)\s*([a-zA-Z0-9_]+)$/);
      if (!m) continue;
      const [, key, op, val] = m;
      const cur = state[key];
      if (op === "==" && cur !== val) { ok = false; break; }
      if (op === "!=" && cur === val) { ok = false; break; }
    }
    if (ok) return true;
  }
  return false;
}

function parseBeatLine(text, beat) {
  const trimmed = text.trim();
  if (!trimmed) return;
  const dm = text.match(/^\s*-\s*(?:\[IF\s+([^\]]+)\]\s*)?\*\*([^*]+)\*\*[：:]\s*(.+?)\s*$/);
  if (dm) {
    beat.dialogues.push({ cond: dm[1]?.trim() || null, speaker: dm[2].trim(), text: dm[3].trim() });
    return;
  }
  const vm = text.match(/^\s*(?:\[IF\s+([^\]]+)\]\s*)?(?:△\s*)?(.+?)\s*$/);
  if (vm) {
    beat.visuals.push({ cond: vm[1]?.trim() || null, text: vm[2].trim() });
  }
}

function parseMasterScripts(scriptDocs) {
  const acts = [];
  const nodes = [];
  const nodeMap = new Map();
  const castSet = new Set();

  for (const doc of scriptDocs) {
    let actNum = Number(doc.actId.replace(/\D/g, "")) || acts.length + 1;
    let actTitle = doc.actTitle;
    let actSummary = "";
    const lines = doc.content.split(/\r?\n/);

    let cur = null;
    let curBeat = null;
    let inJumpBlock = false;

    for (let i = 0; i < lines.length; i++) {
      const rawLine = lines[i];
      const stripped = rawLine.trim();

      if (!cur) {
        const hm = stripped.match(/^#\s+M(\d+)\s*《([^》]+)》/);
        if (hm) {
          actNum = Number(hm[1]);
          actTitle = hm[2].trim();
          continue;
        }
        if (stripped.startsWith(">") && !actSummary) {
          actSummary = stripped.replace(/^>\s*/, "").replace(/\*\*/g, "").trim();
          continue;
        }
      }

      const nm = stripped.match(/^###\s+(节点|启瞳|互动|坏结局|结局)\s+`([a-z0-9._]+)`\s*[｜|·:-]\s*(.+?)\s*$/);
      if (nm) {
        const [, kindCn, id, title] = nm;
        cur = {
          id,
          kind: KIND_MAP[kindCn],
          kindCn,
          act: actNum,
          actCode: `M0${actNum}`,
          docPath: doc.path,
          docTitle: `${doc.actId} ${actTitle}`,
          line: i + 1,
          title: title.trim(),
          setting: "",
          env: "",
          timeoutSec: "5s",
          cast: [],
          continuity: "",
          precond: null,
          note: "",
          verdict: "",
          prompt: "",
          beats: [],
          options: [],
          jumps: [],
          rewind: null,
          outcomes: {},
          incoming: [],
        };
        nodes.push(cur);
        nodeMap.set(id, cur);
        curBeat = null;
        inJumpBlock = false;
        continue;
      }

      if (!cur || !stripped || stripped === "---") {
        if (stripped === "---") inJumpBlock = false;
        continue;
      }

      if (inJumpBlock) {
        const jcm = rawLine.match(/^\s*-\s*\[IF\s+([^\]]+)\]\s*→\s*`([a-z0-9._]+)`\s*$/);
        if (jcm) {
          cur.jumps.push({ cond: jcm[1].trim(), next: jcm[2] });
          continue;
        }
        inJumpBlock = false;
      }

      const jim = stripped.match(/^→\s*\*\*跳转\*\*[：:]\s*`([a-z0-9._]+)`\s*$/);
      if (jim) {
        cur.jumps.push({ cond: null, next: jim[1] });
        curBeat = null;
        continue;
      }
      if (/^→\s*\*\*跳转\*\*[：:]?\s*$/.test(stripped)) {
        inJumpBlock = true;
        curBeat = null;
        continue;
      }
      const rwm = stripped.match(/^↺\s*\*\*回退\*\*[：:]\s*「([^」]+)」\s*→\s*`([a-z0-9._]+)`\s*$/);
      if (rwm) {
        cur.rewind = { text: rwm[1].trim(), next: rwm[2] };
        curBeat = null;
        continue;
      }

      if (cur.kind === "choice") {
        const pm = stripped.match(/^>\s*\*\*情境\*\*[：:]\s*(.+?)\s*$/);
        if (pm) { cur.prompt = pm[1]; continue; }
        const om = stripped.match(
          /^-\s*(?:\[IF\s+([^\]]+)\]\s*)?\*\*选项\s*([A-Z0-9]+)\*\*[：:]\s*「([^」]+)」\s*→\s*`([a-z0-9._]+)`(?:（写入\s*`([^`]+)`）)?\s*$/
        );
        if (om) {
          cur.options.push({
            cond: om[1]?.trim() || null,
            code: om[2],
            labelPrefix: `选项 ${om[2]}`,
            text: om[3].trim(),
            next: om[4],
            writes: parseAssignments(om[5]),
          });
          continue;
        }
      }

      if (cur.kind === "active_eye") {
        const em = stripped.match(
          /^-\s*(?:\[IF\s+([^\]]+)\]\s*)?\*\*(启瞳|敛目)\*\*[：:]\s*「([^」]+)」\s*→\s*`([a-z0-9._]+)`(?:（写入\s*`([^`]+)`）)?\s*$/
        );
        if (em) {
          const isEye = em[2] === "启瞳";
          cur.options.push({
            cond: em[1]?.trim() || null,
            code: isEye ? "EYE" : "HOLD",
            labelPrefix: isEye ? "👁️ 启瞳" : "敛目",
            text: em[3].trim(),
            next: em[4],
            writes: parseAssignments(em[5]),
          });
          continue;
        }
      }

      const mm = stripped.match(/^-\s*\*\*(时空|出场|连戏|前置|备注|判词|当下|仙路|羁绊|暗涌|时限|环境|画面)\*\*[：:]\s*(.+?)\s*$/);
      if (mm && !curBeat) {
        const [, key, val] = mm;
        if (key === "时空") cur.setting = val;
        else if (key === "出场") {
          cur.cast = val.split(/[、，,/]/).map((s) => s.replace(/（[^）]*）/g, "").trim()).filter(Boolean);
          for (const c of cur.cast) castSet.add(c);
        } else if (key === "连戏") cur.continuity = val;
        else if (key === "前置") cur.precond = val.replace(/`/g, "").trim();
        else if (key === "备注") cur.note = val;
        else if (key === "判词") cur.verdict = val;
        else if (key === "当下") cur.outcomes.immediate = val;
        else if (key === "仙路") cur.outcomes.short = val;
        else if (key === "羁绊") cur.outcomes.mid = val;
        else if (key === "暗涌") cur.outcomes.long = val;
        else if (key === "时限") cur.timeoutSec = val;
        else if (key === "环境") cur.env = val;
        else if (key === "画面") cur.prompt = val.replace(/^△\s*/, "").trim();
        continue;
      }

      if (cur.kind === "scene" || cur.kind === "bad_end") {
        const bm = stripped.match(/^(\d+)\.\s*(.*)$/);
        if (bm) {
          curBeat = { num: Number(bm[1]), visuals: [], dialogues: [] };
          cur.beats.push(curBeat);
          if (bm[2]) parseBeatLine(bm[2], curBeat);
          continue;
        }
        if (!curBeat) {
          curBeat = { num: 1, visuals: [], dialogues: [] };
          cur.beats.push(curBeat);
        }
        parseBeatLine(rawLine, curBeat);
      }
    }

    acts.push({ id: actNum, code: `M0${actNum}`, title: actTitle, summary: actSummary, path: doc.path });
  }

  // Build edges and incoming links
  const edges = [];
  for (const n of nodes) {
    if (n.kind === "scene") {
      for (const j of n.jumps) {
        if (!nodeMap.has(j.next)) continue;
        edges.push({ from: n.id, to: j.next, label: formatCondShort(j.cond), kind: "normal", cond: j.cond });
        nodeMap.get(j.next).incoming.push(n.id);
      }
    } else if (isInteractiveKind(n.kind)) {
      for (const opt of n.options) {
        if (!nodeMap.has(opt.next)) continue;
        const target = nodeMap.get(opt.next);
        const isBe = target.kind === "bad_end";
        const writeTags = Object.entries(opt.writes).map(([k, v]) => describeWrite(k, v).short).join(" · ");
        const codeTag = n.kind === "active_eye" ? (opt.code === "EYE" ? "启瞳" : "敛目") : opt.code;
        const shortLabel = isBe ? `${codeTag}·坏结局` : writeTags ? `${codeTag} · ${writeTags}` : codeTag;
        edges.push({
          from: n.id,
          to: opt.next,
          label: shortLabel,
          kind: isBe ? "be" : "normal",
          code: opt.code,
          cond: opt.cond,
        });
        target.incoming.push(n.id);
      }
    } else if (n.kind === "bad_end" && n.rewind && nodeMap.has(n.rewind.next)) {
      edges.push({ from: n.id, to: n.rewind.next, label: "回退", kind: "rewind" });
    }
  }

  const layout = computeDiamondLayout(acts, nodes, nodeMap);
  return { acts, nodes, nodeMap, edges, castList: [...castSet], layout };
}

function formatCondShort(cond) {
  if (!cond) return "";
  return cond
    .replace(/suspicion == fatal/g, "暴露熔断→死局")
    .replace(/suspicion != fatal/g, "未熔断")
    .replace(/leverage == none/g, "无筹码→淘汰")
    .replace(/leverage == solid/g, "筹码足")
    .replace(/heroine_route == /g, "")
    .replace(/dao_choice == /g, "")
    .replace(/sword_style == /g, "")
    .replace(/route_m01 == /g, "")
    .replace(/eye_stance == /g, "")
    .replace(/ & /g, "+");
}

/* =========================================================================
   对称菱形无限画布自动布局引擎
   ========================================================================= */

const CARD_W = 206;
const CARD_H = 92;
const LAYER_GAP_Y = 138;
const ACT_PAD_TOP = 64;
const ACT_PAD_BOTTOM = 38;
const ACT_GAP_Y = 44;

function extractNodeAxisInfo(n, fallbackRealm = "炼气一层", fallbackDay = "第 0 日") {
  if (n.id === "m01.cold") {
    return { day: "倒叙 · 第10日", realm: "炼气一层", sub: "断桥悬念引子", isOrigin: false };
  }
  if (n.id === "m01.lecture") {
    return { day: "第 0 日", realm: "炼气一层", sub: "灵气亲和入山底线", isOrigin: true };
  }
  let day = fallbackDay;
  const dm = (n.setting || "").match(/第\s*(\d+)\s*日(?:至第\s*(\d+)\s*日)?/);
  if (dm) {
    day = dm[2] ? `第 ${dm[1]}–${dm[2]} 日` : `第 ${dm[1]} 日`;
  }
  let realm = fallbackRealm;
  const textPool = `${n.continuity || ""} ${n.title || ""}`;
  const luSeg = (n.continuity || "").split("｜").find((s) => s.includes("陆寻")) || textPool;
  const rm = luSeg.match(/炼气([一二三四五六七八九十]+层)/);
  if (rm) {
    realm = `炼气${rm[1]}`;
  }
  return { day, realm, sub: "", isOrigin: false };
}

function computeDiamondLayout(acts, nodes, nodeMap) {
  const positions = new Map();
  const lanes = [];
  const axisTicks = [];
  let cursorY = 36;
  let runningRealm = "炼气一层";
  let runningDay = "第 0 日";

  for (const act of acts) {
    const actMain = nodes.filter((n) => n.act === act.id && n.kind !== "bad_end");
    const actBe = nodes.filter((n) => n.act === act.id && n.kind === "bad_end");
    const actIds = new Set(actMain.map((n) => n.id));

    // Longest-path topological rank within this act so diamond splits/merges align cleanly
    const rank = new Map();
    for (const n of actMain) rank.set(n.id, 0);
    for (let pass = 0; pass < actMain.length; pass++) {
      let changed = false;
      for (const n of actMain) {
        const r = rank.get(n.id);
        const outs = isInteractiveKind(n.kind)
          ? n.options.map((o) => o.next)
          : n.jumps.map((j) => j.next);
        for (const to of outs) {
          if (actIds.has(to) && rank.get(to) < r + 1) {
            rank.set(to, r + 1);
            changed = true;
          }
        }
      }
      if (!changed) break;
    }

    const byLayer = new Map();
    let maxRank = 0;
    for (const n of actMain) {
      const r = rank.get(n.id) || 0;
      if (r > maxRank) maxRank = r;
      if (!byLayer.has(r)) byLayer.set(r, []);
      byLayer.get(r).push(n);
    }

    const laneTop = cursorY;
    const innerStartY = cursorY + ACT_PAD_TOP;
    let prevTickKey = "";

    for (let r = 0; r <= maxRank; r++) {
      const row = byLayer.get(r) || [];
      const y = innerStartY + r * LAYER_GAP_Y;
      const count = row.length;
      const gapX = count >= 6 ? 224 : count >= 4 ? 248 : count === 3 ? 310 : 280;
      row.forEach((n, idx) => {
        const centerX = (idx - (count - 1) / 2) * gapX;
        positions.set(n.id, { x: centerX - CARD_W / 2, y, cx: centerX, cy: y + CARD_H / 2 });
      });

      const sceneRow = row.filter((n) => n.kind === "scene");
      if (sceneRow.length) {
        const prevRealm = runningRealm;
        let rowInfo = null;
        for (const sn of sceneRow) {
          const info = extractNodeAxisInfo(sn, runningRealm, runningDay);
          if (!rowInfo || info.realm !== prevRealm || info.isOrigin) rowInfo = info;
        }
        if (rowInfo) {
          const isBreak = !rowInfo.id && rowInfo.realm !== prevRealm && prevRealm !== "";
          runningDay = rowInfo.day;
          runningRealm = rowInfo.realm;
          const tickKey = `${rowInfo.day}|${rowInfo.realm}|${rowInfo.isOrigin}`;
          if (tickKey !== prevTickKey) {
            prevTickKey = tickKey;
            axisTicks.push({
              y: y + 10,
              day: rowInfo.day,
              realm: rowInfo.realm,
              sub: rowInfo.sub,
              isOrigin: rowInfo.isOrigin,
              isBreakthrough: isBreak && rowInfo.day !== "倒叙 · 第10日",
            });
          }
        }
      }
    }

    // Place Bad Endings cleanly to the right of their parent choice node so they never skew the central diamond
    for (const be of actBe) {
      const parentId = be.rewind?.next || be.incoming[0];
      const pPos = parentId && positions.get(parentId);
      const cx = pPos ? Math.max(pPos.cx + 340, 390) : 420;
      const y = pPos ? pPos.y + 8 : innerStartY;
      positions.set(be.id, { x: cx - 190 / 2, y, cx, cy: y + CARD_H / 2 });
    }

    const laneHeight = ACT_PAD_TOP + (maxRank + 1) * LAYER_GAP_Y - (LAYER_GAP_Y - CARD_H) + ACT_PAD_BOTTOM;
    lanes.push({
      act,
      x: -740,
      y: laneTop,
      width: 1480,
      height: laneHeight,
    });
    cursorY = laneTop + laneHeight + ACT_GAP_Y;
  }

  return { positions, lanes, axisTicks, totalHeight: cursorY, minX: -940, maxX: 760 };
}

/* =========================================================================
   当前激活周目推演（驱动金线高亮 + 单周目电影顺读）
   ========================================================================= */

function computeActiveWalk(graph) {
  if (!graph || !graph.nodes.length) return { visitedIds: new Set(), activeEdges: new Set(), steps: [], state: {} };
  const state = {};
  const visitedIds = new Set();
  const activeEdges = new Set();
  const steps = [];

  let curId = graph.nodes[0].id;
  let guard = 0;
  while (curId && graph.nodeMap.has(curId) && guard++ < 200) {
    const n = graph.nodeMap.get(curId);
    visitedIds.add(curId);
    steps.push({ node: n, stateSnapshot: { ...state } });

    if (n.kind === "end" || n.kind === "bad_end") break;

    if (n.kind === "scene") {
      const matched = n.jumps.find((j) => evalCond(j.cond, state));
      if (!matched) break;
      activeEdges.add(`${curId}->${matched.next}`);
      curId = matched.next;
    } else if (isInteractiveKind(n.kind)) {
      const preChoiceState = { ...state };
      const allAvail = n.options.filter((o) => evalCond(o.cond, preChoiceState));
      const nonBeOpts = allAvail.filter((o) => graph.nodeMap.get(o.next)?.kind !== "bad_end");
      const pool = nonBeOpts.length ? nonBeOpts : allAvail;
      if (!pool.length) break;
      const wantedCode = routeChoices[curId];
      const exactWanted = allAvail.find((o) => o.code === wantedCode);
      const chosen = exactWanted || pool[0];
      Object.assign(state, chosen.writes);
      activeEdges.add(`${curId}->${chosen.next}`);
      steps[steps.length - 1].chosenOption = chosen;
      steps[steps.length - 1].availableOptions = allAvail;
      curId = chosen.next;
    }
  }

  return { visitedIds, activeEdges, steps, state };
}

function buildOptionConsequenceBox(opt, parentChoiceId) {
  const box = node("div", "", "conseq-box");
  const target = storyGraph?.nodeMap.get(opt.next);
  if (target) {
    const isBe = target.kind === "bad_end";
    const headLine = node("div", "", `conseq-target ${isBe ? "tone-danger" : ""}`);
    headLine.append(
      node("strong", isBe ? "即时死局：" : "即时结果："),
      document.createTextNode(`${target.title}`)
    );
    box.append(headLine);
    const summaryText = isBe ? target.verdict : (target.continuity || target.note || "");
    if (summaryText) {
      box.append(node("div", summaryText, "conseq-desc"));
    }
  }

  const writeEntries = Object.entries(opt.writes || {});
  if (writeEntries.length) {
    const badgeRow = node("div", "", "conseq-badges");
    for (const [k, v] of writeEntries) {
      const info = describeWrite(k, v);
      const badge = node("span", `${info.short}：${info.desc}`, `conseq-tag tone-${info.tone}`);
      badgeRow.append(badge);
    }
    box.append(badgeRow);

    const impactNotes = writeEntries.flatMap(([k, v]) => DOWNSTREAM_NOTES[`${k}=${v}`] || []);
    if (impactNotes.length) {
      const chainList = node("div", "", "conseq-notes");
      chainList.append(node("strong", "对后续剧情的具体影响（点击可跳转对应场次）："));
      for (const item of impactNotes) {
        const targetNode = storyGraph?.nodeMap.get(item.nodeId);
        if (!targetNode || targetNode.id === opt.next) continue;
        const isDanger = targetNode.kind === "bad_end" || item.text.includes("死局");
        const rowBtn = node("button", `↳ ${item.text}`, `conseq-note-btn ${isDanger ? "pill-danger" : ""}`);
        rowBtn.type = "button";
        rowBtn.onclick = (ev) => {
          ev.stopPropagation();
          if (parentChoiceId) routeChoices[parentChoiceId] = opt.code;
          focusOnNode(targetNode.id);
        };
        chainList.append(rowBtn);
      }
      if (chainList.childElementCount > 1) box.append(chainList);
    }
  }
  return box;
}

/* =========================================================================
   剧情画布 UI 渲染（周目栏 + 无限画布 + 节点检视器 + 电影顺读 + 场记总表）
   ========================================================================= */

function renderRouteBar(walk) {
  const bar = element("route-bar");
  const groups = [
    {
      label: "M01 五更",
      choiceId: "m01.choice",
      items: [["A", "查兽栏"], ["B", "护药圃"]],
    },
    {
      label: "M01 后手",
      choiceId: routeChoices["m01.choice"] === "B" ? "m01.choice.herb" : "m01.choice.trace",
      items: [["B", "摸暗道(稳)"], ["A", "抓内鬼(断线)"]],
    },
    {
      label: "M02 偏殿启瞳",
      choiceId: "m02.eye.trial",
      items: [["HOLD", "敛目(零暴露)"], ["EYE", "启瞳(窥筑基)"]],
    },
    {
      label: "M02 出牌",
      choiceId: routeChoices["m02.eye.trial"] === "EYE" ? "m02.choice.bluff" : "m02.choice.blind",
      items: routeChoices["m02.eye.trial"] === "EYE"
        ? [["B", "借泥敲山(warn)"], ["A", "指隔气锦(fatal)"]]
        : [["B", "三更截银(保手)"], ["A", "认栽(周野废手)"]],
    },
    {
      label: "M03 石廊启瞳",
      choiceId: "m03.eye.probe",
      items: [["EYE", "启瞳(结剑盟)"], ["HOLD", "敛目(盲审)"]],
    },
    {
      label: "M03 窄台",
      choiceId: "m03.choice.marrow",
      items: [["A", "孤剑三连"], ["B", "韩峥结义"], ["C", "退缩(无芝BE2)"]],
    },
    {
      label: "M04 红颜",
      choiceId: "m04.choice",
      items: [["A", "裴照雪"], ["B", "秦晚"], ["C", "苏禾"]],
    },
    {
      label: "M05 仙路",
      choiceId: "m05.choice",
      items: [["A", "藏天(破母盘)"], ["B", "开道(护百门)"]],
    },
  ];

  const children = groups.map((g) => {
    const wrap = node("div", "", "route-group");
    wrap.append(node("strong", `${g.label}：`));
    for (const [code, text] of g.items) {
      const btn = node("button", text, "route-pill");
      btn.type = "button";
      btn.setAttribute("aria-pressed", String(routeChoices[g.choiceId] === code));
      btn.onclick = () => {
        routeChoices[g.choiceId] = code;
        refreshCanvasViews();
      };
      wrap.append(btn);
    }
    return wrap;
  });

  const lastNode = walk.steps[walk.steps.length - 1]?.node;
  const endLabel = lastNode ? `当前周目 → ${lastNode.title}（经 ${walk.steps.length} 节点）` : "";
  if (endLabel) children.push(node("span", endLabel, "route-summary"));
  bar.replaceChildren(...children);
}

function applyCamera() {
  element("canvas-stage").style.transform = `translate(${cam.x}px, ${cam.y}px) scale(${cam.scale})`;
  element("zoom-label").textContent = `${Math.round(cam.scale * 100)}%`;
}

function fitCanvasToViewport() {
  if (!storyGraph) return;
  const vp = element("canvas-viewport");
  const rect = vp.getBoundingClientRect();
  if (!rect.width || !rect.height) return;
  const scaleX = (rect.width - 60) / 1720;
  const scaleY = (rect.height - 50) / Math.max(storyGraph.layout.totalHeight, 800);
  cam.scale = Math.max(0.32, Math.min(0.95, Math.min(scaleX, scaleY)));
  cam.x = rect.width / 2 + 80 * cam.scale;
  cam.y = 24;
  applyCamera();
}

function focusOnAct(actId) {
  if (!storyGraph) return;
  const lane = storyGraph.layout.lanes.find((l) => l.act.id === actId);
  if (!lane) return;
  const vp = element("canvas-viewport").getBoundingClientRect();
  cam.scale = Math.max(cam.scale, 0.78);
  cam.x = vp.width / 2;
  cam.y = 24 - lane.y * cam.scale;
  applyCamera();
}

function focusOnNode(nodeId) {
  if (!storyGraph || !storyGraph.layout.positions.has(nodeId)) return;
  selectedNodeId = nodeId;
  const pos = storyGraph.layout.positions.get(nodeId);
  const vp = element("canvas-viewport").getBoundingClientRect();
  cam.scale = Math.max(cam.scale, 0.85);
  cam.x = vp.width / 2 - pos.cx * cam.scale;
  cam.y = vp.height / 2 - pos.cy * cam.scale;
  applyCamera();
  refreshCanvasViews();
}

function renderDiamondGraph(walk) {
  const { lanes, positions, axisTicks, totalHeight } = storyGraph.layout;

  // Act jump buttons
  element("act-jumps").replaceChildren(
    ...storyGraph.acts.map((act) => {
      const btn = node("button", `${act.code} ${act.title}`);
      btn.type = "button";
      btn.onclick = () => focusOnAct(act.id);
      return btn;
    })
  );

  // Left Vertical Time & Cultivation Axis Rail
  const axisRail = node("div", "", "canvas-yaxis");
  axisRail.style.left = "-925px";
  axisRail.style.top = "36px";
  axisRail.style.height = `${Math.max(totalHeight - 60, 400)}px`;
  const axisHead = node("div", "纵轴：世界时间 × 陆寻修为", "yaxis-head");
  axisRail.append(axisHead, node("div", "", "yaxis-spine"));

  const tickNodes = (axisTicks || []).map((t) => {
    const tick = node(
      "div",
      "",
      `yaxis-tick ${t.isOrigin ? "tick-origin" : ""} ${t.isBreakthrough ? "tick-break" : ""}`
    );
    tick.style.top = `${t.y - 36}px`;
    tick.append(
      node("div", t.day, "tick-day"),
      node("div", `${t.isBreakthrough ? "▲ 破入 " : ""}${t.realm}`, "tick-realm")
    );
    if (t.sub) tick.append(node("div", t.sub, "tick-sub"));
    return tick;
  });
  axisRail.append(...tickNodes);

  // Act swimlanes
  element("canvas-lanes").replaceChildren(
    axisRail,
    ...lanes.map((l) => {
      const box = node("div", "", "act-lane");
      box.style.left = `${l.x}px`;
      box.style.top = `${l.y}px`;
      box.style.width = `${l.width}px`;
      box.style.height = `${l.height}px`;
      const head = node("div", "", "act-lane-header");
      head.append(
        node("span", `${l.act.code}《${l.act.title}》`, "act-lane-title"),
        node("span", l.act.summary, "act-lane-sub")
      );
      box.append(head);
      return box;
    })
  );

  // SVG Bezier edges with arrow markers
  const svg = element("canvas-edges");
  const ns = "http://www.w3.org/2000/svg";
  const defs = document.createElementNS(ns, "defs");
  const mkMarker = (id, color) => {
    const marker = document.createElementNS(ns, "marker");
    marker.setAttribute("id", id);
    marker.setAttribute("viewBox", "0 0 10 10");
    marker.setAttribute("refX", "8");
    marker.setAttribute("refY", "5");
    marker.setAttribute("markerWidth", "6");
    marker.setAttribute("markerHeight", "6");
    marker.setAttribute("orient", "auto-start-reverse");
    const path = document.createElementNS(ns, "path");
    path.setAttribute("d", "M 0 1.5 L 8.5 5 L 0 8.5 z");
    path.setAttribute("fill", color);
    marker.append(path);
    return marker;
  };
  defs.append(mkMarker("arr-norm", "#9fb0a4"), mkMarker("arr-act", "#b57c1e"), mkMarker("arr-be", "#cf8585"));

  const svgNodes = [defs];
  for (const edge of storyGraph.edges) {
    const p1 = positions.get(edge.from);
    const p2 = positions.get(edge.to);
    if (!p1 || !p2) continue;
    const isActive = walk.activeEdges.has(`${edge.from}->${edge.to}`);
    let d;
    let midX;
    let midY;

    if (edge.kind === "rewind") {
      const x1 = p1.x;
      const y1 = p1.cy + 12;
      const x2 = p2.x + CARD_W;
      const y2 = p2.cy + 12;
      midX = (x1 + x2) / 2;
      midY = Math.max(y1, y2) + 26;
      d = `M ${x1} ${y1} Q ${midX} ${midY + 14}, ${x2} ${y2}`;
    } else if (edge.kind === "be") {
      const x1 = p1.x + CARD_W;
      const y1 = p1.cy - 6;
      const x2 = p2.x;
      const y2 = p2.cy - 6;
      midX = (x1 + x2) / 2;
      midY = (y1 + y2) / 2 - 8;
      d = `M ${x1} ${y1} C ${x1 + 55} ${y1}, ${x2 - 55} ${y2}, ${x2} ${y2}`;
    } else {
      const x1 = p1.cx;
      const y1 = p1.y + CARD_H;
      const x2 = p2.cx;
      const y2 = p2.y;
      const dy = Math.max(36, (y2 - y1) * 0.5);
      midX = (x1 + x2) / 2;
      midY = (y1 + y2) / 2;
      d = `M ${x1} ${y1} C ${x1} ${y1 + dy}, ${x2} ${y2 - dy}, ${x2} ${y2}`;
    }

    const pathEl = document.createElementNS(ns, "path");
    pathEl.setAttribute("d", d);
    pathEl.setAttribute(
      "class",
      `edge-path ${isActive ? "edge-active" : ""} ${edge.kind === "be" ? "edge-be" : ""} ${edge.kind === "rewind" ? "edge-rewind" : ""}`
    );
    pathEl.setAttribute(
      "marker-end",
      isActive ? "url(#arr-act)" : edge.kind === "be" || edge.kind === "rewind" ? "url(#arr-be)" : "url(#arr-norm)"
    );
    svgNodes.push(pathEl);

    if (edge.label && edge.kind !== "rewind") {
      const textLen = edge.label.length * 10 + 12;
      const rect = document.createElementNS(ns, "rect");
      rect.setAttribute("x", String(midX - textLen / 2));
      rect.setAttribute("y", String(midY - 9));
      rect.setAttribute("width", String(textLen));
      rect.setAttribute("height", "17");
      rect.setAttribute("class", `edge-label-bg ${isActive ? "edge-active" : ""}`);
      const txt = document.createElementNS(ns, "text");
      txt.setAttribute("x", String(midX));
      txt.setAttribute("y", String(midY + 3));
      txt.setAttribute("text-anchor", "middle");
      txt.setAttribute("class", `edge-label-text ${isActive ? "edge-active" : ""}`);
      txt.textContent = edge.label;
      svgNodes.push(rect, txt);
    }
  }
  svg.replaceChildren(...svgNodes);

  // Node HTML cards
  element("canvas-nodes").replaceChildren(
    ...storyGraph.nodes.map((n) => {
      const pos = positions.get(n.id);
      const card = node("button", "", `g-node kind-${n.kind}`);
      card.type = "button";
      if (walk.visitedIds.has(n.id)) card.classList.add("on-route");
      if (n.id === selectedNodeId) card.classList.add("selected");
      if (selectedCastFilter && !n.cast.includes(selectedCastFilter)) card.classList.add("dimmed");
      card.style.left = `${pos.x}px`;
      card.style.top = `${pos.y}px`;

      const top = node("div", "", "g-node-top");
      const badgeLabel = n.kind === "active_eye"
        ? `◈ ${n.kindCn}`
        : n.kind === "choice"
          ? `◆ ${n.kindCn}`
          : n.kind === "end"
            ? `★ ${n.kindCn}`
            : n.kind === "bad_end"
              ? `✕ ${n.kindCn}`
              : n.kindCn;
      top.append(node("span", badgeLabel, "g-badge"), node("span", n.id, "g-node-id"));
      const title = node("div", n.title, "g-node-title");
      const metaText = n.kind === "active_eye"
        ? `限时 ${n.timeoutSec || "5s"} ｜ ${n.env || "动态启瞳窗口"}`
        : n.kind === "choice"
          ? `${n.options.length} 个分支选项`
          : n.cast.length
            ? `出场：${n.cast.join("、")}`
            : n.setting || n.verdict;
      const meta = node("div", metaText, "g-node-meta");
      card.append(top, title, meta);
      card.onclick = (ev) => {
        ev.stopPropagation();
        if (cam.moved) return;
        selectedNodeId = n.id;
        refreshCanvasViews();
      };
      return card;
    })
  );
}

function renderInspector(walk) {
  const pane = element("node-inspector");
  const n = storyGraph?.nodeMap.get(selectedNodeId) || storyGraph?.nodes[0];
  if (!n) {
    pane.replaceChildren(node("p", "点击画布节点查看完整场记与台词。", "muted"));
    return;
  }

  const stepMatch = walk.steps.find((s) => s.node.id === n.id);
  const activeState = stepMatch ? stepMatch.stateSnapshot : walk.state;

  const head = node("div", "", "inspector-head");
  head.append(
    node("div", `${n.actCode} · ${n.kindCn} · ${n.id}`, "inspector-id"),
    node("h3", n.title)
  );
  const actions = node("div", "", "inspector-actions");
  const editBtn = node("button", "定位并编辑本场底稿", "btn-primary");
  editBtn.type = "button";
  editBtn.onclick = () => openDocument({ title: n.docTitle, path: n.docPath }, { jumpNodeId: n.id, autoEdit: true });
  const readBtn = node("button", "阅读整幕原文");
  readBtn.type = "button";
  readBtn.onclick = () => openDocument({ title: n.docTitle, path: n.docPath }, { jumpNodeId: n.id, autoEdit: false });
  actions.append(editBtn, readBtn);
  head.append(actions);

  const children = [head];

  const metaRows = [];
  if (n.setting) metaRows.push(["时空", n.setting]);
  if (n.env) metaRows.push(["启瞳环境", `${n.timeoutSec || "5s"} ｜ ${n.env}`]);
  if (n.cast.length) metaRows.push(["出场", n.cast.join("、")]);
  if (n.continuity) metaRows.push(["连戏", n.continuity]);
  if (n.precond) metaRows.push(["前置条件", n.precond]);
  if (n.verdict) metaRows.push(["判词", n.verdict]);

  if (metaRows.length) {
    const metaBox = node("div", "", "meta-list");
    for (const [k, v] of metaRows) {
      const row = node("div", "", "meta-row");
      row.append(node("strong", `${k}：`), document.createTextNode(v));
      metaBox.append(row);
    }
    children.push(metaBox);
  }

  if (n.note) {
    children.push(node("div", `导演/设定备注：${n.note}`, "note-box"));
  }

  if (isInteractiveKind(n.kind)) {
    children.push(node("p", `${n.kind === "active_eye" ? "压迫画面" : "情境"}：${n.prompt}`, "vis-line"));
    for (const opt of n.options) {
      const card = node("div", "", "beat-card");
      const active = evalCond(opt.cond, activeState);
      if (!active) card.classList.add("inactive-branch");
      const top = node("div", `${opt.labelPrefix || `选项 ${opt.code}`} → ${opt.next}`, "beat-num");
      const txt = node("div", `「${opt.text}」`, "vis-line");
      if (opt.cond) txt.prepend(node("span", `前置 ${opt.cond}`, "cond-tag"));
      card.append(top, txt, buildOptionConsequenceBox(opt, n.id));
      const jumpBtn = node("button", `切换至此分支并定位 ${opt.next}`, "jump-pill");
      jumpBtn.type = "button";
      jumpBtn.onclick = () => {
        routeChoices[n.id] = opt.code;
        focusOnNode(opt.next);
      };
      card.append(jumpBtn);
      children.push(card);
    }
  } else if (n.kind === "end") {
    for (const [k, label] of [["immediate", "当下"], ["short", "仙路"], ["mid", "羁绊"], ["long", "暗涌"]]) {
      if (!n.outcomes[k]) continue;
      const card = node("div", "", "beat-card");
      card.append(node("div", label, "beat-num"), node("div", n.outcomes[k], "vis-line"));
      children.push(card);
    }
  } else {
    for (const beat of n.beats) {
      const card = node("div", "", "beat-card");
      card.append(node("div", `画面段 ${n.id} · ${beat.num}`, "beat-num"));
      for (const v of beat.visuals) {
        const line = node("div", "", "vis-line");
        if (v.cond) line.append(node("span", `IF ${v.cond}`, "cond-tag"));
        line.append(document.createTextNode(`△ ${v.text}`));
        if (!evalCond(v.cond, activeState)) line.style.opacity = "0.45";
        card.append(line);
      }
      for (const d of beat.dialogues) {
        const line = node("div", "", "dlg-line");
        if (d.cond) line.append(node("span", `IF ${d.cond}`, "cond-tag"));
        line.append(node("span", `${d.speaker}：`, "dlg-speaker"), document.createTextNode(d.text));
        if (!evalCond(d.cond, activeState)) line.style.opacity = "0.45";
        card.append(line);
      }
      children.push(card);
    }
  }

  // Incoming & outgoing quick navigation
  const navBox = node("div", "", "beat-card");
  navBox.append(node("div", "前后拓扑跳转", "beat-num"));
  const pills = node("div", "", "jump-pills");
  for (const prevId of n.incoming) {
    const b = node("button", `← ${prevId}`, "jump-pill");
    b.type = "button";
    b.onclick = () => focusOnNode(prevId);
    pills.append(b);
  }
  for (const j of n.jumps) {
    const b = node("button", `→ ${j.next}`, "jump-pill");
    b.type = "button";
    b.onclick = () => focusOnNode(j.next);
    pills.append(b);
  }
  if (n.rewind) {
    const b = node("button", `↺ ${n.rewind.next}`, "jump-pill");
    b.type = "button";
    b.onclick = () => focusOnNode(n.rewind.next);
    pills.append(b);
  }
  navBox.append(pills);
  children.push(navBox);

  pane.replaceChildren(...children);
}

function renderLinearReader(walk) {
  const wrap = element("linear-workspace");
  const out = [];
  let lastAct = 0;
  let curRealm = "炼气一层";
  let curDay = "第 0 日";

  for (const step of walk.steps) {
    const n = step.node;
    const st = step.stateSnapshot;
    if (n.act && n.act !== lastAct) {
      lastAct = n.act;
      const actInfo = storyGraph.acts.find((a) => a.id === n.act);
      if (actInfo) {
        const banner = node("div", "", "linear-act-banner");
        banner.append(node("h3", `${actInfo.code}《${actInfo.title}》`), node("p", actInfo.summary, "muted"));
        out.push(banner);
      }
    }

    const prevRealm = curRealm;
    if (n.kind === "scene" || n.kind === "bad_end") {
      const info = extractNodeAxisInfo(n, curRealm, curDay);
      curDay = info.day;
      curRealm = info.realm;
      const isBreak = curRealm !== prevRealm && info.day !== "倒叙 · 第10日";

      const makeAxisGutter = () => {
        const gut = node("aside", "", `linear-axis ${info.isOrigin ? "axis-origin" : ""} ${isBreak ? "axis-break" : ""}`);
        gut.append(
          node("div", curDay, "axis-day"),
          node("div", `${isBreak ? "▲ " : ""}${curRealm}`, "axis-realm")
        );
        if (info.sub) gut.append(node("div", info.sub, "axis-sub"));
        return gut;
      };

      if (n.kind === "scene") {
        if (selectedCastFilter && !n.cast.includes(selectedCastFilter)) continue;
        const rowWrap = node("div", "", "linear-row");
        const card = node("article", "", "linear-scene");
        const head = node("div", "", "linear-scene-head");
        const left = node("div");
        left.append(
          node("h3", `${n.title}`),
          node("div", `${n.id} ｜ ${n.setting}${n.cast.length ? ` ｜ 出场：${n.cast.join("、")}` : ""}`, "linear-scene-meta")
        );
        const editBtn = node("button", "改本场底稿", "jump-pill");
        editBtn.type = "button";
        editBtn.onclick = () => openDocument({ title: n.docTitle, path: n.docPath }, { jumpNodeId: n.id, autoEdit: true });
        head.append(left, editBtn);
        card.append(head);

        if (showDirectorNotes && (n.continuity || n.note)) {
          const notes = [n.continuity ? `【连戏】${n.continuity}` : "", n.note ? `【备注】${n.note}` : ""].filter(Boolean).join("　");
          card.append(node("div", notes, "note-box"));
        }

        for (const beat of n.beats) {
          const vis = beat.visuals.filter((v) => evalCond(v.cond, st));
          const dlgs = beat.dialogues.filter((d) => evalCond(d.cond, st));
          if (!vis.length && !dlgs.length) continue;
          const bDiv = node("div", "", "beat-card");
          bDiv.append(node("div", `段落 ${beat.num}`, "beat-num"));
          for (const v of vis) bDiv.append(node("div", `△ ${v.text}`, "vis-line"));
          for (const d of dlgs) {
            const dl = node("div", "", "dlg-line");
            dl.append(node("span", `${d.speaker}：`, "dlg-speaker"), document.createTextNode(d.text));
            bDiv.append(dl);
          }
          card.append(bDiv);
        }
        rowWrap.append(makeAxisGutter(), card);
        out.push(rowWrap);
        continue;
      }

      if (n.kind === "bad_end" && !selectedCastFilter) {
        const rowWrap = node("div", "", "linear-row");
        const beCard = node("div", "", "linear-be-card");
        beCard.append(node("h3", `✕ 触发死局 · ${n.title}`));
        for (const beat of n.beats) {
          for (const v of beat.visuals.filter((x) => evalCond(x.cond, st))) {
            beCard.append(node("div", `△ ${v.text}`, "vis-line"));
          }
          for (const d of beat.dialogues.filter((x) => evalCond(x.cond, st))) {
            const dl = node("div", "", "dlg-line");
            dl.append(node("span", `${d.speaker}：`, "dlg-speaker"), document.createTextNode(d.text));
            beCard.append(dl);
          }
        }
        if (n.verdict) {
          beCard.append(node("div", `【因果判词】${n.verdict}`, "note-box"));
        }
        if (n.rewind) {
          const rwBtn = node("button", `↺ ${n.rewind.text}（定位至 ${n.rewind.next}）`, "jump-pill pill-danger");
          rwBtn.type = "button";
          rwBtn.onclick = () => focusOnNode(n.rewind.next);
          beCard.append(rwBtn);
        }
        rowWrap.append(makeAxisGutter(), beCard);
        out.push(rowWrap);
        continue;
      }
    }

    if (isInteractiveKind(n.kind) && !selectedCastFilter) {
      const isEyeNode = n.kind === "active_eye";
      const rowWrap = node("div", "", "linear-row");
      const gut = node("aside", "", "linear-axis axis-choice");
      gut.append(
        node("div", curDay, "axis-day"),
        node("div", isEyeNode ? `◈ 启瞳(${n.timeoutSec || "5s"})` : "◆ 抉择点", "axis-realm")
      );
      const cBox = node("div", "", "linear-choice");
      cBox.append(
        node(
          "div",
          `${isEyeNode ? `灵目动态窗口 · ${n.title}${showDirectorNotes && n.env ? ` ｜ ${n.env}` : ""}` : `互动抉择 · ${n.title}（${showDirectorNotes ? "导演视角已展开各选项后果；取消顶部『显示连戏与导演备注』可体验无剧透盲测" : "当前为纯玩家盲测视角，点击选项切换走向"}）`}`,
          "linear-choice-title"
        ),
        node("div", n.prompt, "vis-line")
      );
      const optsWrap = node("div", "", "linear-choice-opts");
      for (const opt of n.options.filter((o) => evalCond(o.cond, st))) {
        const isChosen = step.chosenOption?.code === opt.code;
        const optHolder = node("div", "", "linear-opt-item");
        const btn = node("button", `${isChosen ? "✓ " : ""}${opt.labelPrefix || `选项 ${opt.code}`}：「${opt.text}」`, "linear-opt-btn");
        btn.type = "button";
        btn.setAttribute("aria-pressed", String(isChosen));
        btn.onclick = () => {
          routeChoices[n.id] = opt.code;
          refreshCanvasViews();
        };
        optHolder.append(btn);
        if (showDirectorNotes) {
          optHolder.append(buildOptionConsequenceBox(opt, n.id));
        }
        optsWrap.append(optHolder);
      }
      cBox.append(optsWrap);
      rowWrap.append(gut, cBox);
      out.push(rowWrap);
    } else if (n.kind === "end" && !selectedCastFilter) {
      const rowWrap = node("div", "", "linear-row");
      const gut = node("aside", "", "linear-axis axis-origin");
      gut.append(node("div", "第 102 日", "axis-day"), node("div", `★ ${curRealm}`, "axis-realm"), node("div", "正门入山终局", "axis-sub"));
      const endCard = node("div", "", "linear-end-card");
      endCard.append(node("h3", n.title), node("p", n.verdict, "vis-line"));
      for (const [k, label] of [["immediate", "当下"], ["short", "仙路"], ["mid", "羁绊"], ["long", "暗涌"]]) {
        if (!n.outcomes[k]) continue;
        const line = node("div", "", "dlg-line");
        line.append(node("span", `${label}：`, "dlg-speaker"), document.createTextNode(n.outcomes[k]));
        endCard.append(line);
      }
      rowWrap.append(gut, endCard);
      out.push(rowWrap);
    }
  }
  wrap.replaceChildren(...out);
}

function renderBreakdownTable(walk) {
  const wrap = element("table-workspace");
  const table = node("table", "", "breakdown-table");
  const thead = node("thead");
  const htr = node("tr");
  for (const col of ["幕", "节点 ID", "类型", "标题", "时空", "出场角色", "连戏锚点", "段/词", "底稿"]) {
    htr.append(node("th", col));
  }
  thead.append(htr);

  const tbody = node("tbody");
  for (const n of storyGraph.nodes) {
    if (selectedCastFilter && !n.cast.includes(selectedCastFilter)) continue;
    const tr = node("tr");
    if (walk.visitedIds.has(n.id)) tr.style.background = "#fffdf5";
    const dlgCount = n.beats.reduce((acc, b) => acc + b.dialogues.length, 0);
    const continuityCell = isInteractiveKind(n.kind)
      ? n.options.map((o) => {
          const w = Object.entries(o.writes).map(([k, v]) => describeWrite(k, v).short).join("·");
          return `${o.code}→${o.next}${w ? `(${w})` : ""}`;
        }).join(" ｜ ")
      : (n.continuity || n.verdict || "—");
    tr.append(
      node("td", n.actCode),
      node("td", n.id),
      node("td", n.kindCn),
      node("td", n.title),
      node("td", n.setting || n.env || "—"),
      node("td", n.cast.join("、") || "—"),
      node("td", continuityCell),
      node("td", n.beats.length ? `${n.beats.length}段 / ${dlgCount}句` : `${n.options.length}选项`)
    );
    const actionTd = node("td");
    const locateBtn = node("button", "画布", "jump-pill");
    locateBtn.type = "button";
    locateBtn.onclick = () => {
      setCanvasSubmode("graph");
      focusOnNode(n.id);
    };
    const editBtn = node("button", "编辑", "jump-pill");
    editBtn.type = "button";
    editBtn.style.marginLeft = ".3rem";
    editBtn.onclick = () => openDocument({ title: n.docTitle, path: n.docPath }, { jumpNodeId: n.id, autoEdit: true });
    actionTd.append(locateBtn, editBtn);
    tr.append(actionTd);
    tbody.append(tr);
  }
  table.append(thead, tbody);
  wrap.replaceChildren(table);
}

function refreshCanvasViews() {
  if (!storyGraph) return;
  const walk = computeActiveWalk(storyGraph);
  renderRouteBar(walk);
  if (canvasSubmode === "graph") {
    renderDiamondGraph(walk);
    renderInspector(walk);
  } else if (canvasSubmode === "linear") {
    renderLinearReader(walk);
  } else {
    renderBreakdownTable(walk);
  }
}

function setCanvasSubmode(mode) {
  canvasSubmode = mode;
  element("mode-graph").setAttribute("aria-pressed", String(mode === "graph"));
  element("mode-linear").setAttribute("aria-pressed", String(mode === "linear"));
  element("mode-table").setAttribute("aria-pressed", String(mode === "table"));
  element("graph-workspace").hidden = mode !== "graph";
  element("linear-workspace").hidden = mode !== "linear";
  element("table-workspace").hidden = mode !== "table";
  element("notes-toggle-wrap").hidden = mode !== "linear";
  refreshCanvasViews();
}

async function loadCanvasData(keepCamera = false) {
  const errEl = element("canvas-error");
  errEl.hidden = true;
  try {
    if (!statusCache) statusCache = await request(api("status"));
    const scriptEntries = [];
    for (const act of statusCache.acts) {
      const scriptDoc = act.documents.find((d) => d.stage === "剧本");
      if (scriptDoc) scriptEntries.push({ actId: act.id, actTitle: act.title, path: scriptDoc.path });
    }
    const loadedDocs = await Promise.all(
      scriptEntries.map(async (entry) => {
        const file = await request(api("file", { path: entry.path }));
        return { ...entry, content: file.content };
      })
    );
    storyGraph = parseMasterScripts(loadedDocs);
    canvasLoaded = true;

    // Populate character filter select
    const select = element("cast-filter");
    const prevVal = selectedCastFilter;
    select.replaceChildren(
      new Option("全部角色（不高亮过滤）", ""),
      ...storyGraph.castList.map((c) => new Option(c, c))
    );
    select.value = storyGraph.castList.includes(prevVal) ? prevVal : "";
    selectedCastFilter = select.value;

    if (!storyGraph.nodeMap.has(selectedNodeId)) {
      selectedNodeId = storyGraph.nodes[0]?.id || "m01.cold";
    }
    refreshCanvasViews();
    if (!keepCamera) {
      requestAnimationFrame(() => fitCanvasToViewport());
    } else {
      applyCamera();
    }
  } catch (error) {
    errEl.textContent = `读取剧本底稿失败：${error.message}`;
    errEl.hidden = false;
  }
}

/* ===== 画布鼠标拖拽平移与滚轮定点缩放 ===== */
function setupCanvasInteractions() {
  const vp = element("canvas-viewport");
  vp.addEventListener("mousedown", (ev) => {
    if (ev.button !== 0 || ev.target.closest(".g-node")) return;
    cam.dragging = true;
    cam.moved = false;
    cam.startX = ev.clientX - cam.x;
    cam.startY = ev.clientY - cam.y;
    vp.classList.add("dragging");
  });
  window.addEventListener("mousemove", (ev) => {
    if (!cam.dragging) return;
    const nx = ev.clientX - cam.startX;
    const ny = ev.clientY - cam.startY;
    if (Math.abs(nx - cam.x) > 3 || Math.abs(ny - cam.y) > 3) cam.moved = true;
    cam.x = nx;
    cam.y = ny;
    applyCamera();
  });
  window.addEventListener("mouseup", () => {
    if (!cam.dragging) return;
    cam.dragging = false;
    vp.classList.remove("dragging");
    setTimeout(() => { cam.moved = false; }, 0);
  });
  vp.addEventListener("wheel", (ev) => {
    ev.preventDefault();
    const rect = vp.getBoundingClientRect();
    const mx = ev.clientX - rect.left;
    const my = ev.clientY - rect.top;
    const factor = ev.deltaY < 0 ? 1.12 : 0.89;
    const nextScale = Math.max(0.28, Math.min(1.85, cam.scale * factor));
    const worldX = (mx - cam.x) / cam.scale;
    const worldY = (my - cam.y) / cam.scale;
    cam.scale = nextScale;
    cam.x = mx - worldX * nextScale;
    cam.y = my - worldY * nextScale;
    applyCamera();
  }, { passive: false });

  element("zoom-in").onclick = () => { cam.scale = Math.min(1.85, cam.scale * 1.18); applyCamera(); };
  element("zoom-out").onclick = () => { cam.scale = Math.max(0.28, cam.scale / 1.18); applyCamera(); };
  element("zoom-fit").onclick = () => fitCanvasToViewport();
  element("zoom-start").onclick = () => focusOnNode(storyGraph?.nodes[0]?.id || "m01.cold");
  element("mode-graph").onclick = () => setCanvasSubmode("graph");
  element("mode-linear").onclick = () => setCanvasSubmode("linear");
  element("mode-table").onclick = () => setCanvasSubmode("table");
  element("cast-filter").onchange = (ev) => {
    selectedCastFilter = ev.target.value;
    refreshCanvasViews();
  };
  element("toggle-director-notes").onchange = (ev) => {
    showDirectorNotes = ev.target.checked;
    if (canvasSubmode === "linear") refreshCanvasViews();
  };
}

/* =========================================================================
   原有资产管理与概览功能
   ========================================================================= */

function renderAssets() {
  const list = element("asset-list");
  const categories = node("div", "", "categories");
  for (const category of [...new Set(assetData.map((asset) => asset.category))]) {
    const button = node("button", category);
    button.disabled = assetBusy;
    button.setAttribute("aria-pressed", String(category === selectedCategory));
    button.onclick = () => {
      if (!confirmPrompt()) return;
      selectedCategory = category;
      selectedAsset = undefined;
      selectedAngle = undefined;
      showAsset();
    };
    categories.append(button);
  }
  const assets = assetData.filter((asset) => asset.category === selectedCategory);
  selectedAsset = assets.find((asset) => asset.id === selectedAsset?.id) || assets[0];
  list.replaceChildren(categories, ...assets.map((asset) => {
    const button = node("button", `${asset.id} · ${asset.title}`, "asset-card");
    button.disabled = assetBusy;
    button.setAttribute("aria-pressed", String(asset.id === selectedAsset?.id));
    button.onclick = () => {
      if (!confirmPrompt()) return;
      selectedAsset = asset;
      selectedAngle = undefined;
      showAsset();
    };
    return button;
  }));
  element("asset-detail").hidden = !selectedAsset;
  if (!selectedAsset) return;
  element("asset-title").textContent = `${selectedAsset.id} · ${selectedAsset.title}`;
  element("asset-description").textContent = selectedAsset.description;
  selectedAngle = selectedAsset.angles.find((angle) => angle.key === selectedAngle?.key) || selectedAsset.angles[0];
  element("angles").replaceChildren(...selectedAsset.angles.map((angle) => {
    const button = node("button", `${angle.label} · ${angle.images.length} 图`);
    button.disabled = assetBusy;
    button.setAttribute("aria-pressed", String(angle.key === selectedAngle.key));
    button.onclick = () => {
      if (!confirmPrompt()) return;
      selectedAngle = angle;
      showAsset();
    };
    return button;
  }));
  const gallery = element("asset-gallery");
  gallery.replaceChildren(...selectedAngle.images.map((path) => {
    const url = api("media/content", { path });
    const link = node("a");
    link.href = url;
    link.target = "_blank";
    link.rel = "noopener";
    const image = node("img");
    image.src = url;
    image.alt = `${selectedAsset.title} ${selectedAngle.label} · ${path.split("/").pop()}`;
    image.loading = "lazy";
    link.append(image);
    return link;
  }));
  if (!selectedAngle.images.length) gallery.append(node("p", "这个角度暂无候选图。", "muted"));
}

function assetControls(busy) {
  assetBusy = busy;
  for (const id of ["asset-prompt", "save-prompt", "copy-prompt", "upload-image", "refresh"]) {
    element(id).disabled = busy;
  }
  for (const button of document.querySelectorAll("#asset-list button, #angles button")) {
    button.disabled = busy;
  }
}

async function showAsset(refreshList = false, message = "") {
  assetControls(true);
  const notice = element("asset-notice");
  notice.textContent = "";
  const loadError = element("asset-load-error");
  loadError.hidden = true;
  const input = element("asset-prompt");
  try {
    if (refreshList) assetData = await request(api("assets"));
    renderAssets();
    savedPrompt = "";
    promptVersion = undefined;
    promptNewline = "\n";
    input.value = "";
    if (selectedAngle?.hasPrompt) {
      const file = await request(api("file", { path: selectedAngle.prompt }));
      input.value = file.content;
      savedPrompt = input.value;
      promptVersion = file.version;
      if (file.content.includes("\r\n")) promptNewline = "\r\n";
    }
    notice.textContent = message;
  } catch (error) {
    loadError.textContent = error.message;
    loadError.hidden = false;
  } finally {
    assetControls(false);
  }
}

function angleParams() {
  return { asset: selectedAsset.id, angle: selectedAngle.key };
}

element("asset-source").onclick = () => openDocument({ title: "资产设定原文", path: selectedAsset.source });
element("copy-prompt").onclick = async () => {
  try {
    await navigator.clipboard.writeText(element("asset-prompt").value);
    element("asset-notice").textContent = "提示词已复制。";
  } catch {
    element("asset-prompt").select();
  }
};
element("save-prompt").onclick = async () => {
  const content = element("asset-prompt").value.replaceAll("\n", promptNewline);
  if (!content.trim()) {
    element("asset-notice").textContent = "请先填写提示词。";
    return;
  }
  element("asset-notice").textContent = "正在保存提示词…";
  assetControls(true);
  try {
    if (promptVersion) {
      await request(api("file", { path: selectedAngle.prompt }), {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ content, expectedVersion: promptVersion }),
      });
    } else {
      await request(api("asset-prompt", angleParams()), {
        method: "POST",
        headers: { "Content-Type": "text/plain; charset=utf-8" },
        body: content,
      });
    }
    await showAsset(true, "提示词已保存到仓库。");
  } catch (error) {
    element("asset-notice").textContent = error.message;
  } finally {
    assetControls(false);
  }
};
element("upload-image").onclick = () => element("image-file").click();
element("image-file").onchange = async (event) => {
  const files = [...event.target.files];
  event.target.value = "";
  if (!files.length) return;
  const notice = element("asset-notice");
  notice.textContent = "正在上传候选图…";
  const errors = [];
  let uploaded = 0;
  assetControls(true);
  try {
    for (const file of files) {
      try {
        await request(api("asset-image", angleParams()), {
          method: "POST",
          headers: { "Content-Type": file.type || "application/octet-stream" },
          body: file,
        });
        uploaded++;
      } catch (error) {
        errors.push(`${file.name} · ${error.message}`);
      }
    }
    assetData = await request(api("assets"));
    renderAssets();
    notice.textContent = [`已上传 ${uploaded} 张。`, ...errors].join(" ");
  } catch (error) {
    notice.textContent = error.message;
  } finally {
    assetControls(false);
  }
};

function navigate(next) {
  if (next === view || (view === "assets" && !confirmPrompt())) return;
  view = next;
  document.body.classList.toggle("wide-canvas", view === "canvas");
  element("overview").hidden = view !== "overview";
  element("canvas-page").hidden = view !== "canvas";
  element("assets-page").hidden = view !== "assets";
  element("show-overview").setAttribute("aria-pressed", String(view === "overview"));
  element("show-canvas").setAttribute("aria-pressed", String(view === "canvas"));
  element("show-assets").setAttribute("aria-pressed", String(view === "assets"));
  if (view === "assets") showAsset(true);
  if (view === "canvas") loadCanvasData(canvasLoaded);
}

function render(data) {
  statusCache = data;
  const stats = [["分幕", data.acts.length], ["联玩展开节点", data.nodes], ["选择节点", data.choices], ["主结局终点", data.endings]];
  element("stats").replaceChildren(...stats.map(([label, value]) => {
    const item = node("div");
    item.append(node("dt", label), node("dd", String(value)));
    return item;
  }));

  element("acts").replaceChildren(...data.acts.map((act) => {
    const card = node("article", "", "act");
    const heading = node("h3");
    heading.append(node("span", act.id, "act-id"), document.createTextNode(act.title));
    card.append(heading);
    const stages = node("ul", "", "stages");
    for (const stage of ["剧本", ...data.stages]) {
      const documents = act.documents.filter((doc) => doc.stage === stage);
      const item = node("li", "", documents.length ? "stage available" : "stage");
      if (documents.length) {
        const details = node("details");
        details.append(node("summary", `${stage} · ${documents.length}`), ...documents.map(documentButton));
        if (stage === "剧本") details.open = true;
        item.append(details);
      } else {
        item.append(node("span", `${stage} · 待开始`));
      }
      stages.append(item);
    }
    card.append(stages);
    return card;
  }));

  const groups = [...new Set(data.shared.map((doc) => doc.stage))];
  element("shared").replaceChildren(...groups.map((stage) => {
    const group = node("section", "", "shared-group");
    const documents = data.shared.filter((doc) => doc.stage === stage);
    group.append(node("h3", stage), ...documents.map(documentButton));
    return group;
  }));
}

function setEditing(active) {
  editor.hidden = !active;
  element("preview").hidden = active;
  element("edit").hidden = active || !current?.writable;
  element("cancel").hidden = !active;
  element("save").hidden = !active;
}

function mayDiscard() {
  return !saving && (editor.hidden || editor.value === current.initial ||
    window.confirm("放弃本次未保存的修改？"));
}

function scrollToNodeHeading(targetEl, content, jumpNodeId, isTextarea) {
  if (!jumpNodeId) return;
  const marker = `\`${jumpNodeId}\``;
  const idx = content.indexOf(marker);
  if (idx < 0) return;
  const before = content.slice(0, idx);
  const lineIdx = before.split(/\r?\n/).length - 1;
  if (isTextarea) {
    targetEl.focus();
    targetEl.setSelectionRange(idx, idx);
  }
  const approxLineHeight = 24.5;
  targetEl.scrollTop = Math.max(0, (lineIdx - 2) * approxLineHeight);
}

async function openDocument(doc, opts = {}) {
  current = undefined;
  element("doc-title").textContent = doc.title;
  element("doc-path").textContent = doc.path;
  element("preview").textContent = "";
  docStatus.textContent = "读取原文中…";
  setEditing(false);
  reader.showModal();
  try {
    const file = await request(api("file", { path: doc.path }));
    if (!reader.open || element("doc-path").textContent !== doc.path) return;
    current = { ...file };
    element("preview").textContent = file.content;
    docStatus.textContent = "";
    if (opts.autoEdit && current.writable) {
      startEditingCurrent();
      requestAnimationFrame(() => scrollToNodeHeading(editor, editor.value, opts.jumpNodeId, true));
    } else {
      setEditing(false);
      requestAnimationFrame(() => scrollToNodeHeading(element("preview"), file.content, opts.jumpNodeId, false));
    }
  } catch (error) {
    docStatus.textContent = error.message;
  }
}

function startEditingCurrent() {
  editor.value = current.content;
  current.initial = editor.value;
  docStatus.textContent = current.path.startsWith("故事/山门/新版/M")
    ? "唯一底稿模式：保存后「剧情画布 / 单周目顺读」将立即刷新，后台同步更新联玩数据。"
    : "保存将直接更新仓库中的 Markdown。";
  setEditing(true);
  editor.focus();
}

async function refresh() {
  const notice = element("notice");
  const button = element("refresh");
  button.disabled = true;
  try {
    render(await request(api("status")));
    if (view === "overview") element("overview").hidden = false;
    notice.textContent = "";
  } catch (error) {
    notice.textContent = error.message;
  } finally {
    button.disabled = false;
  }
}

element("show-overview").onclick = () => navigate("overview");
element("show-canvas").onclick = () => navigate("canvas");
element("show-assets").onclick = () => navigate("assets");
element("refresh").onclick = () => {
  if (view === "overview") refresh();
  else if (view === "canvas") loadCanvasData(true);
  else if (confirmPrompt()) showAsset(true);
};
element("close").onclick = () => { if (mayDiscard()) reader.close(); };
reader.addEventListener("cancel", (event) => { if (!mayDiscard()) event.preventDefault(); });
element("cancel").onclick = () => {
  if (mayDiscard()) {
    docStatus.textContent = "";
    setEditing(false);
  }
};
element("edit").onclick = startEditingCurrent;
element("save").onclick = async () => {
  if (editor.value === current.initial) {
    docStatus.textContent = "没有修改。";
    setEditing(false);
    return;
  }
  saving = true;
  editor.readOnly = true;
  element("save").disabled = true;
  const content = current.content.includes("\r\n") ? editor.value.replaceAll("\n", "\r\n") : editor.value;
  try {
    const result = await request(api("file", { path: current.path }), {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ content, expectedVersion: current.version }),
    });
    current.content = content;
    current.version = result.version;
    element("preview").textContent = content;
    docStatus.textContent = result.syncWarning || "已保存到仓库，剧情画布与顺读已同步最新底稿。";
    setEditing(false);
    if (current.path.startsWith("故事/山门/新版/M")) {
      statusCache = await request(api("status"));
      render(statusCache);
      if (canvasLoaded) await loadCanvasData(true);
    }
  } catch (error) {
    docStatus.textContent = error.message;
  } finally {
    saving = false;
    editor.readOnly = false;
    element("save").disabled = false;
  }
};

setupCanvasInteractions();

async function start() {
  try {
    const token = location.hash.slice(1);
    if (token) {
      const session = await request("/api/session", {
        method: "POST",
        headers: { "X-Short-Drama-Token": token },
      });
      sessionStorage.setItem("apiBase", session.apiBase);
      history.replaceState(null, "", location.pathname);
    }
    if (!sessionStorage.getItem("apiBase")) {
      throw new Error("请从桌面「见仙创作台」快捷方式打开。");
    }
    element("refresh").hidden = false;
    await refresh();
    element("navigation").hidden = element("overview").hidden;
  } catch (error) {
    element("notice").textContent = error.message;
  }
}

start();
