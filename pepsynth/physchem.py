"""理化参数计算。

刻意**不直接使用** peptacular 的 ``prop.*`` 属性：实测发现
``missing_aa_handling='error'`` 遇到非天然残基 X 并不会报错，而是静默用
标度平均值填充（见 tests/test_physchem.py）。这违反「不得猜测」原则，
因此这里只取 peptacular 的标度字典，运算全部自己做，X 一律排除并显式标注。
"""

from __future__ import annotations

from peptacular.property import data as _pdata

from .models import Residue, SequenceProfile
from .parsing import ParsedSequence, alias_entries, composition_masses
from .residues import CTERM_BLOCKING, MOD_CHARGE_EFFECT, NTERM_BLOCKING, lookup_alias

# --- pKa 标度（来自 peptacular.property.data，键转为单字母） ---

PKA_NTERM: dict[str, float] = {str(getattr(k, "value", k)): float(v) for k, v in _pdata.pk_nterminal.items()}
PKA_CTERM: dict[str, float] = {str(getattr(k, "value", k)): float(v) for k, v in _pdata.pk_cterminal.items()}
PKA_SIDE: dict[str, float] = {str(getattr(k, "value", k)): float(v) for k, v in _pdata.pk_sidechain.items()}

ACIDIC = frozenset("DECY")
BASIC = frozenset("KRH")

# --- 性质标度（同样只取字典） ---

KD = {str(getattr(k, "value", k)): float(v) for k, v in _pdata.hphob_kyte_doolittle.items()}
CF_BETA = {str(getattr(k, "value", k)): float(v) for k, v in _pdata.chou_fasman_beta_sheet.items()}
CF_ALPHA = {str(getattr(k, "value", k)): float(v) for k, v in _pdata.chou_fasman_alpha_helix.items()}
BETA_STRAND = {str(getattr(k, "value", k)): float(v) for k, v in _pdata.beta_strand_total.items()}

HYDROPHOBIC_RESIDUES = "AILMFWV"

CYCLIZATION_NOTES = {
    "head-to-tail": (
        "分子量与净电荷按线性前体计算；头尾环化脱去一分子水，"
        "成环后分子量减少 18.0106 Da，且 N/C 端不再带电。"
    ),
    "sidechain": (
        "分子量与净电荷按线性前体计算；侧链环化涉及哪些残基由用户提供，"
        "工具不推断，成环后的质量与电荷变化需人工确认。"
    ),
    "disulfide": (
        "分子量按还原态（游离巯基）计算；每形成一个二硫键分子量减少 2.0157 Da，"
        "工具不推断二硫键数量与配对方式。"
    ),
}


def scale_letter(residue: Residue) -> str:
    """返回可用于标度与 pKa 计算的天然残基字母；无法确定时返回空串。

    只有 D-构型非天然残基可以代入：其侧链与对应 L-构型完全相同，
    Kyte-Doolittle、Chou-Fasman 等侧链标度与侧链 pKa 对 D/L 不敏感。
    其余非天然残基（Aib、Sar、Orn 等）侧链不同，一律返回空串并显式排除。
    """
    if residue.aa != "X":
        return residue.aa
    if residue.alias:
        entry = lookup_alias(residue.alias)
        if entry is not None and entry.category == "D-构型":
            return entry.base_aa
    return ""


def _scale_mean(letters: list[str], scale: dict[str, float]) -> tuple[float | None, int]:
    values = [scale[a] for a in letters if a in scale]
    if not values:
        return None, len(letters)
    return sum(values) / len(values), len(letters) - len(values)


def _scale_windows(letters: list[str], scale: dict[str, float], window: int) -> list[float | None]:
    """滑窗均值；窗口内含标度未定义的残基时返回 None，不做填充。"""
    if len(letters) < window:
        return []
    out: list[float | None] = []
    for i in range(len(letters) - window + 1):
        chunk = letters[i : i + window]
        if any(a not in scale for a in chunk):
            out.append(None)
            continue
        out.append(sum(scale[a] for a in chunk) / window)
    return out


def terminus_forms(parsed: ParsedSequence) -> tuple[str, str]:
    """返回 (n_term_form, c_term_form)。

    修饰不在词表内时一律返回 unknown，由调用方标注为待验证，不猜测。
    """
    if not parsed.nterm_mods:
        n_form = "free"
    else:
        forms = {NTERM_BLOCKING.get(m) for m in parsed.nterm_mods}
        n_form = "blocked" if forms == {"blocked"} else "unknown"

    if not parsed.cterm_mods:
        c_form = "acid"
    else:
        forms = {CTERM_BLOCKING.get(m) for m in parsed.cterm_mods}
        c_form = forms.pop() if len(forms) == 1 and None not in forms else "unknown"
    return n_form, c_form


def net_charge(
    residues: list[Residue], n_term_form: str, c_term_form: str, ph: float
) -> tuple[float, list[str]]:
    """pH 依赖的净电荷。返回 (电荷值, 未计入项清单)。"""
    total = 0.0
    not_counted: list[str] = []
    letters = [scale_letter(r) for r in residues]

    if n_term_form == "free":
        pka = PKA_NTERM.get(letters[0])
        if pka is None:
            not_counted.append(f"N 端残基 {residues[0].label} 的 pKa 未定义")
        else:
            total += 1.0 / (1.0 + 10 ** (ph - pka))
    elif n_term_form == "unknown":
        not_counted.append("N 端修饰不在词表内，无法判定 N 端是否带电")

    if c_term_form == "acid":
        pka = PKA_CTERM.get(letters[-1])
        if pka is None:
            not_counted.append(f"C 端残基 {residues[-1].label} 的 pKa 未定义")
        else:
            total -= 1.0 / (1.0 + 10 ** (pka - ph))
    elif c_term_form == "unknown":
        not_counted.append("C 端修饰不在词表内，无法判定 C 端是否带电")

    for r, letter in zip(residues, letters):
        if not letter:
            not_counted.append(f"位置 {r.pos} 非天然残基 {r.alias or 'X'} 的侧链电荷未定义")
            continue
        removed = False
        for m in r.mods:
            effect = MOD_CHARGE_EFFECT.get(m)
            if effect == "remove":
                removed = True
            elif effect is None:
                not_counted.append(f"位置 {r.pos} 修饰 [{m}] 对电荷的影响未判定")
        if removed:
            continue
        if letter in ACIDIC:
            total -= 1.0 / (1.0 + 10 ** (PKA_SIDE[letter] - ph))
        elif letter in BASIC:
            total += 1.0 / (1.0 + 10 ** (ph - PKA_SIDE[letter]))

    return (0.0 if abs(total) < 1e-9 else total), not_counted


def isoelectric_point(residues: list[Residue], n_term_form: str, c_term_form: str) -> float | None:
    """等电点。全 pH 范围内电荷不变号时返回 None（序列缺少可电离的碱性基团）。"""
    charge_low, _ = net_charge(residues, n_term_form, c_term_form, 0.0)
    charge_high, _ = net_charge(residues, n_term_form, c_term_form, 14.0)
    if charge_low <= 0 or charge_high >= 0:
        return None
    lo, hi = 0.0, 14.0
    for _ in range(60):
        mid = (lo + hi) / 2
        charge, _ = net_charge(residues, n_term_form, c_term_form, mid)
        if charge > 0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def build_profile(
    parsed: ParsedSequence,
    ph: float = 7.0,
    window: int = 5,
    cyclization: str = "none",
) -> SequenceProfile:
    residues = parsed.residues
    letters = [scale_letter(r) for r in residues]
    n_form, c_form = terminus_forms(parsed)

    mono, avg, formula = composition_masses(parsed.annotation)

    charge, not_counted = net_charge(residues, n_form, c_form, ph)

    gravy, excluded = _scale_mean(letters, KD)
    beta_sheet, _ = _scale_mean(letters, CF_BETA)
    alpha_helix, _ = _scale_mean(letters, CF_ALPHA)
    beta_strand, _ = _scale_mean(letters, BETA_STRAND)

    known = [a for a in letters if a in KD]
    hydro_fraction = (
        sum(1 for a in known if a in HYDROPHOBIC_RESIDUES) / len(known) if known else None
    )

    notes: list[str] = list(parsed.notes)
    for r, letter in zip(residues, letters):
        if r.aa == "X" and letter:
            notes.append(
                f"位置 {r.pos} 的 {r.alias} 为 D-构型，侧链与 {letter} 完全相同，"
                f"电荷与标度按 {letter} 计算"
            )

    unknowns: list[str] = list(parsed.unsupported)
    if excluded:
        unknowns.append(
            f"疏水性与二级结构指标按 {len(known)} 个残基计算，已排除 {excluded} 个侧链未知的非天然残基"
        )
    if parsed.static_mods:
        unknowns.append(f"静态修饰 {parsed.static_mods} 已计入质量，但未做位点级风险分析")
    if cyclization in CYCLIZATION_NOTES:
        notes.append(CYCLIZATION_NOTES[cyclization])

    instability = None
    if "" not in letters and not parsed.unsupported:
        try:
            instability = float(parsed.annotation.prop.instability_index)
        except Exception:  # noqa: BLE001 - 指标缺失时如实留空
            instability = None

    basis_parts = [f"pH {ph:.1f}"]
    basis_parts.append({"free": "N 端游离", "blocked": "N 端已封闭", "unknown": "N 端未判定"}[n_form])
    basis_parts.append({"acid": "C 端游离酸", "amide": "C 端酰胺", "ester": "C 端酯", "unknown": "C 端未判定"}[c_form])
    if not_counted:
        basis_parts.append(f"未计入 {len(not_counted)} 项")

    profile = SequenceProfile(
        input_raw=parsed.raw,
        proforma=parsed.display,
        stripped_sequence=parsed.stripped,
        residues=residues,
        nterm_mods=parsed.nterm_mods,
        cterm_mods=parsed.cterm_mods,
        length=len(residues),
        mw_monoisotopic=mono,
        mw_average=avg,
        formula=formula,
        net_charge=charge,
        charge_ph=ph,
        charge_basis="；".join(basis_parts),
        charge_not_counted=not_counted,
        n_term_form=n_form,
        c_term_form=c_form,
        gravy=gravy,
        hydrophobic_fraction=hydro_fraction,
        hydrophobic_windows=_scale_windows(letters, KD, window),
        window_size=window,
        beta_sheet_score=beta_sheet,
        beta_strand_score=beta_strand,
        alpha_helix_score=alpha_helix,
        instability_index=instability,
        pI=isoelectric_point(residues, n_form, c_form),
        non_natural=[r.pos for r in residues if r.is_non_natural],
        unsupported=list(parsed.unsupported),
        unknowns=unknowns,
        notes=notes,
    )

    for pos, entry in alias_entries(residues):
        profile.notes.append(f"位置 {pos}：{entry.alias}（{entry.category}）——{entry.spps_notes}")
    if profile.pI is None:
        profile.unknowns.append("序列在 pH 0–14 范围内电荷不变号，等电点未定义")
    return profile
