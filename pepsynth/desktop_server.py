"""桌面版本地服务器：只读报告 API + Ketcher 绘图入口，带 token 鉴权。

安全边界（阶段一）：
- 仅监听 127.0.0.1，不开放 0.0.0.0；Host 头非 127.0.0.1/localhost 一律 403；
- 所有页面与 /api/* 校验 token：X-Pepsynth-Token 请求头、Cookie ``pepsynth_token=``、
  或首次 ``?token=`` 查询参数（命中后以 HttpOnly + SameSite=Strict Cookie 建立会话）；
- 只允许 GET/POST；请求体上限 2 MB（MAX_BODY）；
- 报告默认只读：只提供 index.json 中登记的 json/md 与报告资产；写接口只有两个：
  POST /api/generate-report（按当前序列跑完整分析管线，追加新版本报告，不覆盖已有版本）
  与 POST /api/annotate（人工签署：只向工作区 manual.yaml 追加一条，与 CLI annotate 同一
  校验与审计格式，不改规则库、不改写既有报告）；/api/open-workspace 仅调用 os.startfile
  打开工作区目录；
- 只读辅助接口：/api/options（新建分析表单选项清单）、/api/evidence（证据库条目清单，
  附带 manual.yaml 已有签署记录），页面 /new/（新建分析）与 /evidence/（证据库浏览与签署）。
"""

from __future__ import annotations

import json
import math
import os
import re
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

import yaml

from . import __version__
from .depict import depiction_template_version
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
from .residues import NON_NATURAL
from .rules.loader import load as _load_rules
from .rules.loader import rules_version as _rules_version
from .store import (
    ReportStore,
    append_manual_entry,
    build_manual_entry,
    load_manual,
    slugify,
)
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
    "new.html": (APP_DIR / "new.html", "text/html; charset=utf-8"),
    "new.js": (APP_DIR / "new.js", "text/javascript; charset=utf-8"),
    "evidence.html": (APP_DIR / "evidence.html", "text/html; charset=utf-8"),
    "evidence.js": (APP_DIR / "evidence.js", "text/javascript; charset=utf-8"),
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
_CYCLIZATION_LABELS = {
    "none": "无（线性）",
    "head-to-tail": "首尾酰胺环（头尾成环）",
    "sidechain": "侧链内酰胺",
    "disulfide": "二硫键",
    "staple": "烃基订书肽",
    "diaryl-ether": "二芳基醚",
    "triazole": "三唑环化",
    "thioether": "硫醚环化",
}
_PAIR_KEYS = ("disulfides", "lactams", "staples", "diaryl_ethers", "triazoles", "thioethers")
_LIST_OPTION_KEYS = (
    *_PAIR_KEYS,
    "labels", "protections", "metals", "salts", "counterions", "protonations",
)
_TEXT_OPTION_KEYS = ("protected", "resin")
_POSITIVE_NUMBER_KEYS = ("target_mass_mg", "resin_loading_mmol_g", "excess_equiv")
_MAX_OPTION_TEXT = 64
_MAX_OPTION_ITEMS = 24

# 人工签署（复审 U-01）：与 CLI annotate 同一校验与审计格式，只向 manual.yaml 追加。
_SIGN_FIELDS = ("target", "key", "field", "value", "author", "date", "note", "sequence")
_SIGN_TEXT_LIMIT = {"value": 2000, "note": 2000, "sequence": 500}
_MAX_SIGN_SHORT = 64

# 生成管线串行化（复审 F-41）：ThreadingHTTPServer 下并发同 slug 请求会让
# 「latest_version → analyze → save」交叉读写，分配出重复版本号并互相覆盖文件。
_GENERATION_LOCK = threading.Lock()
# manual.yaml 追加是「读 → 追加写」，并发签署会互相覆盖，必须串行。
_MANUAL_LOCK = threading.Lock()


def _option_text(options: dict[str, Any], key: str) -> str:
    value = options.get(key)
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValueError(f"{key} 必须是字符串")
    text = value.strip()
    if len(text) > _MAX_OPTION_TEXT:
        raise ValueError(f"{key} 超过 {_MAX_OPTION_TEXT} 字符")
    return text


def _option_number(
    options: dict[str, Any],
    key: str,
    *,
    positive: bool = False,
    low: float | None = None,
    high: float | None = None,
) -> float | None:
    value = options.get(key)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{key} 必须是数字")
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"{key} 必须是有限数值")
    if positive and number <= 0:
        raise ValueError(f"{key} 必须大于 0")
    if low is not None and number < low:
        raise ValueError(f"{key} 不得小于 {low:g}")
    if high is not None and number > high:
        raise ValueError(f"{key} 不得大于 {high:g}")
    return number


def _generation_context_kwargs(options: dict[str, Any]) -> dict[str, Any]:
    """把生成请求的结构/工艺选项映射成 AnalysisContext 参数；非法输入抛 ValueError（端点转 400）。

    配对/标记/保护基/金属/盐等字符串的化学合法性由 depict 层校验，坏输入最终以
    「未渲染 + 原因」出现在报告里，与 CLI 行为一致；这里只挡住类型/数量/长度/取值域
    明显不合法的请求。
    """
    cyc = options.get("cyclization", "none")
    if cyc not in _CYCLIZATION_CHOICES:
        raise ValueError(f"未知环化方式：{cyc}（可选：{', '.join(_CYCLIZATION_CHOICES)}）")
    kwargs: dict[str, Any] = {"cyclization": cyc}
    for key in _LIST_OPTION_KEYS:
        vals = options.get(key)
        if not vals:
            continue
        if not isinstance(vals, list) or not all(isinstance(v, str) for v in vals):
            raise ValueError(f"{key} 必须是字符串数组")
        if len(vals) > _MAX_OPTION_ITEMS:
            raise ValueError(f"{key} 条目过多（上限 {_MAX_OPTION_ITEMS}）")
        for v in vals:
            if not v.strip() or len(v) > _MAX_OPTION_TEXT:
                raise ValueError(f"{key} 含空条目或条目超过 {_MAX_OPTION_TEXT} 字符")
        kwargs[key] = vals
    for key in _TEXT_OPTION_KEYS:
        text = _option_text(options, key)
        if text:
            kwargs[key] = text
    axial_water = options.get("axial_water")
    if axial_water is not None:
        if isinstance(axial_water, bool) or not isinstance(axial_water, int):
            raise ValueError("axial_water 必须是整数")
        kwargs["axial_water"] = axial_water
    ph = _option_number(options, "ph", low=0.0, high=14.0)
    if ph is not None:
        kwargs["ph"] = ph
    for key in _POSITIVE_NUMBER_KEYS:
        number = _option_number(options, key, positive=True)
        if number is not None:
            kwargs[key] = number
    return kwargs


def sign_evidence(workspace: Path, payload: dict[str, Any]) -> dict[str, Any]:
    """人工签署一条证据条目：只向工作区 manual.yaml 追加，与 CLI annotate 同一校验与审计格式。

    不改规则库、不改写既有报告；签署在下次 analyze 时合入报告并保留痕迹。
    校验失败抛 ValueError（端点转 400）。
    """
    values: dict[str, str] = {}
    for name in _SIGN_FIELDS:
        value = payload.get(name, "")
        if value is None:
            value = ""
        if not isinstance(value, str):
            raise ValueError(f"{name} 必须是字符串")
        text = value.strip()
        limit = _SIGN_TEXT_LIMIT.get(name, _MAX_SIGN_SHORT)
        if len(text) > limit:
            raise ValueError(f"{name} 超过 {limit} 字符")
        values[name] = text
    entry = build_manual_entry(**values)
    path = ReportStore(workspace).manual_path
    with _MANUAL_LOCK:
        append_manual_entry(path, entry)
    return {"ok": True, "manual_path": str(path), "entry": entry}


def generate_report(workspace: Path, sequence: str, options: dict[str, Any] | None = None) -> dict[str, Any]:
    """按当前序列跑完整分析管线并落盘新版本报告（与 CLI analyze 同流程）。

    options 为可选结构/工艺选项（环化方式与配对、标记、保护形式与保护基覆盖、金属螯合、
    盐、反离子、质子化、轴向水、树脂、pH、规模三输入）加报告名 name；映射成 AnalysisContext
    后与 CLI 传参等价；化学合法性校验在 depict 层，失败以「未渲染 + 原因」返回。

    返回页面展示用的摘要；结构式未渲染时 svg 为空、reason 照常返回。
    """
    parsed = parse_sequence(sequence)
    store = ReportStore(workspace)
    opts = options or {}
    slug = slugify(sequence, _option_text(opts, "name"))
    manual = load_manual(store.manual_path, [sequence, parsed.stripped])
    with _GENERATION_LOCK:
        report = analyze(
            sequence,
            AnalysisContext(**_generation_context_kwargs(opts)),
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


def _as_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, (list, tuple)):
        return "；".join(part for part in (_as_text(v) for v in value) if part)
    if isinstance(value, dict):
        return "；".join(f"{k}：{_as_text(v)}" for k, v in value.items() if _as_text(v))
    return str(value)


def _as_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value.strip()] if value.strip() else []
    if isinstance(value, (list, tuple)):
        return [text for text in (_as_text(v) for v in value) if text]
    text = _as_text(value)
    return [text] if text else []


def _as_bool(value: Any) -> bool | None:
    return None if value is None else bool(value)


def _fields(pairs: list[tuple[str, Any]]) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    for label, value in pairs:
        text = _as_text(value)
        if text:
            out.append({"label": label, "value": text})
    return out


def _evidence_entries(raw: Any) -> list[dict[str, str]]:
    entries: list[dict[str, str]] = []
    for entry in raw or ():
        if isinstance(entry, dict):
            entries.append({
                "type": _as_text(entry.get("type")),
                "ref": _as_text(entry.get("ref")),
                "boundary": _as_text(entry.get("boundary")),
                "confidence": _as_text(entry.get("confidence")),
            })
        else:
            entries.append({"type": "", "ref": _as_text(entry), "boundary": "", "confidence": ""})
    return entries


def _evidence_item(
    ident: str,
    name: str,
    fields: list[tuple[str, Any]],
    *,
    evidence: Any = (),
    references: Any = (),
    verified: Any = None,
    verified_by: Any = "",
    verified_on: Any = "",
    to_verify: Any = (),
    note: Any = "",
) -> dict[str, Any]:
    return {
        "id": ident,
        "name": name,
        "fields": _fields(fields),
        "evidence": _evidence_entries(evidence),
        "references": _as_list(references),
        "verified": _as_bool(verified),
        "verified_by": _as_text(verified_by),
        "verified_on": _as_text(verified_on),
        "to_verify": _as_list(to_verify),
        "note": _as_text(note),
        "manual": [],
    }


_MANUAL_FIELDS = ("sequence", "target", "key", "field", "value", "author", "date", "note")
_SIGN_TARGETS_BY_SECTION = {
    "sequence_risks": "risk",
    "mechanisms": "mechanism",
    "dimensions": "dimension",
    "protecting_groups": "protecting_group",
    "chelation_metals": "chelation_metal",
    "literature": "literature",
}


def _manual_index(path: Path | None) -> dict[tuple[str, str], list[dict[str, str]]]:
    """读 manual.yaml 人工签署条目，按 (target, key 小写) 建索引；只读、坏 YAML 视为无条目。"""
    index: dict[tuple[str, str], list[dict[str, str]]] = {}
    if path is None or not Path(path).is_file():
        return index
    try:
        data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return index
    for raw in data.get("entries") or []:
        if not isinstance(raw, dict):
            continue
        entry = {name: _as_text(raw.get(name)) for name in _MANUAL_FIELDS}
        if not entry["value"] or not entry["target"] or not entry["key"]:
            continue
        index.setdefault((entry["target"], entry["key"].lower()), []).append(entry)
    return index


def option_catalog() -> dict[str, Any]:
    """新建分析表单的选项清单（只读，全部取自规则库，不含推测值）。"""
    tpl = _load_rules("depiction")
    return {
        "ok": True,
        "rules_version": _rules_version(),
        "depiction_version": depiction_template_version(),
        "cyclization": [
            {"key": key, "label": _CYCLIZATION_LABELS[key]} for key in _CYCLIZATION_CHOICES
        ],
        "protected_forms": [
            {"key": "none", "name": "无（不画保护基）", "description": "按裸肽绘制，不加 N 端与侧链保护基"},
            *[
                {
                    "key": key,
                    "name": _as_text(entry.get("name")) or key,
                    "description": _as_text(entry.get("description")),
                }
                for key, entry in tpl.get("protected_forms", {}).items()
            ],
        ],
        "protecting_groups": [
            {
                "key": key,
                "name": _as_text(entry.get("name")) or key,
                "formula": _as_text(entry.get("formula")),
                "removal_conditions": _as_text(entry.get("removal_conditions")),
            }
            for key, entry in tpl.get("protecting_groups", {}).items()
        ],
        "labels": [
            {"key": key, "note": _as_text(tpl.get("label_notes", {}).get(key))}
            for key in tpl.get("labels", {})
        ],
        "label_families": [
            {
                "key": key,
                "name": _as_text(entry.get("name")) or key,
                "description": _as_text(entry.get("description")),
                "n_min": entry.get("n_min"),
                "n_max": entry.get("n_max"),
            }
            for key, entry in tpl.get("label_families", {}).items()
        ],
        "branched_label_families": [
            {
                "key": key,
                "name": _as_text(entry.get("name")) or key,
                "description": _as_text(entry.get("description")),
                "arms": entry.get("arms"),
                "n_min": entry.get("n_min"),
                "n_max": entry.get("n_max"),
            }
            for key, entry in tpl.get("branched_label_families", {}).items()
        ],
        "chelators": [
            {"key": key, "donors_text": _as_text(entry.get("donors_text"))}
            for key, entry in tpl.get("chelators", {}).items()
        ],
        "chelation_metals": [
            {"key": key, "charge": entry.get("charge")}
            for key, entry in tpl.get("chelation_metals", {}).items()
        ],
        "salts": [
            {
                "key": key,
                "name": _as_text(entry.get("name")) or key,
                "formula": _as_text(entry.get("formula")),
            }
            for key, entry in tpl.get("salts", {}).items()
        ],
        "counterions": [
            {
                "key": key,
                "name": _as_text(entry.get("name")) or key,
                "charge": entry.get("charge"),
            }
            for key, entry in tpl.get("counterions", {}).items()
        ],
        "resins": [
            {
                "key": key,
                "name": _as_text(entry.get("name")) or key,
                "description": _as_text(entry.get("description")),
                "cleavage": _as_text(entry.get("cleavage")),
            }
            for key, entry in tpl.get("resins", {}).items()
        ],
        "reactions": [
            {
                "key": key,
                "name": _as_text(entry.get("name")) or key,
                "partners": _as_list(entry.get("partners")),
            }
            for key, entry in tpl.get("reactions", {}).items()
        ],
        "non_natural": [
            {"alias": entry.alias, "base_aa": entry.base_aa, "category": entry.category}
            for entry in NON_NATURAL.values()
        ],
    }


def evidence_catalog(manual_path: Path | None = None) -> dict[str, Any]:
    """证据库只读清单：各规则库条目连同证据、文献、核验状态与待验证项。

    ``manual_path`` 给定时按 (target, key) 附带 manual.yaml 的人工签署记录；
    规则库自身的 verified 状态不因签署而改写（签署只作用于报告，不改 depiction.yaml）。
    """
    risks = _load_rules("sequence_risks")
    mechs = _load_rules("mechanisms")
    strats = _load_rules("strategies")
    dims = _load_rules("dimensions")
    solv = _load_rules("coupling_solvency")
    tpl = _load_rules("depiction")
    lit = _load_rules("literature")

    sections = [
        {
            "key": "sequence_risks",
            "title": "序列风险规则",
            "version": _as_text(risks.get("version")),
            "items": [
                _evidence_item(
                    _as_text(rule.get("id")),
                    _as_text(rule.get("name")),
                    [
                        ("等级", rule.get("level")),
                        ("类别", rule.get("category")),
                        ("说明", rule.get("description")),
                        ("检测", rule.get("detector")),
                        ("对策", rule.get("countermeasures")),
                    ],
                    evidence=rule.get("evidence"),
                    to_verify=rule.get("to_verify"),
                )
                for rule in risks.get("rules", [])
            ],
        },
        {
            "key": "mechanisms",
            "title": "机理库",
            "version": _as_text(mechs.get("version")),
            "items": [
                _evidence_item(
                    _as_text(mech.get("key")),
                    _as_text(mech.get("name")),
                    [
                        ("通路", mech.get("pathway")),
                        ("触发", mech.get("triggers")),
                        ("抑制", mech.get("suppression")),
                        ("说明", mech.get("description")),
                    ],
                    references=mech.get("references"),
                    verified=mech.get("references_verified"),
                    note=mech.get("verification_note"),
                )
                for mech in mechs.get("mechanisms", [])
            ],
        },
        {
            "key": "residue_coverage",
            "title": "残基特征机理覆盖",
            "version": _as_text(mechs.get("version")),
            "items": [
                _evidence_item(
                    _as_text(c.get("residue")),
                    _as_text(c.get("name")),
                    [
                        ("特征机理", c.get("characteristic")),
                        ("说明", c.get("note")),
                    ],
                )
                for c in mechs.get("residue_mechanism_coverage", [])
            ],
        },
        {
            "key": "literature",
            "title": "文献要点库",
            "version": _as_text(lit.get("version")),
            "items": [
                _evidence_item(
                    _as_text(entry.get("id")),
                    _as_text(entry.get("citation")),
                    [
                        ("DOI", entry.get("doi")),
                        ("PMID", entry.get("pmid")),
                        ("类型", entry.get("kind")),
                        ("要点", [p.get("text") for p in (entry.get("points") or [])]),
                        ("条件", [p.get("conditions") for p in (entry.get("points") or [])]),
                        ("范围", [p.get("scope") for p in (entry.get("points") or [])]),
                        ("关联机理", (entry.get("applies_to") or {}).get("mechanisms")),
                        ("关联风险", (entry.get("applies_to") or {}).get("risks")),
                        ("残基", (entry.get("applies_to") or {}).get("residues")),
                        (
                            "原文锚点",
                            [
                                "Yang 2016 §" + "、".join(anchor.get("sections") or [])
                                + (
                                    f"（PDF p.{anchor['pdf_pages'][0]}–{anchor['pdf_pages'][-1]}）"
                                    if anchor.get("pdf_pages")
                                    else ""
                                )
                                for anchor in (entry.get("anchors") or [])
                            ],
                        ),
                    ],
                    verified=(entry.get("status") or {}).get("content_reviewed"),
                    verified_by=(entry.get("status") or {}).get("content_reviewed_by"),
                    verified_on=(entry.get("status") or {}).get("content_reviewed_on"),
                    note=(entry.get("status") or {}).get("draft_source"),
                )
                for entry in lit.get("entries", [])
            ],
        },
        {
            "key": "strategies",
            "title": "合成策略模板",
            "version": _as_text(strats.get("version")),
            "items": [
                _evidence_item(
                    _as_text(entry.get("id")),
                    _as_text(entry.get("name")),
                    [
                        ("方法", entry.get("method")),
                        ("适用", entry.get("applies_when")),
                        ("保护", entry.get("protection")),
                        ("树脂/连接子", entry.get("resin_linker")),
                        ("树脂家族", entry.get("resin_family")),
                        ("偶联", entry.get("coupling_plan")),
                        ("分段", entry.get("fragmentation")),
                        ("理由", entry.get("rationale")),
                        ("注意", entry.get("caveats")),
                    ],
                    evidence=entry.get("evidence"),
                    to_verify=entry.get("to_verify"),
                )
                for entry in [*strats.get("strategies", []), *strats.get("fallbacks", [])]
            ],
        },
        {
            "key": "dimensions",
            "title": "评估维度",
            "version": _as_text(dims.get("version")),
            "items": [
                _evidence_item(
                    _as_text(dim.get("key")),
                    _as_text(dim.get("name")),
                    [("说明", dim.get("description")), ("人工项", dim.get("manual_items"))],
                    evidence=dim.get("evidence"),
                    to_verify=dim.get("to_verify"),
                )
                for dim in dims.get("dimensions", [])
            ],
        },
        {
            "key": "coupling_reagents",
            "title": "缩合试剂建议",
            "version": _as_text(solv.get("version")),
            "items": [
                _evidence_item(
                    _as_text(entry.get("key")),
                    _as_text(entry.get("name")),
                    [
                        ("场景", entry.get("scenario")),
                        ("命中条件", entry.get("matched_by")),
                        ("首选", entry.get("first_choice")),
                        ("替代", entry.get("alternatives")),
                        ("理由", entry.get("rationale")),
                    ],
                    references=entry.get("literature"),
                    verified=entry.get("verified"),
                    to_verify=entry.get("to_verify"),
                )
                for entry in solv.get("coupling_reagents", [])
            ],
        },
        {
            "key": "swelling_solvents",
            "title": "树脂溶胀与溶剂体系",
            "version": _as_text(solv.get("version")),
            "items": [
                _evidence_item(
                    _as_text(entry.get("key")),
                    _as_text(entry.get("name")),
                    [
                        ("树脂家族", entry.get("resin_family")),
                        ("适用树脂", entry.get("resins")),
                        ("溶胀", entry.get("swelling")),
                        ("偶联溶剂", entry.get("coupling_solvent")),
                        ("备注", entry.get("notes")),
                    ],
                    references=entry.get("literature"),
                    verified=entry.get("verified"),
                    to_verify=entry.get("to_verify"),
                )
                for entry in solv.get("swelling_solvents", [])
            ],
        },
        {
            "key": "protecting_groups",
            "title": "保护基（结构模板）",
            "version": depiction_template_version(),
            "items": [
                _evidence_item(
                    key,
                    _as_text(entry.get("name")) or key,
                    [
                        ("分子式", entry.get("formula")),
                        ("来源", entry.get("source")),
                        ("脱除条件", entry.get("removal_conditions")),
                        ("正交性", entry.get("orthogonality")),
                        ("备注", entry.get("note")),
                    ],
                    references=entry.get("sources"),
                    verified=entry.get("verified"),
                    verified_by=entry.get("verified_by"),
                    verified_on=entry.get("verified_on"),
                )
                for key, entry in tpl.get("protecting_groups", {}).items()
            ],
        },
        {
            "key": "chelation_metals",
            "title": "螯合金属/核素",
            "version": depiction_template_version(),
            "items": [
                _evidence_item(
                    key,
                    key,
                    [
                        ("形式电荷", entry.get("charge")),
                        ("脱除/脱金属条件", entry.get("removal_conditions")),
                        ("正交性", entry.get("orthogonality")),
                    ],
                    references=entry.get("sources"),
                    verified=entry.get("verified"),
                    verified_by=entry.get("verified_by"),
                    verified_on=entry.get("verified_on"),
                )
                for key, entry in tpl.get("chelation_metals", {}).items()
            ],
        },
    ]
    manual = _manual_index(manual_path)
    for section in sections:
        target = _SIGN_TARGETS_BY_SECTION.get(section["key"], "")
        section["sign_target"] = target
        for item in section["items"]:
            item["manual"] = manual.get((target, item["id"].lower()), []) if target else []

    return {
        "ok": True,
        "rules_version": _rules_version(),
        "depiction_version": depiction_template_version(),
        "sections": sections,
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
        if path in ("/new/", "/new/index.html"):
            self._static_file(APP_FILES["new.html"], "new.html")
            return
        if path in ("/evidence/", "/evidence/index.html"):
            self._static_file(APP_FILES["evidence.html"], "evidence.html")
            return

        if path == "/api/meta":
            self._json(200, _desktop_meta(self.server.workspace))
            return
        if path == "/api/options":
            self._json(200, option_catalog())
            return
        if path == "/api/evidence":
            self._json(200, evidence_catalog(ReportStore(self.server.workspace).manual_path))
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
        if path == "/api/annotate":
            payload = self._read_json_body()
            if payload is None:
                return
            try:
                result = sign_evidence(self.server.workspace, payload)
            except ValueError as exc:
                self._error(400, str(exc))
                return
            except Exception as exc:
                print(f"[pepsynth desktop] 人工签署失败：{exc}", file=sys.stderr)
                self._error(500, f"人工签署失败：{exc}")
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
