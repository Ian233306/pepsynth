"""数据模型 schema：序列 / 修饰 / 风险项 / 策略 / 维度 / 证据 / 人工填写 / 报告。

对应需求文档第 7 节要求的数据模型，也是 Markdown 与 JSON 导出的共同结构，
两个格式字段一致。
"""

from __future__ import annotations

from dataclasses import dataclass, field, fields, is_dataclass
from enum import Enum
from typing import Any

from .evidence import Evidence


class Level(str, Enum):
    HIGH = "高"
    MEDIUM = "中"
    LOW = "低"
    UNKNOWN = "未知"


UNKNOWN_MARK = "未知—待验证"


def to_jsonable(obj: Any) -> Any:
    if isinstance(obj, Enum):
        return obj.value
    if is_dataclass(obj) and not isinstance(obj, type):
        return {f.name: to_jsonable(getattr(obj, f.name)) for f in fields(obj)}
    if isinstance(obj, dict):
        return {str(k): to_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple, set)):
        return [to_jsonable(v) for v in obj]
    return obj


# --------------------------------------------------------------------------
# 序列与修饰
# --------------------------------------------------------------------------


@dataclass
class Residue:
    pos: int  # 1-based
    aa: str  # 单字母；非天然残基为 X
    alias: str | None = None  # 非天然残基别名，如 Aib / D-Ala
    mods: list[str] = field(default_factory=list)

    @property
    def label(self) -> str:
        base = self.alias or self.aa
        return base + "".join(f"[{m}]" for m in self.mods)

    @property
    def is_non_natural(self) -> bool:
        return self.aa == "X"


@dataclass
class SequenceProfile:
    """规范化序列档案（US-1 的输出）。"""

    input_raw: str
    proforma: str
    stripped_sequence: str
    residues: list[Residue]
    nterm_mods: list[str]
    cterm_mods: list[str]
    length: int

    mw_monoisotopic: float | None = None
    mw_average: float | None = None
    formula: str | None = None

    net_charge: float | None = None
    charge_ph: float = 7.0
    charge_basis: str = ""
    charge_not_counted: list[str] = field(default_factory=list)

    n_term_form: str = "unknown"  # free / blocked / unknown
    c_term_form: str = "unknown"  # acid / amide / ester / unknown

    gravy: float | None = None
    hydrophobic_fraction: float | None = None
    hydrophobic_windows: list[float | None] = field(default_factory=list)
    window_size: int = 5
    beta_sheet_score: float | None = None
    beta_strand_score: float | None = None
    alpha_helix_score: float | None = None
    instability_index: float | None = None
    pI: float | None = None

    non_natural: list[int] = field(default_factory=list)
    unsupported: list[str] = field(default_factory=list)
    unknowns: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def residue(self, pos: int) -> Residue:
        return self.residues[pos - 1]

    def positions_of(self, letters: str) -> list[int]:
        return [r.pos for r in self.residues if r.aa in letters]

    def label_at(self, pos: int) -> str:
        return self.residues[pos - 1].label


# --------------------------------------------------------------------------
# 缩合试剂 / 溶剂溶胀建议
# --------------------------------------------------------------------------


@dataclass
class CouplingAdvice:
    """缩合试剂场景建议（规则库转录，verified=false 未经核验）。"""

    key: str
    scenario: str
    name: str
    matched_by: str
    matched_risks: list[str] = field(default_factory=list)
    first_choice: str = ""
    alternatives: list[str] = field(default_factory=list)
    rationale: str = ""
    literature: list[str] = field(default_factory=list)
    verified: bool = False
    to_verify: list[str] = field(default_factory=list)


@dataclass
class SwellingAdvice:
    """树脂溶胀与溶剂体系建议（规则库转录，verified=false 未经核验）。"""

    key: str
    resin_family: str
    name: str
    matched_strategies: list[str] = field(default_factory=list)
    resins: str = ""
    swelling: str = ""
    coupling_solvent: str = ""
    notes: list[str] = field(default_factory=list)
    literature: list[str] = field(default_factory=list)
    verified: bool = False
    to_verify: list[str] = field(default_factory=list)


# --------------------------------------------------------------------------
# 机理
# --------------------------------------------------------------------------


@dataclass
class Mechanism:
    key: str
    name: str
    triggers: list[str]
    description: str
    pathway: str
    suppression: list[str]
    references: list[str] = field(default_factory=list)
    references_verified: bool = False
    status: str = "已收录"  # 已收录 / 未收录


@dataclass
class MechanismRef:
    """报告中引用的机理条目；未收录时 status=未收录 且不得给出机理描述。"""

    key: str
    name: str
    status: str
    description: str = ""
    pathway: str = ""
    suppression: list[str] = field(default_factory=list)
    references: list[str] = field(default_factory=list)
    references_verified: bool = False
    verification_note: str = ""
    triggered_by: list[str] = field(default_factory=list)
    related_risks: list[str] = field(default_factory=list)
    related_dimensions: list[str] = field(default_factory=list)
    manual_notes: list[str] = field(default_factory=list)
    diagram_file: str = ""  # 规则库内相对路径，如 diagrams/aspartimide.svg
    diagram_caption: str = ""
    diagram_reviewed: bool = False
    diagram_reviewed_by: str = ""
    diagram_reviewed_on: str = ""
    diagram_note: str = ""


# --------------------------------------------------------------------------
# 风险项
# --------------------------------------------------------------------------


@dataclass
class RiskItem:
    id: str
    category: str
    title: str
    level: Level
    positions: list[int]
    description: str
    countermeasures: list[str] = field(default_factory=list)
    mechanism_keys: list[str] = field(default_factory=list)
    evidence: list[Evidence] = field(default_factory=list)
    to_verify: list[str] = field(default_factory=list)
    note: str = ""


# --------------------------------------------------------------------------
# 策略
# --------------------------------------------------------------------------


@dataclass
class Strategy:
    id: str
    name: str
    method: str
    resin_linker: str
    protection: str
    fragmentation: str
    coupling_plan: str
    rationale: str
    resin_family: list[str] = field(default_factory=list)
    recommended: bool = True
    caveats: list[str] = field(default_factory=list)
    evidence: list[Evidence] = field(default_factory=list)
    to_verify: list[str] = field(default_factory=list)


# --------------------------------------------------------------------------
# 工业困难点维度
# --------------------------------------------------------------------------


@dataclass
class DimensionResult:
    key: str
    name: str
    level: Level
    auto_items: list[str] = field(default_factory=list)
    manual_items: list[str] = field(default_factory=list)
    to_verify: list[str] = field(default_factory=list)
    evidence: list[Evidence] = field(default_factory=list)
    note: str = ""


# --------------------------------------------------------------------------
# 人工填写层
# --------------------------------------------------------------------------


@dataclass
class ManualEntry:
    """人工填写/覆写记录。重新生成时合入报告并保留痕迹，不覆盖历史。"""

    target: str  # risk / dimension / profile
    key: str
    field: str
    value: str
    author: str = ""
    date: str = ""
    note: str = ""

    def evidence(self) -> Evidence:
        who = self.author or "未署名"
        when = self.date or "未注明日期"
        return Evidence.manual(f"{who} · {when}", self.note)


# --------------------------------------------------------------------------
# 分析上下文（用户提供的工艺输入）
# --------------------------------------------------------------------------


@dataclass
class AnalysisContext:
    """用户提供的工艺上下文。工具不猜测这些值，缺省即视为未知。"""

    ph: float = 7.0
    cyclization: str = "none"  # none / head-to-tail / sidechain / disulfide / staple / diaryl-ether / triazole / thioether
    labels: list[str] = field(default_factory=list)  # "NAME" 仅记录说明；"NAME@SITE" 绘制连接结构（SITE=N 或残基位置）
    disulfides: list[str] = field(default_factory=list)  # 二硫键配对 "i-j"（两个未修饰 Cys 位置）
    lactams: list[str] = field(default_factory=list)  # 内酰胺配对 "i-j"（侧链-侧链）/ "N-j" / "i-C"（侧链-主链）
    protected: str = "none"  # none / rules/depiction.yaml protected_forms 键（含 variant_of 展开的变体）
    staples: list[str] = field(default_factory=list)  # 订书肽配对 "i-j"（两个未修饰 S5/R8 残基）
    diaryl_ethers: list[str] = field(default_factory=list)  # 二芳基醚配对 "i-j"（未修饰 3-I-Tyr 与 Tyr）
    protections: list[str] = field(default_factory=list)  # 覆盖保护基 "TARGET=GROUP"（需 --protected 基础形式）
    metals: list[str] = field(default_factory=list)  # 金属螯合 "ELEMENT[@TARGET]"（绑定 chelators 表中的螯合剂标记 DOTA/NOTA/EDTA/NTA/TETA）
    salts: list[str] = field(default_factory=list)  # 盐形式 "NAME:COUNT"（酸加成盐，中性计量加合物）
    triazoles: list[str] = field(default_factory=list)  # 三唑环化配对 "SITE1-SITE2"（Azide 标记 + Alkyne 标记）
    thioethers: list[str] = field(default_factory=list)  # 硫醚环化配对 "SITE1-SITE2"（Maleimide 标记 + 未修饰 Cys）
    overlay: str = ""  # 用户自定义模板 overlay YAML 路径（只增不改；条目标注未经内置核验）
    target_mass_mg: float | None = None
    resin_loading_mmol_g: float | None = None
    excess_equiv: float | None = None
    axial_water: int = 0  # 每个金属螯合中心的轴向水分子数（0–4，显式声明）
    counterions: list[str] = field(default_factory=list)  # 平衡金属螯合物净电荷的反离子 "NAME:COUNT"
    protonations: list[str] = field(default_factory=list)  # 显式质子化位点 "N" 或 "[前缀]位置"（须配合一元酸 --salt）
    resin: str = ""  # 树脂结合态连接子键（wang / 2-ctc / rink-amide；空表示无）

    def missing_scale_inputs(self) -> list[str]:
        missing = []
        if self.target_mass_mg is None:
            missing.append("目标产量（mg）")
        if self.resin_loading_mmol_g is None:
            missing.append("树脂载量（mmol/g）")
        if self.excess_equiv is None:
            missing.append("每步氨基酸过量倍数（equiv）")
        return missing


# --------------------------------------------------------------------------
# 性质预测（P1）
# --------------------------------------------------------------------------


@dataclass
class PropertyItem:
    key: str
    label: str
    value: str
    status: str  # 本地启发式 / 外部模型 / 外部数据库 / 无记录 / 不适用 / 未接入
    applicability: str = ""
    note: str = ""
    evidence: list[Evidence] = field(default_factory=list)


@dataclass
class PropertySection:
    items: list[PropertyItem] = field(default_factory=list)
    external_model: str = ""
    gaps: list[str] = field(default_factory=list)
    source_note: str = ""


@dataclass
class StructureDepiction:
    """整肽二维结构式：由内置残基/修饰模板拼接（可叠加显式结构变化/保护形式）后经 RDKit 绘制。"""

    status: str = "未渲染"  # 已渲染 / 未渲染
    proforma: str = ""
    length: int = 0
    hill_formula: str = ""
    mono_mass: float | None = None
    avg_mass: float | None = None
    formal_charge: int = 0
    smiles: str = ""
    template_version: str = ""
    source: str = ""
    reason: str = ""  # 未渲染原因
    unresolved: list[dict] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    svg: str = ""  # 落盘时写入 assets/v{N}/structure.svg，不进 JSON 正文
    form: str = "线性前体"  # 结构形式：线性前体 / 头尾成环 / 二硫键 / 侧链内酰胺 / 标记/偶联物 / Fmoc/tBu 等保护形式…
    formula_delta: str = ""  # 相对线性前体的分子式变化说明（空表示无变化）
    conformer: dict | None = None  # 三维构象元数据（仅 --conformer-3d 时生成）
    sdf: str = ""  # 三维构象 SDF 正文，落盘时写入 assets/v{N}/structure_3d.sdf，不进 JSON 正文
    molblock: str = ""  # 二维坐标 molblock（残基锚点带 alias 单字母），供画板载入；不进 JSON 正文
    metadata: list[dict] = field(default_factory=list)  # 实际用到的保护基/金属的证据元数据（已核实→conclusion；未核实→待验证）
    to_verify: list[str] = field(default_factory=list)  # 未核实元数据生成的待验证项（已人工签署的移出）
    overlay: dict | None = None  # 模板 overlay 信息 {file, name, version}（未使用为 None）
    custom_templates: list[dict] = field(default_factory=list)  # 实际用到的自定义模板 [{kind, key, source}]


# --------------------------------------------------------------------------
# 报告
# --------------------------------------------------------------------------


@dataclass
class Report:
    tool_version: str
    rules_version: str
    report_version: int
    generated_at: str
    slug: str
    supersedes: str | None
    context: AnalysisContext
    profile: SequenceProfile
    risks: list[RiskItem]
    strategies: list[Strategy]
    dimensions: list[DimensionResult]
    mechanisms: list[MechanismRef]
    manual_entries: list[ManualEntry] = field(default_factory=list)
    properties: PropertySection = field(default_factory=PropertySection)
    structure: StructureDepiction = field(default_factory=StructureDepiction)
    coupling_advice: list["CouplingAdvice"] = field(default_factory=list)
    swelling_advice: list["SwellingAdvice"] = field(default_factory=list)

    def counts(self) -> dict[str, int]:
        return {
            "risk_count": len(self.risks),
            "strategy_count": len(self.strategies),
            "dimension_count": len(self.dimensions),
            "to_verify_count": self.to_verify_count(),
            "unknown_count": sum(1 for d in self.dimensions if d.level is Level.UNKNOWN),
        }

    def to_verify_count(self) -> int:
        n = len(self.profile.unknowns)
        n += sum(len(r.to_verify) for r in self.risks)
        n += sum(len(d.to_verify) for d in self.dimensions)
        n += sum(len(s.to_verify) for s in self.strategies)
        n += len(self.properties.gaps)
        n += len(self.structure.to_verify)
        n += sum(len(c.to_verify) for c in self.coupling_advice)
        n += sum(len(s.to_verify) for s in self.swelling_advice)
        return n

    def to_dict(self) -> dict:
        return to_jsonable(self)
