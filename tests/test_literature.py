"""文献要点库 literature.yaml：结构、引用闭合、报告渲染与人工核对签署。"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

from pepsynth.models import AnalysisContext, ManualEntry
from pepsynth.pipeline import analyze
from pepsynth.report import render_markdown
from pepsynth.rules.loader import (
    literature_entries,
    load,
    mechanisms,
    rules_version,
    validate_cross_links,
)
from pepsynth.store import build_manual_entry

ROOT = Path(__file__).resolve().parents[1]
TOC = ROOT / "docs" / "literature" / "yang2016_side_reactions_toc.yaml"


def test_literature_library_structure() -> None:
    lib = load("literature")
    entries = literature_entries()
    assert lib["version"] == "2027-01-02.1"
    assert len(entries) == 35
    ids = [e["id"] for e in entries]
    assert len(set(ids)) == len(ids)
    dois = [e["doi"].lower() for e in entries]
    assert len(set(dois)) == len(dois)
    keys = set(lib["condition_keys"])
    for e in entries:
        assert e["citation"].strip() and e["doi"].strip()
        assert e["kind"] in {"primary", "review", "book_chapter", "patent", "dataset"}
        assert e["points"] and all(p["text"].strip() for p in e["points"])
        for p in e["points"]:
            cond = p.get("conditions", {})
            assert isinstance(cond, dict)
            assert set(cond) <= keys, (e["id"], cond)
            assert p.get("scope", "") is not None
        st = e["status"]
        # 要点草稿：content_reviewed 初始全部 false，不得预签
        assert st["metadata_verified"] is True
        assert st["content_reviewed"] is False
        assert st["content_reviewed_by"] == "" and st["content_reviewed_on"] == ""


def test_literature_covers_all_mechanism_references() -> None:
    mech_dois: set[str] = set()
    for m in mechanisms().values():
        for r in m.get("references") or []:
            dm = re.search(r"DOI:\s*([^\s;；]+)", r)
            assert dm, r
            mech_dois.add(dm.group(1).rstrip(".;；").lower())
    lit_dois = {e["doi"].lower() for e in literature_entries()}
    assert len(mech_dois) == 35
    assert mech_dois == lit_dois


def test_literature_applies_to_closed_and_toc_anchors() -> None:
    mechs = set(mechanisms())
    risks = {r["id"] for r in load("sequence_risks")["rules"]}
    toc = yaml.safe_load(TOC.read_text(encoding="utf-8"))
    sections = {s["num"] for c in toc["chapters"] for s in c["sections"]}
    for e in literature_entries():
        aa = e["applies_to"]
        assert aa["mechanisms"] and set(aa["mechanisms"]) <= mechs, e["id"]
        assert aa["risks"] and set(aa["risks"]) <= risks, e["id"]
        assert aa["residues"], e["id"]
        for anchor in e.get("anchors") or []:
            assert anchor["book"] == "yang2016"
            assert set(anchor.get("sections") or []) <= sections, (e["id"], anchor)
    validate_cross_links()


def test_rules_version_includes_literature() -> None:
    assert "literature@2027-01-02.1" in rules_version()


def test_report_renders_draft_literature_points_by_context() -> None:
    rep = analyze("NGKY", AnalysisContext())
    md = render_markdown(rep)
    # NGKY 触发 Asn/Lys/Tyr 相关风险与机理：对应要点应出现在报告里
    assert "LIT-ASN-01 [草稿—待人工核对]" in md
    assert "LIT-ASN-02 [草稿—待人工核对]" in md
    assert "LIT-LYS-01 [草稿—待人工核对]" in md
    assert "LIT-TYR-01 [草稿—待人工核对]" in md
    # 结构化条件与范围随要点展示
    assert "条件：sequence_context=Asn-Gly" in md
    assert "范围：" in md
    # 未触发的机理（aspartimide）对应要点不应出现
    assert "LIT-ASP-01" not in md


def test_literature_sign_validation() -> None:
    with pytest.raises(ValueError, match="content_reviewed"):
        build_manual_entry(
            target="literature", key="LIT-ASP-01", field="verified",
            value="x", author="Ian", note="p.129",
        )
    with pytest.raises(ValueError, match="--author"):
        build_manual_entry(
            target="literature", key="LIT-ASP-01", field="content_reviewed",
            value="x", author="", note="p.129",
        )
    with pytest.raises(ValueError, match="--note"):
        build_manual_entry(
            target="literature", key="LIT-ASP-01", field="content_reviewed",
            value="x", author="Ian", note="",
        )
    entry = build_manual_entry(
        target="literature", key="LIT-ASP-01", field="content_reviewed",
        value="要点/条件与原文一致", author="Ian", note="SRC 6.1 p.121",
    )
    assert entry["target"] == "literature" and entry["field"] == "content_reviewed"
    assert entry["author"] == "Ian" and entry["date"]


def test_literature_signature_flips_report_label() -> None:
    signed = ManualEntry(
        target="literature", key="LIT-ASN-01", field="content_reviewed",
        value="要点/条件与原文一致", author="Ian", date="2027-01-02", note="SRC 6.2 p.139",
    )
    rep = analyze("NGKY", AnalysisContext(), manual=[signed])
    md = render_markdown(rep)
    assert "LIT-ASN-01 [已人工核对（Ian，2027-01-02）]" in md
    assert "LIT-ASN-01 [草稿—待人工核对]" not in md
    # 其他未签署条目仍为草稿
    assert "LIT-LYS-01 [草稿—待人工核对]" in md
    # 签署进入第 7 节人工填写记录
    assert "| literature | LIT-ASN-01 | content_reviewed |" in md


def test_literature_unknown_key_not_applied() -> None:
    bad = ManualEntry(
        target="literature", key="LIT-NOPE-99", field="content_reviewed",
        value="x", author="Ian", date="2027-01-02", note="n",
    )
    rep = analyze("NGKY", AnalysisContext(), manual=[bad])
    assert rep.manual_entries == []


def test_validate_cross_links_rejects_unstructured_condition(monkeypatch) -> None:
    import copy

    from pepsynth.rules import loader as loader_mod

    real_load = loader_mod.load

    def fake_load(name: str):
        doc = copy.deepcopy(real_load(name))
        if name == "literature":
            doc["entries"][0]["points"][0]["conditions"] = {"unknown_key": "x"}
        return doc

    monkeypatch.setattr(loader_mod, "load", fake_load)
    with pytest.raises(RuntimeError, match="白名单"):
        loader_mod.validate_cross_links()
