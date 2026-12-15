"""DBAASP 溶血/细胞毒性实验记录查询接入性质模块。"""

from __future__ import annotations

import csv
from pathlib import Path

import pytest

from pepsynth.cli import main
from pepsynth.hemolysis_db import DEFAULT_HEMOLYTIC_CSV, load_table
from pepsynth.models import AnalysisContext
from pepsynth.pipeline import analyze

HEM_HEADER = [
    "Peptide ID", "Peptide Sequence", "Target Cell", "Activity Measure for Lysis",
    "Peptide Concentration", "Unit", "Note", "Reference",
]
PEP_HEADER = [
    "ID", "COMPLEXITY", "NAME", "N TERMINUS", "SEQUENCE", "C TERMINUS",
    "SYNTHESIS TYPE", "TARGET GROUP", "TARGET OBJECT",
]

KLLK_HEM = [
    ["1", "KLLK", "Human erythrocytes", "50% Hemolysis", "100", "µM", "", "1"],
    ["1", "KLLK", "Human erythrocytes", "0% Hemolysis", "10", "µM", "", "1"],
    ["1", "KLLK", "Human keratinocytes HaCat", "50% Cytotoxicity", "50", "µM", "", "1"],
    ["2", "KLLK", "Mouse erythrocytes", "-", "NA", "", "Not active up to 100 µM", "2"],
    ["3", "KLlK", "Human erythrocytes", "50% Hemolysis", "10", "µM", "", "2"],
    ["4", "K(L)LK", "Human erythrocytes", "50% Hemolysis", "10", "µM", "", "2"],
    ["5", "", "Human erythrocytes", "-", "NA", "", "Not active up to 100 µM", "2"],
    ["6", "K", "Human erythrocytes", "50% Hemolysis", "100", "µM", "", "3"],
]
KLLK_PEP = [
    ["1", "Monomer", "Test peptide A", "", "KLLK", "AMD", "Synthetic", "Gram+", "Lipid Bilayer"],
    ["2", "Monomer", "Test peptide B", "ACT", "KLLK", "", "Synthetic", "Gram+", "Lipid Bilayer"],
    ["6", "Multimer", "Lipid-K dimer", "", "K    K", "C10H21-NH2    C10H21-NH2",
     "Synthetic", "Gram+", "Lipid Bilayer"],
]


def _write_csv(path: Path, header: list[str], rows: list[list[str]]) -> None:
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def _setup(tmp_path: Path, monkeypatch, hem_rows, pep_rows) -> None:
    hem = tmp_path / "dbaasp_hemolytic_cytotoxic.csv"
    _write_csv(hem, HEM_HEADER, hem_rows)
    monkeypatch.setenv("PEPSYNTH_DBAASP_HEMOLYTIC_CSV", str(hem))
    if pep_rows is None:
        monkeypatch.delenv("PEPSYNTH_DBAASP_PEPTIDES_CSV", raising=False)
    else:
        pep = tmp_path / "dbaasp_peptides.csv"
        _write_csv(pep, PEP_HEADER, pep_rows)
        monkeypatch.setenv("PEPSYNTH_DBAASP_PEPTIDES_CSV", str(pep))


def _item(report):
    return next(i for i in report.properties.items if i.key == "hemolysis_dbaasp")


def test_dbaasp_hit_transcribes_experimental_records(tmp_path: Path, monkeypatch) -> None:
    _setup(tmp_path, monkeypatch, KLLK_HEM, KLLK_PEP)
    report = analyze("KLLK", AnalysisContext())
    item = _item(report)
    assert item.label == "溶血性（DBAASP 实验记录）"
    assert item.status == "外部数据库"
    assert "DBAASP 实验记录 4 条" in item.value
    assert "红细胞 3 条、其他细胞 1 条" in item.value
    assert "Peptide ID 1、2" in item.value
    assert "Human erythrocytes：50% Hemolysis @ 100 µM（ID 1；Test peptide A；N端游离，C端酰胺化 AMD）" in item.value
    assert "Mouse erythrocytes：Not active up to 100 µM（ID 2；Test peptide B；N端乙酰化 ACT，C端游离）" in item.value
    assert "Human keratinocytes HaCat：50% Cytotoxicity @ 50 µM" in item.value
    assert "示例列 3/4 条" in item.note
    assert "仅 DBAASP 单源" in item.note
    assert not any("溶血性" in gap for gap in report.properties.gaps)
    ev = item.evidence[0]
    assert ev.type.value == "database"
    assert ev.confidence == "medium"
    assert "Peptide ID：1、2；命中 4 条" in ev.note


def test_noncanonical_and_multimer_entries_are_not_matched(tmp_path: Path, monkeypatch) -> None:
    _setup(tmp_path, monkeypatch, KLLK_HEM, KLLK_PEP)
    table = load_table()
    assert table.skipped_noncanonical == 3
    assert table.skipped_nonmonomer == 1
    assert table.lookup("KLlK") == []
    assert table.lookup("K") == []
    report = analyze("KKK", AnalysisContext())
    assert _item(report).status == "无记录"


def test_sequence_without_dbaasp_record_stays_unknown(tmp_path: Path, monkeypatch) -> None:
    _setup(tmp_path, monkeypatch, KLLK_HEM, KLLK_PEP)
    report = analyze("DEVD", AnalysisContext())
    item = _item(report)
    assert item.status == "无记录"
    assert "未知—待验证" in item.value
    assert "无该序列记录" in item.value
    assert item.evidence[0].type.value == "database"
    assert any("溶血性（DBAASP 实验记录）" in gap for gap in report.properties.gaps)


def test_modified_or_non_natural_input_is_not_matched(tmp_path: Path, monkeypatch) -> None:
    _setup(tmp_path, monkeypatch, KLLK_HEM, KLLK_PEP)
    for seq in ("[Acetyl]-KLLK", "K[Phospho]LLK", "X[Aib]LLK"):
        report = analyze(seq, AnalysisContext())
        item = _item(report)
        assert item.status == "不适用", seq
        assert "未知—待验证" in item.value
        assert item.evidence[0].type.value == "database"
        assert not any("溶血性" in gap for gap in report.properties.gaps)


def test_missing_dbaasp_table_is_unconnected(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("PEPSYNTH_DBAASP_HEMOLYTIC_CSV", str(tmp_path / "absent.csv"))
    monkeypatch.delenv("PEPSYNTH_DBAASP_PEPTIDES_CSV", raising=False)
    report = analyze("KLLK", AnalysisContext())
    item = _item(report)
    assert item.status == "未接入"
    assert "未知—待验证" in item.value
    assert "未找到" in item.value
    assert any("溶血性" in gap for gap in report.properties.gaps)


def test_cyclic_context_adds_identity_caveat(tmp_path: Path, monkeypatch) -> None:
    _setup(tmp_path, monkeypatch, KLLK_HEM, KLLK_PEP)
    report = analyze("KLLK", AnalysisContext(cyclization="head-to-tail"))
    item = _item(report)
    assert item.status == "外部数据库"
    assert "输入已指定环化（head-to-tail）" in item.applicability
    assert "未必为同一分子" in item.applicability


def test_dbaasp_records_coexist_with_external_hemolysis_model(tmp_path: Path, monkeypatch) -> None:
    _setup(tmp_path, monkeypatch, KLLK_HEM, KLLK_PEP)
    payload = {
        "model": "PeptiVerse (Nat Commun 2026)",
        "predictions": {"hemolysis": {"value": 0.05, "unit": "probability"}},
    }
    report = analyze("KLLK", AnalysisContext(), predictions=payload)
    by_key = {i.key: i for i in report.properties.items}
    assert by_key["hemolysis"].status == "外部模型"
    assert by_key["hemolysis"].label == "溶血性"
    assert by_key["hemolysis_dbaasp"].status == "外部数据库"
    assert by_key["hemolysis_dbaasp"].label == "溶血性（DBAASP 实验记录）"


def test_without_peptides_metadata_only_ids_are_shown(tmp_path: Path, monkeypatch) -> None:
    _setup(tmp_path, monkeypatch, [KLLK_HEM[0]], None)
    report = analyze("KLLK", AnalysisContext())
    item = _item(report)
    assert item.status == "外部数据库"
    assert "（ID 1）" in item.value
    assert "N端" not in item.value
    assert "未找到 dbaasp_peptides.csv" in item.note


def test_cli_stdout_shows_dbaasp_hemolysis_row(tmp_path: Path, monkeypatch, capsys) -> None:
    _setup(tmp_path, monkeypatch, KLLK_HEM, KLLK_PEP)
    assert main(["analyze", "KLLK", "--stdout"]) == 0
    out = capsys.readouterr().out
    assert "溶血性（DBAASP 实验记录）" in out
    assert "外部数据库" in out
    assert "50% Hemolysis" in out


@pytest.mark.skipif(not DEFAULT_HEMOLYTIC_CSV.is_file(), reason="本地无 DBAASP 溶血表快照")
def test_real_dbaasp_snapshot_bp100() -> None:
    table = load_table()
    recs = table.lookup("KKLFKKILKYL")
    assert recs, "DBAASP 溶血表应含 BP100（KKLFKKILKYL）记录"
    assert any(r.is_erythrocyte and "50% Hemolysis" in r.measure for r in recs)
    assert any(r.peptide_id == "197" and r.c_term == "AMD" for r in recs)
    assert table.lookup("KLlK") == []
