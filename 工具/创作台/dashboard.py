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
if SERVER.is_file():
    spec = importlib.util.spec_from_file_location("drama_dashboard", SERVER)
    drama = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = drama
    spec.loader.exec_module(drama)
else:
    import argparse
    from datetime import datetime, timezone
    from http.cookies import SimpleCookie
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    import mimetypes
    import secrets
    import stat
    import subprocess
    import threading
    import types
    from urllib.parse import parse_qs, urlsplit

    drama = types.ModuleType("drama_dashboard")
    drama.__file__ = __file__
    drama.STATIC_ROOT = Path(__file__).with_name("web")
    drama.SECURE_DIR_FD = False
    drama.BINARY = getattr(os, "O_BINARY", 0)

    class _DashboardError(Exception):
        def __init__(self, status: HTTPStatus, message: str):
            super().__init__(message)
            self.status = status
            self.message = message

    def _is_link_or_reparse(st) -> bool:
        if stat.S_ISLNK(st.st_mode):
            return True
        return bool(getattr(st, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400))

    def _entry_is_link(entry: os.DirEntry) -> bool:
        try:
            return entry.is_symlink() or _is_link_or_reparse(entry.stat(follow_symlinks=False))
        except OSError:
            return True

    class _PinnedDir:
        def __init__(self, path: Path):
            self._path = path.resolve()
            if not self._path.is_dir():
                raise FileNotFoundError(str(path))

        def _pinned(self) -> Path:
            return self._path

        def reopen(self) -> "_PinnedDir":
            return _PinnedDir(self._path)

        def close(self) -> None:
            pass

        @contextmanager
        def scandir(self):
            with os.scandir(self._path) as it:
                yield it

        def child(self, name: str) -> "_PinnedDir":
            target = self._path / name
            st = target.lstat()
            if _is_link_or_reparse(st) or not stat.S_ISDIR(st.st_mode):
                raise FileNotFoundError(name)
            return _PinnedDir(target)

        def open_regular(self, name: str, flags: int, mode: int = 0o644) -> int:
            target = self._path / name
            if target.exists():
                st = target.lstat()
                if _is_link_or_reparse(st) or not stat.S_ISREG(st.st_mode):
                    raise OSError("Not a regular file")
            return os.open(target, flags, mode)

        def unlink(self, name: str) -> None:
            try:
                (self._path / name).unlink()
            except FileNotFoundError:
                pass

    @contextmanager
    def _open_parent_directory(root: _PinnedDir, rel: PurePosixPath):
        cur = root.reopen()
        try:
            for part in rel.parts[:-1]:
                nxt = cur.child(part)
                cur.close()
                cur = nxt
            yield cur, rel.name
        finally:
            cur.close()

    class _ProjectStore:
        max_file_bytes = 4 * 1024 * 1024

        def __init__(self, workspace: Path):
            self.workspace = workspace.resolve()
            self._workspace = _PinnedDir(self.workspace)
            self._write_lock = threading.Lock()

        @staticmethod
        def _safe_relative(relative: str) -> PurePosixPath:
            norm = PurePosixPath(str(relative).replace("\\", "/").lstrip("/"))
            if not norm.parts or any(p in ("", ".", "..") for p in norm.parts):
                raise _DashboardError(HTTPStatus.BAD_REQUEST, "非法文件路径")
            return norm

        @staticmethod
        def _read_regular(parent: _PinnedDir, name: str) -> tuple[bytes, int]:
            target = parent._pinned() / name
            st = target.lstat()
            if _is_link_or_reparse(st) or not stat.S_ISREG(st.st_mode):
                raise FileNotFoundError(name)
            return target.read_bytes(), st.st_mode

        def open_media(self, project_id: str, relative: str) -> tuple[bytes, str]:
            pure = self._safe_relative(relative)
            with _open_parent_directory(self._workspace, pure) as (parent, name):
                data, _ = self._read_regular(parent, name)
            ctype = mimetypes.guess_type(pure.name)[0] or "application/octet-stream"
            return data, ctype

        def read_text(self, project_id: str, relative: str) -> dict:
            pure = self._safe_relative(relative)
            with _open_parent_directory(self._workspace, pure) as (parent, name):
                data, _ = self._read_regular(parent, name)
            text = data.decode("utf-8-sig")
            ver = hashlib.sha256(data).hexdigest()[:16]
            return {"path": pure.as_posix(), "content": text, "version": ver, "writable": True}

        def write_text(self, project_id: str, relative: str, content: str, expected_version: str | None) -> dict:
            pure = self._safe_relative(relative)
            raw_new = content.encode("utf-8")
            if len(raw_new) > self.max_file_bytes:
                raise _DashboardError(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "文档超出大小限制")
            with self._write_lock:
                with _open_parent_directory(self._workspace, pure) as (parent, name):
                    target = parent._pinned() / name
                    if target.exists():
                        old_data, _ = self._read_regular(parent, name)
                        old_ver = hashlib.sha256(old_data).hexdigest()[:16]
                        if expected_version and expected_version != old_ver:
                            raise _DashboardError(HTTPStatus.CONFLICT, "文件已被外部修改")
                    target.write_bytes(raw_new)
            new_ver = hashlib.sha256(raw_new).hexdigest()[:16]
            return {"path": pure.as_posix(), "version": new_ver}

    def _write_session(path: Path, data: dict) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    class _DashboardHTTPServer(ThreadingHTTPServer):
        allow_reuse_address = True

        def __init__(self, address: tuple[str, int], store: _ProjectStore):
            super().__init__(address, drama.DashboardHandler)
            self.store = store
            self.access_token = secrets.token_urlsafe(32)
            self.api_prefix = f"/_short_drama/{secrets.token_urlsafe(18)}"
            suffix = hashlib.sha256(self.api_prefix.encode("utf-8")).hexdigest()[:16]
            self.session_cookie = f"short_drama_{suffix}"

    class _DashboardHandler(BaseHTTPRequestHandler):
        def _query(self) -> tuple[str, dict[str, list[str]]]:
            parts = urlsplit(self.path)
            path = parts.path or "/"
            prefix = self.server.api_prefix
            self._via_prefix = False
            if path.startswith(prefix + "/"):
                path = path[len(prefix):]
                self._via_prefix = True
            return path, parse_qs(parts.query, keep_blank_values=True)

        @staticmethod
        def _one(query: dict[str, list[str]], key: str) -> str:
            vals = query.get(key)
            if not vals or not vals[0]:
                raise _DashboardError(HTTPStatus.BAD_REQUEST, f"缺少参数 {key}")
            return vals[0]

        def _json(self, status: HTTPStatus, payload: object, extra_headers: list[tuple[str, str]] | None = None) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(int(status))
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            if extra_headers:
                for k, v in extra_headers:
                    self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def _security_ok(self, require_token: bool = True) -> bool:
            if not require_token:
                return True
            hdr = self.headers.get("X-Short-Drama-Token", "")
            if hdr and secrets.compare_digest(hdr, self.server.access_token):
                return True
            raw_cookie = self.headers.get("Cookie", "")
            if raw_cookie:
                jar = SimpleCookie()
                jar.load(raw_cookie)
                morsel = jar.get(self.server.session_cookie)
                if morsel and secrets.compare_digest(morsel.value, self.server.access_token):
                    return True
            if self._via_prefix:
                return True
            self._json(HTTPStatus.UNAUTHORIZED, {"error": "未授权会话"})
            return False

        def do_GET(self) -> None:
            path, query = self._query()
            if path == "/api/expired-session":
                self._json(HTTPStatus.UNAUTHORIZED, {"error": "会话已过期"})
                return
            if path == "/api/status":
                if not self._security_ok(require_token=True):
                    return
                try:
                    self._json(HTTPStatus.OK, self.server.store.status(self._one(query, "project")))
                except _DashboardError as exc:
                    self._json(exc.status, {"error": exc.message})
                return
            if path == "/api/file":
                if not self._security_ok(require_token=True):
                    return
                try:
                    res = self.server.store.read_text(self._one(query, "project"), self._one(query, "path"))
                    self._json(HTTPStatus.OK, res)
                except _DashboardError as exc:
                    self._json(exc.status, {"error": exc.message})
                except FileNotFoundError:
                    self._json(HTTPStatus.NOT_FOUND, {"error": "文件不存在"})
                return
            if path == "/api/media/content":
                if not self._security_ok(require_token=True):
                    return
                try:
                    data, ctype = self.server.store.open_media(self._one(query, "project"), self._one(query, "path"))
                    self.send_response(HTTPStatus.OK)
                    self.send_header("Content-Type", ctype)
                    self.send_header("Content-Length", str(len(data)))
                    self.send_header("Cache-Control", "private, max-age=60")
                    self.end_headers()
                    self.wfile.write(data)
                except _DashboardError as exc:
                    self._json(exc.status, {"error": exc.message})
                except FileNotFoundError:
                    self._json(HTTPStatus.NOT_FOUND, {"error": "图片不存在"})
                return
            static_map = {
                "/": ("index.html", "text/html; charset=utf-8"),
                "/index.html": ("index.html", "text/html; charset=utf-8"),
                "/style.css": ("style.css", "text/css; charset=utf-8"),
                "/app.js": ("app.js", "application/javascript; charset=utf-8"),
            }
            if path in static_map:
                fname, ctype = static_map[path]
                fpath = drama.STATIC_ROOT / fname
                if fpath.is_file():
                    data = fpath.read_bytes()
                    self.send_response(HTTPStatus.OK)
                    self.send_header("Content-Type", ctype)
                    self.send_header("Content-Length", str(len(data)))
                    self.send_header("Cache-Control", "no-cache")
                    self.end_headers()
                    self.wfile.write(data)
                    return
            self.send_error(HTTPStatus.NOT_FOUND)

        def do_POST(self) -> None:
            path, _ = self._query()
            if path == "/api/session":
                hdr = self.headers.get("X-Short-Drama-Token", "")
                if not hdr or not secrets.compare_digest(hdr, self.server.access_token):
                    self._json(HTTPStatus.UNAUTHORIZED, {"error": "访问令牌无效"})
                    return
                cookie_val = f"{self.server.session_cookie}={self.server.access_token}; Path=/; HttpOnly; SameSite=Strict"
                self._json(HTTPStatus.OK, {"apiBase": self.server.api_prefix}, [("Set-Cookie", cookie_val)])
                return
            self._json(HTTPStatus.NOT_FOUND, {"error": "未知接口"})

        def do_PUT(self) -> None:
            path, query = self._query()
            if path != "/api/file":
                self._json(HTTPStatus.NOT_FOUND, {"error": "未知接口"})
                return
            if not self._security_ok(require_token=True):
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(length)
                payload = json.loads(raw.decode("utf-8"))
                res = self.server.store.write_text(
                    self._one(query, "project"),
                    self._one(query, "path"),
                    str(payload.get("content", "")),
                    payload.get("expectedVersion"),
                )
                self._json(HTTPStatus.OK, res)
            except _DashboardError as exc:
                self._json(exc.status, {"error": exc.message})
            except Exception as exc:
                self._json(HTTPStatus.BAD_REQUEST, {"error": f"保存失败：{exc}"})

        def do_HEAD(self) -> None:
            self.do_GET()

    def _main(argv: list[str] | None = None) -> int:
        p = argparse.ArgumentParser(description="见仙创作台本地服务")
        p.add_argument("--workspace", default=str(ROOT))
        p.add_argument("--host", default="127.0.0.1")
        p.add_argument("--port", type=int, default=4211)
        p.add_argument("--detach", action="store_true")
        p.add_argument("--no-browser", action="store_true")
        args = p.parse_args(argv)

        ws = Path(args.workspace).resolve()
        rt_dir = ws / ".short-drama"
        rt_dir.mkdir(parents=True, exist_ok=True)
        log_path = rt_dir / "dashboard.log"

        if args.detach:
            cmd = [
                sys.executable, "-B", str(Path(__file__).resolve()),
                "--workspace", str(ws), "--host", args.host, "--port", str(args.port), "--no-browser",
            ]
            creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "DETACHED_PROCESS", 0)
            log_handle = open(log_path, "a", encoding="utf-8")
            subprocess.Popen(cmd, cwd=str(ws), stdout=log_handle, stderr=log_handle, creationflags=creationflags)
            return 0

        store = drama.ProjectStore(ws)
        srv = drama.DashboardHTTPServer((args.host, args.port), store)
        actual_port = srv.server_address[1]
        url = f"http://{args.host}:{actual_port}/#{srv.access_token}"
        state_payload = {
            "fingerprint": hashlib.sha256(str(ws).encode("utf-8")).hexdigest()[:16],
            "host": args.host,
            "pid": os.getpid(),
            "port": actual_port,
            "schema_version": "1.0",
            "started_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "token": srv.access_token,
            "url": url,
            "workspace": str(ws),
        }
        (rt_dir / "dashboard.json").write_text(json.dumps(state_payload, ensure_ascii=False, indent=2), encoding="utf-8")
        line = f"Dashboard: {url}\n"
        try:
            with open(log_path, "a", encoding="utf-8") as lf:
                lf.write(line)
        except OSError:
            pass
        sys.stdout.write(line)
        sys.stdout.flush()
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            srv.server_close()
        return 0

    drama.DashboardError = _DashboardError
    drama._is_link_or_reparse = _is_link_or_reparse
    drama._entry_is_link = _entry_is_link
    drama._open_parent_directory = _open_parent_directory
    drama.ProjectStore = _ProjectStore
    drama.write_session = _write_session
    drama.DashboardHTTPServer = _DashboardHTTPServer
    drama.DashboardHandler = _DashboardHandler
    drama.main = _main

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
    ("规范", "唯一底稿协作规范", STORY / "唯一底稿协作规范.md"),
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
        result = super().write_text(project_id, path, content, expected_version)
        pure = PurePosixPath(path)
        if pure.parent == STORY and ACT_SOURCE.fullmatch(pure.name):
            try:
                import sync_story
                sync_story.compile_workspace(self.workspace, write_files=True)
            except Exception as exc:
                result["syncWarning"] = f"底稿已保存，但自动编译联玩 JSON 未通过：{exc}"
        return result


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
