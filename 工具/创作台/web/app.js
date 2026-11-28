const element = (id) => document.getElementById(id);
const reader = element("reader");
const editor = element("editor");
const docStatus = element("doc-status");
let current;
let saving = false;
let view = "overview";
let selectedCategory = "角色";
let selectedAsset;
let selectedAngle;
let assetData = [];
let promptVersion;
let promptNewline = "\n";
let savedPrompt = "";
let assetBusy = false;

function node(tag, text, className) {
  const result = document.createElement(tag);
  if (text) result.textContent = text;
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
  element("overview").hidden = view !== "overview";
  element("assets-page").hidden = view !== "assets";
  element("show-overview").setAttribute("aria-pressed", String(view === "overview"));
  element("show-assets").setAttribute("aria-pressed", String(view === "assets"));
  if (view === "assets") showAsset(true);
}

function render(data) {
  const stats = [["分幕", data.acts.length], ["剧情节点", data.nodes], ["选择节点", data.choices], ["路径终点", data.endings]];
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

async function openDocument(doc) {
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
    setEditing(false);
  } catch (error) {
    docStatus.textContent = error.message;
  }
}

async function refresh() {
  const notice = element("notice");
  const button = element("refresh");
  button.disabled = true;
  try {
    render(await request(api("status")));
    element("overview").hidden = false;
    notice.textContent = "";
  } catch (error) {
    notice.textContent = error.message;
  } finally {
    button.disabled = false;
  }
}

element("show-overview").onclick = () => navigate("overview");
element("show-assets").onclick = () => navigate("assets");
element("refresh").onclick = () => {
  if (view === "overview") refresh();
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
element("edit").onclick = () => {
  editor.value = current.content;
  current.initial = editor.value;
  docStatus.textContent = current.path.startsWith("故事/山门/新版/M")
    ? "保存将直接更新剧本。影响对白、画面或跳转的改动需另行同步联玩 JSON。"
    : "保存将直接更新仓库中的 Markdown。";
  setEditing(true);
  editor.focus();
};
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
    docStatus.textContent = "已保存到仓库。";
    setEditing(false);
  } catch (error) {
    docStatus.textContent = error.message;
  } finally {
    saving = false;
    editor.readOnly = false;
    element("save").disabled = false;
  }
};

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
