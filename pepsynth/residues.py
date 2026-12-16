"""残基与修饰词表。

包含三部分：
1. 天然残基的残基式（氨基酸减 H2O）与精确质量，用于自校验；
2. 非天然残基别名表，输入写作 ``X[别名]``，工具展开为 ``X[Formula:...]``；
3. 末端修饰与侧链修饰对电荷的影响表。

**词表需要合成从业者复核。** 表中每一项都标了来源类型：天然残基式来自
通用氨基酸化学式；非天然残基式由游离氨基酸化学式减 H2O 推导，并已用已知
残基精确质量交叉校验（见 tests/test_residues.py）。
"""

from __future__ import annotations

from dataclasses import dataclass

H2O_MONO = 18.01056468403

# 天然残基式（氨基酸 - H2O）。用于自校验与 D-构型残基的式推导。
NATURAL_RESIDUE_FORMULAS: dict[str, str] = {
    "G": "C2H3NO",
    "A": "C3H5NO",
    "S": "C3H5NO2",
    "P": "C5H7NO",
    "V": "C5H9NO",
    "T": "C4H7NO2",
    "C": "C3H5NOS",
    "I": "C6H11NO",
    "L": "C6H11NO",
    "N": "C4H6N2O2",
    "D": "C4H5NO3",
    "Q": "C5H8N2O2",
    "K": "C6H12N2O",
    "E": "C5H7NO3",
    "M": "C5H9NOS",
    "H": "C6H7N3O",
    "F": "C9H9NO",
    "R": "C6H12N4O",
    "Y": "C9H9NO2",
    "W": "C11H10N2O",
}

# 已知残基单同位素质量（Da），用于校验 NATURAL_RESIDUE_FORMULAS 与非天然残基式。
KNOWN_RESIDUE_MASSES: dict[str, float] = {
    "G": 57.021464,
    "A": 71.037114,
    "S": 87.032028,
    "P": 97.052764,
    "V": 99.068414,
    "T": 101.047678,
    "C": 103.009185,
    "I": 113.084064,
    "L": 113.084064,
    "N": 114.042927,
    "D": 115.026943,
    "Q": 128.058578,
    "K": 128.094963,
    "E": 129.042593,
    "M": 131.040485,
    "H": 137.058912,
    "F": 147.068414,
    "R": 156.101111,
    "Y": 163.063329,
    "W": 186.079313,
}


@dataclass(frozen=True)
class NonNaturalResidue:
    alias: str
    formula: str
    expected_mass: float
    base_aa: str  # 性质计算时借用哪个天然残基的标度值（仅作参考，不当作等同）
    category: str
    spps_notes: str


# 非天然残基别名表。expected_mass 独立于 formula 给出，用于交叉校验。
_NON_NATURAL_RAW: list[tuple[str, str, float, str, str, str]] = [
    # alias, formula, expected_mass, base_aa, category, spps_notes
    ("Aib", "C4H7NO", 85.052764, "A", "α,α-二取代",
     "α,α-二取代导致偶联位阻大、偶联慢；消旋风险低但易出现缺失序列，建议双偶联或延长偶联。"),
    ("Abu", "C4H7NO", 85.052764, "A", "非天然疏水",
     "侧链位阻小于 Val，偶联通常正常；与 Aib 同分异构，LC-MS 无法区分，需用其他手段定位。"),
    ("Nva", "C5H9NO", 99.068414, "V", "非天然疏水",
     "与 Val 同分异构；偶联行为接近 Val，位阻中等。"),
    ("Nle", "C6H11NO", 113.084064, "L", "非天然疏水",
     "与 Leu/Ile 同分异构；常用于替代 Met 以规避氧化。"),
    ("Tle", "C6H11NO", 113.084064, "L", "非天然疏水",
     "叔丁基侧链位阻大，偶联慢，建议双偶联。"),
    ("Sar", "C3H5NO", 71.037114, "G", "N-甲基化",
     "N-甲基化降低偶联活性、易促进 DKP 形成；与 Aib 同分异构。"),
    ("beta-Ala", "C3H5NO", 71.037114, "G", "β-氨基酸",
     "无手性中心；作为柔性间隔臂，偶联正常。"),
    ("Orn", "C5H10N2O", 114.079313, "K", "侧链氨基",
     "侧链氨基需正交保护（常用 Boc 或 ivDde）；与 Lys 侧链保护策略不同，需单独规划。"),
    ("Dab", "C4H8N2O", 100.063663, "K", "侧链氨基",
     "侧链氨基需正交保护；链长介于 Dap 与 Orn 之间。"),
    ("Dap", "C3H6N2O", 86.048013, "K", "侧链氨基",
     "侧链氨基需正交保护；位阻较大，偶联偏慢。"),
    ("Cha", "C9H15NO", 153.115364, "L", "非天然疏水",
     "强疏水侧链，显著提高聚集与疏水窗口风险。"),
    ("Nal", "C13H11NO", 197.084064, "F", "非天然疏水",
     "萘基强疏水，聚集风险高；与 Trp 类似的氧化/副反应需评估。"),
    ("Bpa", "C16H13NO2", 251.094629, "F", "光交联",
     "二苯甲酮侧链强疏水；光交联剂，储存与操作需避光。"),
    ("Pip", "C6H9NO", 111.068414, "P", "环状仲胺",
     "仲胺，偶联慢且易形成 DKP；N 端或 C 端位置需特别评估。"),
    ("Tic", "C10H9NO", 159.068414, "P", "环状仲胺",
     "刚性仲胺，偶联慢；位阻与构象限制明显。"),
    ("Hyp", "C5H7NO2", 113.047678, "P", "羟基化",
     "侧链羟基通常不需保护；偶联行为接近 Pro。"),
    ("5-Ava", "C5H9NO", 99.068414, "V", "连接臂",
     "非氨基酸连接臂，用于标记物与肽之间；无手性中心。"),
    ("Ahx", "C6H11NO", 113.084064, "L", "连接臂",
     "非氨基酸连接臂，常用于脂肪酸/PROTAC 类偶联；无手性中心。"),
    ("S5", "C8H13NO", 139.099714, "A", "订书肽残基",
     "α-甲基-α-(4-戊烯基)甘氨酸（(S)-2-amino-2-methylhept-6-enoic acid），用于烃基订书肽 RCM 关环；"
     "α,α-二取代偶联位阻大，建议双偶联或延长偶联；末端烯烃需与配对残基明确指定（--staple i-j）。"),
    ("R8", "C11H19NO", 181.146664, "A", "订书肽残基",
     "α-甲基-α-(7-辛烯基)甘氨酸（(R)-2-amino-2-methyldec-9-enoic acid），用于烃基订书肽 RCM 关环；"
     "α,α-二取代偶联位阻大，建议双偶联或延长偶联；末端烯烃需与配对残基明确指定（--staple i-j）。"),
    ("3-I-Tyr", "C9H8INO2", 288.959976, "Y", "二芳基醚前体",
     "3-碘-L-酪氨酸，用于 Tyr 酚氧与芳基碘的 Ullmann 型二芳基醚偶联（--diaryl-ether i-j）；"
     "对光/热敏感，储存与操作需避光；未内置相应保护形式。"),
]


THREE_LETTER: dict[str, str] = {
    "A": "Ala", "R": "Arg", "N": "Asn", "D": "Asp", "C": "Cys",
    "Q": "Gln", "E": "Glu", "G": "Gly", "H": "His", "I": "Ile",
    "L": "Leu", "K": "Lys", "M": "Met", "F": "Phe", "P": "Pro",
    "S": "Ser", "T": "Thr", "W": "Trp", "Y": "Tyr", "V": "Val",
}


def _build_non_natural() -> dict[str, NonNaturalResidue]:
    table: dict[str, NonNaturalResidue] = {}
    for alias, formula, mass, base_aa, category, notes in _NON_NATURAL_RAW:
        table[alias] = NonNaturalResidue(alias, formula, mass, base_aa, category, notes)
    # D-构型：残基式与 L-构型相同，仅立体化学不同。同时登记单字母与三字母写法。
    for aa, formula in NATURAL_RESIDUE_FORMULAS.items():
        if aa == "G":
            continue  # 甘氨酸无手性中心
        notes = (
            "D-构型残基；消旋监测需用手性方法或间接法确认，"
            "常规 RP-HPLC 无法区分 D/L 异构体。"
        )
        for alias in (f"D-{aa}", f"D-{THREE_LETTER[aa]}"):
            table[alias] = NonNaturalResidue(
                alias=alias,
                formula=formula,
                expected_mass=KNOWN_RESIDUE_MASSES[aa],
                base_aa=aa,
                category="D-构型",
                spps_notes=notes,
            )
    return table


NON_NATURAL: dict[str, NonNaturalResidue] = _build_non_natural()


def normalize_alias(text: str) -> str:
    """把用户输入的别名规整成查表键。

    容忍大小写、连字符、空格与 β/beta 写法差异。
    """
    out = text.strip().replace("β", "beta").replace("Β", "beta")
    out = out.replace("-", "").replace("_", "").replace(" ", "")
    return out.lower()


_ALIAS_INDEX: dict[str, str] = {normalize_alias(a): a for a in NON_NATURAL}


def lookup_alias(text: str) -> NonNaturalResidue | None:
    canonical = _ALIAS_INDEX.get(normalize_alias(text))
    return NON_NATURAL[canonical] if canonical else None


# --------------------------------------------------------------------------
# 末端修饰与电荷
# --------------------------------------------------------------------------

# N 端修饰：是否封闭 N 端氨基（封闭则不再带 +1 电荷）
# 名称必须是 peptacular 能解析的受控词表名称（UNIMOD / PSI-MOD），
# tests/test_residues.py 会逐条校验；实验室常用但词表里没有的写法（如 5-FAM）
# 请改用 [Formula:...] 或 [+质量]。
NTERM_BLOCKING: dict[str, str] = {
    "Acetyl": "blocked",
    "Formyl": "blocked",
    "Carbamyl": "blocked",
    "trifluoro": "blocked",
    "Myristoyl": "blocked",
    "Palmitoyl": "blocked",
    "Benzoyl": "blocked",
    "Succinyl": "blocked",
    "Pyro-carbamidomethyl": "blocked",
    "Biotin": "blocked",
    "Fluorescein": "blocked",
    "NHS-fluorescein": "blocked",
    "Methyl": "blocked",
    "Dimethyl": "blocked",
    "Trimethyl": "blocked",
}

# C 端修饰：是否封闭 C 端羧基（封闭则不再带 -1 电荷）
# C 端甲酯/乙酯在 UNIMOD 中分别写作 [Methyl] 与 [Ethyl]。
CTERM_BLOCKING: dict[str, str] = {
    "Amidated": "amide",
    "Methyl": "ester",
    "Ethyl": "ester",
}

# 侧链修饰对电荷的影响：
#   preserve —— 不改变该残基的可电离基团
#   remove   —— 消除该残基侧链的可电离基团
# 未收录的一律按「未判定」处理，计入 charge_not_counted，绝不猜测。
MOD_CHARGE_EFFECT: dict[str, str] = {
    "Oxidation": "preserve",
    "Dioxidation": "preserve",
    "Trioxidation": "preserve",
    "Methyl": "preserve",
    "Dimethyl": "preserve",
    "Trimethyl": "preserve",
    "Carbamidomethyl": "remove",
    "Methylthio": "remove",
    "Acetyl": "remove",
    "Formyl": "remove",
    "trifluoro": "remove",
}
