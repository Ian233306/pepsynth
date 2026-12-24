"""端到端：报告完整性、来源标识、维度覆盖、版本化与人工填写层。"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from pepsynth.dimensions import missing_dimension_keys
from pepsynth.models import AnalysisContext, Level, ManualEntry
from pepsynth.pipeline import analyze
from pepsynth.report import render_frontmatter, render_json, render_markdown
from pepsynth.rules.loader import dimensions
from pepsynth.store import ReportStore, init_manual, load_manual, slugify

SHORT = "DEVD"
RICH = "[Acetyl]-X[Aib]DGMCWKRHD-[Amidated]"
LONG = "MKTAYIAKQRQISFVKSHFSRQLEERLGLIEVQAPILSRVGDGTQ"


def _report(raw: str = RICH, **ctx_kwargs):
    return analyze(raw, AnalysisContext(**ctx_kwargs), slug=slugify(raw))


def test_dimension_library_is_fully_implemented() -> None:
    assert missing_dimension_keys() == []


def test_every_dimension_is_covered() -> None:
    report = _report()
    assert [d.key for d in report.dimensions] == [d["key"] for d in dimensions()]


def test_no_conclusion_without_evidence() -> None:
    report = _report()
    for risk in report.risks:
        assert risk.evidence, f"{risk.id} 无来源"
    for strategy in report.strategies:
        assert strategy.evidence, f"{strategy.id} 无来源"
    for dim in report.dimensions:
        assert dim.evidence, f"{dim.key} 无来源"


def test_unknown_dimensions_list_what_to_verify() -> None:
    report = _report()
    for dim in report.dimensions:
        if dim.level is Level.UNKNOWN:
            assert dim.to_verify, f"{dim.key} 标为未知但没有待验证项"


def test_release_dimension_never_carries_generated_numbers() -> None:
    dim = next(d for d in _report().dimensions if d.key == "analysis_release")
    assert dim.level is Level.UNKNOWN
    for item in dim.auto_items:
        assert not any(ch.isdigit() for ch in item), f"放行维度出现了自动数值：{item}"


def test_scale_estimation_refuses_without_inputs() -> None:
    dim = next(d for d in _report().dimensions if d.key == "scale_cost_compliance")
    assert any("不做投料量估算" in item for item in dim.auto_items)


def test_scale_estimation_runs_with_all_inputs() -> None:
    report = analyze(
        SHORT,
        AnalysisContext(target_mass_mg=100.0, resin_loading_mmol_g=0.5, excess_equiv=3.0),
    )
    dim = next(d for d in report.dimensions if d.key == "scale_cost_compliance")
    assert any("树脂用量估算" in item for item in dim.auto_items)
    assert any("不构成工艺结论" in item for item in dim.auto_items)


def test_unrecorded_mechanism_is_flagged_not_invented() -> None:
    report = _report()
    for mech in report.mechanisms:
        if mech.status == "未收录":
            assert mech.description == ""
            assert mech.pathway == ""
            assert mech.references == []


def test_recorded_mechanisms_carry_verified_references() -> None:
    report = _report()
    recorded = [m for m in report.mechanisms if m.status == "已收录"]
    assert recorded
    for mech in recorded:
        assert mech.references
        assert mech.references_verified
        assert mech.verification_note


def test_frontmatter_has_required_fields() -> None:
    text = render_frontmatter(_report())
    for key in (
        "sequence:",
        "modifications:",
        "date:",
        "rules_version:",
        "strategy_count:",
        "to_verify_count:",
    ):
        assert key in text


def test_markdown_and_json_share_the_same_structure() -> None:
    report = _report()
    data = render_json(report)
    assert set(data) == {
        "tool_version",
        "rules_version",
        "report_version",
        "generated_at",
        "slug",
        "supersedes",
        "context",
        "profile",
        "risks",
        "strategies",
        "dimensions",
        "mechanisms",
        "manual_entries",
        "properties",
        "structure",
        "coupling_advice",
        "swelling_advice",
    }
    md = render_markdown(report)
    assert data["profile"]["proforma"] in md
    for dim in data["dimensions"]:
        assert dim["name"] in md


def test_json_is_serialisable() -> None:
    json.dumps(render_json(_report()), ensure_ascii=False)


def test_manual_entries_are_merged_and_traced() -> None:
    entries = [
        ManualEntry(
            target="dimension",
            key="cleavage_purification",
            field="实测裂解收率",
            value="72%",
            author="Ian",
            date="2026-12-10",
        )
    ]
    report = analyze(RICH, AnalysisContext(), manual=entries)
    dim = next(d for d in report.dimensions if d.key == "cleavage_purification")
    assert any("实测裂解收率：72%" in item for item in dim.manual_items)
    assert any(e.type.value == "manual" for e in dim.evidence)
    assert report.manual_entries == entries


def test_manual_entries_do_not_overwrite_history(tmp_path: Path) -> None:
    store = ReportStore(tmp_path)
    init_manual(store.manual_path)
    store.manual_path.write_text(
        "version: 1\nentries:\n"
        f"  - sequence: \"{RICH}\"\n"
        "    target: dimension\n"
        "    key: analysis_release\n"
        "    field: 纯度标准\n"
        "    value: \"≥95%（HPLC）\"\n"
        "    author: Ian\n"
        "    date: 2026-12-10\n",
        encoding="utf-8",
    )
    entries = load_manual(store.manual_path, [RICH])
    assert len(entries) == 1

    first = analyze(RICH, AnalysisContext(), manual=entries, report_version=1, slug="s")
    store.save(first)
    second = analyze(
        RICH,
        AnalysisContext(),
        manual=entries,
        report_version=store.latest_version("s") + 1,
        supersedes=store.last_report_path("s"),
        slug="s",
    )
    json_path, md_path = store.save(second)

    assert json_path.name == "v2.json"
    assert md_path.name == "v2.md"
    assert (tmp_path / "reports" / "s" / "v1.json").exists()
    assert store.latest_version("s") == 2
    assert second.supersedes == "reports/s/v1.json"


def test_manual_entries_are_filtered_by_sequence(tmp_path: Path) -> None:
    path = tmp_path / "manual.yaml"
    path.write_text(
        "version: 1\nentries:\n"
        "  - sequence: \"AAAA\"\n    target: dimension\n    key: protection\n"
        "    field: x\n    value: y\n"
        "  - sequence: \"*\"\n    target: dimension\n    key: protection\n"
        "    field: global\n    value: z\n"
        "  - sequence: \"AAAA\"\n    target: dimension\n    key: protection\n"
        "    field: empty\n    value: \"\"\n",
        encoding="utf-8",
    )
    entries = load_manual(path, ["DEVD"])
    assert [e.field for e in entries] == ["global"]


def test_slug_is_stable_and_readable() -> None:
    assert slugify("DEVD") == slugify("DEVD")
    assert slugify("DEVD").startswith("devd-")
    assert slugify("DEVD", "my peptide").startswith("my-peptide-")


def test_long_peptide_report_is_produced() -> None:
    report = _report(LONG)
    assert report.profile.length == 45
    assert any(s.method in {"液相片段缩合", "NCL 连接"} for s in report.strategies)
