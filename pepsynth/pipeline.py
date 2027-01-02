"""分析流程编排：输入 → 序列档案 → 风险 → 策略 → 困难点 → 机理 → 报告。"""

from __future__ import annotations

from datetime import datetime, timezone

from . import __version__
from .coupling import coupling_advice, swelling_advice
from .depict import describe_structure, options_from_context, sign_structure_metadata
from .dimensions import build_dimensions
from .models import AnalysisContext, ManualEntry, MechanismRef, Report
from .parsing import parse_sequence
from .physchem import build_profile
from .properties import build_property_section
from .rules.loader import literature_entries, mechanisms, rules_version
from .scan import scan
from .strategy import select


def resolve_mechanisms(risks) -> list[MechanismRef]:
    """把风险项引用的机理 key 解析为机理条目；未收录的显式标注，不生成机理内容。"""
    library = mechanisms()
    keys: list[str] = []
    triggers: dict[str, list[str]] = {}
    for risk in risks:
        for key in risk.mechanism_keys:
            if key not in keys:
                keys.append(key)
            triggers.setdefault(key, []).append(f"{risk.id} {risk.title}")

    refs: list[MechanismRef] = []
    for key in keys:
        entry = library.get(key)
        if entry is None:
            refs.append(
                MechanismRef(
                    key=key,
                    name=key,
                    status="未收录",
                    triggered_by=triggers.get(key, []),
                )
            )
            continue
        diagram = entry.get("diagram") or {}
        refs.append(
            MechanismRef(
                key=key,
                name=entry["name"],
                status="已收录",
                description=entry["description"].strip(),
                pathway=entry["pathway"].strip(),
                suppression=list(entry.get("suppression", [])),
                references=list(entry.get("references", [])),
                references_verified=bool(entry.get("references_verified", False)),
                verification_note=str(entry.get("verification_note", "")).strip(),
                triggered_by=triggers.get(key, []),
                related_risks=list(entry.get("related_risks", [])),
                related_dimensions=list(entry.get("related_dimensions", [])),
                diagram_file=str(diagram.get("file", "")).strip(),
                diagram_caption=str(diagram.get("caption", "")).strip(),
                diagram_reviewed=bool(diagram.get("reviewed", False)),
                diagram_reviewed_by=str(diagram.get("reviewed_by", "")).strip(),
                diagram_reviewed_on=str(diagram.get("reviewed_on", "")).strip(),
                diagram_note=str(diagram.get("note", "")).strip(),
            )
        )
    return refs


def apply_manual(
    risks, dims, mech_refs, profile, entries: list[ManualEntry], structure=None
) -> list[ManualEntry]:
    """合入人工填写内容并留痕；不覆盖既有条目。"""
    applied: list[ManualEntry] = []
    for entry in entries:
        if entry.target == "dimension":
            for dim in dims:
                if dim.key == entry.key:
                    dim.manual_items.append(f"{entry.field}：{entry.value}")
                    dim.evidence.append(entry.evidence())
                    applied.append(entry)
        elif entry.target == "risk":
            for risk in risks:
                if risk.id == entry.key:
                    prefix = f"{risk.note}；" if risk.note else ""
                    risk.note = prefix + f"人工填写 {entry.field}：{entry.value}"
                    risk.evidence.append(entry.evidence())
                    applied.append(entry)
        elif entry.target == "mechanism":
            for ref in mech_refs:
                if ref.key == entry.key:
                    ref.manual_notes.append(f"{entry.field}：{entry.value}")
                    applied.append(entry)
        elif entry.target == "profile":
            profile.notes.append(f"人工填写 {entry.key}.{entry.field}：{entry.value}")
            applied.append(entry)
        elif entry.target in ("protecting_group", "chelation_metal"):
            if structure is not None and sign_structure_metadata(structure, entry):
                applied.append(entry)
        elif entry.target == "literature":
            if entry.key in {str(e.get("id", "")) for e in literature_entries()}:
                applied.append(entry)
    return applied


def analyze(
    sequence: str,
    ctx: AnalysisContext,
    manual: list[ManualEntry] | None = None,
    report_version: int = 1,
    supersedes: str | None = None,
    slug: str = "",
    predictions: dict | None = None,
    predictions_status: str = "",
    conformer_3d: bool = False,
    conformer_ensemble: int = 1,
) -> Report:
    parsed = parse_sequence(sequence)
    profile = build_profile(parsed, ph=ctx.ph, cyclization=ctx.cyclization)
    risks = scan(profile, ctx)
    strategies = select(profile, ctx)
    dims = build_dimensions(profile, ctx, risks, strategies)
    mech_refs = resolve_mechanisms(risks)
    props = build_property_section(
        profile, risks, predictions, predictions_status, cyclization=ctx.cyclization
    )
    structure = describe_structure(
        parsed,
        options=options_from_context(ctx),
        conformer_3d=conformer_3d,
        conformer_ensemble=conformer_ensemble,
    )
    applied = apply_manual(risks, dims, mech_refs, profile, manual or [], structure=structure)

    return Report(
        tool_version=__version__,
        rules_version=rules_version(),
        report_version=report_version,
        generated_at=datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        slug=slug,
        supersedes=supersedes,
        context=ctx,
        profile=profile,
        risks=risks,
        strategies=strategies,
        dimensions=dims,
        mechanisms=mech_refs,
        manual_entries=applied,
        properties=props,
        structure=structure,
        coupling_advice=coupling_advice(risks),
        swelling_advice=swelling_advice(strategies),
    )
