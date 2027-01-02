"""桌面版阶段一测试：工作区初始化、token 鉴权、只读报告 API、静态路由。

不依赖真实 GUI：pywebview 不导入（desktop.run 的窗口路径仅做 CLI --help 级验证），
服务器用 create_server + 随机端口 + urllib/http.client 实测（与 test_ketcher 同模式）。
"""

from __future__ import annotations

import http.client
import json
import shutil
import subprocess
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from pepsynth.desktop_server import create_server
from pepsynth.workspace import default_root, ensure_workspace, list_reports

TOKEN = "test-token-abc123"


def _make_report_workspace(root: Path) -> None:
    """伪造一份合法工作区：index.json + 两个 slug（v1、v2）+ 资产。"""
    ensure_workspace(root)
    (root / "reports" / "demo-a").mkdir(parents=True)
    (root / "reports" / "demo-a" / "assets" / "v2").mkdir(parents=True)
    (root / "reports" / "demo-a" / "v1.json").write_text('{"report_version": 1}\n', encoding="utf-8")
    (root / "reports" / "demo-a" / "v1.md").write_text("# 报告 v1\n\n正文。\n", encoding="utf-8")
    (root / "reports" / "demo-a" / "v2.json").write_text('{"report_version": 2}\n', encoding="utf-8")
    (root / "reports" / "demo-a" / "v2.md").write_text("# 报告 v2\n\n![机理](assets/v2/aspartimide.svg)\n", encoding="utf-8")
    (root / "reports" / "demo-a" / "assets" / "v2" / "aspartimide.svg").write_text(
        "<svg xmlns='http://www.w3.org/2000/svg'/>", encoding="utf-8"
    )
    index = {
        "demo-a": {
            "sequence": "ACDEFG",
            "latest": 2,
            "versions": [
                {
                    "version": 1,
                    "generated_at": "2026-12-21T10:00:00+08:00",
                    "rules_version": "mechanisms@2026-12-17.10",
                    "supersedes": None,
                    "json": "reports/demo-a/v1.json",
                    "md": "reports/demo-a/v1.md",
                    "counts": {},
                },
                {
                    "version": 2,
                    "generated_at": "2026-12-21T11:00:00+08:00",
                    "rules_version": "mechanisms@2026-12-17.10",
                    "supersedes": "v1",
                    "json": "reports/demo-a/v2.json",
                    "md": "reports/demo-a/v2.md",
                    "counts": {"risks": 3},
                },
            ],
        }
    }
    (root / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")


@pytest.fixture()
def ws(tmp_path: Path) -> Path:
    _make_report_workspace(tmp_path)
    return tmp_path


@pytest.fixture()
def base(ws: Path):
    server = create_server("127.0.0.1", 0, workspace=ws, token=TOKEN)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)


def _get(url: str, headers: dict | None = None):
    req = urllib.request.Request(url, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status, resp.headers, resp.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.headers, exc.read()


def _get_json(url: str, headers: dict | None = None):
    status, _, body = _get(url, headers)
    try:
        return status, json.loads(body.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return status, None


def _auth_url(base: str, path: str) -> str:
    sep = "&" if "?" in path else "?"
    return base + path + sep + "token=" + TOKEN


def test_workspace_ensure_and_empty(tmp_path: Path) -> None:
    root = ensure_workspace(tmp_path / "fresh")
    assert (root / "reports").is_dir() and (root / "blocks").is_dir()
    assert (root / "manual.yaml").is_file() and (root / "manual.yaml").read_text(encoding="utf-8").startswith("#")
    assert list_reports(root) == []
    assert str(default_root()).lower().endswith("pepsynth-workspace")


def test_api_reports_empty(tmp_path: Path) -> None:
    ensure_workspace(tmp_path)
    server = create_server("127.0.0.1", 0, workspace=tmp_path, token=TOKEN)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        status, data = _get_json(_auth_url(f"http://127.0.0.1:{server.server_address[1]}", "/api/reports"))
        assert status == 200 and data["ok"] is True and data["reports"] == []
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)


def test_api_reports_list(base: str) -> None:
    status, data = _get_json(_auth_url(base, "/api/reports"))
    assert status == 200 and data["ok"] is True
    reports = data["reports"]
    assert len(reports) == 1 and reports[0]["slug"] == "demo-a"
    assert reports[0]["latest"] == 2 and reports[0]["sequence"] == "ACDEFG"
    versions = reports[0]["versions"]
    assert [v["version"] for v in versions] == [1, 2]
    assert versions[1]["rules_version"] == "mechanisms@2026-12-17.10"
    assert versions[1]["generated_at"] == "2026-12-21T11:00:00+08:00"
    assert versions[1]["json"] == "reports/demo-a/v2.json"


def test_api_report_read_json_and_md(base: str) -> None:
    status, _, body = _get(_auth_url(base, "/api/reports/demo-a/versions/2"))
    assert status == 200 and b"report_version" in body and b"2" in body
    status, headers, body = _get(_auth_url(base, "/api/reports/demo-a/versions/1?format=md"))
    assert status == 200 and "text/markdown" in headers.get("Content-Type", "")
    assert "报告 v1" in body.decode("utf-8")


def test_api_report_not_found(base: str) -> None:
    status, data = _get_json(_auth_url(base, "/api/reports/nope-x/versions/1"))
    assert status == 404 and data and "没有报告" in data["error"]
    status, data = _get_json(_auth_url(base, "/api/reports/demo-a/versions/9"))
    assert status == 404 and data and "没有版本" in data["error"]
    status, _, _ = _get(_auth_url(base, "/api/reports/demo-a/versions/9?format=md"))
    assert status == 404


def test_api_report_bad_slug_and_version(base: str) -> None:
    status, data = _get_json(_auth_url(base, "/api/reports/" + "%2E%2E%2Fescape" + "/versions/1"))
    assert status == 400
    status, data = _get_json(_auth_url(base, "/api/reports/Demo-A/versions/1"))
    assert status == 400 and "slug 不合法" in data["error"]
    status, data = _get_json(_auth_url(base, "/api/reports/demo-a/versions/0"))
    assert status == 400 and "版本号不合法" in data["error"]
    status, data = _get_json(_auth_url(base, "/api/reports/demo-a/versions/-1"))
    assert status == 400
    status, data = _get_json(_auth_url(base, "/api/reports/demo-a/versions/abc"))
    assert status == 400


def test_api_report_asset_route(base: str) -> None:
    status, headers, body = _get(_auth_url(base, "/api/reports/demo-a/versions/2/assets/assets/v2/aspartimide.svg"))
    assert status == 200 and "image/svg+xml" in headers.get("Content-Type", "")
    assert b"<svg" in body
    status, _, _ = _get(_auth_url(base, "/api/reports/demo-a/versions/2/assets/assets/v2/missing.svg"))
    assert status == 404
    status, _, _ = _get(_auth_url(base, "/api/reports/demo-a/versions/2/assets/assets/../../v2.json"))
    assert status == 400
    status, _, _ = _get(_auth_url(base, "/api/reports/demo-a/versions/2/assets/assets/v2/v2.json"))
    assert status == 400


def test_api_report_asset_version_mismatch(base: str) -> None:
    # v1 的 URL 不允许访问 v2 目录下的资产（复审 F-36 反例）
    status, data = _get_json(_auth_url(base, "/api/reports/demo-a/versions/1/assets/assets/v2/aspartimide.svg"))
    assert status == 400 and data and "不匹配" in data["error"]
    status, data = _get_json(_auth_url(base, "/api/reports/demo-a/versions/2/assets/assets/v1/aspartimide.svg"))
    assert status == 400 and "不匹配" in data["error"]
    # 版本与目录一致但文件不存在 → 404（而非 400）
    status, data = _get_json(_auth_url(base, "/api/reports/demo-a/versions/1/assets/assets/v1/aspartimide.svg"))
    assert status == 404 and "资产不存在" in data["error"]


def test_resolve_asset_requires_version_dir(ws: Path) -> None:
    from pepsynth.workspace import WorkspaceError, resolve_asset

    assert resolve_asset(ws, "demo-a", 2, "assets/v2/aspartimide.svg").is_file()
    with pytest.raises(WorkspaceError, match="不匹配"):
        resolve_asset(ws, "demo-a", 1, "assets/v2/aspartimide.svg")
    with pytest.raises(WorkspaceError, match="不匹配"):
        resolve_asset(ws, "demo-a", 2, "assets/v1/aspartimide.svg")
    with pytest.raises(WorkspaceError, match="不匹配"):
        resolve_asset(ws, "demo-a", 2, "aspartimide.svg")


@pytest.fixture()
def ws_legacy(tmp_path: Path) -> Path:
    """旧版共享资产工作区（复审第2回 F-37）：v10 的 md 引用 assets/<file>（无版本子目录）。"""
    ensure_workspace(tmp_path)
    d = tmp_path / "reports" / "old-demo"
    (d / "assets").mkdir(parents=True)
    (d / "assets" / "aspartimide.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'/>", encoding="utf-8")
    (d / "v10.json").write_text('{"report_version": 10}\n', encoding="utf-8")
    (d / "v10.md").write_text("# 报告 v10\n\n![机理](assets/aspartimide.svg)\n", encoding="utf-8")
    index = {
        "old-demo": {
            "sequence": "ACDE",
            "latest": 10,
            "versions": [
                {
                    "version": 10,
                    "generated_at": "2026-12-10T09:00:00+08:00",
                    "rules_version": "mechanisms@2026-12-17.10",
                    "supersedes": None,
                    "json": "reports/old-demo/v10.json",
                    "md": "reports/old-demo/v10.md",
                    "counts": {},
                }
            ],
        }
    }
    (tmp_path / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
    return tmp_path


@pytest.fixture()
def base_legacy(ws_legacy: Path):
    server = create_server("127.0.0.1", 0, workspace=ws_legacy, token=TOKEN)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)


def test_api_report_legacy_shared_asset(base_legacy: str) -> None:
    # 复审第2回 F-37：旧版（v5~v10）报告的共享资产 assets/<file> 兼容放行
    status, headers, body = _get(_auth_url(base_legacy, "/api/reports/old-demo/versions/10/assets/assets/aspartimide.svg"))
    assert status == 200 and "image/svg+xml" in headers.get("Content-Type", "") and b"<svg" in body
    # 显式版本目录仍按版本校验：v10 请求 assets/v21/... → 400
    status, data = _get_json(_auth_url(base_legacy, "/api/reports/old-demo/versions/10/assets/assets/v21/aspartimide.svg"))
    assert status == 400 and "不匹配" in data["error"]
    # v10 请求 assets/v10/...（目录不存在）→ 404 而非 400
    status, data = _get_json(_auth_url(base_legacy, "/api/reports/old-demo/versions/10/assets/assets/v10/aspartimide.svg"))
    assert status == 404 and "资产不存在" in data["error"]
    # 共享资产不存在 → 404
    status, data = _get_json(_auth_url(base_legacy, "/api/reports/old-demo/versions/10/assets/assets/nope.svg"))
    assert status == 404 and "资产不存在" in data["error"]
    # 共享资产带非白名单扩展名 → 400（suffix 检查对 legacy 分支同样生效）
    status, data = _get_json(_auth_url(base_legacy, "/api/reports/old-demo/versions/10/assets/assets/v10.json"))
    assert status == 400 and "类型不允许" in data["error"]
    # 旧版 md 读取不受影响
    status, _, body = _get(_auth_url(base_legacy, "/api/reports/old-demo/versions/10?format=md"))
    assert status == 200 and "assets/aspartimide.svg" in body.decode("utf-8")


def test_resolve_asset_legacy_shared(ws_legacy: Path) -> None:
    from pepsynth.workspace import WorkspaceError, resolve_asset

    assert resolve_asset(ws_legacy, "old-demo", 10, "assets/aspartimide.svg").is_file()
    with pytest.raises(WorkspaceError, match="不匹配"):
        resolve_asset(ws_legacy, "old-demo", 10, "assets/v21/aspartimide.svg")
    with pytest.raises(WorkspaceError, match="资产不存在"):
        resolve_asset(ws_legacy, "old-demo", 10, "assets/missing.svg")


def test_no_token_401(base: str) -> None:
    for path in ("/api/reports", "/api/meta", "/", "/draw/", "/static/ui.js"):
        status, data = _get_json(base + path)
        assert status == 401 and data and "token" in data["error"], path
    status, data = _get_json(base + "/api/reports?token=wrong-token")
    assert status == 401
    status, data = _get_json(base + "/api/reports")
    assert status == 401


def test_bad_host_403(base: str) -> None:
    conn = http.client.HTTPConnection("127.0.0.1", int(base.rsplit(":", 1)[1]), timeout=15)
    conn.request("GET", "/api/reports?token=" + TOKEN, headers={"Host": "evil.example.com"})
    resp = conn.getresponse()
    body = json.loads(resp.read().decode("utf-8"))
    conn.close()
    assert resp.status == 403 and "Host 不允许" in body["error"]


def test_token_via_header_and_cookie(base: str) -> None:
    status, data = _get_json(base + "/api/reports", headers={"X-Pepsynth-Token": TOKEN})
    assert status == 200 and data["ok"] is True
    status, resp_headers, _ = _get(base + "/?token=" + TOKEN)
    assert status == 200 and "text/html" in resp_headers.get("Content-Type", "")
    cookies = resp_headers.get_all("Set-Cookie") or []
    assert any(c.startswith("pepsynth_token=") and "HttpOnly" in c and "SameSite=Strict" in c for c in cookies)
    cookie = next(c for c in cookies if c.startswith("pepsynth_token=")).split(";")[0]
    status, data = _get_json(base + "/api/meta", headers={"Cookie": cookie})
    assert status == 200 and data["mode"] == "desktop" and data["workspace"]
    assert "mechanisms@2026-12-29.1" in data["rules_version"]


def test_query_token_sets_cookie_on_all_responses(base: str) -> None:
    # 复审 F-36：?token= 首次命中任意响应（API/静态/资产）都要换发 Cookie
    paths = ("/api/meta", "/api/reports", "/app/app.js", "/static/ui.js", "/draw/")
    for path in paths:
        status, headers, _ = _get(_auth_url(base, path))
        assert status == 200, path
        cookies = headers.get_all("Set-Cookie") or []
        assert any(
            c.startswith("pepsynth_token=") and "HttpOnly" in c and "SameSite=Strict" in c for c in cookies
        ), path + " 未下发 Cookie"
    status, headers, body = _get(_auth_url(base, "/api/reports/demo-a/versions/2/assets/assets/v2/aspartimide.svg"))
    assert status == 200 and b"<svg" in body
    assert any(c.startswith("pepsynth_token=") for c in headers.get_all("Set-Cookie") or [])
    # 头/Cookie 鉴权不再换发 Cookie
    status, headers, _ = _get(base + "/api/meta", headers={"X-Pepsynth-Token": TOKEN})
    assert status == 200 and not (headers.get_all("Set-Cookie") or [])


def test_draw_page_has_back_link(base: str) -> None:
    # 复审 F-33：桌面服务在 /draw/ 顶部注入返回主页链接；原 draw 页面文件不变。
    # 返回条固定 36px 并把 #app 收窄同样高度，避免 body 多出滚动、条被滚出视口。
    status, _, body = _get(_auth_url(base, "/draw/"))
    html = body.decode("utf-8")
    assert status == 200 and "← 返回报告主页" in html and 'href="/"' in html
    assert "height:36px" in html and "calc(100vh - 36px)" in html
    assert "交互结构绘图（Ketcher）" in html
    from pepsynth.ketcher import STATIC_FILES

    original = Path(STATIC_FILES["index.html"][0]).read_text(encoding="utf-8")
    assert "返回报告主页" not in original
    assert "calc(100vh - 36px)" not in original


def test_api_convert_smoke(base: str) -> None:
    # 复审 F-31：desktop 服务器自带 /api/convert（RDKit 路径）——甘氨酸游离氨基酸 → 残基式
    conn = http.client.HTTPConnection("127.0.0.1", int(base.rsplit(":", 1)[1]), timeout=15)
    payload = json.dumps({"struct": "NCC(=O)O", "format": "smiles", "kind": "residue", "base": ""}).encode("utf-8")
    conn.request("POST", "/api/convert?token=" + TOKEN, body=payload, headers={"Content-Type": "application/json"})
    resp = conn.getresponse()
    data = json.loads(resp.read().decode("utf-8"))
    conn.close()
    assert resp.status == 200
    assert data["residue_formula"] and data["token"].startswith("X[Formula:")


def test_desktop_app_js_render_fixes(base: str) -> None:
    # 复审 F-34/F-35 的静态回归标记：frontmatter 剥离、blockquote、请求序号
    status, _, body = _get(_auth_url(base, "/app/app.js"))
    js = body.decode("utf-8")
    assert status == 200
    assert "stripFrontmatter" in js and "blockquote" in js and "requestSeq" in js


def test_app_js_blockquote_multiline_render(tmp_path: Path) -> None:
    # 复审第2回 F-38：多行 blockquote 逐行渲染，连接符 <br> 不得被 escapeHtml 转成字面量。
    # 行为级回归：用 Node 执行 app.js 中不依赖 document 的渲染函数（fetchJson 之前的头部切片）。
    node = shutil.which("node")
    if not node:
        pytest.skip("node 不可用，跳过 app.js 行为级渲染回归")
    from pepsynth.desktop_server import APP_DIR

    js = (APP_DIR / "app.js").read_text(encoding="utf-8")
    head = js[: js.index("function fetchJson")]
    script = head + (
        "\nvar out = renderMarkdown('> 定位：C 末端\\n> 证据：文献 X\\n\\n普通段落。', { slug: 's', version: 1 });"
        "\nif (out.indexOf('<blockquote>定位：C 末端<br>证据：文献 X</blockquote>') < 0) {"
        "\n  console.error('BAD-BLOCKQUOTE: ' + out); process.exit(1);"
        "\n}"
        "\nif (out.indexOf('&lt;br&gt;') >= 0) {"
        "\n  console.error('ESCAPED-BR: ' + out); process.exit(2);"
        "\n}"
        "\nconsole.log('RENDER-OK');"
    )
    path = tmp_path / "render_check.js"
    path.write_text(script, encoding="utf-8")
    proc = subprocess.run([node, str(path)], capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert proc.returncode == 0, (proc.stdout or "") + (proc.stderr or "")
    assert "RENDER-OK" in proc.stdout


def test_desktop_static_pages(base: str) -> None:
    status, _, body = _get(_auth_url(base, "/"))
    assert status == 200 and "报告列表" in body.decode("utf-8") and b"/app/app.js" in body
    status, headers, _ = _get(_auth_url(base, "/app/app.js"))
    assert status == 200 and "javascript" in headers.get("Content-Type", "")
    status, headers, _ = _get(_auth_url(base, "/app/app.css"))
    assert status == 200 and "css" in headers.get("Content-Type", "")
    status, _, body = _get(_auth_url(base, "/draw/"))
    assert status == 200 and "交互结构绘图（Ketcher）" in body.decode("utf-8")
    status, _, _ = _get(_auth_url(base, "/static/app.js"))
    assert status == 200
    status, data = _get_json(_auth_url(base, "/app/unknown.js"))
    assert status == 404


def test_api_meta_and_404(base: str) -> None:
    status, data = _get_json(_auth_url(base, "/api/meta"))
    assert status == 200 and data["ketcher_version"] and len(data["standard_aa"]) == 20
    status, data = _get_json(_auth_url(base, "/api/nothing"))
    assert status == 404
    status, data = _get_json(_auth_url(base, "/api/reports/demo-a/others/1"))
    assert status == 404


def test_method_not_allowed(base: str) -> None:
    conn = http.client.HTTPConnection("127.0.0.1", int(base.rsplit(":", 1)[1]), timeout=15)
    conn.request("PUT", "/api/reports?token=" + TOKEN, headers={"X-Pepsynth-Token": TOKEN})
    resp = conn.getresponse()
    conn.close()
    assert resp.status == 405


def test_method_not_allowed_no_stale_cookie(base: str, monkeypatch: pytest.MonkeyPatch) -> None:
    # 收尾小修（复审第2回非阻断项）：keep-alive 复用同一 handler 时，405 不得携带
    # 上一请求遗留的 Set-Cookie。服务默认 HTTP/1.0（每请求即断、handler 不复用），
    # 这里临时升 HTTP/1.1 使同一 handler 真实复用来复现该场景。
    from pepsynth import desktop_server

    monkeypatch.setattr(desktop_server.DesktopHandler, "protocol_version", "HTTP/1.1")
    conn = http.client.HTTPConnection("127.0.0.1", int(base.rsplit(":", 1)[1]), timeout=15)
    try:
        conn.request("GET", "/?token=" + TOKEN)
        resp = conn.getresponse()
        body = resp.read()
        assert resp.status == 200 and "报告列表" in body.decode("utf-8")
        cookies = resp.headers.get_all("Set-Cookie") or []
        assert any(c.startswith("pepsynth_token=") for c in cookies)

        conn.request("PUT", "/api/reports?token=" + TOKEN, headers={"X-Pepsynth-Token": TOKEN})
        resp2 = conn.getresponse()
        resp2.read()
        assert resp2.status == 405
        assert not (resp2.headers.get_all("Set-Cookie") or [])

        conn.request("HEAD", "/", headers={"Connection": "close"})
        resp3 = conn.getresponse()
        resp3.read()
        assert resp3.status == 405
        assert not (resp3.headers.get_all("Set-Cookie") or [])
    finally:
        conn.close()


def test_open_workspace_requires_token(base: str, monkeypatch: pytest.MonkeyPatch) -> None:
    status, data = _get_json(base + "/api/open-workspace", headers={"Content-Type": "application/json"})
    assert status == 401
    calls: list[Path] = []
    monkeypatch.setattr("pepsynth.desktop_server._open_directory", lambda p: calls.append(Path(p)))
    req = urllib.request.Request(
        base + "/api/open-workspace",
        data=b"{}",
        headers={"Content-Type": "application/json", "X-Pepsynth-Token": TOKEN},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        status = resp.status
        data = json.loads(resp.read().decode("utf-8"))
    assert status == 200 and data["ok"] is True and len(calls) == 1


def test_desktop_cli_help() -> None:
    from pepsynth.cli import build_parser

    parser = build_parser()
    help_text = parser.format_help()
    assert "desktop" in help_text
    sub = next(a for a in parser._subparsers._group_actions if a.dest == "command").choices["desktop"]
    opts = {a.option_strings[0] for a in sub._actions if a.option_strings}
    assert "--workspace" in opts and "--port" in opts


def _install_fake_webview(monkeypatch: pytest.MonkeyPatch, *, fail: bool) -> dict:
    import sys
    import types

    fake = types.ModuleType("webview")
    captured: dict = {}

    def create_window(title, url, **kwargs):
        if fail:
            raise RuntimeError("WebView2 Runtime not found (simulated)")
        captured["title"] = title
        captured["url"] = url
        return object()

    fake.create_window = create_window
    fake.start = lambda *a, **k: None
    monkeypatch.setitem(sys.modules, "webview", fake)
    return captured


def test_desktop_run_window_failure_alert(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    # 复审 F-32：窗口启动失败时弹中文提示（含 WebView2 指引）并返回非 0
    from pepsynth import desktop

    _install_fake_webview(monkeypatch, fail=True)
    monkeypatch.setattr(desktop, "_acquire_single_instance", lambda: True)
    alerts: list[str] = []
    monkeypatch.setattr(desktop, "_alert", lambda msg: alerts.append(msg))
    rc = desktop.run(workspace=str(tmp_path / "ws"), port=0)
    assert rc != 0
    assert alerts and "WebView2 Runtime" in alerts[0] and "webview2" in alerts[0].lower()


def test_desktop_run_success_shuts_server(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    from pepsynth import desktop

    captured = _install_fake_webview(monkeypatch, fail=False)
    monkeypatch.setattr(desktop, "_acquire_single_instance", lambda: True)
    monkeypatch.setattr(desktop, "_alert", lambda msg: pytest.fail("不应弹提示：" + msg))
    rc = desktop.run(workspace=str(tmp_path / "ws"), port=0)
    assert rc == 0
    assert captured["title"] == desktop.WINDOW_TITLE
    url = captured["url"]
    assert url.startswith("http://127.0.0.1:") and "token=" in url
    assert (tmp_path / "ws" / "manual.yaml").is_file()


def _post_json(base: str, path: str, payload: dict, token: str = TOKEN):
    conn = http.client.HTTPConnection("127.0.0.1", int(base.rsplit(":", 1)[1]), timeout=60)
    conn.request(
        "POST",
        path + "?token=" + token,
        body=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    resp = conn.getresponse()
    data = json.loads(resp.read().decode("utf-8"))
    conn.close()
    return resp.status, data


def test_api_meta_report_generation_flag(base: str) -> None:
    status, data = _get_json(_auth_url(base, "/api/meta"))
    assert status == 200
    assert data["mode"] == "desktop"
    assert data["report_generation"] is True


def test_api_generate_report_creates_version(base: str, ws: Path) -> None:
    status, data = _post_json(base, "/api/generate-report", {"sequence": "KLLLFHD"})
    assert status == 200 and data["ok"] is True
    assert data["slug"].startswith("klllfhd-")
    assert data["version"] == 1
    assert data["length"] == 7
    assert data["structure_status"] == "已渲染" and "<svg" in data["structure_svg"]
    # 画板 molblock：锚点 alias 单字母与裸序列逐位一致
    molblock = data["structure_molblock"]
    assert molblock and "V2000" in molblock
    alias_letters = []
    mb_lines = molblock.splitlines()
    for i, line in enumerate(mb_lines):
        if line.startswith("A  ") and line[3:].strip().isdigit():
            alias_letters.append(mb_lines[i + 1].strip())
    assert alias_letters == ["K", "L", "L", "L", "F", "H\u200b", "D"]
    assert data["proforma"] == "KLLLFHD"
    assert data["report_url"] == f"/api/reports/{data['slug']}/versions/1?format=md"
    # 报告已落盘（json/md/结构式资产）并登记进 index.json
    slug_dir = ws / "reports" / data["slug"]
    assert (slug_dir / "v1.json").is_file() and (slug_dir / "v1.md").is_file()
    assert (slug_dir / "assets" / "v1" / "structure.svg").is_file()
    # molblock 仅作为 API 响应载体，不进落盘 JSON 正文
    saved = json.loads((slug_dir / "v1.json").read_text(encoding="utf-8"))
    assert "molblock" not in saved["structure"]
    index = json.loads((ws / "index.json").read_text(encoding="utf-8"))
    assert data["slug"] in index and index[data["slug"]]["latest"] == 1
    # 同序列再次生成 → 追加 v2，不覆盖 v1
    status, data2 = _post_json(base, "/api/generate-report", {"sequence": "KLLLFHD"})
    assert status == 200 and data2["version"] == 2
    assert (slug_dir / "v1.json").is_file() and (slug_dir / "v2.json").is_file()
    # report_url 可经只读 API 取回 Markdown 正文
    status, headers, body = _get(_auth_url(base, data["report_url"]))
    assert status == 200 and "KLLLFHD" in body.decode("utf-8")


def test_api_generate_report_invalid_sequence(base: str) -> None:
    status, data = _post_json(base, "/api/generate-report", {"sequence": "ZZZ"})
    assert status == 400 and data["ok"] is False
    assert "解析失败" in data["error"] or "未知" in data["error"]


def test_api_generate_report_requires_token(base: str) -> None:
    conn = http.client.HTTPConnection("127.0.0.1", int(base.rsplit(":", 1)[1]), timeout=15)
    conn.request(
        "POST",
        "/api/generate-report",
        body=json.dumps({"sequence": "A"}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    resp = conn.getresponse()
    resp.read()
    conn.close()
    assert resp.status == 401


def test_api_generate_report_cyclization_options(base: str, ws: Path) -> None:
    status, data = _post_json(
        base,
        "/api/generate-report",
        {"sequence": "RGD", "options": {"cyclization": "head-to-tail"}},
    )
    assert status == 200 and data["ok"] is True
    assert data["structure_status"] == "已渲染"
    assert data["structure_form"] == "头尾成环"
    assert "<svg" in data["structure_svg"]
    molblock = data["structure_molblock"]
    assert molblock and "V2000" in molblock
    alias_letters = []
    mb_lines = molblock.splitlines()
    for i, line in enumerate(mb_lines):
        if line.startswith("A  ") and line[3:].strip().isdigit():
            alias_letters.append(mb_lines[i + 1].strip())
    assert alias_letters == ["R", "G", "D"]

    status, data = _post_json(
        base,
        "/api/generate-report",
        {"sequence": "CGC", "options": {"cyclization": "disulfide", "disulfides": ["1-3"]}},
    )
    assert status == 200 and data["ok"] is True
    assert data["structure_status"] == "已渲染"
    assert data["structure_form"] == "线性前体 + 二硫键"


def test_api_generate_report_bad_pair_reports_unrendered(base: str) -> None:
    status, data = _post_json(
        base,
        "/api/generate-report",
        {"sequence": "CGC", "options": {"cyclization": "disulfide", "disulfides": ["9-9"]}},
    )
    assert status == 200 and data["ok"] is True
    assert data["structure_status"] == "未渲染"
    assert "9-9" in data["structure_reason"]
    assert data["structure_svg"] == ""
    assert data["structure_molblock"] == ""


def test_api_generate_report_unknown_cyclization_rejected(base: str) -> None:
    status, data = _post_json(
        base,
        "/api/generate-report",
        {"sequence": "RGD", "options": {"cyclization": "nope"}},
    )
    assert status == 400 and data["ok"] is False
    assert "未知环化方式" in data["error"]


def test_api_generate_report_bad_options_shape_rejected(base: str) -> None:
    # options 非对象
    status, data = _post_json(base, "/api/generate-report", {"sequence": "CGC", "options": "1-3"})
    assert status == 400 and data["ok"] is False
    # 配对列表不是字符串数组
    status, data = _post_json(
        base,
        "/api/generate-report",
        {"sequence": "CGC", "options": {"cyclization": "disulfide", "disulfides": "1-3"}},
    )
    assert status == 400 and data["ok"] is False
    assert "字符串数组" in data["error"]


def test_generate_report_concurrent_versions(base: str, ws: Path) -> None:
    # 复审 F-41：ThreadingHTTPServer 下并发 generate-report 不得分配重复版本号。
    # 「latest_version → analyze → save」已被 _GENERATION_LOCK 串行化，
    # 4 线程同序列应得到 v1..v4，落盘文件与 index.json 登记一一对应。
    from concurrent.futures import ThreadPoolExecutor

    from pepsynth.desktop_server import generate_report

    with ThreadPoolExecutor(max_workers=4) as ex:
        results = list(ex.map(lambda _: generate_report(ws, "KLLLFHD"), range(4)))
    slugs = {r["slug"] for r in results}
    assert len(slugs) == 1
    slug = slugs.pop()
    assert sorted(r["version"] for r in results) == [1, 2, 3, 4]
    slug_dir = ws / "reports" / slug
    assert sorted(p.name for p in slug_dir.glob("v*.json")) == ["v1.json", "v2.json", "v3.json", "v4.json"]
    index = json.loads((ws / "index.json").read_text(encoding="utf-8"))
    entry = index[slug]
    assert entry["latest"] == 4
    assert sorted(v["version"] for v in entry["versions"]) == [1, 2, 3, 4]


def test_desktop_ui_peptide_canvas_state_marks(base: str) -> None:
    # 复审 F-39 的静态回归标记：整肽生成结果状态、清空/重新开始绘图按钮
    status, _, body = _get(_auth_url(base, "/static/ui.js"))
    js = body.decode("utf-8")
    assert status == 200
    assert "setPeptideCanvas" in js
    assert "清空/重新开始绘图" in js
    assert "peptideCanvas" in js
    # Ketcher 3.21 实例无 clear()：须有空 V2000 molblock 覆盖画布的兜底
    assert "0999 V2000" in js
    status, _, body = _get(_auth_url(base, "/draw/"))
    html = body.decode("utf-8")
    assert status == 200
    assert 'id="reset-canvas-btn"' in html
    status, _, body = _get(_auth_url(base, "/static/app.css"))
    css = body.decode("utf-8")
    assert status == 200
    assert ".status.warn" in css


def test_api_options_catalog(base: str) -> None:
    status, data = _get_json(_auth_url(base, "/api/options"))
    assert status == 200 and data["ok"] is True
    assert [item["key"] for item in data["cyclization"]] == [
        "none", "head-to-tail", "sidechain", "disulfide",
        "staple", "diaryl-ether", "triazole", "thioether",
    ]
    forms = {item["key"] for item in data["protected_forms"]}
    assert "none" in forms and "fmoc-tbu" in forms and "boc-bzl" in forms
    assert len(forms) == 18
    assert len(data["protecting_groups"]) == 26
    assert len(data["chelators"]) == 5
    assert len(data["chelation_metals"]) == 13
    assert len(data["salts"]) == 12
    assert len(data["counterions"]) == 9
    assert {item["key"] for item in data["resins"]} == {"wang", "2-ctc", "rink-amide", "sieber"}
    assert len(data["labels"]) == 21
    assert {item["key"] for item in data["label_families"]} == {"PEG", "mPEG"}
    assert {item["key"] for item in data["branched_label_families"]} == {"2armPEG", "3armPEG"}
    assert {item["key"] for item in data["reactions"]} == {"triazole", "thioether"}
    aliases = {item["alias"] for item in data["non_natural"]}
    assert {"Aib", "Orn", "D-A"} <= aliases
    assert data["rules_version"] and data["depiction_version"]


def test_api_evidence_catalog(base: str) -> None:
    status, data = _get_json(_auth_url(base, "/api/evidence"))
    assert status == 200 and data["ok"] is True
    assert [section["key"] for section in data["sections"]] == [
        "sequence_risks", "mechanisms", "residue_coverage", "literature", "strategies", "dimensions",
        "coupling_reagents", "swelling_solvents", "protecting_groups", "chelation_metals",
    ]
    sections = {section["key"]: section for section in data["sections"]}
    risks = sections["sequence_risks"]["items"]
    assert len(risks) == 28
    first = risks[0]
    assert first["id"] and first["name"]
    assert first["evidence"] and first["evidence"][0]["boundary"]
    assert first["to_verify"]
    assert len(sections["mechanisms"]["items"]) == 10
    assert len(sections["residue_coverage"]["items"]) == 20
    lit_items = sections["literature"]["items"]
    assert len(lit_items) == 35
    assert sections["literature"]["sign_target"] == "literature"
    # 文献要点 content_reviewed 初始全部为 false：证据库如实展示，不伪造已核对
    assert all(item["verified"] is False for item in lit_items)
    assert all(any(f["label"] == "要点" for f in item["fields"]) for item in lit_items)
    assert len(sections["strategies"]["items"]) == 11
    assert len(sections["dimensions"]["items"]) == 11
    assert len(sections["coupling_reagents"]["items"]) == 5
    assert len(sections["swelling_solvents"]["items"]) == 2
    groups = sections["protecting_groups"]["items"]
    assert len(groups) == 26
    # 保护基/金属元数据全部未核验：证据库必须如实展示，不伪造核验状态
    assert all(item["verified"] is False for item in groups)
    assert len(sections["chelation_metals"]["items"]) == 13
    assert data["rules_version"] and data["depiction_version"]


def test_api_options_and_evidence_require_token(base: str) -> None:
    for path in ("/api/options", "/api/evidence"):
        status, data = _get_json(base + path)
        assert status == 401 and data and "token" in data["error"], path


def test_new_and_evidence_pages(base: str) -> None:
    status, headers, body = _get(_auth_url(base, "/new/"))
    html = body.decode("utf-8")
    assert status == 200 and "text/html" in headers.get("Content-Type", "")
    assert "新建分析" in html and "/app/new.js" in html and 'id="seq"' in html

    status, _, body = _get(_auth_url(base, "/evidence/"))
    html = body.decode("utf-8")
    assert status == 200 and "证据库" in html and "/app/evidence.js" in html

    status, headers, body = _get(_auth_url(base, "/app/new.js"))
    assert status == 200 and "javascript" in headers.get("Content-Type", "")
    assert b"/api/generate-report" in body and b"/api/options" in body

    status, _, body = _get(_auth_url(base, "/app/evidence.js"))
    assert status == 200 and b"/api/evidence" in body

    status, _, body = _get(_auth_url(base, "/"))
    html = body.decode("utf-8")
    assert status == 200 and 'href="/new/"' in html and 'href="/evidence/"' in html


def test_desktop_ui_gen_options_extended(base: str) -> None:
    status, _, body = _get(_auth_url(base, "/draw/"))
    html = body.decode("utf-8")
    assert status == 200
    for marker in ('id="gen-name"', 'id="gen-protected"', 'id="gen-salts"', 'id="gen-metals"', 'id="gen-opts2"'):
        assert marker in html, marker
    status, _, body = _get(_auth_url(base, "/static/ui.js"))
    js = body.decode("utf-8")
    assert status == 200
    assert "fillGenOptions" in js and "/api/options" in js
    for key in ("options.name", "options.protected", "options.salts", "options.metals"):
        assert key in js, key


def test_api_generate_report_extended_options(base: str, ws: Path) -> None:
    # depict 层互斥约束：保护形式与位点标记/金属/盐冲突、--salt 与 --metal 不能组合、
    # 树脂结合态不接受盐/金属/反离子/质子化/轴向水，因此扩展选项按化学合法的组合分别验证。
    scale = {"ph": 5.0, "target_mass_mg": 10.0, "resin_loading_mmol_g": 0.5, "excess_equiv": 3.0}
    cases = [
        ({"name": "My Peptide", "protected": "fmoc-tbu", **scale}, "my-peptide-"),
        ({"name": "Chelate", "labels": ["DOTA@N"], "metals": ["Lu@DOTA"], "axial_water": 1, **scale}, "chelate-"),
        ({"name": "Salted", "salts": ["tfa:2"], "protonations": ["K1"], **scale}, "salted-"),
        ({"name": "On Resin", "resin": "wang", "protected": "fmoc-tbu", **scale}, "on-resin-"),
    ]
    for options, slug_prefix in cases:
        status, data = _post_json(base, "/api/generate-report", {"sequence": "KLLLFHD", "options": options})
        assert status == 200 and data["ok"] is True, options
        assert data["slug"].startswith(slug_prefix), (options, data["slug"])
        assert data["structure_status"] == "已渲染", (options, data["structure_reason"])
        assert (ws / "reports" / data["slug"] / "v1.json").is_file(), options


def test_api_generate_report_chemically_exclusive_options_are_unrendered(base: str) -> None:
    # 化学互斥组合由 depict 层判定为「未渲染 + 原因」，不是 400
    status, data = _post_json(
        base,
        "/api/generate-report",
        {
            "sequence": "KLLLFHD",
            "options": {
                "protected": "fmoc-tbu",
                "labels": ["DOTA@N"],
                "metals": ["Lu@DOTA"],
                "salts": ["tfa:2"],
                "resin": "wang",
            },
        },
    )
    assert status == 200 and data["ok"] is True
    assert data["structure_status"] == "未渲染"
    assert "冲突" in data["structure_reason"]


def test_api_generate_report_option_type_errors(base: str) -> None:
    cases = [
        ({"ph": "5"}, "ph"),
        ({"ph": 20}, "ph"),
        ({"axial_water": "1"}, "axial_water"),
        ({"axial_water": 1.5}, "axial_water"),
        ({"target_mass_mg": 0}, "target_mass_mg"),
        ({"protected": 3}, "protected"),
        ({"salts": "tfa:2"}, "字符串数组"),
        ({"name": 5}, "name"),
        ({"name": "x" * 65}, "name"),
    ]
    for options, needle in cases:
        status, data = _post_json(base, "/api/generate-report", {"sequence": "KLLLFHD", "options": options})
        assert status == 400 and data["ok"] is False, options
        assert needle in data["error"], (options, data["error"])


def test_api_generate_report_unknown_chemistry_is_unrendered(base: str) -> None:
    # 化学合法性由 depict 层判定：未知保护形式/盐不 400，而是「未渲染 + 原因」
    status, data = _post_json(
        base,
        "/api/generate-report",
        {"sequence": "KLLLFHD", "options": {"protected": "nope", "salts": ["nope:2"]}},
    )
    assert status == 200 and data["ok"] is True
    assert data["structure_status"] == "未渲染"
    assert "nope" in data["structure_reason"]
    assert data["structure_svg"] == "" and data["structure_molblock"] == ""


def test_api_annotate_appends_manual_entry(base: str, ws: Path) -> None:
    before = (ws / "manual.yaml").read_text(encoding="utf-8")
    status, data = _post_json(
        base,
        "/api/annotate",
        {
            "target": "protecting_group",
            "key": "Mtt",
            "field": "verified",
            "value": "TFA 1%/DCM 可脱除，与 Fmoc 正交",
            "author": "Ian",
            "note": "DOI:10.1021/acs.joc.9b00000",
        },
    )
    assert status == 200 and data["ok"] is True
    entry = data["entry"]
    assert entry["target"] == "protecting_group" and entry["key"] == "Mtt"
    assert entry["field"] == "verified" and entry["author"] == "Ian"
    assert entry["note"].startswith("DOI:") and entry["date"] and entry["sequence"] == "*"
    text = (ws / "manual.yaml").read_text(encoding="utf-8")
    assert text.startswith(before.rstrip())  # 只追加，不改既有内容
    assert "Mtt" in text and "TFA 1%/DCM 可脱除" in text

    status, catalog = _get_json(_auth_url(base, "/api/evidence"))
    assert status == 200
    sections = {section["key"]: section for section in catalog["sections"]}
    item = next(i for i in sections["protecting_groups"]["items"] if i["id"] == "Mtt")
    assert [m["author"] for m in item["manual"]] == ["Ian"]
    assert item["verified"] is False  # 签署只作用于报告，不改规则库核验状态
    assert sections["protecting_groups"]["sign_target"] == "protecting_group"
    assert sections["chelation_metals"]["sign_target"] == "chelation_metal"
    # 无签署目标的分节不显示签署入口
    assert sections["strategies"]["sign_target"] == ""
    assert all(i["manual"] == [] for i in sections["strategies"]["items"])


def test_api_annotate_literature_signing(base: str, ws: Path) -> None:
    before = (ws / "manual.yaml").read_text(encoding="utf-8")
    status, data = _post_json(
        base,
        "/api/annotate",
        {
            "target": "literature",
            "key": "LIT-ASP-02",
            "field": "content_reviewed",
            "value": "要点/条件与原文 6.1.2 一致",
            "author": "Ian",
            "note": "SRC p.129",
        },
    )
    assert status == 200 and data["ok"] is True
    entry = data["entry"]
    assert entry["target"] == "literature" and entry["key"] == "LIT-ASP-02"
    assert entry["field"] == "content_reviewed" and entry["author"] == "Ian"
    assert entry["note"] == "SRC p.129" and entry["date"] and entry["sequence"] == "*"
    text = (ws / "manual.yaml").read_text(encoding="utf-8")
    assert text.startswith(before.rstrip())  # 只追加
    assert "LIT-ASP-02" in text and "content_reviewed" in text

    status, catalog = _get_json(_auth_url(base, "/api/evidence"))
    assert status == 200
    sections = {section["key"]: section for section in catalog["sections"]}
    item = next(i for i in sections["literature"]["items"] if i["id"] == "LIT-ASP-02")
    assert [m["author"] for m in item["manual"]] == ["Ian"]
    assert item["verified"] is False  # 签署只作用于报告，不改写 literature.yaml


def test_api_annotate_rejects_invalid_payloads(base: str, ws: Path) -> None:
    before = (ws / "manual.yaml").read_text(encoding="utf-8")
    cases = [
        ({"target": "protecting_group", "key": "Mtt", "field": "verified", "value": "x"}, "--author"),
        (
            {"target": "protecting_group", "key": "Mtt", "field": "verified", "value": "x", "author": "Ian"},
            "--note",
        ),
        (
            {
                "target": "chelation_metal", "key": "Ga", "field": "note",
                "value": "x", "author": "Ian", "note": "n",
            },
            "verified",
        ),
        ({"target": "bogus", "key": "Mtt", "field": "verified", "value": "x"}, "target"),
        # literature 文献要点人工核对签署：field 固定 content_reviewed，author/note 必填
        (
            {"target": "literature", "key": "LIT-ASP-01", "field": "verified", "value": "x", "author": "Ian", "note": "n"},
            "content_reviewed",
        ),
        ({"target": "literature", "key": "LIT-ASP-01", "field": "content_reviewed", "value": "x", "note": "n"}, "--author"),
        (
            {"target": "literature", "key": "LIT-ASP-01", "field": "content_reviewed", "value": "x", "author": "Ian"},
            "--note",
        ),
        ({"target": "risk", "key": "RSK-SID-01", "field": "f", "value": "  "}, "不能为空"),
        ({"target": "risk", "key": "RSK-SID-01", "field": "f", "value": 5}, "必须是字符串"),
        ({"target": "risk", "key": "RSK-SID-01", "field": "f", "value": "x" * 2001}, "超过"),
    ]
    for payload, needle in cases:
        status, data = _post_json(base, "/api/annotate", payload)
        assert status == 400 and data["ok"] is False, payload
        assert needle in data["error"], (payload, data["error"])
    assert (ws / "manual.yaml").read_text(encoding="utf-8") == before


def test_api_annotate_requires_token(base: str, ws: Path) -> None:
    before = (ws / "manual.yaml").read_text(encoding="utf-8")
    conn = http.client.HTTPConnection("127.0.0.1", int(base.rsplit(":", 1)[1]), timeout=15)
    conn.request(
        "POST",
        "/api/annotate",
        body=json.dumps(
            {"target": "risk", "key": "RSK-SID-01", "field": "f", "value": "x"}
        ).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    resp = conn.getresponse()
    resp.read()
    conn.close()
    assert resp.status == 401
    assert (ws / "manual.yaml").read_text(encoding="utf-8") == before


def test_evidence_page_offers_signing(base: str) -> None:
    status, _, body = _get(_auth_url(base, "/app/evidence.js"))
    js = body.decode("utf-8")
    assert status == 200
    assert "/api/annotate" in js and "人工签署" in js
    assert "sign_target" in js
    assert "content_reviewed" in js and "literature" in js

    status, _, body = _get(_auth_url(base, "/evidence/"))
    html = body.decode("utf-8")
    assert status == 200 and "人工签署" in html
    assert "人工签署仍走命令行" not in html


def test_desktop_draw_labels_field_works_with_metals(base: str) -> None:
    status, _, body = _get(_auth_url(base, "/draw/"))
    html = body.decode("utf-8")
    assert status == 200
    assert 'id="gen-labels"' in html and 'id="gen-labels" hidden' not in html
    assert 'list="gen-dl-labels"' in html and 'id="gen-dl-labels"' in html

    status, _, body = _get(_auth_url(base, "/static/ui.js"))
    js = body.decode("utf-8")
    assert status == 200
    assert "options.labels" in js and "gen-dl-labels" in js
    assert "gen-labels').hidden" not in js  # 标记字段不再随环化方式隐藏

    # 绘图页只有金属没有标记 → 未渲染（复审 U-04 的原始现象）
    status, data = _post_json(
        base,
        "/api/generate-report",
        {"sequence": "KLLLFHD", "options": {"cyclization": "none", "metals": ["Lu@DOTA"]}},
    )
    assert status == 200 and data["structure_status"] == "未渲染"
    assert "螯合剂标记" in data["structure_reason"]

    # 标记 + 金属（环化方式为默认 none）→ 可渲染
    status, data = _post_json(
        base,
        "/api/generate-report",
        {
            "sequence": "KLLLFHD",
            "options": {"cyclization": "none", "labels": ["DOTA@N"], "metals": ["Lu@DOTA"]},
        },
    )
    assert status == 200 and data["structure_status"] == "已渲染", data["structure_reason"]
    assert "<svg" in data["structure_svg"]

