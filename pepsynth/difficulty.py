"""外部难度分级（Pangu Peptide Feasibility Checker 公开权重）。

这套权重来自厂商公开页面，属于**外部启发式**：权重本身公开，但满分与分档阈值
并未公开，因此本模块的分档阈值是本工具自定的，报告中必须如实标注，
不得与本工具自建规则或文献实证混同。
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .evidence import Evidence
from .models import Level, SequenceProfile
from .physchem import HYDROPHOBIC_RESIDUES

# 厂商页面公开的权重
WEIGHT_LENGTH_OVER_40 = 25
WEIGHT_HYDROPHOBIC_OVER_50 = 20
WEIGHT_ASP_GLY = 15
WEIGHT_MET_TRP = 3
WEIGHT_CYS = 4

# 本工具自定的分档阈值（Pangu 未公开）
GRADE_HIGH = 40
GRADE_MEDIUM = 20


@dataclass
class DifficultyScore:
    score: int
    contributions: list[tuple[str, int]] = field(default_factory=list)
    grade: Level = Level.LOW
    evidence: list[Evidence] = field(default_factory=list)

    def render(self) -> str:
        parts = "、".join(f"{label} +{value}" for label, value in self.contributions)
        return f"{self.score} 分（{parts or '无命中项'}）→ {self.grade.value}"


def external_difficulty(profile: SequenceProfile) -> DifficultyScore:
    contributions: list[tuple[str, int]] = []

    if profile.length > 40:
        contributions.append((f"长度 {profile.length} > 40", WEIGHT_LENGTH_OVER_40))

    fraction = profile.hydrophobic_fraction
    if fraction is not None and fraction > 0.5:
        contributions.append(
            (f"疏水残基占比 {fraction:.0%} > 50%（按 {'/'.join(HYDROPHOBIC_RESIDUES)} 计）", WEIGHT_HYDROPHOBIC_OVER_50)
        )

    if "DG" in profile.stripped_sequence:
        contributions.append(("含 Asp-Gly", WEIGHT_ASP_GLY))

    if set("MW") & set(profile.stripped_sequence):
        contributions.append(("含 Met/Trp", WEIGHT_MET_TRP))

    if "C" in profile.stripped_sequence:
        contributions.append(("含 Cys", WEIGHT_CYS))

    score = sum(value for _, value in contributions)
    if score >= GRADE_HIGH:
        grade = Level.HIGH
    elif score >= GRADE_MEDIUM:
        grade = Level.MEDIUM
    else:
        grade = Level.LOW

    evidence = [
        Evidence.external(
            "Pangu Peptide Feasibility Checker 公开权重（厂商页面）",
            boundary=(
                f"权重公开，但满分与分档阈值未公开；本工具自定分档：≥{GRADE_HIGH} 高、"
                f"{GRADE_MEDIUM}–{GRADE_HIGH - 1} 中、<{GRADE_MEDIUM} 低。"
                "商业引流工具的简化启发式，不构成验证结论。"
            ),
        )
    ]
    return DifficultyScore(score=score, contributions=contributions, grade=grade, evidence=evidence)
