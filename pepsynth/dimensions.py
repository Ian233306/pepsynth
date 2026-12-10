"""工业困难点清单（11 维）。

维度定义在 ``rules/dimensions.yaml``；等级与自动项由本模块根据
序列档案、风险项与策略候选计算。缺数据一律标「未知—待验证」，
安全与放行相关字段不填推测值。
"""

from __future__ import annotations

from typing import Any

from .difficulty import external_difficulty
from .evidence import Evidence, from_dict
from .models import (
    UNKNOWN_MARK,
    AnalysisContext,
    DimensionResult,
    Level,
    RiskItem,
    SequenceProfile,
    Strategy,
)
from .parsing import alias_entries
from .rules.loader import dimensions

LEVEL_ORDER = {Level.HIGH: 0, Level.MEDIUM: 1, Level.LOW: 2, Level.UNKNOWN: 3}

# 维度 → 风险类别
DIM_RISK_CATEGORIES: dict[str, list[str]] = {
    "synthesizability": [],
    "aggregation": ["聚集与溶解性"],
    "protection": ["保护基与正交性"],
    "coupling": ["偶联与消旋"],
    "side_reactions": ["特征副反应"],
    "resin_solvent": [],
    "fragmentation": [],
    "modification": ["修饰与偶联"],
    "cleavage_purification": [],
    "scale_cost_compliance": [],
    "analysis_release": [],
}

SENSITIVE_CLEAVAGE_RESIDUES = "CWMR"
STERIC_RESIDUES = "VIL"
MIN_FRAGMENT = 8
MAX_FRAGMENT = 20


def _worst(risks: list[RiskItem]) -> Level | None:
    if not risks:
        return None
    return min((r.level for r in risks), key=lambda lv: LEVEL_ORDER[lv])


def _risks_of(risks: list[RiskItem], key: str) -> list[RiskItem]:
    cats = DIM_RISK_CATEGORIES.get(key, [])
    return [r for r in risks if r.category in cats]


def _fmt(value: float | None, digits: int = 2, suffix: str = "") -> str:
    return UNKNOWN_MARK if value is None else f"{value:.{digits}f}{suffix}"


def suggest_cut_points(profile: SequenceProfile) -> list[int]:
    """长肽切点候选（启发式）。返回切点位置 i，表示片段 1 = 1..i，片段 2 = i+1..n。"""
    n = profile.length
    if n < 2 * MIN_FRAGMENT:
        return []
    seq = profile.stripped_sequence
    candidates: list[int] = []
    for i in range(MIN_FRAGMENT, n - MIN_FRAGMENT + 1):
        left = i
        right = n - i
        if not (MIN_FRAGMENT <= left <= MAX_FRAGMENT and MIN_FRAGMENT <= right <= MAX_FRAGMENT):
            continue
        if seq[i - 1] in "P" or seq[i] in "P":
            continue
        if seq[i - 1] in STERIC_RESIDUES or seq[i] in STERIC_RESIDUES:
            continue
        if "DG" in seq[max(0, i - 2) : i + 2]:
            continue
        candidates.append(i)
    return candidates


def _scale_estimates(profile: SequenceProfile, ctx: AnalysisContext) -> list[str]:
    missing = ctx.missing_scale_inputs()
    if missing:
        return [f"未提供 {('、'.join(missing))}，不做投料量估算（禁止用默认值猜测）"]
    if profile.mw_average is None:
        return ["分子量未知，无法估算"]
    mmol = ctx.target_mass_mg / profile.mw_average
    resin_g = mmol / ctx.resin_loading_mmol_g
    aa_mmol = mmol * ctx.excess_equiv
    return [
        f"目标产量 {ctx.target_mass_mg:g} mg → 约 {mmol:.3f} mmol 肽",
        f"树脂用量估算：{resin_g:.2f} g（载量 {ctx.resin_loading_mmol_g:g} mmol/g）",
        f"每步氨基酸用量估算：{aa_mmol:.3f} mmol（过量 {ctx.excess_equiv:g} equiv）",
        "以上为按公式计算的估算值，不构成工艺结论",
    ]


def build_dimensions(
    profile: SequenceProfile,
    ctx: AnalysisContext,
    risks: list[RiskItem],
    strategies: list[Strategy],
) -> list[DimensionResult]:
    difficulty = external_difficulty(profile)
    results: list[DimensionResult] = []

    for spec in dimensions():
        key = spec["key"]
        related = _risks_of(risks, key)
        worst = _worst(related)
        auto: list[str] = []
        evidence: list[Evidence] = [from_dict(e) for e in spec.get("evidence", [])]
        to_verify: list[str] = list(spec.get("to_verify", []))
        level: Level

        if key == "synthesizability":
            level = difficulty.grade
            auto += [
                f"长度 {profile.length} 残基",
                f"分子量（单同位素）{_fmt(profile.mw_monoisotopic, 4)} Da；平均 {_fmt(profile.mw_average, 4)} Da",
                f"化学式 {profile.formula or '未知'}",
                f"净电荷 {profile.net_charge:+.2f}（{profile.charge_basis}）" if profile.net_charge is not None else "净电荷 未知",
                f"GRAVY（Kyte-Doolittle 均值）{_fmt(profile.gravy, 3)}",
                f"疏水残基占比 {_fmt(profile.hydrophobic_fraction * 100 if profile.hydrophobic_fraction is not None else None, 1, '%')}",
                f"Chou-Fasman β-折叠均值 {_fmt(profile.beta_sheet_score, 3)}；β-链倾向均值 {_fmt(profile.beta_strand_score, 3)}",
                f"不稳定指数 {_fmt(profile.instability_index, 2)}",
                f"等电点 {_fmt(profile.pI, 2)}",
                f"外部难度分级：{difficulty.render()}",
            ]
            evidence += difficulty.evidence
            if profile.charge_not_counted:
                auto.append("净电荷未计入项：" + "；".join(profile.charge_not_counted))
                to_verify.append("核实未计入修饰对净电荷的影响")

        elif key == "aggregation":
            level = worst or Level.LOW
            hits = [i + 1 for i, v in enumerate(profile.hydrophobic_windows) if v is not None and v >= 1.0]
            auto += [
                f"{profile.window_size} 残基疏水窗口共 {len(profile.hydrophobic_windows)} 个，其中均值 ≥ 1.0 的 {len(hits)} 个",
                f"命中窗口起始位置：{hits if hits else '无'}",
                f"疏水残基占比 {_fmt(profile.hydrophobic_fraction * 100 if profile.hydrophobic_fraction is not None else None, 1, '%')}",
                f"净电荷 {profile.net_charge:+.2f}" if profile.net_charge is not None else "净电荷 未知",
            ]
            if any(v is None for v in profile.hydrophobic_windows):
                to_verify.append("部分窗口含非天然残基，疏水性未计算，需人工评估")

        elif key == "protection":
            level = worst or Level.UNKNOWN
            auto += [
                f"N 端形式：{profile.n_term_form}；C 端形式：{profile.c_term_form}",
                f"N 端修饰：{profile.nterm_mods or '无'}；C 端修饰：{profile.cterm_mods or '无'}",
            ]
            for pos, entry in alias_entries(profile.residues):
                auto.append(f"位置 {pos} {entry.alias}（{entry.category}）：{entry.spps_notes}")
            for s in strategies:
                auto.append(f"策略「{s.name}」保护基建议：{s.protection}")
            if level is Level.UNKNOWN:
                auto.append("未检出保护基相关风险，但正交性必须人工核对")

        elif key == "coupling":
            level = worst or Level.LOW
            steric = [r.pos for r in profile.residues if r.aa in STERIC_RESIDUES]
            auto += [
                f"位阻残基（V/I/L）位置：{steric if steric else '无'}",
                f"消旋敏感残基位置：His {profile.positions_of('H') or '无'}；Cys {profile.positions_of('C') or '无'}",
            ]
            for s in strategies:
                auto.append(f"策略「{s.name}」偶联计划：{s.coupling_plan}")

        elif key == "side_reactions":
            level = worst or Level.LOW
            for r in related:
                auto.append(f"{r.title}（{r.level.value}）：位置 {r.positions or '全序列'}；{r.note}")

        elif key == "resin_solvent":
            level = Level.UNKNOWN
            for s in strategies:
                auto.append(f"策略「{s.name}」树脂/linker：{s.resin_linker}")
            auto.append("树脂载量、溶胀性与溶剂替代方案无自动数据，需人工提供")

        elif key == "fragmentation":
            level = Level.HIGH if profile.length >= 40 else Level.LOW
            cuts = suggest_cut_points(profile)
            auto += [
                f"长度 {profile.length} 残基；{'需要' if profile.length >= 40 else '通常不需要'}片段化",
                f"启发式切点候选（位置 i 表示片段 1 = 1..i）：{cuts if cuts else '无满足约束的候选'}",
                "切点约束：片段长度 8–20，避开 Pro、位阻残基与 Asp-Gly 邻近区域",
            ]
            for s in strategies:
                auto.append(f"策略「{s.name}」片段化方案：{s.fragmentation}")

        elif key == "modification":
            if worst is not None:
                level = worst
            elif ctx.cyclization != "none" or ctx.labels or profile.non_natural:
                level = Level.MEDIUM
            else:
                level = Level.LOW
            auto += [
                f"环化方式：{ctx.cyclization}",
                f"标记/偶联物：{ctx.labels or '无'}",
                f"非天然残基位置：{profile.non_natural or '无'}",
            ]

        elif key == "cleavage_purification":
            sensitive = profile.positions_of(SENSITIVE_CLEAVAGE_RESIDUES)
            level = Level.MEDIUM if sensitive else Level.UNKNOWN
            auto += [
                f"C 端形式：{profile.c_term_form}",
                f"裂解敏感残基（C/W/M/R）位置：{sensitive or '无'}",
                "含 Cys/Trp/Met/Arg 时需评估清除剂配比与氧化控制",
                "反离子选择与放大纯化行为需人工确定",
            ]

        elif key == "scale_cost_compliance":
            level = Level.UNKNOWN
            auto += _scale_estimates(profile, ctx)
            auto.append("FTO 仅提供初筛入口，正式结论需企业 IP/QA")
            missing = ctx.missing_scale_inputs()
            if missing:
                to_verify.append("提供 " + "、".join(missing) + " 后才能给出投料量估算")

        elif key == "analysis_release":
            level = Level.UNKNOWN
            auto.append("本维度不提供自动数值：纯度标准、残留溶剂、元素杂质等放行项必须由人确定")

        else:  # pragma: no cover - 规则库新增维度时必须显式实现
            raise RuntimeError(f"维度 {key} 未实现等级与自动项逻辑")

        results.append(
            DimensionResult(
                key=key,
                name=spec["name"],
                level=level,
                auto_items=auto,
                manual_items=list(spec.get("manual_items", [])),
                to_verify=to_verify,
                evidence=evidence,
                note=spec.get("description", "").strip(),
            )
        )

    return results


def missing_dimension_keys() -> list[str]:
    return [d["key"] for d in dimensions() if d["key"] not in DIM_RISK_CATEGORIES]
