"""策略候选：US-2 的 2–5 条与「≥40 残基必须给片段化方案」。"""

from __future__ import annotations

import pytest

from pepsynth.models import AnalysisContext
from pepsynth.parsing import parse_sequence
from pepsynth.physchem import build_profile
from pepsynth.strategy import (
    FRAGMENTATION_METHODS,
    LONG_SEQUENCE_THRESHOLD,
    MAX_CANDIDATES,
    MIN_CANDIDATES,
    select,
)


def _select(raw: str, **ctx_kwargs):
    ctx = AnalysisContext(**ctx_kwargs)
    return select(build_profile(parse_sequence(raw), ph=ctx.ph), ctx)


def test_short_peptide_returns_two_to_five_candidates() -> None:
    strategies = _select("DEVD")
    assert MIN_CANDIDATES <= len(strategies) <= MAX_CANDIDATES


def test_amide_terminus_prefers_amide_resin() -> None:
    strategies = _select("DEVD-[Amidated]")
    assert any("Rink" in s.resin_linker for s in strategies)


def test_acid_terminus_excludes_amide_only_templates() -> None:
    strategies = _select("DEVD")
    assert all("Rink" not in s.resin_linker for s in strategies)


@pytest.mark.parametrize("length", [LONG_SEQUENCE_THRESHOLD, 45, 60])
def test_long_peptide_always_has_fragmentation_option(length: int) -> None:
    strategies = _select("A" * length)
    assert any(s.method in FRAGMENTATION_METHODS for s in strategies)


def test_long_peptide_with_cysteine_offers_ncl() -> None:
    strategies = _select("C" + "A" * 44)
    assert any(s.method == "NCL 连接" for s in strategies)


def test_short_peptide_has_no_fragmentation_strategy() -> None:
    assert not any(s.method in FRAGMENTATION_METHODS for s in _select("DEVD"))


def test_cyclization_and_label_templates_are_context_gated() -> None:
    plain = {s.id for s in _select("DEVD")}
    assert "STR-CYCLIZATION" not in plain
    assert "STR-LABEL" not in plain
    decorated = {s.id for s in _select("DEVD", cyclization="head-to-tail", labels=["Biotin"])}
    assert "STR-CYCLIZATION" in decorated
    assert "STR-LABEL" in decorated


def test_every_strategy_has_evidence() -> None:
    for s in _select("[Acetyl]-X[Aib]DGMCWKRHD-[Amidated]"):
        assert s.evidence, f"{s.id} 缺少来源标识"


def test_unknown_c_term_form_adds_verification_item() -> None:
    strategies = _select("DEVD-[Biotin]")
    assert all(any("C 端形式未判定" in item for item in s.to_verify) for s in strategies)
