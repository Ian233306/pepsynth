"""砌块规划：结构识别、保护基映射、评分、CLI 与版本化。"""

from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("rdkit")

from pepsynth.blocks import BlockError, analyze_block, resolve_smiles, slugify_block  # noqa: E402
from pepsynth.cli import main  # noqa: E402
from pepsynth.models import Level  # noqa: E402
from pepsynth.rules.loader import load  # noqa: E402

ARGS = ["--out", "unused"]


def _features(raw: str) -> set[str]:
    return {f.key for f in analyze_block(raw).features}


def test_alias_resolution() -> None:
    smiles, alias = resolve_smiles("Aib")
    assert alias == "Aib"
    assert smiles == "CC(C)(N)C(=O)O"


def test_all_aliases_and_smarts_are_valid() -> None:
    from rdkit import Chem

    config = load("blocks")
    for alias, smiles in config["smiles_aliases"].items():
        assert Chem.MolFromSmiles(smiles) is not None, f"别名 {alias} 的 SMILES 无效"
    for entry in config["functional_groups"]:
        if entry.get("smarts"):
            assert Chem.MolFromSmarts(entry["smarts"]) is not None, f"{entry['key']} 的 SMARTS 无效"


def test_alias_free_acid_masses_match_residue_table() -> None:
    from rdkit import Chem
    from rdkit.Chem import Descriptors
    from pepsynth.residues import H2O_MONO, NON_NATURAL

    blocks = {k: v for k, v in load("blocks")["smiles_aliases"].items() if k != "β-Ala"}
    table = {a: e for a, e in NON_NATURAL.items() if e.category != "D-构型"}
    assert set(blocks) == set(table)
    for alias, smiles in blocks.items():
        mol = Chem.MolFromSmiles(smiles)
        assert Descriptors.ExactMolWt(mol) == pytest.approx(
            table[alias].expected_mass + H2O_MONO, abs=0.002
        ), alias


def test_aib_is_alpha_disubstituted_without_fg() -> None:
    report = analyze_block("Aib")
    assert report.formula == "C4H9NO2"
    assert report.backbone["alpha_amino_acid"] is True
    assert report.backbone["alpha_disubstituted"] is True
    assert report.backbone["n_methylated"] is False
    assert report.features == []
    assert report.route.status == "未接入"
    assert report.to_verify
    assert report.evidence


def test_ornithine_primary_amine_gets_boc() -> None:
    report = analyze_block("Orn")
    keys = {f.key for f in report.features}
    assert "primary_amine" in keys
    plan = next(p for p in report.protections if p.fg_key == "primary_amine")
    assert "Boc" in plan.recommended
    assert plan.alternatives


def test_n_methylated_and_steric_raise_score() -> None:
    plain = analyze_block("NCC(=O)O")  # 甘氨酸，无侧链
    nme = analyze_block("CNCC(=O)O")  # N-甲基甘氨酸（Sar）
    aib = analyze_block("CC(C)(N)C(=O)O")
    assert nme.backbone["n_methylated"] is True
    assert nme.score > plain.score
    assert aib.score > plain.score


def test_sidechain_functional_groups() -> None:
    assert "guanidine" in _features("NC(CCCNC(=N)N)C(=O)O")  # Arg
    assert "imidazole" in _features("NC(Cc1c[nH]cn1)C(=O)O")  # His
    assert "indole" in _features("NC(Cc1c[nH]c2ccccc12)C(=O)O")  # Trp
    assert "thiol" in _features("NC(CS)C(=O)O")  # Cys
    assert "hydroxyl" in _features("NC(CO)C(=O)O")  # Ser
    assert "phenol" in _features("NC(Cc1ccc(O)cc1)C(=O)O")  # Tyr
    assert "sidechain_carboxyl" in _features("NC(CC(=O)O)C(=O)O")  # Asp
    assert "azide" in _features("[N-]=[N+]=NCCCCC(N)C(=O)O")
    assert "alkyne" in _features("C#CCC(N)C(=O)O")


def test_imidazole_is_not_misread_as_indole() -> None:
    his = {f.key for f in analyze_block("NC(Cc1c[nH]cn1)C(=O)O").features}
    trp = {f.key for f in analyze_block("NC(Cc1c[nH]c2ccccc12)C(=O)O").features}
    assert "imidazole" in his and "indole" not in his
    assert "indole" in trp and "imidazole" not in trp


def test_beta_amino_acid_is_flagged() -> None:
    report = analyze_block("NCCC(=O)O")  # β-丙氨酸
    assert report.backbone["alpha_amino_acid"] is False
    keys = {f.key for f in report.factors}
    assert "non_alpha" in keys
    assert report.level in (Level.MEDIUM, Level.HIGH)


def test_invalid_smiles_raises() -> None:
    with pytest.raises(BlockError):
        analyze_block("C1CC(")


def test_cli_block_stdout(capsys) -> None:
    assert main(["block", "Aib", "--stdout"]) == 0
    out = capsys.readouterr().out
    assert "kind: building-block" in out
    assert "SPPS 兼容性评分" in out
    assert "未接入" in out


def test_cli_block_versions(tmp_path: Path, capsys) -> None:
    out_dir = tmp_path / "out"
    assert main(["block", "Aib", "--name", "aib", "--out", str(out_dir)]) == 0
    assert main(["block", "Aib", "--name", "aib", "--out", str(out_dir)]) == 0
    capsys.readouterr()

    import json

    index = json.loads((out_dir / "blocks" / "index.json").read_text(encoding="utf-8"))
    entry = next(iter(index.values()))
    assert entry["latest"] == 2
    assert [v["version"] for v in entry["versions"]] == [1, 2]
    assert (out_dir / "blocks" / next(iter(index)) / "v1.json").exists()
    assert entry["versions"][1]["supersedes"].endswith("v1.json")


def test_slug_is_stable() -> None:
    assert slugify_block("CC(C)(N)C(=O)O") == slugify_block("CC(C)(N)C(=O)O")
    assert slugify_block("CC(C)(N)C(=O)O", "aib").startswith("aib-")


def test_route_summary_handles_output_shapes() -> None:
    from pepsynth.blocks import _summarize_routes

    mol = {"type": "mol", "smiles": "CCO", "in_stock": False, "children": [{"type": "reaction", "children": [{"type": "mol", "in_stock": True}]}]}
    routes = [_summarize_routes([mol, mol])]
    assert "返回 2 条路线" in routes[0]
    assert "首条含 1 个反应步" in routes[0]
    as_dict = _summarize_routes({"CCO": [mol]})
    assert "返回 1 条路线" in as_dict
    empty = _summarize_routes([])
    assert "未返回路线" in empty
