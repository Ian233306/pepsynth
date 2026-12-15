"""整肽二维结构式渲染：ProForma 序列 → 残基/修饰结构模板 → RDKit 布局 → SVG / PNG / SDF(3D)。

证据工作台原则：
- 只绘制结构模板（rules/depiction.yaml）明确收录的残基、侧链修饰与端基修饰；
  ``X[Formula:...]``（只有元素组成）、未收录修饰、同一位点多修饰等一律拒绝渲染并
  逐项说明原因，不猜测结构。
- 默认只画线性前体；只有显式给出选项时才叠加结构变化：头尾成环（cyclization=head-to-tail）、
  二硫键（disulfides，需指定两个 Cys 位点）、侧链内酰胺（lactams，需指定胺基残基-羧基残基）、
  标记/偶联物（labels，写 NAME@SITE 才绘制）、保护形式（protected：fmoc-tbu、fmoc-tbu-pmc、
  fmoc-tbu-acm、boc-bzl）。
  未给出位点/配对时不猜测，只记为说明；冲突或不支持的组合拒绝渲染。
- 闭环校验：绘制结构的 Hill 分子式必须与内置 ProForma 解析完全一致、单同位素质量差
  ≤ 0.005 Da；有结构变化或保护形式时，与「线性前体档案 + 变化量/保护基净增量」的
  期望值比较，不一致则拒绝输出。
- 立体化学：天然 L 型与 D-型别名显式指定；模板中任一残基/修饰若含未指定手性中心
  （例如来自 blocks.yaml 的非天然别名、甲硫氨酸亚砜的硫），逐条警告，不宣称特定异构体。
- 三维构象（SDF）由 RDKit ETKDGv3 + MMFF94（回退 UFF）生成：默认单一低能构象，只作展示，
  不代表构象系综；给出 --conformer-ensemble N（1–20）时生成多构象系综并按对齐 RMSD 去重，
  仍属有限采样（非穷举、未做 Boltzmann 加权），不代表真实溶液构象分布。生成失败如实记录
  「未生成」，不编造结构。
"""

from __future__ import annotations

import functools
import re
from dataclasses import dataclass, field
from typing import Any

from .models import AnalysisContext, Residue, StructureDepiction
from .parsing import ParsedSequence, composition_masses, parse_sequence, render_formula
from .residues import NON_NATURAL
from .rules.loader import load

DEPICTION_SOURCE = "pepsynth/rules/depiction.yaml"
DEPICTION_TEMPLATES = "depiction"
MASS_TOLERANCE = 0.005

PX_PER_ANGSTROM = 32.0
CANVAS_PADDING = 48
MIN_WIDTH = 560
MIN_HEIGHT = 280
MAX_SIDE = 8000

CONFORMER_SEED = 0xF00D
MAX_CONFORMER_ENSEMBLE = 20
ENSEMBLE_RMSD_THRESHOLD = 0.5

_KIND_LABEL = {
    "natural": "天然残基模板",
    "d": "D-型残基模板",
    "alias": "非天然残基模板",
    "sidechain": "侧链修饰模板",
}

_CYCLIZATION_CHOICES = ("none", "head-to-tail", "sidechain", "disulfide")
_PAIR_RE = re.compile(r"^(\d+)\s*[-–—]\s*(\d+)$")
_SITE_RE = re.compile(r"^([A-Za-z][A-Za-z-]*)?(\d+)$")
_H2O_COUNTS = {"H": 2, "O": 1}
_H2_COUNTS = {"H": 2}


class DepictionError(ValueError):
    """整肽二维结构式无法渲染（未收录模板 / 仅元素组成 / 模板校验失败 / RDKit 缺失 / 结构选项冲突）。"""

    def __init__(self, message: str, unresolved: list[dict] | None = None):
        super().__init__(message)
        self.unresolved = list(unresolved or [])


def _rdkit():
    try:
        from rdkit import Chem
        from rdkit.Chem import Descriptors, rdCoordGen, rdDepictor, rdMolDescriptors
        from rdkit.Chem.Draw import rdMolDraw2D
    except ImportError as exc:  # pragma: no cover - 环境相关
        raise DepictionError(
            "RDKit 未安装，无法渲染整肽二维结构式。安装：pip install rdkit（或 pip install -e \".[draw]\"）"
        ) from exc
    return Chem, rdDepictor, rdCoordGen, rdMolDescriptors, Descriptors, rdMolDraw2D


def _templates() -> dict[str, Any]:
    return load(DEPICTION_TEMPLATES)


def _label_spec(entry: Any, name: str) -> dict[str, str]:
    if isinstance(entry, dict):
        smiles = str(entry.get("smiles", "")).strip()
        reactive = str(entry.get("reactive", "carboxyl") or "carboxyl").strip()
        source = str(entry.get("source", "") or "")
    else:
        smiles = str(entry).strip()
        reactive = "carboxyl"
        source = ""
    if not smiles or reactive not in ("carboxyl", "isothiocyanate"):
        raise DepictionError(
            f"内部错误：标记/偶联物模板 {name} 定义不完整（需要 smiles 与 reactive=carboxyl|isothiocyanate）"
        )
    return {"smiles": smiles, "reactive": reactive, "source": source}


def _label_link_note(name: str, labels_tpl: dict[str, Any], where: str) -> str:
    reactive = _label_spec(labels_tpl[name], name)["reactive"]
    joiner = " " if where[:1].isascii() and where[:1].isalnum() else ""
    if reactive == "isothiocyanate":
        return f"标记/偶联物：{name} 经硫脲键连接至{joiner}{where}（伯胺与异硫氰酸酯加成，不脱去小分子）。"
    return f"标记/偶联物：{name} 经酰胺键连接至{joiner}{where}（脱去 H2O）。"


def depiction_template_version() -> str:
    return str(_templates().get("version", "?"))


# D-型别名（D-A / D-Ala …）→ 天然残基单字母，供查 d_units。
D_ALIAS_TO_AA: dict[str, str] = {
    entry.alias: entry.base_aa
    for entry in NON_NATURAL.values()
    if entry.category == "D-构型"
}


@dataclass(frozen=True)
class DepictOptions:
    """整肽绘制的附加结构选项；默认只画线性前体（不猜测任何成环/标记/保护）。"""

    cyclization: str = "none"  # none / head-to-tail / sidechain / disulfide
    disulfides: tuple[str, ...] = ()  # 二硫键配对 "i-j"（两个未修饰 Cys 的 1-based 位置）
    lactams: tuple[str, ...] = ()  # 侧链内酰胺配对 "i-j"（胺基残基-羧基残基）
    labels: tuple[str, ...] = ()  # "NAME"（仅说明）或 "NAME@SITE"（SITE=N 或残基位置，如 K4 / 4）
    protected: str = "none"  # none / protected_forms 键（如 fmoc-tbu）


def options_from_context(ctx: AnalysisContext) -> DepictOptions:
    """把分析上下文中的成环/标记/保护字段转成绘制选项。"""
    return _normalize_options(
        DepictOptions(
            cyclization=str(getattr(ctx, "cyclization", "") or "none"),
            disulfides=tuple(getattr(ctx, "disulfides", ()) or ()),
            lactams=tuple(getattr(ctx, "lactams", ()) or ()),
            labels=tuple(getattr(ctx, "labels", ()) or ()),
            protected=str(getattr(ctx, "protected", "") or "none"),
        )
    )


def _normalize_options(options: DepictOptions | None) -> DepictOptions:
    if options is None:
        return DepictOptions()

    def _clean(values: tuple[str, ...] | list[str]) -> tuple[str, ...]:
        return tuple(str(v).strip() for v in values if str(v).strip())

    return DepictOptions(
        cyclization=(str(options.cyclization or "none")).strip() or "none",
        disulfides=_clean(options.disulfides),
        lactams=_clean(options.lactams),
        labels=_clean(options.labels),
        protected=(str(options.protected or "none")).strip() or "none",
    )


@dataclass
class _Plan:
    parsed: ParsedSequence
    options: DepictOptions = field(default_factory=DepictOptions)
    prefix: str = ""
    suffix: str = ""
    units: list[tuple[Residue, str, str]] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    unresolved: list[dict] = field(default_factory=list)
    # 结构变化（仅显式选项才会置位）
    head_to_tail: bool = False
    disulfide_pairs: list[tuple[int, int]] = field(default_factory=list)
    lactam_pairs: list[tuple[int, int]] = field(default_factory=list)  # (胺基位置, 羧基位置)
    site_labels: list[tuple[str, str, int | None, str]] = field(default_factory=list)  # (名称, nterm/sidechain, 位置, 原始写法)
    protected_form: dict[str, Any] | None = None
    protected_groups: list[str] = field(default_factory=list)  # 与 units 对应的侧链保护基名


def _unresolved(pos: int | None, label: str, reason: str) -> dict:
    return {"pos": pos, "label": label, "reason": reason}


def _parse_pair(raw: str) -> tuple[int, int] | None:
    match = _PAIR_RE.match(raw.strip())
    if not match:
        return None
    return int(match.group(1)), int(match.group(2))


def _is_cys(r: Residue) -> bool:
    if r.mods:
        return False
    if r.alias:
        return D_ALIAS_TO_AA.get(r.alias) == "C"
    return r.aa == "C"


def _is_amine_donor(r: Residue) -> bool:
    """侧链伯胺供体：Lys（含 D-Lys）、Orn / Dab / Dap，且不带修饰。"""
    if r.mods:
        return False
    if r.alias:
        if r.alias in ("Orn", "Dab", "Dap"):
            return True
        return D_ALIAS_TO_AA.get(r.alias) == "K"
    return r.aa == "K"


def _is_carboxyl_acceptor(r: Residue) -> bool:
    """侧链羧基受体：Asp / Glu（含 D-Asp / D-Glu），且不带修饰。"""
    if r.mods:
        return False
    if r.alias:
        return D_ALIAS_TO_AA.get(r.alias) in ("D", "E")
    return r.aa in ("D", "E")


def _resolve(parsed: ParsedSequence, options: DepictOptions | None = None) -> _Plan:
    opts = _normalize_options(options)
    tpl = _templates()
    natural = tpl["natural_units"]
    d_units = tpl["d_units"]
    aliases = tpl["alias_units"]
    sidechain = tpl["sidechain_units"]
    sidechain_notes = tpl.get("sidechain_notes") or {}
    nterm_prefixes = tpl["nterm_prefixes"]
    nterm_notes = tpl.get("nterm_notes") or {}
    cterm_suffixes = tpl["cterm_suffixes"]
    cterm_notes = tpl.get("cterm_notes") or {}
    labels_tpl = tpl.get("labels") or {}
    label_notes = tpl.get("label_notes") or {}
    protected_forms = tpl.get("protected_forms") or {}

    plan = _Plan(parsed=parsed, options=opts, suffix="O", notes=list(parsed.notes))
    for item in parsed.unsupported:
        plan.unresolved.append(_unresolved(None, "", f"序列含未支持项：{item}"))

    # ---- 保护形式 ----
    pform: dict[str, Any] | None = None
    if opts.protected not in ("", "none"):
        pform = protected_forms.get(opts.protected)
        if pform is None:
            available = "、".join(["none", *protected_forms])
            plan.unresolved.append(
                _unresolved(
                    None,
                    f"--protected {opts.protected}",
                    f"未内置保护形式 {opts.protected}（可选：{available}）",
                )
            )
        else:
            plan.protected_form = pform
            plan.notes.append(
                f"保护形式：{pform['name']}（{pform.get('description', '')}）。仅表示保护前体结构，非最终产物。"
            )
            for note in pform.get("notes") or []:
                plan.notes.append(str(note))

    # ---- N 端 ----
    if pform is not None:
        if parsed.nterm_mods:
            label = "".join(f"[{m}]" for m in parsed.nterm_mods)
            plan.unresolved.append(
                _unresolved(
                    None,
                    label + "-",
                    f"保护形式 {pform['name']} 自带 N 端 {pform.get('nterm_group', '保护基')}，与 N 端修饰冲突",
                )
            )
        else:
            plan.prefix = str(pform["nterm_prefix"])
    elif len(parsed.nterm_mods) > 1:
        label = "".join(f"[{m}]" for m in parsed.nterm_mods)
        plan.unresolved.append(_unresolved(None, label + "-", "N 端有多个修饰，未内置组合结构模板"))
    elif parsed.nterm_mods:
        mod = parsed.nterm_mods[0]
        if mod in nterm_prefixes:
            plan.prefix = nterm_prefixes[mod]
            if mod in nterm_notes:
                plan.notes.append(f"N 端 [{mod}]：{nterm_notes[mod]}")
        else:
            plan.unresolved.append(
                _unresolved(None, f"[{mod}]-", f"未内置 N 端修饰 [{mod}] 的二维结构模板（不猜测结构）")
            )

    # ---- C 端 ----
    if len(parsed.cterm_mods) > 1:
        label = "".join(f"[{m}]" for m in parsed.cterm_mods)
        plan.unresolved.append(_unresolved(None, "-" + label, "C 端有多个修饰，未内置组合结构模板"))
    elif parsed.cterm_mods:
        mod = parsed.cterm_mods[0]
        if mod in cterm_suffixes:
            plan.suffix = cterm_suffixes[mod]
            if mod in cterm_notes:
                plan.notes.append(f"C 端 [{mod}]：{cterm_notes[mod]}")
        else:
            plan.unresolved.append(
                _unresolved(None, f"-[{mod}]", f"未内置 C 端修饰 [{mod}] 的二维结构模板（不猜测结构）")
            )
    elif pform is not None:
        plan.suffix = str(pform.get("cterm_suffix", "O"))

    # ---- 残基 ----
    p_natural_units = (pform.get("natural_units") or {}) if pform else {}
    p_natural_groups = (pform.get("natural_groups") or {}) if pform else {}
    p_d_units = (pform.get("d_units") or {}) if pform else {}
    p_d_groups = (pform.get("d_groups") or {}) if pform else {}
    p_alias_units = (pform.get("alias_units") or {}) if pform else {}
    p_alias_groups = (pform.get("alias_groups") or {}) if pform else {}
    p_name = pform["name"] if pform else ""

    for r in parsed.residues:
        if r.alias:
            if r.mods:
                mods_txt = "、".join(r.mods)
                if pform is not None:
                    reason = f"保护形式 {p_name} 未内置「{r.label}」加额外修饰（{mods_txt}）的组合模板，不猜测结构"
                else:
                    reason = f"非天然残基还带有额外修饰（{mods_txt}），未内置组合结构模板"
                plan.unresolved.append(_unresolved(r.pos, r.label, reason))
            elif r.alias in D_ALIAS_TO_AA and D_ALIAS_TO_AA[r.alias] in d_units:
                base = D_ALIAS_TO_AA[r.alias]
                if pform is not None:
                    unit = p_d_units.get(base)
                    if unit is None:
                        plan.unresolved.append(
                            _unresolved(r.pos, r.label, f"保护形式 {p_name} 未内置 {r.label} 的保护单元模板")
                        )
                    else:
                        plan.units.append((r, unit, "d"))
                        grp = p_d_groups.get(base)
                        if grp:
                            plan.protected_groups.append(str(grp))
                else:
                    plan.units.append((r, d_units[base], "d"))
            elif r.alias in aliases:
                if pform is not None:
                    unit = p_alias_units.get(r.alias)
                    if unit is None:
                        plan.unresolved.append(
                            _unresolved(r.pos, r.label, f"保护形式 {p_name} 未内置 {r.label} 的保护单元模板")
                        )
                    else:
                        plan.units.append((r, unit, "alias"))
                        grp = p_alias_groups.get(r.alias)
                        if grp:
                            plan.protected_groups.append(str(grp))
                else:
                    plan.units.append((r, aliases[r.alias], "alias"))
            else:
                plan.unresolved.append(_unresolved(r.pos, r.label, f"别名 {r.alias} 没有可用的结构模板"))
            continue
        aa = r.aa
        if aa == "X":
            if len(r.mods) == 1 and r.mods[0].startswith("Formula:"):
                reason = (
                    f"仅有元素组成 [{r.mods[0]}]，不含连接方式与立体化学信息（同分异构体无法区分），"
                    "不能据此画二维结构；内置非天然残基请用 X[Aib] 等别名写法"
                )
            else:
                reason = "非天然残基缺少可用的结构模板"
            plan.unresolved.append(_unresolved(r.pos, r.label, reason))
        elif aa in natural:
            if not r.mods:
                if pform is not None:
                    unit = p_natural_units.get(aa)
                    if unit is None:
                        plan.unresolved.append(
                            _unresolved(r.pos, r.label, f"保护形式 {p_name} 未内置 {r.label} 的保护单元模板")
                        )
                    else:
                        plan.units.append((r, unit, "natural"))
                        grp = p_natural_groups.get(aa)
                        if grp:
                            plan.protected_groups.append(str(grp))
                else:
                    plan.units.append((r, natural[aa], "natural"))
            elif len(r.mods) == 1 and f"{aa}:{r.mods[0]}" in sidechain:
                key = f"{aa}:{r.mods[0]}"
                if pform is not None:
                    plan.unresolved.append(
                        _unresolved(
                            r.pos,
                            r.label,
                            f"保护形式 {p_name} 未内置侧链修饰 {aa}[{r.mods[0]}] 的保护模板（不猜测保护基位置）",
                        )
                    )
                else:
                    plan.units.append((r, sidechain[key], "sidechain"))
                    if key in sidechain_notes:
                        plan.notes.append(f"位置 {r.pos} {r.label}：{sidechain_notes[key]}")
            elif len(r.mods) > 1:
                plan.unresolved.append(
                    _unresolved(
                        r.pos,
                        r.label,
                        "同一残基上有多个修饰（" + "、".join(r.mods) + "），未内置组合结构模板",
                    )
                )
            elif r.mods[0].startswith("Formula:"):
                plan.unresolved.append(
                    _unresolved(
                        r.pos,
                        r.label,
                        f"仅有元素组成 [{r.mods[0]}]，不含连接方式，不能确定二维结构；"
                        "常见修饰请改用受控名称（如 S[Phospho]、K[Acetyl]）",
                    )
                )
            else:
                prefix_txt = f"保护形式 {p_name} " if pform is not None else ""
                plan.unresolved.append(
                    _unresolved(
                        r.pos,
                        r.label,
                        f"{prefix_txt}未内置侧链修饰 {aa}[{r.mods[0]}] 的二维结构模板（不猜测结构）",
                    )
                )
        else:
            plan.unresolved.append(_unresolved(r.pos, r.label, f"残基 {aa} 没有可用的结构模板"))

    # ---- 环化方式 ----
    if opts.cyclization not in _CYCLIZATION_CHOICES:
        plan.unresolved.append(
            _unresolved(
                None,
                "--cyclization",
                f"未支持的环化方式 {opts.cyclization}（可选：{' / '.join(_CYCLIZATION_CHOICES)}）",
            )
        )

    # ---- 头尾成环 ----
    if opts.cyclization == "head-to-tail":
        n_res = len(parsed.residues)
        ok = True
        if n_res < 2:
            plan.unresolved.append(
                _unresolved(None, "--cyclization head-to-tail", "头尾成环至少需要 2 个残基")
            )
            ok = False
        if pform is not None:
            plan.unresolved.append(
                _unresolved(
                    None,
                    "--cyclization head-to-tail",
                    f"保护形式 {p_name} 的 N 端 {pform.get('nterm_group', '保护基')} 与头尾成环冲突（请脱保护或改用 --protected none）",
                )
            )
            ok = False
        if parsed.nterm_mods:
            plan.unresolved.append(
                _unresolved(None, "--cyclization head-to-tail", "头尾成环需要游离 N 端，与 N 端修饰冲突")
            )
            ok = False
        if parsed.cterm_mods:
            plan.unresolved.append(
                _unresolved(
                    None,
                    "--cyclization head-to-tail",
                    "头尾成环需要 C 端游离羧基（-COOH），与 C 端修饰冲突",
                )
            )
            ok = False
        if ok:
            plan.head_to_tail = True
            first, last = parsed.residues[0], parsed.residues[-1]
            plan.notes.append(
                f"头尾成环：第 {first.pos} 位 {first.label} 的 N 端与第 {last.pos} 位 {last.label} 的 C 端羧基形成酰胺键（脱去 H2O）。"
            )

    res_by_pos = {r.pos: r for r in parsed.residues}
    n_res = len(parsed.residues)

    # ---- 二硫键 ----
    used_ss: set[int] = set()
    for raw in opts.disulfides:
        pair = _parse_pair(raw)
        if pair is None:
            plan.unresolved.append(
                _unresolved(None, raw, "二硫键配对格式应为 i-j（两个 Cys 残基的 1-based 位置，如 1-3）")
            )
            continue
        i, j = pair
        if i not in res_by_pos or j not in res_by_pos:
            plan.unresolved.append(_unresolved(None, raw, f"二硫键位置超出序列范围（1–{n_res}）"))
            continue
        if i == j:
            plan.unresolved.append(_unresolved(None, raw, "二硫键需要两个不同的 Cys 残基"))
            continue
        if pform is not None:
            plan.unresolved.append(
                _unresolved(
                    None,
                    raw,
                    f"保护形式 {p_name} 中 Cys 侧链已保护，与二硫键冲突（请脱保护或改用 --protected none）",
                )
            )
            continue
        ri, rj = res_by_pos[i], res_by_pos[j]
        bad = None
        if not _is_cys(ri):
            bad = f"位置 {i} 残基 {ri.label} 不是未修饰的 Cys，不能形成二硫键（不猜测其他成键方式）"
        elif not _is_cys(rj):
            bad = f"位置 {j} 残基 {rj.label} 不是未修饰的 Cys，不能形成二硫键（不猜测其他成键方式）"
        elif i in used_ss or j in used_ss:
            bad = f"位置 {i if i in used_ss else j} 已出现在其他二硫键配对中（每个 Cys 只形成一个二硫键）"
        if bad:
            plan.unresolved.append(_unresolved(None, raw, bad))
            continue
        used_ss.update((i, j))
        plan.disulfide_pairs.append((i, j))
        plan.notes.append(f"二硫键：第 {i} 位 {ri.label} — 第 {j} 位 {rj.label}（S–S 键，脱去 2 H）。")

    # ---- 侧链内酰胺 ----
    used_lac: set[int] = set()
    for raw in opts.lactams:
        pair = _parse_pair(raw)
        if pair is None:
            plan.unresolved.append(
                _unresolved(None, raw, "侧链内酰胺配对格式应为 i-j（胺基残基-羧基残基的 1-based 位置，如 1-5）")
            )
            continue
        i, j = pair
        if i not in res_by_pos or j not in res_by_pos:
            plan.unresolved.append(_unresolved(None, raw, f"侧链内酰胺位置超出序列范围（1–{n_res}）"))
            continue
        if i == j:
            plan.unresolved.append(_unresolved(None, raw, "侧链内酰胺需要两个不同的残基"))
            continue
        if pform is not None:
            plan.unresolved.append(
                _unresolved(
                    None,
                    raw,
                    f"保护形式 {p_name} 中侧链已保护，与侧链内酰胺冲突（请脱保护或改用 --protected none）",
                )
            )
            continue
        ri, rj = res_by_pos[i], res_by_pos[j]
        if _is_amine_donor(ri) and _is_carboxyl_acceptor(rj):
            donor, acceptor = i, j
        elif _is_amine_donor(rj) and _is_carboxyl_acceptor(ri):
            donor, acceptor = j, i
        else:
            plan.unresolved.append(
                _unresolved(
                    None,
                    raw,
                    "侧链内酰胺需要一侧为侧链伯胺（Lys/Orn/Dab/Dap）、另一侧为侧链羧基（Asp/Glu）；"
                    f"位置 {i} 为 {ri.label}、位置 {j} 为 {rj.label}",
                )
            )
            continue
        dup = donor if donor in used_lac else acceptor if acceptor in used_lac else None
        if dup is not None:
            plan.unresolved.append(
                _unresolved(None, raw, f"位置 {dup} 已出现在其他侧链内酰胺配对中（每个侧链官能团只成键一次）")
            )
            continue
        used_lac.update((donor, acceptor))
        plan.lactam_pairs.append((donor, acceptor))
        rd, ra = res_by_pos[donor], res_by_pos[acceptor]
        plan.notes.append(
            f"侧链内酰胺：第 {donor} 位 {rd.label} 侧链伯胺 — 第 {acceptor} 位 {ra.label} 侧链羧基（脱去 H2O）。"
        )

    # ---- 标记 / 偶联物 ----
    nterm_label: str | None = None
    sidechain_label: dict[int, str] = {}
    for raw in opts.labels:
        if "@" not in raw:
            if raw in parsed.nterm_mods or raw in parsed.cterm_mods:
                plan.notes.append(
                    f"标记/偶联物 `{raw}` 未指定连接位点；序列端基已含同名修饰，已体现在二维结构式中。"
                )
            else:
                plan.notes.append(
                    f"标记/偶联物 `{raw}` 未指定连接位点（写作 {raw}@N 或 {raw}@<残基位置> 才绘制），二维结构式未体现该标记。"
                )
            continue
        name, site = (part.strip() for part in raw.split("@", 1))
        if not name:
            plan.unresolved.append(
                _unresolved(None, raw, "标记/偶联物名称不能为空（写作 NAME@N 或 NAME@<残基位置>）")
            )
            continue
        if name not in labels_tpl:
            available = "、".join(labels_tpl) or "（无）"
            plan.unresolved.append(
                _unresolved(
                    None,
                    raw,
                    f"未内置标记/偶联物 {name} 的结构模板（不猜测结构；已内置：{available}）",
                )
            )
            continue
        if not site:
            plan.unresolved.append(
                _unresolved(
                    None,
                    raw,
                    f"未指定 {name} 的连接位点（写作 {name}@N 或 {name}@<残基位置>，如 {name}@N、{name}@K4）",
                )
            )
            continue
        if pform is not None:
            plan.unresolved.append(
                _unresolved(
                    None,
                    raw,
                    f"保护形式 {p_name} 已占据 N 端与侧链胺基（保护前体），与位点标记冲突（请脱保护或改用 --protected none）",
                )
            )
            continue
        if site.upper() == "N":
            if parsed.nterm_mods:
                plan.unresolved.append(_unresolved(None, raw, "N 端已有修饰，不能同时连接标记/偶联物"))
                continue
            if plan.head_to_tail:
                plan.unresolved.append(_unresolved(None, raw, "N 端已参与头尾成环，不能再连接标记/偶联物"))
                continue
            if nterm_label is not None:
                plan.unresolved.append(_unresolved(None, raw, "N 端已有其他标记/偶联物"))
                continue
            nterm_label = name
            plan.site_labels.append((name, "nterm", None, raw))
            first = parsed.residues[0] if parsed.residues else None
            where = f"N 端（第 1 位 {first.label} 的 α-氨基）" if first else "N 端"
            plan.notes.append(_label_link_note(name, labels_tpl, where))
            if name in label_notes:
                plan.notes.append(f"标记/偶联物 {name}：{label_notes[name]}")
            continue
        match = _SITE_RE.match(site)
        if not match:
            plan.unresolved.append(
                _unresolved(
                    None,
                    raw,
                    f"无法识别的连接位点 {site}（N 端写 @N；侧链伯胺写 @<残基位置>，如 @K4 或 @4）",
                )
            )
            continue
        prefix_txt, pos_txt = match.group(1), match.group(2)
        pos = int(pos_txt)
        if pos not in res_by_pos:
            plan.unresolved.append(_unresolved(None, raw, f"标记位点 {site} 超出序列范围（1–{n_res}）"))
            continue
        r = res_by_pos[pos]
        if prefix_txt:
            allowed = {r.aa, r.alias or "", r.label}
            if r.alias in D_ALIAS_TO_AA:
                allowed.add(D_ALIAS_TO_AA[r.alias])
            if prefix_txt not in allowed:
                plan.unresolved.append(
                    _unresolved(None, raw, f"位点前缀 {prefix_txt} 与第 {pos} 位残基 {r.label} 不符")
                )
                continue
        if not _is_amine_donor(r):
            if r.mods:
                reason = f"位置 {pos} 残基 {r.label} 带修饰，没有可用的游离侧链伯胺连接位点"
            else:
                reason = (
                    f"位置 {pos} 残基 {r.label} 没有可用的侧链伯胺连接位点"
                    "（仅 Lys/Orn/Dab/Dap 侧链伯胺；N 端请写 @N）"
                )
            plan.unresolved.append(_unresolved(None, raw, reason))
            continue
        if pos in used_lac:
            plan.unresolved.append(
                _unresolved(None, raw, f"位置 {pos} 的侧链氨基已用于侧链内酰胺成键，不能再连接标记/偶联物")
            )
            continue
        if pos in sidechain_label:
            plan.unresolved.append(_unresolved(None, raw, f"位置 {pos} 已有其他标记/偶联物"))
            continue
        sidechain_label[pos] = name
        plan.site_labels.append((name, "sidechain", pos, raw))
        plan.notes.append(_label_link_note(name, labels_tpl, f"第 {pos} 位 {r.label} 侧链伯胺"))
        if name in label_notes:
            plan.notes.append(f"标记/偶联物 {name}：{label_notes[name]}")

    # ---- 未给出配对/位点时的说明（不猜测成环） ----
    if opts.cyclization == "sidechain" and not plan.lactam_pairs:
        plan.notes.append(
            "环化提示 --cyclization sidechain 未给出成环位点对（用 --lactam i-j 指定胺基残基与羧基残基），二维结构式未体现该成环。"
        )
    if opts.cyclization == "disulfide" and not plan.disulfide_pairs:
        plan.notes.append(
            "环化提示 --cyclization disulfide 未给出二硫键配对（用 --disulfide i-j 指定两个 Cys），二维结构式未体现该二硫键。"
        )
    return plan


def _unresolved_message(unresolved: list[dict]) -> str:
    lines = ["无法渲染整肽二维结构式：存在未内置结构模板或无法唯一确定结构的部分，不猜测结构。"]
    for item in unresolved:
        pos = f"位置 {item['pos']} " if item.get("pos") else ""
        label = f"`{item['label']}`：" if item.get("label") else ""
        lines.append(f"- {pos}{label}{item['reason']}")
    return "\n".join(lines)


def _stereo_warnings(Chem, plan: _Plan) -> list[str]:
    """模板中未指定手性中心逐条警告（不宣称特定立体异构体）。"""
    counts: dict[str, int] = {}
    warnings: list[str] = []
    for residue, unit, kind in plan.units:
        if unit not in counts:
            probe = Chem.MolFromSmiles(unit + "O")
            n = 0
            if probe is not None:
                centers = Chem.FindMolChiralCenters(
                    probe, includeUnassigned=True, useLegacyImplementation=False
                )
                n = sum(1 for _idx, cip in centers if cip == "?")
            counts[unit] = n
        n = counts[unit]
        if n:
            warnings.append(
                f"位置 {residue.pos} {residue.label}：{_KIND_LABEL[kind]}含 {n} 个未指定手性中心，"
                "图中未指定构型，不代表特定立体异构体"
            )
    return warnings


# --------------------------------------------------------------------------
# 分子片段装配与结构变化（头尾成环 / 二硫键 / 侧链内酰胺 / 标记）
# --------------------------------------------------------------------------


def _atoms_with(
    mol: Any,
    *,
    res: int | None = None,
    symbol: str | None = None,
    role: str | None = None,
    exclude_role: str | None = None,
) -> list[int]:
    hits: list[int] = []
    for atom in mol.GetAtoms():
        if symbol is not None and atom.GetSymbol() != symbol:
            continue
        if res is not None:
            if not atom.HasProp("res") or atom.GetIntProp("res") != res:
                continue
        if role is not None:
            if not atom.HasProp("role") or atom.GetProp("role") != role:
                continue
        if exclude_role is not None:
            if atom.HasProp("role") and atom.GetProp("role") == exclude_role:
                continue
        hits.append(atom.GetIdx())
    return hits


def _find_dummy(mol: Any, attach: str) -> int | None:
    for atom in mol.GetAtoms():
        if atom.GetSymbol() == "*" and atom.HasProp("attach") and atom.GetProp("attach") == attach:
            return atom.GetIdx()
    return None


def _remove_atom(Chem, mol: Any, idx: int) -> Any:
    rw = Chem.RWMol(mol)
    rw.RemoveAtom(idx)
    out = rw.GetMol()
    Chem.SanitizeMol(out)
    return out


def _unit_fragment(Chem, unit: str, pos: int) -> Any:
    frag = Chem.MolFromSmiles(f"[*:1]{unit}[*:2]")
    if frag is None:
        raise DepictionError(f"内部错误：位置 {pos} 的结构模板无法解析为分子片段")
    for atom in frag.GetAtoms():
        if atom.GetSymbol() == "*":
            side = "L" if atom.GetAtomMapNum() == 1 else "R"
            atom.SetProp("attach", side)
            atom.GetNeighbors()[0].SetProp("role", "bb_n" if side == "L" else "bb_c")
        else:
            atom.SetIntProp("res", pos)
    return frag


def _prefix_fragment(Chem, prefix: str) -> Any:
    frag = Chem.MolFromSmiles(f"{prefix}[*:2]")
    if frag is None:
        raise DepictionError("内部错误：N 端修饰/保护基模板无法解析为分子片段")
    for atom in frag.GetAtoms():
        if atom.GetSymbol() == "*":
            atom.SetProp("attach", "R")
        else:
            atom.SetIntProp("res", 0)
    return frag


def _suffix_fragment(Chem, suffix: str) -> Any:
    frag = Chem.MolFromSmiles(f"[*:1]{suffix}")
    if frag is None:
        raise DepictionError("内部错误：C 端修饰模板无法解析为分子片段")
    for atom in frag.GetAtoms():
        if atom.GetSymbol() == "*":
            atom.SetProp("attach", "L")
        else:
            atom.SetIntProp("res", 0)
    return frag


def _join_fragments(Chem, left: Any, right: Any) -> Any:
    """把 left 的 R 连接点（羰基碳）与 right 的 L 连接点（氮）连成单键，并去掉两个占位原子。"""
    ri = _find_dummy(left, "R")
    li = _find_dummy(right, "L")
    if ri is None or li is None:
        raise DepictionError("内部错误：分子片段缺少连接点占位原子")
    la = left.GetAtomWithIdx(ri).GetNeighbors()[0].GetIdx()
    rb = right.GetAtomWithIdx(li).GetNeighbors()[0].GetIdx()
    combo = Chem.RWMol(Chem.CombineMols(left, right))
    off = left.GetNumAtoms()
    combo.AddBond(la, rb + off, Chem.BondType.SINGLE)
    combo.RemoveAtom(li + off)
    combo.RemoveAtom(ri)
    out = combo.GetMol()
    try:
        Chem.SanitizeMol(out)
    except Exception as exc:  # noqa: BLE001 - 化学价异常统一转成拒绝渲染
        raise DepictionError(f"内部错误：片段拼接后的结构无法通过化学价校验：{exc}") from exc
    return out


def _assemble_fragments(Chem, plan: _Plan) -> Any:
    residues_units = plan.units
    if not residues_units:
        raise DepictionError("内部错误：没有可装配的残基单元")
    first_res, first_unit, _kind = residues_units[0]
    mol = _unit_fragment(Chem, first_unit, first_res.pos)
    for residue, unit, _kind in residues_units[1:]:
        mol = _join_fragments(Chem, mol, _unit_fragment(Chem, unit, residue.pos))
    if plan.prefix:
        mol = _join_fragments(Chem, _prefix_fragment(Chem, plan.prefix), mol)
    else:
        li = _find_dummy(mol, "L")
        if li is None:
            raise DepictionError("内部错误：缺少 N 端占位原子")
        mol = _remove_atom(Chem, mol, li)
    mol = _join_fragments(Chem, mol, _suffix_fragment(Chem, plan.suffix))
    return mol


def _close_head_to_tail(Chem, mol: Any, n_res: int) -> Any:
    oxy = _atoms_with(mol, res=0, symbol="O")
    if len(oxy) != 1:
        raise DepictionError("内部错误：头尾成环前找不到 C 端游离羧基的羟基氧")
    o_idx = oxy[0]
    n_idx = _atoms_with(mol, res=1, role="bb_n")
    c_idx = _atoms_with(mol, res=n_res, role="bb_c")
    if len(n_idx) != 1 or len(c_idx) != 1:
        raise DepictionError("内部错误：头尾成环的连接原子缺失")
    n_atom = n_idx[0] - (1 if n_idx[0] > o_idx else 0)
    c_atom = c_idx[0] - (1 if c_idx[0] > o_idx else 0)
    core = _remove_atom(Chem, mol, o_idx)
    rw = Chem.RWMol(core)
    rw.AddBond(n_atom, c_atom, Chem.BondType.SINGLE)
    out = rw.GetMol()
    try:
        Chem.SanitizeMol(out)
    except Exception as exc:  # noqa: BLE001
        raise DepictionError(f"头尾成环后的结构无法通过化学价校验，拒绝渲染：{exc}") from exc
    return out


def _form_disulfide(Chem, mol: Any, i: int, j: int) -> Any:
    si = _atoms_with(mol, res=i, symbol="S")
    sj = _atoms_with(mol, res=j, symbol="S")
    if len(si) != 1 or len(sj) != 1:
        raise DepictionError(f"内部错误：二硫键位点 {i}-{j} 的 Cys 侧链硫原子不唯一")
    rw = Chem.RWMol(mol)
    rw.AddBond(si[0], sj[0], Chem.BondType.SINGLE)
    out = rw.GetMol()
    try:
        Chem.SanitizeMol(out)
    except Exception as exc:  # noqa: BLE001
        raise DepictionError(f"二硫键 {i}-{j} 形成后的结构无法通过化学价校验，拒绝渲染：{exc}") from exc
    return out


def _form_lactam(Chem, mol: Any, donor: int, acceptor: int) -> Any:
    n_hits = _atoms_with(mol, res=donor, symbol="N", exclude_role="bb_n")
    if len(n_hits) != 1:
        raise DepictionError(f"内部错误：侧链内酰胺位点 {donor} 的侧链伯胺氮原子不唯一")
    c_hits: list[int] = []
    oh_hits: list[int] = []
    for atom in mol.GetAtoms():
        if atom.GetSymbol() != "C" or not atom.HasProp("res") or atom.GetIntProp("res") != acceptor:
            continue
        if atom.HasProp("role") and atom.GetProp("role") == "bb_c":
            continue
        dbl_o = [
            b for b in atom.GetBonds()
            if b.GetBondType() == Chem.BondType.DOUBLE and b.GetOtherAtom(atom).GetSymbol() == "O"
        ]
        oh = [
            b.GetOtherAtom(atom) for b in atom.GetBonds()
            if b.GetBondType() == Chem.BondType.SINGLE
            and b.GetOtherAtom(atom).GetSymbol() == "O"
            and b.GetOtherAtom(atom).GetTotalNumHs() == 1
        ]
        if len(dbl_o) == 1 and len(oh) == 1:
            c_hits.append(atom.GetIdx())
            oh_hits.append(oh[0].GetIdx())
    if len(c_hits) != 1:
        raise DepictionError(f"内部错误：侧链内酰胺位点 {acceptor} 的侧链羧基不唯一")
    n_idx, c_idx, oh_idx = n_hits[0], c_hits[0], oh_hits[0]
    n_atom = n_idx - (1 if n_idx > oh_idx else 0)
    c_atom = c_idx - (1 if c_idx > oh_idx else 0)
    core = _remove_atom(Chem, mol, oh_idx)
    rw = Chem.RWMol(core)
    rw.AddBond(n_atom, c_atom, Chem.BondType.SINGLE)
    out = rw.GetMol()
    try:
        Chem.SanitizeMol(out)
    except Exception as exc:  # noqa: BLE001
        raise DepictionError(f"侧链内酰胺 {donor}-{acceptor} 形成后的结构无法通过化学价校验，拒绝渲染：{exc}") from exc
    return out


def _find_label_target(mol: Any, site_kind: str, pos: int | None) -> int:
    if site_kind == "nterm":
        hits = _atoms_with(mol, res=1, symbol="N", role="bb_n")
        if len(hits) != 1:
            raise DepictionError("内部错误：找不到 N 端标记的连接氮原子")
        return hits[0]
    hits = _atoms_with(mol, res=pos, symbol="N", exclude_role="bb_n")
    if len(hits) != 1:
        raise DepictionError(f"内部错误：找不到位置 {pos} 的侧链伯胺连接氮原子")
    return hits[0]


def _acylate(Chem, mol: Any, n_idx: int, acid: Any) -> Any:
    """把标记/偶联物的游离酸模板经羧基与 mol 的氮原子缩合成酰胺（脱去 H2O）。"""
    patt = Chem.MolFromSmarts("[CX3](=O)[OX2H1]")
    matches = acid.GetSubstructMatches(patt)
    if len(matches) != 1:
        raise DepictionError("内部错误：标记/偶联物模板不是单羧基游离酸")
    c_idx, _o_dbl, oh_idx = matches[0]
    rw = Chem.RWMol(acid)
    rw.RemoveAtom(oh_idx)
    acyl = rw.GetMol()
    Chem.SanitizeMol(acyl)
    c_idx = c_idx - 1 if c_idx > oh_idx else c_idx
    combo = Chem.RWMol(Chem.CombineMols(mol, acyl))
    off = mol.GetNumAtoms()
    combo.AddBond(n_idx, c_idx + off, Chem.BondType.SINGLE)
    out = combo.GetMol()
    try:
        Chem.SanitizeMol(out)
    except Exception as exc:  # noqa: BLE001
        raise DepictionError(f"标记/偶联物酰化后的结构无法通过化学价校验，拒绝渲染：{exc}") from exc
    return out


def _thiocarbamoyl(Chem, mol: Any, n_idx: int, label: Any) -> Any:
    """把含 R-N=C=S 的标记模板与 mol 的胺氮加成成硫脲键（原子守恒，不脱去小分子）。"""
    patt = Chem.MolFromSmarts("[NX2]=[CX2]=[SX1]")
    matches = label.GetSubstructMatches(patt)
    if len(matches) != 1:
        raise DepictionError("内部错误：标记/偶联物模板不是单一异硫氰酸酯")
    n_lab, c_lab, _s_lab = matches[0]
    rw = Chem.RWMol(label)
    bond = rw.GetBondBetweenAtoms(n_lab, c_lab)
    if bond is None or bond.GetBondType() != Chem.BondType.DOUBLE:
        raise DepictionError("内部错误：异硫氰酸酯模板的 N=C 键异常")
    bond.SetBondType(Chem.BondType.SINGLE)
    frag = rw.GetMol()
    try:
        Chem.SanitizeMol(frag)
    except Exception as exc:  # noqa: BLE001
        raise DepictionError(f"标记/偶联物硫脲加成前处理失败，拒绝渲染：{exc}") from exc
    combo = Chem.RWMol(Chem.CombineMols(mol, frag))
    off = mol.GetNumAtoms()
    combo.AddBond(n_idx, c_lab + off, Chem.BondType.SINGLE)
    out = combo.GetMol()
    try:
        Chem.SanitizeMol(out)
    except Exception as exc:  # noqa: BLE001
        raise DepictionError(f"标记/偶联物硫脲加成后的结构无法通过化学价校验，拒绝渲染：{exc}") from exc
    return out


# --------------------------------------------------------------------------
# 分子式/质量闭环校验
# --------------------------------------------------------------------------


def _formula_counts(formula: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for sym, num in re.findall(r"([A-Z][a-z]?)(\d*)", formula):
        counts[sym] = counts.get(sym, 0) + (int(num) if num else 1)
    return counts


def _add_counts(base: dict[str, int], delta: dict[str, int]) -> dict[str, int]:
    out = dict(base)
    for sym, n in delta.items():
        out[sym] = out.get(sym, 0) + n
    return {k: v for k, v in out.items() if v}


def _counts_mono(pt: Any, counts: dict[str, int]) -> float:
    return sum(n * float(pt.GetMostCommonIsotopeMass(sym)) for sym, n in counts.items())


def _compute_form(plan: _Plan) -> str:
    pform = plan.protected_form
    has_edits = bool(
        plan.head_to_tail or plan.disulfide_pairs or plan.lactam_pairs or plan.site_labels
    )
    if pform is not None and not has_edits:
        return str(pform["name"])
    parts = ["头尾成环" if plan.head_to_tail else "线性前体"]
    if plan.disulfide_pairs:
        parts.append("二硫键")
    if plan.lactam_pairs:
        parts.append("侧链内酰胺")
    if plan.site_labels:
        parts.append("标记/偶联物")
    if pform is not None:
        parts.append(str(pform["name"]))
    return " + ".join(parts)


def _build_parsed(parsed: ParsedSequence, options: DepictOptions | None = None) -> tuple[dict, Any]:
    opts = _normalize_options(options)
    plan = _resolve(parsed, opts)
    if plan.unresolved:
        raise DepictionError(_unresolved_message(plan.unresolved), unresolved=plan.unresolved)

    Chem, rdDepictor, rdCoordGen, rdMolDescriptors, Descriptors, _ = _rdkit()
    tpl = _templates()
    labels_tpl = tpl.get("labels") or {}
    mono_ref, avg_ref, formula_ref = composition_masses(parsed.annotation)
    expected_counts = _formula_counts(formula_ref)
    expected_mono = mono_ref
    pt = Chem.GetPeriodicTable()
    delta_parts: list[str] = []

    if plan.protected_form is not None:
        pform = plan.protected_form
        groups = {k: _formula_counts(str(v)) for k, v in (pform.get("groups") or {}).items()}
        net: dict[str, int] = {}
        nterm_group = pform.get("nterm_group")
        if nterm_group:
            if nterm_group not in groups:
                raise DepictionError(f"内部错误：保护形式 {pform['name']} 缺少 {nterm_group} 基团分子式")
            net = _add_counts(net, groups[nterm_group])
        for grp in plan.protected_groups:
            if grp not in groups:
                raise DepictionError(f"内部错误：保护形式 {pform['name']} 缺少 {grp} 基团分子式")
            net = _add_counts(net, groups[grp])
        if net:
            expected_counts = _add_counts(expected_counts, net)
            expected_mono += _counts_mono(pt, net)
            delta_parts.append(f"+{render_formula(net)}（{pform['name']}）")

    has_edits = bool(
        plan.head_to_tail or plan.disulfide_pairs or plan.lactam_pairs or plan.site_labels
    )
    if not has_edits:
        smiles_in = plan.prefix + "".join(unit for _r, unit, _k in plan.units) + plan.suffix
        mol = Chem.MolFromSmiles(smiles_in)
        if mol is None:
            raise DepictionError("内部错误：结构模板拼接的 SMILES 无法解析，请报告此问题")
    else:
        mol = _assemble_fragments(Chem, plan)
        if plan.head_to_tail:
            mol = _close_head_to_tail(Chem, mol, len(parsed.residues))
            expected_counts = _add_counts(expected_counts, {k: -v for k, v in _H2O_COUNTS.items()})
            expected_mono -= _counts_mono(pt, _H2O_COUNTS)
            delta_parts.append("-H2O（头尾成环）")
        for i, j in plan.disulfide_pairs:
            mol = _form_disulfide(Chem, mol, i, j)
            expected_counts = _add_counts(expected_counts, {k: -v for k, v in _H2_COUNTS.items()})
            expected_mono -= _counts_mono(pt, _H2_COUNTS)
            delta_parts.append(f"-H2（二硫键 {i}-{j}）")
        for donor, acceptor in plan.lactam_pairs:
            mol = _form_lactam(Chem, mol, donor, acceptor)
            expected_counts = _add_counts(expected_counts, {k: -v for k, v in _H2O_COUNTS.items()})
            expected_mono -= _counts_mono(pt, _H2O_COUNTS)
            delta_parts.append(f"-H2O（侧链内酰胺 {donor}-{acceptor}）")
        for name, site_kind, pos, raw in plan.site_labels:
            spec = _label_spec(labels_tpl[name], name)
            label_mol = Chem.MolFromSmiles(spec["smiles"])
            if label_mol is None:
                raise DepictionError(f"内部错误：标记/偶联物模板 {name} 的 SMILES 无法解析")
            label_counts = _formula_counts(rdMolDescriptors.CalcMolFormula(label_mol))
            target = _find_label_target(mol, site_kind, pos)
            if spec["reactive"] == "isothiocyanate":
                delta = label_counts
                mol = _thiocarbamoyl(Chem, mol, target, label_mol)
            else:
                delta = _add_counts(label_counts, {k: -v for k, v in _H2O_COUNTS.items()})
                mol = _acylate(Chem, mol, target, label_mol)
            expected_counts = _add_counts(expected_counts, delta)
            expected_mono += _counts_mono(pt, delta)
            delta_parts.append(f"+{render_formula(delta)}（{raw}）")

    expected_formula = render_formula(expected_counts)
    formula_got = rdMolDescriptors.CalcMolFormula(mol)
    mono_got = float(Descriptors.ExactMolWt(mol))
    if formula_got != expected_formula or abs(mono_got - expected_mono) > MASS_TOLERANCE:
        raise DepictionError(
            "结构模板拼接结果与内置解析不一致，拒绝渲染："
            f"模板给出 {formula_got}（{mono_got:.4f} Da），"
            f"期望 {expected_formula}（{expected_mono:.4f} Da）"
        )

    avg_mass = avg_ref if (not has_edits and plan.protected_form is None) else float(Descriptors.MolWt(mol))
    warnings = _stereo_warnings(Chem, plan)
    try:
        rdCoordGen.AddCoords(mol)
    except Exception:  # noqa: BLE001 - 布局引擎失败时回退 RDKit 默认布局（仅影响排版）
        rdDepictor.Compute2DCoords(mol)

    form = _compute_form(plan)
    info = {
        "ok": True,
        "proforma": parsed.proforma,
        "display": parsed.display,
        "length": len(parsed.residues),
        "form": form,
        "formula": expected_formula,
        "formula_delta": "；".join(delta_parts),
        "mono_mass": expected_mono,
        "avg_mass": avg_mass,
        "smiles": Chem.MolToSmiles(mol),
        "template_version": depiction_template_version(),
        "source": DEPICTION_SOURCE,
        "warnings": warnings,
        "notes": list(plan.notes),
    }
    return info, mol


def build_peptide(
    sequence: str, *, options: DepictOptions | None = None
) -> tuple[dict, Any]:
    """解析并组装整肽分子。返回 (元数据, RDKit Mol)；不可渲染时抛 DepictionError。"""
    return _build_parsed(parse_sequence(sequence), options)


def canvas_size(mol: Any, width: int | None = None, height: int | None = None) -> tuple[int, int]:
    """按二维坐标包围盒估算画布尺寸；只给一边时按比例补另一边。"""
    for name, value in (("宽度", width), ("高度", height)):
        if value is not None and not (1 <= value <= MAX_SIDE):
            raise DepictionError(f"画布{name}须在 1–{MAX_SIDE} 像素之间：{value}")
    if width is not None and height is not None:
        return width, height
    conf = mol.GetConformer()
    xs = [conf.GetAtomPosition(i).x for i in range(mol.GetNumAtoms())]
    ys = [conf.GetAtomPosition(i).y for i in range(mol.GetNumAtoms())]
    bw = max(max(xs) - min(xs), 0.1)
    bh = max(max(ys) - min(ys), 0.1)
    if width is None and height is None:
        w = int(round(bw * PX_PER_ANGSTROM + 2 * CANVAS_PADDING))
        h = int(round(bh * PX_PER_ANGSTROM + 2 * CANVAS_PADDING))
        return min(max(w, MIN_WIDTH), MAX_SIDE), min(max(h, MIN_HEIGHT), MAX_SIDE)
    if width is not None:
        h = int(round(width * bh / bw))
        return width, min(max(h, 120), MAX_SIDE)
    assert height is not None
    w = int(round(height * bw / bh))
    return min(max(w, 120), MAX_SIDE), height


def _drawer_options(drawer: Any) -> None:
    opts = drawer.drawOptions()
    opts.bondLineWidth = 2
    opts.clearBackground = True


def render_structure_svg(mol: Any, width: int, height: int) -> str:
    _Chem, _rdDepictor, _rdCoordGen, _rdMolDescriptors, _Descriptors, rdMolDraw2D = _rdkit()
    drawer = rdMolDraw2D.MolDraw2DSVG(width, height)
    _drawer_options(drawer)
    drawer.DrawMolecule(mol)
    drawer.FinishDrawing()
    return drawer.GetDrawingText()


def render_structure_png(mol: Any, width: int, height: int) -> bytes:
    _Chem, _rdDepictor, _rdCoordGen, _rdMolDescriptors, _Descriptors, rdMolDraw2D = _rdkit()
    drawer = rdMolDraw2D.MolDraw2DCairo(width, height)
    _drawer_options(drawer)
    drawer.DrawMolecule(mol)
    drawer.FinishDrawing()
    return drawer.GetDrawingText()


# --------------------------------------------------------------------------
# 三维构象（SDF）
# --------------------------------------------------------------------------


def _normalize_ensemble(value: Any) -> int:
    try:
        n = int(value)
    except (TypeError, ValueError):
        raise DepictionError(f"构象系综数量须为 1–{MAX_CONFORMER_ENSEMBLE} 的整数：{value}") from None
    if isinstance(value, bool) or n != value or not 1 <= n <= MAX_CONFORMER_ENSEMBLE:
        raise DepictionError(f"构象系综数量须为 1–{MAX_CONFORMER_ENSEMBLE} 的整数：{value}")
    return n


def _optimize_conformers(AllChem, mh: Any) -> tuple[str, list[float] | None, int]:
    """对 mh 中全部构象做力场优化，返回 (力场名, 每个构象能量, 未收敛数)。"""
    try:
        props = AllChem.MMFFGetMoleculeProperties(mh)
        if props is not None:
            res = AllChem.MMFFOptimizeMoleculeConfs(mh, numThreads=0, maxIters=1000)
            if res and len(res) == mh.GetNumConformers():
                return "MMFF94", [float(e) for _nc, e in res], sum(1 for nc, _e in res if nc)
    except Exception:  # noqa: BLE001 - 力场不可用时回退 UFF
        pass
    try:
        res = AllChem.UFFOptimizeMoleculeConfs(mh, numThreads=0, maxIters=1000)
        if res and len(res) == mh.GetNumConformers():
            return "UFF", [float(e) for _nc, e in res], sum(1 for nc, _e in res if nc)
    except Exception:  # noqa: BLE001
        pass
    return "", None, 0


def _ensemble_conformer(
    Chem, AllChem, mh: Any, meta: dict[str, Any], *, name: str, ensemble: int
) -> tuple[dict, str]:
    ens = meta["ensemble"]
    params = AllChem.ETKDGv3()
    params.randomSeed = meta["seed"]
    params.useMacrocycleTorsions = True
    cids = list(AllChem.EmbedMultipleConfs(mh, numConfs=ensemble, params=params))
    if not cids:
        params.useRandomCoords = True
        cids = list(AllChem.EmbedMultipleConfs(mh, numConfs=ensemble, params=params))
    if not cids:
        meta["note"] = "ETKDGv3 距离几何嵌入失败（分子过大或环张力过高），未生成三维构象"
        return meta, ""
    n_embed = mh.GetNumConformers()
    conf_ids = [c.GetId() for c in mh.GetConformers()]
    heavy_ids = [a.GetIdx() for a in mh.GetAtoms() if a.GetAtomicNum() > 1]
    method, energies, unconverged = _optimize_conformers(AllChem, mh)
    if energies is not None:
        order = sorted(range(n_embed), key=lambda k: (energies[k], k))
    else:
        order = list(range(n_embed))
    kept: list[int] = []
    for k in order:
        cid = conf_ids[k]
        duplicate = False
        for j in kept:
            try:
                rms = float(AllChem.GetConformerRMS(mh, cid, conf_ids[j], heavy_ids))
            except Exception:  # noqa: BLE001 - RMSD 计算失败时不视为重复
                rms = float("inf")
            if rms < ENSEMBLE_RMSD_THRESHOLD:
                duplicate = True
                break
        if not duplicate:
            kept.append(k)
    blocks: list[str] = []
    for idx, k in enumerate(kept, 1):
        single = Chem.Mol(mh)
        single.RemoveAllConformers()
        single.AddConformer(Chem.Conformer(mh.GetConformer(conf_ids[k])), assignId=True)
        rec_name = f"{name} conf {idx}/{len(kept)}" if name else f"conf {idx}/{len(kept)}"
        if energies is not None:
            rec_name += f" E={energies[k]:.2f} kcal/mol"
        single.SetProp("_Name", rec_name)
        block = Chem.MolToMolBlock(single)
        blocks.append((block if block.endswith("\n") else block + "\n") + "$$$$\n")
    sdf = "".join(blocks)
    kept_energies = [round(energies[k], 4) for k in kept] if energies is not None else None
    e_min = round(min(energies[k] for k in kept), 4) if kept_energies else None
    e_max = round(max(energies[k] for k in kept), 4) if kept_energies else None
    if method:
        meta["method"] = f"ETKDGv3 嵌入 + {method} 优化（构象系综）"
        opt_txt = f"{method} 优化后"
    else:
        meta["method"] = "ETKDGv3 嵌入（构象系综，未做力场优化）"
        opt_txt = "未做力场优化，"
    ens.update(
        {
            "embedded": n_embed,
            "kept": len(kept),
            "energies_kcal_mol": kept_energies,
            "energy_max_kcal_mol": e_max,
        }
    )
    note = (
        f"构象系综：请求 {ensemble} 个，ETKDGv3 实际嵌入 {n_embed} 个；{opt_txt}"
        f"按重原子对齐 RMSD ≥ {ENSEMBLE_RMSD_THRESHOLD} Å 去重保留 {len(kept)} 个"
    )
    if kept_energies and e_min is not None and e_max is not None:
        note += f"，能量 {e_min:.2f}–{e_max:.2f} kcal/mol"
    if unconverged:
        note += f"（{unconverged} 个未在 1000 步内收敛）"
    note += "；SDF 含全部保留构象（逐条记录）。有限采样，未做穷举搜索或 Boltzmann 加权，不代表真实溶液构象分布。"
    meta.update(
        {
            "status": "已生成",
            "energy_kcal_mol": e_min,
            "atoms": mh.GetNumAtoms(),
            "note": note,
        }
    )
    return meta, sdf


def build_conformer(
    mol: Any,
    *,
    seed: int = CONFORMER_SEED,
    name: str = "",
    ensemble: int = 1,
) -> tuple[dict, str]:
    """生成三维构象：ensemble=1 为单一低能构象（ETKDGv3 嵌入 + MMFF94，回退 UFF）；
    ensemble>1 为构象系综（多构象嵌入、力场优化、按重原子对齐 RMSD 去重）。返回 (元数据, SDF 文本)。

    不修改传入的二维分子；生成失败时如实返回「未生成」与原因，不抛异常、不编造结构。
    ensemble 超出 1–MAX_CONFORMER_ENSEMBLE 时抛 DepictionError。
    """
    n_ensemble = _normalize_ensemble(ensemble)
    meta: dict[str, Any] = {
        "status": "未生成",
        "method": "",
        "seed": seed,
        "energy_kcal_mol": None,
        "atoms": 0,
        "note": "",
    }
    if n_ensemble > 1:
        meta["ensemble"] = {
            "requested": n_ensemble,
            "embedded": 0,
            "kept": 0,
            "rmsd_threshold_angstrom": ENSEMBLE_RMSD_THRESHOLD,
            "energies_kcal_mol": None,
            "energy_max_kcal_mol": None,
        }
    try:
        Chem, _rdDepictor, _rdCoordGen, _rdMolDescriptors, _Descriptors, _ = _rdkit()
        from rdkit.Chem import AllChem

        mh = Chem.AddHs(Chem.Mol(mol))
        if name:
            mh.SetProp("_Name", name)
        params = AllChem.ETKDGv3()
        params.randomSeed = seed
        params.useMacrocycleTorsions = True
        if n_ensemble > 1:
            return _ensemble_conformer(Chem, AllChem, mh, meta, name=name, ensemble=n_ensemble)
        cid = AllChem.EmbedMolecule(mh, params)
        if cid != 0:
            params.useRandomCoords = True
            cid = AllChem.EmbedMolecule(mh, params)
        if cid != 0:
            meta["note"] = "ETKDGv3 距离几何嵌入失败（分子过大或环张力过高），未生成三维构象"
            return meta, ""
        method = ""
        energy: float | None = None
        try:
            props = AllChem.MMFFGetMoleculeProperties(mh)
            if props is not None:
                ff = AllChem.MMFFGetMoleculeForceField(mh, props)
                if ff is not None:
                    ff.Minimize(maxIts=1000)
                    energy = float(ff.CalcEnergy())
                    method = "MMFF94"
        except Exception:  # noqa: BLE001 - 力场不可用时回退 UFF
            method = ""
        if not method:
            try:
                ff = AllChem.UFFGetMoleculeForceField(mh)
                if ff is not None:
                    ff.Minimize(maxIts=1000)
                    energy = float(ff.CalcEnergy())
                    method = "UFF"
            except Exception:  # noqa: BLE001
                method = ""
        block = Chem.MolToMolBlock(mh)
        sdf = block if block.endswith("\n") else block + "\n"
        sdf += "$$$$\n"
        meta.update(
            {
                "status": "已生成",
                "method": f"ETKDGv3 嵌入 + {method} 优化" if method else "ETKDGv3 嵌入（未做力场优化）",
                "energy_kcal_mol": round(energy, 4) if energy is not None else None,
                "atoms": mh.GetNumAtoms(),
                "note": "单一低能构象，由 RDKit ETKDGv3 生成并做力场优化；只作展示，不代表构象系综或真实溶液构象。",
            }
        )
        return meta, sdf
    except Exception as exc:  # noqa: BLE001 - 三维生成失败如实记录
        meta["note"] = f"三维构象生成异常：{exc}"
        return meta, ""


# --------------------------------------------------------------------------
# 缓存与对外接口
# --------------------------------------------------------------------------


@functools.lru_cache(maxsize=32)
def _depict_cached(
    sequence: str,
    opts_key: tuple,
    width: int,
    height: int,
    conformer_3d: bool,
    conformer_ensemble: int,
) -> tuple[dict, str]:
    options = DepictOptions(*opts_key)
    info, mol = build_peptide(sequence, options=options)
    w, h = canvas_size(mol, width or None, height or None)
    meta = dict(info)
    meta["width"] = w
    meta["height"] = h
    if conformer_3d:
        cmeta, sdf = build_conformer(mol, name=info["proforma"], ensemble=conformer_ensemble)
        meta["conformer"] = cmeta
        meta["sdf"] = sdf
    return meta, render_structure_svg(mol, w, h)


def depict_peptide(
    sequence: str,
    *,
    width: int | None = None,
    height: int | None = None,
    options: DepictOptions | None = None,
    conformer_3d: bool = False,
    conformer_ensemble: int = 1,
) -> dict:
    """整肽二维结构式渲染：返回元数据 + SVG 正文（可选三维构象/构象系综）；不可渲染时抛 DepictionError。"""
    opts = _normalize_options(options)
    n_ensemble = _normalize_ensemble(conformer_ensemble)
    use_3d = bool(conformer_3d) or n_ensemble > 1
    opts_key = (opts.cyclization, opts.disulfides, opts.lactams, opts.labels, opts.protected)
    meta, svg = _depict_cached(sequence, opts_key, width or 0, height or 0, use_3d, n_ensemble)
    out = dict(meta)
    out["warnings"] = list(meta["warnings"])
    out["notes"] = list(meta["notes"])
    if meta.get("conformer"):
        out["conformer"] = dict(meta["conformer"])
    out["svg"] = svg
    return out


def describe_structure(
    parsed: ParsedSequence,
    *,
    width: int | None = None,
    height: int | None = None,
    options: DepictOptions | None = None,
    conformer_3d: bool = False,
    conformer_ensemble: int = 1,
) -> StructureDepiction:
    """报告用：渲染成功给「已渲染」条目；失败如实记为「未渲染」并带上原因，不抛异常。"""
    n_ensemble = _normalize_ensemble(conformer_ensemble)
    try:
        res = depict_peptide(
            parsed.raw,
            width=width,
            height=height,
            options=options,
            conformer_3d=conformer_3d,
            conformer_ensemble=n_ensemble,
        )
    except DepictionError as exc:
        return StructureDepiction(
            status="未渲染",
            proforma=parsed.proforma,
            length=len(parsed.residues),
            template_version=depiction_template_version(),
            source=DEPICTION_SOURCE,
            reason=str(exc),
            unresolved=list(exc.unresolved),
        )
    return StructureDepiction(
        status="已渲染",
        proforma=res["proforma"],
        length=res["length"],
        hill_formula=res["formula"],
        mono_mass=res["mono_mass"],
        avg_mass=res["avg_mass"],
        smiles=res["smiles"],
        template_version=res["template_version"],
        source=res["source"],
        warnings=list(res["warnings"]),
        notes=list(res["notes"]),
        svg=res["svg"],
        form=res.get("form", "线性前体"),
        formula_delta=res.get("formula_delta", ""),
        conformer=res.get("conformer"),
        sdf=res.get("sdf", ""),
    )


def render_depiction_text(
    info: dict,
    *,
    width: int = 0,
    height: int = 0,
    svg_path: str = "",
    png_path: str = "",
    sdf_path: str = "",
) -> str:
    form = info.get("form", "线性前体")
    delta = info.get("formula_delta", "")
    if delta:
        formula_line = f"分子式  ：{info['formula']}（按结构变化推算的期望值校验一致；{delta}）"
    else:
        formula_line = f"分子式  ：{info['formula']}（已与内置解析校验一致）"
    lines = [
        f"序列    ：{info['proforma']}",
        f"残基数  ：{info['length']}",
        formula_line,
        f"单同位素：{info['mono_mass']:.4f} Da（平均 {info['avg_mass']:.4f} Da）",
        f"SMILES  ：{info['smiles']}",
        f"模板库  ：{info['source']}@{info['template_version']}（结构形式：{form}）",
    ]
    if width and height:
        lines.append(f"画布    ：{width}×{height} px")
    if svg_path:
        lines.append(f"SVG     ：{svg_path}")
    if png_path:
        lines.append(f"PNG     ：{png_path}")
    if sdf_path:
        lines.append(f"SDF     ：{sdf_path}")
    conformer = info.get("conformer")
    if conformer:
        if conformer.get("status") == "已生成":
            energy = conformer.get("energy_kcal_mol")
            is_ensemble = isinstance(conformer.get("ensemble"), dict)
            e_label = "最低能量" if is_ensemble else "能量"
            e_txt = f"，{e_label} {energy:.2f} kcal/mol" if isinstance(energy, (int, float)) else ""
            lines.append(
                f"三维构象：已生成（{conformer.get('method', '')}，{conformer.get('atoms', 0)} 原子{e_txt}）"
            )
            ens = conformer.get("ensemble")
            if is_ensemble and ens:
                lines.append(
                    f"  系综：请求 {ens.get('requested')} 个，嵌入 {ens.get('embedded')} 个，"
                    f"去重保留 {ens.get('kept')} 个（RMSD 阈值 {ens.get('rmsd_threshold_angstrom')} Å），SDF 逐条记录"
                )
        else:
            lines.append(f"三维构象：未生成（{conformer.get('note', '')}）")
        if conformer.get("note") and conformer.get("status") == "已生成":
            lines.append(f"  注：{conformer['note']}")
    if info["notes"]:
        lines.append("说明：")
        lines.extend(f"  - {n}" for n in info["notes"])
    if info["warnings"]:
        lines.append("警告：")
        lines.extend(f"  - {w}" for w in info["warnings"])
    return "\n".join(lines)
