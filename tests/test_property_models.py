"""PeptiVerse 适配器：配置缺失、适用域、成功合并、失败状态。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from pepsynth.cli import main
from pepsynth.models import AnalysisContext
from pepsynth.property_models import context_deviations, degraded_canonical_sequence, run_peptiverse

FAKE_OK = """
import argparse, json
ap = argparse.ArgumentParser()
ap.add_argument("--root", required=True)
ap.add_argument("--sequence", required=True)
ap.add_argument("--out", required=True)
a = ap.parse_args()
data = {
    "generated_at": "2026-12-13T00:00:00+08:00",
    "results": {
        "solubility": {"score": 0.81, "threshold": 0.377, "label": 1},
        "permeability_penetrance": {"score": 0.22, "threshold": 0.4301, "label": 0},
        "toxicity": {"score": 0.10, "threshold": 0.49, "label": 0},
        "hemolysis": {"score": 0.05, "threshold": 0.2801, "label": 0},
        "halflife": {"score": 2.3},
    },
}
open(a.out, "w", encoding="utf-8").write(json.dumps(data))
"""

FAKE_RECORD = FAKE_OK + """
import os
open(os.environ["PEPSYNTH_TEST_SEEN"], "w", encoding="utf-8").write(a.sequence)
"""

FAKE_FAIL = """
import sys
print("boom", file=sys.stderr)
raise SystemExit(3)
"""

FAKE_FATAL = """
import argparse, json
ap = argparse.ArgumentParser()
ap.add_argument("--root", required=True)
ap.add_argument("--sequence", required=True)
ap.add_argument("--out", required=True)
a = ap.parse_args()
open(a.out, "w", encoding="utf-8").write(json.dumps({"fatal": "模型加载失败：测试"}))
"""


def _configure(monkeypatch, tmp_path: Path, wrapper_src: str) -> Path:
    wrapper = tmp_path / "wrapper.py"
    wrapper.write_text(wrapper_src, encoding="utf-8")
    monkeypatch.setenv("PEPSYNTH_PEPTIVERSE_PYTHON", sys.executable)
    monkeypatch.setenv("PEPSYNTH_PEPTIVERSE_ROOT", str(tmp_path))
    monkeypatch.setenv("PEPSYNTH_PEPTIVERSE_WRAPPER", str(wrapper))
    return wrapper


def test_unconfigured_reports_not_connected() -> None:
    predictions, status = run_peptiverse("ACDEFGHIK")
    assert predictions is None
    assert status.startswith("未接入")


def test_non_canonical_sequence_is_not_sent(monkeypatch, tmp_path: Path) -> None:
    _configure(monkeypatch, tmp_path, FAKE_OK)
    predictions, status = run_peptiverse("[Acetyl]-DEVD-[Amidated]")
    assert predictions is None
    assert status.startswith("不适用")
    assert not (tmp_path / "ran").exists()


def test_successful_run_maps_predictions(monkeypatch, tmp_path: Path) -> None:
    _configure(monkeypatch, tmp_path, FAKE_OK)
    out = tmp_path / "raw" / "result.json"
    predictions, status = run_peptiverse("ACDEFGHIK", out)
    assert predictions is not None
    assert status.startswith("已运行")
    assert out.is_file()
    raw = json.loads(out.read_text(encoding="utf-8"))
    assert raw["results"]["solubility"]["score"] == 0.81
    data = predictions["predictions"]
    assert data["solubility"]["value"] == "0.810"
    assert "可溶" in data["solubility"]["note"]
    assert data["permeability"]["value"] == "0.220"
    assert data["toxicity"]["value"] == "0.100"
    assert data["half_life"]["unit"] == "h"
    assert "PeptiVerse" in predictions["model"]


def test_nonzero_exit_reports_failure(monkeypatch, tmp_path: Path) -> None:
    _configure(monkeypatch, tmp_path, FAKE_FAIL)
    predictions, status = run_peptiverse("ACDEFGHIK")
    assert predictions is None
    assert "运行失败" in status
    assert "退出码 3" in status


def test_fatal_output_reports_failure(monkeypatch, tmp_path: Path) -> None:
    _configure(monkeypatch, tmp_path, FAKE_FATAL)
    predictions, status = run_peptiverse("ACDEFGHIK")
    assert predictions is None
    assert "运行失败" in status
    assert "模型加载失败" in status


def test_cli_rejects_both_sources(tmp_path: Path, capsys) -> None:
    path = tmp_path / "preds.json"
    path.write_text('{"predictions": {"toxicity": {"value": 0.1}}}', encoding="utf-8")
    code = main(["analyze", "DEVD", "--stdout", "--predictions", str(path), "--peptiverse"])
    assert code == 2
    assert "不能同时使用" in capsys.readouterr().err


def test_cli_peptiverse_merges_into_report(monkeypatch, tmp_path: Path, capsys) -> None:
    _configure(monkeypatch, tmp_path, FAKE_OK)
    assert main(["analyze", "ACDEFGHIK", "--stdout", "--peptiverse"]) == 0
    out = capsys.readouterr().out
    assert "外部模型：已运行" in out
    assert "PeptiVerse" in out
    assert "0.810" in out


def test_degraded_mapping_strips_mods_and_maps_aliases() -> None:
    approx, notes = degraded_canonical_sequence("[Acetyl]-AX[Aib]C-[Amidated]")
    assert approx == "AAC"
    assert any("Aib" in note for note in notes)
    assert any("N 端" in note for note in notes)
    assert any("C 端" in note for note in notes)


def test_degraded_mapping_treats_d_isomer_as_l() -> None:
    approx, notes = degraded_canonical_sequence("X[D-A]G")
    assert approx == "AG"
    assert any("D-构型" in note for note in notes)


def test_degraded_mapping_refuses_formula_only_x() -> None:
    approx, reasons = degraded_canonical_sequence("X[Formula:C4H7NO]")
    assert approx is None
    assert any("无法映射母核" in reason for reason in reasons)


def test_non_canonical_without_flag_points_to_fallback(monkeypatch, tmp_path: Path) -> None:
    _configure(monkeypatch, tmp_path, FAKE_OK)
    predictions, status = run_peptiverse("[Acetyl]-DEVD-[Amidated]")
    assert predictions is None
    assert status.startswith("不适用")
    assert "--peptiverse-fallback" in status


def test_degraded_run_marks_every_output(monkeypatch, tmp_path: Path) -> None:
    seen = tmp_path / "seen.txt"
    monkeypatch.setenv("PEPSYNTH_TEST_SEEN", str(seen))
    _configure(monkeypatch, tmp_path, FAKE_RECORD)
    predictions, status = run_peptiverse(
        "[Acetyl]-AX[Aib]C-[Amidated]", allow_degraded=True
    )
    assert predictions is not None
    assert seen.read_text(encoding="utf-8") == "AAC"
    assert predictions["degraded"] is True
    assert predictions["degraded_sequence"] == "AAC"
    assert predictions["degradation_notes"]
    assert "降级参考" in predictions["model"]
    for item in predictions["predictions"].values():
        assert "降级参考" in item["note"]
        assert "降级参考" in item["applicability"]
    assert "降级参考" in status
    assert "AAC" in status


def test_degraded_refusal_reports_reason(monkeypatch, tmp_path: Path) -> None:
    _configure(monkeypatch, tmp_path, FAKE_OK)
    predictions, status = run_peptiverse("X[Formula:C4H7NO]", allow_degraded=True)
    assert predictions is None
    assert status.startswith("不适用")
    assert "无法降级近似" in status


def test_cli_rejects_fallback_without_peptiverse(capsys) -> None:
    code = main(["analyze", "DEVD", "--stdout", "--peptiverse-fallback"])
    assert code == 2
    assert "需与 --peptiverse 同用" in capsys.readouterr().err


def test_cli_degraded_fallback_marks_report(monkeypatch, tmp_path: Path, capsys) -> None:
    _configure(monkeypatch, tmp_path, FAKE_OK)
    code = main([
        "analyze", "[Acetyl]-AX[Aib]C-[Amidated]", "--stdout",
        "--peptiverse", "--peptiverse-fallback",
    ])
    assert code == 0
    assert "降级参考" in capsys.readouterr().out


def test_default_context_is_inside_domain() -> None:
    assert context_deviations(None) == []
    assert context_deviations(AnalysisContext()) == []


def test_context_deviations_list_structure_fields() -> None:
    assert context_deviations(AnalysisContext(cyclization="head-to-tail")) == ["cyclization=head-to-tail"]
    assert context_deviations(AnalysisContext(protected="fmoc-tbu")) == ["protected=fmoc-tbu"]
    assert context_deviations(AnalysisContext(salts=["tfa:2"])) == ["salts=tfa:2"]
    assert context_deviations(AnalysisContext(metals=["Lu@DOTA"])) == ["metals=Lu@DOTA"]
    assert context_deviations(AnalysisContext(resin="wang")) == ["resin=wang"]
    assert context_deviations(AnalysisContext(axial_water=2)) == ["axial_water=2"]
    assert context_deviations(AnalysisContext(protections=["K=Mtt"])) == ["protections=K=Mtt"]


@pytest.mark.parametrize(
    "kwargs,needle",
    [
        ({"cyclization": "head-to-tail"}, "cyclization=head-to-tail"),
        ({"cyclization": "disulfide", "disulfides": ["1-3"]}, "cyclization=disulfide"),
        ({"protected": "fmoc-tbu"}, "protected=fmoc-tbu"),
        ({"salts": ["tfa:2"]}, "salts=tfa:2"),
        ({"metals": ["Lu@DOTA"], "labels": ["DOTA@N"]}, "metals=Lu@DOTA"),
        ({"counterions": ["cl:1"]}, "counterions=cl:1"),
        ({"protonations": ["K1"]}, "protonations=K1"),
        ({"resin": "wang"}, "resin=wang"),
        ({"axial_water": 1}, "axial_water=1"),
    ],
)
def test_context_outside_domain_is_not_sent(monkeypatch, tmp_path: Path, kwargs: dict, needle: str) -> None:
    seen = tmp_path / "seen.txt"
    monkeypatch.setenv("PEPSYNTH_TEST_SEEN", str(seen))
    _configure(monkeypatch, tmp_path, FAKE_RECORD)
    predictions, status = run_peptiverse("ACDEFGHIK", ctx=AnalysisContext(**kwargs))
    assert predictions is None
    assert status.startswith("不适用")
    assert needle in status
    assert "--peptiverse-fallback" in status
    assert not seen.exists()  # 模型没有被调用


def test_context_outside_domain_with_fallback_is_degraded(monkeypatch, tmp_path: Path) -> None:
    seen = tmp_path / "seen.txt"
    monkeypatch.setenv("PEPSYNTH_TEST_SEEN", str(seen))
    _configure(monkeypatch, tmp_path, FAKE_RECORD)
    predictions, status = run_peptiverse(
        "ACDEFGHIK",
        allow_degraded=True,
        ctx=AnalysisContext(cyclization="head-to-tail", salts=["tfa:2"]),
    )
    assert predictions is not None
    assert seen.read_text(encoding="utf-8") == "ACDEFGHIK"
    assert predictions["degraded"] is True
    assert predictions["degraded_sequence"] == "ACDEFGHIK"
    assert "结构上下文已忽略" in status
    assert "cyclization=head-to-tail" in status and "salts=tfa:2" in status
    assert "降级参考" in predictions["model"]
    for item in predictions["predictions"].values():
        assert "降级参考" in item["note"]
        assert "降级参考" in item["applicability"]


def test_cli_cyclized_peptide_is_not_sent_to_model(monkeypatch, tmp_path: Path, capsys) -> None:
    _configure(monkeypatch, tmp_path, FAKE_OK)
    assert main(["analyze", "ACDEFGHIK", "--stdout", "--peptiverse", "--cyclization", "head-to-tail"]) == 0
    captured = capsys.readouterr()
    assert "外部模型：不适用" in captured.err
    assert "cyclization=head-to-tail" in captured.err
    assert "外部模型：已运行" not in captured.out


def test_cli_protected_and_salted_peptides_are_not_sent_to_model(monkeypatch, tmp_path: Path, capsys) -> None:
    _configure(monkeypatch, tmp_path, FAKE_OK)
    for extra, needle in (
        (["--protected", "fmoc-tbu"], "protected=fmoc-tbu"),
        (["--salt", "tfa:2"], "salts=tfa:2"),
    ):
        assert main(["analyze", "ACDEFGHIK", "--stdout", "--peptiverse", *extra]) == 0
        captured = capsys.readouterr()
        assert "外部模型：不适用" in captured.err, extra
        assert needle in captured.err
        assert "外部模型：已运行" not in captured.out


def test_cli_context_fallback_marks_report(monkeypatch, tmp_path: Path, capsys) -> None:
    _configure(monkeypatch, tmp_path, FAKE_OK)
    code = main([
        "analyze", "ACDEFGHIK", "--stdout",
        "--peptiverse", "--peptiverse-fallback", "--cyclization", "head-to-tail",
    ])
    assert code == 0
    captured = capsys.readouterr()
    assert "降级参考" in captured.out + captured.err
    assert "结构上下文已忽略" in captured.out + captured.err


def test_basic_xgb_downgrade_is_disclosed(monkeypatch, tmp_path: Path) -> None:
    _configure(monkeypatch, tmp_path, FAKE_OK)
    predictions, _ = run_peptiverse("ACDEFGHIK")
    assert predictions is not None
    data = predictions["predictions"]
    for key, threshold in (("hemolysis", "0.2801"), ("permeability", "0.4301")):
        for field in ("note", "applicability"):
            text = data[key][field]
            assert "cuML SVM" in text and "Windows 不可用" in text
            assert "basic XGB" in text and threshold in text
    assert "basic XGB 降级" in predictions["model"]
    assert "basic XGB" not in data["solubility"]["note"]
    assert "basic XGB" not in data["toxicity"]["applicability"]

