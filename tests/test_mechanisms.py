"""机理库：交叉关联闭合、机理可达性与人工标注入口。"""

from __future__ import annotations

from pathlib import Path

from pepsynth.cli import main
from pepsynth.models import AnalysisContext
from pepsynth.pipeline import analyze
from pepsynth.report import render_markdown
from pepsynth.rules.loader import load, mechanisms, risk_rules, validate_cross_links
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


def test_asn_gly_triggers_succinimide() -> None:
    report = analyze("NG", AnalysisContext())
    by_key = {m.key: m for m in report.mechanisms}
    assert "asn_succinimide" in by_key
    mech = by_key["asn_succinimide"]
    assert mech.status == "已收录"
    assert "RSK-SID-08" in mech.related_risks
    assert mech.references and mech.references_verified
    assert mech.diagram_file == "diagrams/asn_succinimide.svg"
    assert mech.diagram_reviewed is True  # 2026-12-31 Ian 人工复核签署
    assert mech.diagram_reviewed_by == "Ian"
    assert mech.diagram_reviewed_on == "2026-12-31"


def test_lys_triggers_acylation() -> None:
    report = analyze("K", AnalysisContext())
    by_key = {m.key: m for m in report.mechanisms}
    assert "lys_acylation" in by_key
    mech = by_key["lys_acylation"]
    assert "RSK-LYS-01" in mech.related_risks
    assert mech.references and mech.references_verified


def test_tyr_triggers_acylation() -> None:
    report = analyze("Y", AnalysisContext())
    by_key = {m.key: m for m in report.mechanisms}
    assert "tyr_acylation" in by_key
    mech = by_key["tyr_acylation"]
    assert "RSK-TYR-01" in mech.related_risks
    assert mech.references and mech.references_verified


def test_tyr_sulfonation_resolved_with_verified_source() -> None:
    # 磺化核验结论：酚环 C-磺化非裂解副反应（无专门文献）；裂解相关的是酚 O-磺化（硫酸酯），
    # 框架来源 Yang Yi 2016 书章 + Beck-Sickinger 1991（Arg 上游），均 Crossref 核验。
    tyr = mechanisms()["tyr_acylation"]
    refs = " ".join(tyr["references"])
    assert "10.1016/B978-0-12-801009-9.00003-3" in refs  # Yang Yi 2016 书章
    assert "10.1111/j.1399-3011.1991.tb01405.x" in refs  # Beck-Sickinger 1991（Arg）
    assert tyr["references_verified"] is True
    assert "O-磺化" in tyr["description"]
    assert "C-磺化" in tyr["verification_note"]
    assert "来源待补" not in tyr["description"] + tyr["verification_note"]


def test_residue_coverage_covers_all_20() -> None:
    cov = load("mechanisms")["residue_mechanism_coverage"]
    residues = [c["residue"] for c in cov]
    assert len(residues) == 20 and len(set(residues)) == 20
    assert set(residues) == set("ACDEFGHIKLMNPQRSTVWY")
    lib = set(mechanisms())
    for c in cov:
        for key in c.get("characteristic") or []:
            assert key in lib, (c["residue"], key)
    # 惰性侧链残基显式标无特征副反应，不编造机理
    inert = {"A", "V", "I", "L", "F"}
    by_res = {c["residue"]: c for c in cov}
    for r in inert:
        assert by_res[r]["characteristic"] == [], r
        assert "无特征侧链副反应" in by_res[r]["note"], r
    # Gly 无手性中心、侧链 H，仅参与 DKP
    assert by_res["G"]["characteristic"] == ["diketopiperazine"]


def test_coverage_rendered_in_report() -> None:
    md = render_markdown(analyze("NG", AnalysisContext()))
    assert "残基特征机理覆盖" in md
    assert "无特征侧链副反应" in md
    assert "asn_succinimide" in md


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
