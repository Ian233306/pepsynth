"""规则库加载。"""

from __future__ import annotations

import functools
import re
from pathlib import Path
from typing import Any

import yaml

RULES_DIR = Path(__file__).parent

_FILES = (
    "sequence_risks",
    "mechanisms",
    "strategies",
    "dimensions",
    "blocks",
    "coupling_solvency",
)

# YAML 折叠标量（>）会把换行替换成空格，中文句子中间因此多出空格。
# 只删除「两侧都是中日韩字符或全角标点」的空格，不影响中英混排与化学式。
_CJK = r"\u3000-\u303f\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uff00-\uffef"
_CJK_SPACE_RE = re.compile(rf"(?<=[{_CJK}])[ \t]+(?=[{_CJK}])")


def _clean(value: Any) -> Any:
    if isinstance(value, str):
        return _CJK_SPACE_RE.sub("", value)
    if isinstance(value, dict):
        return {k: _clean(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_clean(v) for v in value]
    return value


@functools.lru_cache(maxsize=None)
def load(name: str) -> dict[str, Any]:
    path = RULES_DIR / f"{name}.yaml"
    with path.open(encoding="utf-8") as fh:
        return _clean(yaml.safe_load(fh))


def rules_version() -> str:
    """规则库版本：各文件版本拼合，改任何一条规则都会改变版本号。"""
    return " / ".join(f"{name}@{load(name).get('version', '?')}" for name in _FILES)


def risk_rules() -> list[dict[str, Any]]:
    return load("sequence_risks")["rules"]


def mechanisms() -> dict[str, dict[str, Any]]:
    return {m["key"]: m for m in load("mechanisms")["mechanisms"]}


def strategy_templates() -> list[dict[str, Any]]:
    return load("strategies")["strategies"]


def fallback_strategies() -> list[dict[str, Any]]:
    return load("strategies").get("fallbacks", [])


def dimensions() -> list[dict[str, Any]]:
    return load("dimensions")["dimensions"]


def validate_cross_links() -> None:
    """机理↔规则↔维度的交叉引用必须闭合，防止 YAML 交叉表悄悄脱节。"""
    rule_ids = {r["id"] for r in risk_rules()}
    dim_keys = {d["key"] for d in dimensions()}
    mech_lib = mechanisms()
    problems: list[str] = []
    for rule in risk_rules():
        for key in rule.get("mechanism_keys", []):
            if key not in mech_lib:
                problems.append(f"{rule['id']} 引用了不存在的机理 {key}")
    for key, mech in mech_lib.items():
        related = mech.get("related_risks") or []
        if not related:
            problems.append(f"机理 {key} 未登记 related_risks（机理将不可达）")
        for rid in related:
            if rid not in rule_ids:
                problems.append(f"机理 {key} 的 related_risks 引用了不存在的规则 {rid}")
        for dkey in mech.get("related_dimensions") or []:
            if dkey not in dim_keys:
                problems.append(f"机理 {key} 的 related_dimensions 引用了不存在的维度 {dkey}")
        diagram = mech.get("diagram") or {}
        if diagram:
            rel = str(diagram.get("file") or "").strip()
            if not rel:
                problems.append(f"机理 {key} 的 diagram 未给出 file")
            else:
                rel_path = Path(rel)
                if rel_path.is_absolute() or ".." in rel_path.parts:
                    problems.append(f"机理 {key} 的 diagram.file 必须是规则库内相对路径：{rel}")
                else:
                    target = RULES_DIR / rel_path
                    if not target.is_file():
                        problems.append(f"机理 {key} 的示意图文件不存在：{rel}")
                    elif target.suffix.lower() not in {".svg", ".png"}:
                        problems.append(f"机理 {key} 的示意图仅支持 svg/png：{rel}")
    if problems:
        raise RuntimeError("机理交叉关联校验失败：" + "；".join(problems))
