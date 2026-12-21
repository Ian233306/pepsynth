"""桌面版阶段一测试：工作区初始化、token 鉴权、只读报告 API、静态路由。

不依赖真实 GUI：pywebview 不导入（desktop.run 的窗口路径仅做 CLI --help 级验证），
服务器用 create_server + 随机端口 + urllib/http.client 实测（与 test_ketcher 同模式）。
"""

from __future__ import annotations

import http.client
import json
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
    assert "mechanisms@2026-12-17.10" in data["rules_version"]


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
