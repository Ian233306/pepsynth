"""缩合试剂与树脂溶胀溶剂建议（coupling.py + rules/coupling_solvency.yaml）。

全部建议条目 verified=false：场景按已触发风险 id 推导，树脂按策略
resin_family 匹配；断言覆盖加载、场景匹配、去重与报告渲染。
"""

import json

from pepsynth.coupling import coupling_advice, swelling_advice
from pepsynth.models import AnalysisContext, Level, RiskItem, Strategy
from pepsynth.pipeline import analyze
from pepsynth.report import render_json, render_markdown
from pepsynth.rules.loader import load, rules_version


def _risk(rid: str) -> RiskItem:
    return RiskItem(
        id=rid, category="", title="", level=Level.LOW, positions=[], description=""
    )


def _strategy(sid: str, families: list[str]) -> Strategy:
    return Strategy(
        id=sid,
        name=sid,
        method="Fmoc-SPPS",
        resin_linker="",
        protection="",
        fragmentation="",
        coupling_plan="",
        rationale="",
        resin_family=families,
    )


def test_yaml_loads_and_all_entries_unverified() -> None:
    data = load("coupling_solvency")
    assert data["version"]
    reagents = {t["key"]: t for t in data["coupling_reagents"]}
    assert set(reagents) >= {
        "CR-DEFAULT",
        "CR-RACEMIZATION",
        "CR-STERIC",
        "CR-N-METHYL",
        "CR-DKP",
    }
    for t in reagents.values():
        assert t["verified"] is False
        assert t["first_choice"]
    for t in data["swelling_solvents"]:
        assert t["verified"] is False
        assert t["swelling"]
        lit = "\n".join(t["literature"])
        assert "PeptSol" in lit
        assert "Narita" in lit
        for vol_page in ("24(6):580-587", "32(3):200-207", "33(5):340-344"):
            assert vol_page in lit
        assert any("原文全文未逐篇查阅" in item for item in t["to_verify"])


def test_rules_version_includes_coupling_solvency() -> None:
    assert "coupling_solvency@" in rules_version()


def test_default_advice_always_present() -> None:
    advice = coupling_advice([])
    assert "CR-DEFAULT" in [c.key for c in advice]


def test_scenario_matching_by_risk_ids() -> None:
    advice = coupling_advice([_risk("RSK-RAC-01"), _risk("RSK-SID-04")])
    keys = [c.key for c in advice]
    assert {"CR-DEFAULT", "CR-RACEMIZATION", "CR-DKP"} <= set(keys)
    assert "CR-STERIC" not in keys
    assert "CR-N-METHYL" not in keys
    rac = next(c for c in advice if c.key == "CR-RACEMIZATION")
    assert rac.matched_risks == ["RSK-RAC-01"]
    default = next(c for c in advice if c.key == "CR-DEFAULT")
    assert default.matched_risks == []


def test_swelling_matches_by_resin_family_and_dedups() -> None:
    advice = swelling_advice([_strategy("A", ["ps"]), _strategy("B", ["ps", "peg"])])
    by_key = {a.key: a for a in advice}
    assert set(by_key) == {"SW-PS", "SW-PEG"}
    assert by_key["SW-PS"].matched_strategies == ["A", "B"]
    assert by_key["SW-PEG"].matched_strategies == ["B"]


def test_unknown_family_yields_no_advice() -> None:
    assert swelling_advice([_strategy("A", ["unknown"])]) == []


def test_pipeline_end_to_end_klllfhd() -> None:
    rep = analyze("KLLLFHD", AnalysisContext())
    scenarios = {c.scenario for c in rep.coupling_advice}
    assert {"default", "racemization", "steric"} <= scenarios
    assert rep.swelling_advice
    assert "coupling_solvency@" in rep.rules_version


def test_report_markdown_and_json_render() -> None:
    rep = analyze("KLLLFHD", AnalysisContext())
    md = render_markdown(rep)
    assert "缩合试剂建议（按已触发风险场景）" in md
    assert "树脂溶胀与溶剂体系（按候选策略树脂）" in md
    assert "verified=false" in md
    assert "未经逐条核验" in md
    assert "CR-DEFAULT" in md and "SW-PS" in md
    data = render_json(rep)
    json.dumps(data, ensure_ascii=False)
    assert [c["key"] for c in data["coupling_advice"]] == [
        c.key for c in rep.coupling_advice
    ]
    assert data["swelling_advice"][0]["resin_family"] in {"ps", "peg"}
