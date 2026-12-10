"""风险扫描：规则库与 detector 必须双向一致，命中逻辑按文献与规则定义。"""

from __future__ import annotations

import pytest

from pepsynth.models import AnalysisContext, Level
from pepsynth.parsing import parse_sequence
from pepsynth.physchem import build_profile
from pepsynth.rules.loader import mechanisms, risk_rules
from pepsynth.scan import DETECTORS, scan, validate_rules


def _scan(raw: str, **ctx_kwargs):
    ctx = AnalysisContext(**ctx_kwargs)
    return scan(build_profile(parse_sequence(raw), ph=ctx.ph), ctx)


def _ids(risks) -> set[str]:
    return {r.id for r in risks}


def test_rule_library_matches_detectors() -> None:
    validate_rules()


def test_every_rule_has_evidence() -> None:
    for rule in risk_rules():
        assert rule.get("evidence"), f"{rule['id']} 缺少来源标识"


def test_every_rule_mechanism_key_is_in_library() -> None:
    library = set(mechanisms())
    for rule in risk_rules():
        for key in rule.get("mechanism_keys", []):
            assert key in library, f"{rule['id']} 引用了未收录机理 {key}"


def test_no_orphan_detectors() -> None:
    declared = {rule["detector"] for rule in risk_rules()}
    assert set(DETECTORS) == declared


def test_asp_gly_is_high_risk() -> None:
    risks = _scan("AADGAA")
    hit = next(r for r in risks if r.id == "RSK-SID-01")
    assert hit.level is Level.HIGH
    assert hit.positions == [3]
    assert hit.mechanism_keys == ["aspartimide"]


def test_asp_pro_stays_unknown_until_verified() -> None:
    hit = next(r for r in _scan("AADPAA") if r.id == "RSK-SID-03")
    assert hit.level is Level.UNKNOWN


def test_dkp_triggers_on_penultimate_proline() -> None:
    hit = next(r for r in _scan("QDEVDGPPR") if r.id == "RSK-SID-04")
    assert hit.positions == [8]


def test_dkp_does_not_trigger_on_n_term_second_proline() -> None:
    assert "RSK-SID-04" not in _ids(_scan("QPDEVDGAR"))


def test_n_term_glutamine_triggers_pyroglutamate() -> None:
    assert "RSK-SID-05" in _ids(_scan("QDEVD"))
    assert "RSK-SID-05" not in _ids(_scan("DEVDQ"))


def test_two_cysteines_trigger_disulfide_rule() -> None:
    assert "RSK-CYS-01" in _ids(_scan("ACACA"))
    assert "RSK-CYS-01" not in _ids(_scan("ACAA"))


def test_non_natural_category_rule() -> None:
    hit = next(r for r in _scan("X[Aib]G") if r.id == "RSK-NNA-01")
    assert hit.positions == [1]


def test_context_flags() -> None:
    risks = _scan("DEVD", cyclization="head-to-tail", labels=["Biotin"])
    assert "RSK-CTX-01" in _ids(risks)
    assert "RSK-CTX-02" in _ids(risks)


def test_long_sequence_rule() -> None:
    long_seq = "A" * 41
    assert "RSK-AGG-02" in _ids(_scan(long_seq))
    assert "RSK-AGG-02" not in _ids(_scan("A" * 39))


def test_risks_are_sorted_by_level_then_id() -> None:
    risks = _scan("[Acetyl]-X[Aib]DGMCWKRHD-[Amidated]")
    levels = [r.level for r in risks]
    order = {Level.HIGH: 0, Level.MEDIUM: 1, Level.LOW: 2, Level.UNKNOWN: 3}
    assert levels == sorted(levels, key=lambda lv: order[lv])


@pytest.mark.parametrize("rule", risk_rules(), ids=lambda r: r["id"])
def test_rule_ids_are_unique_and_prefixed(rule: dict) -> None:
    assert rule["id"].startswith("RSK-")
    assert sum(1 for r in risk_rules() if r["id"] == rule["id"]) == 1
