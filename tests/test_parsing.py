"""输入解析：US-1 的「不静默丢弃、不按天然残基猜测」要求。"""

from __future__ import annotations

import pytest

from pepsynth.parsing import ParseError, parse_sequence


def test_plain_sequence() -> None:
    parsed = parse_sequence("DEVD")
    assert parsed.stripped == "DEVD"
    assert parsed.display == "DEVD"
    assert [r.aa for r in parsed.residues] == list("DEVD")
    assert parsed.nterm_mods == []
    assert parsed.cterm_mods == []


def test_terminal_mods_are_recognised() -> None:
    parsed = parse_sequence("[Acetyl]-DEVD-[Amidated]")
    assert parsed.nterm_mods == ["Acetyl"]
    assert parsed.cterm_mods == ["Amidated"]
    assert parsed.display == "[Acetyl]-DEVD-[Amidated]"


def test_alias_is_expanded_and_kept_for_display() -> None:
    parsed = parse_sequence("X[Aib]G")
    assert parsed.stripped == "XG"
    assert parsed.residues[0].alias == "Aib"
    assert parsed.residues[0].aa == "X"
    assert parsed.display == "AibG"
    assert parsed.proforma == "X[Formula:C4H7NO]G"


def test_d_amino_acid_alias() -> None:
    parsed = parse_sequence("X[D-Ala]K")
    assert parsed.residues[0].alias == "D-Ala"
    assert parsed.display == "D-AlaK"


def test_residue_mod_is_kept() -> None:
    parsed = parse_sequence("M[Oxidation]G")
    assert parsed.residues[0].mods == ["Oxidation"]
    assert parsed.display == "M[Oxidation]G"


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "   ",
        ">sp|P12345|test\nDEVD",
        "Ac-DEVD-NH2",
        "X[Aib]-G-K",
        "BDE",
        "JDE",
        "ZDE",
        "XDE",
        "DEVD[",
    ],
)
def test_invalid_input_raises(raw: str) -> None:
    with pytest.raises(ParseError):
        parse_sequence(raw)


def test_error_reports_position_and_hint() -> None:
    with pytest.raises(ParseError) as exc:
        parse_sequence("Ac-DEVD-NH2")
    rendered = exc.value.render()
    assert "位置" in rendered
    assert "建议" in rendered


def test_x_without_structure_is_rejected_not_guessed() -> None:
    with pytest.raises(ParseError) as exc:
        parse_sequence("XDE")
    assert "X" in exc.value.render()


def test_alias_only_allowed_on_x() -> None:
    with pytest.raises(ParseError):
        parse_sequence("A[Aib]")


def test_lowercase_is_rejected() -> None:
    with pytest.raises(ParseError):
        parse_sequence("devd")


def test_charge_state_adds_note() -> None:
    parsed = parse_sequence("DEVD/2")
    assert any("电荷态" in n for n in parsed.notes)
