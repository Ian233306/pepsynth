"""本地绘图服务：为 Ketcher 页面提供静态资源与 /api/convert、/api/check。

只用标准库 http.server，默认仅监听 127.0.0.1，无外部网络请求：
- Ketcher 独立包（含 Indigo wasm worker）全部打包在 app.js 内，离线可用；
- 静态文件按白名单（STATIC_FILES）提供，不接受任意路径；
- 换算与校验逻辑全部在 ketcher.py（RDKit + 内置 ProForma 解析器）。
"""

from __future__ import annotations

import json
import os
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from . import __version__
from .ketcher import (
    AA_NAMES_CN,
    KETCHER_VERSION,
    STANDARD_AA,
    STATIC_FILES,
    KetcherError,
    check_sequence,
    convert_structure,
    ketcher_assets_status,
)

MAX_BODY = 2 * 1024 * 1024


def _meta() -> dict[str, Any]:
    return {
        "version": __version__,
        "ketcher_version": KETCHER_VERSION,
        "assets": ketcher_assets_status(),
        "standard_aa": [
            {"code": aa, "three": AA_NAMES_CN[aa][0], "cn": AA_NAMES_CN[aa][1]}
            for aa in STANDARD_AA
        ],
    }


def _text(payload: dict[str, Any], key: str, default: str = "") -> str:
    value = payload.get(key, default)
    if value is None:
        return default
    return value if isinstance(value, str) else str(value)


class KetcherHandler(BaseHTTPRequestHandler):
    server_version = "pepsynth-ketcher/1"

    def log_message(self, fmt: str, *args: Any) -> None:  # noqa: A003 - 基类接口
        return

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._send(status, body, "application/json; charset=utf-8")

    def do_GET(self) -> None:  # noqa: N802 - 基类接口
        path = urlsplit(self.path).path
        if path == "/api/meta":
            self._json(200, _meta())
            return
        if path in ("/", "/index.html"):
            name = "index.html"
        elif path.startswith("/static/"):
            name = path[len("/static/"):]
        else:
            self._json(404, {"ok": False, "error": "未找到该路径"})
            return
        entry = STATIC_FILES.get(name)
        if entry is None:
            self._json(404, {"ok": False, "error": f"未找到静态文件：{name}"})
            return
        file_path = Path(entry[0])
        if not file_path.is_file():
            self._json(
                503,
                {
                    "ok": False,
                    "error": f"缺少静态文件 {entry[0]}；请按 tools/ketcher_ui/README.md 重新构建前端资源。",
                },
            )
            return
        self._send(200, file_path.read_bytes(), entry[1])

    def do_POST(self) -> None:  # noqa: N802 - 基类接口
        path = urlsplit(self.path).path
        if path not in ("/api/convert", "/api/check"):
            self._json(404, {"ok": False, "error": "未找到该路径"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        if length <= 0:
            self._json(400, {"ok": False, "error": "请求体为空"})
            return
        if length > MAX_BODY:
            self._json(413, {"ok": False, "error": f"请求体过大（上限 {MAX_BODY // 1024} KB）"})
            return
        raw = self.rfile.read(length)
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._json(400, {"ok": False, "error": "请求体不是合法的 UTF-8 JSON"})
            return
        if not isinstance(payload, dict):
            self._json(400, {"ok": False, "error": "请求体应为 JSON 对象"})
            return
        try:
            if path == "/api/convert":
                result = convert_structure(
                    _text(payload, "struct"),
                    kind=_text(payload, "kind", "residue"),
                    base=_text(payload, "base"),
                    fmt=_text(payload, "format", "auto"),
                )
            else:
                result = check_sequence(_text(payload, "sequence"))
        except KetcherError as exc:
            self._json(400, {"ok": False, "error": str(exc)})
            return
        except Exception as exc:  # pragma: no cover - 防御性
            print(f"[pepsynth draw] 内部错误：{exc}", file=sys.stderr)
            self._json(500, {"ok": False, "error": f"服务器内部错误：{exc}"})
            return
        self._json(200, result)


class KetcherHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    # Windows 上 SO_REUSEADDR 会允许重复绑定同一端口，关掉以便端口占用时明确报错
    allow_reuse_address = os.name != "nt"


def create_server(host: str = "127.0.0.1", port: int = 8765) -> KetcherHTTPServer:
    return KetcherHTTPServer((host, port), KetcherHandler)


def serve(host: str = "127.0.0.1", port: int = 8765, open_browser: bool = True) -> int:
    status = ketcher_assets_status()
    if not status["available"]:
        raise KetcherError(
            "Ketcher 前端静态资源缺失（"
            + "、".join(status["missing"])
            + f"），目录：{status['dir']}。请按 tools/ketcher_ui/README.md 重新构建。"
        )
    try:
        server = create_server(host, port)
    except OSError as exc:
        raise KetcherError(f"无法监听 {host}:{port}（{exc}）。端口可能被占用，可用 --port 换一个端口。") from exc
    actual_port = server.server_address[1]
    display_host = "127.0.0.1" if host in ("0.0.0.0", "::", "") else host
    url = f"http://{display_host}:{actual_port}/"
    print(f"pepsynth 交互结构绘图（Ketcher）已启动：{url}")
    print("默认仅本机监听；在浏览器页面绘制结构后点「转换为 ProForma 片段」。按 Ctrl+C 退出。")
    if open_browser:
        try:
            webbrowser.open(url)
        except Exception:  # pragma: no cover - 无桌面环境时忽略
            pass
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止。")
    finally:
        server.server_close()
    return 0
