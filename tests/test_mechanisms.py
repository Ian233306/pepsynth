"""机理库：交叉关联闭合、机理可达性与人工标注入口。"""

from __future__ import annotations

from pathlib import Path

from pepsynth.cli import main
from pepsynth.models import AnalysisContext
from pepsynth.pipeline import analyze
from pepsynth.rules.loader import mechanisms, risk_rules, validate_cross_links
from pepsynth.store import MANUAL_FILENAME, load_manual


def test_cross_links_are_closed() -> None:
    validate_cross_links()


def test_every_library_mechanism_is_reachable() -> None:
    referenced = {key for rule in risk_rules() for key in rule.get("mechanism_keys", [])}
    assert referenced == set(mechanisms())


def test_ser_thr_triggers_acyl_migration() -> None:
    report = analyze("ST", AnalysisContext())
    by_key = {m.key: m for m in report.mechanisms}
    assert "acyl_migration" in by_key
    mech = by_key["acyl_migration"]
    assert mech.status == "已收录"
    assert "RSK-SID-07" in mech.related_risks
    assert mech.references and mech.references_verified


def test_related_links_are_rendered() -> None:
    report = analyze("DG", AnalysisContext())
    mech = next(m for m in report.mechanisms if m.key == "aspartimide")
    assert mech.related_risks == ["RSK-SID-01", "RSK-SID-02", "RSK-SID-03"]
    assert "side_reactions" in mech.related_dimensions


def test_annotate_appends_and_merges(tmp_path: Path, capsys) -> None:
    out_dir = tmp_path / "out"
    args = [
        "annotate",
        "--target", "mechanism",
        "--key", "aspartimide",
        "--field", "补充抑制策略",
        "--value", "待验证：降低哌啶浓度",
        "--author", "Ian",
        "--out", str(out_dir),
    ]
    assert main(args) == 0
    capsys.readouterr()
    assert main(args) == 0  # 追加不覆盖，允许重复调用
    capsys.readouterr()

    entries = load_manual(out_dir / MANUAL_FILENAME, ["*"])
    assert len(entries) == 2
    assert all(e.target == "mechanism" for e in entries)
    assert all(e.value == "待验证：降低哌啶浓度" for e in entries)
    assert all(e.author == "Ian" and e.date for e in entries)

    report = analyze("DG", AnalysisContext(), manual=entries)
    mech = next(m for m in report.mechanisms if m.key == "aspartimide")
    assert len(mech.manual_notes) == 2
    assert all("补充抑制策略：待验证：降低哌啶浓度" == note for note in mech.manual_notes)
    assert len(report.manual_entries) == 2


def test_annotate_preserves_existing_file_content(tmp_path: Path, capsys) -> None:
    out_dir = tmp_path / "out"
    manual = out_dir / MANUAL_FILENAME
    manual.parent.mkdir(parents=True)
    manual.write_text(
        "# 手写注释必须保留\nversion: 1\nentries:\n"
        "  - sequence: \"*\"\n    target: dimension\n    key: protection\n"
        "    field: 既有字段\n    value: 既有值\n    author: Ian\n    date: 2026-12-10\n",
        encoding="utf-8",
    )
    args = [
        "annotate",
        "--target", "dimension",
        "--key", "protection",
        "--field", "新字段",
        "--value", "新值",
        "--out", str(out_dir),
    ]
    assert main(args) == 0
    capsys.readouterr()

    text = manual.read_text(encoding="utf-8")
    assert "# 手写注释必须保留" in text
    entries = load_manual(manual, ["*"])
    assert [e.field for e in entries] == ["既有字段", "新字段"]
