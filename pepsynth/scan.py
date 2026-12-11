"""序列—风险扫描。

判定逻辑在这里，规则的元数据（名称、等级、对策、来源、待验证项）在
``rules/sequence_risks.yaml``。每条规则的 detector 必须在本模块注册，
缺失即报错——避免 YAML 与代码悄悄脱节。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from .evidence import from_dict
from .models import AnalysisContext, Level, RiskItem, SequenceProfile
from .parsing import alias_entries
from .rules.loader import risk_rules, validate_cross_links


@dataclass
class Detection:
    positions: list[int]
    note: str = ""
    level: Level | None = None


Detector = Callable[[SequenceProfile, AnalysisContext, dict[str, Any]], Detection | None]


def _motif_positions(sequence: str, motif: str) -> list[int]:
    out: list[int] = []
    start = 0
    while True:
        i = sequence.find(motif, start)
        if i < 0:
            return out
        out.append(i + 1)
        start = i + 1


def det_motif(profile: SequenceProfile, ctx: AnalysisContext, params: dict) -> Detection | None:
    motifs = [m["motif"] for m in params["motifs"]]
    positions = sorted({p for motif in motifs for p in _motif_positions(profile.stripped_sequence, motif)})
    if not positions:
        return None
    return Detection(positions, note="命中基序：" + "、".join(motifs))


def det_hydrophobic_window(profile: SequenceProfile, ctx: AnalysisContext, params: dict) -> Detection | None:
    threshold = float(params["threshold"])
    hits = [i + 1 for i, v in enumerate(profile.hydrophobic_windows) if v is not None and v >= threshold]
    if not hits:
        return None
    return Detection(hits, note=f"{profile.window_size} 残基滑窗均值 ≥ {threshold} 的窗口起始位置")


def det_long_sequence(profile: SequenceProfile, ctx: AnalysisContext, params: dict) -> Detection | None:
    minimum = int(params["min_length"])
    if profile.length < minimum:
        return None
    return Detection([], note=f"长度 {profile.length} 残基 ≥ {minimum}")


def det_beta_sheet(profile: SequenceProfile, ctx: AnalysisContext, params: dict) -> Detection | None:
    value = profile.beta_sheet_score
    threshold = float(params["threshold"])
    if value is None or value < threshold:
        return None
    return Detection([], note=f"Chou-Fasman β-折叠均值 {value:.2f} ≥ {threshold}")


def det_net_charge(profile: SequenceProfile, ctx: AnalysisContext, params: dict) -> Detection | None:
    if profile.net_charge is None:
        return None
    threshold = float(params["threshold"])
    if abs(profile.net_charge) >= threshold:
        return None
    return Detection([], note=f"净电荷 {profile.net_charge:+.2f}（pH {profile.charge_ph}）")


def det_n_term_residue(profile: SequenceProfile, ctx: AnalysisContext, params: dict) -> Detection | None:
    first = profile.residues[0]
    if first.aa not in params["residues"]:
        return None
    return Detection([1], note=f"N 端为 {first.label}")


def det_residue_count(profile: SequenceProfile, ctx: AnalysisContext, params: dict) -> Detection | None:
    positions = profile.positions_of(params["residues"])
    if len(positions) < int(params.get("min_count", 1)):
        return None
    return Detection(positions, note=f"共 {len(positions)} 个")


def det_steric_cluster(profile: SequenceProfile, ctx: AnalysisContext, params: dict) -> Detection | None:
    letters = params["residues"]
    min_run = int(params["min_run"])
    positions: list[int] = []
    run = 0
    for residue in profile.residues:
        if residue.aa in letters:
            run += 1
            if run >= min_run:
                positions.append(residue.pos)
        else:
            run = 0
    if not positions:
        return None
    return Detection(positions, note=f"连续 ≥ {min_run} 个位阻残基")


def det_dkp(profile: SequenceProfile, ctx: AnalysisContext, params: dict) -> Detection | None:
    """DKP 发生在二肽树脂阶段：倒数第二位残基的 α-氨基进攻 C 端酯键。"""
    hits: list[int] = []
    c_term = params.get("c_term_residues", "")
    penultimate = params.get("penultimate_residues", "")
    if c_term and profile.residues[-1].aa in c_term:
        hits.append(profile.length)
    if penultimate and profile.length >= 2 and profile.residues[-2].aa in penultimate:
        hits.append(profile.length - 1)
    if not hits:
        return None
    return Detection(hits, note="C 端或倒数第二位为 Pro")


def det_non_natural_category(profile: SequenceProfile, ctx: AnalysisContext, params: dict) -> Detection | None:
    wanted = set(params["categories"])
    hits = [pos for pos, entry in alias_entries(profile.residues) if entry.category in wanted]
    if not hits:
        return None
    return Detection(hits, note="残基类别：" + "、".join(sorted(wanted)))


def det_context_flag(profile: SequenceProfile, ctx: AnalysisContext, params: dict) -> Detection | None:
    flag = params["flag"]
    if flag == "cyclization" and ctx.cyclization != "none":
        return Detection([], note=f"上下文：环化方式 {ctx.cyclization}")
    if flag == "label" and ctx.labels:
        return Detection([], note="上下文：标记/偶联物 " + "、".join(ctx.labels))
    return None


DETECTORS: dict[str, Detector] = {
    "motif": det_motif,
    "hydrophobic_window": det_hydrophobic_window,
    "long_sequence": det_long_sequence,
    "beta_sheet": det_beta_sheet,
    "net_charge": det_net_charge,
    "n_term_residue": det_n_term_residue,
    "residue_count": det_residue_count,
    "steric_cluster": det_steric_cluster,
    "dkp": det_dkp,
    "non_natural_category": det_non_natural_category,
    "context_flag": det_context_flag,
}


def validate_rules() -> None:
    """确保 YAML 中的每条规则都有对应 detector，且没有孤立 detector。"""
    declared = {rule["detector"] for rule in risk_rules()}
    missing = declared - set(DETECTORS)
    if missing:
        raise RuntimeError(f"规则库引用了未实现的 detector：{sorted(missing)}")
    orphan = set(DETECTORS) - declared
    if orphan:
        raise RuntimeError(f"存在未在规则库中使用的 detector：{sorted(orphan)}")
    validate_cross_links()


LEVEL_ORDER = {Level.HIGH: 0, Level.MEDIUM: 1, Level.LOW: 2, Level.UNKNOWN: 3}


def scan(profile: SequenceProfile, ctx: AnalysisContext) -> list[RiskItem]:
    validate_rules()
    items: list[RiskItem] = []
    for rule in risk_rules():
        detector = DETECTORS[rule["detector"]]
        hit = detector(profile, ctx, rule.get("params", {}))
        if hit is None:
            continue
        items.append(
            RiskItem(
                id=rule["id"],
                category=rule["category"],
                title=rule["name"],
                level=hit.level or Level(rule["level"]),
                positions=hit.positions,
                description=rule["description"].strip(),
                countermeasures=list(rule.get("countermeasures", [])),
                mechanism_keys=list(rule.get("mechanism_keys", [])),
                evidence=[from_dict(e) for e in rule.get("evidence", [])],
                to_verify=list(rule.get("to_verify", [])),
                note=hit.note,
            )
        )
    items.sort(key=lambda r: (LEVEL_ORDER[r.level], r.id))
    return items
