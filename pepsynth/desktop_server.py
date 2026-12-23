"""桌面版本地服务器：只读报告 API + Ketcher 绘图入口，带 token 鉴权。

安全边界（阶段一）：
- 仅监听 127.0.0.1，不开放 0.0.0.0；Host 头非 127.0.0.1/localhost 一律 403；
- 所有页面与 /api/* 校验 token：X-Pepsynth-Token 请求头、Cookie ``pepsynth_token=``、
  或首次 ``?token=`` 查询参数（命中后以 HttpOnly + SameSite=Strict Cookie 建立会话）；
- 只允许 GET/POST；请求体上限 2 MB（MAX_BODY）；
- 报告默认只读：只提供 index.json 中登记的 json/md 与报告资产；唯一的写接口是
  POST /api/generate-report（按当前序列跑完整分析管线，追加新版本报告，
  不覆盖已有版本）；/api/open-workspace 仅调用 os.startfile 打开工作区目录。
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

from . import __version__
from .ketcher import (
    KetcherError,
    STATIC_FILES,
    check_sequence,
    convert_structure,
)
from .ketcher_server import MAX_BODY, _meta
from .models import AnalysisContext
from .parsing import ParseError, parse_sequence
from .pipeline import analyze
from .rules.loader import rules_version as _rules_version
from .store import ReportStore, load_manual, slugify
from .workspace import (
    WorkspaceError,
    ensure_workspace,
    list_reports,
    resolve_asset,
    resolve_version_file,
)

COOKIE_NAME = "pepsynth_token"
ALLOWED_HOSTS = {"127.0.0.1", "localhost"}

WEB_DIR = Path(__file__).resolve().parent / "web"
APP_DIR = WEB_DIR / "app"
APP_FILES: dict[str, tuple[Path, str]] = {
    "index.html": (APP_DIR / "index.html", "text/html; charset=utf-8"),
    "app.js": (APP_DIR / "app.js", "text/javascript; charset=utf-8"),
    "app.css": (APP_DIR / "app.css", "text/css; charset=utf-8"),
}

ASSET_CONTENT_TYPES = {
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
}


def _desktop_meta(workspace: Path) -> dict[str, Any]:
    meta = _meta()
    meta["mode"] = "desktop"
    meta["workspace"] = str(workspace)
    meta["rules_version"] = _rules_version()
    meta["report_generation"] = True
    return meta


def _open_directory(path: Path) -> None:
    """打开工作区目录（资源管理器）；测试中会被替换为桩。"""
    if os.name == "nt":
        os.startfile(str(path))  # noqa: S606 - 仅本机受信任路径
    else:
        opener = "open" if sys.platform == "darwin" else "xdg-open"
        subprocess.Popen([opener, str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _draw_page_html() -> bytes:
    """桌面版 /draw/ 页面：在 Ketcher 页顶部注入「返回报告主页」条（不改原 draw 服务的页面）。

    原 #app 为 height:100vh，注入条会多出 36px 触发 body 滚动、编辑器初始化聚焦时
    恰好滚过返回条；故同时注入补偿样式把 #app 收窄 36px，使页面恰好无滚动。
    """
    entry = STATIC_FILES.get("index.html")
    if entry is None:
        return b""
    html = Path(entry[0]).read_text(encoding="utf-8")
    bar = (
        '<div style="display:flex;align-items:center;height:36px;box-sizing:border-box;'
        'padding:0 16px;background:#111827;">'
        '<a href="/" style="color:#93c5fd;text-decoration:none;font-size:14px;">← 返回报告主页</a>'
        "</div>"
        "<style>#app{height:calc(100vh - 36px) !important}</style>"
    )
    if "<body" in html:
        html = re.sub(r"(<body[^>]*>)", lambda m: m.group(1) + bar, html, count=1)
    else:
        html = bar + html
    return html.encode("utf-8")


def _token_matches(expected: str, provided: str) -> bool:
    import secrets

    if not provided:
        return False
    try:
        return secrets.compare_digest(provided, expected)
    except Exception:
        return False


def _workspace_error_status(exc: WorkspaceError) -> int:
    """参数/路径校验类错误 400；报告或文件不存在类错误 404。"""
    text = str(exc)
    if "不合法" in text or "越界" in text or "不允许" in text or "不匹配" in text:
        return 400
    return 404


_CYCLIZATION_CHOICES = (
    "none", "head-to-tail", "sidechain", "disulfide",
    "staple", "diaryl-ether", "triazole", "thioether",
)
_PAIR_KEYS = ("disulfides", "lactams", "staples", "diaryl_ethers", "triazoles", "thioethers")

# 生成管线串行化（复审 F-41）：ThreadingHTTPServer 下并发同 slug 请求会让
# 「latest_version → analyze → save」交叉读写，分配出重复版本号并互相覆盖文件。
_GENERATION_LOCK = threading.Lock()


def _generation_context_kwargs(options: dict[str, Any]) -> dict[str, Any]:
    """把一键生成的结构选项映射成 AnalysisContext 参数；非法输入抛 ValueError（端点转 400）。

    配对/标记字符串的化学合法性由 depict 层校验，坏配对最终以「未渲染 + 原因」出现在报告里，
    与 CLI 行为一致；这里只挡住类型/数量/长度明显不合法的请求。
    """
    cyc = options.get("cyclization", "none")
    if cyc not in _CYCLIZATION_CHOICES:
        raise ValueError(f"未知环化方式：{cyc}（可选：{', '.join(_CYCLIZATION_CHOICES)}）")
    kwargs: dict[str, Any] = {"cyclization": cyc}
    for key in (*_PAIR_KEYS, "labels"):
        vals = options.get(key)
        if not vals:
            continue
        if not isinstance(vals, list) or not all(isinstance(v, str) for v in vals):
            raise ValueError(f"{key} 必须是字符串数组")
        if len(vals) > 24:
            raise ValueError(f"{key} 条目过多（上限 24）")
        for v in vals:
            if not v.strip() or len(v) > 64:
                raise ValueError(f"{key} 含空条目或条目超过 64 字符")
        kwargs[key] = vals
    return kwargs


def generate_report(workspace: Path, sequence: str, options: dict[str, Any] | None = None) -> dict[str, Any]:
    """按当前序列跑完整分析管线并落盘新版本报告（与 CLI analyze 同流程）。

    options 为可选结构选项（环化方式与配对/标记列表），映射成 AnalysisContext 后与
    CLI 传参等价；配对字符串的化学校验在 depict 层，失败以「未渲染 + 原因」返回。

    返回绘图页展示用的摘要；结构式未渲染时 svg 为空、reason 照常返回。
    """
    parsed = parse_sequence(sequence)
    store = ReportStore(workspace)
    slug = slugify(sequence)
    manual = load_manual(store.manual_path, [sequence, parsed.stripped])
    with _GENERATION_LOCK:
        report = analyze(
            sequence,
            AnalysisContext(**(_generation_context_kwargs(options) if options else {})),
            manual=manual,
            report_version=store.latest_version(slug) + 1,
            supersedes=store.last_report_path(slug),
            slug=slug,
        )
        store.save(report)
    profile = report.profile
    structure = report.structure
    counts = report.counts()
    rendered = structure.status == "已渲染"
    return {
        "ok": True,
        "slug": slug,
        "version": report.report_version,
        "proforma": profile.proforma,
        "length": profile.length,
        "mono_mass": profile.mw_monoisotopic,
        "avg_mass": profile.mw_average,
        "formula": profile.formula,
        "risk_count": counts["risk_count"],
        "to_verify_count": counts["to_verify_count"],
        "structure_status": structure.status,
        "structure_form": structure.form,
        "structure_reason": "" if rendered else structure.reason,
        "structure_svg": structure.svg if rendered else "",
        "structure_molblock": structure.molblock if rendered else "",
        "report_url": f"/api/reports/{slug}/versions/{report.report_version}?format=md",
    }


class DesktopHandler(BaseHTTPRequestHandler):
    server_version = "pepsynth-desktop/1"

    def log_message(self, fmt: str, *args: Any) -> None:  # noqa: A003 - 基类接口
        return

    # -- 响应辅助 -----------------------------------------------------------

    def _send(self, status: int, body: bytes, content_type: str, cookie: str = "") -> None:
        if not cookie:
            cookie = getattr(self, "_pending_cookie", "")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, payload: dict[str, Any], cookie: str = "") -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._send(status, body, "application/json; charset=utf-8", cookie=cookie)

    def _error(self, status: int, message: str) -> None:
        self._json(status, {"ok": False, "error": message})

    # -- 鉴权 ---------------------------------------------------------------

    def _host_ok(self) -> bool:
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0].strip().lower()
        if host in ALLOWED_HOSTS:
            return True
        self._error(403, f"Host 不允许：{host!r}（仅本机访问）")
        return False

    def _token_ok(self, qs: dict[str, list[str]]) -> tuple[bool, bool]:
        """返回 (是否通过, 是否应下发 Cookie)。"""
        expected = getattr(self.server, "token", "")
        header = self.headers.get("X-Pepsynth-Token", "")
        if _token_matches(expected, header):
            return True, False
        cookies = {}
        for part in (self.headers.get("Cookie") or "").split(";"):
            name, _, value = part.strip().partition("=")
            if name:
                cookies[name.strip()] = value.strip()
        if _token_matches(expected, cookies.get(COOKIE_NAME, "")):
            return True, False
        query_token = (qs.get("token") or [""])[0]
        if _token_matches(expected, query_token):
            return True, True
        return False, False

    def _guard(self, qs: dict[str, list[str]]) -> tuple[bool, str]:
        """Host → token 双重校验；通过后把待下发的 Cookie 挂到本请求（_send 统一透传）。"""
        self._pending_cookie = ""
        if not self._host_ok():
            return False, ""
        ok, set_cookie = self._token_ok(qs)
        if not ok:
            self._error(
                401,
                "缺少或错误的访问 token。请通过桌面窗口或 ?token=<启动时生成的 token> 访问。",
            )
            return False, ""
        cookie = ""
        if set_cookie:
            cookie = f"{COOKIE_NAME}={(qs.get('token') or [''])[0]}; Path=/; HttpOnly; SameSite=Strict"
        self._pending_cookie = cookie
        return True, cookie

    # -- 请求体 -------------------------------------------------------------

    def _read_json_body(self) -> dict[str, Any] | None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        if length <= 0:
            self._error(400, "请求体为空")
            return None
        if length > MAX_BODY:
            self._error(413, f"请求体过大（上限 {MAX_BODY // 1024} KB）")
            return None
        raw = self.rfile.read(length)
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._error(400, "请求体不是合法的 UTF-8 JSON")
            return None
        if not isinstance(payload, dict):
            self._error(400, "请求体应为 JSON 对象")
            return None
        return payload

    # -- 路由 ---------------------------------------------------------------

    def _split_path(self) -> tuple[str, dict[str, list[str]]]:
        parts = urlsplit(self.path)
        return parts.path, parse_qs(parts.query, keep_blank_values=True)

    def _static_file(self, entry: tuple[Path, str], rel_name: str) -> None:
        file_path = entry[0]
        if not file_path.is_file():
            self._error(503, f"缺少静态文件：{rel_name}（请重新安装或重新构建前端资源）")
            return
        self._send(200, file_path.read_bytes(), entry[1])

    def do_GET(self) -> None:  # noqa: N802 - 基类接口
        path, qs = self._split_path()
        ok, cookie = self._guard(qs)
        if not ok:
            return

        if path in ("/", "/index.html"):
            entry = APP_FILES["index.html"]
            if not entry[0].is_file():
                self._error(503, "缺少主页静态文件 web/app/index.html")
                return
            self._send(200, entry[0].read_bytes(), entry[1], cookie=cookie)
            return
        if path in ("/draw/", "/draw/index.html"):
            body = _draw_page_html()
            if not body:
                self._error(503, "缺少绘图页静态文件 web/ketcher/index.html")
                return
            self._send(200, body, "text/html; charset=utf-8")
            return
        if path.startswith("/static/"):
            entry = STATIC_FILES.get(path[len("/static/"):])
            if entry is None:
                self._error(404, "未找到该静态文件")
                return
            self._static_file((Path(entry[0]), entry[1]), path[len("/static/"):])
            return
        if path.startswith("/app/"):
            name = path[len("/app/"):]
            entry = APP_FILES.get(name)
            if entry is None:
                self._error(404, "未找到该静态文件")
                return
            self._static_file(entry, name)
            return

        if path == "/api/meta":
            self._json(200, _desktop_meta(self.server.workspace))
            return
        if path == "/api/reports":
            try:
                reports = list_reports(self.server.workspace)
            except WorkspaceError as exc:
                self._error(400, str(exc))
                return
            self._json(200, {"ok": True, "workspace": str(self.server.workspace), "reports": reports})
            return

        segments = path.strip("/").split("/")
        if len(segments) == 5 and segments[0] == "api" and segments[1] == "reports":
            slug, marker, version = segments[2], segments[3], segments[4]
            if marker != "versions":
                self._error(404, "未找到该路径")
                return
            fmt = "md" if (qs.get("format") or ["json"])[0] == "md" else "json"
            try:
                version_num = int(version)
                file_path = resolve_version_file(self.server.workspace, slug, version_num, fmt=fmt)
            except WorkspaceError as exc:
                self._error(_workspace_error_status(exc), str(exc))
                return
            except ValueError:
                self._error(400, f"版本号不合法：{version!r}（只允许正整数）")
                return
            if fmt == "md":
                self._send(200, file_path.read_bytes(), "text/markdown; charset=utf-8")
            else:
                self._send(200, file_path.read_bytes(), "application/json; charset=utf-8")
            return
        if len(segments) >= 7 and segments[0] == "api" and segments[1] == "reports" and segments[3] == "versions" and segments[5] == "assets":
            slug, version, rel = segments[2], segments[4], "/".join(segments[6:])
            try:
                version_num = int(version)
                asset_path = resolve_asset(self.server.workspace, slug, version_num, rel)
            except WorkspaceError as exc:
                self._error(_workspace_error_status(exc), str(exc))
                return
            except ValueError:
                self._error(400, f"版本号不合法：{version!r}（只允许正整数）")
                return
            content_type = ASSET_CONTENT_TYPES.get(asset_path.suffix.lower(), "application/octet-stream")
            self._send(200, asset_path.read_bytes(), content_type)
            return

        self._error(404, "未找到该路径")

    def do_POST(self) -> None:  # noqa: N802 - 基类接口
        path, qs = self._split_path()
        ok, _ = self._guard(qs)
        if not ok:
            return
        if path in ("/api/convert", "/api/check"):
            payload = self._read_json_body()
            if payload is None:
                return

            def _text(key: str, default: str = "") -> str:
                value = payload.get(key, default)
                return default if value is None else (value if isinstance(value, str) else str(value))

            try:
                if path == "/api/convert":
                    result = convert_structure(
                        _text("struct"),
                        kind=_text("kind", "residue"),
                        base=_text("base"),
                        fmt=_text("format", "auto"),
                    )
                else:
                    result = check_sequence(_text("sequence"))
            except KetcherError as exc:
                self._error(400, str(exc))
                return
            except Exception as exc:  # pragma: no cover - 防御性
                print(f"[pepsynth desktop] 内部错误：{exc}", file=sys.stderr)
                self._error(500, f"服务器内部错误：{exc}")
                return
            self._json(200, result)
            return
        if path == "/api/generate-report":
            payload = self._read_json_body()
            if payload is None:
                return
            sequence = payload.get("sequence")
            sequence = sequence.strip() if isinstance(sequence, str) else ""
            if not sequence:
                self._error(400, '缺少序列：请求体应为 {"sequence": "<ProForma 序列>"}')
                return
            options = payload.get("options")
            if options is not None and not isinstance(options, dict):
                self._error(400, 'options 必须是对象：{"cyclization": ..., "disulfides": [...], ...}')
                return
            try:
                result = generate_report(self.server.workspace, sequence, options)
            except ParseError as exc:
                self._error(400, f"序列解析失败：{exc}")
                return
            except ValueError as exc:
                self._error(400, str(exc))
                return
            except Exception as exc:
                print(f"[pepsynth desktop] 生成报告失败：{exc}", file=sys.stderr)
                self._error(500, f"生成报告失败：{exc}")
                return
            self._json(200, result)
            return
        if path == "/api/open-workspace":
            try:
                _open_directory(Path(self.server.workspace))
            except Exception as exc:
                self._error(500, f"无法打开工作区目录：{exc}")
                return
            self._json(200, {"ok": True, "workspace": str(self.server.workspace)})
            return
        self._error(404, "未找到该路径")

    def do_PUT(self) -> None:  # noqa: N802 - 基类接口
        # keep-alive 复用同一 handler 时清掉上一请求遗留的待下发 Cookie，405 不带 Set-Cookie
        self._pending_cookie = ""
        self._error(405, "只允许 GET/POST")

    do_DELETE = do_PUT
    do_PATCH = do_PUT
    do_HEAD = do_PUT


class DesktopHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != "nt"


def create_server(
    host: str = "127.0.0.1", port: int = 0, workspace: Path | str = ".", token: str = ""
) -> DesktopHTTPServer:
    if host not in ("127.0.0.1", "localhost"):
        raise WorkspaceError(f"桌面服务只允许监听本机回环地址，拒绝 {host!r}")
    server = DesktopHTTPServer((host, port), DesktopHandler)
    server.workspace = Path(workspace).resolve()
    server.token = token
    return server
