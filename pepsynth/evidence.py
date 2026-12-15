"""来源标识（Evidence）。

工具的核心约束：报告里不允许出现没有来源的结论。
七类来源中，``calc``、``external_heuristic`` 与 ``database`` 是在需求文档四类
（规则／模型／文献／人工填写）之外补出来的：

- ``calc``：确定性计算（分子量、电荷、窗口均值）。它既不是规则也不是模型，
  强行归到「规则」会让核心原则失去意义。
- ``external_heuristic``：Peptalyzer、Pangu 这类外部公开但未经验证的启发式。
  必须与本工具自建规则分开，避免「看起来有依据、实则不可解释」。
- ``database``：DBAASP 等外部数据库的原始实验记录转录（只读、不改写、不推算）。
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class EvidenceType(str, Enum):
    CALC = "calc"
    RULE = "rule"
    EXTERNAL_HEURISTIC = "external_heuristic"
    DATABASE = "database"
    MODEL = "model"
    LITERATURE = "literature"
    MANUAL = "manual"


EVIDENCE_LABELS: dict[EvidenceType, str] = {
    EvidenceType.CALC: "计算",
    EvidenceType.RULE: "规则",
    EvidenceType.EXTERNAL_HEURISTIC: "外部启发式",
    EvidenceType.DATABASE: "数据库",
    EvidenceType.MODEL: "模型",
    EvidenceType.LITERATURE: "文献",
    EvidenceType.MANUAL: "人工填写",
}

CONFIDENCE_LABELS: dict[str, str] = {"high": "高", "medium": "中", "low": "低"}


@dataclass
class Evidence:
    type: EvidenceType
    ref: str
    boundary: str = ""
    confidence: str = ""
    note: str = ""

    @property
    def label(self) -> str:
        return EVIDENCE_LABELS[self.type]

    def render(self) -> str:
        parts = [f"{self.label}：{self.ref}"]
        if self.confidence:
            parts.append(f"置信度{CONFIDENCE_LABELS.get(self.confidence, self.confidence)}")
        if self.boundary:
            parts.append(f"边界：{self.boundary}")
        if self.note:
            parts.append(self.note)
        return "；".join(parts)

    # --- 便捷构造 ---

    @classmethod
    def calc(cls, ref: str, boundary: str = "", note: str = "") -> "Evidence":
        return cls(EvidenceType.CALC, ref, boundary, "high", note)

    @classmethod
    def rule(cls, ref: str, boundary: str = "", confidence: str = "medium", note: str = "") -> "Evidence":
        return cls(EvidenceType.RULE, ref, boundary, confidence, note)

    @classmethod
    def external(cls, ref: str, boundary: str = "", note: str = "") -> "Evidence":
        return cls(EvidenceType.EXTERNAL_HEURISTIC, ref, boundary, "low", note)

    @classmethod
    def database(cls, ref: str, boundary: str = "", confidence: str = "medium", note: str = "") -> "Evidence":
        return cls(EvidenceType.DATABASE, ref, boundary, confidence, note)

    @classmethod
    def model(cls, ref: str, boundary: str = "", confidence: str = "low", note: str = "") -> "Evidence":
        return cls(EvidenceType.MODEL, ref, boundary, confidence, note)

    @classmethod
    def literature(cls, ref: str, boundary: str = "", note: str = "") -> "Evidence":
        return cls(EvidenceType.LITERATURE, ref, boundary, "high", note)

    @classmethod
    def manual(cls, ref: str, note: str = "") -> "Evidence":
        return cls(EvidenceType.MANUAL, ref, "", "high", note)


def from_dict(data: dict) -> Evidence:
    return Evidence(
        type=EvidenceType(data["type"]),
        ref=data.get("ref", ""),
        boundary=data.get("boundary", ""),
        confidence=data.get("confidence", ""),
        note=data.get("note", ""),
    )
