"""性质预测层：本地启发式、未接入标注、外部模型合并。"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from pepsynth.cli import main
from pepsynth.models import AnalysisContext
from pepsynth.pipeline import analyze
from pepsynth.properties import load_predictions


def test_required_properties_are_present() -> None:
    report = analyze("DEVD", AnalysisContext())
    keys = [item.key for item in report.properties.items]
    for key in ("solubility", "stability", "toxicity", "permeability"):
        assert key in keys
    for item in report.properties.items:
        assert item.evidence, f"{item.key} 无来源"


def test_model_required_items_are_unconnected_not_guessed() -> None:
    report = analyze("DEVD", AnalysisContext())
    by_key = {item.key: item for item in report.properties.items}
    assert by_key["toxicity"].status == "未接入"
    assert by_key["permeability"].status == "未接入"
    assert "未知" in by_key["toxicity"].value
    assert report.properties.gaps
    assert any("毒性" in gap for gap in report.properties.gaps)


def test_hydrophobic_sequence_gets_low_solubility_hint() -> None:
    report = analyze("LLLLLLLLLL", AnalysisContext())
    item = next(i for i in report.properties.items if i.key == "solubility")
    assert "低溶解度倾向" in item.value


def test_charged_sequence_gets_favorable_solubility_hint() -> None:
    report = analyze("DDDDEEEEKKKK", AnalysisContext())
    item = next(i for i in report.properties.items if i.key == "solubility")
    assert "较好" in item.value


def test_external_predictions_override_gap(tmp_path: Path) -> None:
    payload = {
        "model": "PeptiVerse (Nat Commun 2026)",
        "generated_at": "2026-12-10",
        "predictions": {
            "toxicity": {"value": 0.12, "unit": "probability", "note": "低毒倾向"},
            "permeability": {"value": "低"},
            "hemolysis": {"value": 0.05, "unit": "probability"},
        },
    }
    path = tmp_path / "preds.json"
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    data = load_predictions(path)
    report = analyze("DEVD", AnalysisContext(), predictions=data)
    by_key = {item.key: item for item in report.properties.items}
    assert by_key["toxicity"].status == "外部模型"
    assert by_key["toxicity"].value.startswith("0.12")
    assert by_key["hemolysis"].status == "外部模型"
    assert report.properties.external_model.startswith("PeptiVerse")
    assert not any("毒性" in gap for gap in report.properties.gaps)
    assert any(ev.type.value == "model" for ev in by_key["toxicity"].evidence)


def test_invalid_predictions_are_rejected(tmp_path: Path) -> None:
    path = tmp_path / "bad.json"
    path.write_text('{"predictions": {"toxicity": 1}}', encoding="utf-8")
    with pytest.raises(ValueError):
        load_predictions(path)


def test_cli_predictions_flag(tmp_path: Path, capsys) -> None:
    payload = {
        "model": "PeptiVerse (Nat Commun 2026)",
        "predictions": {"permeability": {"value": "低"}},
    }
    path = tmp_path / "preds.json"
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    assert main(["analyze", "DEVD", "--stdout", "--predictions", str(path)]) == 0
    out = capsys.readouterr().out
    assert "性质预测（适用域）" in out
    assert "PeptiVerse" in out
