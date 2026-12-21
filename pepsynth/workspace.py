"""工作区：桌面版可写数据的唯一根目录（与 CLI ``--out`` 等价）。

布局与 ReportStore/BlockStore 约定一致::

    <workspace>/reports/<slug>/vN.json | vN.md | assets/vN/*
    <workspace>/blocks/<slug>/vN.json | vN.md
    <workspace>/manual.yaml
    <workspace>/index.json

规则 YAML 始终从安装包只读读取（pepsynth/rules/），不复制进工作区；
工作区只初始化空结构与 manual 模板，不伪造任何报告。
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

from .store import INDEX_FILENAME, MANUAL_FILENAME, init_manual

SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
ASSET_SUFFIXES = (".svg", ".png", ".jpg", ".jpeg")


class WorkspaceError(ValueError):
    """工作区路径、slug、版本或报告索引不合法（不猜测、不越界）。"""


def default_root() -> Path:
    """默认工作区：Windows 为 %USERPROFILE%\\Documents\\pepsynth-workspace。"""
    if os.name == "nt":
        profile = os.environ.get("USERPROFILE", "").strip()
        if profile:
            return Path(profile) / "Documents" / "pepsynth-workspace"
    return Path.home() / "Documents" / "pepsynth-workspace"


def ensure_workspace(root: Path) -> Path:
    """确保工作区存在：只创建目录结构与 manual 模板，不生成报告。"""
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    (root / "reports").mkdir(exist_ok=True)
    (root / "blocks").mkdir(exist_ok=True)
    init_manual(root / MANUAL_FILENAME)
    return root


def read_index(root: Path) -> dict:
    path = Path(root) / INDEX_FILENAME
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        raise WorkspaceError(f"index.json 读取失败（{path}）：{exc}") from exc
    return data if isinstance(data, dict) else {}


def list_reports(root: Path) -> list[dict]:
    """只读汇总 index.json；文件缺失时读取接口会报错，这里只透传索引内容。"""
    index = read_index(root)
    reports: list[dict] = []
    for slug, entry in index.items():
        if not isinstance(entry, dict):
            continue
        raw_versions = [v for v in (entry.get("versions") or []) if isinstance(v, dict)]
        raw_versions.sort(key=lambda v: int(v.get("version", 0)))
        reports.append(
            {
                "slug": str(slug),
                "sequence": str(entry.get("sequence", "")),
                "latest": int(entry.get("latest", raw_versions[-1]["version"]) if raw_versions else 0),
                "versions": [
                    {
                        "version": int(v.get("version", 0)),
                        "rules_version": str(v.get("rules_version", "")),
                        "generated_at": str(v.get("generated_at", "")),
                        "json": str(v.get("json", "")),
                        "md": str(v.get("md", "")),
                        "counts": v.get("counts") if isinstance(v.get("counts"), dict) else {},
                    }
                    for v in raw_versions
                ],
            }
        )
    reports.sort(key=lambda r: r["slug"])
    return reports


def _resolve_inside(base: Path, rel: str) -> Path:
    candidate = (base / rel).resolve()
    base = base.resolve()
    if base != candidate and base not in candidate.parents:
        raise WorkspaceError(f"路径越界：{rel!r}")
    return candidate


def check_slug(slug: str) -> str:
    if not SLUG_RE.match(slug or ""):
        raise WorkspaceError(f"slug 不合法：{slug!r}（只允许小写字母、数字与连字符）")
    return slug


def resolve_version_file(root: Path, slug: str, version: int, fmt: str = "json") -> Path:
    """按 index.json 把 (slug, version, json|md) 解析为工作区内已存在的文件。"""
    check_slug(slug)
    if not isinstance(version, int) or isinstance(version, bool) or version <= 0:
        raise WorkspaceError(f"版本号不合法：{version!r}（只允许正整数）")
    if fmt not in ("json", "md"):
        raise WorkspaceError(f"格式不支持：{fmt!r}（仅 json/md）")
    index = read_index(root)
    entry = index.get(slug)
    if not isinstance(entry, dict):
        raise WorkspaceError(f"工作区中没有报告 {slug!r}")
    key = "md" if fmt == "md" else "json"
    for v in entry.get("versions") or []:
        if not isinstance(v, dict) or int(v.get("version", 0)) != version:
            continue
        rel = str(v.get(key, "")).strip()
        if not rel:
            raise WorkspaceError(f"{slug} v{version} 缺少 {fmt} 记录")
        path = _resolve_inside(Path(root), rel)
        if not path.is_file():
            raise WorkspaceError(f"文件不存在：{rel}")
        return path
    raise WorkspaceError(f"{slug} 没有版本 v{version}")


def resolve_asset(root: Path, slug: str, version: int, rel: str) -> Path:
    """解析 reports/<slug>/ 下某版本的资产。

    新版（v11+）rel 必须落在 assets/v{version}/ 下；旧版报告（v5~v10）的图片为
    共享格式 assets/<file>（无版本子目录），以 len(parts)==2 兼容放行（只读）。
    """
    check_slug(slug)
    if not isinstance(version, int) or isinstance(version, bool) or version <= 0:
        raise WorkspaceError(f"版本号不合法：{version!r}（只允许正整数）")
    rel = (rel or "").strip().replace("\\", "/")
    if not rel or rel.startswith("/") or ".." in rel.split("/") or not Path(rel).suffix:
        raise WorkspaceError(f"资产路径不合法：{rel!r}")
    if Path(rel).suffix.lower() not in ASSET_SUFFIXES:
        raise WorkspaceError(f"资产类型不允许：{rel!r}（仅 {'/'.join(ASSET_SUFFIXES)}）")
    parts = rel.split("/")
    report_dir = Path(root) / "reports" / slug
    if len(parts) == 2 and parts[0] == "assets":
        path = _resolve_inside(report_dir, rel)
        if not path.is_file():
            raise WorkspaceError(f"资产不存在：{rel}")
        return path
    if len(parts) < 3 or parts[0] != "assets" or parts[1] != f"v{version}":
        raise WorkspaceError(
            f"资产路径与请求版本不匹配：{rel!r}（版本 v{version} 的资产必须位于 assets/v{version}/ 下）"
        )
    path = _resolve_inside(report_dir, rel)
    if not path.is_file():
        raise WorkspaceError(f"资产不存在：{rel}")
    return path
