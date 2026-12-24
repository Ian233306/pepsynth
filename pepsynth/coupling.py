"""缩合试剂与树脂溶胀溶剂建议。

数据在 ``rules/coupling_solvency.yaml``，全部条目 verified=false（未经核验）。
场景按已触发风险的规则 id 推导，树脂按候选策略的 resin_family 匹配；
建议只是文献与工程实践的整理转录，使用前须按各条 to_verify 人工核对。
"""

from __future__ import annotations

from .models import CouplingAdvice, RiskItem, Strategy, SwellingAdvice
from .rules.loader import load

_SCENARIO_RISKS: dict[str, frozenset[str]] = {
    "racemization": frozenset({"RSK-RAC-01", "RSK-RAC-02", "RSK-NNA-02"}),
    "steric": frozenset({"RSK-COU-01", "RSK-NNA-01"}),
    "n_methyl": frozenset({"RSK-NNA-03"}),
    "dkp": frozenset({"RSK-SID-04"}),
}


def coupling_advice(risks: list[RiskItem]) -> list[CouplingAdvice]:
    triggered = {r.id for r in risks}
    out: list[CouplingAdvice] = []
    for tpl in load("coupling_solvency")["coupling_reagents"]:
        scenario = str(tpl["scenario"])
        if scenario == "default":
            matched: list[str] = []
        else:
            matched = sorted(triggered & _SCENARIO_RISKS.get(scenario, frozenset()))
        if scenario != "default" and not matched:
            continue
        out.append(
            CouplingAdvice(
                key=tpl["key"],
                scenario=scenario,
                name=tpl["name"],
                matched_by=tpl.get("matched_by", ""),
                matched_risks=matched,
                first_choice=tpl.get("first_choice", ""),
                alternatives=list(tpl.get("alternatives", [])),
                rationale=tpl.get("rationale", ""),
                literature=list(tpl.get("literature", [])),
                verified=bool(tpl.get("verified", False)),
                to_verify=list(tpl.get("to_verify", [])),
            )
        )
    return out


def swelling_advice(strategies: list[Strategy]) -> list[SwellingAdvice]:
    out: list[SwellingAdvice] = []
    seen: set[str] = set()
    for tpl in load("coupling_solvency")["swelling_solvents"]:
        family = str(tpl["resin_family"])
        if family in seen:
            continue
        matched = [s.id for s in strategies if family in s.resin_family]
        if not matched:
            continue
        seen.add(family)
        out.append(
            SwellingAdvice(
                key=tpl["key"],
                resin_family=family,
                name=tpl["name"],
                matched_strategies=matched,
                resins=tpl.get("resins", ""),
                swelling=tpl.get("swelling", ""),
                coupling_solvent=tpl.get("coupling_solvent", ""),
                notes=list(tpl.get("notes", [])),
                literature=list(tpl.get("literature", [])),
                verified=bool(tpl.get("verified", False)),
                to_verify=list(tpl.get("to_verify", [])),
            )
        )
    return out
