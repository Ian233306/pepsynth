"""交互结构绘图（Ketcher）→ ProForma 可计算对象。

流程：Ketcher 画布导出 molfile（或用户给 SMILES）→ RDKit 解析与校验 →
按元素组成换算为 ProForma 片段，并用内置 ``parse_sequence`` /
``composition_masses`` 回读校验，校验不过则拒绝输出。

两种模式（都以「完整游离氨基酸」形式绘制结构）：
- ``residue``（非天然残基）：残基式 = 所绘分子式 − H2O → ``X[Formula:...]``
- ``modification``（修饰残基）：差值式 = 所绘分子式 − 碱基天然氨基酸游离式
  → ``{AA}[Formula:...]``（差值可为负计数，如去 H2O 写作 ``H-2O-1``）

边界（不猜测）：
- ``[Formula:...]`` 只记录元素组成，不保留立体化学、电荷分布、同位素与连接方式；
  手性中心只在结果里给出提示，不做构型归属。
- 净电荷不为 0、多片段（盐/抗衡离子）、含通配原子/自由基/同位素的输入直接拒绝。
- 缺少羧基或氮原子的结构拒绝换算（要求绘制完整氨基酸骨架，而非侧链/修饰基团）。
- 标签建议只基于分子式匹配（同分异构体会同时列出），不宣称结构同一性。
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .parsing import ParseError, composition_masses, parse_sequence, render_formula
from .residues import H2O_MONO, KNOWN_RESIDUE_MASSES, NATURAL_RESIDUE_FORMULAS, NON_NATURAL

KETCHER_VERSION = "3.21.0"
STANDARD_AA = "ACDEFGHIKLMNPQRSTVWY"
AA_NAMES_CN: dict[str, tuple[str, str]] = {
    "A": ("Ala", "丙氨酸"),
    "C": ("Cys", "半胱氨酸"),
    "D": ("Asp", "天冬氨酸"),
    "E": ("Glu", "谷氨酸"),
    "F": ("Phe", "苯丙氨酸"),
    "G": ("Gly", "甘氨酸"),
    "H": ("His", "组氨酸"),
    "I": ("Ile", "异亮氨酸"),
    "K": ("Lys", "赖氨酸"),
    "L": ("Leu", "亮氨酸"),
    "M": ("Met", "甲硫氨酸"),
    "N": ("Asn", "天冬酰胺"),
    "P": ("Pro", "脯氨酸"),
    "Q": ("Gln", "谷氨酰胺"),
    "R": ("Arg", "精氨酸"),
    "S": ("Ser", "丝氨酸"),
    "T": ("Thr", "苏氨酸"),
    "V": ("Val", "缬氨酸"),
    "W": ("Trp", "色氨酸"),
    "Y": ("Tyr", "酪氨酸"),
}

WEB_DIR = Path(__file__).resolve().parent / "web"
KETCHER_DIR = WEB_DIR / "ketcher"
STATIC_FILES: dict[str, tuple[str, str]] = {
    "index.html": (str(KETCHER_DIR / "index.html"), "text/html; charset=utf-8"),
    "app.js": (str(KETCHER_DIR / "app.js"), "text/javascript; charset=utf-8"),
    "app.css": (str(KETCHER_DIR / "app.css"), "text/css; charset=utf-8"),
    "ui.js": (str(KETCHER_DIR / "ui.js"), "text/javascript; charset=utf-8"),
}
MASS_TOLERANCE = 0.005

_FORMULA_TOKEN = re.compile(r"([A-Z][a-z]?)(\d*)")
_CARBOXYL_SMARTS = "[CX3](=O)[OX2H1,OX1-]"


class KetcherError(ValueError):
    """结构输入、换算或校验失败（CLI 退出码 2）。"""


def _rdkit():
    try:
        from rdkit import Chem, rdBase
        from rdkit.Chem import Descriptors
    except ImportError as exc:  # pragma: no cover - 环境相关
        raise KetcherError(
            "RDKit 未安装，无法把结构换算为 ProForma。安装：pip install rdkit（或 pip install -e \".[draw]\" / \".[blocks]\"）"
        ) from exc
    return Chem, rdBase, Descriptors


def parse_formula(formula: str) -> dict[str, int]:
    """解析只含正计数的 Hill 式（如 C4H7NO）。"""
    counts: dict[str, int] = {}
    pos = 0
    for match in _FORMULA_TOKEN.finditer(formula):
        if match.start() != pos:
            raise ValueError(f"无法解析化学式：{formula!r}")
        pos = match.end()
        symbol, digits = match.group(1), match.group(2)
        counts[symbol] = counts.get(symbol, 0) + (int(digits) if digits else 1)
    if pos != len(formula):
        raise ValueError(f"无法解析化学式：{formula!r}")
    return counts


def render_signed_formula(counts: dict[str, int]) -> str:
    """带负计数的差值式（ProForma 写法：H-2O-1）。"""
    order: list[str] = []
    for sym in ("C", "H"):
        if counts.get(sym):
            order.append(sym)
    order.extend(sorted(s for s, n in counts.items() if n and s not in ("C", "H")))
    parts: list[str] = []
    for sym in order:
        n = counts[sym]
        if n > 0:
            parts.append(sym + (str(n) if n != 1 else ""))
        else:
            parts.append(f"{sym}-{abs(n)}")
    return "".join(parts)


def _natural_free_counts(aa: str) -> dict[str, int]:
    counts = parse_formula(NATURAL_RESIDUE_FORMULAS[aa])
    counts["H"] = counts.get("H", 0) + 2
    counts["O"] = counts.get("O", 0) + 1
    return counts


def _diff_counts(a: dict[str, int], b: dict[str, int]) -> dict[str, int]:
    out: dict[str, int] = {}
    for sym in set(a) | set(b):
        n = a.get(sym, 0) - b.get(sym, 0)
        if n:
            out[sym] = n
    return out


def _load_mol(Chem, rdBase, struct: str, fmt: str):
    raw = struct or ""
    if not raw.strip():
        raise KetcherError("结构输入为空：请先在 Ketcher 画布上绘制结构，或提供 SMILES / molfile。")
    if fmt not in ("auto", "smiles", "molfile"):
        raise KetcherError(f"未知结构格式：{fmt!r}（可选 auto / smiles / molfile）。")
    if fmt == "auto":
        fmt = "molfile" if ("V2000" in raw or "V3000" in raw) else "smiles"
    with rdBase.BlockLogs():
        if fmt == "molfile":
            # 不能用 strip()：Ketcher/Indigo 的 molfile 以空标题行开头，RDKit 依赖行位
            text = raw.replace("\r\n", "\n").replace("\r", "\n")
            mol = Chem.MolFromMolBlock(text, sanitize=True, removeHs=False)
            if mol is None and not text.startswith("\n"):
                mol = Chem.MolFromMolBlock("\n" + text, sanitize=True, removeHs=False)
            if mol is None:
                mol = Chem.MolFromMolBlock(text, sanitize=True, removeHs=False, strictParsing=False)
        else:
            mol = Chem.MolFromSmiles(raw.strip())
    if mol is None:
        if fmt == "molfile":
            raise KetcherError("molfile 无法解析：可能价态或芳香性不合法，或包含不支持的结构。请检查所绘结构。")
        raise KetcherError("SMILES 无法解析：请检查括号、价态与电荷是否正确。")
    return mol, fmt


def _element_counts(Chem, mol) -> dict[str, int]:
    try:
        with_explicit_h = Chem.AddHs(Chem.RemoveHs(mol))
    except Exception as exc:  # pragma: no cover - RDKit 内部错误
        raise KetcherError(f"结构规范化失败：{exc}") from exc
    counts: dict[str, int] = {}
    for atom in with_explicit_h.GetAtoms():
        symbol = atom.GetSymbol()
        counts[symbol] = counts.get(symbol, 0) + 1
    return counts


def _structure_warnings(Chem, mol, *, kind: str, base: str, centers: list[tuple[int, str]]) -> list[str]:
    warnings: list[str] = []
    atoms = list(mol.GetAtoms())
    has_n = any(a.GetAtomicNum() == 7 for a in atoms)
    carboxyl = Chem.MolFromSmarts(_CARBOXYL_SMARTS)
    has_carboxyl = bool(carboxyl is not None and mol.HasSubstructMatch(carboxyl))
    if not (has_carboxyl and has_n):
        missing = []
        if not has_carboxyl:
            missing.append("羧基 -C(=O)OH")
        if not has_n:
            missing.append("氮原子 N")
        if kind == "residue":
            raise KetcherError(
                f"未检测到完整氨基酸骨架（缺少：{'、'.join(missing)}）。"
                "非天然残基请绘制为完整的游离氨基酸（同时含羧基与氨基/亚氨基）；"
                "若只画了侧链或保护基，请补全主链。"
            )
        raise KetcherError(
            f"未检测到完整氨基酸骨架（缺少：{'、'.join(missing)}）。"
            "修饰残基请绘制「碱基氨基酸 + 修饰」的完整游离氨基酸，而不是只绘制修饰基团。"
        )
    charge = Chem.GetFormalCharge(mol)
    if charge == 0 and any(a.GetFormalCharge() != 0 for a in atoms):
        warnings.append("检测到两性离子（净电荷为 0 但含带电原子）；元素组成与中性形式一致，按总分子式换算。")
    if centers:
        defined = sum(1 for _, tag in centers if tag in ("R", "S"))
        stereo = f"结构含 {len(centers)} 个手性中心（{defined} 个已指定构型）"
        if kind == "residue":
            warnings.append(
                f"{stereo}；ProForma 的 [Formula:...] 只记录元素组成，不保留立体化学。"
                "若为 D-型等特定构型，请改用内置别名（如 D-Ala）或人工确认。"
            )
        else:
            three = AA_NAMES_CN[base][0]
            warnings.append(
                f"{stereo}；[Formula:...] 修饰只记录元素组成变化，不记录手性。"
                f"请确认所绘修饰氨基酸与所选碱基 {base}（{three}，天然为 L-型）的构型一致。"
            )
    return warnings


def _roundtrip(token: str, drawn_mono: float) -> dict[str, Any]:
    try:
        parsed = parse_sequence(token)
        mono, avg, hill = composition_masses(parsed.annotation)
    except ParseError as exc:
        raise KetcherError(f"生成的 ProForma 片段未通过内置解析器校验：{exc.render()}") from exc
    if abs(mono - drawn_mono) > MASS_TOLERANCE:
        raise KetcherError(
            f"内部校验失败：生成的片段 {token} 质量 {mono:.4f} Da 与所绘结构 {drawn_mono:.4f} Da 不一致，已拒绝输出。"
        )
    return {
        "proforma": token,
        "display": parsed.display,
        "mono_mass": round(mono, 6),
        "avg_mass": round(avg, 4),
        "hill_formula": hill,
    }


def convert_structure(struct: str, kind: str = "residue", base: str = "", fmt: str = "auto") -> dict[str, Any]:
    """把所绘结构（SMILES 或 molfile）换算为带解析校验的 ProForma 片段。"""
    if kind not in ("residue", "modification"):
        raise KetcherError(f"未知绘图模式：{kind!r}（可选 residue 非天然残基 / modification 修饰残基）。")
    base_code = (base or "").strip().upper()
    if kind == "modification" and (len(base_code) != 1 or base_code not in STANDARD_AA):
        raise KetcherError(
            f"修饰残基需要指定 20 种天然氨基酸之一作为碱基（如 base=S），收到：{base!r}。"
        )
    Chem, rdBase, Descriptors = _rdkit()
    mol, detected_fmt = _load_mol(Chem, rdBase, struct, fmt)

    atoms = list(mol.GetAtoms())
    if not atoms:
        raise KetcherError("所绘结构没有任何原子（画布为空）。请先绘制结构或点击示例后再转换。")
    if any(a.GetAtomicNum() == 0 for a in atoms):
        raise KetcherError("结构包含通配原子（* 或 R 基团）；本工具不猜测基团，请绘制完整、确定的原子结构。")
    if any(a.GetNumRadicalElectrons() for a in atoms):
        raise KetcherError("结构含自由基（未成对电子）；ProForma [Formula:...] 无法表达，请改为闭壳层结构。")
    if any(a.GetIsotope() for a in atoms):
        raise KetcherError("结构含同位素标记；[Formula:...] 仅描述元素组成、不记录同位素，请移除同位素标签。")
    fragments = Chem.GetMolFrags(mol)
    if len(fragments) > 1:
        raise KetcherError(
            f"所绘结构包含 {len(fragments)} 个不相连的片段（如盐、抗衡离子或多个分子）。"
            "请只绘制一个分子，并先移除抗衡离子。"
        )
    charge = Chem.GetFormalCharge(mol)
    if charge != 0:
        raise KetcherError(
            f"所绘结构净电荷不为 0（{charge:+d}）。[Formula:...] 只描述中性元素组成；"
            "请把羧基、氨基、磷酸等画成中性形式（-COOH、-NH2、-P(=O)(OH)2）。"
        )

    counts = _element_counts(Chem, mol)
    formula_str = render_formula(counts)
    drawn_mono = float(Descriptors.ExactMolWt(mol))
    drawn_avg = float(Descriptors.MolWt(mol))
    centers = [tuple(c) for c in Chem.FindMolChiralCenters(mol, includeUnassigned=True)]
    canonical_smiles = Chem.MolToSmiles(mol)

    warnings = _structure_warnings(Chem, mol, kind=kind, base=base_code, centers=centers)
    result: dict[str, Any] = {
        "ok": True,
        "kind": kind,
        "base": base_code if kind == "modification" else None,
        "token": "",
        "drawn": {
            "formula": formula_str,
            "monoisotopic_mass": round(drawn_mono, 6),
            "average_mass": round(drawn_avg, 4),
            "charge": charge,
            "fragments": 1,
            "chiral_centers": len(centers),
            "defined_stereo_centers": sum(1 for _, tag in centers if tag in ("R", "S")),
            "canonical_smiles": canonical_smiles,
            "source_format": detected_fmt,
        },
        "residue_formula": None,
        "residue_monoisotopic_mass": None,
        "delta_formula": None,
        "delta_monoisotopic_mass": None,
        "alias_matches": [],
        "natural_formula_matches": [],
        "warnings": warnings,
        "notes": [],
    }

    if kind == "residue":
        if counts.get("H", 0) < 2 or counts.get("O", 0) < 1:
            raise KetcherError(
                f"所绘分子式为 {formula_str}，不足以减去一分子 H2O 得到残基式；"
                "非天然残基请绘制完整的游离氨基酸（含 -COOH 与 -NH2/-NH-）。"
            )
        residue_counts = _diff_counts(counts, {"H": 2, "O": 1})
        residue_formula = render_formula(residue_counts)
        token = f"X[Formula:{residue_formula}]"
        check = _roundtrip(token, drawn_mono)
        result["token"] = token
        result["residue_formula"] = residue_formula
        result["residue_monoisotopic_mass"] = round(drawn_mono - H2O_MONO, 6)
        result["check"] = check
        alias_matches = sorted(n.alias for n in NON_NATURAL.values() if n.formula == residue_formula)
        natural_matches = [aa for aa in STANDARD_AA if NATURAL_RESIDUE_FORMULAS[aa] == residue_formula]
        result["alias_matches"] = alias_matches
        result["natural_formula_matches"] = natural_matches
        if alias_matches:
            result["notes"].append(
                f"残基式 {residue_formula} 与内置非天然残基别名 {('、'.join(alias_matches))} 相同；"
                "若目标就是其中之一，可直接写别名（分子式相同不代表结构同一，同分异构体需自行确认）。"
            )
        if natural_matches:
            result["notes"].append(
                f"残基式 {residue_formula} 与天然氨基酸 {('、'.join(natural_matches))} 相同（可能为同分异构体）；"
                "若确为该天然残基直接写单字母即可。"
            )
        return result

    base_free = _natural_free_counts(base_code)
    delta = _diff_counts(counts, base_free)
    if not delta:
        three, cn = AA_NAMES_CN[base_code]
        raise KetcherError(
            f"所绘结构与碱基 {base_code}（{three}，{cn}）的游离氨基酸完全相同，差值为 0，无需修饰。"
        )
    delta_formula = render_signed_formula(delta)
    token = f"{base_code}[Formula:{delta_formula}]"
    check = _roundtrip(token, drawn_mono)
    base_free_mono = KNOWN_RESIDUE_MASSES[base_code] + H2O_MONO
    result["token"] = token
    result["delta_formula"] = delta_formula
    result["delta_monoisotopic_mass"] = round(drawn_mono - base_free_mono, 6)
    result["check"] = check
    return result


def check_sequence(raw: str) -> dict[str, Any]:
    """用内置解析器校验（含所生成片段的）ProForma 序列并返回可计算量。"""
    text = (raw or "").strip()
    if not text:
        raise KetcherError("序列为空：请输入包含所生成片段的 ProForma 2.1 序列。")
    try:
        parsed = parse_sequence(text)
        mono, avg, hill = composition_masses(parsed.annotation)
    except ParseError as exc:
        raise KetcherError(exc.render()) from exc
    return {
        "ok": True,
        "input": raw,
        "display": parsed.display,
        "length": len(parsed.residues),
        "mono_mass": round(mono, 6),
        "avg_mass": round(avg, 4),
        "formula": hill,
        "residues": [{"pos": r.pos, "aa": r.aa, "mods": list(r.mods)} for r in parsed.residues],
        "nterm_mods": list(parsed.nterm_mods),
        "cterm_mods": list(parsed.cterm_mods),
    }


def ketcher_assets_status() -> dict[str, Any]:
    missing = [name for name, (path, _) in STATIC_FILES.items() if not Path(path).is_file()]
    return {
        "available": not missing,
        "missing": missing,
        "dir": str(KETCHER_DIR),
        "ketcher_version": KETCHER_VERSION,
    }


def render_conversion_text(result: dict[str, Any]) -> str:
    """CLI 可读输出（convert 结果）。"""
    drawn = result["drawn"]
    kind_label = "非天然残基（residue）" if result["kind"] == "residue" else "修饰残基（modification）"
    lines = [
        f"ProForma 片段：{result['token']}",
        f"模式          ：{kind_label}",
        f"所绘分子      ：{drawn['formula']}；单同位素 {drawn['monoisotopic_mass']:.6f} Da；"
        f"平均 {drawn['average_mass']:.4f} Da；手性中心 {drawn['chiral_centers']}"
        f"（已指定 {drawn['defined_stereo_centers']}）",
    ]
    if result["kind"] == "residue":
        lines.append(
            f"残基式        ：{result['residue_formula']}；残基单同位素质量 {result['residue_monoisotopic_mass']:.6f} Da（= 所绘 − H2O）"
        )
    else:
        base = result["base"]
        three, cn = AA_NAMES_CN[base]
        lines.append(f"碱基          ：{base}（{three}，{cn}）")
        lines.append(
            f"差值式        ：{result['delta_formula']}；差值单同位素质量 {result['delta_monoisotopic_mass']:+.6f} Da"
        )
    check = result["check"]
    lines.append(
        f"解析校验      ：{check['display']} → 单同位素 {check['mono_mass']:.6f} Da；平均 {check['avg_mass']:.4f} Da；式 {check['hill_formula']}"
    )
    for note in result.get("notes", []):
        lines.append(f"提示          ：{note}")
    for warning in result.get("warnings", []):
        lines.append(f"警告          ：{warning}")
    return "\n".join(lines)


def render_check_text(result: dict[str, Any]) -> str:
    """CLI 可读输出（check 结果）。"""
    lines = [
        f"显示序列：{result['display']}",
        f"残基数  ：{result['length']}",
        f"单同位素：{result['mono_mass']:.6f} Da",
        f"平均质量：{result['avg_mass']:.4f} Da",
        f"分子式  ：{result['formula']}",
    ]
    for res in result["residues"]:
        mods = "；修饰：" + "、".join(res["mods"]) if res["mods"] else ""
        lines.append(f"  {res['pos']:>3}. {res['aa'] or '?'}{mods}")
    return "\n".join(lines)
