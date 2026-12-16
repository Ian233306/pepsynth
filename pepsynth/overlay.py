"""用户自定义模板 overlay：本地 YAML 提供 SMILES / 名称 / 来源，只增不改内置模板。

overlay 条目一律标记为「用户自定义模板，未经内置核验」（custom=True, verified=False），
仍经与内置模板相同的分子式 / 单同位素质量 / 形式电荷闭环校验（拼接结果不符即拒绝渲染）。
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

OVERLAY_SECTIONS = (
    "labels",
    "salts",
    "protecting_groups",
    "protected_forms",
    "chelators",
    "chelation_metals",
)
_TOP_LEVEL_KEYS = ("version", "name", "description", *OVERLAY_SECTIONS)
_NATURAL_PROTECTABLE = frozenset("CDEHKNRQSTWY")
_AMINE_ALIASES = ("Orn", "Dab", "Dap")
_SALT_KEY_RE = re.compile(r"^[a-z][a-z0-9_-]*$")
_LABEL_KEY_RE = re.compile(r"^[^\s@:]+$")
_GROUP_KEY_RE = re.compile(r"^[^\s=:,@]+$")
_FORM_KEY_RE = re.compile(r"^[^\s,@=]+$")
_ELEMENT_RE = re.compile(r"^[A-Z][a-z]?$")
_PEG_KEY_RE = re.compile(r"^m?PEG\d+$", re.IGNORECASE)
_BRANCHED_PEG_KEY_RE = re.compile(r"^\d+armPEG\d+$", re.IGNORECASE)
_NON_METALS = frozenset(
    {
        "H", "He", "B", "C", "N", "O", "F", "Ne",
        "Si", "P", "S", "Cl", "Ar", "As", "Se", "Br", "Kr",
        "Te", "I", "Xe", "At", "Rn",
    }
)

CUSTOM_KIND_LABELS = {
    "label": "标记/偶联物",
    "salt": "盐形式",
    "protecting_group": "保护基",
    "protected_form": "保护形式",
    "chelator": "螯合剂",
    "chelation_metal": "金属",
}


def custom_kind_label(kind: str) -> str:
    return CUSTOM_KIND_LABELS.get(str(kind), str(kind))


class OverlayError(ValueError):
    """模板 overlay 文件不可读、格式不符、与内置模板冲突或 SMILES 预校验失败。"""


@dataclass(frozen=True)
class TemplateOverlay:
    path: str
    name: str
    version: str
    description: str = ""
    entries: dict[str, dict[str, dict[str, Any]]] = field(default_factory=dict)

    def source_for(self, section: str, key: str) -> str:
        entry = (self.entries.get(section) or {}).get(key) or {}
        return str(entry.get("source") or "")


class _UniqueKeyLoader(yaml.SafeLoader):
    pass


def _construct_unique_mapping(
    loader: yaml.SafeLoader, node: yaml.MappingNode, deep: bool = False
) -> dict[Any, Any]:
    loader.flatten_mapping(node)
    mapping: dict[Any, Any] = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        try:
            duplicate = key in mapping
        except TypeError as exc:
            raise OverlayError(
                f"YAML 映射键必须是标量（行 {key_node.start_mark.line + 1}）"
            ) from exc
        if duplicate:
            raise OverlayError(f"YAML 存在重复键 {key!r}（行 {key_node.start_mark.line + 1}）")
        mapping[key] = loader.construct_object(value_node, deep=deep)
    return mapping


_UniqueKeyLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _construct_unique_mapping
)


def _rdkit() -> tuple[Any, Any]:
    try:
        from rdkit import Chem
        from rdkit.Chem import rdMolDescriptors
    except ImportError as exc:  # pragma: no cover - 环境相关
        raise OverlayError("RDKit 未安装，无法解析与预校验模板 overlay 的 SMILES") from exc
    return Chem, rdMolDescriptors


def _text(entry: dict[str, Any], field_name: str, where: str, *, required: bool = False) -> str:
    if field_name not in entry or entry[field_name] is None:
        if required:
            raise OverlayError(f"{where} 缺少 {field_name}（必须提供）")
        return ""
    value = entry[field_name]
    if not isinstance(value, str):
        raise OverlayError(f"{where}.{field_name} 必须是字符串")
    value = value.strip()
    if required and not value:
        raise OverlayError(f"{where}.{field_name} 不能为空")
    return value


def _source(entry: dict[str, Any], where: str) -> str:
    value = entry.get("source")
    if value is None or (isinstance(value, str) and not value.strip()):
        raise OverlayError(
            f"{where} 缺少 source（每个自定义模板都必须写明来源，如 PubChem CID、DOI、厂商目录或内部记录；无来源不收录）"
        )
    if not isinstance(value, str):
        raise OverlayError(f"{where}.source 必须是字符串（如 PubChem CID、DOI、厂商目录或内部记录）")
    return value.strip()


def _source_entry(source: str) -> list[dict[str, str]]:
    text = source.strip()
    low = text.lower()
    for typ, prefix in (("doi", "doi:"), ("pmid", "pmid:"), ("csd", "csd:")):
        if low.startswith(prefix):
            ref = text[len(prefix):].strip()
            if ref:
                return [{"type": typ, "id": ref}]
    return [{"type": "other", "id": text}]


def _check_fields(entry: Any, where: str, allowed: tuple[str, ...]) -> dict[str, Any]:
    if not isinstance(entry, dict):
        raise OverlayError(f"{where} 必须是映射（包含字段：{'、'.join(allowed)}）")
    for key in entry:
        if not isinstance(key, str):
            raise OverlayError(f"{where} 的字段名必须是字符串")
    for banned in ("verified", "verified_by", "verified_on", "sources"):
        if banned in entry:
            raise OverlayError(
                f"{where} 不允许字段 {banned}：overlay 模板一律视为未核实，请用 source 提供来源"
            )
    for key in entry:
        if key not in allowed:
            raise OverlayError(f"{where} 不允许字段 {key}（允许字段：{'、'.join(allowed)}）")
    return entry


def _section_map(data: dict[str, Any], section: str, base: str) -> dict[str, Any]:
    raw = data.get(section)
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise OverlayError(f"{base}：{section} 必须是以模板名为键的映射")
    for key in raw:
        if not isinstance(key, str) or not key.strip():
            raise OverlayError(f"{base}：{section} 的模板名必须是非空字符串")
        if key != key.strip():
            raise OverlayError(f"{base}：{section}.{key!r} 模板名首尾不能有空白")
    return raw


def _parse_neutral_mol(smiles: str, where: str) -> Any:
    Chem, _ = _rdkit()
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        raise OverlayError(f"{where} 无法解析为化学结构：{smiles}")
    charge = Chem.GetFormalCharge(mol)
    if charge != 0:
        raise OverlayError(
            f"{where} 必须是电中性分子（当前形式电荷 {charge:+d}）；带电荷模板不收录"
        )
    return mol


def _validate_label_reactive(Chem: Any, mol: Any, reactive: str, where: str) -> None:
    if reactive == "isothiocyanate":
        patt = Chem.MolFromSmarts("[NX2]=[CX2]=[SX1]")
        if len(mol.GetSubstructMatches(patt)) != 1:
            raise OverlayError(
                f"{where} 声明 reactive=isothiocyanate，但不是单一异硫氰酸酯（R-N=C=S）"
            )
        return
    patt = Chem.MolFromSmarts("[CX3](=O)[OX2H1]")
    matches = mol.GetSubstructMatches(patt)
    if not matches:
        raise OverlayError(f"{where} 声明 reactive=carboxyl，但不含游离羧基（-C(=O)OH）")
    if len(matches) > 1:
        fragments: set[str] = set()
        for match in matches:
            oh_idx = match[2]
            rw = Chem.RWMol(mol)
            rw.RemoveAtom(oh_idx)
            frag = rw.GetMol()
            try:
                Chem.SanitizeMol(frag)
            except Exception:  # noqa: BLE001
                continue
            fragments.add(Chem.MolToSmiles(frag))
        if len(fragments) != 1:
            raise OverlayError(
                f"{where} 含多个非等价羧基，未定义连接位点（reactive=carboxyl 仅支持单一或对称等价羧基）"
            )


def _load_labels(raw: dict[str, Any], base: str) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    Chem, _ = _rdkit()
    fields = ("smiles", "name", "reactive", "source", "note")
    for key, entry in raw.items():
        where = f"{base}：labels.{key}"
        if not _LABEL_KEY_RE.match(key):
            raise OverlayError(f"{where} 名称无效：不能含空白、@ 或 :（--label 写法 NAME@SITE）")
        if _PEG_KEY_RE.match(key):
            raise OverlayError(f"{where} 与内置 PEGn/mPEGn 离散通式命名冲突，请换用其他名称")
        if _BRANCHED_PEG_KEY_RE.match(key):
            raise OverlayError(
                f"{where} 与内置支化 PEG 通式（2armPEGn/3armPEGn）命名冲突，请换用其他名称"
            )
        _check_fields(entry, where, fields)
        smiles = _text(entry, "smiles", where, required=True)
        reactive = _text(entry, "reactive", where) or "carboxyl"
        if reactive not in ("carboxyl", "isothiocyanate"):
            raise OverlayError(
                f"{where}.reactive 只能是 carboxyl 或 isothiocyanate（当前：{reactive}）"
            )
        source = _source(entry, where)
        display_name = _text(entry, "name", where) or key
        note = _text(entry, "note", where)
        mol = _parse_neutral_mol(smiles, f"{where}.smiles")
        _validate_label_reactive(Chem, mol, reactive, f"{where}.smiles")
        out[key] = {
            "smiles": smiles,
            "reactive": reactive,
            "source": source,
            "name": display_name,
            "note": note,
            "custom": True,
        }
    return out


def _load_salts(raw: dict[str, Any], base: str) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    _, rdMolDescriptors = _rdkit()
    fields = ("smiles", "formula", "name", "source", "note")
    for key, entry in raw.items():
        where = f"{base}：salts.{key}"
        if not _SALT_KEY_RE.match(key):
            raise OverlayError(
                f"{where} 键名须为小写字母开头、仅含小写字母/数字/_/-（--salt 写法 {key.lower()}:COUNT）"
            )
        _check_fields(entry, where, fields)
        smiles = _text(entry, "smiles", where, required=True)
        formula = _text(entry, "formula", where, required=True)
        name = _text(entry, "name", where, required=True)
        source = _source(entry, where)
        note = _text(entry, "note", where)
        mol = _parse_neutral_mol(smiles, f"{where}.smiles")
        got = str(rdMolDescriptors.CalcMolFormula(mol))
        if got != formula:
            raise OverlayError(
                f"{where}.formula 与 smiles 的分子式不一致（声明 {formula}，SMILES 给出 {got}）"
            )
        out[key] = {
            "name": name,
            "smiles": smiles,
            "formula": formula,
            "source": source,
            "note": note,
            "custom": True,
        }
    return out


def _unit_selector_valid(selector: str) -> bool:
    if selector in _AMINE_ALIASES:
        return True
    if len(selector) == 1 and selector in _NATURAL_PROTECTABLE:
        return True
    return len(selector) == 3 and selector.startswith("D-") and selector[2:] in _NATURAL_PROTECTABLE


def _applicable_txt(units: dict[str, Any]) -> str:
    seen: list[str] = []
    for key in units:
        name = key[2:] if key.startswith("D-") else key
        if name not in seen:
            seen.append(name)
    return "、".join(seen) or "（无）"


def _load_protecting_groups(raw: dict[str, Any], base: str) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    fields = ("name", "formula", "units", "source", "note", "removal_conditions", "orthogonality")
    for key, entry in raw.items():
        where = f"{base}：protecting_groups.{key}"
        if not _GROUP_KEY_RE.match(key):
            raise OverlayError(f"{where} 保护基名无效：不能含空白或 = , : @")
        _check_fields(entry, where, fields)
        name = _text(entry, "name", where, required=True)
        formula = _text(entry, "formula", where, required=True)
        source = _source(entry, where)
        note = _text(entry, "note", where)
        removal = _text(entry, "removal_conditions", where)
        ortho = _text(entry, "orthogonality", where)
        units_raw = entry.get("units")
        if not isinstance(units_raw, dict) or not units_raw:
            raise OverlayError(
                f"{where}.units 必须是非空映射（残基选择器 → 保护单元 SMILES 片段，如 K: '...'、D-K: '...'）"
            )
        units: dict[str, str] = {}
        for selector, unit_smiles in units_raw.items():
            if not isinstance(selector, str) or not _unit_selector_valid(selector):
                raise OverlayError(
                    f"{where}.units 的残基选择器 {selector!r} 无效（可用：{'、'.join(sorted(_NATURAL_PROTECTABLE))} "
                    "与对应 D-X 成对，或 Orn/Dab/Dap）"
                )
            if not isinstance(unit_smiles, str) or not unit_smiles.strip():
                raise OverlayError(f"{where}.units.{selector} 必须是非空 SMILES 字符串")
            unit_smiles = unit_smiles.strip()
            _parse_neutral_mol(unit_smiles, f"{where}.units.{selector}")
            units[selector] = unit_smiles
        for selector in sorted(_NATURAL_PROTECTABLE):
            if selector in units and f"D-{selector}" not in units:
                raise OverlayError(
                    f"{where}.units 缺少 D-{selector}（天然氨基酸选择器 {selector} 必须同时提供 L/D 单元）"
                )
            if f"D-{selector}" in units and selector not in units:
                raise OverlayError(
                    f"{where}.units 缺少 {selector}（D-{selector} 必须与 L 型选择器成对）"
                )
        out[key] = {
            "formula": formula,
            "name": name,
            "source": source,
            "note": note,
            "removal_conditions": removal,
            "orthogonality": ortho,
            "sources": _source_entry(source),
            "verified": False,
            "verified_by": "",
            "verified_on": "",
            "units": units,
            "custom": True,
        }
    return out


def _load_protected_forms(raw: dict[str, Any], base: str) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    fields = ("variant_of", "overrides", "name", "description", "notes", "source")
    for key, entry in raw.items():
        where = f"{base}：protected_forms.{key}"
        if not _FORM_KEY_RE.match(key):
            raise OverlayError(f"{where} 保护形式名无效：不能含空白或 , @ =")
        _check_fields(entry, where, fields)
        variant_of = _text(entry, "variant_of", where, required=True)
        if variant_of == key:
            raise OverlayError(f"{where}.variant_of 不能指向自身")
        source = _source(entry, where)
        name = _text(entry, "name", where) or f"{key} 保护形式"
        description = _text(entry, "description", where) or f"基于 {variant_of} 的覆盖保护形式"
        raw_notes = entry.get("notes")
        notes: list[str] = []
        if raw_notes is not None:
            if not isinstance(raw_notes, list) or not all(isinstance(x, str) for x in raw_notes):
                raise OverlayError(f"{where}.notes 必须是字符串列表")
            notes = [x.strip() for x in raw_notes if x.strip()]
        notes.append(
            f"由 variant_of={variant_of} 展开的覆盖保护形式：仅替换 overrides 列出的侧链保护基，"
            "其余残基保护基、N 端前缀与 C 端后缀同基础形式。"
        )
        notes.append(
            f"用户自定义模板，未经内置核验（来源：{source}）；覆盖组合的正交性与脱除条件为使用者自述，需按文献/实验另行验证。"
        )
        overrides_raw = entry.get("overrides")
        if not isinstance(overrides_raw, dict) or not overrides_raw:
            raise OverlayError(
                f"{where}.overrides 必须是非空映射（残基选择器 → 保护基名，如 K: Mtt、Orn: Mtt）；"
                "overlay 保护形式仅支持 variant_of + overrides 覆盖基础形式"
            )
        overrides: dict[str, str] = {}
        for selector, group_name in overrides_raw.items():
            if not isinstance(selector, str) or (
                selector not in _NATURAL_PROTECTABLE and selector not in _AMINE_ALIASES
            ):
                raise OverlayError(
                    f"{where}.overrides 的残基选择器 {selector!r} 无效（可用：{'、'.join(sorted(_NATURAL_PROTECTABLE))} "
                    "单字母，或 Orn/Dab/Dap；D 型与 L 型共用同一选择器）"
                )
            if not isinstance(group_name, str) or not group_name.strip():
                raise OverlayError(f"{where}.overrides.{selector} 必须是非空保护基名字符串")
            overrides[selector] = group_name.strip()
        out[key] = {
            "variant_of": variant_of,
            "overrides": overrides,
            "name": name,
            "description": description,
            "notes": notes,
            "source": source,
            "custom": True,
        }
    return out


def _load_chelators(raw: dict[str, Any], base: str) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    fields = ("n_donors", "o_donors", "donors_text", "source", "note")
    for key, entry in raw.items():
        where = f"{base}：chelators.{key}"
        _check_fields(entry, where, fields)
        n_raw, o_raw = entry.get("n_donors"), entry.get("o_donors")
        for field_name, value in (("n_donors", n_raw), ("o_donors", o_raw)):
            if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                raise OverlayError(
                    f"{where}.{field_name} 必须是非负整数（给体数：可配位叔胺 N 数 / 去质子化游离羧基 O 数）"
                )
        if n_raw + o_raw < 1:
            raise OverlayError(f"{where} 的 n_donors 与 o_donors 不能同时为 0")
        source = _source(entry, where)
        note = _text(entry, "note", where)
        donors_text = _text(entry, "donors_text", where) or (
            f"{key} {n_raw} 个 N 给体 + {o_raw} 个去质子化游离羧基"
        )
        out[key] = {
            "n_donors": n_raw,
            "o_donors": o_raw,
            "donors_text": donors_text,
            "source": source,
            "note": note,
            "custom": True,
        }
    return out


def _load_chelation_metals(raw: dict[str, Any], base: str) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    Chem, _ = _rdkit()
    fields = ("charge", "source", "note", "removal_conditions", "orthogonality")
    for key, entry in raw.items():
        where = f"{base}：chelation_metals.{key}"
        if not _ELEMENT_RE.match(key):
            raise OverlayError(f"{where} 元素符号须为规范写法（如 Ga、Zr；首字母大写）")
        try:
            atom = Chem.Atom(key)
        except Exception as exc:  # noqa: BLE001
            raise OverlayError(f"{where} 不是有效元素符号：{key}") from exc
        if atom.GetSymbol() != key:
            raise OverlayError(f"{where} 元素符号须为规范写法（应写作 {atom.GetSymbol()}）")
        if key in _NON_METALS:
            raise OverlayError(f"{where} 不是金属元素（仅收录金属离子）")
        _check_fields(entry, where, fields)
        charge = entry.get("charge")
        if not isinstance(charge, int) or isinstance(charge, bool) or not (1 <= charge <= 8):
            raise OverlayError(
                f"{where}.charge 必须是 1–8 的整数（金属离子形式电荷，如 Ga 3、Cu 2）"
            )
        source = _source(entry, where)
        note = _text(entry, "note", where)
        removal = _text(entry, "removal_conditions", where)
        ortho = _text(entry, "orthogonality", where)
        out[key] = {
            "charge": charge,
            "source": source,
            "note": note,
            "removal_conditions": removal,
            "orthogonality": ortho,
            "sources": _source_entry(source),
            "verified": False,
            "verified_by": "",
            "verified_on": "",
            "custom": True,
        }
    return out


_LOADERS = {
    "labels": _load_labels,
    "salts": _load_salts,
    "protecting_groups": _load_protecting_groups,
    "protected_forms": _load_protected_forms,
    "chelators": _load_chelators,
    "chelation_metals": _load_chelation_metals,
}


def load_overlay(path: str) -> TemplateOverlay:
    """读取并校验本地 overlay YAML（不合并内置模板；冲突与跨段引用在 merge_overlay 检查）。"""
    raw_path = str(path or "").strip()
    if not raw_path:
        raise OverlayError("模板 overlay 路径不能为空")
    file_path = Path(raw_path).expanduser()
    if not file_path.is_file():
        raise OverlayError(f"模板 overlay 文件不存在或不是文件：{raw_path}")
    try:
        text = file_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise OverlayError(f"无法读取模板 overlay 文件 {raw_path}：{exc}") from exc
    try:
        data = yaml.load(text, Loader=_UniqueKeyLoader)
    except OverlayError as exc:
        raise OverlayError(f"模板 overlay {raw_path}：{exc}") from exc
    except yaml.YAMLError as exc:
        raise OverlayError(f"模板 overlay {raw_path} YAML 解析失败：{exc}") from exc
    if data is None:
        data = {}
    if not isinstance(data, dict):
        raise OverlayError(f"模板 overlay {raw_path} 顶层必须是映射（含 version/name/description 与模板段）")
    base = f"模板 overlay {raw_path}"
    for key in data:
        if not isinstance(key, str):
            raise OverlayError(f"{base}：顶层键必须是字符串")
    unknown = [key for key in data if key not in _TOP_LEVEL_KEYS]
    if unknown:
        raise OverlayError(
            f"{base}：不允许顶层字段 {'、'.join(unknown)}（允许：{'、'.join(_TOP_LEVEL_KEYS)}）"
        )
    name = _text(data, "name", base) or file_path.stem
    version_raw = data.get("version")
    if version_raw is None or (isinstance(version_raw, str) and not version_raw.strip()):
        version = "未注明"
    elif isinstance(version_raw, (str, int, float)) and not isinstance(version_raw, bool):
        version = str(version_raw).strip()
    else:
        raise OverlayError(f"{base}：version 必须是字符串或数字")
    description = _text(data, "description", base)
    entries: dict[str, dict[str, dict[str, Any]]] = {}
    for section in OVERLAY_SECTIONS:
        raw = _section_map(data, section, base)
        if not raw:
            continue
        loaded = _LOADERS[section](raw, base)
        if loaded:
            entries[section] = loaded
    if not entries:
        raise OverlayError(
            f"{base}：未定义任何自定义模板（可用段：{'、'.join(OVERLAY_SECTIONS)}）"
        )
    return TemplateOverlay(
        path=str(file_path),
        name=name,
        version=version,
        description=description,
        entries=entries,
    )


def merge_overlay(base: dict[str, Any], overlay: TemplateOverlay) -> dict[str, Any]:
    """把 overlay 合并到内置模板副本：只增不改（与内置键冲突即报 OverlayError）。"""
    merged = dict(base)
    base_labels = dict(base.get("labels") or {})
    base_salts = dict(base.get("salts") or {})
    base_groups = dict(base.get("protecting_groups") or {})
    base_forms = dict(base.get("protected_forms") or {})
    base_chelators = dict(base.get("chelators") or {})
    base_metals = dict(base.get("chelation_metals") or {})
    entries = overlay.entries
    where = f"模板 overlay {overlay.path}"

    labels = dict(base_labels)
    label_notes = dict(base.get("label_notes") or {})
    for key, entry in (entries.get("labels") or {}).items():
        if key in base_labels:
            raise OverlayError(
                f"{where}：labels.{key} 与内置模板同名，overlay 不得覆盖内置模板（只增不改，请换用新名称）"
            )
        labels[key] = {
            "smiles": entry["smiles"],
            "reactive": entry["reactive"],
            "source": entry["source"],
            "custom": True,
        }
        note = f"用户自定义模板，未经内置核验；来源：{entry['source']}"
        if entry.get("note"):
            note += f"；{entry['note']}"
        label_notes[key] = note
    merged["labels"] = labels
    merged["label_notes"] = label_notes

    salts = dict(base_salts)
    for key, entry in (entries.get("salts") or {}).items():
        if key in base_salts:
            raise OverlayError(
                f"{where}：salts.{key} 与内置盐同名，overlay 不得覆盖内置模板（只增不改，请换用新名称）"
            )
        salts[key] = dict(entry)
    merged["salts"] = salts

    groups = dict(base_groups)
    for key, entry in (entries.get("protecting_groups") or {}).items():
        if key in base_groups:
            raise OverlayError(
                f"{where}：protecting_groups.{key} 与内置保护基同名，overlay 不得覆盖内置模板（只增不改，请换用新名称）"
            )
        groups[key] = dict(entry)
    merged["protecting_groups"] = groups

    chelators = dict(base_chelators)
    for key, entry in (entries.get("chelators") or {}).items():
        if key in base_chelators:
            raise OverlayError(
                f"{where}：chelators.{key} 与内置螯合剂同名，overlay 不得覆盖内置模板（只增不改，请换用新名称）"
            )
        if key not in labels:
            raise OverlayError(
                f"{where}：chelators.{key} 需要同名标记模板（labels）已内置或在同一 overlay 的 labels 中定义；"
                f"请补充 labels.{key}.smiles 后用 --label {key}@SITE 连接"
            )
        chelators[key] = dict(entry)
    merged["chelators"] = chelators

    metals = dict(base_metals)
    base_metal_lower = {k.lower(): k for k in base_metals}
    for key, entry in (entries.get("chelation_metals") or {}).items():
        if key in base_metals or key.lower() in base_metal_lower:
            raise OverlayError(
                f"{where}：chelation_metals.{key} 与内置金属同名，overlay 不得覆盖内置模板（只增不改，请换用新元素）"
            )
        metals[key] = dict(entry)
    merged["chelation_metals"] = metals

    forms = dict(base_forms)
    for key, entry in (entries.get("protected_forms") or {}).items():
        if key in base_forms:
            raise OverlayError(
                f"{where}：protected_forms.{key} 与内置保护形式同名，overlay 不得覆盖内置模板（只增不改，请换用新名称）"
            )
        forms[key] = dict(entry)
    for key, entry in (entries.get("protected_forms") or {}).items():
        chain = [key]
        cur = entry
        while "variant_of" in cur:
            nxt = str(cur["variant_of"])
            if nxt in chain:
                raise OverlayError(
                    f"{where}：protected_forms.{key} 的 variant_of 存在循环引用（{' → '.join(chain + [nxt])}）"
                )
            if nxt not in forms:
                raise OverlayError(
                    f"{where}：protected_forms.{key}.variant_of 引用的基础形式 {nxt} 不存在"
                    "（须为内置基础保护形式或本 overlay 中定义的保护形式）"
                )
            chain.append(nxt)
            cur = forms[nxt]
        for selector, group_name in entry["overrides"].items():
            group = groups.get(group_name)
            if group is None:
                raise OverlayError(
                    f"{where}：protected_forms.{key}.overrides.{selector} 引用的保护基 {group_name} 未定义"
                    "（须为内置 protecting_groups 或本 overlay 中定义）"
                )
            units = group.get("units") or {}
            if selector in _AMINE_ALIASES:
                ok = selector in units
            else:
                ok = selector in units and f"D-{selector}" in units
            if not ok:
                raise OverlayError(
                    f"{where}：保护基 {group_name} 缺少残基 {selector} 的保护单元"
                    f"（适用残基：{_applicable_txt(units)}），不能用于 protected_forms.{key}.overrides.{selector}"
                )
    merged["protected_forms"] = forms
    return merged


def overlay_signature(path: str) -> str:
    """overlay 文件内容指纹（用于绘制缓存隔离；文件缺失返回 missing）。"""
    raw_path = str(path or "").strip()
    if not raw_path:
        return ""
    try:
        data = Path(raw_path).expanduser().read_bytes()
    except OSError:
        return "missing"
    return hashlib.sha256(data).hexdigest()
