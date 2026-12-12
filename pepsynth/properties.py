"""性质预测层（P1）：本地透明启发式 + 外部模型输出合并。

边界（与需求 v2 一致）：
- 本地只给出可解释、带阈值的启发式条目（溶解度倾向、稳定性提示），
  阈值本工具自定，报告中如实标注。
- 毒性、膜通透性等需要训练模型的性质：未接入模型时一律「未知—待验证」，
  不给出无来源数值。
- 外部模型（如 PeptiVerse，Nat Commun 2026：ESM-2/ChemBERTa + 轻量预测器）
  的输出通过 ``--predictions`` JSON 合入，带模型名与「未经本工具验证」边界；
  适用域以模型文档为准。本工具不代替模型推理，也不改写模型输出。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .evidence import Evidence
from .models import PropertyItem, PropertySection, SequenceProfile

PROPERTY_LABELS: dict[str, str] = {
    "solubility": "溶解度",
    "stability": "稳定性",
    "toxicity": "毒性",
    "permeability": "膜通透性",
    "hemolysis": "溶血性",
    "half_life": "半衰期",
    "binding_affinity": "结合亲和力",
    "non_fouling": "抗污损性",
}

# 需要训练模型的条目：无外部输出时必须标「未接入」，不得给数值
MODEL_REQUIRED = ("toxicity", "permeability")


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


def build_property_section(
    profile: SequenceProfile,
    risks,
    external: dict[str, Any] | None = None,
    external_status: str = "",
) -> PropertySection:
    items = [
        _solubility_item(profile),
        _stability_item(profile, risks),
        _model_gap_item("toxicity"),
        _model_gap_item("permeability"),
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
    section.gaps = [f"{item.label}：{item.value}" for item in section.items if item.status == "未接入"]
    section.source_note = (
        "本地启发式为规则来源；外部模型条目为模型来源（未经本工具验证）；"
        "未接入条目为数据缺口，不构成安全或放行结论。"
    )
    return section
