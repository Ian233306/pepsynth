"""合成策略候选生成。

模板在 ``rules/strategies.yaml``，本模块只负责判定适用性与排序。
需求 US-2 要求返回 2–5 条候选；长度 ≥ 40 残基时必须包含片段缩合或连接方案。
"""

from __future__ import annotations

from typing import Any

from .evidence import from_dict
from .models import AnalysisContext, SequenceProfile, Strategy
from .rules.loader import fallback_strategies, strategy_templates

FRAGMENTATION_METHODS = {"液相片段缩合", "NCL 连接"}
LONG_SEQUENCE_THRESHOLD = 40
MIN_CANDIDATES = 2
MAX_CANDIDATES = 5


def _applicable(tpl: dict[str, Any], profile: SequenceProfile, ctx: AnalysisContext) -> bool:
    cond = tpl.get("applies_when", {})
    allowed = cond.get("c_term_form")
    if allowed and "any" not in allowed and profile.c_term_form not in allowed:
        return False
    if "length_min" in cond and profile.length < cond["length_min"]:
        return False
    if "length_max" in cond and profile.length > cond["length_max"]:
        return False
    if cond.get("requires_cyclization") and ctx.cyclization == "none":
        return False
    if cond.get("requires_label") and not ctx.labels:
        return False
    if cond.get("requires_non_natural") and not profile.non_natural:
        return False
    if "min_cys" in cond and len(profile.positions_of("C")) < cond["min_cys"]:
        return False
    return True


def _build(tpl: dict[str, Any], recommended: bool | None = None) -> Strategy:
    return Strategy(
        id=tpl["id"],
        name=tpl["name"],
        method=tpl["method"],
        resin_linker=tpl.get("resin_linker", ""),
        resin_family=list(tpl.get("resin_family", [])),
        protection=tpl.get("protection", ""),
        fragmentation=tpl.get("fragmentation", ""),
        coupling_plan=tpl.get("coupling_plan", ""),
        rationale=tpl.get("rationale", "").strip(),
        recommended=tpl.get("recommended", True) if recommended is None else recommended,
        caveats=list(tpl.get("caveats", [])),
        evidence=[from_dict(e) for e in tpl.get("evidence", [])],
        to_verify=list(tpl.get("to_verify", [])),
    )


def select(profile: SequenceProfile, ctx: AnalysisContext) -> list[Strategy]:
    applicable = [t for t in strategy_templates() if _applicable(t, profile, ctx)]
    applicable.sort(key=lambda t: -int(t.get("priority", 0)))
    chosen = applicable[:MAX_CANDIDATES]

    if profile.length >= LONG_SEQUENCE_THRESHOLD and not any(
        t["method"] in FRAGMENTATION_METHODS for t in chosen
    ):
        fragments = [t for t in applicable if t["method"] in FRAGMENTATION_METHODS]
        if fragments:
            chosen = chosen[: MAX_CANDIDATES - 1] + [fragments[0]]

    strategies = [_build(t) for t in chosen]

    for tpl in fallback_strategies():
        if len(strategies) >= MIN_CANDIDATES:
            break
        strategies.append(_build(tpl, recommended=False))

    if profile.length >= LONG_SEQUENCE_THRESHOLD and not any(
        s.method in FRAGMENTATION_METHODS for s in strategies
    ):
        for s in strategies:
            s.to_verify.append(
                f"长度 {profile.length} ≥ {LONG_SEQUENCE_THRESHOLD} 残基，但规则库未给出可用的片段缩合/连接方案，需人工补充"
            )

    if profile.c_term_form == "unknown":
        for s in strategies:
            s.to_verify.append("C 端形式未判定（末端修饰不在词表内），策略选择需人工确认")

    if len(strategies) < MIN_CANDIDATES:
        for s in strategies:
            s.to_verify.append(
                f"候选策略仅 {len(strategies)} 条，低于 US-2 要求的 {MIN_CANDIDATES}–{MAX_CANDIDATES} 条，需人工补充"
            )
    return strategies
