"""桌面窗口入口（pywebview · Windows EdgeChromium 后端）。

阶段一范围：原生窗口 + 工作区 + 只读报告列表 + Ketcher 绘图入口 + PyInstaller 打包。
不做新建分析、人工签署、证据库界面；不改化学规则与机制图。

- 每次启动生成随机 token，窗口加载 ``http://127.0.0.1:<port>/?token=<token>``；
- 进程内启动 desktop_server（仅 127.0.0.1，默认端口 0 由系统分配）；
- 关闭窗口后停止服务并退出；
- Windows 用命名互斥量做单实例保护；缺 pywebview 时给出中文安装提示，不静默失败。
"""

from __future__ import annotations

import os
import secrets
import sys
import threading
from pathlib import Path

MUTEX_NAME = "Local\\pepsynth-desktop-single-instance"
WINDOW_TITLE = "pepsynth · 多肽合成证据工作台"
INSTALL_HINT = (
    "缺少桌面窗口依赖 pywebview。请在本项目环境中安装：\n"
    '  pip install -e ".[desktop]"\n'
    "（Windows 使用 Edge WebView2 后端，需要系统已安装 WebView2 Runtime；"
    "Windows 10/11 一般自带，缺失时可从微软官网安装。）"
)
WINDOW_FAILURE_HINT = (
    "pepsynth 桌面窗口启动失败：{err}\n\n"
    "最常见原因是系统缺少 WebView2 Runtime（Windows 10/11 一般自带）。\n"
    "请从微软官网下载安装 Evergreen WebView2 Runtime 后重试：\n"
    "https://developer.microsoft.com/microsoft-edge/webview2/\n\n"
    "若已安装仍失败，可在终端运行 python -m pepsynth desktop 查看完整报错。"
)


def _acquire_single_instance() -> bool:
    """Windows：命名互斥量防重复开窗；其他平台本阶段不做（返回 True 并由提示说明）。"""
    if os.name != "nt":
        return True
    import ctypes

    ctypes.windll.kernel32.CreateMutexW(None, False, MUTEX_NAME)
    return ctypes.windll.kernel32.GetLastError() != 183  # ERROR_ALREADY_EXISTS


def _alert(message: str) -> None:
    if os.name == "nt":
        import ctypes

        ctypes.windll.user32.MessageBoxW(None, message, "pepsynth", 0x40)
    else:
        print(message, file=sys.stderr)


def run(workspace: str | None = None, port: int = 0) -> int:
    try:
        import webview  # noqa: F401
    except ImportError:
        print(INSTALL_HINT, file=sys.stderr)
        return 2

    from .desktop_server import create_server
    from .workspace import default_root, ensure_workspace

    if not _acquire_single_instance():
        _alert("pepsynth 桌面版已在运行，请勿重复启动。")
        return 1

    try:
        root = ensure_workspace(Path(workspace) if workspace else default_root())
    except OSError as exc:
        print(f"无法创建/访问工作区目录：{exc}", file=sys.stderr)
        return 2

    token = secrets.token_urlsafe(32)
    try:
        server = create_server("127.0.0.1", port, workspace=root, token=token)
    except OSError as exc:
        print(f"无法监听 127.0.0.1:{port}（{exc}）。端口可能被占用，可用 --port 换一个端口。", file=sys.stderr)
        return 2

    actual_port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{actual_port}/?token={token}"
    print(f"pepsynth 桌面版已启动：工作区 {root}；本地端口 {actual_port}。关闭窗口即退出。")
    print(f"窗口地址（含本次启动的访问 token，勿外传）：{url}")

    try:
        webview.create_window(
            WINDOW_TITLE,
            url,
            width=1400,
            height=900,
            min_size=(1100, 700),
        )
        webview.start()
    except Exception as exc:
        _alert(WINDOW_FAILURE_HINT.format(err=exc))
        return 3
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)
    return 0
