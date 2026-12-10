"""理化参数：自算而非依赖 peptacular 的 prop.*，非天然残基一律显式排除。"""

from __future__ import annotations

import pytest
from peptacular.property.prop import calc_property

from pepsynth.parsing import ParseError, parse_sequence
from pepsynth.physchem import KD, build_profile, net_charge


def _profile(raw: str, ph: float = 7.0):
    return build_profile(parse_sequence(raw), ph=ph)


def test_peptacular_silently_substitutes_missing_residues() -> None:
    """记录本工具不调用 prop.* 的原因。

    ``missing_aa_handling='error'`` 遇到 X 并不会报错，而是用标度均值填充，
    这会让含非天然残基的序列得到一个看起来正常、实则被猜测的数值。
    若 peptacular 修复了这一点，本用例会失败，需要重新评估是否改用 prop.*。
    """
    scale_mean = sum(KD.values()) / len(KD)
    value = calc_property("AXA", KD, missing_aa_handling="error")
    assert value == pytest.approx((KD["A"] * 2 + scale_mean) / 3, abs=1e-9)


def test_non_natural_residue_is_excluded_and_flagged() -> None:
    profile = _profile("X[Aib]G")
    assert profile.gravy == pytest.approx(KD["G"], abs=1e-9)
    assert any("已排除 1 个侧链未知的非天然残基" in u for u in profile.unknowns)
    assert profile.non_natural == [1]


def test_d_isomer_uses_the_identical_side_chain() -> None:
    l_form = _profile("RA")
    d_form = _profile("X[D-Arg]A")
    assert d_form.gravy == pytest.approx(l_form.gravy, abs=1e-9)
    assert d_form.net_charge == pytest.approx(l_form.net_charge, abs=1e-9)
    assert d_form.charge_not_counted == []
    assert any("D-构型" in n and "按 R 计算" in n for n in d_form.notes)
    assert d_form.non_natural == [1]


def test_d_isomer_of_glycine_does_not_exist() -> None:
    with pytest.raises(ParseError):
        _profile("X[D-Gly]A")


def test_cyclization_discloses_that_values_are_for_the_linear_precursor() -> None:
    linear = build_profile(parse_sequence("DEVD"), cyclization="head-to-tail")
    assert any("头尾环化" in n and "18.0106" in n for n in linear.notes)
    assert any("二硫键" in n for n in build_profile(parse_sequence("CYC"), cyclization="disulfide").notes)
    assert not any("环化" in n for n in build_profile(parse_sequence("DEVD")).notes)


def test_neutral_peptide_reports_exactly_zero_charge() -> None:
    assert _profile("[Acetyl]-G-[Amidated]").net_charge == 0.0


def test_hydrophobic_window_with_x_is_not_filled() -> None:
    profile = _profile("AIAX[Aib]AIA")
    assert any(v is None for v in profile.hydrophobic_windows)


def test_n_term_blocking_changes_net_charge() -> None:
    free = _profile("KDEVD")
    blocked = _profile("[Acetyl]-KDEVD")
    assert free.n_term_form == "free"
    assert blocked.n_term_form == "blocked"
    # 差值是 N 端氨基在 pH 7 的质子化分数，不是精确的 1
    assert 0.9 < free.net_charge - blocked.net_charge <= 1.0


def test_c_term_amidation_changes_net_charge() -> None:
    acid = _profile("KDEVD")
    amide = _profile("KDEVD-[Amidated]")
    assert acid.c_term_form == "acid"
    assert amide.c_term_form == "amide"
    assert amide.net_charge - acid.net_charge == pytest.approx(1.0, abs=1e-3)


def test_unknown_terminus_is_not_guessed() -> None:
    profile = _profile("KDEVD-[Biotin]")
    assert profile.c_term_form == "unknown"
    assert any("C 端" in item for item in profile.charge_not_counted)


def test_non_natural_side_chain_charge_is_not_counted() -> None:
    profile = _profile("X[Aib]K")
    assert any("侧链电荷未定义" in item for item in profile.charge_not_counted)


def test_pi_is_none_when_charge_never_changes_sign() -> None:
    profile = _profile("[Acetyl]-DEVD-[Amidated]")
    assert profile.pI is None
    assert any("等电点未定义" in u for u in profile.unknowns)


def test_molecular_weight_matches_composition() -> None:
    profile = _profile("DEVD")
    assert profile.mw_monoisotopic == pytest.approx(476.1755, abs=1e-3)
    assert profile.formula == "C18H28N4O11"


def test_net_charge_is_ph_dependent() -> None:
    residues = parse_sequence("KDEVD").residues
    low, _ = net_charge(residues, "free", "acid", 2.0)
    high, _ = net_charge(residues, "free", "acid", 12.0)
    assert low > high


def test_instability_index_available_for_natural_sequences() -> None:
    profile = _profile("DEVD")
    assert profile.instability_index is not None
