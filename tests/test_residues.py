"""残基词表自校验：化学式推出的质量必须与独立给出的已知质量一致。"""

from __future__ import annotations

import pytest
from peptacular import ProFormaAnnotation

from pepsynth.parsing import composition_masses
from pepsynth.residues import (
    CTERM_BLOCKING,
    H2O_MONO,
    KNOWN_RESIDUE_MASSES,
    MOD_CHARGE_EFFECT,
    NATURAL_RESIDUE_FORMULAS,
    NON_NATURAL,
    NTERM_BLOCKING,
    lookup_alias,
    normalize_alias,
)


def _residue_mass(formula: str) -> float:
    mono, _avg, _formula = composition_masses(ProFormaAnnotation.parse(f"X[Formula:{formula}]"))
    return mono - H2O_MONO


@pytest.mark.parametrize("aa", sorted(NATURAL_RESIDUE_FORMULAS))
def test_natural_formula_matches_known_mass(aa: str) -> None:
    assert _residue_mass(NATURAL_RESIDUE_FORMULAS[aa]) == pytest.approx(
        KNOWN_RESIDUE_MASSES[aa], abs=1e-4
    )


@pytest.mark.parametrize("alias", sorted(NON_NATURAL))
def test_non_natural_formula_matches_expected_mass(alias: str) -> None:
    entry = NON_NATURAL[alias]
    assert _residue_mass(entry.formula) == pytest.approx(entry.expected_mass, abs=1e-4)


def test_known_masses_cover_all_natural_residues() -> None:
    assert set(KNOWN_RESIDUE_MASSES) == set(NATURAL_RESIDUE_FORMULAS)


def test_d_alanine_registered_in_both_forms() -> None:
    assert lookup_alias("D-A") is not None
    assert lookup_alias("D-Ala") is not None
    assert lookup_alias("d-ala") is not None
    assert lookup_alias("DAla") is not None


def test_glycine_has_no_d_isomer() -> None:
    assert lookup_alias("D-G") is None
    assert lookup_alias("D-Gly") is None


def test_normalize_alias_handles_beta_and_separators() -> None:
    assert normalize_alias("β-Ala") == "betaala"
    assert normalize_alias("beta_Ala") == "betaala"
    assert lookup_alias("β-Ala") is not None


def _resolves(raw: str) -> bool:
    try:
        annot = ProFormaAnnotation.parse(raw)
        annot.comp()
    except Exception:  # noqa: BLE001 - 这里只关心名称能否解析
        return False
    return True


@pytest.mark.parametrize("name", sorted(NTERM_BLOCKING))
def test_nterm_blocking_names_are_resolvable(name: str) -> None:
    assert _resolves(f"[{name}]-DEVD")


@pytest.mark.parametrize("name", sorted(CTERM_BLOCKING))
def test_cterm_blocking_names_are_resolvable(name: str) -> None:
    assert _resolves(f"DEVD-[{name}]")


@pytest.mark.parametrize("name", sorted(MOD_CHARGE_EFFECT))
def test_residue_mod_names_are_resolvable(name: str) -> None:
    assert _resolves(f"D[{name}]EVD")
