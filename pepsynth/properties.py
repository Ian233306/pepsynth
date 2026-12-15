"""性质预测层（P1）：本地透明启发式 + 外部模型输出合并。

边界（与需求 v2 一致）：
- 本地只给出可解释、带阈值的启发式条目（溶解度倾向、稳定性提示），
  阈值本工具自定，报告中如实标注。
- 毒性、膜通透性等需要训练模型的性质：未接入模型时一律「未知—待验证」，
  不给出无来源数值。
- DBAASP 溶血/细胞毒性表（本地 CSV 快照）按未修饰裸序列精确匹配，命中时
  只转录原始实验条目（外部数据库来源），不推算 HC50、不给溶血判定；
  未命中同样「未知—待验证」。
- 外部模型（如 PeptiVerse，Nat Commun 2026：ESM-2/ChemBERTa + 轻量预测器）
  的输出通过 ``--predictions`` JSON 合入，带模型名与「未经本工具验证」边界；
  适用域以模型文档为准。本工具不代替模型推理，也不改写模型输出。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import hemolysis_db
from .evidence import Evidence
from .hemolysis_db import HemolysisRecord
from .models import PropertyItem, PropertySection, SequenceProfile

PROPERTY_LABELS: dict[str, str] = {
    "solubility": "溶解度",
    "stability": "稳定性",
    "toxicity": "毒性",
    "permeability": "膜通透性",
    "hemolysis": "溶血性",
    "hemolysis_dbaasp": "溶血性（DBAASP 实验记录）",
    "half_life": "半衰期",
    "binding_affinity": "结合亲和力",
    "non_fouling": "抗污损性",
}

# 需要训练模型的条目：无外部输出时必须标「未接入」，不得给数值
MODEL_REQUIRED = ("toxicity", "permeability")

_HEM_DB_KEY = "hemolysis_dbaasp"
_HEM_DB_BOUNDARY = (
    "DBAASP 实验记录转录，未经本工具验证；不同细胞来源/单位/条件未归一化；"
    "DBAASP 序列列不编码环化/二硫键与端基修饰"
)
_TERM_LABELS = {"AMD": "酰胺化 AMD", "ACT": "乙酰化 ACT"}


def load_predictions(path: Path) -> dict[str, Any]:
    """读取外部模型输出 JSON。最小契约：{"model": str, "predictions": {key: {...}}}。"""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} 顶层必须是 JSON 对象")
    predictions = data.get("predictions")
    if not isinstance(predictions, dict) or not predictions:
        raise ValueError(f"{path} 缺少非空 predictions 对象")
    for key, item in predictions.items():
        if not isinstance(item, dict) or "value" not in item:
            raise ValueError(f"predictions.{key} 必须是含 value 字段的对象")
    return data


def _solubility_item(profile: SequenceProfile) -> PropertyItem:
    gravy = profile.gravy
    charge = profile.net_charge
    hf = profile.hydrophobic_fraction
    if gravy is None:
        value = "未知—待验证（缺少 GRAVY 计算所需的天然残基）"
    elif gravy >= 0.8 or (charge is not None and abs(charge) < 0.5 and (hf or 0) > 0.5):
        value = "低溶解度倾向（启发式）"
    elif gravy <= -0.5 or (charge is not None and abs(charge) >= 2.0):
        value = "溶解性通常较好（启发式）"
    else:
        value = "灰区，未给出倾向（启发式不适用）"
    return PropertyItem(
        key="solubility",
        label=PROPERTY_LABELS["solubility"],
        value=value,
        status="本地启发式",
        applicability="阈值（GRAVY≥0.8 / |净电荷|<0.5 且疏水占比>50% / GRAVY≤−0.5 / |净电荷|≥2）为本工具自定；不含盐型、缓冲液与温度效应",
        evidence=[
            Evidence.rule(
                "PROP-SOL（本工具自定启发式）",
                boundary="启发式阈值，非文献实证；与实测溶解度相关性未验证",
                confidence="low",
            )
        ],
    )


def _stability_item(profile: SequenceProfile, risks) -> PropertyItem:
    ii = profile.instability_index
    if ii is None:
        value = "未知—待验证"
    elif ii > 40:
        value = f"不稳定指数 {ii:.1f}（> 40，提示不稳定倾向）"
    else:
        value = f"不稳定指数 {ii:.1f}（≤ 40）"
    mech_risks = [
        r.id
        for r in risks
        if set(r.mechanism_keys) & {"oxidation", "racemization", "aspartimide", "pyroglutamate", "diketopiperazine"}
    ]
    note = f"化学稳定性风险位点见风险清单：{'、'.join(mech_risks)}" if mech_risks else ""
    return PropertyItem(
        key="stability",
        label=PROPERTY_LABELS["stability"],
        value=value,
        status="本地启发式",
        applicability="不稳定指数为经典二肽权重法的序列层面倾向（Guruprasad 等），不含修饰残基、温度与储存条件",
        note=note,
        evidence=[
            Evidence.calc(
                "不稳定指数（二肽权重法）",
                boundary="序列层面倾向指标；非天然残基与修饰不计入（见序列档案的未计入项）",
            )
        ],
    )


def _model_gap_item(key: str) -> PropertyItem:
    return PropertyItem(
        key=key,
        label=PROPERTY_LABELS[key],
        value="未知—待验证",
        status="未接入",
        applicability=(
            "需要训练模型（如 PeptiVerse：ESM-2/ChemBERTa + 轻量预测器）。"
            "本工具不提供无来源数值；可用 --predictions 合入外部模型输出"
        ),
        evidence=[
            Evidence.model(
                "PeptiVerse 类模型（未接入）",
                boundary="模型权重未下载、本地推理未配置；报告不生成猜测值",
                confidence="low",
            )
        ],
    )


def _external_items(data: dict[str, Any]) -> tuple[list[PropertyItem], str]:
    model = str(data.get("model", "外部模型（未命名）")).strip() or "外部模型（未命名）"
    generated = str(data.get("generated_at", "")).strip()
    items: list[PropertyItem] = []
    for key, raw in data["predictions"].items():
        value = raw.get("value")
        unit = str(raw.get("unit", "")).strip()
        note = str(raw.get("note", "")).strip()
        display = f"{value}{(' ' + unit) if unit else ''}"
        boundary = f"{model} 输出，未经本工具验证；适用域以模型文档为准"
        if generated:
            boundary += f"；模型运行时间 {generated}"
        items.append(
            PropertyItem(
                key=str(key),
                label=PROPERTY_LABELS.get(str(key), str(key)),
                value=display,
                status="外部模型",
                applicability=str(raw.get("applicability", "")).strip() or boundary,
                note=note,
                evidence=[Evidence.model(model, boundary=boundary, confidence="low")],
            )
        )
    return items, model


def _hemolysis_ineligible(profile: SequenceProfile) -> bool:
    if not hemolysis_db.is_canonical(profile.stripped_sequence):
        return True
    if profile.non_natural or profile.nterm_mods or profile.cterm_mods:
        return True
    return any(r.mods or r.alias for r in profile.residues)


def _term_text(rec: HemolysisRecord) -> str:
    n = _TERM_LABELS.get(rec.n_term, rec.n_term) if rec.n_term else "游离"
    c = _TERM_LABELS.get(rec.c_term, rec.c_term) if rec.c_term else "游离"
    return f"N端{n}，C端{c}"


def _entry_tag(rec: HemolysisRecord) -> str:
    bits = [f"ID {rec.peptide_id}"]
    if rec.has_meta:
        if rec.name:
            bits.append(rec.name if len(rec.name) <= 36 else rec.name[:35] + "…")
        bits.append(_term_text(rec))
    return "；".join(bits)


def _record_detail(rec: HemolysisRecord) -> str:
    measure = rec.measure
    conc = rec.concentration
    unit = rec.unit
    note = rec.note
    if measure and measure != "-":
        text = measure
        if conc and conc.upper() != "NA":
            text += f" @ {conc}{(' ' + unit) if unit else ''}"
    elif note:
        text = note
        note = ""
    else:
        text = "原表未给出测定项"
    if note:
        text += f"（{note}）"
    return text


def _example_rank(rec: HemolysisRecord) -> int:
    measure = rec.measure.strip().lower()
    if "50% hemolysis" in measure:
        return 0
    if rec.note.strip().lower().startswith("not active"):
        return 1
    if measure and measure != "-":
        return 2
    return 3


def _pick_hemolysis_examples(records: list[HemolysisRecord], limit: int = 3) -> list[HemolysisRecord]:
    ery = sorted((r for r in records if r.is_erythrocyte), key=_example_rank)
    other = sorted((r for r in records if not r.is_erythrocyte), key=_example_rank)
    if ery and other:
        picked = ery[:2] + other[:1]
        if len(picked) < limit and len(other) > 1:
            picked += other[1 : 1 + limit - len(picked)]
        if len(picked) < limit and len(ery) > 2:
            picked += ery[2 : 2 + limit - len(picked)]
    else:
        picked = (ery or other)[:limit]
    return picked


def _sorted_ids(records: list[HemolysisRecord]) -> list[str]:
    ids = {r.peptide_id for r in records if r.peptide_id}
    return sorted(ids, key=lambda x: (0, int(x)) if x.isdigit() else (1, x))


def _hemolysis_db_item(profile: SequenceProfile, cyclization: str = "none") -> PropertyItem:
    key, label = _HEM_DB_KEY, PROPERTY_LABELS[_HEM_DB_KEY]
    if _hemolysis_ineligible(profile):
        return PropertyItem(
            key=key,
            label=label,
            value="未知—待验证（输入含修饰或非天然残基；DBAASP 表只按未修饰标准 L-氨基酸裸序列精确匹配）",
            status="不适用",
            applicability="仅对未修饰的标准 20 种 L-氨基酸序列精确匹配；带修饰/非天然残基的输入不套用 DBAASP 裸序列记录",
            evidence=[
                Evidence.database(
                    "DBAASP 溶血/细胞毒性表（未查询）",
                    boundary="输入含修饰或非天然残基，裸序列精确匹配不适用",
                    confidence="low",
                )
            ],
        )

    try:
        table = hemolysis_db.load_table()
    except FileNotFoundError:
        return PropertyItem(
            key=key,
            label=label,
            value="未知—待验证（未找到 DBAASP 溶血表）",
            status="未接入",
            applicability=(
                "将 DBAASP 官方导出表（peptides-hemolytic-and-cytotoxic-activities.csv）"
                "放到 data/external/dbaasp/dbaasp_hemolytic_cytotoxic.csv，"
                "或用 PEPSYNTH_DBAASP_HEMOLYTIC_CSV 指定路径后启用"
            ),
            evidence=[
                Evidence.database(
                    "DBAASP 溶血/细胞毒性表（文件缺失）",
                    boundary="数据文件未找到；不生成替代数值",
                    confidence="low",
                )
            ],
        )
    except Exception as exc:  # noqa: BLE001 - 读取失败只报告状态，不生成数值
        return PropertyItem(
            key=key,
            label=label,
            value="未知—待验证（DBAASP 溶血表读取失败）",
            status="未接入",
            applicability="DBAASP 溶血表不可读；修复文件后重新运行",
            evidence=[
                Evidence.database(
                    "DBAASP 溶血/细胞毒性表（读取失败）",
                    boundary="数据文件不可读；不生成替代数值",
                    confidence="low",
                    note=f"{type(exc).__name__}: {exc}",
                )
            ],
        )

    cyclic_caveat = (
        f"输入已指定环化（{cyclization}），DBAASP 序列列不编码环化/二硫键，命中条目未必为同一分子"
        if cyclization and cyclization != "none"
        else ""
    )
    applicability = (
        f"DBAASP 官方导出表本地快照（{table.label}）；原始实验条目：细胞来源/种属、"
        "单位（µM、µg/ml 等）与条件不一，未归一化，不推算 HC50、不判定溶血高低；"
        "仅按未修饰标准 20 种 L-氨基酸裸序列精确匹配"
    )
    if cyclic_caveat:
        applicability += "；" + cyclic_caveat

    records = table.lookup(profile.stripped_sequence)
    if not records:
        return PropertyItem(
            key=key,
            label=label,
            value="未知—待验证（DBAASP 溶血表无该序列记录）",
            status="无记录",
            applicability=applicability + "；未命中不等于无溶血活性，需补实验或模型数据",
            evidence=[
                Evidence.database(
                    f"DBAASP 溶血/细胞毒性表（{table.label}）",
                    boundary=_HEM_DB_BOUNDARY,
                    confidence="medium",
                    note="按未修饰裸序列精确查询未命中（0 条记录）",
                )
            ],
        )

    total = len(records)
    ery_n = sum(1 for r in records if r.is_erythrocyte)
    other_n = total - ery_n
    ids = _sorted_ids(records)
    id_text = "、".join(ids[:5]) + (f" 等 {len(ids)} 个" if len(ids) > 5 else "")
    picked = _pick_hemolysis_examples(records)
    seen_ids: set[str] = set()
    examples: list[str] = []
    for rec in picked:
        text = f"{rec.cell}：{_record_detail(rec)}"
        if rec.peptide_id not in seen_ids:
            seen_ids.add(rec.peptide_id)
            text += f"（{_entry_tag(rec)}）"
        examples.append(text)
    value = (
        f"DBAASP 实验记录 {total} 条（红细胞 {ery_n} 条、其他细胞 {other_n} 条；"
        f"Peptide ID {id_text}）。示例：{'；'.join(examples)}"
    )
    note_parts = [f"示例列 {len(examples)}/{total} 条，完整记录按 Peptide ID 查 DBAASP 原表或本地表"]
    note_parts.append("仅 DBAASP 单源、未与 Hemolytik 交叉验证")
    if table.peptides_path is None:
        note_parts.append("未找到 dbaasp_peptides.csv，条目无名称/端基标注")
    return PropertyItem(
        key=key,
        label=label,
        value=value,
        status="外部数据库",
        applicability=applicability,
        note="；".join(note_parts),
        evidence=[
            Evidence.database(
                f"DBAASP 溶血/细胞毒性表（{table.label}）",
                boundary=_HEM_DB_BOUNDARY,
                confidence="medium",
                note=f"Peptide ID：{'、'.join(ids)}；命中 {total} 条（红细胞 {ery_n}、其他细胞 {other_n}）",
            )
        ],
    )


def build_property_section(
    profile: SequenceProfile,
    risks,
    external: dict[str, Any] | None = None,
    external_status: str = "",
    cyclization: str = "none",
) -> PropertySection:
    items = [
        _solubility_item(profile),
        _stability_item(profile, risks),
        _model_gap_item("toxicity"),
        _model_gap_item("permeability"),
        _hemolysis_db_item(profile, cyclization),
    ]
    section = PropertySection(items=items)
    if external:
        ext_items, model = _external_items(external)
        section.external_model = model
        merged = {item.key: item for item in items}
        for item in ext_items:
            merged[item.key] = item  # 外部模型输出覆盖同键本地条目
        section.items = list(merged.values())
    if external_status:
        section.external_model = (
            (section.external_model + "；") if section.external_model else ""
        ) + external_status
    section.gaps = [
        f"{item.label}：{item.value}"
        for item in section.items
        if item.status in ("未接入", "无记录")
    ]
    section.source_note = (
        "本地启发式为规则来源；外部数据库条目为 DBAASP 实验记录转录（只读、不推算、不判定）；"
        "外部模型条目为模型来源（未经本工具验证）；未接入/无记录条目为数据缺口，不构成安全或放行结论。"
    )
    return section
