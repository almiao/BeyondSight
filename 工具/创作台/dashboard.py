"""Adapt the installed Drama Skills dashboard to the BeyondSight repository."""

from contextlib import contextmanager
import hashlib
from http import HTTPStatus
from pathlib import Path, PurePosixPath
import importlib.util
import json
import os
import re
import sys
from uuid import uuid4


ROOT = Path(__file__).resolve().parents[2]
SKILL = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "skills/short-drama"
SERVER = SKILL / "scripts/dashboard_server.py"
if not SERVER.is_file():
    sys.exit(f"Drama Skills dashboard is missing: {SERVER}")

spec = importlib.util.spec_from_file_location("drama_dashboard", SERVER)
drama = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = drama
spec.loader.exec_module(drama)

STORY = PurePosixPath("故事/山门/新版")
PRODUCTION = PurePosixPath("制作/分幕制作")
GRAPH = STORY / "山门全篇.story.json"
ASSETS = PurePosixPath("制作/公共资产")
REFERENCES = ASSETS / "参考图"
CHARACTER_VIEWS = (
    ("front", "正面"), ("profile", "侧面"), ("three-quarter", "四分之三侧脸"),
    ("full-body", "全身"), ("sheet", "设定图鉴"),
)
ASSET_SOURCES = (
    ("角色", "C", ASSETS / "角色/第一幕出场角色.md", CHARACTER_VIEWS),
    ("角色", "C", ASSETS / "角色/第二幕新增角色.md", CHARACTER_VIEWS),
    ("场景", "L", ASSETS / "场景/空间与陈设.md", (
        ("wide", "全景"), ("reverse", "反打"), ("overhead", "俯视"), ("detail", "细节"),
    )),
    ("道具与术法", "P", ASSETS / "道具与术法/道具工具和效果.md", (
        ("front", "正面"), ("reverse", "背面"), ("detail", "细节"), ("variant", "状态变化"),
    )),
)
ROLE_VIEWS = {
    "C04": (
        ("front", "正面"), ("profile", "侧面"), ("three-quarter", "四分之三侧脸"),
        ("adult-live-action", "成年礼装真人定妆"),
    ),
    "C08": (
        ("medic", "医师"), ("guard", "巡守"), ("herb-worker", "药工"), ("driver", "车夫"),
        ("sheet", "职役图鉴"),
    ),
}
CHARACTER_STORY_LOOKS = {
    "C03": (("gate", "丹房索药"),),
    "C05": (("herb-garden", "药圃辨药"),),
    "C09": (("breach", "青崖护伤员"),),
}
PROMPT = "提示词.md"
ASSET_HEADING = re.compile(r"^## ([CLP]\d+) +(.+?)\s*$", re.M)
IMAGE_NAME = re.compile(r"[\w.-]+\.(png|jpe?g|webp)", re.I)
IMAGE_LIMIT = 12 * 1024 * 1024
SHARED = (
    ("审稿", "全剧联合审核", STORY / "全剧联合审核.md"),
    ("审稿", "修改清单", PurePosixPath("修改清单.md")),
    ("制作", "第一幕制作参考", PRODUCTION / "M01_山门之下/制作参考.md"),
)
STAGES = (
    ("连戏", ("幕内共用", "分支专属")),
    ("分镜", ("分镜",)),
    ("预演", ("3D预演",)),
    ("提示词", ("提示词",)),
    ("生成", ("生成记录",)),
    ("剪辑", ("剪辑",)),
)
ACT_SOURCE = re.compile(r"(M\d{2,})_(.+)\.md")


class BeyondSightStore(drama.ProjectStore):
    project_id = "beyondsight"

    @contextmanager
    def _pinned_project(self, project_id):
        if project_id != self.project_id:
            raise drama.DashboardError(HTTPStatus.NOT_FOUND, "项目不存在")
        directory = self._workspace.reopen()
        try:
            yield directory, self.workspace
        finally:
            directory.close()

    def _markdown(self, root, folder, depth=0):
        try:
            with drama._open_parent_directory(root, folder / "_") as (directory, _):
                with directory.scandir() as scan:
                    entries = sorted(scan, key=lambda entry: entry.name)
                for entry in entries:
                    if drama._entry_is_link(entry):
                        continue
                    path = folder / entry.name
                    if path.suffix == ".md" and entry.is_file(follow_symlinks=False):
                        yield path
                    elif depth and entry.is_dir(follow_symlinks=False):
                        yield from self._markdown(root, path, depth - 1)
        except FileNotFoundError:
            return

    @staticmethod
    def _document(stage, path, label=None):
        return {"stage": stage, "title": label or path.stem, "path": path.as_posix()}

    def assets(self, project_id):
        assets = []
        with self._pinned_project(project_id) as (root, _):
            for category, prefix, source, views in ASSET_SOURCES:
                try:
                    with drama._open_parent_directory(root, source) as (parent, name):
                        body, _ = self._read_regular(parent, name)
                except FileNotFoundError:
                    continue
                text = body.decode("utf-8-sig")
                headings = list(ASSET_HEADING.finditer(text))
                for index, heading in enumerate(headings):
                    asset_id, title = heading.groups()
                    if not asset_id.startswith(prefix):
                        continue
                    end = headings[index + 1].start() if index + 1 < len(headings) else len(text)
                    asset_views = ROLE_VIEWS.get(asset_id, views) + CHARACTER_STORY_LOOKS.get(asset_id, ())
                    angles = [
                        self._angle(root, asset_id, key, label)
                        for key, label in asset_views
                    ]
                    assets.append({
                        "id": asset_id, "title": title, "category": category,
                        "description": text[heading.end():end].strip(),
                        "source": source.as_posix(), "angles": angles,
                    })
        return assets

    def _angle(self, root, asset_id, key, label):
        folder = REFERENCES / asset_id / key
        prompt = folder / PROMPT
        images = []
        try:
            with drama._open_parent_directory(root, folder / "_") as (directory, _):
                with directory.scandir() as scan:
                    images = sorted(
                        (folder / entry.name).as_posix()
                        for entry in scan
                        if IMAGE_NAME.fullmatch(entry.name) and not drama._entry_is_link(entry)
                        and entry.is_file(follow_symlinks=False)
                    )
        except FileNotFoundError:
            pass
        return {
            "key": key, "label": label, "prompt": prompt.as_posix(),
            "hasPrompt": prompt in self._markdown(root, folder), "images": images,
        }

    def _find_angle(self, project_id, asset_id, key):
        for asset in self.assets(project_id):
            if asset["id"] == asset_id:
                for angle in asset["angles"]:
                    if angle["key"] == key:
                        return angle
        raise drama.DashboardError(HTTPStatus.NOT_FOUND, "资产或角度不存在")

    def add_asset_file(self, project_id, asset_id, key, name, data):
        angle = self._find_angle(project_id, asset_id, key)
        relative = PurePosixPath(angle["prompt"]).with_name(name)
        # Resolve only the fixed folders and IDs found in the source documents.
        # Check every component before creating the next one.
        with self._write_lock, self._pinned_project(project_id) as (root, _):
            directory = root.reopen()
            try:
                for part in relative.parts[:-1]:
                    try:
                        child = directory.child(part)
                    except FileNotFoundError:
                        if drama.SECURE_DIR_FD:
                            try:
                                os.mkdir(part, dir_fd=directory._fd)
                            except FileExistsError:
                                pass
                        else:
                            (directory._pinned() / part).mkdir(exist_ok=True)
                        child = directory.child(part)
                    directory.close()
                    directory = child
                flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | drama.BINARY
                descriptor = directory.open_regular(name, flags, 0o644)
                try:
                    with os.fdopen(descriptor, "wb") as handle:
                        handle.write(data)
                except OSError:
                    directory.unlink(name)
                    raise
            except FileExistsError as exc:
                raise drama.DashboardError(HTTPStatus.CONFLICT, "该文件已存在，请刷新后重新打开") from exc
            except OSError as exc:
                raise drama.DashboardError(HTTPStatus.FORBIDDEN, "无法安全写入资产文件") from exc
            finally:
                directory.close()
        return {"path": relative.as_posix()}

    def open_media(self, project_id, relative):
        path = self._safe_relative(relative).as_posix()
        if any(path in angle["images"] for asset in self.assets(project_id) for angle in asset["angles"]):
            return super().open_media(project_id, path)
        raise drama.DashboardError(HTTPStatus.NOT_FOUND, "候选图不存在")

    def status(self, project_id):
        with self._pinned_project(project_id) as (root, _):
            with drama._open_parent_directory(root, GRAPH) as (parent, name):
                data, _mode = self._read_regular(parent, name)
            graph = json.loads(data.decode("utf-8-sig"))
            acts = []
            for script in self._markdown(root, STORY):
                match = ACT_SOURCE.fullmatch(script.name)
                if match is None:
                    continue
                act_id, title = match.groups()
                folder = PRODUCTION / script.stem
                docs = [self._document("剧本", script, "分幕正文")]
                for stage, folders in STAGES:
                    for name in folders:
                        docs.extend(self._document(stage, path) for path in
                                    self._markdown(root, folder / name, depth=2))
                acts.append({"id": act_id, "title": title, "documents": docs})
            shared = [
                self._document(stage, path, title)
                for stage, title, path in SHARED
                if path in self._markdown(root, path.parent)
            ]
        nodes = graph["nodes"]
        return {
            "acts": acts,
            "shared": shared,
            "stages": [stage for stage, _ in STAGES],
            "nodes": len(nodes),
            "choices": sum(node.get("type") == "choice" for node in nodes),
            "endings": sum(not (node.get("next") or node.get("choices")) for node in nodes),
        }

    def _check_document(self, project_id, relative):
        path = self._safe_relative(relative).as_posix()
        pure = PurePosixPath(path)
        if pure.is_relative_to(REFERENCES) and pure.name == PROMPT and len(pure.parts) == len(REFERENCES.parts) + 3:
            angle = self._find_angle(project_id, pure.parts[-3], pure.parts[-2])
            if path == angle["prompt"] and angle["hasPrompt"]:
                return path
        if any(pure == source for _, _, source, _ in ASSET_SOURCES):
            return path
        status = self.status(project_id)
        docs = status["shared"] + [doc for act in status["acts"] for doc in act["documents"]]
        if not any(doc["path"] == path for doc in docs):
            raise drama.DashboardError(HTTPStatus.NOT_FOUND, "文档未登记在创作台")
        return path

    def read_text(self, project_id, relative):
        return super().read_text(project_id, self._check_document(project_id, relative))

    def write_text(self, project_id, relative, content, expected_version):
        path = self._check_document(project_id, relative)
        return super().write_text(project_id, path, content, expected_version)


class BeyondSightHTTPServer(drama.DashboardHTTPServer):
    def __init__(self, address, store):
        super().__init__(address, store)
        # Detached restarts replace the process record. Keep browser access
        # scoped to the same workspace and fixed port through that restart.
        if address[1] == 0:
            return
        path = store.workspace / ".short-drama" / f"browser-session-{address[1]}.json"
        try:
            if drama._is_link_or_reparse(path.parent.lstat()):
                return
            try:
                if drama._is_link_or_reparse(path.lstat()):
                    return
                saved = json.loads(path.read_text(encoding="utf-8"))
            except (FileNotFoundError, ValueError, UnicodeError):
                saved = None
            if (isinstance(saved, dict)
                    and re.fullmatch(r"[A-Za-z0-9_-]{43}", str(saved.get("token", "")))
                    and re.fullmatch(r"/_short_drama/[A-Za-z0-9_-]{24}", str(saved.get("prefix", "")))):
                self.access_token = saved["token"]
                self.api_prefix = saved["prefix"]
                suffix = hashlib.sha256(self.api_prefix.encode("utf-8")).hexdigest()[:16]
                self.session_cookie = f"short_drama_{suffix}"
            else:
                drama.write_session(path, {"token": self.access_token, "prefix": self.api_prefix})
        except OSError:
            # The dashboard still opens with a process-local session when its
            # workspace cannot hold session files.
            pass


class BeyondSightHandler(drama.DashboardHandler):
    def _query(self):
        path, query = super()._query()
        if path.startswith("/_short_drama/"):
            # Route stale tab URLs through the API token check rather than
            # letting the static file server return an HTML 404.
            return "/api/expired-session", query
        return path, query

    def do_GET(self):
        path, query = self._query()
        if path == "/api/assets":
            if not self._security_ok(require_token=True):
                return
            try:
                assets = self.server.store.assets(self._one(query, "project"))
                self._json(HTTPStatus.OK, assets)
            except drama.DashboardError as exc:
                self._json(exc.status, {"error": exc.message})
            except (OSError, UnicodeError):
                self._json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "无法读取资产资料"})
            return
        if path.startswith("/api/") and path not in {"/api/status", "/api/file", "/api/media/content"}:
            if self._security_ok(require_token=True):
                self._json(HTTPStatus.NOT_FOUND, {"error": "未知的创作台接口"})
            return
        super().do_GET()

    def do_POST(self):
        path, query = self._query()
        if path not in {"/api/asset-prompt", "/api/asset-image"}:
            return super().do_POST()
        if not self._security_ok(require_token=True):
            return
        try:
            mime = self.headers.get_content_type()
            length = int(self.headers.get("Content-Length", "0"))
            limit = IMAGE_LIMIT if path == "/api/asset-image" else self.server.store.max_file_bytes
            if not 0 < length <= limit:
                raise drama.DashboardError(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "文件为空或超过大小限制")
            data = self.rfile.read(length)
            if len(data) != length:
                raise ValueError
            if path == "/api/asset-prompt":
                if mime != "text/plain" or not data.decode("utf-8").strip():
                    raise ValueError
                name = PROMPT
            else:
                if mime == "image/png" and data.startswith(b"\x89PNG\r\n\x1a\n"):
                    ext = "png"
                elif mime == "image/jpeg" and data.startswith(b"\xff\xd8\xff"):
                    ext = "jpg"
                elif mime == "image/webp" and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
                    ext = "webp"
                else:
                    raise drama.DashboardError(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "只接受 PNG、JPEG 和 WebP 图片")
                name = f"候选-{uuid4().hex[:12]}.{ext}"
            result = self.server.store.add_asset_file(
                self._one(query, "project"), self._one(query, "asset"), self._one(query, "angle"), name, data,
            )
            self._json(HTTPStatus.CREATED, result)
        except drama.DashboardError as exc:
            self._json(exc.status, {"error": exc.message})
        except (ValueError, UnicodeError):
            self._json(HTTPStatus.BAD_REQUEST, {"error": "无法读取提交的内容"})
        except OSError:
            self._json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "无法读取或保存资产资料"})

    def do_HEAD(self):
        if self._query()[0].startswith("/api/"):
            self.send_error(HTTPStatus.METHOD_NOT_ALLOWED)
            return
        super().do_HEAD()


if __name__ == "__main__":
    # Keep the upstream session lifecycle and restart the adapter in the detached child.
    drama.__file__ = __file__
    drama.STATIC_ROOT = Path(__file__).with_name("web")
    drama.ProjectStore = BeyondSightStore
    drama.DashboardHandler = BeyondSightHandler
    drama.DashboardHTTPServer = BeyondSightHTTPServer
    sys.exit(drama.main(["--workspace", str(ROOT), *sys.argv[1:]]))
