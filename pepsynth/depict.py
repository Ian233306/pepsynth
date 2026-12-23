"""整肽二维结构式渲染：ProForma 序列 → 残基/修饰结构模板 → RDKit 布局 → SVG / PNG / SDF(3D)。

证据工作台原则：
- 只绘制结构模板（rules/depiction.yaml）明确收录的残基、侧链修饰与端基修饰；
  ``X[Formula:...]``（只有元素组成）、未收录修饰、同一位点多修饰等一律拒绝渲染并
  逐项说明原因，不猜测结构。
- 默认只画线性前体；只有显式给出选项时才叠加结构变化：头尾成环（cyclization=head-to-tail）、
  二硫键（disulfides，需指定两个 Cys 位点）、侧链/侧链-主链内酰胺（lactams，写 i-j / N-j / i-C）、
  标记/偶联物（labels，写 NAME@SITE 才绘制；PEGn/mPEGn 必须写明离散聚合度 n=1–24；
  支化 2armPEGn/3armPEGn 每条臂 n=1–24）、
  保护形式（protected 基础形式或 variant_of 变体；另可用 protections --protect 覆盖单个侧链保护基）、
  烃基订书肽 RCM 关环（staples，--staple i-j，仅 S5/R8）、二芳基醚（diaryl_ethers，--diaryl-ether i-j，
  仅 3-I-Tyr 与 Tyr）、三唑环化（triazoles，--triazole SITE1-SITE2，Azide/Alkyne 标记间点击环加成，
  生成 1,4-二取代 1,2,3-三唑，原子守恒）、硫醚环化（thioethers，--thioether SITE1-SITE2，
  Maleimide 标记与未修饰 Cys 的 Michael 加成，原子守恒）、
  金属螯合（metals，--metal 元素[@目标]，支持核素写法如 68Ga@DOTA@N，绑定到已连接的螯合剂标记
  DOTA/NOTA/EDTA/NTA/TETA，见 chelators 表）、轴向水（axial_water，--axial-water N，0–4，仅金属中心显式配体）、
  反离子（counterions，--counterion NAME:COUNT，仅平衡金属螯合物净形式电荷）、
  盐形式（salts，--salt NAME:COUNT，必须显式化学计量，仅内置酸加成盐）、
  显式质子化（protonations，--protonate SITE，须配合一元酸 --salt，由酸分子提供质子并以其共轭碱配对）、
  树脂结合态（resin，--resin NAME，仅绘制连接子结构与 C 端成酯/成酰胺，不绘制聚合物载体）。
  未给出位点/配对时不猜测，只记为说明；冲突或不支持的组合拒绝渲染。
- 闭环校验：绘制结构的 Hill 分子式与总形式电荷必须与内置 ProForma 解析 + 结构变化推算一致、
  单同位素质量差 ≤ 0.005 Da；有结构变化或保护形式时，与「线性前体档案 + 变化量/保护基净增量」的
  期望值比较，不一致则拒绝输出。
- 立体化学：天然 L 型与 D-型别名显式指定；模板中任一残基/修饰若含未指定手性中心
  （例如来自 blocks.yaml 的非天然别名、甲硫氨酸亚砜的硫），逐条警告，不宣称特定异构体；
  S5/R8/3-I-Tyr 使用明确构型。订书肽关环双键不指定 E/Z。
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

from .evidence import Evidence
from .models import AnalysisContext, Residue, StructureDepiction
from .overlay import (
    OverlayError,
    TemplateOverlay,
    custom_kind_label,
    load_overlay,
    merge_overlay,
    overlay_signature,
)
from .parsing import ParsedSequence, composition_masses, parse_sequence, render_formula
from .residues import NON_NATURAL, THREE_LETTER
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

_CYCLIZATION_CHOICES = (
    "none", "head-to-tail", "sidechain", "disulfide", "staple", "diaryl-ether", "triazole", "thioether",
)
_PAIR_RE = re.compile(r"^(\d+)\s*[-–—]\s*(\d+)$")
_LACTAM_RE = re.compile(r"^(N|C|\d+)\s*[-–—]\s*(N|C|\d+)$", re.IGNORECASE)
_RX_PAIR_RE = re.compile(r"^(N|\d+)\s*[-–—]\s*(N|\d+)$", re.IGNORECASE)
_SITE_RE = re.compile(r"^([A-Za-z][A-Za-z-]*)?(\d+)$")
_SALT_SPEC_RE = re.compile(r"^([A-Za-z][A-Za-z0-9_-]*)\s*:\s*(-?\d+)$")
_PEG_FAMILY_RE = re.compile(r"^(m?PEG)(\d+)$", re.IGNORECASE)
_BRANCHED_PEG_RE = re.compile(r"^(\d+)armPEG(\d+)$", re.IGNORECASE)
_ISOTOPE_RE = re.compile(r"^(\d+)\s*([A-Za-z]{1,2})$")
_AXIAL_WATER_MIN = 0
_AXIAL_WATER_MAX = 4
_H2O_COUNTS = {"H": 2, "O": 1}
_H2_COUNTS = {"H": 2}
_C2H4_COUNTS = {"C": 2, "H": 4}
_HI_COUNTS = {"H": 1, "I": 1}
_SALT_MIN_COUNT = 1
_SALT_MAX_COUNT = 20
_THREE_TO_ONE = {three: one for one, three in THREE_LETTER.items()}
_AMINE_ALIASES = ("Orn", "Dab", "Dap")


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


def _resolve_templates(overlay: str = "") -> tuple[dict[str, Any], TemplateOverlay | None]:
    """内置模板（未指定 overlay 时保持零参 `_templates()` 路径）；指定 overlay 时返回合并副本。"""
    base = _templates()
    path = str(overlay or "").strip()
    if not path:
        return base, None
    try:
        ov = load_overlay(path)
        return merge_overlay(base, ov), ov
    except OverlayError as exc:
        raise DepictionError(str(exc)) from exc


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


def _label_material(tpl: dict[str, Any], name: str) -> dict[str, Any]:
    """解析标记/偶联物名称：静态 labels 优先；PEGn/mPEGn 与支化 <臂数>armPEGn 按通式表生成；其余拒绝。"""
    labels_tpl = tpl.get("labels") or {}
    families = tpl.get("label_families") or {}
    branched = tpl.get("branched_label_families") or {}
    if name in labels_tpl:
        spec = dict(_label_spec(labels_tpl[name], name))
        spec["note_key"] = name
        return spec
    match = _PEG_FAMILY_RE.match(name)
    if match:
        fam_key = "mPEG" if match.group(1).lower().startswith("m") else "PEG"
        fam = families.get(fam_key)
        if fam:
            n = int(match.group(2))
            lo, hi = int(fam.get("n_min", 1)), int(fam.get("n_max", 24))
            display_name = str(fam.get("name") or f"{fam_key}n")
            if not (lo <= n <= hi):
                raise DepictionError(
                    f"PEG 聚合度超出内置换算范围：{name}（{display_name} 仅支持 n={lo}–{hi}；"
                    f"可选：{fam_key}{lo}–{fam_key}{hi}，须显式写出离散聚合度；"
                    "定义不唯一或超出范围的 PEG 不绘制，不猜测结构）"
                )
            smiles = str(fam.get("prefix", "")) + str(fam.get("repeat", "")) * n + str(fam.get("suffix", ""))
            reactive = str(fam.get("reactive", "carboxyl") or "carboxyl")
            if not smiles or reactive not in ("carboxyl", "isothiocyanate"):
                raise DepictionError(f"内部错误：PEG 通式 {display_name} 定义不完整")
            return {
                "smiles": smiles,
                "reactive": reactive,
                "source": str(fam.get("source", "") or ""),
                "family": fam_key,
                "n": n,
                "display": f"{fam_key}{n}",
                "note_key": display_name,
            }
    bmatch = _BRANCHED_PEG_RE.match(name)
    if bmatch:
        arms_k = int(bmatch.group(1))
        n = int(bmatch.group(2))
        fam_key = f"{arms_k}armPEG"
        fam = branched.get(fam_key)
        if fam:
            lo, hi = int(fam.get("n_min", 1)), int(fam.get("n_max", 24))
            display_name = str(fam.get("name") or f"{fam_key}n")
            arms = int(fam.get("arms", 0))
            template = str(fam.get("core_template", "") or "")
            if not (lo <= n <= hi):
                raise DepictionError(
                    f"PEG 聚合度超出内置换算范围：{name}（{display_name} 仅支持每条臂 n={lo}–{hi}；"
                    f"可选：{fam_key}{lo}–{fam_key}{hi}，须显式写出离散聚合度；"
                    "定义不唯一或超出范围的 PEG 不绘制，不猜测结构）"
                )
            if arms != arms_k or template.count("{arm}") != arms:
                raise DepictionError(f"内部错误：支化 PEG 通式 {display_name} 定义不完整（臂数/模板占位符不一致）")
            arm = (
                str(fam.get("arm_prefix", ""))
                + str(fam.get("arm_repeat", "")) * n
                + str(fam.get("arm_suffix", ""))
            )
            smiles = template.replace("{arm}", arm)
            reactive = str(fam.get("reactive", "carboxyl") or "carboxyl")
            if not smiles or reactive not in ("carboxyl", "isothiocyanate"):
                raise DepictionError(f"内部错误：支化 PEG 通式 {display_name} 定义不完整")
            return {
                "smiles": smiles,
                "reactive": reactive,
                "source": str(fam.get("source", "") or ""),
                "family": fam_key,
                "n": n,
                "arms": arms,
                "display": f"{fam_key}{n}",
                "note_key": display_name,
            }
    available_names = [*labels_tpl, *(str(v.get("name") or f"{k}n") for k, v in families.items())]
    available_names += [str(v.get("name") or f"{k}n") for k, v in branched.items()]
    available = "、".join(available_names) or "（无）"
    hints: list[str] = []
    if "PEG" in name.upper():
        hints.append("PEG 类须写明离散聚合度（如 PEG4、mPEG12，n=1–24）")
        fam_opts = "、".join(
            f"{k}{int(v.get('n_min', 1))}–{k}{int(v.get('n_max', 24))}"
            for k, v in families.items()
        )
        branch_opts = "、".join(
            f"{k}{int(v.get('n_min', 1))}–{k}{int(v.get('n_max', 24))}"
            for k, v in branched.items()
        )
        if fam_opts:
            hints.append(f"可选离散写法：{fam_opts}")
        if branch_opts:
            hints.append(f"可选支化写法：{branch_opts}")
        hints.append("无聚合度/定义不唯一或未收录的连接臂、支化/端基变体不绘制")
    hint = ("；" + "；".join(hints)) if hints else ""
    raise DepictionError(
        f"未内置标记/偶联物 {name} 的结构模板（不猜测结构；已内置：{available}{hint}）"
    )


def _label_link_note(name: str, spec: dict[str, Any], where: str) -> str:
    reactive = spec.get("reactive", "carboxyl")
    joiner = " " if where[:1].isascii() and where[:1].isalnum() else ""
    if reactive == "isothiocyanate":
        return f"标记/偶联物：{name} 经硫脲键连接至{joiner}{where}（伯胺与异硫氰酸酯加成，不脱去小分子）。"
    return f"标记/偶联物：{name} 经酰胺键连接至{joiner}{where}（脱去 H2O）。"


def _copy_protected_form(base: dict[str, Any]) -> dict[str, Any]:
    out = dict(base)
    for key in ("groups", "natural_units", "natural_groups", "d_units", "d_groups", "alias_units", "alias_groups"):
        if isinstance(base.get(key), dict):
            out[key] = dict(base[key])
    if "notes" in base:
        out["notes"] = list(base.get("notes") or [])
    return out


def _expand_protected_form(
    forms: dict[str, Any],
    groups_lib: dict[str, Any],
    key: str,
    _seen: tuple[str, ...] = (),
) -> dict[str, Any]:
    if key in _seen:
        raise DepictionError(f"内部错误：保护形式 {key} 的 variant_of 存在循环引用")
    entry = forms[key]
    if "variant_of" not in entry:
        return entry
    base_key = str(entry["variant_of"])
    if base_key not in forms:
        raise DepictionError(f"内部错误：保护形式 {key} 引用的基础形式 {base_key} 不存在")
    base = _expand_protected_form(forms, groups_lib, base_key, (*_seen, key))
    out = _copy_protected_form(base)
    for selector, group_name in (entry.get("overrides") or {}).items():
        selector = str(selector)
        group_name = str(group_name)
        group = groups_lib.get(group_name)
        if group is None:
            raise DepictionError(f"内部错误：保护形式 {key} 覆盖的保护基 {group_name} 未定义于 protecting_groups")
        units = group.get("units") or {}
        if selector in _AMINE_ALIASES:
            if selector not in units:
                raise DepictionError(f"内部错误：保护基 {group_name} 缺少别名 {selector} 的单位单元")
            out["alias_units"][selector] = units[selector]
            out["alias_groups"][selector] = group_name
        else:
            if selector not in units or f"D-{selector}" not in units:
                raise DepictionError(f"内部错误：保护基 {group_name} 缺少残基 {selector} 的 L/D 单位单元")
            out["natural_units"][selector] = units[selector]
            out["d_units"][selector] = units[f"D-{selector}"]
            out["natural_groups"][selector] = group_name
            out["d_groups"][selector] = group_name
    used: set[str] = set()
    for map_key in ("natural_groups", "d_groups", "alias_groups"):
        used.update(str(v) for v in (out.get(map_key) or {}).values())
    nterm_group = out.get("nterm_group")
    if nterm_group:
        used.add(str(nterm_group))
    base_formulas = dict(base.get("groups") or {})
    out_groups: dict[str, str] = {}
    for grp in used:
        if grp in base_formulas:
            out_groups[grp] = base_formulas[grp]
        elif grp in groups_lib:
            out_groups[grp] = str(groups_lib[grp]["formula"])
        else:
            raise DepictionError(f"内部错误：保护形式 {key} 缺少保护基 {grp} 的净增量分子式")
    out["groups"] = out_groups
    for field_name in ("name", "description"):
        if field_name in entry:
            out[field_name] = entry[field_name]
    if "notes" in entry:
        out["notes"] = list(entry.get("notes") or [])
    return out


def _expanded_protected_forms(tpl: dict[str, Any]) -> dict[str, dict[str, Any]]:
    forms = tpl.get("protected_forms") or {}
    groups_lib = tpl.get("protecting_groups") or {}
    return {key: _expand_protected_form(forms, groups_lib, key) for key in forms}


def _effective_protected_form(tpl: dict[str, Any], key: str) -> dict[str, Any] | None:
    forms = tpl.get("protected_forms") or {}
    if key not in forms:
        return None
    groups_lib = tpl.get("protecting_groups") or {}
    return _expand_protected_form(forms, groups_lib, key)


def _normalize_protect_selector(text: str, valid_natural: set[str]) -> str | None:
    s = text.strip()
    if not s:
        return None
    for alias in _AMINE_ALIASES:
        if s.lower() == alias.lower():
            return alias
    upper = s.upper()
    if upper.startswith("D-"):
        rest = s[2:]
        if len(rest) == 1 and rest.upper() in valid_natural:
            return rest.upper()
        for three, one in _THREE_TO_ONE.items():
            if rest.lower() == three.lower() and one in valid_natural:
                return one
        return None
    if len(s) == 1 and upper in valid_natural:
        return upper
    for three, one in _THREE_TO_ONE.items():
        if s.lower() == three.lower() and one in valid_natural:
            return one
    return None


def _residue_protect_selector(r: Residue, valid_natural: set[str]) -> str | None:
    if r.mods:
        return None
    if r.alias:
        if r.alias in _AMINE_ALIASES:
            return r.alias
        base = D_ALIAS_TO_AA.get(r.alias)
        if base and base in valid_natural:
            return f"D-{base}"
        return None
    if r.aa in valid_natural:
        return r.aa
    return None


def _protect_group_applicable_txt(group: dict[str, Any]) -> str:
    units = group.get("units") or {}
    items = []
    for key in units:
        items.append(f"D-{key[2:]}" if key.startswith("D-") else str(key))
    return "、".join(items) or "（无）"


def _parse_lactam_pair(raw: str) -> tuple[int | str, int | str] | None:
    match = _LACTAM_RE.match(raw.strip())
    if not match:
        return None
    def norm(token: str) -> int | str:
        up = token.upper()
        if up in ("N", "C"):
            return up
        return int(token)
    return norm(match.group(1)), norm(match.group(2))


def depiction_template_version() -> str:
    return str(_templates().get("version", "?"))


# D-型别名（D-A / D-Ala …）→ 天然残基单字母，供查 d_units。
D_ALIAS_TO_AA: dict[str, str] = {
    entry.alias: entry.base_aa
    for entry in NON_NATURAL.values()
    if entry.category == "D-构型"
}


# --------------------------------------------------------------------------
# 可用性提示（只用于升级报错/只读检查文案，不改变任何拒绝或绘制规则）
# --------------------------------------------------------------------------


def _residue_prefix_ok(prefix_txt: str, r: Residue) -> bool:
    if not prefix_txt:
        return True
    allowed = {r.aa, r.alias or "", r.label}
    if r.alias in D_ALIAS_TO_AA:
        allowed.add(D_ALIAS_TO_AA[r.alias])
    return prefix_txt in allowed


def _protect_groups_for_selector(groups_lib: dict[str, Any], selector_key: str) -> list[str]:
    """该残基可用的 --protect 保护基（与 TARGET=GROUP 的适用性规则一致）。"""
    out: list[str] = []
    for name, group in groups_lib.items():
        units = group.get("units") or {}
        if selector_key in _AMINE_ALIASES:
            ok = selector_key in units
        else:
            base = selector_key[2:] if selector_key.startswith("D-") else selector_key
            ok = base in units and f"D-{base}" in units
        if ok:
            out.append(name)
    return out


def _protect_type_selector(r: Residue) -> str:
    """残基对应的 --protect 类型选择器（L/D 天然残基与 D-别名归为同一单字母，如 K；别名 Orn 等用别名）。"""
    if r.alias:
        if r.alias in _AMINE_ALIASES:
            return r.alias
        base = D_ALIAS_TO_AA.get(r.alias)
        return base if base else r.label
    return r.aa


def _protect_group_candidates(
    parsed: ParsedSequence, group: dict[str, Any], valid_natural: set[str]
) -> list[Residue]:
    units = group.get("units") or {}
    out: list[Residue] = []
    for r in parsed.residues:
        if r.mods:
            continue
        selector_key = _residue_protect_selector(r, valid_natural)
        if selector_key is not None and selector_key in units:
            out.append(r)
    return out


def _protect_group_hint(
    parsed: ParsedSequence,
    group_name: str,
    group: dict[str, Any],
    valid_natural: set[str],
    *,
    mention_applicable: bool = False,
    limit: int = 12,
) -> str:
    """提示：序列中该保护基的适用位点候选与写法（只作提示，不自动选择位点）。"""
    candidates = _protect_group_candidates(parsed, group, valid_natural)
    if not candidates:
        if mention_applicable:
            return (
                f"；序列中没有 {group_name} 适用的可覆盖位点"
                f"（{group_name} 适用残基：{_protect_group_applicable_txt(group)}；带修饰残基不可覆盖）"
            )
        return f"；序列中没有其他 {group_name} 可覆盖位点"
    tokens = [f"{r.label}{r.pos}" for r in candidates]
    shown = "、".join(tokens[:limit])
    more = f"…（共 {len(tokens)} 处）" if len(tokens) > limit else ""
    type_sel = _protect_type_selector(candidates[0])
    return (
        f"；序列中 {group_name} 适用位点：{shown}{more}"
        f"（请写 --protect {type_sel}={group_name} 或 --protect {tokens[0]}={group_name}）"
    )


def _protect_target_groups_txt(
    lhs: str,
    res_by_pos: dict[int, Residue],
    groups_lib: dict[str, Any],
    valid_natural: set[str],
) -> str:
    """--protect 的 TARGET 可解析时，列出该目标可用的保护基。"""
    selector_key: str | None = None
    target_txt = lhs
    site_match = _SITE_RE.match(lhs)
    if site_match:
        prefix_txt, pos_txt = site_match.group(1), site_match.group(2)
        r = res_by_pos.get(int(pos_txt))
        if r is not None and not r.mods and _residue_prefix_ok(prefix_txt, r):
            selector_key = _residue_protect_selector(r, valid_natural)
            target_txt = f"{r.label}{r.pos}"
    else:
        selector_key = _normalize_protect_selector(lhs, valid_natural)
    if selector_key is None:
        return ""
    names = _protect_groups_for_selector(groups_lib, selector_key)
    if not names:
        return ""
    return f"；{target_txt} 可用保护基：{'、'.join(names)}"


def _protect_sequence_overview_txt(
    parsed: ParsedSequence,
    groups_lib: dict[str, Any],
    valid_natural: set[str],
    *,
    limit: int = 8,
) -> str:
    """序列中可被 --protect 覆盖的位点与可用保护基概览（用于 --protect 写错时的提示）。"""
    tokens_by_type: dict[str, list[str]] = {}
    names_by_type: dict[str, list[str]] = {}
    order: list[str] = []
    for r in parsed.residues:
        selector_key = _residue_protect_selector(r, valid_natural)
        if selector_key is None:
            continue
        names = _protect_groups_for_selector(groups_lib, selector_key)
        if not names:
            continue
        type_sel = _protect_type_selector(r)
        if type_sel not in tokens_by_type:
            tokens_by_type[type_sel] = []
            names_by_type[type_sel] = names
            order.append(type_sel)
        tokens_by_type[type_sel].append(f"{r.label}{r.pos}")
    if not order:
        return "序列中没有可用 --protect 覆盖的位点"
    parts: list[str] = []
    for type_sel in order[:limit]:
        tokens = tokens_by_type[type_sel]
        shown = "、".join(tokens[:8])
        more = f"…等 {len(tokens)} 处" if len(tokens) > 8 else ""
        parts.append(f"{shown}{more}（可用：{'、'.join(names_by_type[type_sel])}）")
    suffix = f"；另有 {len(order) - limit} 种残基类型未列出" if len(order) > limit else ""
    return f"本序列可覆盖位点：{'；'.join(parts)}{suffix}"


def _label_site_candidates(
    parsed: ParsedSequence, *, nterm_ok: bool, blocked_positions: set[int]
) -> tuple[bool, list[Residue]]:
    side = [
        r for r in parsed.residues if r.pos not in blocked_positions and _is_amine_donor(r)
    ]
    return nterm_ok, side


def _label_sites_txt(
    parsed: ParsedSequence,
    *,
    nterm_ok: bool,
    blocked_positions: set[int],
    limit: int = 12,
) -> str:
    """提示：序列中可连接标记/偶联物的位点（游离 N 端 + 未占用的侧链伯胺）。"""
    nterm_ok, side = _label_site_candidates(
        parsed, nterm_ok=nterm_ok, blocked_positions=blocked_positions
    )
    parts: list[str] = []
    if nterm_ok:
        parts.append("@N")
    for r in side[:limit]:
        parts.append(f"@{r.label}{r.pos}")
    if len(side) > limit:
        parts.append(f"…等共 {len(side)} 个侧链伯胺位点")
    if not parts:
        return "；序列中没有可用的连接位点（需要游离 N 端或未修饰的 Lys/Orn/Dab/Dap 侧链伯胺）"
    return "；可用连接位点：" + "、".join(parts)


def _metal_charge(entry: Any) -> int:
    if isinstance(entry, dict):
        return int(entry.get("charge", 0))
    return int(entry)


def _metal_lib_txt(metals_lib: dict[str, Any]) -> str:
    return "、".join(f"{k}（{_metal_charge(v):+d}）" for k, v in metals_lib.items()) or "（无）"


# 金属螯合物的三维构象禁用：RDKit ETKDG/力场对 dative 键的嵌入不代表真实配位几何。
_CONFORMER_ALLOWED_ELEMENTS = frozenset(
    {"H", "B", "C", "N", "O", "F", "Si", "P", "S", "Cl", "Se", "Br", "I"}
)

_META_SOURCE_LABELS = {
    "doi": "DOI",
    "pmid": "PMID",
    "csd": "CSD",
    "vendor": "厂商",
    "other": "其它",
}
_META_ASPECT = {"protecting_group": "脱除条件", "chelation_metal": "脱除/脱金属条件"}


def _meta_aspect(kind: str) -> str:
    return _META_ASPECT.get(kind, "脱除条件")


def _normalize_sources(raw: Any) -> list[dict[str, str]]:
    """规范化 sources：每项 {type: doi|pmid|csd|vendor|other, id, note} → 带中文标签 label；空来源跳过。"""
    out: list[dict[str, str]] = []
    if not isinstance(raw, list):
        return out
    for item in raw:
        if isinstance(item, dict):
            typ = str(item.get("type", "") or "").strip().lower()
            ref = str(item.get("id", "") or item.get("ref", "") or "").strip()
            note = str(item.get("note", "") or "").strip()
        else:
            typ, ref, note = "other", str(item or "").strip(), ""
        if not ref:
            continue
        if typ not in _META_SOURCE_LABELS:
            typ = "other"
        out.append({"type": typ, "label": _META_SOURCE_LABELS[typ], "id": ref, "note": note})
    return out


def _meta_sources_txt(sources: list[dict[str, str]]) -> str:
    return "；".join(
        f"{s['label']} {s['id']}" + (f"（{s['note']}）" if s.get("note") else "")
        for s in sources
    )


def _meta_verified_state(record: dict[str, Any]) -> tuple[bool, str]:
    """只有 verified: true 且签署人/日期/来源齐全、脱除条件或正交性至少一项非空才算已核实。"""
    if not record.get("verified"):
        return False, "内置模板 verified: false（尚未人工文献核实并签署）"
    missing: list[str] = []
    if not record.get("verified_by"):
        missing.append("签署人 verified_by")
    if not record.get("verified_on"):
        missing.append("日期 verified_on")
    if not record.get("sources"):
        missing.append("来源 sources（DOI/PMID/CSD/厂商）")
    if not (record.get("removal_conditions") or record.get("orthogonality")):
        missing.append("脱除条件/正交性内容")
    if missing:
        return False, "模板标记 verified: true，但缺少" + "、".join(missing)
    return True, ""


def _meta_evidence(record: dict[str, Any]) -> list[Evidence]:
    evidence: list[Evidence] = []
    aspect = _meta_aspect(record["kind"])
    for src in record.get("sources") or []:
        typ, ref, note = src["type"], src["id"], src.get("note", "")
        if typ in ("doi", "pmid"):
            evidence.append(
                Evidence.literature(f"{src['label']} {ref}", boundary=f"{aspect}/正交性文献来源", note=note)
            )
        elif typ == "csd":
            evidence.append(
                Evidence.database(f"CSD {ref}", boundary="晶体结构数据库条目（不代表溶液构象）", note=note)
            )
        elif typ == "vendor":
            evidence.append(
                Evidence.database(f"厂商 {ref}", boundary="厂商说明书/目录信息（非独立文献）", note=note)
            )
        else:
            evidence.append(Evidence.literature(ref, boundary="未分类来源", note=note))
    evidence.append(
        Evidence.manual(
            f"{record['verified_by']} · {record['verified_on']}",
            "depiction.yaml 元数据人工核实签署",
        )
    )
    return evidence


def _meta_conclusion(record: dict[str, Any]) -> str:
    src_txt = _meta_sources_txt(record.get("sources") or [])
    return (
        f"{record['title']}：{_meta_aspect(record['kind'])}——{record.get('removal_conditions') or '未注明'}；"
        f"正交性——{record.get('orthogonality') or '未注明'}；"
        f"来源：{src_txt}；签署：{record['verified_by']}，{record['verified_on']}。"
    )


def _meta_unverified_line(record: dict[str, Any]) -> str:
    parts: list[str] = []
    if record.get("removal_conditions"):
        parts.append(f"{_meta_aspect(record['kind'])}：{record['removal_conditions']}")
    if record.get("orthogonality"):
        parts.append(f"正交性：{record['orthogonality']}")
    candidate = "；".join(parts) or "未收录"
    note_txt = str(record.get("note") or "").strip()
    if record.get("custom") and note_txt:
        candidate = f"{candidate}；自述说明：{note_txt}" if candidate != "未收录" else f"自述说明：{note_txt}"
    src_txt = _meta_sources_txt(record.get("sources") or []) or "未提供"
    reason = record.get("unverified_reason") or "未经人工文献核实"
    tail = "用户自述描述不作为结论" if record.get("custom") else "内置候选描述不作为结论"
    return (
        f"{record['title']}：{_meta_aspect(record['kind'])}与正交性未核实—待验证"
        f"（{reason}；{tail}——{candidate}；来源：{src_txt}）"
    )


def _meta_record(
    kind: str, key: str, title: str, entry: dict[str, Any], *, missing_reason: str = ""
) -> dict[str, Any]:
    record: dict[str, Any] = {
        "kind": kind,
        "key": key,
        "title": title,
        "removal_conditions": str(entry.get("removal_conditions") or "").strip(),
        "orthogonality": str(entry.get("orthogonality") or "").strip(),
        "note": str(entry.get("note") or "").strip(),
        "sources": _normalize_sources(entry.get("sources")),
        "verified": bool(entry.get("verified", False)),
        "verified_by": str(entry.get("verified_by") or "").strip(),
        "verified_on": str(entry.get("verified_on") or "").strip(),
        "verified_via": "",
        "unverified_reason": "",
        "conclusion": "",
        "evidence": [],
        "custom": bool(entry.get("custom", False)),
    }
    ok, reason = _meta_verified_state(record)
    if record["custom"]:
        ok, reason = False, "用户自定义模板，未经内置核验"
    if ok:
        record["verified_via"] = "内置模板（depiction.yaml）"
        record["conclusion"] = _meta_conclusion(record)
        record["evidence"] = [ev.render() for ev in _meta_evidence(record)]
    else:
        record["verified"] = False
        record["unverified_reason"] = missing_reason or reason
    return record


def _group_title(key: str, entry: dict[str, Any]) -> str:
    name = str(entry.get("name") or key)
    return f"保护基 {name}" if name.startswith(key) else f"保护基 {key}（{name}）"


def _structure_metadata(plan: _Plan, tpl: dict[str, Any]) -> list[dict[str, Any]]:
    """列出结构实际用到的保护基/金属的元数据记录（已核实 → conclusion；未核实 → 待验证）。"""
    groups_lib = tpl.get("protecting_groups") or {}
    metals_lib = tpl.get("chelation_metals") or {}
    out: list[dict[str, Any]] = []
    pform = plan.protected_form
    if pform is not None:
        nterm_group = str(pform.get("nterm_group") or "")
        used: list[str] = []
        if nterm_group and plan.prefix == str(pform.get("nterm_prefix", "")):
            used.append(nterm_group)
        for grp in plan.protected_groups:
            if str(grp) not in used:
                used.append(str(grp))
        for grp in used:
            entry = groups_lib.get(grp)
            if isinstance(entry, dict):
                out.append(_meta_record("protecting_group", grp, _group_title(grp, entry), entry))
            else:
                out.append(
                    _meta_record(
                        "protecting_group",
                        grp,
                        f"保护基 {grp}",
                        {},
                        missing_reason="不在 protecting_groups 元数据表内，未收录脱除条件/正交性/来源",
                    )
                )
    seen_metals: set[tuple[str, int]] = set()
    for binding in plan.metals:
        element = str(binding.get("element") or "")
        isotope = int(binding.get("isotope") or 0)
        if not element or (element, isotope) in seen_metals:
            continue
        seen_metals.add((element, isotope))
        entry = metals_lib.get(element)
        charge = _metal_charge(entry) if entry is not None else int(binding.get("charge", 0))
        isotope_txt = f"{isotope}{element}" if isotope else element
        title = f"金属 {isotope_txt}（电荷 {charge:+d}）"
        if isinstance(entry, dict):
            out.append(_meta_record("chelation_metal", element, title, entry))
        else:
            out.append(
                _meta_record(
                    "chelation_metal",
                    element,
                    title,
                    {"charge": charge},
                    missing_reason="不在 chelation_metals 元数据表内，未收录脱除条件/正交性/来源",
                )
            )
    return out


def _refresh_metadata_to_verify(structure: StructureDepiction) -> None:
    structure.to_verify = [
        _meta_unverified_line(m) for m in (structure.metadata or []) if not m.get("verified")
    ]


def sign_structure_metadata(structure: StructureDepiction, entry: Any) -> bool:
    """人工核实签署（复用 annotate / ManualEntry）：target=protecting_group|chelation_metal，
    field=verified；value（核实结论）、author（签署人）、date、note（依据/来源）均须非空。
    匹配到结构实际用到的元数据记录才生效并返回 True。"""
    if structure.status != "已渲染":
        return False
    kind = str(getattr(entry, "target", "") or "")
    if kind not in ("protecting_group", "chelation_metal"):
        return False
    if str(getattr(entry, "field", "") or "").strip() != "verified":
        return False
    value = str(getattr(entry, "value", "") or "").strip()
    author = str(getattr(entry, "author", "") or "").strip()
    date_txt = str(getattr(entry, "date", "") or "").strip()
    note = str(getattr(entry, "note", "") or "").strip()
    if not (value and author and date_txt and note):
        return False
    key = str(getattr(entry, "key", "") or "").strip()
    record: dict[str, Any] | None = None
    for item in structure.metadata or []:
        if item.get("kind") != kind:
            continue
        item_key = str(item.get("key", "")).strip()
        same = item_key.lower() == key.lower() if kind == "chelation_metal" else item_key == key
        if same:
            record = item
            break
    if record is None:
        return False
    record["verified"] = True
    record["verified_by"] = author
    record["verified_on"] = date_txt
    record["verified_via"] = "人工签署（annotate）"
    record["unverified_reason"] = ""
    record["conclusion"] = (
        f"{record['title']}（人工核实签署：{author}，{date_txt}）：{value}；依据/来源：{note}。"
    )
    ev_method = getattr(entry, "evidence", None)
    if callable(ev_method):
        record["evidence"] = [ev_method().render()]
    else:
        record["evidence"] = [Evidence.manual(f"{author} · {date_txt}", note).render()]
    _refresh_metadata_to_verify(structure)
    return True


def _metal_candidate_example(element: str, cand: dict[str, Any]) -> str:
    return f"{element}@{cand['raw']}"


@dataclass(frozen=True)
class DepictOptions:
    """整肽绘制的附加结构选项；默认只画线性前体（不猜测任何成环/标记/保护）。"""

    cyclization: str = "none"  # none / head-to-tail / sidechain / disulfide / staple / diaryl-ether / triazole / thioether
    disulfides: tuple[str, ...] = ()  # 二硫键配对 "i-j"（两个未修饰 Cys 的 1-based 位置）
    lactams: tuple[str, ...] = ()  # 内酰胺配对 "i-j" / "N-j" / "i-C"（胺基端-羧基端）
    labels: tuple[str, ...] = ()  # "NAME"（仅说明）或 "NAME@SITE"（SITE=N 或残基位置，如 K4 / 4）；PEGn/mPEGn 须写离散 n
    protected: str = "none"  # none / protected_forms 键（基础形式或 variant_of 变体，如 fmoc-tbu、fmoc-tbu-mtt）
    staples: tuple[str, ...] = ()  # 烃基订书肽配对 "i-j"（两个未修饰 S5/R8 残基）
    diaryl_ethers: tuple[str, ...] = ()  # 二芳基醚配对 "i-j"（一个未修饰 3-I-Tyr 与一个 Tyr）
    protections: tuple[str, ...] = ()  # --protect 覆盖："RES=GROUP" 或 "POS=GROUP"（须配合 protected 基础形式）
    metals: tuple[str, ...] = ()  # 金属螯合："ELEMENT" 或 "ELEMENT@TARGET"（绑定到已连接的螯合剂标记）
    salts: tuple[str, ...] = ()  # 盐形式："NAME:COUNT"（显式化学计量，如 tfa:2）
    triazoles: tuple[str, ...] = ()  # 三唑环化配对 "SITE1-SITE2"（一侧 Azide 标记、一侧 Alkyne 标记）
    thioethers: tuple[str, ...] = ()  # 硫醚环化配对 "SITE1-SITE2"（一侧 Maleimide 标记、一侧未修饰 Cys）
    overlay: str = ""  # 用户自定义模板 overlay YAML 路径（只增不改；报告中标注未经内置核验，仍走闭环校验）
    axial_water: int = 0  # 每个金属螯合中心的轴向水分子数（0–4，显式声明；须配合 metals）
    counterions: tuple[str, ...] = ()  # 反离子 "NAME:COUNT"（仅平衡金属螯合物净形式电荷，显式化学计量）
    protonations: tuple[str, ...] = ()  # 显式质子化位点 "N" 或 "[前缀]位置"（须配合一元酸 salts）
    resin: str = ""  # 树脂结合态连接子键（wang / 2-ctc / rink-amide；空表示无）


def options_from_context(ctx: AnalysisContext) -> DepictOptions:
    """把分析上下文中的成环/标记/保护/金属/盐/环化反应字段转成绘制选项。"""
    return _normalize_options(
        DepictOptions(
            cyclization=str(getattr(ctx, "cyclization", "") or "none"),
            disulfides=tuple(getattr(ctx, "disulfides", ()) or ()),
            lactams=tuple(getattr(ctx, "lactams", ()) or ()),
            labels=tuple(getattr(ctx, "labels", ()) or ()),
            protected=str(getattr(ctx, "protected", "") or "none"),
            staples=tuple(getattr(ctx, "staples", ()) or ()),
            diaryl_ethers=tuple(getattr(ctx, "diaryl_ethers", ()) or ()),
            protections=tuple(getattr(ctx, "protections", ()) or ()),
            metals=tuple(getattr(ctx, "metals", ()) or ()),
            salts=tuple(getattr(ctx, "salts", ()) or ()),
            triazoles=tuple(getattr(ctx, "triazoles", ()) or ()),
            thioethers=tuple(getattr(ctx, "thioethers", ()) or ()),
            overlay=str(getattr(ctx, "overlay", "") or ""),
            axial_water=getattr(ctx, "axial_water", 0) or 0,
            counterions=tuple(getattr(ctx, "counterions", ()) or ()),
            protonations=tuple(getattr(ctx, "protonations", ()) or ()),
            resin=str(getattr(ctx, "resin", "") or ""),
        )
    )


def _normalize_options(options: DepictOptions | None) -> DepictOptions:
    if options is None:
        return DepictOptions()

    def _clean(values: tuple[str, ...] | list[str]) -> tuple[str, ...]:
        return tuple(str(v).strip() for v in values if str(v).strip())

    try:
        axial_water = int(options.axial_water)
    except (TypeError, ValueError):
        axial_water = -1

    return DepictOptions(
        cyclization=(str(options.cyclization or "none")).strip() or "none",
        disulfides=_clean(options.disulfides),
        lactams=_clean(options.lactams),
        labels=_clean(options.labels),
        protected=(str(options.protected or "none")).strip() or "none",
        staples=_clean(options.staples),
        diaryl_ethers=_clean(options.diaryl_ethers),
        protections=_clean(options.protections),
        metals=_clean(options.metals),
        salts=_clean(options.salts),
        triazoles=_clean(options.triazoles),
        thioethers=_clean(options.thioethers),
        overlay=(str(options.overlay or "")).strip(),
        axial_water=axial_water,
        counterions=_clean(options.counterions),
        protonations=_clean(options.protonations),
        resin=(str(options.resin or "")).strip(),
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
    lactam_pairs: list[tuple[int | str, int | str]] = field(default_factory=list)  # (胺基端, 羧基端；N/C 表示主链端)
    staple_pairs: list[tuple[int, int]] = field(default_factory=list)
    diaryl_ether_pairs: list[tuple[int, int]] = field(default_factory=list)  # (3-I-Tyr 位置, Tyr 位置)
    triazole_pairs: list[dict[str, Any]] = field(default_factory=list)  # 三唑环化记录 {raw, azide_raw, alkyne_raw}
    thioether_pairs: list[dict[str, Any]] = field(default_factory=list)  # 硫醚环化记录 {raw, cys_pos, maleimide_raw}
    site_labels: list[tuple[str, str, int | None, str]] = field(default_factory=list)  # (名称, nterm/sidechain, 位置, 原始写法)
    metals: list[dict[str, Any]] = field(default_factory=list)  # 金属螯合绑定记录
    salts: list[dict[str, Any]] = field(default_factory=list)  # 盐形式记录
    axial_waters: int = 0  # 已校验的每个金属中心轴向水数（0 表示未指定）
    counterions: list[dict[str, Any]] = field(default_factory=list)  # 反离子记录（平衡金属螯合物电荷）
    protonations: list[dict[str, Any]] = field(default_factory=list)  # 显式质子化位点记录
    resin: dict[str, Any] | None = None  # 树脂结合态连接子记录
    protected_form: dict[str, Any] | None = None
    protected_groups: list[str] = field(default_factory=list)  # 与 units 对应的侧链保护基名
    overlay: dict[str, str] | None = None  # 模板 overlay 信息 {file, name, version}
    custom_templates: list[dict[str, str]] = field(default_factory=list)  # 实际用到的自定义模板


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


_CUSTOM_SECTION = {
    "label": "labels",
    "salt": "salts",
    "protecting_group": "protecting_groups",
    "protected_form": "protected_forms",
    "chelator": "chelators",
    "chelation_metal": "chelation_metals",
}


def _used_custom_templates(plan: _Plan, ov: TemplateOverlay) -> list[dict[str, str]]:
    """列出本次结构中实际用到的 overlay 自定义模板（kind/key/source）。"""
    out: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    entries = ov.entries

    def add(kind: str, key: str) -> None:
        if (kind, key) in seen:
            return
        seen.add((kind, key))
        entry = (entries.get(_CUSTOM_SECTION[kind]) or {}).get(key) or {}
        out.append({"kind": kind, "key": key, "source": str(entry.get("source") or "")})

    custom_labels = set(entries.get("labels") or {})
    for name, _site_kind, _pos, _raw in plan.site_labels:
        if name in custom_labels:
            add("label", name)
    custom_salts = set(entries.get("salts") or {})
    for salt in plan.salts:
        if salt.get("key") in custom_salts:
            add("salt", str(salt["key"]))
    custom_groups = set(entries.get("protecting_groups") or {})
    if plan.protected_form is not None:
        pform = plan.protected_form
        used_groups = [str(g) for g in plan.protected_groups]
        nterm_group = str(pform.get("nterm_group") or "")
        if nterm_group and plan.prefix == str(pform.get("nterm_prefix", "")):
            used_groups.append(nterm_group)
        for grp in used_groups:
            if grp in custom_groups:
                add("protecting_group", grp)
    custom_forms = set(entries.get("protected_forms") or {})
    if plan.options.protected in custom_forms:
        add("protected_form", plan.options.protected)
    custom_chelators = set(entries.get("chelators") or {})
    custom_metals = set(entries.get("chelation_metals") or {})
    for binding in plan.metals:
        label_name = str(binding.get("label_name") or "")
        if label_name in custom_chelators:
            add("chelator", label_name)
        element = str(binding.get("element") or "")
        if element in custom_metals:
            add("chelation_metal", element)
    return out


def _salt_protonation_split(plan: _Plan) -> list[tuple[dict[str, Any], int]]:
    """按 plan.salts 顺序为显式质子化位点分配酸分子；返回 [(salt, 去质子化成对阴离子份数)]。"""
    left = len(plan.protonations)
    out: list[tuple[dict[str, Any], int]] = []
    for salt in plan.salts:
        take = min(left, int(salt["count"]))
        left -= take
        out.append((salt, take))
    return out


def _append_metal_notes(plan: _Plan) -> None:
    """金属螯合说明（含核素/轴向水/反离子的显式声明边界）。"""
    n_w = plan.axial_waters
    has_ci = bool(plan.counterions)
    for binding in plan.metals:
        element = str(binding.get("element") or "")
        iso = int(binding.get("isotope") or 0)
        iso_txt = f"{iso}{element}" if iso else element
        charge = int(binding.get("charge") or 0)
        o_donors = int(binding.get("o_donors") or 0)
        donors_txt = str(binding.get("donors_txt") or binding.get("label_name") or "")
        net_charge = charge - o_donors
        unspecified = ["配位几何"]
        if not n_w:
            unspecified.append("轴向水")
        unspecified.append("第二配位层")
        if not has_ci:
            unspecified.append("抗衡离子")
        if not iso:
            unspecified.append("同位素")
        unspec_txt = (
            "、".join(unspecified[:-1]) + "或" + unspecified[-1]
            if len(unspecified) > 1
            else unspecified[0]
        )
        mass_txt = "精确质量按" + (
            f"指定核素（{iso_txt}）与其余元素最常见同位素组成" if iso else "最常见同位素组成"
        )
        if n_w:
            mass_txt += f"，并计入轴向水 {n_w}×H2O"
        plan.notes.append(
            f"金属螯合：{iso_txt}（形式电荷 {charge:+d}）结合到标记 {binding.get('label_raw', '')}；"
            f"配位按 {donors_txt} 计，总形式电荷 {charge:+d} − 去质子化 = {net_charge:+d}；"
            f"图中只表示配位连接（N/O 给体 → 金属），不指定{unspec_txt}；"
            f"{mass_txt}；实际螯合物种/配位结构未验证。"
        )
        if binding.get("chel_custom"):
            extra_note = str(binding.get("chel_note") or "").strip()
            plan.notes.append(
                f"螯合剂 {binding['label_name']}：用户自定义模板，未经内置核验（给体数 N={binding['n_donors']}、"
                f"O={binding['o_donors']} 为使用者自述，来源：{binding.get('chel_source', '')}）"
                + (f"；{extra_note}" if extra_note else "")
                + "；仍按给体数校验并与结构闭环核对。"
            )
        if binding.get("metal_custom"):
            extra_note = str(binding.get("metal_note") or "").strip()
            plan.notes.append(
                f"金属 {element}：用户自定义模板，未经内置核验（形式电荷 {charge:+d} 为使用者自述，"
                f"来源：{binding.get('metal_source', '')}）"
                + (f"；{extra_note}" if extra_note else "")
                + "；配位与质量仍按闭环校验。"
            )
        if iso:
            mass = float(binding.get("isotope_mass") or 0.0)
            common = float(binding.get("isotope_common") or 0.0)
            delta = float(binding.get("isotope_delta") or 0.0)
            plan.notes.append(
                f"同位素：金属 {binding.get('raw', '')} 指定为核素 {iso_txt}（质量数 {iso}；核素质量 {mass:.6f} Da，"
                f"取自 RDKit 周期表）；相对最常见同位素（{common:.6f} Da）精确质量差 {delta:+.6f} Da；"
                "分子式不体现同位素差异；不表示同位素丰度/比活度/放射化学纯度或核素来源；"
                "未指定同位素的其余原子按最常见天然同位素组成计算。"
            )
    if n_w:
        plan.notes.append(
            f"轴向水：按显式声明为每个金属螯合中心添加 {n_w} 个水分子配体（O→金属 配位键；"
            f"共 {len(plan.metals)} 个金属中心、{n_w * len(plan.metals)}×H2O）；水分子数目由使用者给出，非内置结论；"
            "不推断实际配位数/配位几何/水分子取向/质子交换或第二配位层；精确质量与分子式计入这些 H2O。"
        )
    if plan.counterions:
        net_metal = sum(int(b["charge"]) - int(b["o_donors"]) for b in plan.metals)
        for ci in plan.counterions:
            count = int(ci["count"])
            charge = int(ci["charge"])
            plan.notes.append(
                f"反离子：{count}×{ci['name']}（电荷 {charge:+d}；来源：{ci.get('source', '')}）；"
                f"用于平衡金属螯合物净形式电荷 {net_metal:+d}（Σ 反离子电荷×计量 = {-net_metal:+d}，总形式电荷 0）；"
                "在图中与螯合物并列绘制，仅表示显式计量离子对组成，不指定离子对、溶剂化、质子化位点或实际溶液物种；"
                "分子式/精确质量包含反离子。"
            )
            if ci.get("custom"):
                extra_note = str(ci.get("note") or "").strip()
                plan.notes.append(
                    f"反离子 {ci['key']}：用户自定义模板，未经内置核验（来源：{ci.get('source', '')}）"
                    + (f"；{extra_note}" if extra_note else "")
                )


def _append_salt_notes(plan: _Plan) -> None:
    """盐形式说明：默认按中性计量加合物；有显式质子化时按酸分子去质子化配对说明。"""
    split = _salt_protonation_split(plan)
    has_prot = bool(plan.protonations)
    for salt, deprot in split:
        count = int(salt["count"])
        if has_prot:
            if deprot == count:
                plan.notes.append(
                    f"盐形式：{count} × {salt['name']}；其中 {deprot} 个酸分子各提供 1 个质子给显式质子化位点，"
                    "去质子化为一份共轭碱阴离子（−1）并与质子化位点（+1）配对绘制；"
                    "总形式电荷不变，分子式/精确质量与中性盐加合物相同（仅质子转移）；"
                    "只表示显式指定的 1:1 离子对示意，不指定其他质子化位点/质子化平衡或实际溶液物种。"
                )
            elif deprot == 0:
                plan.notes.append(
                    f"盐形式：{count} × {salt['name']}；按中性化学计量加合物（肽·{count} 酸）表示组成，"
                    "在图中与肽并列绘制，不指定质子转移/离子对（本盐记录未用于显式质子化位点）；"
                    "实际盐组成/反离子归属依赖 pH、纯化与冻干条件，仅表示组成与质量。"
                )
            else:
                plan.notes.append(
                    f"盐形式：{count} × {salt['name']}；其中 {deprot} 个酸分子各提供 1 个质子给显式质子化位点，"
                    f"其余 {count - deprot} 个按中性化学计量加合物（肽·{count - deprot} 酸）与肽并列绘制；"
                    "不指定其余酸分子的质子转移/离子对；实际盐组成/反离子归属依赖 pH、纯化与冻干条件，仅表示组成与质量。"
                )
        else:
            plan.notes.append(
                f"盐形式：{count} × {salt['name']}；按中性化学计量加合物（肽·{count} 酸）表示组成，"
                "在图中与肽并列绘制，不指定质子转移/质子化位点或离子对；"
                "实际盐组成/反离子归属依赖 pH、纯化与冻干条件，仅表示组成与质量。"
            )
        if salt.get("custom"):
            extra_note = str(salt.get("note") or "").strip()
            plan.notes.append(
                f"盐形式 {salt['key']}：用户自定义模板，未经内置核验（来源：{salt.get('source', '')}）"
                + (f"；{extra_note}" if extra_note else "")
            )
    if has_prot:
        allocated: list[dict[str, Any]] = []
        for salt, deprot in split:
            allocated.extend([salt] * deprot)
        for idx, p in enumerate(plan.protonations):
            salt = allocated[idx] if idx < len(allocated) else {}
            plan.notes.append(
                f"显式质子化：{p['site_txt']} 加质子（形式电荷 +1；伯胺 –NH3⁺，N 端 Pro 为 –NH2⁺–）；"
                f"由 1 个 {salt.get('name', '酸')} 分子提供质子，该分子去质子化为一份共轭碱阴离子（−1）并与质子化位点配对绘制；"
                "总形式电荷不变（0），分子式/精确质量与中性盐加合物相同（仅质子转移）；"
                "只表示显式指定的 1:1 离子对示意，不表示 pKa/质子化平衡/其他质子化位点或实际溶液物种。"
            )


def _resin_delta(resin: dict[str, Any]) -> dict[str, int]:
    """树脂结合净增量 = 连接子分子式（含 * 对应氢）− H2O（成酯/成酰胺脱水）。"""
    counts = _formula_counts(str(resin.get("formula") or ""))
    return _add_counts(counts, {k: -v for k, v in _H2O_COUNTS.items()})


def _append_resin_note(plan: _Plan) -> None:
    resin = plan.resin
    if resin is None:
        return
    delta = _resin_delta(resin)
    plan.notes.append(
        f"树脂结合态：{resin['name']}（{resin.get('description', '')}）；"
        "肽 C 端羧基与树脂连接子（羟基/氨基）缩合成酯键/酰胺键并脱去 H2O，"
        f"净增 {render_formula(delta)}；SMILES 中 * 为聚合物载体连接点（载体聚合物链/交联度/粒径/载量不绘制）；"
        f"{resin.get('cleavage', '')}；仅表示连接子结构，不表示树脂载量/连接效率/残余连接子或裂解条件；"
        f"模板来源：{resin.get('source', '')}"
        + (f"；{resin['note']}" if resin.get("note") else "")
    )


def _resolve(parsed: ParsedSequence, options: DepictOptions | None = None) -> _Plan:
    opts = _normalize_options(options)
    tpl, overlay = _resolve_templates(opts.overlay)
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

    res_by_pos = {r.pos: r for r in parsed.residues}
    n_res = len(parsed.residues)
    natural_set = set(natural)
    groups_lib = tpl.get("protecting_groups") or {}
    pos_overrides: dict[int, tuple[str, str, str]] = {}  # pos -> (group, selector_key, raw)

    # ---- 保护形式 ----
    pform: dict[str, Any] | None = None
    protections = list(opts.protections)
    if opts.protected not in ("", "none"):
        pform = _effective_protected_form(tpl, opts.protected)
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
            if protections:
                pform = _copy_protected_form(pform)
                applied_txt: list[str] = []
                group_avail = "、".join(groups_lib) or "（无）"
                for raw in protections:
                    if "=" not in raw:
                        token = raw.strip()
                        if token in groups_lib:
                            extra = (
                                f"；{token} 是保护基名：请写成 TARGET={token}"
                                + _protect_group_hint(
                                    parsed, token, groups_lib[token], natural_set, mention_applicable=True
                                )
                            )
                        else:
                            extra = (
                                f"；{_protect_sequence_overview_txt(parsed, groups_lib, natural_set)}"
                                + _protect_target_groups_txt(token, res_by_pos, groups_lib, natural_set)
                                + "；可用 --protect-list 只读查看各位点与可用保护基"
                            )
                        plan.unresolved.append(
                            _unresolved(
                                None,
                                raw,
                                "--protect 格式应为 TARGET=GROUP（如 K=Mtt、K3=Alloc；不猜测保护基位置）" + extra,
                            )
                        )
                        continue
                    lhs_raw, grp_raw = (part.strip() for part in raw.split("=", 1))
                    if not lhs_raw or not grp_raw:
                        extra = "；" + _protect_sequence_overview_txt(parsed, groups_lib, natural_set)
                        plan.unresolved.append(
                            _unresolved(
                                None,
                                raw,
                                "--protect 格式应为 TARGET=GROUP（目标与保护基均不能为空）" + extra,
                            )
                        )
                        continue
                    group = groups_lib.get(grp_raw)
                    if group is None:
                        similar = next(
                            (k for k in groups_lib if k.lower() == grp_raw.lower() and k != grp_raw), ""
                        )
                        if similar:
                            extra = f"；是否指 {similar}（保护基名区分大小写）"
                        else:
                            extra = _protect_target_groups_txt(lhs_raw, res_by_pos, groups_lib, natural_set)
                        plan.unresolved.append(
                            _unresolved(
                                None,
                                raw,
                                f"未内置保护基 {grp_raw} 的结构模板（不猜测结构；已内置：{group_avail}）" + extra,
                            )
                        )
                        continue
                    unit_map = group.get("units") or {}
                    site_match = _SITE_RE.match(lhs_raw)
                    if site_match:
                        prefix_txt, pos_txt = site_match.group(1), site_match.group(2)
                        pos = int(pos_txt)
                        if pos not in res_by_pos:
                            plan.unresolved.append(
                                _unresolved(
                                    None,
                                    raw,
                                    f"--protect 位点 {lhs_raw} 超出序列范围（1–{n_res}）"
                                    + _protect_group_hint(
                                        parsed, grp_raw, group, natural_set, mention_applicable=True
                                    ),
                                )
                            )
                            continue
                        r = res_by_pos[pos]
                        if prefix_txt:
                            allowed = {r.aa, r.alias or "", r.label}
                            if r.alias in D_ALIAS_TO_AA:
                                allowed.add(D_ALIAS_TO_AA[r.alias])
                            if prefix_txt not in allowed:
                                plan.unresolved.append(
                                    _unresolved(
                                        None,
                                        raw,
                                        f"--protect 位点前缀 {prefix_txt} 与第 {pos} 位残基 {r.label} 不符"
                                        + _protect_group_hint(
                                            parsed, grp_raw, group, natural_set, mention_applicable=True
                                        ),
                                    )
                                )
                                continue
                        if r.mods:
                            plan.unresolved.append(
                                _unresolved(
                                    None,
                                    raw,
                                    f"位置 {pos} 残基 {r.label} 带修饰，--protect 不能覆盖带额外修饰的残基（不猜测组合结构）"
                                    + _protect_group_hint(
                                        parsed, grp_raw, group, natural_set, mention_applicable=True
                                    ),
                                )
                            )
                            continue
                        selector_key = _residue_protect_selector(r, natural_set)
                        if selector_key is None or selector_key not in unit_map:
                            avail_here = (
                                _protect_groups_for_selector(groups_lib, selector_key)
                                if selector_key is not None
                                else []
                            )
                            extra = ""
                            if avail_here:
                                extra = f"；第 {pos} 位 {r.label} 可用保护基：{'、'.join(avail_here)}"
                            extra += _protect_group_hint(parsed, grp_raw, group, natural_set)
                            plan.unresolved.append(
                                _unresolved(
                                    None,
                                    raw,
                                    f"保护基 {grp_raw} 不适用于第 {pos} 位残基 {r.label}"
                                    f"（{grp_raw} 适用残基：{_protect_group_applicable_txt(group)}）" + extra,
                                )
                            )
                            continue
                        if pos in pos_overrides:
                            plan.unresolved.append(_unresolved(None, raw, f"--protect 位点 {pos} 重复指定"))
                            continue
                        pos_overrides[pos] = (grp_raw, selector_key, raw)
                        pform.setdefault("groups", {})[grp_raw] = str(group["formula"])
                        applied_txt.append(f"{lhs_raw}→{grp_raw}")
                        continue
                    selector = _normalize_protect_selector(lhs_raw, natural_set)
                    if selector is None:
                        plan.unresolved.append(
                            _unresolved(
                                None,
                                raw,
                                f"无法识别的 --protect 目标 {lhs_raw}（可用：残基单字母如 K/C/H/R、D-K/D-Lys、"
                                "别名 Orn/Dab/Dap，或位点如 K3/3；不猜测目标残基）"
                                f"；{_protect_sequence_overview_txt(parsed, groups_lib, natural_set)}",
                            )
                        )
                        continue
                    if selector in _AMINE_ALIASES:
                        if selector not in unit_map:
                            plan.unresolved.append(
                                _unresolved(
                                    None,
                                    raw,
                                    f"保护基 {grp_raw} 不适用于残基 {lhs_raw}"
                                    f"（{grp_raw} 适用残基：{_protect_group_applicable_txt(group)}）"
                                    + _protect_group_hint(parsed, grp_raw, group, natural_set),
                                )
                            )
                            continue
                        pform["alias_units"][selector] = unit_map[selector]
                        pform["alias_groups"][selector] = grp_raw
                    else:
                        if selector not in unit_map or f"D-{selector}" not in unit_map:
                            plan.unresolved.append(
                                _unresolved(
                                    None,
                                    raw,
                                    f"保护基 {grp_raw} 不适用于残基 {lhs_raw}"
                                    f"（{grp_raw} 适用残基：{_protect_group_applicable_txt(group)}）"
                                    + _protect_group_hint(parsed, grp_raw, group, natural_set),
                                )
                            )
                            continue
                        pform["natural_units"][selector] = unit_map[selector]
                        pform["d_units"][selector] = unit_map[f"D-{selector}"]
                        pform["natural_groups"][selector] = grp_raw
                        pform["d_groups"][selector] = grp_raw
                    pform.setdefault("groups", {})[grp_raw] = str(group["formula"])
                    applied_txt.append(f"{lhs_raw}→{grp_raw}")
                if applied_txt:
                    pform["name"] = f"{pform['name']}（覆盖：{'、'.join(applied_txt)}）"
                    pform["description"] = f"{pform.get('description', '')}；--protect 覆盖：{'、'.join(applied_txt)}"
                    pform["notes"] = [
                        *list(pform.get("notes") or []),
                        f"--protect 覆盖保护基：{'、'.join(applied_txt)}；未指定残基维持 {opts.protected} 的保护策略；"
                        "覆盖组合按 protecting_groups 模板拼接并独立校验分子式/质量，正交性与脱除条件未验证。",
                    ]
            plan.protected_form = pform
            plan.notes.append(
                f"保护形式：{pform['name']}（{pform.get('description', '')}）。仅表示保护前体结构，非最终产物。"
            )
            for note in pform.get("notes") or []:
                plan.notes.append(str(note))
    if protections and pform is None:
        if opts.protected in ("", "none"):
            available = "、".join(["none", *protected_forms])
            reason = (
                "覆盖保护基需同时指定 --protected 基础形式（如 --protected fmoc-tbu）；未给出保护形式时不猜测保护基位置"
                f"；可选保护形式：{available}"
                f"；{_protect_sequence_overview_txt(parsed, groups_lib, natural_set)}"
            )
        else:
            reason = f"保护形式 {opts.protected} 未内置，无法应用 --protect 覆盖"
        plan.unresolved.append(_unresolved(None, "--protect", reason))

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
        if r.pos in pos_overrides:
            grp, selector_key, _raw = pos_overrides[r.pos]
            unit = groups_lib[grp]["units"][selector_key]
            if r.alias:
                ov_kind = "d" if (r.alias in D_ALIAS_TO_AA and D_ALIAS_TO_AA[r.alias] in d_units) else "alias"
            else:
                ov_kind = "natural"
            plan.units.append((r, unit, ov_kind))
            plan.protected_groups.append(grp)
            continue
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

    # ---- 侧链内酰胺（侧链-侧链 / 侧链-主链） ----
    used_lac: set[int | str] = set()
    for raw in opts.lactams:
        pair = _parse_lactam_pair(raw)
        if pair is None:
            plan.unresolved.append(
                _unresolved(
                    None,
                    raw,
                    "侧链内酰胺配对格式应为 i-j（侧链-侧链，如 1-5）、N-j（N 端 α-氨基–侧链羧基，如 N-2）"
                    "或 i-C（侧链伯胺–C 端 α-羧基，如 1-C）",
                )
            )
            continue
        a, b = pair
        str_ends = [x for x in (a, b) if isinstance(x, str)]
        if len(set(str_ends)) > 1:
            plan.unresolved.append(
                _unresolved(
                    None,
                    raw,
                    "N 端与 C 端之间成酰胺键属于头尾成环，请改用 --cyclization head-to-tail（不按侧链内酰胺处理）",
                )
            )
            continue
        if len(str_ends) == 2:
            plan.unresolved.append(
                _unresolved(
                    None,
                    raw,
                    "侧链-主链内酰胺两端不能同为 N 或同为 C（格式为 N-j 或 i-C）",
                )
            )
            continue
        int_ends = [x for x in (a, b) if isinstance(x, int)]
        for pos_check in int_ends:
            if pos_check not in res_by_pos:
                plan.unresolved.append(_unresolved(None, raw, f"侧链内酰胺位置超出序列范围（1–{n_res}）"))
                break
        else:
            pass
        if any(p not in res_by_pos for p in int_ends):
            continue
        if len(int_ends) == 2 and int_ends[0] == int_ends[1]:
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
        if len(int_ends) == 2 and len(str_ends) == 0:
            i, j = a, b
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
            continue
        if "N" in (a, b):
            j = b if a == "N" else a
            rj = res_by_pos[j]
            bad = None
            if parsed.nterm_mods:
                bad = "N 端已有修饰，N 端 α-氨基不能参与侧链-主链内酰胺"
            elif plan.head_to_tail:
                bad = "N 端已参与头尾成环，不能参与侧链-主链内酰胺"
            elif "N" in used_lac:
                bad = "N 端 α-氨基已用于其他侧链-主链内酰胺成键（每个主链端基只成键一次）"
            elif j in used_lac:
                bad = f"位置 {j} 已出现在其他侧链内酰胺配对中（每个侧链官能团只成键一次）"
            elif not _is_carboxyl_acceptor(rj):
                bad = (
                    f"侧链-主链内酰胺 N-{j} 需要第 {j} 位为未修饰侧链羧基（Asp/Glu），"
                    f"当前为 {rj.label}"
                )
            if bad:
                plan.unresolved.append(_unresolved(None, raw, bad))
                continue
            used_lac.update(("N", j))
            plan.lactam_pairs.append(("N", j))
            first = parsed.residues[0]
            plan.notes.append(
                f"侧链-主链内酰胺：第 {first.pos} 位 {first.label} 的 N 端 α-氨基 — 第 {j} 位 {rj.label} 侧链羧基（脱去 H2O）。"
            )
            continue
        i = b if a == "C" else a  # i-C 或 C-i 归一为侧链供体 i + C 端受体
        ri = res_by_pos[i]
        bad = None
        if parsed.cterm_mods:
            bad = "C 端已有修饰，C 端 α-羧基不能参与侧链-主链内酰胺"
        elif plan.head_to_tail:
            bad = "C 端已参与头尾成环，不能参与侧链-主链内酰胺"
        elif "C" in used_lac:
            bad = "C 端 α-羧基已用于其他侧链-主链内酰胺成键（每个主链端基只成键一次）"
        elif i in used_lac:
            bad = f"位置 {i} 已出现在其他侧链内酰胺配对中（每个侧链官能团只成键一次）"
        elif not _is_amine_donor(ri):
            bad = (
                f"侧链-主链内酰胺 {i}-C 需要第 {i} 位为未修饰侧链伯胺（Lys/Orn/Dab/Dap），"
                f"当前为 {ri.label}"
            )
        if bad:
            plan.unresolved.append(_unresolved(None, raw, bad))
            continue
        used_lac.update((i, "C"))
        plan.lactam_pairs.append((i, "C"))
        last = parsed.residues[-1]
        plan.notes.append(
            f"侧链-主链内酰胺：第 {i} 位 {ri.label} 侧链伯胺 — 第 {last.pos} 位 {last.label} 的 C 端 α-羧基（脱去 H2O）。"
        )

    # ---- 标记 / 偶联物 ----
    nterm_label: str | None = None
    sidechain_label: dict[int, str] = {}
    label_nterm_free = not parsed.nterm_mods and not plan.head_to_tail and "N" not in used_lac
    label_lac_blocked = {p for p in used_lac if isinstance(p, int)}

    def _sites_hint(*, nterm_ok: bool | None = None) -> str:
        return _label_sites_txt(
            parsed,
            nterm_ok=(label_nterm_free and nterm_label is None) if nterm_ok is None else nterm_ok,
            blocked_positions=label_lac_blocked | set(sidechain_label),
        )

    for raw in opts.labels:
        if "@" not in raw:
            if raw in parsed.nterm_mods or raw in parsed.cterm_mods:
                plan.notes.append(
                    f"标记/偶联物 `{raw}` 未指定连接位点；序列端基已含同名修饰，已体现在二维结构式中。"
                )
            else:
                plan.notes.append(
                    f"标记/偶联物 `{raw}` 未指定连接位点（写作 {raw}@N 或 {raw}@<残基位置> 才绘制），二维结构式未体现该标记"
                    + _sites_hint()
                    + "。"
                )
            continue
        name, site = (part.strip() for part in raw.split("@", 1))
        if not name:
            plan.unresolved.append(
                _unresolved(None, raw, "标记/偶联物名称不能为空（写作 NAME@N 或 NAME@<残基位置>）")
            )
            continue
        try:
            spec = _label_material(tpl, name)
        except DepictionError as exc:
            plan.unresolved.append(_unresolved(None, raw, str(exc)))
            continue
        note_key = spec.get("note_key", name)
        if not site:
            plan.unresolved.append(
                _unresolved(
                    None,
                    raw,
                    f"未指定 {name} 的连接位点（写作 {name}@N 或 {name}@<残基位置>，如 {name}@N、{name}@K4）"
                    + _sites_hint(),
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
                plan.unresolved.append(
                    _unresolved(
                        None, raw, "N 端已有修饰，不能同时连接标记/偶联物" + _sites_hint(nterm_ok=False)
                    )
                )
                continue
            if plan.head_to_tail:
                plan.unresolved.append(
                    _unresolved(
                        None, raw, "N 端已参与头尾成环，不能再连接标记/偶联物" + _sites_hint(nterm_ok=False)
                    )
                )
                continue
            if "N" in used_lac:
                plan.unresolved.append(
                    _unresolved(
                        None,
                        raw,
                        "N 端 α-氨基已用于侧链-主链内酰胺成键，不能再连接标记/偶联物" + _sites_hint(nterm_ok=False),
                    )
                )
                continue
            if nterm_label is not None:
                plan.unresolved.append(
                    _unresolved(
                        None, raw, "N 端已有其他标记/偶联物" + _sites_hint(nterm_ok=False)
                    )
                )
                continue
            nterm_label = name
            plan.site_labels.append((name, "nterm", None, raw))
            first = parsed.residues[0] if parsed.residues else None
            where = f"N 端（第 1 位 {first.label} 的 α-氨基）" if first else "N 端"
            plan.notes.append(_label_link_note(name, spec, where))
            if note_key in label_notes:
                plan.notes.append(f"标记/偶联物 {name}：{label_notes[note_key]}")
            continue
        match = _SITE_RE.match(site)
        if not match:
            plan.unresolved.append(
                _unresolved(
                    None,
                    raw,
                    f"无法识别的连接位点 {site}（N 端写 @N；侧链伯胺写 @<残基位置>，如 @K4 或 @4）"
                    + _sites_hint(),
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
                    _unresolved(
                        None,
                        raw,
                        f"位点前缀 {prefix_txt} 与第 {pos} 位残基 {r.label} 不符" + _sites_hint(),
                    )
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
            plan.unresolved.append(_unresolved(None, raw, reason + _sites_hint()))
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
        plan.notes.append(_label_link_note(name, spec, f"第 {pos} 位 {r.label} 侧链伯胺"))
        if note_key in label_notes:
            plan.notes.append(f"标记/偶联物 {name}：{label_notes[note_key]}")

    # ---- 订书肽（烃基订书 RCM） ----
    used_staple: set[int] = set()
    for raw in opts.staples:
        pair = _parse_pair(raw)
        if pair is None:
            plan.unresolved.append(
                _unresolved(None, raw, "订书肽配对格式应为 i-j（两个指定残基的 1-based 位置，如 3-7）")
            )
            continue
        i, j = pair
        if i not in res_by_pos or j not in res_by_pos:
            plan.unresolved.append(_unresolved(None, raw, f"订书肽位置超出序列范围（1–{n_res}）"))
            continue
        if i == j:
            plan.unresolved.append(_unresolved(None, raw, "订书肽需要两个不同的残基"))
            continue
        if pform is not None:
            plan.unresolved.append(
                _unresolved(
                    None,
                    raw,
                    f"保护形式 {p_name} 与订书肽成环冲突（请脱保护或改用 --protected none）",
                )
            )
            continue
        ri, rj = res_by_pos[i], res_by_pos[j]
        bad = None
        if ri.mods or ri.alias not in ("S5", "R8"):
            bad = (
                f"位置 {i} 残基 {ri.label} 不是未修饰的 S5 或 R8 订书肽残基"
                "（不猜测其他烯烃成环方式）"
            )
        elif rj.mods or rj.alias not in ("S5", "R8"):
            bad = (
                f"位置 {j} 残基 {rj.label} 不是未修饰的 S5 或 R8 订书肽残基"
                "（不猜测其他烯烃成环方式）"
            )
        elif i in used_staple or j in used_staple:
            bad = f"位置 {i if i in used_staple else j} 已出现在其他订书肽配对中（每个烯基残基只关环一次）"
        if bad:
            plan.unresolved.append(_unresolved(None, raw, bad))
            continue
        used_staple.update((i, j))
        plan.staple_pairs.append((i, j))
        plan.notes.append(
            f"烃基订书肽：第 {i} 位 {ri.label} 与第 {j} 位 {rj.label} 的末端烯烃经 RCM 关环形成 C=C（脱去 C2H4）；"
            "图中仅表示关环双键，未指定 E/Z 立体化学，也不判断 i,i+4/i,i+7 间距是否适配；"
            "S5/R8 模板仅表示其游离氨基酸结构。"
        )

    # ---- 二芳基醚（3-I-Tyr 与 Tyr 酚氧的 Ullmann 型偶联） ----
    used_diaryl: set[int] = set()
    for raw in opts.diaryl_ethers:
        pair = _parse_pair(raw)
        if pair is None:
            plan.unresolved.append(
                _unresolved(
                    None,
                    raw,
                    "二芳基醚配对格式应为 i-j（3-I-Tyr 与 Tyr 两个残基的 1-based 位置，如 3-7）",
                )
            )
            continue
        i, j = pair
        if i not in res_by_pos or j not in res_by_pos:
            plan.unresolved.append(_unresolved(None, raw, f"二芳基醚位置超出序列范围（1–{n_res}）"))
            continue
        if i == j:
            plan.unresolved.append(_unresolved(None, raw, "二芳基醚需要两个不同的残基"))
            continue
        if pform is not None:
            plan.unresolved.append(
                _unresolved(
                    None,
                    raw,
                    f"保护形式 {p_name} 与二芳基醚成环冲突（请脱保护或改用 --protected none）",
                )
            )
            continue
        ri, rj = res_by_pos[i], res_by_pos[j]

        def _is_iodo(r) -> bool:
            return not r.mods and r.alias == "3-I-Tyr"

        def _is_phenol(r) -> bool:
            if r.mods:
                return False
            if r.alias:
                return D_ALIAS_TO_AA.get(r.alias) == "Y"
            return r.aa == "Y"

        if _is_iodo(ri) and _is_phenol(rj):
            iodo, phenol = i, j
        elif _is_iodo(rj) and _is_phenol(ri):
            iodo, phenol = j, i
        else:
            plan.unresolved.append(
                _unresolved(
                    None,
                    raw,
                    "二芳基醚需要一侧为未修饰 3-I-Tyr（邻碘酚）残基、另一侧为未修饰 Tyr 残基；"
                    f"位置 {i} 为 {ri.label}、位置 {j} 为 {rj.label}",
                )
            )
            continue
        dup = iodo if iodo in used_diaryl else phenol if phenol in used_diaryl else None
        if dup is not None:
            plan.unresolved.append(
                _unresolved(None, raw, f"位置 {dup} 已出现在其他二芳基醚配对中（每个残基只成键一次）")
            )
            continue
        used_diaryl.update((iodo, phenol))
        plan.diaryl_ether_pairs.append((iodo, phenol))
        riodo, rphenol = res_by_pos[iodo], res_by_pos[phenol]
        plan.notes.append(
            f"二芳基醚：第 {iodo} 位 {riodo.label} 的 3-位碘代芳基 — 第 {phenol} 位 {rphenol.label} 的酚氧"
            "（脱去 HI，形成 C–O 键）；仅表示指定 3-I-Tyr 与 Tyr 酚氧之间的 Ullmann 型偶联连接，"
            "不推断其他区域异构/副反应或反应条件。"
        )

    # ---- 三唑环化（Azide + Alkyne 点击环加成）与硫醚环化（Maleimide + Cys 加成） ----
    reactions_lib = tpl.get("reactions") or {}
    tz_note = str((reactions_lib.get("triazole") or {}).get("note") or "").strip()
    th_note = str((reactions_lib.get("thioether") or {}).get("note") or "").strip()

    def _rx_label_at(tok: str) -> tuple[str, str, int | None, str] | None:
        if tok == "N":
            for item in plan.site_labels:
                if item[1] == "nterm":
                    return item
            return None
        p = int(tok)
        for item in plan.site_labels:
            if item[1] == "sidechain" and item[2] == p:
                return item
        return None

    used_tz: set[str] = set()
    for raw in opts.triazoles:
        match_tz = _RX_PAIR_RE.match(raw.strip())
        if not match_tz:
            plan.unresolved.append(
                _unresolved(
                    None,
                    raw,
                    "三唑环化配对格式应为 SITE1-SITE2（SITE 为 N 端写 N 或残基位置，如 N-2、3-5；"
                    "两位点须分别已连接 Azide 与 Alkyne 标记）",
                )
            )
            continue
        t1, t2 = match_tz.group(1).upper(), match_tz.group(2).upper()
        if t1 == t2:
            plan.unresolved.append(_unresolved(None, raw, "三唑环化需要两个不同的位点"))
            continue
        bad_range = next((t for t in (t1, t2) if t != "N" and not (1 <= int(t) <= n_res)), None)
        if bad_range is not None:
            plan.unresolved.append(
                _unresolved(None, raw, f"三唑环化位置 {bad_range} 超出序列范围（1–{n_res}）")
            )
            continue
        if pform is not None:
            plan.unresolved.append(
                _unresolved(
                    None, raw, f"保护形式 {p_name} 与三唑环化冲突（请脱保护或改用 --protected none）"
                )
            )
            continue
        lab1, lab2 = _rx_label_at(t1), _rx_label_at(t2)
        bad = None
        for tok, lab in ((t1, lab1), (t2, lab2)):
            if lab is None:
                bad = (
                    f"三唑环化位点 {tok} 没有标记/偶联物（三唑环化需要该位点先通过 "
                    f"--label Azide@{tok} 或 --label Alkyne@{tok} 连接叠氮/炔烃标记）"
                )
                break
            if lab[0] not in ("Azide", "Alkyne"):
                bad = (
                    f"三唑环化位点 {tok} 的标记为 {lab[3]}，不是 Azide 或 Alkyne"
                    "（叠氮-炔烃环加成只接受 --label Azide@SITE 与 --label Alkyne@SITE 的连接）"
                )
                break
        if bad is None and lab1[0] == lab2[0]:
            bad = (
                f"三唑环化需要一侧为 Azide 标记、另一侧为 Alkyne 标记（当前位点 {t1} 与 {t2} 均为 {lab1[0]} 标记）"
            )
        if bad is None:
            for lab in (lab1, lab2):
                if lab[3] in used_tz:
                    bad = f"标记 {lab[3]} 已出现在其他三唑环化配对中（每个叠氮/炔烃标记只反应一次）"
                    break
        if bad:
            plan.unresolved.append(_unresolved(None, raw, bad))
            continue
        if lab1[0] == "Azide":
            azide_lab, alkyne_lab = lab1, lab2
        else:
            azide_lab, alkyne_lab = lab2, lab1
        used_tz.update((azide_lab[3], alkyne_lab[3]))
        plan.triazole_pairs.append(
            {"raw": raw, "azide_raw": azide_lab[3], "alkyne_raw": alkyne_lab[3]}
        )
        plan.notes.append(
            f"三唑环化：{azide_lab[3]} + {alkyne_lab[3]}；"
            + (
                tz_note
                or "叠氮-炔烃环加成生成 1,4-二取代 1,2,3-三唑，原子守恒无小分子脱去；"
                "不表示 1,5-异构体、催化条件或立体化学。"
            )
        )

    used_th_cys: set[int] = set()
    used_th_mi: set[str] = set()
    used_disulfide = {x for pair in plan.disulfide_pairs for x in pair}
    for raw in opts.thioethers:
        match_th = _RX_PAIR_RE.match(raw.strip())
        if not match_th:
            plan.unresolved.append(
                _unresolved(
                    None,
                    raw,
                    "硫醚环化配对格式应为 SITE1-SITE2（SITE 为 N 端写 N 或残基位置，如 2-5、N-6；"
                    "一侧为 Maleimide 标记位点、另一侧为未修饰 Cys 残基）",
                )
            )
            continue
        t1, t2 = match_th.group(1).upper(), match_th.group(2).upper()
        if t1 == t2:
            plan.unresolved.append(_unresolved(None, raw, "硫醚环化需要两个不同的位点"))
            continue
        bad_range = next((t for t in (t1, t2) if t != "N" and not (1 <= int(t) <= n_res)), None)
        if bad_range is not None:
            plan.unresolved.append(
                _unresolved(None, raw, f"硫醚环化位置 {bad_range} 超出序列范围（1–{n_res}）")
            )
            continue
        if pform is not None:
            plan.unresolved.append(
                _unresolved(
                    None, raw, f"保护形式 {p_name} 与硫醚环化冲突（请脱保护或改用 --protected none）"
                )
            )
            continue
        cys_tokens: list[str] = []
        mi_tokens: list[str] = []
        bad = None
        for tok in (t1, t2):
            lab = _rx_label_at(tok)
            if lab is not None and lab[0] == "Maleimide":
                mi_tokens.append(tok)
                continue
            if tok != "N" and _is_cys(res_by_pos[int(tok)]):
                cys_tokens.append(tok)
                continue
            if lab is not None:
                bad = (
                    f"硫醚环化位点 {tok} 的标记为 {lab[3]}，不是 Maleimide"
                    "（半胱氨酸-马来酰亚胺加成只接受 --label Maleimide@SITE 的连接）"
                )
            elif tok == "N":
                bad = "硫醚环化位点 N 未连接 Maleimide 标记（N 端不能作为 Cys 位点）"
            else:
                bad = (
                    f"硫醚环化位点 {tok} 既不是未修饰 Cys 残基，也未连接 Maleimide 标记"
                    f"（当前为 {res_by_pos[int(tok)].label}）"
                )
            break
        if bad is None and len(mi_tokens) == 2:
            bad = (
                "硫醚环化需要一侧为未修饰 Cys 残基、另一侧为已连接的 Maleimide 标记"
                f"（当前位点 {t1}、{t2} 均连接 Maleimide 标记，未找到 Cys 位点）"
            )
        if bad is None and len(cys_tokens) == 2:
            bad = (
                "硫醚环化需要一侧为未修饰 Cys 残基、另一侧为已连接的 Maleimide 标记"
                f"（当前位点 {t1}、{t2} 均为 Cys，未找到 Maleimide 标记；请先用 --label Maleimide@SITE 连接）"
            )
        mi_lab = None
        cys_pos = 0
        if bad is None:
            cys_pos = int(cys_tokens[0])
            mi_lab = _rx_label_at(mi_tokens[0])
            if cys_pos in used_disulfide:
                bad = (
                    f"位置 {cys_pos} 的 Cys 已用于二硫键配对，不能再参与硫醚环化"
                    "（先形成二硫键的 Cys 不带游离巯基）"
                )
            elif cys_pos in used_th_cys:
                bad = f"位置 {cys_pos} 已出现在其他硫醚环化配对中（每个 Cys 残基只成键一次）"
            elif mi_lab[3] in used_th_mi:
                bad = f"标记 {mi_lab[3]} 已出现在其他硫醚环化配对中（每个马来酰亚胺标记只反应一次）"
        if bad:
            plan.unresolved.append(_unresolved(None, raw, bad))
            continue
        used_th_cys.add(cys_pos)
        used_th_mi.add(mi_lab[3])
        plan.thioether_pairs.append({"raw": raw, "cys_pos": cys_pos, "maleimide_raw": mi_lab[3]})
        rc_th = res_by_pos[cys_pos]
        plan.notes.append(
            f"硫醚环化：{mi_lab[3]} + 第 {cys_pos} 位 {rc_th.label}；"
            + (
                th_note
                or "半胱氨酸巯基对马来酰亚胺双键的 Michael 加成，生成 C–S 单键，原子守恒无小分子脱去；"
                "不表示水解/开环或反应条件。"
            )
        )

    # ---- 金属螯合（仅绑定到 chelators 表中的螯合剂标记）与盐形式（与金属互斥） ----
    skip_metal_salt = False
    if opts.salts and opts.metals:
        skip_metal_salt = True
        plan.unresolved.append(
            _unresolved(
                None,
                "--salt/--metal",
                "--salt 与 --metal 不能组合：金属螯合物带形式电荷，抗衡离子/质子化位点与盐化学计量未内置，不猜测",
            )
        )
    elif opts.metals:
        metals_lib = tpl.get("chelation_metals") or {}
        metal_lib_txt = _metal_lib_txt(metals_lib)
        first_metal = next(iter(metals_lib), "Ga")
        chel_lib = tpl.get("chelators") or {}
        chel_names = "/".join(chel_lib) or "（无）"
        cands = [
            {"index": idx, "name": lname, "site_kind": site_kind, "pos": pos, "raw": lraw}
            for idx, (lname, site_kind, pos, lraw) in enumerate(plan.site_labels)
            if lname in chel_lib
        ]
        if pform is not None:
            plan.unresolved.append(
                _unresolved(
                    None,
                    "--metal",
                    f"保护形式 {p_name} 与金属螯合冲突（请脱保护或改用 --protected none）",
                )
            )
        elif not cands:
            blocked = {
                pos
                for _, kind, pos, _ in plan.site_labels
                if kind == "sidechain" and isinstance(pos, int)
            }
            blocked.update(x for pair in plan.lactam_pairs for x in pair if isinstance(x, int))
            nterm_taken = (
                bool(parsed.nterm_mods)
                or plan.head_to_tail
                or any(kind == "nterm" for _, kind, _, _ in plan.site_labels)
                or any(x == "N" for pair in plan.lactam_pairs for x in pair)
            )
            nterm_ok, side = _label_site_candidates(
                parsed, nterm_ok=not nterm_taken, blocked_positions=blocked
            )
            example_site = "@N" if nterm_ok else (f"@{side[0].label}{side[0].pos}" if side else "")
            example_txt = (
                f"；示例：--label DOTA{example_site} --metal {first_metal}@DOTA{example_site}"
                if example_site
                else ""
            )
            plan.unresolved.append(
                _unresolved(
                    None,
                    "--metal",
                    f"找不到可连接的螯合剂标记（{chel_names}；金属螯合只绑定到已通过 --label <螯合剂>@SITE 连接的标记；"
                    "未连接标记的肽不参与配位）"
                    + _label_sites_txt(parsed, nterm_ok=not nterm_taken, blocked_positions=blocked)
                    + example_txt
                    + f"；已内置金属（形式电荷）：{metal_lib_txt}",
                )
            )
        else:
            canon_metal = {str(k).lower(): (str(k), _metal_charge(v)) for k, v in metals_lib.items()}
            bound_indices: set[int] = set()
            cands_txt = "、".join(c["raw"] for c in cands)
            cands_example = _metal_candidate_example(first_metal, cands[0])
            for raw in opts.metals:
                parts = raw.split("@", 1)
                element_raw = parts[0].strip()
                target = parts[1].strip() if len(parts) == 2 else ""
                if not element_raw:
                    plan.unresolved.append(
                        _unresolved(
                            None,
                            raw,
                            "金属元素不能为空（写作 ELEMENT@TARGET，如 Ga@DOTA@K5）"
                            f"；已内置金属（形式电荷）：{metal_lib_txt}；可用标记：{cands_txt}"
                            f"（示例：{cands_example}）",
                        )
                    )
                    continue
                iso_num = 0
                lookup_raw = element_raw
                iso_match = _ISOTOPE_RE.match(element_raw)
                if iso_match and int(iso_match.group(1)) > 0:
                    iso_num = int(iso_match.group(1))
                    lookup_raw = iso_match.group(2)
                elif any(ch.isdigit() for ch in element_raw):
                    plan.unresolved.append(
                        _unresolved(
                            None,
                            raw,
                            f"无法识别的金属/核素写法 {element_raw}：同位素写法为 <质量数><元素符号>（如 68Ga、177Lu、64Cu，质量数为正整数）"
                            f"；已内置金属及形式电荷：{metal_lib_txt}；可用标记：{cands_txt}（示例：{cands_example}）",
                        )
                    )
                    continue
                found = canon_metal.get(lookup_raw.lower())
                if found is None:
                    plan.unresolved.append(
                        _unresolved(
                            None,
                            raw,
                            f"未内置金属 {element_raw} 的螯合模板（不猜测价态/配位；已内置金属及形式电荷：{metal_lib_txt}）"
                            f"；可用标记：{cands_txt}（示例：{cands_example}）",
                        )
                    )
                    continue
                element, charge = found
                iso_mass = 0.0
                iso_delta = 0.0
                iso_common = 0.0
                if iso_num:
                    Chem_iso = _rdkit()[0]
                    pt_iso = Chem_iso.GetPeriodicTable()
                    iso_mass = float(pt_iso.GetMassForIsotope(element, iso_num))
                    if iso_mass <= 0:
                        plan.unresolved.append(
                            _unresolved(
                                None,
                                raw,
                                f"未收录核素 {iso_num}{element}（核素质量未内置，不猜测同位素质量；"
                                f"已内置金属及形式电荷：{metal_lib_txt}；可用标记：{cands_txt}；"
                                f"示例：{element}@{cands[0]['raw']} 或 68Ga@{cands[0]['raw']}）",
                            )
                        )
                        continue
                    iso_common = float(pt_iso.GetMostCommonIsotopeMass(element))
                    iso_delta = iso_mass - iso_common
                if target:
                    tl = target.lower()
                    matched = []
                    for cand in cands:
                        tokens = {cand["name"].lower(), cand["raw"].lower()}
                        if cand["site_kind"] == "nterm":
                            tokens.update({"n", "nterm", f"{cand['name']}@n"})
                        else:
                            pos_c = cand["pos"]
                            rc = res_by_pos[pos_c]
                            tokens.add(str(pos_c))
                            tokens.add(f"{cand['name']}@{pos_c}")
                            tokens.add(f"{cand['name']}@{rc.aa}{pos_c}".lower())
                            tokens.add(f"{rc.aa}{pos_c}".lower())
                            if rc.alias:
                                tokens.add(f"{cand['name']}@{rc.alias}{pos_c}".lower())
                                tokens.add(f"{rc.alias}{pos_c}".lower())
                                if rc.alias in D_ALIAS_TO_AA:
                                    tokens.add(f"{cand['name']}@d-{rc.alias}{pos_c}".lower())
                                    tokens.add(f"d-{rc.alias}{pos_c}".lower())
                        if tl in tokens:
                            matched.append(cand)
                    if not matched:
                        examples = " 或 ".join(
                            _metal_candidate_example(element, c) for c in cands[:4]
                        )
                        plan.unresolved.append(
                            _unresolved(
                                None,
                                raw,
                                f"--metal 目标 {target} 未匹配到可用于 {element} 的螯合剂标记（{chel_names}；候选：{cands_txt}；"
                                f"示例：{examples}）",
                            )
                        )
                        continue
                    if len(matched) > 1:
                        desc = "、".join(c["raw"] for c in matched)
                        examples = " 或 ".join(
                            _metal_candidate_example(element, c) for c in matched[:4]
                        )
                        plan.unresolved.append(
                            _unresolved(
                                None,
                                raw,
                                f"--metal 目标 {target} 匹配到多个螯合剂标记（{desc}），请写完整标记与位点（如 {examples}）",
                            )
                        )
                        continue
                    chosen = matched[0]
                else:
                    if len(cands) > 1:
                        desc = "、".join(c["raw"] for c in cands)
                        examples = " 或 ".join(
                            _metal_candidate_example(element, c) for c in cands[:4]
                        )
                        plan.unresolved.append(
                            _unresolved(
                                None,
                                raw,
                                f"--metal {raw} 存在多个可连接标记（{desc}），请用 {element}@TARGET 指定（如 {examples}）",
                            )
                        )
                        continue
                    chosen = cands[0]
                if chosen["index"] in bound_indices:
                    plan.unresolved.append(
                        _unresolved(
                            None,
                            raw,
                            f"标记 {chosen['raw']} 已结合其他金属（每个螯合剂标记只结合一个金属离子）",
                        )
                    )
                    continue
                bound_indices.add(chosen["index"])
                chel = chel_lib[chosen["name"]]
                metal_entry = metals_lib.get(element)
                metal_custom = isinstance(metal_entry, dict) and bool(metal_entry.get("custom"))
                binding = {
                    "raw": raw,
                    "element": element,
                    "charge": int(charge),
                    "isotope": iso_num,
                    "isotope_mass": iso_mass,
                    "isotope_common": iso_common,
                    "isotope_delta": iso_delta,
                    "label_name": chosen["name"],
                    "label_raw": chosen["raw"],
                    "site_kind": chosen["site_kind"],
                    "pos": chosen["pos"],
                    "label_index": chosen["index"],
                    "n_donors": int(chel["n_donors"]),
                    "o_donors": int(chel["o_donors"]),
                    "chel_custom": bool(chel.get("custom")),
                    "donors_txt": str(chel.get("donors_text") or chosen["name"]),
                    "chel_note": str(chel.get("note") or "").strip(),
                    "chel_source": str(chel.get("source", "")),
                    "metal_custom": metal_custom,
                    "metal_note": str(metal_entry.get("note") or "").strip() if isinstance(metal_entry, dict) else "",
                    "metal_source": str(metal_entry.get("source", "")) if isinstance(metal_entry, dict) else "",
                }
                plan.metals.append(binding)
    elif opts.salts:
        salts_lib = tpl.get("salts") or {}
        if pform is not None:
            plan.unresolved.append(
                _unresolved(
                    None,
                    "--salt",
                    f"保护形式 {p_name} 与盐形式冲突（保护前体仅表示共价保护结构；盐形式请在 --protected none 下绘制）",
                )
            )
        else:
            salt_examples = "、".join(f"{k}:1" for k in salts_lib) or "（无）"
            for raw in opts.salts:
                raw_txt = raw.strip()
                match = _SALT_SPEC_RE.match(raw_txt)
                if not match:
                    known = salts_lib.get(raw_txt.lower())
                    if known is not None:
                        key_guess = raw_txt.lower()
                        extra = (
                            f"；{raw_txt} 是内置盐 {known.get('name', raw_txt)}，请写成 {key_guess}:<正整数>"
                            f"（如 {key_guess}:2，计量范围 {_SALT_MIN_COUNT}–{_SALT_MAX_COUNT}）"
                        )
                    else:
                        extra = (
                            f"；内置盐及写法示例：{salt_examples}"
                            f"（NAME:COUNT，COUNT 为 {_SALT_MIN_COUNT}–{_SALT_MAX_COUNT} 的正整数）"
                        )
                    plan.unresolved.append(
                        _unresolved(
                            None,
                            raw,
                            "盐形式需显式给出化学计量（如 tfa:2、acetate:1），不按碱性位点自动猜测" + extra,
                        )
                    )
                    continue
                key_raw, count_txt = match.group(1), match.group(2)
                key = key_raw.lower()
                salt = salts_lib.get(key)
                if salt is None:
                    avail_salts = "、".join(salts_lib) or "（无）"
                    extra = ""
                    if key in ("na", "k", "sodium", "potassium", "ca", "mg", "calcium", "magnesium", "nacl", "kcl"):
                        extra = "；碱金属/碱土金属盐（Na/K/Ca/Mg）未内置"
                    plan.unresolved.append(
                        _unresolved(
                            None,
                            raw,
                            f"未内置盐形式 {key_raw}（仅内置酸加成盐：{avail_salts}；不猜测其他盐或反离子{extra}）"
                            f"；可用写法：{salt_examples}（计量 {_SALT_MIN_COUNT}–{_SALT_MAX_COUNT}）",
                        )
                    )
                    continue
                count = int(count_txt)
                if count < _SALT_MIN_COUNT or count > _SALT_MAX_COUNT:
                    plan.unresolved.append(
                        _unresolved(
                            None,
                            raw,
                            f"盐化学计量 {count} 超出支持范围（{_SALT_MIN_COUNT}–{_SALT_MAX_COUNT}；须为正整数）",
                        )
                    )
                    continue
                plan.salts.append(
                    {
                        "raw": raw,
                        "key": key,
                        "name": str(salt["name"]),
                        "count": count,
                        "smiles": str(salt["smiles"]),
                        "formula": str(salt["formula"]),
                        "source": str(salt.get("source", "")),
                        "custom": bool(salt.get("custom")),
                        "note": str(salt.get("note") or "").strip(),
                    }
                )

    # ---- 轴向水（仅金属螯合中心的显式配体）----
    n_ax = opts.axial_water
    if n_ax < _AXIAL_WATER_MIN or n_ax > _AXIAL_WATER_MAX:
        plan.unresolved.append(
            _unresolved(
                None,
                "--axial-water",
                f"轴向水数目须为 {_AXIAL_WATER_MIN}–{_AXIAL_WATER_MAX} 的整数（当前：{n_ax}）；"
                "不推断实际配位数或配位几何，轴向水只能显式声明",
            )
        )
    elif n_ax > 0 and not opts.metals:
        plan.unresolved.append(
            _unresolved(
                None,
                "--axial-water",
                "--axial-water 需配合 --metal：轴向水仅作为金属螯合中心的显式配体，"
                "不对游离肽/盐形式/树脂结合态添加（不猜测）",
            )
        )
    elif n_ax > 0 and plan.metals:
        plan.axial_waters = n_ax
        for binding in plan.metals:
            binding["axial_waters"] = n_ax

    # ---- 反离子（仅用于平衡金属螯合物的净形式电荷）----
    if opts.counterions:
        ci_lib = tpl.get("counterions") or {}
        ci_avail = "、".join(f"{k}（{int(v.get('charge', 0)):+d}）" for k, v in ci_lib.items()) or "（无）"
        ci_examples = "、".join(f"{k}:1" for k in ci_lib) or "（无）"
        if not opts.metals:
            plan.unresolved.append(
                _unresolved(
                    None,
                    "--counterion",
                    "--counterion 仅用于平衡 --metal 金属螯合物的形式电荷（不用于游离肽或盐形式；"
                    f"盐形式/质子化请用 --salt/--protonate）；内置反离子（电荷）：{ci_avail}",
                )
            )
        elif skip_metal_salt:
            pass
        elif not plan.metals:
            if not plan.unresolved:
                plan.unresolved.append(
                    _unresolved(None, "--counterion", "没有可平衡的金属螯合记录：请先检查 --metal 写法")
                )
        else:
            net_metal = sum(int(b["charge"]) - int(b["o_donors"]) for b in plan.metals)
            seen_ci: set[str] = set()
            ci_errors = 0
            for raw in opts.counterions:
                raw_txt = raw.strip()
                m_ci = _SALT_SPEC_RE.match(raw_txt)
                if not m_ci:
                    ci_errors += 1
                    plan.unresolved.append(
                        _unresolved(
                            None,
                            raw,
                            "反离子需显式给出化学计量（如 cl:1、tfa:1、na:1），不按电荷自动猜测"
                            f"；内置反离子（电荷）：{ci_avail}；写法示例：{ci_examples}",
                        )
                    )
                    continue
                key_raw, count_txt = m_ci.group(1), m_ci.group(2)
                ci_key = key_raw.lower()
                ci_entry = ci_lib.get(ci_key)
                if not isinstance(ci_entry, dict):
                    ci_errors += 1
                    plan.unresolved.append(
                        _unresolved(
                            None,
                            raw,
                            f"未内置反离子 {key_raw}（内置：{ci_avail}；不猜测其他反离子）；写法示例：{ci_examples}",
                        )
                    )
                    continue
                ci_count = int(count_txt)
                if ci_count < _SALT_MIN_COUNT or ci_count > _SALT_MAX_COUNT:
                    ci_errors += 1
                    plan.unresolved.append(
                        _unresolved(
                            None,
                            raw,
                            f"反离子化学计量 {ci_count} 超出支持范围（{_SALT_MIN_COUNT}–{_SALT_MAX_COUNT}；须为正整数）",
                        )
                    )
                    continue
                if ci_key in seen_ci:
                    ci_errors += 1
                    plan.unresolved.append(
                        _unresolved(
                            None,
                            raw,
                            f"反离子 {ci_key} 重复指定（同一反离子只写一次并用计量表示，如 {ci_key}:2）",
                        )
                    )
                    continue
                seen_ci.add(ci_key)
                plan.counterions.append(
                    {
                        "raw": raw,
                        "key": ci_key,
                        "name": str(ci_entry.get("name") or ci_key),
                        "count": ci_count,
                        "smiles": str(ci_entry["smiles"]),
                        "formula": str(ci_entry["formula"]),
                        "charge": int(ci_entry["charge"]),
                        "source": str(ci_entry.get("source", "")),
                        "custom": bool(ci_entry.get("custom")),
                        "note": str(ci_entry.get("note") or "").strip(),
                    }
                )
            if not ci_errors and plan.counterions:
                total_ion = sum(int(ci["charge"]) * int(ci["count"]) for ci in plan.counterions)
                if net_metal == 0:
                    plan.counterions = []
                    plan.unresolved.append(
                        _unresolved(
                            None,
                            "--counterion",
                            "金属螯合物净形式电荷为 0，无需反离子（--counterion 仅显式平衡带形式电荷的金属螯合物；不按电荷自动猜测）",
                        )
                    )
                elif total_ion != -net_metal:
                    plan.counterions = []
                    plan.unresolved.append(
                        _unresolved(
                            None,
                            "--counterion",
                            f"反离子电荷不匹配：金属螯合物净形式电荷 {net_metal:+d}，"
                            f"需要 Σ(反离子电荷×计量) = {-net_metal:+d}，当前为 {total_ion:+d}；"
                            f"内置反离子（电荷）：{ci_avail}；不按电荷自动猜测",
                        )
                    )

    # ---- 显式质子化位点（--protonate，须配合一元酸 --salt）----
    if opts.protonations:
        if not opts.salts:
            plan.unresolved.append(
                _unresolved(
                    None,
                    "--protonate",
                    "--protonate 需配合 --salt NAME:COUNT 且所用盐须为一元酸（tfa/acetate/formate/hcl/mesylate/tosylate）："
                    "由酸分子提供质子并以其共轭碱作为抗衡离子；不猜测质子来源/反离子",
                )
            )
        elif skip_metal_salt:
            pass
        elif not plan.salts:
            plan.unresolved.append(
                _unresolved(
                    None,
                    "--protonate",
                    "--protonate 未找到有效的 --salt 记录：请先修正 --salt 写法（须为内置一元酸或内置盐单质子酸）",
                )
            )
        else:
            Chem_p = _rdkit()[0]
            prot_errors = 0
            monoprotic_ok = True
            for salt in plan.salts:
                acid = Chem_p.MolFromSmiles(salt["smiles"])
                n_sites = len(_acid_sites(Chem_p, acid)) if acid is not None else 0
                if n_sites != 1:
                    monoprotic_ok = False
                    prot_errors += 1
                    plan.unresolved.append(
                        _unresolved(
                            None,
                            "--protonate",
                            f"盐 {salt['key']} 的酸模板不是一元酸（可去质子化位点 {n_sites} 个）：显式质子化需一元酸"
                            "（tfa/acetate/formate/hcl/mesylate/tosylate）；多元酸去质子化位点/质子化程度不唯一，"
                            "请去掉 --protonate 按中性加合物绘制",
                        )
                    )
            total_acid = sum(int(s["count"]) for s in plan.salts)
            if monoprotic_ok and len(opts.protonations) > total_acid:
                prot_errors += 1
                plan.unresolved.append(
                    _unresolved(
                        None,
                        "--protonate",
                        f"显式质子化位点数 {len(opts.protonations)} 超过 --salt 酸分子总数 {total_acid}："
                        "每个质子化位点需要一个酸分子提供质子",
                    )
                )
            elif monoprotic_ok:
                seen_prot_n = False
                seen_prot_pos: set[int] = set()
                prot_records: list[dict[str, Any]] = []
                for raw in opts.protonations:
                    site = raw.strip()
                    if site.upper() == "N":
                        if seen_prot_n:
                            prot_errors += 1
                            plan.unresolved.append(_unresolved(None, raw, "N 端显式质子化位点重复指定"))
                            continue
                        if parsed.nterm_mods:
                            why = "N 端已有修饰，不能作为显式质子化位点"
                        elif pform is not None:
                            why = f"保护形式 {p_name} 已占据 N 端，不能作为显式质子化位点（请脱保护或改用 --protected none）"
                        elif plan.head_to_tail:
                            why = "N 端已参与头尾成环，不能作为显式质子化位点"
                        elif "N" in used_lac:
                            why = "N 端 α-氨基已用于侧链-主链内酰胺成键，不能作为显式质子化位点"
                        elif nterm_label is not None:
                            why = "N 端已有标记/偶联物，不能作为显式质子化位点"
                        else:
                            why = ""
                        if why:
                            prot_errors += 1
                            plan.unresolved.append(_unresolved(None, raw, why))
                            continue
                        seen_prot_n = True
                        prot_records.append(
                            {"raw": raw, "site_kind": "nterm", "pos": None, "site_txt": "N 端"}
                        )
                        continue
                    m_site = _SITE_RE.match(site)
                    if not m_site:
                        prot_errors += 1
                        plan.unresolved.append(
                            _unresolved(
                                None,
                                raw,
                                f"无法识别的质子化位点 {site}（N 端写 N；侧链伯胺写 [前缀]位置，如 K4 或 4）",
                            )
                        )
                        continue
                    prefix_txt, pos_txt = m_site.group(1), m_site.group(2)
                    pos = int(pos_txt)
                    if pos not in res_by_pos:
                        prot_errors += 1
                        plan.unresolved.append(
                            _unresolved(None, raw, f"质子化位点 {site} 超出序列范围（1–{n_res}）")
                        )
                        continue
                    r = res_by_pos[pos]
                    if prefix_txt:
                        allowed = {r.aa, r.alias or "", r.label}
                        if r.alias in D_ALIAS_TO_AA:
                            allowed.add(D_ALIAS_TO_AA[r.alias])
                        if prefix_txt not in allowed:
                            prot_errors += 1
                            plan.unresolved.append(
                                _unresolved(
                                    None, raw, f"位点前缀 {prefix_txt} 与第 {pos} 位残基 {r.label} 不符"
                                )
                            )
                            continue
                    if not _is_amine_donor(r):
                        prot_errors += 1
                        if r.mods:
                            reason = f"位置 {pos} 残基 {r.label} 带修饰，没有可用的游离侧链伯胺质子化位点"
                        else:
                            reason = (
                                f"位置 {pos} 残基 {r.label} 没有可用的侧链伯胺质子化位点"
                                "（仅未修饰 Lys/Orn/Dab/Dap 侧链伯胺；N 端写 N）"
                            )
                        plan.unresolved.append(_unresolved(None, raw, reason))
                        continue
                    if pos in seen_prot_pos:
                        prot_errors += 1
                        plan.unresolved.append(
                            _unresolved(None, raw, f"位置 {pos} 的显式质子化位点重复指定")
                        )
                        continue
                    if pos in used_lac:
                        prot_errors += 1
                        plan.unresolved.append(
                            _unresolved(
                                None, raw, f"位置 {pos} 的侧链氨基已用于内酰胺成键，不能作为显式质子化位点"
                            )
                        )
                        continue
                    if pos in sidechain_label:
                        prot_errors += 1
                        plan.unresolved.append(
                            _unresolved(
                                None, raw, f"位置 {pos} 已有标记/偶联物占用侧链氨基，不能作为显式质子化位点"
                            )
                        )
                        continue
                    seen_prot_pos.add(pos)
                    prot_records.append(
                        {
                            "raw": raw,
                            "site_kind": "sidechain",
                            "pos": pos,
                            "site_txt": f"第 {pos} 位 {r.label} 侧链伯胺",
                        }
                    )
                if not prot_errors:
                    plan.protonations = prot_records

    # ---- 树脂结合态（--resin NAME；只画连接子，不画聚合物载体）----
    resin_raw = opts.resin.strip()
    if resin_raw and resin_raw.lower() != "none":
        resins_lib = tpl.get("resins") or {}
        resin_key = resin_raw.lower()
        resin_entry = resins_lib.get(resin_key)
        if not isinstance(resin_entry, dict):
            avail_res = "、".join(resins_lib) or "（无）"
            plan.unresolved.append(
                _unresolved(
                    None,
                    "--resin",
                    f"未内置树脂 {resin_raw}（可选：{avail_res}；不猜测树脂/连接子结构）",
                )
            )
        else:
            resin_conflicts: list[str] = []
            if plan.suffix != "O":
                resin_conflicts.append(
                    "树脂结合态需要 C 端游离羧基（-COOH），当前 C 端不是游离羧酸"
                    "（C 端修饰/酰胺化/保护形式后缀等已改变 C 端），不猜测"
                )
            if plan.head_to_tail or opts.cyclization == "head-to-tail":
                resin_conflicts.append("头尾成环占用 C 端羧基，与树脂结合态冲突")
            if "C" in used_lac:
                resin_conflicts.append("侧链-主链内酰胺（i-C）占用 C 端羧基，与树脂结合态冲突")
            if (
                opts.salts or plan.salts or opts.metals or plan.metals
                or opts.counterions or opts.protonations or plan.protonations
                or opts.axial_water > 0 or plan.axial_waters > 0
            ):
                resin_conflicts.append(
                    "树脂结合态只能与共价修饰组合；盐形式/金属螯合/反离子/显式质子化/轴向水"
                    "不适用于树脂结合态（不猜测）"
                )
            if resin_conflicts:
                for msg in resin_conflicts:
                    plan.unresolved.append(_unresolved(None, "--resin", msg))
            else:
                plan.resin = {
                    "raw": resin_raw,
                    "key": resin_key,
                    "name": str(resin_entry.get("name") or resin_key),
                    "description": str(resin_entry.get("description") or ""),
                    "smiles": str(resin_entry["smiles"]),
                    "reactive": str(resin_entry.get("reactive") or ""),
                    "formula": str(resin_entry["formula"]),
                    "cleavage": str(resin_entry.get("cleavage") or ""),
                    "source": str(resin_entry.get("source") or ""),
                    "note": str(resin_entry.get("note") or ""),
                }

    # ---- 金属/盐说明（依赖轴向水/反离子/显式质子化解析结果）----
    if plan.metals:
        _append_metal_notes(plan)
    if plan.salts:
        _append_salt_notes(plan)
    if plan.resin is not None:
        _append_resin_note(plan)

    # ---- 未给出配对/位点时的说明（不猜测成环） ----
    if opts.cyclization == "sidechain" and not plan.lactam_pairs:
        plan.notes.append(
            "环化提示 --cyclization sidechain 未给出成环位点对（用 --lactam i-j、N-j 或 i-C 指定），二维结构式未体现该成环。"
        )
    if opts.cyclization == "disulfide" and not plan.disulfide_pairs:
        plan.notes.append(
            "环化提示 --cyclization disulfide 未给出二硫键配对（用 --disulfide i-j 指定两个 Cys），二维结构式未体现该二硫键。"
        )
    if opts.cyclization == "staple" and not plan.staple_pairs:
        plan.notes.append(
            "环化提示 --cyclization staple 未给出订书肽配对（用 --staple i-j 指定两个 S5/R8 残基），二维结构式未体现该成环。"
        )
    if opts.cyclization == "diaryl-ether" and not plan.diaryl_ether_pairs:
        plan.notes.append(
            "环化提示 --cyclization diaryl-ether 未给出二芳基醚配对（用 --diaryl-ether i-j 指定 3-I-Tyr 与 Tyr），二维结构式未体现该成环。"
        )
    if opts.cyclization == "triazole" and not plan.triazole_pairs:
        plan.notes.append(
            "环化提示 --cyclization triazole 未给出三唑环化配对（用 --triazole PAIR 指定两个已连接 Azide/Alkyne 标记的位点，如 N-2 或 2-5），二维结构式未体现该成环。"
        )
    if opts.cyclization == "thioether" and not plan.thioether_pairs:
        plan.notes.append(
            "环化提示 --cyclization thioether 未给出硫醚环化配对（用 --thioether PAIR 指定 Maleimide 标记位点与未修饰 Cys 位置，如 2-5 或 N-6），二维结构式未体现该成环。"
        )
    if overlay is not None:
        plan.overlay = {"file": overlay.path, "name": overlay.name, "version": overlay.version}
        plan.custom_templates = _used_custom_templates(plan, overlay)
        if plan.custom_templates:
            items_txt = "、".join(
                f"{custom_kind_label(c['kind'])} {c['key']}（来源：{c['source']}）"
                for c in plan.custom_templates
            )
            plan.notes.append(
                f"用户自定义模板（未经内置核验）：本次使用 {items_txt}；来自模板 overlay {overlay.name}"
                f"（{overlay.path}，版本 {overlay.version}）。自定义模板由用户提供 SMILES/名称/来源，"
                "未按内置模板标准逐条核对；仍经同一套分子式/单同位素质量/形式电荷闭环校验，不作为内置证据。"
            )
        else:
            plan.notes.append(
                f"模板 overlay {overlay.name}（{overlay.path}，版本 {overlay.version}）已加载，"
                "本次结构未使用其中的自定义模板。"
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


def _form_lactam(Chem, mol: Any, donor: int | str, acceptor: int | str, n_res: int) -> Any:
    if donor == "N":
        n_hits = _atoms_with(mol, res=1, symbol="N", role="bb_n")
        if len(n_hits) != 1:
            raise DepictionError("内部错误：N 端 α-氨基氮原子不唯一")
    else:
        n_hits = _atoms_with(mol, res=donor, symbol="N", exclude_role="bb_n")
        if len(n_hits) != 1:
            raise DepictionError(f"内部错误：侧链内酰胺位点 {donor} 的侧链伯胺氮原子不唯一")
    c_hits: list[int] = []
    oh_hits: list[int] = []
    if acceptor == "C":
        bb_c = _atoms_with(mol, res=n_res, role="bb_c")
        if len(bb_c) != 1:
            raise DepictionError("内部错误：找不到 C 端 α-羧基碳原子")
        atom = mol.GetAtomWithIdx(bb_c[0])
        oh = [
            b.GetOtherAtom(atom) for b in atom.GetBonds()
            if b.GetBondType() == Chem.BondType.SINGLE
            and b.GetOtherAtom(atom).GetSymbol() == "O"
            and b.GetOtherAtom(atom).GetTotalNumHs() == 1
        ]
        if len(oh) != 1:
            raise DepictionError("内部错误：C 端 α-羧基的羟基氧不唯一")
        c_hits.append(bb_c[0])
        oh_hits.append(oh[0].GetIdx())
    else:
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


def _form_staple(Chem, mol: Any, i: int, j: int) -> Any:
    """把位置 i、j 两个 S5/R8 残基的末端烯烃关环成 C=C（脱去 C2H4）。"""
    ends: list[tuple[int, int]] = []  # (internal_idx, terminal_idx)
    for pos in (i, j):
        hits: list[tuple[int, int]] = []
        for bond in mol.GetBonds():
            if bond.GetBondType() != Chem.BondType.DOUBLE:
                continue
            a, b = bond.GetBeginAtom(), bond.GetEndAtom()
            if a.GetSymbol() != "C" or b.GetSymbol() != "C":
                continue
            if not (a.HasProp("res") and b.HasProp("res")):
                continue
            if a.GetIntProp("res") != pos or b.GetIntProp("res") != pos:
                continue
            da, db = a.GetDegree(), b.GetDegree()
            if da == 1 and db == 2:
                hits.append((b.GetIdx(), a.GetIdx()))
            elif db == 1 and da == 2:
                hits.append((a.GetIdx(), b.GetIdx()))
        if len(hits) != 1:
            raise DepictionError(
                f"内部错误：订书肽位点 {pos} 未找到唯一的末端烯烃双键（S5/R8 模板异常）"
            )
        ends.append(hits[0])
    (int_i, term_i), (int_j, term_j) = ends
    rw = Chem.RWMol(mol)
    removed = sorted((term_i, term_j), reverse=True)
    for idx in removed:
        rw.RemoveAtom(idx)
    def _adj(idx: int) -> int:
        return idx - sum(1 for r_idx in removed if r_idx < idx)

    rw.AddBond(_adj(int_i), _adj(int_j), Chem.BondType.DOUBLE)
    out = rw.GetMol()
    try:
        Chem.SanitizeMol(out)
    except Exception as exc:  # noqa: BLE001
        raise DepictionError(f"订书肽 {i}-{j} 形成后的结构无法通过化学价校验，拒绝渲染：{exc}") from exc
    return out


def _form_diaryl_ether(Chem, mol: Any, iodo_pos: int, phenol_pos: int) -> Any:
    """3-I-Tyr 芳基碘与 Tyr 酚氧脱 HI 成 C–O 键（Ullmann 型二芳基醚）。"""
    i_hits = _atoms_with(mol, res=iodo_pos, symbol="I")
    if len(i_hits) != 1:
        raise DepictionError(f"内部错误：二芳基醚位点 {iodo_pos} 的芳基碘原子不唯一")
    i_idx = i_hits[0]
    i_atom = mol.GetAtomWithIdx(i_idx)
    i_neighbors = list(i_atom.GetNeighbors())
    if len(i_neighbors) != 1 or i_neighbors[0].GetSymbol() != "C":
        raise DepictionError(f"内部错误：二芳基醚位点 {iodo_pos} 的芳基碘连接异常")
    c_adj = i_neighbors[0].GetIdx()
    o_hits: list[int] = []
    for atom in mol.GetAtoms():
        if atom.GetSymbol() != "O" or not atom.HasProp("res") or atom.GetIntProp("res") != phenol_pos:
            continue
        if atom.GetTotalNumHs() != 1:
            continue
        nbs = atom.GetNeighbors()
        if len(nbs) == 1 and nbs[0].GetSymbol() == "C" and nbs[0].GetIsAromatic():
            o_hits.append(atom.GetIdx())
    if len(o_hits) != 1:
        raise DepictionError(f"内部错误：二芳基醚位点 {phenol_pos} 的酚羟基氧不唯一")
    o_idx = o_hits[0]
    rw = Chem.RWMol(mol)
    rw.RemoveAtom(i_idx)
    c_new = c_adj - (1 if c_adj > i_idx else 0)
    o_new = o_idx - (1 if o_idx > i_idx else 0)
    rw.AddBond(o_new, c_new, Chem.BondType.SINGLE)
    out = rw.GetMol()
    try:
        Chem.SanitizeMol(out)
    except Exception as exc:  # noqa: BLE001
        raise DepictionError(
            f"二芳基醚 {iodo_pos}-{phenol_pos} 形成后的结构无法通过化学价校验，拒绝渲染：{exc}"
        ) from exc
    return out


def _form_triazole(Chem, mol: Any, azide_raw: str, alkyne_raw: str) -> Any:
    """Azide 标记与 Alkyne 标记经点击环加成生成 1,4-二取代 1,2,3-三唑（原子守恒）。"""
    az_atoms = [
        atom.GetIdx() for atom in mol.GetAtoms()
        if atom.HasProp("label_tag") and atom.GetProp("label_tag") == azide_raw
    ]
    alk_atoms = [
        atom.GetIdx() for atom in mol.GetAtoms()
        if atom.HasProp("label_tag") and atom.GetProp("label_tag") == alkyne_raw
    ]
    term = None
    for idx in az_atoms:
        atom = mol.GetAtomWithIdx(idx)
        if (
            atom.GetSymbol() == "N"
            and atom.GetFormalCharge() == -1
            and atom.GetDegree() == 1
            and atom.GetTotalNumHs() == 0
        ):
            term = idx
            break
    if term is None:
        raise DepictionError(f"内部错误：标记 {azide_raw} 中找不到叠氮末端氮原子")
    mid = mol.GetAtomWithIdx(term).GetNeighbors()[0].GetIdx()
    mid_atom = mol.GetAtomWithIdx(mid)
    if mid_atom.GetSymbol() != "N" or mid_atom.GetFormalCharge() != 1:
        raise DepictionError(f"内部错误：标记 {azide_raw} 的叠氮中间氮原子异常")
    root = None
    for nb in mid_atom.GetNeighbors():
        if nb.GetIdx() != term and nb.GetSymbol() == "N" and nb.GetIdx() in az_atoms:
            root = nb.GetIdx()
            break
    if root is None:
        raise DepictionError(f"内部错误：标记 {azide_raw} 的叠氮根部氮原子异常")
    triple = None
    for bond in mol.GetBonds():
        if bond.GetBondType() != Chem.BondType.TRIPLE:
            continue
        a, b = bond.GetBeginAtomIdx(), bond.GetEndAtomIdx()
        if a in alk_atoms and b in alk_atoms:
            triple = (a, b)
            break
    if triple is None:
        raise DepictionError(f"内部错误：标记 {alkyne_raw} 中找不到端位炔烃三键")
    a, b = triple
    if mol.GetAtomWithIdx(a).GetDegree() == 1:
        c_term, c_int = a, b
    elif mol.GetAtomWithIdx(b).GetDegree() == 1:
        c_term, c_int = b, a
    else:
        raise DepictionError(f"内部错误：标记 {alkyne_raw} 的炔烃不是端位炔烃")
    rw = Chem.RWMol(mol)
    rw.GetBondBetweenAtoms(root, mid).SetBondType(Chem.BondType.SINGLE)
    rw.GetAtomWithIdx(mid).SetFormalCharge(0)
    rw.GetAtomWithIdx(term).SetFormalCharge(0)
    rw.GetBondBetweenAtoms(c_int, c_term).SetBondType(Chem.BondType.DOUBLE)
    rw.AddBond(term, c_int, Chem.BondType.SINGLE)
    rw.AddBond(root, c_term, Chem.BondType.SINGLE)
    out = rw.GetMol()
    try:
        Chem.SanitizeMol(out)
    except Exception as exc:  # noqa: BLE001
        raise DepictionError(
            f"三唑环化 {azide_raw} + {alkyne_raw} 形成后的结构无法通过化学价校验，拒绝渲染：{exc}"
        ) from exc
    return out


def _form_thioether(Chem, mol: Any, cys_pos: int, maleimide_raw: str) -> Any:
    """Cys 侧链巯基对马来酰亚胺双键的 Michael 加成（原子守恒，生成 C–S 单键）。"""
    s_hits = _atoms_with(mol, res=cys_pos, symbol="S")
    if len(s_hits) != 1:
        raise DepictionError(f"内部错误：硫醚环化位点 {cys_pos} 的 Cys 侧链巯基硫原子异常")
    s_idx = s_hits[0]
    s_atom = mol.GetAtomWithIdx(s_idx)
    if s_atom.GetTotalNumHs() != 1 or s_atom.GetDegree() != 1:
        raise DepictionError(f"内部错误：硫醚环化位点 {cys_pos} 的 Cys 侧链巯基硫原子异常")
    mi_set = {
        atom.GetIdx() for atom in mol.GetAtoms()
        if atom.HasProp("label_tag") and atom.GetProp("label_tag") == maleimide_raw
    }

    def _has_carbonyl_c(nb: Any) -> bool:
        return nb.GetSymbol() == "C" and any(
            bb.GetBondType() == Chem.BondType.DOUBLE and bb.GetOtherAtom(nb).GetSymbol() == "O"
            for bb in nb.GetBonds()
        )

    alkene = None
    for bond in mol.GetBonds():
        if bond.GetBondType() != Chem.BondType.DOUBLE:
            continue
        a, b = bond.GetBeginAtomIdx(), bond.GetEndAtomIdx()
        if a not in mi_set or b not in mi_set:
            continue
        aa, ab = mol.GetAtomWithIdx(a), mol.GetAtomWithIdx(b)
        if aa.GetSymbol() != "C" or ab.GetSymbol() != "C":
            continue
        if not (aa.IsInRing() and ab.IsInRing()):
            continue
        if aa.GetTotalNumHs() != 1 or ab.GetTotalNumHs() != 1:
            continue
        if any(_has_carbonyl_c(nb) for nb in aa.GetNeighbors()) and any(
            _has_carbonyl_c(nb) for nb in ab.GetNeighbors()
        ):
            alkene = (a, b)
            break
    if alkene is None:
        raise DepictionError(f"内部错误：标记 {maleimide_raw} 中找不到马来酰亚胺 C=C 双键")
    rw = Chem.RWMol(mol)
    rw.GetBondBetweenAtoms(alkene[0], alkene[1]).SetBondType(Chem.BondType.SINGLE)
    rw.AddBond(s_idx, alkene[0], Chem.BondType.SINGLE)
    out = rw.GetMol()
    try:
        Chem.SanitizeMol(out)
    except Exception as exc:  # noqa: BLE001
        raise DepictionError(
            f"硫醚环化 {maleimide_raw} + Cys{cys_pos} 形成后的结构无法通过化学价校验，拒绝渲染：{exc}"
        ) from exc
    return out


def _acid_sites(Chem, acid: Any) -> list[int]:
    """一元酸的可去质子化位点：羧酸/磺酸 -OH 氧，以及卤化氢（HCl/HBr/HI）。"""
    sites: list[int] = []
    seen: set[int] = set()
    for smarts in ("[CX3](=O)[OX2H1]", "[SX4](=O)(=O)[OX2H1]"):
        patt = Chem.MolFromSmarts(smarts)
        if patt is None:
            continue
        for match in acid.GetSubstructMatches(patt):
            for idx in match:
                atom = acid.GetAtomWithIdx(idx)
                if atom.GetSymbol() == "O" and atom.GetTotalNumHs() == 1 and idx not in seen:
                    seen.add(idx)
                    sites.append(idx)
    for atom in acid.GetAtoms():
        if (
            atom.GetSymbol() in ("Cl", "Br", "I")
            and atom.GetTotalNumHs() == 1
            and atom.GetDegree() == 0
            and atom.GetIdx() not in seen
        ):
            seen.add(atom.GetIdx())
            sites.append(atom.GetIdx())
    return sites


def _deprotonate_acid(Chem, acid: Any, label: str = "") -> Any:
    """一元酸去质子化为共轭碱阴离子（−1）。"""
    sites = _acid_sites(Chem, acid)
    if len(sites) != 1:
        raise DepictionError(
            f"内部错误：酸模板 {label} 不是一元酸（可去质子化位点 {len(sites)} 个），无法去质子化"
        )
    rw = Chem.RWMol(acid)
    atom = rw.GetAtomWithIdx(sites[0])
    atom.SetFormalCharge(-1)
    atom.SetNumExplicitHs(0)
    atom.SetNoImplicit(True)
    out = rw.GetMol()
    try:
        Chem.SanitizeMol(out)
    except Exception as exc:  # noqa: BLE001
        raise DepictionError(
            f"盐 {label} 的酸模板去质子化后的结构无法通过化学价校验，拒绝渲染：{exc}"
        ) from exc
    return out


def _protonate_amine(Chem, mol: Any, site_kind: str, pos: int | None, n_res: int) -> Any:
    """显式质子化：N 端 α-氨基或指定残基未修饰侧链伯胺加质子（+1）。"""
    if site_kind == "nterm":
        hits = _atoms_with(mol, res=1, symbol="N", role="bb_n")
        where = "N 端 α-氨基"
        if len(hits) != 1:
            raise DepictionError("内部错误：找不到 N 端 α-氨基氮原子，无法显式质子化")
        idx = hits[0]
        atom = mol.GetAtomWithIdx(idx)
        h_before = atom.GetTotalNumHs()
        if atom.GetDegree() > 2 or h_before < 1 or h_before > 2:
            raise DepictionError("内部错误：N 端 α-氨基氮的价态/氢数异常，无法显式质子化")
    else:
        hits = _atoms_with(mol, res=pos, symbol="N", exclude_role="bb_n")
        where = f"第 {pos} 位侧链伯胺"
        if len(hits) != 1:
            raise DepictionError(f"内部错误：找不到第 {pos} 位侧链伯胺氮原子，无法显式质子化")
        idx = hits[0]
        atom = mol.GetAtomWithIdx(idx)
        h_before = atom.GetTotalNumHs()
        if atom.GetDegree() != 1 or h_before != 2:
            raise DepictionError(f"内部错误：第 {pos} 位侧链伯胺氮的价态/氢数异常，无法显式质子化")
    rw = Chem.RWMol(mol)
    n_atom = rw.GetAtomWithIdx(idx)
    n_atom.SetFormalCharge(1)
    n_atom.SetNumExplicitHs(h_before + 1)
    n_atom.SetNoImplicit(True)
    out = rw.GetMol()
    try:
        Chem.SanitizeMol(out)
    except Exception as exc:  # noqa: BLE001
        raise DepictionError(f"{where}显式质子化后的结构无法通过化学价校验，拒绝渲染：{exc}") from exc
    return out


def _attach_resin(Chem, mol: Any, resin: dict[str, Any], n_res: int) -> Any:
    """把肽 C 端羧基与树脂连接子（羟基/氨基）缩合成酯/酰胺键（脱去 H2O），保留 * 载体连接点。"""
    patt = Chem.MolFromSmarts("[CX3](=O)[OX2H1]")
    matches = []
    if patt is not None:
        for m in mol.GetSubstructMatches(patt):
            c_atom = mol.GetAtomWithIdx(m[0])
            if (
                c_atom.HasProp("role")
                and c_atom.GetProp("role") == "bb_c"
                and c_atom.HasProp("res")
                and c_atom.GetIntProp("res") == n_res
            ):
                matches.append(m)
    if len(matches) != 1:
        raise DepictionError("内部错误：找不到唯一的 C 端羧基（-COOH），无法连接树脂")
    c_idx, _o_dbl, oh_idx = matches[0]
    link = Chem.MolFromSmiles(str(resin.get("smiles") or ""))
    if link is None:
        raise DepictionError(f"内部错误：树脂 {resin.get('key', '')} 的连接子 SMILES 无法解析")
    dummies = [a.GetIdx() for a in link.GetAtoms() if a.GetAtomicNum() == 0]
    if len(dummies) != 1:
        raise DepictionError(f"内部错误：树脂 {resin.get('key', '')} 连接子应恰有 1 个载体连接点 *")
    from rdkit.Chem import rdMolDescriptors as _rmd

    from_formula = _rmd.CalcMolFormula(link).replace("*", "")
    if _formula_counts(from_formula) != _formula_counts(str(resin.get("formula") or "")):
        raise DepictionError(
            f"内部错误：树脂 {resin.get('key', '')} 的连接子 SMILES 分子式（{from_formula}）与声明不一致"
        )
    reactive = str(resin.get("reactive") or "")
    if reactive == "hydroxyl":
        smarts = "[OX2H1]"
    elif reactive == "amine":
        smarts = "[NX3;H2;!$(NC=O)]"
    else:
        raise DepictionError(f"内部错误：树脂 {resin.get('key', '')} 的反应基团类型未支持：{reactive}")
    rpatt = Chem.MolFromSmarts(smarts)
    rmatches = link.GetSubstructMatches(rpatt) if rpatt is not None else ()
    if len(rmatches) != 1 or len(rmatches[0]) != 1:
        raise DepictionError(
            f"内部错误：树脂 {resin.get('key', '')} 连接子的反应位点不唯一（匹配 {len(rmatches)} 个）"
        )
    h_idx = rmatches[0][0]
    rw = Chem.RWMol(mol)
    rw.RemoveAtom(oh_idx)
    core = rw.GetMol()
    try:
        Chem.SanitizeMol(core)
    except Exception as exc:  # noqa: BLE001
        raise DepictionError(f"树脂连接前移除 C 端羟基失败，拒绝渲染：{exc}") from exc
    if c_idx > oh_idx:
        c_idx -= 1
    combo = Chem.RWMol(Chem.CombineMols(core, link))
    off = core.GetNumAtoms()
    combo.AddBond(c_idx, h_idx + off, Chem.BondType.SINGLE)
    out = combo.GetMol()
    try:
        Chem.SanitizeMol(out)
    except Exception as exc:  # noqa: BLE001
        raise DepictionError(
            f"树脂 {resin.get('name', '')} 连接后的结构无法通过化学价校验，拒绝渲染：{exc}"
        ) from exc
    return out


def _chelate(Chem, mol: Any, binding: dict[str, Any]) -> tuple[Any, int]:
    """把螯合剂标记（DOTA/NOTA/EDTA/NTA/TETA）的游离羧基去质子化，并以配位键把 N/O 给体接到金属离子。"""
    tag = binding["label_raw"]
    name = binding["label_name"]
    label_atoms = [
        atom.GetIdx() for atom in mol.GetAtoms()
        if atom.HasProp("label_tag") and atom.GetProp("label_tag") == tag
    ]
    if not label_atoms:
        raise DepictionError(f"内部错误：找不到标记 {tag} 的原子记录，无法构建金属螯合")
    n_hits: list[int] = []
    oh_hits: list[int] = []
    for idx in label_atoms:
        atom = mol.GetAtomWithIdx(idx)
        if atom.GetSymbol() == "N" and atom.GetTotalNumHs() == 0 and atom.GetDegree() == 3:
            n_hits.append(idx)
            continue
        if atom.GetSymbol() != "O" or atom.GetTotalNumHs() != 1 or atom.GetDegree() != 1:
            continue
        nb = atom.GetNeighbors()[0]
        if nb.GetSymbol() != "C":
            continue
        has_dbl_o = any(
            b.GetBondType() == Chem.BondType.DOUBLE and b.GetOtherAtom(nb).GetSymbol() == "O"
            for b in nb.GetBonds()
        )
        if has_dbl_o:
            oh_hits.append(idx)
    exp_n = int(binding["n_donors"])
    exp_o = int(binding["o_donors"])
    if len(n_hits) != exp_n or len(oh_hits) != exp_o:
        if binding.get("chel_custom"):
            raise DepictionError(
                f"用户自定义螯合剂 {name}（未经内置核验）的配位给体数与声明不符"
                f"（实际 N {len(n_hits)}/声明 {exp_n}，实际游离羧基 {len(oh_hits)}/声明 {exp_o}），拒绝渲染；"
                f"请核对 overlay chelators.{name} 的 n_donors/o_donors 与标记 SMILES 的 N 给体/游离羧基数"
            )
        raise DepictionError(
            f"内部错误：{name} 标记的配位给体数与模板不符（N {len(n_hits)}/{exp_n}，"
            f"游离羧基 {len(oh_hits)}/{exp_o}），拒绝渲染"
        )
    rw = Chem.RWMol(mol)
    for o_idx in oh_hits:
        o_atom = rw.GetAtomWithIdx(o_idx)
        o_atom.SetFormalCharge(-1)
        o_atom.SetNumExplicitHs(0)
    metal = Chem.Atom(binding["element"])
    if binding.get("isotope"):
        metal.SetIsotope(int(binding["isotope"]))
    metal.SetFormalCharge(int(binding["charge"]))
    m_idx = rw.AddAtom(metal)
    for donor_idx in (*n_hits, *oh_hits):
        rw.AddBond(donor_idx, m_idx, Chem.BondType.DATIVE)
    for _ in range(max(0, int(binding.get("axial_waters") or 0))):
        water_o = Chem.Atom("O")
        water_o.SetNumExplicitHs(2)
        water_o.SetNoImplicit(True)
        w_idx = rw.AddAtom(water_o)
        rw.AddBond(w_idx, m_idx, Chem.BondType.DATIVE)
    out = rw.GetMol()
    try:
        Chem.SanitizeMol(out)
    except Exception as exc:  # noqa: BLE001
        raise DepictionError(
            f"金属螯合 {binding['raw']} 形成后的结构无法通过化学价校验，拒绝渲染：{exc}"
        ) from exc
    return out, len(oh_hits)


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


def _select_acyl_carboxyl(Chem, acid: Any) -> tuple[int, int]:
    """返回 (羧基碳索引, 羟基氧索引)；多羧基模板仅当各羧基对称等价（酰基片段规范 SMILES 一致）时允许连接。"""
    patt = Chem.MolFromSmarts("[CX3](=O)[OX2H1]")
    matches = acid.GetSubstructMatches(patt)
    if not matches:
        raise DepictionError("内部错误：标记/偶联物模板不含游离羧基，无法经酰胺键连接")
    if len(matches) > 1:
        fragments = set()
        for _c_idx, _o_dbl, oh_idx in matches:
            rw = Chem.RWMol(acid)
            rw.RemoveAtom(oh_idx)
            frag = rw.GetMol()
            try:
                Chem.SanitizeMol(frag)
            except Exception as exc:  # noqa: BLE001
                raise DepictionError(f"标记/偶联物模板的羧基无法通过化学价校验，拒绝渲染：{exc}") from exc
            fragments.add(Chem.MolToSmiles(frag))
        if len(fragments) != 1:
            raise DepictionError("内部错误：标记/偶联物模板含多个非等价羧基，未定义连接位点")
    return matches[0][0], matches[0][2]


def _acylate(Chem, mol: Any, n_idx: int, acid: Any) -> Any:
    """把标记/偶联物的游离酸模板经羧基与 mol 的氮原子缩合成酰胺（脱去 H2O）。"""
    c_idx, oh_idx = _select_acyl_carboxyl(Chem, acid)
    rw = Chem.RWMol(acid)
    rw.RemoveAtom(oh_idx)
    acyl = rw.GetMol()
    Chem.SanitizeMol(acyl)
    if c_idx > oh_idx:
        c_idx -= 1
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
    for sym, num in re.findall(r"([A-Z][a-z]?)(-?\d*)", formula):
        if num == "":
            n = 1
        elif num == "-":
            n = -1
        else:
            n = int(num)
        counts[sym] = counts.get(sym, 0) + n
    return {k: v for k, v in counts.items() if v}


def _signed_formula(counts: dict[str, int]) -> str:
    """带符号的净增量分子式（正计数按 Hill 记法，负计数写为 -X 或 -Xn）。"""
    pos = {k: v for k, v in counts.items() if v > 0}
    neg = {k: v for k, v in counts.items() if v < 0}
    out = render_formula(pos) if pos else ""
    for sym in sorted(neg):
        mag = -neg[sym]
        out += f"-{sym}{'' if mag == 1 else mag}"
    return out or "0"


def _add_counts(base: dict[str, int], delta: dict[str, int]) -> dict[str, int]:
    out = dict(base)
    for sym, n in delta.items():
        out[sym] = out.get(sym, 0) + n
    return {k: v for k, v in out.items() if v}


def _counts_mono(pt: Any, counts: dict[str, int]) -> float:
    return sum(n * float(pt.GetMostCommonIsotopeMass(sym)) for sym, n in counts.items())


def _has_edits(plan: _Plan) -> bool:
    return bool(
        plan.head_to_tail
        or plan.disulfide_pairs
        or plan.lactam_pairs
        or plan.site_labels
        or plan.staple_pairs
        or plan.diaryl_ether_pairs
        or plan.triazole_pairs
        or plan.thioether_pairs
        or plan.metals
        or plan.salts
        or plan.axial_waters > 0
        or plan.counterions
        or plan.protonations
        or plan.resin is not None
    )


def _compute_form(plan: _Plan) -> str:
    pform = plan.protected_form
    has_edits = _has_edits(plan)
    if pform is not None and not has_edits:
        return str(pform["name"])
    parts = ["头尾成环" if plan.head_to_tail else "线性前体"]
    if plan.disulfide_pairs:
        parts.append("二硫键")
    lac_pure = any(
        isinstance(a, int) and isinstance(b, int) for a, b in plan.lactam_pairs
    )
    lac_mb = any(
        isinstance(a, str) or isinstance(b, str) for a, b in plan.lactam_pairs
    )
    if lac_pure:
        parts.append("侧链内酰胺")
    if lac_mb:
        parts.append("侧链-主链内酰胺")
    if plan.staple_pairs:
        parts.append("订书肽")
    if plan.diaryl_ether_pairs:
        parts.append("二芳基醚")
    if plan.triazole_pairs:
        parts.append("三唑环化")
    if plan.thioether_pairs:
        parts.append("硫醚环化")
    if plan.site_labels:
        parts.append("标记/偶联物")
    if pform is not None:
        parts.append(str(pform["name"]))
    if plan.metals:
        parts.append("金属螯合")
    if plan.axial_waters:
        parts.append("轴向水")
    if plan.counterions:
        parts.append("反离子")
    if plan.salts:
        parts.append("盐形式")
    if plan.protonations:
        parts.append("显式质子化")
    if plan.resin is not None:
        parts.append("树脂结合态")
    return " + ".join(parts)


def _alpha_anchor(mol: Any, n_idx: int) -> int:
    """从残基骨架 N 出发定位单字母标注锚点：优先唯一 Cα（自身无羰基且邻接羰基碳），无则标注在 N 上。"""

    def _has_carbonyl(idx: int) -> bool:
        atom = mol.GetAtomWithIdx(idx)
        return any(
            bond.GetBondTypeAsDouble() == 2.0
            and mol.GetAtomWithIdx(bond.GetOtherAtomIdx(idx)).GetSymbol() == "O"
            for bond in atom.GetBonds()
        )

    cands: list[int] = []
    for nb in mol.GetAtomWithIdx(n_idx).GetNeighbors():
        if nb.GetSymbol() != "C" or _has_carbonyl(nb.GetIdx()):
            continue
        for cc in nb.GetNeighbors():
            if cc.GetSymbol() == "C" and _has_carbonyl(cc.GetIdx()):
                cands.append(nb.GetIdx())
                break
    return cands[0] if len(cands) == 1 else n_idx


def _annotate_residue_letters(Chem: Any, parsed: ParsedSequence, plan: _Plan, mol: Any) -> dict[int, int] | None:
    """在各残基骨架锚点原子写入 atomNote=单字母简写（与 parsed.stripped 逐位一致）。

    两路径：编辑态经片段 props（res/role=bb_n）定位；拼接态按各模板独立原子数累加推算
    骨架 N 序号（SMILES 原子顺序即出现顺序）。任何残基锚点缺失则整体放弃标注——
    部分标注会破坏逐位对应，比不标注更糟。返回 {残基位置: 锚点原子序号}；放弃时返回 None。
    """
    letters = parsed.stripped
    if not letters:
        return None
    if _has_edits(plan):
        bb_n: dict[int, int] = {}
        for residue in parsed.residues:
            found = _atoms_with(mol, res=residue.pos, role="bb_n")
            if not found:
                return
            bb_n[residue.pos] = found[0]
    else:
        pieces = [plan.prefix, *(unit for _r, unit, _k in plan.units), plan.suffix]
        counts: list[int] = []
        for piece in pieces:
            frag = Chem.MolFromSmiles(piece) if piece else None
            if piece and frag is None:
                return
            counts.append(frag.GetNumAtoms() if frag is not None else 0)
        offset = counts[0]
        bb_n = {}
        for (residue, _unit, _k), cnt in zip(plan.units, counts[1:-1]):
            bb_n[residue.pos] = offset
            offset += cnt
    anchors: dict[int, int] = {}
    for residue in parsed.residues:
        if residue.pos not in bb_n:
            return None
        anchor = _alpha_anchor(mol, bb_n[residue.pos])
        mol.GetAtomWithIdx(anchor).SetProp("atomNote", letters[residue.pos - 1])
        anchors[residue.pos] = anchor
    return anchors


def _build_parsed(parsed: ParsedSequence, options: DepictOptions | None = None) -> tuple[dict, Any]:
    opts = _normalize_options(options)
    plan = _resolve(parsed, opts)
    if plan.unresolved:
        raise DepictionError(_unresolved_message(plan.unresolved), unresolved=plan.unresolved)

    Chem, rdDepictor, rdCoordGen, rdMolDescriptors, Descriptors, _ = _rdkit()
    tpl, _ov = _resolve_templates(opts.overlay)
    labels_tpl = tpl.get("labels") or {}
    mono_ref, avg_ref, formula_ref = composition_masses(parsed.annotation)
    expected_counts = _formula_counts(formula_ref)
    expected_mono = mono_ref
    expected_charge = 0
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
            delta_parts.append(f"+{_signed_formula(net)}（{pform['name']}）")

    has_edits = _has_edits(plan)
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
            mol = _form_lactam(Chem, mol, donor, acceptor, len(parsed.residues))
            expected_counts = _add_counts(expected_counts, {k: -v for k, v in _H2O_COUNTS.items()})
            expected_mono -= _counts_mono(pt, _H2O_COUNTS)
            lac_kind = "侧链-主链内酰胺" if isinstance(donor, str) or isinstance(acceptor, str) else "侧链内酰胺"
            delta_parts.append(f"-H2O（{lac_kind} {donor}-{acceptor}）")
        for i, j in plan.staple_pairs:
            mol = _form_staple(Chem, mol, i, j)
            expected_counts = _add_counts(
                expected_counts, {k: -v for k, v in _C2H4_COUNTS.items()}
            )
            expected_mono -= _counts_mono(pt, _C2H4_COUNTS)
            delta_parts.append(f"-C2H4（订书肽 {i}-{j}）")
        for iodo, phenol in plan.diaryl_ether_pairs:
            mol = _form_diaryl_ether(Chem, mol, iodo, phenol)
            expected_counts = _add_counts(
                expected_counts, {k: -v for k, v in _HI_COUNTS.items()}
            )
            expected_mono -= _counts_mono(pt, _HI_COUNTS)
            delta_parts.append(f"-HI（二芳基醚 {iodo}-{phenol}）")
        for name, site_kind, pos, raw in plan.site_labels:
            spec = _label_material(tpl, name)
            label_mol = Chem.MolFromSmiles(spec["smiles"])
            if label_mol is None:
                raise DepictionError(f"内部错误：标记/偶联物模板 {name} 的 SMILES 无法解析")
            label_counts = _formula_counts(rdMolDescriptors.CalcMolFormula(label_mol))
            target = _find_label_target(mol, site_kind, pos)
            before_n = mol.GetNumAtoms()
            if spec["reactive"] == "isothiocyanate":
                delta = label_counts
                mol = _thiocarbamoyl(Chem, mol, target, label_mol)
            else:
                delta = _add_counts(label_counts, {k: -v for k, v in _H2O_COUNTS.items()})
                mol = _acylate(Chem, mol, target, label_mol)
            for idx in range(before_n, mol.GetNumAtoms()):
                mol.GetAtomWithIdx(idx).SetProp("label_tag", raw)
            expected_counts = _add_counts(expected_counts, delta)
            expected_mono += _counts_mono(pt, delta)
            delta_parts.append(f"+{render_formula(delta)}（{raw}）")
        for pair in plan.triazole_pairs:
            mol = _form_triazole(Chem, mol, pair["azide_raw"], pair["alkyne_raw"])
            delta_parts.append(
                f"±0（三唑环化 {pair['azide_raw']}+{pair['alkyne_raw']}，原子守恒）"
            )
        for pair in plan.thioether_pairs:
            mol = _form_thioether(Chem, mol, int(pair["cys_pos"]), pair["maleimide_raw"])
            delta_parts.append(
                f"±0（硫醚环化 {pair['maleimide_raw']}+Cys{pair['cys_pos']}，原子守恒）"
            )
        for binding in plan.metals:
            mol, deprot = _chelate(Chem, mol, binding)
            delta = {binding["element"]: 1, "H": -deprot}
            expected_counts = _add_counts(expected_counts, delta)
            expected_mono += _counts_mono(pt, delta)
            if binding.get("isotope"):
                expected_mono += float(binding.get("isotope_delta") or 0.0)
            expected_charge += int(binding["charge"]) - deprot
            delta_parts.append(f"+{_signed_formula(delta)}（金属螯合 {binding['raw']}）")
            n_w = int(binding.get("axial_waters") or 0)
            if n_w:
                water = {k: v * n_w for k, v in _H2O_COUNTS.items()}
                expected_counts = _add_counts(expected_counts, water)
                expected_mono += _counts_mono(pt, water)
                delta_parts.append(
                    f"+{render_formula(water)}（轴向水 {n_w}×H2O，{binding['raw']}）"
                )
        for ci in plan.counterions:
            ion = Chem.MolFromSmiles(str(ci["smiles"]))
            if ion is None:
                raise DepictionError(f"内部错误：反离子模板 {ci['key']} 的 SMILES 无法解析")
            ion_formula = re.sub(r"[+-]\d*$", "", rdMolDescriptors.CalcMolFormula(ion))
            ion_counts = _formula_counts(ion_formula)
            if ion_counts != _formula_counts(str(ci["formula"])):
                raise DepictionError(f"内部错误：反离子 {ci['key']} 的模板分子式与声明不一致")
            if int(Chem.GetFormalCharge(ion)) != int(ci["charge"]):
                raise DepictionError(f"内部错误：反离子 {ci['key']} 的模板电荷与声明不一致")
            ci_count = int(ci["count"])
            scaled_ci = {k: v * ci_count for k, v in ion_counts.items()}
            for _ in range(ci_count):
                mol = Chem.CombineMols(mol, ion)
            try:
                Chem.SanitizeMol(mol)
            except Exception as exc:  # noqa: BLE001
                raise DepictionError(
                    f"反离子 {ci['raw']} 拼接后的结构无法通过化学价校验，拒绝渲染：{exc}"
                ) from exc
            expected_counts = _add_counts(expected_counts, scaled_ci)
            expected_mono += _counts_mono(pt, scaled_ci)
            expected_charge += int(ci["charge"]) * ci_count
            delta_parts.append(
                f"+{render_formula(scaled_ci)}（{ci_count}×{ci['name']}，反离子）"
            )
        for p in plan.protonations:
            mol = _protonate_amine(Chem, mol, p["site_kind"], p["pos"], len(parsed.residues))
            h_add = {"H": 1}
            expected_counts = _add_counts(expected_counts, h_add)
            expected_mono += _counts_mono(pt, h_add)
            expected_charge += 1
            delta_parts.append(f"+H（显式质子化 {p['site_txt']}）")
        salt_split = (
            _salt_protonation_split(plan)
            if plan.protonations
            else [(salt, 0) for salt in plan.salts]
        )
        for salt, deprot_p in salt_split:
            acid = Chem.MolFromSmiles(salt["smiles"])
            if acid is None:
                raise DepictionError(f"内部错误：盐形式模板 {salt['key']} 的 SMILES 无法解析")
            acid_counts = _formula_counts(rdMolDescriptors.CalcMolFormula(acid))
            declared = _formula_counts(salt["formula"])
            if acid_counts != declared:
                raise DepictionError(f"内部错误：盐形式 {salt['key']} 的模板分子式与声明不一致")
            count = int(salt["count"])
            scaled = {k: v * count for k, v in acid_counts.items()}
            if deprot_p:
                scaled = _add_counts(scaled, {"H": -deprot_p})
                anion = _deprotonate_acid(Chem, acid, salt["key"])
                for _ in range(deprot_p):
                    mol = Chem.CombineMols(mol, anion)
            for _ in range(count - deprot_p):
                mol = Chem.CombineMols(mol, acid)
            try:
                Chem.SanitizeMol(mol)
            except Exception as exc:  # noqa: BLE001
                raise DepictionError(f"盐形式 {salt['raw']} 拼接后的结构无法通过化学价校验，拒绝渲染：{exc}") from exc
            expected_counts = _add_counts(expected_counts, scaled)
            expected_mono += _counts_mono(pt, scaled)
            expected_charge -= deprot_p
            salt_suffix = f"{count}×{salt['name']}，盐形式"
            if deprot_p:
                salt_suffix += f"；其中 {deprot_p} 分子提供质子"
            delta_parts.append(f"+{render_formula(scaled)}（{salt_suffix}）")
        if plan.resin is not None:
            mol = _attach_resin(Chem, mol, plan.resin, len(parsed.residues))
            delta_resin = _resin_delta(plan.resin)
            expected_counts = _add_counts(expected_counts, delta_resin)
            expected_mono += _counts_mono(pt, delta_resin)
            delta_parts.append(
                f"+{_signed_formula(delta_resin)}（{plan.resin['name']}，脱去 H2O）"
            )

    expected_formula = render_formula(expected_counts)
    formula_got_raw = rdMolDescriptors.CalcMolFormula(mol)
    formula_got = re.sub(r"[+-]\d*$", "", formula_got_raw)
    if plan.resin is not None:
        dummy_count = sum(1 for atom in mol.GetAtoms() if atom.GetAtomicNum() == 0)
        if dummy_count != 1:
            raise DepictionError(f"内部错误：树脂结合态应恰有 1 个载体连接点 *（实际 {dummy_count} 个）")
        formula_got = formula_got.replace("*", "")
    mono_got = float(Descriptors.ExactMolWt(mol))
    charge_got = int(Chem.GetFormalCharge(mol))
    if (
        formula_got != expected_formula
        or abs(mono_got - expected_mono) > MASS_TOLERANCE
        or charge_got != expected_charge
    ):
        custom_txt = ""
        if plan.custom_templates:
            names = "、".join(
                f"{custom_kind_label(c['kind'])} {c['key']}" for c in plan.custom_templates
            )
            custom_txt = f"；本次使用用户自定义模板（未经内置核验）：{names}"
        raise DepictionError(
            "结构模板拼接结果与内置解析不一致，拒绝渲染："
            f"模板给出 {formula_got_raw}（{mono_got:.4f} Da，形式电荷 {charge_got:+d}），"
            f"期望 {expected_formula}（{expected_mono:.4f} Da，形式电荷 {expected_charge:+d}）"
            + custom_txt
        )

    anchors = _annotate_residue_letters(Chem, parsed, plan, mol)
    avg_mass = avg_ref if (not has_edits and plan.protected_form is None) else float(Descriptors.MolWt(mol))
    warnings = _stereo_warnings(Chem, plan)
    try:
        from rdkit import rdBase

        with rdBase.BlockLogs():
            rdCoordGen.AddCoords(mol)
    except Exception:  # noqa: BLE001 - 布局引擎失败时回退 RDKit 默认布局（仅影响排版）
        rdDepictor.Compute2DCoords(mol)

    # 供 Ketcher 画板载入的 molblock：锚点原子写 molFileAlias（单字母），Ketcher 显示时替换元素符号；
    # 只影响显示，不改变任何原子/键。molblock 生成后立即清除 alias 属性，避免随 3D SDF 等后续导出泄漏。
    molblock = ""
    if anchors:
        try:
            from rdkit import rdBase as _rdBase

            for idx in anchors.values():
                atom = mol.GetAtomWithIdx(idx)
                alias = atom.GetProp("atomNote")
                if alias == "H":
                    # 裸 "H" 会被 Ketcher 追加氢数下标（bundle flQ 渲染 implicitH+1）显示成 H2；
                    # 追加零宽空格使其按普通文本渲染，画布上仍显示为 H
                    alias += "\u200b"
                atom.SetProp("molFileAlias", alias)
            with _rdBase.BlockLogs():
                molblock = Chem.MolToMolBlock(mol)
            # V2000 counts 行第 5 字段（chiral flag）置 1： depiction 定义了绝对立体，
            # Ketcher 对 flag=0 的手性原子显示误导性的 "AND Enantiomer"，flag=1 显示 ABS
            lines = molblock.splitlines()
            if len(lines) > 3 and lines[3].endswith("V2000"):
                cnt = lines[3]
                lines[3] = cnt[:12] + "  1" + cnt[15:]
                molblock = "\n".join(lines)
        except Exception:  # noqa: BLE001 - molblock 仅供画板载入，失败不阻塞渲染
            molblock = ""
        finally:
            for idx in anchors.values():
                mol.GetAtomWithIdx(idx).ClearProp("molFileAlias")

    form = _compute_form(plan)
    metadata = _structure_metadata(plan, tpl)
    to_verify = [_meta_unverified_line(m) for m in metadata if not m.get("verified")]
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
        "formal_charge": int(expected_charge),
        "smiles": Chem.MolToSmiles(mol),
        "molblock": molblock,
        "template_version": depiction_template_version(),
        "source": DEPICTION_SOURCE,
        "warnings": warnings,
        "notes": list(plan.notes),
        "metadata": metadata,
        "to_verify": to_verify,
        "overlay": dict(plan.overlay) if plan.overlay else None,
        "custom_templates": [dict(c) for c in plan.custom_templates],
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
    含金属元素的分子（如金属螯合物）禁用三维构象：RDKit ETKDG/力场对 dative 键的嵌入不代表真实配位几何。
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
        "blocked": False,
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

        if any(atom.GetAtomicNum() == 0 for atom in mol.GetAtoms()):
            meta["blocked"] = True
            meta["note"] = (
                "树脂结合态不生成三维构象（树脂连接子含聚合物载体连接点 *）："
                "载体聚合物链/交联结构未建模，RDKit ETKDG/MMFF94/UFF 无法对载体连接点嵌入或优化；"
                "如需树脂-肽三维结构，请参考实验结构或专门的聚合物/界面建模。"
            )
            return meta, ""
        metals = sorted(
            {
                atom.GetSymbol()
                for atom in mol.GetAtoms()
                if atom.GetSymbol() not in _CONFORMER_ALLOWED_ELEMENTS
            }
        )
        if metals:
            meta["blocked"] = True
            meta["note"] = (
                f"金属螯合物不生成三维构象（检测到金属元素：{'、'.join(metals)}）："
                "RDKit ETKDG/MMFF94/UFF 对金属配位键（dative）的嵌入与优化不代表真实配位几何"
                "（配位数、键长、轴向水/第二配位层均未建模）；"
                "如需金属配合物三维结构，请参考实验晶体结构（如 CSD）或专门的量子化学/配位力场计算。"
            )
            return meta, ""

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
    overlay_sig: str = "",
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
    opts_key = (
        opts.cyclization,
        opts.disulfides,
        opts.lactams,
        opts.labels,
        opts.protected,
        opts.staples,
        opts.diaryl_ethers,
        opts.protections,
        opts.metals,
        opts.salts,
        opts.triazoles,
        opts.thioethers,
        opts.overlay,
        opts.axial_water,
        opts.counterions,
        opts.protonations,
        opts.resin,
    )
    meta, svg = _depict_cached(
        sequence, opts_key, width or 0, height or 0, use_3d, n_ensemble, overlay_signature(opts.overlay)
    )
    out = dict(meta)
    out["warnings"] = list(meta["warnings"])
    out["notes"] = list(meta["notes"])
    out["metadata"] = [
        {
            **m,
            "sources": [dict(s) for s in m.get("sources") or []],
            "evidence": list(m.get("evidence") or []),
        }
        for m in meta.get("metadata") or []
    ]
    out["to_verify"] = list(meta.get("to_verify") or [])
    out["overlay"] = dict(meta["overlay"]) if meta.get("overlay") else None
    out["custom_templates"] = [dict(c) for c in meta.get("custom_templates") or []]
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
        formal_charge=res.get("formal_charge", 0),
        smiles=res["smiles"],
        molblock=res.get("molblock", ""),
        template_version=res["template_version"],
        source=res["source"],
        warnings=list(res["warnings"]),
        notes=list(res["notes"]),
        svg=res["svg"],
        form=res.get("form", "线性前体"),
        formula_delta=res.get("formula_delta", ""),
        conformer=res.get("conformer"),
        sdf=res.get("sdf", ""),
        metadata=res.get("metadata", []),
        to_verify=list(res.get("to_verify", [])),
        overlay=dict(res["overlay"]) if res.get("overlay") else None,
        custom_templates=[dict(c) for c in res.get("custom_templates") or []],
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
    ]
    charge = int(info.get("formal_charge", 0) or 0)
    if charge:
        lines.append(f"形式电荷：{charge:+d}")
    lines.extend(
        [
            f"单同位素：{info['mono_mass']:.4f} Da（平均 {info['avg_mass']:.4f} Da）",
            f"SMILES  ：{info['smiles']}",
            f"模板库  ：{info['source']}@{info['template_version']}（结构形式：{form}）",
        ]
    )
    overlay_info = info.get("overlay")
    if overlay_info:
        lines.append(
            f"模板overlay：{overlay_info.get('file', '')}（名称 {overlay_info.get('name', '')}，"
            f"版本 {overlay_info.get('version', '?')}）"
        )
    custom = info.get("custom_templates") or []
    if custom:
        lines.append("自定义模板（未经内置核验）：")
        for item in custom:
            lines.append(
                f"  - {custom_kind_label(item.get('kind', ''))} {item.get('key', '')}"
                f"（来源：{item.get('source', '')}）"
            )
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
    metadata = info.get("metadata") or []
    verified_meta = [m for m in metadata if m.get("verified")]
    if verified_meta:
        lines.append("已核实元数据（人工文献核实并签署，作为结论）：")
        for m in verified_meta:
            lines.append(f"  - {m.get('conclusion', '')}")
            for ev in m.get("evidence") or []:
                lines.append(f"    - {ev}")
    if info.get("to_verify"):
        lines.append("待验证（保护基/金属元数据的脱除条件与正交性未经人工核实，不写成结论）：")
        lines.extend(f"  - {item}" for item in info["to_verify"])
    return "\n".join(lines)


def list_protect_options(
    sequence: str, *, protected: str = "none", overlay: str = ""
) -> dict[str, Any]:
    """只读检查：列出序列各位点的基础保护基与可用 --protect 保护基。

    不渲染结构、不落盘、不应用任何 --protect 覆盖；仅汇总模板库已有的映射。
    """
    parsed = parse_sequence(sequence)
    if parsed.unsupported:
        raise DepictionError(
            "无法列出 --protect 覆盖位点：序列含未支持项（"
            + "；".join(parsed.unsupported)
            + "），不猜测位点"
        )
    tpl, ov = _resolve_templates(overlay)
    groups_lib = tpl.get("protecting_groups") or {}
    natural_set = set(tpl["natural_units"])
    alias_units = tpl.get("alias_units") or {}
    protected_forms = tpl.get("protected_forms") or {}
    protected_options = ["none", *protected_forms]
    protected_key = (str(protected or "none")).strip() or "none"
    pform: dict[str, Any] | None = None
    if protected_key != "none":
        pform = _effective_protected_form(tpl, protected_key)
        if pform is None:
            raise DepictionError(
                f"未内置保护形式 {protected_key}（可选：{'、'.join(protected_options)}）"
            )
    p_natural_groups = (pform.get("natural_groups") or {}) if pform else {}
    p_d_groups = (pform.get("d_groups") or {}) if pform else {}
    p_alias_groups = (pform.get("alias_groups") or {}) if pform else {}
    positions: list[dict[str, Any]] = []
    for r in parsed.residues:
        selector_key = _residue_protect_selector(r, natural_set)
        available_groups = (
            _protect_groups_for_selector(groups_lib, selector_key)
            if selector_key is not None
            else []
        )
        base_group = ""
        if pform is not None and not r.mods:
            if r.alias:
                base = D_ALIAS_TO_AA.get(r.alias)
                if base:
                    base_group = str(p_d_groups.get(base) or "")
                elif r.alias in alias_units:
                    base_group = str(p_alias_groups.get(r.alias) or "")
            else:
                base_group = str(p_natural_groups.get(r.aa) or "")
        if r.mods:
            overridable = False
            type_selector = ""
            note = "--protect 不能覆盖带额外修饰的残基"
        elif selector_key is None:
            overridable = False
            type_selector = ""
            note = "该非天然残基未内置保护单元映射，--protect 不适用"
        elif not available_groups:
            overridable = False
            type_selector = selector_key
            note = "该残基没有可用的保护基映射"
        else:
            overridable = True
            type_selector = _protect_type_selector(r)
            note = ""
        positions.append(
            {
                "pos": r.pos,
                "residue": r.label,
                "site": f"{r.label}{r.pos}",
                "aa": r.aa,
                "alias": r.alias or "",
                "mods": list(r.mods),
                "selector": selector_key or "",
                "overridable": overridable,
                "type_selector": type_selector,
                "base_group": base_group,
                "available_groups": available_groups,
                "note": note,
            }
        )
    return {
        "ok": True,
        "proforma": parsed.proforma,
        "display": parsed.display,
        "length": len(parsed.residues),
        "protected": protected_key,
        "protected_name": str(pform.get("name", "")) if pform else "",
        "protected_description": str(pform.get("description", "")) if pform else "",
        "protected_options": protected_options,
        "overlay": (
            {"file": ov.path, "name": ov.name, "version": ov.version} if ov is not None else None
        ),
        "custom_groups": list((ov.entries.get("protecting_groups") or {})) if ov else [],
        "custom_protected_forms": list((ov.entries.get("protected_forms") or {})) if ov else [],
        "positions": positions,
        "note": (
            "只读检查：不渲染、不落盘、不应用 --protect 覆盖；"
            "实际绘制时需在 --protected 基础形式上显式写 --protect TARGET=GROUP，"
            "覆盖组合的正交性/脱除条件未验证"
            + ("；overlay 自定义保护基/保护形式为未经内置核验模板" if ov is not None else "")
            + "。"
        ),
    }


def render_protect_list_text(data: dict[str, Any]) -> str:
    lines = [f"序列    ：{data['proforma']}（长度 {data['length']}）"]
    ovl = data.get("overlay")
    if ovl:
        lines.append(
            f"模板overlay：{ovl.get('file', '')}（名称 {ovl.get('name', '')}，版本 {ovl.get('version', '?')}）"
        )
        custom_groups = data.get("custom_groups") or []
        custom_forms = data.get("custom_protected_forms") or []
        if custom_groups:
            lines.append(f"自定义保护基（未经内置核验）：{'、'.join(custom_groups)}")
        if custom_forms:
            lines.append(f"自定义保护形式（未经内置核验）：{'、'.join(custom_forms)}")
    if data["protected"] == "none":
        lines.append("保护形式：none（未指定基础保护形式）")
        lines.append("只读检查：不渲染、不落盘、不应用 --protect 覆盖；基础保护基需配 --protected 查看")
        lines.append(f"可选 --protected：{'、'.join(data['protected_options'])}")
    else:
        name = data.get("protected_name") or ""
        desc = data.get("protected_description") or ""
        lines.append(f"保护形式：{data['protected']}" + (f"（{name}）" if name else ""))
        if desc:
            lines.append(f"  说明：{desc}")
        lines.append(
            "只读检查：不渲染、不落盘、不应用 --protect 覆盖；"
            "实际绘制请显式写 --protect TARGET=GROUP"
        )
    for p in data["positions"]:
        base_txt = (
            "未指定（用 --protected 选择）"
            if data["protected"] == "none"
            else (p["base_group"] or "未保护")
        )
        if p["overridable"]:
            groups = "、".join(p["available_groups"])
            first_grp = p["available_groups"][0]
            lines.append(
                f"位点 {p['pos']} {p['residue']}｜基础保护基：{base_txt}｜可用 --protect 保护基：{groups}"
            )
            lines.append(
                f"  写法示例：--protect {p['type_selector']}=<GROUP>（按残基类型，作用于全部 {p['type_selector']} 位点）"
                f" 或 --protect {p['site']}=<GROUP>（按位点，如 {p['site']}={first_grp}）"
            )
        else:
            lines.append(f"位点 {p['pos']} {p['residue']}｜基础保护基：{base_txt}｜不可覆盖：{p['note']}")
    if not data["positions"]:
        lines.append("（序列为空）")
    return "\n".join(lines)
