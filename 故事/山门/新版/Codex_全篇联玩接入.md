# Codex 第一部《山门》全篇联玩接入约定（唯一底稿自动编译 v3.0）

- **唯一人工维护底稿**：`故事/山门/新版/M01_山门之下.md` — `M06_谁的仙路.md`（语法见[唯一底稿协作规范](唯一底稿协作规范.md)）。
- **自动编译产物**（勿手改故事文案）：`故事/山门/新版/山门全篇.story.json`（`beyondsight.text-story` v1）与 `故事/山门/新版/山门全篇.html`。
- **同步与多工种导出命令**：
  - 编译联玩 JSON/HTML 并校验全路径 DAG：`python 工具/创作台/sync_story.py`
  - 仅校验底稿语法与可达性：`python 工具/创作台/sync_story.py --check`
  - 导出全剧分角色配音台本与分镜段落清单：`python 工具/创作台/sync_story.py --export-sheets`
- **创作台联动**：在见仙创作台「剧情画布 / 分幕进度」保存任意 `M0x_*.md` 时，画布与顺读即时重绘，后台自动重编 `story.json` 与 `山门全篇.html`。
