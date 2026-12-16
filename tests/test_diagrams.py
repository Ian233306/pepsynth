"""电子流示意图：静态预置 SVG、草稿标注与报告资产复制。"""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from pathlib import Path

from pepsynth.models import AnalysisContext
from pepsynth.pipeline import analyze
from pepsynth.report import render_json, render_markdown
from pepsynth.rules.loader import RULES_DIR, mechanisms
from pepsynth.store import ReportStore

EXPECTED = [
    "aspartimide",
    "diketopiperazine",
    "pyroglutamate",
    "racemization",
    "oxidation",
    "arg_sulfonyl_transfer",
    "acyl_migration",
]


def test_all_mechanisms_have_parseable_svg_diagrams() -> None:
    lib = mechanisms()
    assert set(EXPECTED) <= set(lib)
    reviewed_keys = {key for key in EXPECTED if (lib[key].get("diagram") or {}).get("reviewed")}
    assert reviewed_keys == {"diketopiperazine"}
    dkp_diagram = lib["diketopiperazine"]["diagram"]
    assert dkp_diagram.get("reviewed_by") == "Ian"
    assert dkp_diagram.get("reviewed_on") == "2026-12-13"
    for key in EXPECTED:
        diagram = lib[key].get("diagram") or {}
        rel = diagram.get("file")
        assert rel, f"{key} 缺少 diagram.file"
        path = RULES_DIR / rel
        assert path.is_file(), f"示意图不存在：{rel}"
        root = ET.parse(path).getroot()
        assert root.tag.endswith("svg")
        text = path.read_text(encoding="utf-8")
        assert "mechanisms@2026-12-17.1" in text
        if diagram.get("reviewed"):
            by = str(diagram.get("reviewed_by") or "")
            on = str(diagram.get("reviewed_on") or "")
            assert by and on, f"{key} 已复核但缺少复核人/日期"
            assert f"已复核（{by}，{on}）" in text
            assert "草稿—待人工复核" not in text
        else:
            assert "草稿—待人工复核" in text
            assert "已复核" not in text
            assert not diagram.get("reviewed_by")
            assert not diagram.get("reviewed_on")


def test_markdown_shows_draft_label_and_fallback_link() -> None:
    report = analyze("DG", AnalysisContext())
    mech = next(m for m in report.mechanisms if m.key == "aspartimide")
    mech.diagram_reviewed = False
    mech.diagram_reviewed_by = ""
    mech.diagram_reviewed_on = ""
    assert mech.diagram_file == "diagrams/aspartimide.svg"
    md = render_markdown(report)
    assert "电子流示意图：静态预置，草稿—待人工复核；非自动生成" in md
    assert "![天冬氨酸酰亚胺" in md
    assert "pepsynth/rules/diagrams/aspartimide.svg" in md


def _mechanism_section(md: str, key: str) -> str:
    start = md.index(f"### {key}")
    rest = md[start:]
    end = rest.find("\n### ", 4)
    return rest if end == -1 else rest[:end]


def test_markdown_marks_reviewed_diagram() -> None:
    report = analyze("DG", AnalysisContext())
    mech = next(m for m in report.mechanisms if m.key == "aspartimide")
    mech.diagram_reviewed = True
    mech.diagram_reviewed_by = "Ian"
    mech.diagram_reviewed_on = "2026-12-13"
    md = render_markdown(report)
    section = _mechanism_section(md, "aspartimide")
    assert "已人工复核（Ian，2026-12-13）" in section
    assert "草稿—待人工复核" not in section


def test_json_contains_nested_diagram() -> None:
    report = analyze("DG", AnalysisContext())
    data = render_json(report)
    mech = next(m for m in data["mechanisms"] if m["key"] == "aspartimide")
    assert mech["diagram"]["file"] == "pepsynth/rules/diagrams/aspartimide.svg"
    assert mech["diagram"]["source"] == "pepsynth/rules/diagrams/aspartimide.svg"
    assert mech["diagram"]["reviewed"] is False
    assert mech["diagram"]["reviewed_by"] == ""
    assert mech["diagram"]["reviewed_on"] == ""
    assert mech["diagram"]["caption"] == "天冬氨酸酰亚胺：后位酰胺 N 进攻 Asp 侧链 β-羰基成环"

    dkp_report = analyze("QDEVDGPPR", AnalysisContext())
    dkp_data = render_json(dkp_report)
    dkp = next(m for m in dkp_data["mechanisms"] if m["key"] == "diketopiperazine")
    assert dkp["diagram"]["reviewed"] is True
    assert dkp["diagram"]["reviewed_by"] == "Ian"
    assert dkp["diagram"]["reviewed_on"] == "2026-12-13"
    assert dkp["diagram"]["caption"]


def test_store_copies_diagram_assets(tmp_path: Path) -> None:
    report = analyze("DG", AnalysisContext())
    store = ReportStore(tmp_path)
    json_path, md_path = store.save(report)

    slug_dir = json_path.parent
    asset = slug_dir / "assets" / "aspartimide.svg"
    assert asset.is_file()
    assert asset.read_text(encoding="utf-8").startswith("<svg")

    md = md_path.read_text(encoding="utf-8")
    assert "assets/aspartimide.svg" in md

    data = json.loads(json_path.read_text(encoding="utf-8"))
    mech = next(m for m in data["mechanisms"] if m["key"] == "aspartimide")
    assert mech["diagram"]["file"] == "assets/aspartimide.svg"
