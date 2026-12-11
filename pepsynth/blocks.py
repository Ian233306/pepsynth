"""非天然氨基酸砌块规划（NNAA-Synth 式流程的本地确定性部分）。

流程：SMILES/别名 → RDKit 结构识别（主链类型、手性、侧链官能团）→
Fmoc/tBu-SPPS 兼容的保护基策略 → SPPS 兼容性评分（规则权重见 rules/blocks.yaml）
→ 逆合成路线状态（AiZynthFinder 适配器；未接入时显式标注，不生成猜测路线）。

边界：
- 结构识别是确定性的；保护基映射与评分是启发式规则，报告中带来源与边界。
- 逆合成路线搜索依赖外部独立环境（Python <3.13）与 Zenodo 权重，未接入时
  只输出「未接入—待验证」与接入说明，绝不虚构路线。
- 商业可及性、价格、批次质量不在工具能力内，一律进入待验证项。
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import __version__
from .evidence import Evidence
from .models import Level, to_jsonable
from .rules.loader import load, rules_version


class BlockError(ValueError):
    """砌块输入或环境错误（退出码 2）。"""


@dataclass
class FunctionalGroupHit:
    key: str
    name: str
    count: int
    atoms: list[int]
    spps_weight: int
    note: str


@dataclass
class ProtectionPlan:
    fg_key: str
    fg_name: str
    recommended: str
    alternatives: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    basis: str = ""


@dataclass
class ScoreFactor:
    key: str
    label: str
    weight: int
    note: str


@dataclass
class RouteStatus:
    status: str  # 未接入 / 已运行 / 运行失败
    reason: str = ""
    summary: str = ""
    raw_path: str = ""


@dataclass
class BlockReport:
    tool_version: str
    rules_version: str
    version: int
    supersedes: str | None
    generated_at: str
    slug: str
    input: str
    smiles: str
    formula: str
    mw_monoisotopic: float
    chiral_centers: int
    undefined_centers: int
    backbone: dict[str, Any]
    features: list[FunctionalGroupHit]
    protections: list[ProtectionPlan]
    factors: list[ScoreFactor]
    score: int
    level: Level
    route: RouteStatus
    to_verify: list[str] = field(default_factory=list)
    evidence: list[Evidence] = field(default_factory=list)

    def to_dict(self) -> dict:
        return to_jsonable(self)


def _rdkit_modules():
    try:
        from rdkit import Chem
        from rdkit.Chem import Descriptors, rdMolDescriptors
    except ImportError as exc:  # pragma: no cover - 环境相关
        raise BlockError(
            "RDKit 未安装，无法做砌块结构识别。安装：pip install rdkit（或 pip install -e \".[blocks]\"）"
        ) from exc
    return Chem, Descriptors, rdMolDescriptors


def resolve_smiles(raw: str) -> tuple[str, str | None]:
    """输入可以是 SMILES 或内置别名；返回 (SMILES, 命中的别名)。"""
    text = raw.strip()
    aliases = load("blocks").get("smiles_aliases", {})
    if text in aliases:
        return aliases[text], text
    return text, None


def slugify_block(smiles: str, name: str = "") -> str:
    import hashlib
    import re

    base = (name or "block").strip().lower()
    base = re.sub(r"[^a-z0-9]+", "-", base).strip("-")[:40] or "block"
    digest = hashlib.sha1(smiles.encode("utf-8")).hexdigest()[:6]
    return f"{base}-{digest}"


# 主链识别：N–Cα–C(=O)O 邻接。非 α-氨基酸无此邻接，单独标注。
_BACKBONE_SMARTS = "[#7]~[CX4]~[CX3](=[OX1])[OX1-,OX2H1]"


def _find_backbone(Chem, mol) -> tuple[dict[str, Any], set[int]]:
    pattern = Chem.MolFromSmarts(_BACKBONE_SMARTS)
    matches = mol.GetSubstructMatches(pattern)
    if not matches:
        return (
            {"alpha_amino_acid": False, "non_alpha_reason": "未找到 N–Cα–C(=O)O 邻接"},
            set(),
        )
    n_idx, ca_idx, c_idx = matches[0][0], matches[0][1], matches[0][2]
    heavy = list(mol.GetAtoms())
    backbone = {"alpha_amino_acid": True, "N": n_idx, "CA": ca_idx, "C": c_idx}

    n_atom = mol.GetAtomWithIdx(n_idx)
    ca_atom = mol.GetAtomWithIdx(ca_idx)
    c_atom = mol.GetAtomWithIdx(c_idx)

    # 主链原子集合（含羧基两个氧）
    bb_atoms = {n_idx, ca_idx, c_idx}
    for nb in c_atom.GetNeighbors():
        if nb.GetSymbol() == "O":
            bb_atoms.add(nb.GetIdx())

    # N-烷基化（含 N-甲基）：N 上除 Cα 之外的碳取代
    extra_n = [
        nb.GetIdx()
        for nb in n_atom.GetNeighbors()
        if nb.GetIdx() != ca_idx and nb.GetSymbol() == "C"
    ]
    # α,α-二取代：Cα 除 N 与羧基碳之外还有 ≥1 个重原子取代（合计 ≥2 个非主链取代）
    extra_ca = [
        nb.GetIdx()
        for nb in ca_atom.GetNeighbors()
        if nb.GetIdx() not in (n_idx, c_idx)
    ]

    backbone.update(
        {
            "n_methylated": bool(extra_n),
            "alpha_disubstituted": len(extra_ca) >= 2,
            "sidechain_attachment": extra_ca[0] if len(extra_ca) == 1 else None,
        }
    )
    return backbone, bb_atoms


def _sidechain_atoms(mol, bb_atoms: set[int]) -> set[int]:
    return {atom.GetIdx() for atom in mol.GetAtoms() if atom.GetIdx() not in bb_atoms}


def _ring_detector(mol, sidechain: set[int], kind: str) -> tuple[int, set[int]]:
    """芳香环系判定：imidazole_ring（不稠合、含 2 N 的五元芳环）、
    indole_ring（与六元芳环稠合的五元芳环中的 N）。返回 (命中环数, 涉及原子)。"""
    rings: set[frozenset[int]] = set()
    atoms: set[int] = set()
    ring_info = mol.GetRingInfo()
    for atom in mol.GetAtoms():
        if atom.GetIdx() not in sidechain:
            continue
        if not atom.GetIsAromatic() or atom.GetSymbol() != "N":
            continue
        for ring in ring_info.AtomRings():
            if atom.GetIdx() not in ring or len(ring) != 5:
                continue
            fused = any(mol.GetAtomWithIdx(i).IsInRingSize(6) for i in ring)
            n_count = sum(1 for i in ring if mol.GetAtomWithIdx(i).GetSymbol() == "N")
            if kind == "imidazole_ring" and n_count == 2 and not fused:
                rings.add(frozenset(ring))
                atoms.update(ring)
            elif kind == "indole_ring" and fused:
                rings.add(frozenset(ring))
                atoms.update(ring)
    return len(rings), atoms


def _match_fgs(Chem, mol, sidechain: set[int], library: list[dict]) -> list[FunctionalGroupHit]:
    hits: list[FunctionalGroupHit] = []
    for entry in library:
        detector = entry.get("detector")
        if detector:
            count, matched_atoms = _ring_detector(mol, sidechain, detector)
            if count:
                hits.append(
                    FunctionalGroupHit(
                        key=entry["key"],
                        name=entry["name"],
                        count=count,
                        atoms=sorted(matched_atoms),
                        spps_weight=int(entry.get("spps_weight", 0)),
                        note=str(entry.get("note", "")).strip(),
                    )
                )
            continue
        smarts = Chem.MolFromSmarts(entry["smarts"])
        if smarts is None:  # pragma: no cover - 规则库错误应尽早暴露
            raise RuntimeError(f"blocks.yaml 中 {entry['key']} 的 SMARTS 无法解析")
        matched: set[int] = set()
        matched_atoms: set[int] = set()
        for match in mol.GetSubstructMatches(smarts):
            if all(idx in sidechain for idx in match):
                matched.add(match[0])
                matched_atoms.update(match)
        if matched:
            hits.append(
                FunctionalGroupHit(
                    key=entry["key"],
                    name=entry["name"],
                    count=len(matched),
                    atoms=sorted(matched_atoms),
                    spps_weight=int(entry.get("spps_weight", 0)),
                    note=str(entry.get("note", "")).strip(),
                )
            )
    return hits


def _protection_plans(features: list[FunctionalGroupHit], library: list[dict]) -> list[ProtectionPlan]:
    by_key = {entry["key"]: entry for entry in library}
    plans: list[ProtectionPlan] = []
    for hit in features:
        entry = by_key.get(hit.key)
        if entry is None:
            continue
        prot = entry.get("protection") or {}
        plans.append(
            ProtectionPlan(
                fg_key=hit.key,
                fg_name=hit.name,
                recommended=str(prot.get("recommended", "（规则库未给出）")),
                alternatives=[str(a) for a in prot.get("alternatives", [])],
                notes=[str(n).strip() for n in prot.get("notes", [])],
                basis=str(prot.get("basis", "")).strip(),
            )
        )
    return plans


def _score(backbone: dict, features: list[FunctionalGroupHit], config: dict) -> tuple[int, list[ScoreFactor], Level]:
    factors: list[ScoreFactor] = []
    bb_cfg = config.get("backbone", {})
    if not backbone.get("alpha_amino_acid", True):
        item = bb_cfg.get("non_alpha", {})
        factors.append(
            ScoreFactor("non_alpha", item.get("label", "非 α-氨基酸"), int(item.get("weight", 0)), item.get("note", ""))
        )
    if backbone.get("n_methylated"):
        item = bb_cfg.get("n_methylated", {})
        factors.append(
            ScoreFactor("n_methylated", item.get("label", "N-甲基化"), int(item.get("weight", 0)), item.get("note", ""))
        )
    if backbone.get("alpha_disubstituted"):
        item = bb_cfg.get("alpha_disubstituted", {})
        factors.append(
            ScoreFactor(
                "alpha_disubstituted",
                item.get("label", "α,α-二取代"),
                int(item.get("weight", 0)),
                item.get("note", ""),
            )
        )
    fg_library = {entry["key"]: entry for entry in config.get("functional_groups", [])}
    for hit in features:
        weight = int(fg_library.get(hit.key, {}).get("spps_weight", hit.spps_weight))
        if weight > 0:
            factors.append(ScoreFactor(hit.key, hit.name, weight, hit.note))

    total = sum(f.weight for f in factors)
    thresholds = config.get("thresholds", {})
    high = int(thresholds.get("high", 5))
    medium = int(thresholds.get("medium", 2))
    level = Level.HIGH if total >= high else (Level.MEDIUM if total >= medium else Level.LOW)
    return total, factors, level


def _count_reactions(node: object) -> int:
    if not isinstance(node, dict):
        return 0
    own = 1 if node.get("type") == "reaction" else 0
    return own + sum(_count_reactions(c) for c in node.get("children") or [])


def _summarize_routes(data: object) -> str:
    """aizynthcli 输出为路线树列表（旧版为 {smiles: [路线]}），只做事实统计，不做质量结论。"""
    if isinstance(data, dict):
        routes = [r for rs in data.values() if isinstance(rs, list) for r in rs]
    elif isinstance(data, list):
        routes = data
    else:
        routes = []
    if not routes:
        return "aizynthcli 已运行，但未返回路线；路线质量与可合成性需人工判断，本工具不做自动结论。"
    steps = [_count_reactions(r) for r in routes]
    roots = sum(1 for r in routes if isinstance(r, dict) and r.get("in_stock"))
    return (
        f"aizynthcli 已运行，返回 {len(routes)} 条路线；首条含 {steps[0]} 个反应步，"
        f"最少 {min(steps)} 步、最多 {max(steps)} 步；其中 {roots} 条的目标分子直接命中 stock。"
        "路线质量需人工解读，本工具不做自动结论。"
    )


def _route_status(smiles: str, raw_out: Path | None) -> RouteStatus:
    """AiZynthFinder 适配器：找不到环境或配置时显式标注未接入，不虚构路线。"""
    cli = os.environ.get("PEPSYNTH_AIZYNTHCLI") or shutil.which("aizynthcli")
    config = os.environ.get("PEPSYNTH_AIZYNTH_CONFIG", "")
    if not cli:
        return RouteStatus(
            status="未接入",
            reason=(
                "本机未找到 aizynthcli。AiZynthFinder 4.4.1 要求 Python <3.13，"
                "需独立环境（README「砌块路线」一节给了创建步骤）；"
                "权重与 stock 需从 Zenodo 下载后配置。"
            ),
        )
    if not config or not Path(config).exists():
        return RouteStatus(
            status="未接入",
            reason=(
                f"已找到 {cli}，但未设置 PEPSYNTH_AIZYNTH_CONFIG 指向含策略模型与 stock 的配置文件。"
            ),
        )
    try:
        with tempfile.TemporaryDirectory() as td:
            out_json = Path(td) / "routes.json"
            child_env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
            proc = subprocess.run(
                [cli, "--config", config, "--smiles", smiles, "--output", str(out_json)],
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                env=child_env,
                timeout=180,
            )
            if proc.returncode != 0 or not out_json.exists():
                return RouteStatus(
                    status="运行失败",
                    reason=f"aizynthcli 退出码 {proc.returncode}：{(proc.stderr or '').strip()[:400]}",
                )
            data = json.loads(out_json.read_text(encoding="utf-8"))
            if raw_out is not None:
                raw_out.parent.mkdir(parents=True, exist_ok=True)
                raw_out.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            summary = _summarize_routes(data)
            return RouteStatus(status="已运行", summary=summary, raw_path=str(raw_out) if raw_out else "")
    except (subprocess.TimeoutExpired, json.JSONDecodeError, OSError, ValueError) as exc:
        return RouteStatus(status="运行失败", reason=f"{type(exc).__name__}：{exc}")


def analyze_block(
    raw_input: str,
    *,
    version: int = 1,
    supersedes: str | None = None,
    slug: str = "",
    out_root: Path | None = None,
) -> BlockReport:
    Chem, Descriptors, rdMolDescriptors = _rdkit_modules()
    smiles_in, alias = resolve_smiles(raw_input)
    mol = Chem.MolFromSmiles(smiles_in)
    if mol is None:
        raise BlockError(f"SMILES 无法解析：{smiles_in!r}。请检查括号、价态与电荷。")
    canonical = Chem.MolToSmiles(mol)

    config = load("blocks")
    backbone, bb_atoms = _find_backbone(Chem, mol)
    sidechain = _sidechain_atoms(mol, bb_atoms)
    features = _match_fgs(Chem, mol, sidechain, config.get("functional_groups", []))
    protections = _protection_plans(features, config.get("functional_groups", []))
    score, factors, level = _score(backbone, features, config)

    centers = Chem.FindMolChiralCenters(mol, includeUnassigned=True)
    chiral = sum(1 for _, tag in centers if tag != "?")
    undefined = sum(1 for _, tag in centers if tag == "?")

    raw_out = None
    if out_root is not None and slug:
        raw_out = Path(out_root) / "blocks" / slug / "aizynth_raw.json"
    route = _route_status(canonical, raw_out)

    to_verify = [
        "商业可及性与批次质量（供应商目录、COA）",
        "砌块立体化学确认（SMILES 未指定时按未定义处理）" if undefined else "",
        "实际偶联效率（树脂上模型反应或小试）",
        "保护基与既定工艺的兼容性（与本厂 Fmoc/tBu 体系的交叉验证）",
    ]
    if route.status == "未接入":
        to_verify.append("逆合成路线：接入 AiZynthFinder 后人工评估（工具不生成猜测路线）")
    elif route.status == "已运行":
        to_verify.append("逆合成路线：AiZynthFinder 输出仅为候选，需人工核对反应合理性与原料可及性")
    to_verify = [item for item in to_verify if item]

    evidence = [
        Evidence.calc(
            "RDKit 结构识别（分子式、精确质量、官能团 SMARTS 匹配）",
            boundary="识别结果是确定性计算；官能团判定以规则库 SMARTS 为准，可能漏检罕见基团",
        ),
        Evidence.rule(
            "rules/blocks.yaml（保护基映射与评分权重）",
            boundary="保护基映射为 Fmoc/tBu-SPPS 常规经验规则；评分权重与分档阈值均为本工具自定，非文献标准",
            confidence="low",
        ),
    ]
    if alias:
        evidence.append(Evidence.rule(f"别名 {alias} 展开（rules/blocks.yaml smiles_aliases，未标立体化学）"))
    if route.status == "未接入":
        evidence.append(Evidence.model("AiZynthFinder 路线搜索", boundary=route.reason, confidence="low"))
    elif route.status == "已运行":
        evidence.append(
            Evidence.model(
                "AiZynthFinder 路线搜索（USPTO 扩展策略 + ZINC stock）",
                boundary="模型输出仅为候选路线；反应合理性与原料可及性未经本工具验证，需人工判断",
                confidence="low",
            )
        )
    else:
        evidence.append(Evidence.model("AiZynthFinder 路线搜索", boundary=route.reason, confidence="low"))

    now = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    return BlockReport(
        tool_version=__version__,
        rules_version=rules_version(),
        version=version,
        supersedes=supersedes,
        generated_at=now,
        slug=slug or slugify_block(canonical),
        input=raw_input,
        smiles=canonical,
        formula=rdMolDescriptors.CalcMolFormula(mol),
        mw_monoisotopic=Descriptors.ExactMolWt(mol),
        chiral_centers=chiral,
        undefined_centers=undefined,
        backbone=backbone,
        features=features,
        protections=protections,
        factors=factors,
        score=score,
        level=level,
        route=route,
        to_verify=to_verify,
        evidence=evidence,
    )


def _yaml_str(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def render_block_markdown(report: BlockReport) -> str:
    out: list[str] = [
        "---",
        "kind: building-block",
        f"input: {_yaml_str(report.input)}",
        f"smiles: {_yaml_str(report.smiles)}",
        f"formula: {_yaml_str(report.formula)}",
        f"mw_monoisotopic: {report.mw_monoisotopic:.4f}",
        f"date: {_yaml_str(report.generated_at)}",
        f"tool_version: {_yaml_str(report.tool_version)}",
        f"rules_version: {_yaml_str(report.rules_version)}",
        f"version: {report.version}",
        f"supersedes: {_yaml_str(report.supersedes or '')}",
        f"spps_score: {report.score}",
        f"spps_level: {_yaml_str(report.level.value)}",
        "tags: [peptide, building-block, nnaa]",
        "---",
        "",
        f"# 非天然氨基酸砌块规划 · {report.smiles}",
        "",
        "> 定位：证据工作台。结构识别是确定性计算；保护基策略与评分是启发式规则；",
        "> 逆合成路线接入外部引擎（未接入时显式标注）。商业与工艺结论由人做。",
        "",
        "## 1. 砌块档案",
        "",
        "| 项 | 值 |",
        "| --- | --- |",
        f"| 输入 | `{report.input}` |",
        f"| 规范化 SMILES | `{report.smiles}` |",
        f"| 分子式 | {report.formula} |",
        f"| 精确质量 | {report.mw_monoisotopic:.4f} Da |",
        f"| 手性中心（已标/未标） | {report.chiral_centers} / {report.undefined_centers} |",
        f"| 主链类型 | {'α-氨基酸' if report.backbone.get('alpha_amino_acid', True) else '非 α-氨基酸'} |",
        f"| N-甲基化 | {'是' if report.backbone.get('n_methylated') else '否'} |",
        f"| α,α-二取代 | {'是' if report.backbone.get('alpha_disubstituted') else '否'} |",
        "",
        "## 2. 侧链官能团与保护基策略",
        "",
    ]
    if not report.features:
        out.append("未检出规则库覆盖的侧链官能团。")
        out.append("")
    else:
        out.append("| 官能团 | 数量 | 建议保护 | 备选 |")
        out.append("| --- | --- | --- | --- |")
        plans = {p.fg_key: p for p in report.protections}
        for hit in report.features:
            plan = plans.get(hit.key)
            rec = plan.recommended if plan else "（规则库未给出）"
            alt = "、".join(plan.alternatives) if plan and plan.alternatives else "—"
            out.append(f"| {hit.name} | {hit.count} | {rec} | {alt} |")
        out.append("")
        for plan in report.protections:
            if plan.notes:
                out.append(f"**{plan.fg_name}**")
                out.extend(f"- {n}" for n in plan.notes)
                out.append("")

    out.append("## 3. SPPS 兼容性评分")
    out.append("")
    parts = "、".join(f"{f.label} +{f.weight}" for f in report.factors)
    out.append(f"**{report.score} 分（{parts or '无扣分项'}）→ {report.level.value}**")
    out.append("")
    out.append("> 权重与分档阈值为本工具自定（启发式），非文献或厂商标准。")
    out.append("")
    if report.factors:
        for f in report.factors:
            out.append(f"- {f.label}（+{f.weight}）：{f.note}")
        out.append("")

    out.append("## 4. 逆合成路线（AiZynthFinder）")
    out.append("")
    out.append(f"- 状态：{report.route.status}")
    if report.route.reason:
        out.append(f"- 说明：{report.route.reason}")
    if report.route.summary:
        out.append(f"- 摘要：{report.route.summary}")
    if report.route.raw_path:
        out.append(f"- 原始输出：`{report.route.raw_path}`")
    out.append("")

    out.append("## 5. 待验证")
    out.append("")
    out.extend(f"- {item}" for item in report.to_verify)
    out.append("")

    out.append("## 6. 来源")
    out.append("")
    out.extend(f"- {e.render()}" for e in report.evidence)
    out.append("")
    return "\n".join(out)


def render_block_json(report: BlockReport) -> dict:
    return report.to_dict()
