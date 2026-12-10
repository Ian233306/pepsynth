"""规则库加载。"""

from __future__ import annotations

import functools
import re
from pathlib import Path
from typing import Any

import yaml

RULES_DIR = Path(__file__).parent

_FILES = ("sequence_risks", "mechanisms", "strategies", "dimensions")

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
