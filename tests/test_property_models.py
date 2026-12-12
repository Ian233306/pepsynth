"""PeptiVerse 适配器：配置缺失、适用域、成功合并、失败状态。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from pepsynth.cli import main
from pepsynth.property_models import run_peptiverse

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
