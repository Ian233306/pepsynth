"""整肽二维结构式渲染：模板校验、拼接、拒绝策略、CLI 与报告落盘。

测试不启动浏览器；SVG/PNG 用字节特征校验，模板化学正确性用 RDKit 交叉验证。
"""

from __future__ import annotations

import copy
import json
import re
import sys
from pathlib import Path

import pytest
import yaml

pytest.importorskip("rdkit")

from rdkit import Chem  # noqa: E402
from rdkit.Chem import Descriptors, rdMolDescriptors  # noqa: E402

from pepsynth import depict  # noqa: E402
from pepsynth.cli import main  # noqa: E402
from pepsynth.depict import (  # noqa: E402
    CONFORMER_SEED,
    DEPICTION_SOURCE,
    DepictionError,
    DepictOptions,
    build_conformer,
    build_peptide,
    canvas_size,
    depict_peptide,
    depiction_template_version,
    describe_structure,
    options_from_context,
    render_structure_png,
    render_structure_svg,
)
from pepsynth.models import AnalysisContext, ManualEntry  # noqa: E402
from pepsynth.overlay import (  # noqa: E402
    OverlayError,
    load_overlay,
    merge_overlay,
    overlay_signature,
)
from pepsynth.parsing import parse_sequence  # noqa: E402
from pepsynth.pipeline import analyze  # noqa: E402
from pepsynth.report import render_json, render_markdown  # noqa: E402
from pepsynth.residues import H2O_MONO, NON_NATURAL  # noqa: E402
from pepsynth.rules.loader import load  # noqa: E402
from pepsynth.store import ReportStore, load_manual, slugify  # noqa: E402

LONG = "MKTAYIAKQRQISFVKSHFSRQLEERLGLIEVQAPILSRVGDGTQ"
ALPHA_SMARTS = Chem.MolFromSmarts("[NX3][CX4][CX3](=O)[OX2H1]")


@pytest.fixture(autouse=True)
def _clear_depict_cache():
    depict._depict_cached.cache_clear()
    yield
    depict._depict_cached.cache_clear()


def _tpl() -> dict:
    return load("depiction")


def _free_acid_cips(unit: str) -> list[str]:
    mol = Chem.MolFromSmiles(unit + "O")
    assert mol is not None, unit
    pairs = Chem.FindMolChiralCenters(mol, includeUnassigned=True, useLegacyImplementation=False)
    return sorted(cip for _idx, cip in pairs)


def _alpha_cip(unit: str) -> str:
    mol = Chem.MolFromSmiles(unit + "O")
    assert mol is not None, unit
    Chem.AssignStereochemistry(mol, cleanIt=True, force=True)
    matches = mol.GetSubstructMatches(ALPHA_SMARTS)
    assert len(matches) == 1, (unit, matches)
    atom = mol.GetAtomWithIdx(matches[0][1])
    assert atom.HasProp("_CIPCode"), unit
    return atom.GetProp("_CIPCode")


def _parse_formula(text: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for sym, n in re.findall(r"([A-Z][a-z]?)(-?\d*)", text):
        if n == "":
            num = 1
        elif n == "-":
            num = -1
        else:
            num = int(n)
        counts[sym] = counts.get(sym, 0) + num
    return {k: v for k, v in counts.items() if v}


# --------------------------------------------------------------------------
# 模板校验
# --------------------------------------------------------------------------


def test_natural_units_match_rdkit_reference() -> None:
    units = _tpl()["natural_units"]
    assert set(units) == set("ACDEFGHIKLMNPQRSTVWY")
    for aa, unit in units.items():
        expected = Chem.MolFromSequence(aa)
        assert expected is not None
        got = Chem.MolFromSmiles(unit + "O")
        assert got is not None, aa
        assert Chem.MolToSmiles(got) == Chem.MolToSmiles(expected), aa


def test_natural_and_d_alpha_cip() -> None:
    units = _tpl()["natural_units"]
    d_units = _tpl()["d_units"]
    assert set(d_units) == set(units) - {"G"}
    for aa in units:
        if aa == "G":
            continue
        assert _alpha_cip(units[aa]) == ("R" if aa == "C" else "S"), aa
        assert _alpha_cip(d_units[aa]) == ("S" if aa == "C" else "R"), aa
    # 侧链手性中心保留：Ile/Thr 只翻转 α-碳
    l_i, d_i = _free_acid_cips(units["I"]), _free_acid_cips(d_units["I"])
    l_t, d_t = _free_acid_cips(units["T"]), _free_acid_cips(d_units["T"])
    assert l_i == ["S", "S"] and d_i == ["R", "S"]
    assert l_t == ["R", "S"] and d_t == ["R", "R"]


def test_alias_units_match_blocks_and_residue_table() -> None:
    aliases = _tpl()["alias_units"]
    blocks = load("blocks")["smiles_aliases"]
    table = {a: e for a, e in NON_NATURAL.items() if e.category != "D-构型"}
    assert set(aliases) == set(table)
    for alias, unit in aliases.items():
        assert alias in blocks, alias
        got = Chem.MolFromSmiles(unit + "O")
        ref = Chem.MolFromSmiles(blocks[alias])
        assert got is not None and ref is not None, alias
        assert Chem.MolToSmiles(got) == Chem.MolToSmiles(ref), alias
        entry = table[alias]
        assert Descriptors.ExactMolWt(got) == pytest.approx(entry.expected_mass + H2O_MONO, abs=0.002), alias
        expected = _parse_formula(entry.formula)
        expected["H"] = expected.get("H", 0) + 2
        expected["O"] = expected.get("O", 0) + 1
        assert _parse_formula(rdMolDescriptors.CalcMolFormula(got)) == expected, alias


def test_alias_stereo_is_flagged_not_asserted() -> None:
    res = depict_peptide("X[Abu]G")
    assert any("位置 1 Abu" in w and "未指定手性中心" in w for w in res["warnings"])
    res_hyp = depict_peptide("X[Hyp]G")
    assert any("2 个未指定手性中心" in w for w in res_hyp["warnings"])
    for seq in ("X[Aib]G", "X[Sar]G", "X[beta-Ala]G", "X[5-Ava]G", "X[Ahx]G"):
        assert depict_peptide(seq)["warnings"] == [], seq


def test_d_alias_renders_with_inverted_alpha_carbon() -> None:
    d_res = depict_peptide("X[D-Ala]G")
    l_res = depict_peptide("AG")
    assert d_res["formula"] == l_res["formula"] == "C5H10N2O3"
    assert d_res["smiles"] != l_res["smiles"]
    d_mol = Chem.MolFromSmiles(d_res["smiles"])
    l_mol = Chem.MolFromSmiles(l_res["smiles"])
    d_cip = [c for _i, c in Chem.FindMolChiralCenters(d_mol, includeUnassigned=True, useLegacyImplementation=False)]
    l_cip = [c for _i, c in Chem.FindMolChiralCenters(l_mol, includeUnassigned=True, useLegacyImplementation=False)]
    assert d_cip == ["R"] and l_cip == ["S"]
    # 三字母与 β 写法同样走别名规整
    assert depict_peptide("X[D-A]G")["smiles"] == d_res["smiles"]
    assert depict_peptide("X[D-Ala]G")["formula"] == "C5H10N2O3"
    assert depict_peptide("X[β-Ala]G")["formula"] == "C5H10N2O3"


def test_sidechain_units_render_and_match_pepsynth() -> None:
    tpl = _tpl()
    sidechain = tpl["sidechain_units"]
    assert len(sidechain) == 11
    for key, unit in sidechain.items():
        aa, mod = key.split(":")
        parsed = parse_sequence(f"{aa}[{mod}]G")
        assert parsed.residues[0].mods == [mod], key
        info, mol = build_peptide(f"{aa}[{mod}]G")
        assert info["length"] == 2
        assert info["formula"] == rdMolDescriptors.CalcMolFormula(mol)
        assert Chem.MolFromSmiles(unit + "O") is not None
        assert abs(Descriptors.ExactMolWt(mol) - info["mono_mass"]) <= 0.005
    ox = depict_peptide("M[Oxidation]G")
    assert any("位置 1 M[Oxidation]" in w and "未指定手性中心" in w for w in ox["warnings"])
    assert any("R/S 混合物" in n for n in ox["notes"])
    diox = depict_peptide("M[Dioxidation]G")
    assert diox["warnings"] == []
    deam = depict_peptide("N[Deamidated]G")
    assert any("isoAsp" in n for n in deam["notes"])
    assert deam["formula"] == "C6H10N2O5"


def test_nterm_and_cterm_templates_render() -> None:
    tpl = _tpl()
    for mod in tpl["nterm_prefixes"]:
        parsed = parse_sequence(f"[{mod}]-G")
        assert parsed.nterm_mods == [mod], mod
        info, _mol = build_peptide(f"[{mod}]-G")
        assert info["length"] == 1, mod
    for mod in tpl["cterm_suffixes"]:
        parsed = parse_sequence(f"G-[{mod}]")
        assert parsed.cterm_mods == [mod], mod
        info, _mol = build_peptide(f"G-[{mod}]")
        assert info["length"] == 1, mod
    prefixes = tpl["nterm_prefixes"]
    assert prefixes["Myristoyl"].count("C") == 14
    assert prefixes["Palmitoyl"].count("C") == 16
    assert depict_peptide("[Myristoyl]-G")["formula"] == "C16H31NO3"
    assert depict_peptide("[Palmitoyl]-G")["formula"] == "C18H35NO3"
    # 生物素前缀：(3aS,4S,6aR)，与游离生物素 C10H16N2O3S 的 CIP 集合一致
    biotin = Chem.MolFromSmiles(prefixes["Biotin"] + "O")
    assert rdMolDescriptors.CalcMolFormula(biotin) == "C10H16N2O3S"
    assert _free_acid_cips(prefixes["Biotin"]) == ["R", "S", "S"]
    bio = depict_peptide("[Biotin]-G")
    assert bio["formula"] == "C12H19N3O4S"
    assert any("(3aS,4S,6aR)" in n for n in bio["notes"])


def test_explicit_templates_have_no_unassigned_stereo() -> None:
    tpl = _tpl()
    for group in ("natural_units", "d_units"):
        for key, unit in tpl[group].items():
            assert "?" not in _free_acid_cips(unit), (group, key)
    unassigned = {
        key: sum(1 for c in _free_acid_cips(unit) if c == "?")
        for key, unit in tpl["sidechain_units"].items()
    }
    assert {k: v for k, v in unassigned.items() if v} == {"M:Oxidation": 1}


def test_template_version_and_source() -> None:
    assert re.match(r"^\d{4}-\d{2}-\d{2}\.\d+$", depiction_template_version())
    assert DEPICTION_SOURCE == "pepsynth/rules/depiction.yaml"
    assert (Path(depict.__file__).with_name("rules") / "depiction.yaml").is_file()
    res = depict_peptide("G")
    assert res["template_version"] == depiction_template_version()
    assert res["source"] == DEPICTION_SOURCE


# --------------------------------------------------------------------------
# 拼接、渲染与缓存
# --------------------------------------------------------------------------


def test_depict_peptide_renders_svg() -> None:
    res = depict_peptide("[Acetyl]-DEVD-[Amidated]")
    assert res["ok"] is True
    assert res["length"] == 4
    assert res["formula"] == "C20H31N5O11"
    assert res["mono_mass"] == pytest.approx(517.2020, abs=1e-3)
    assert res["warnings"] == []
    assert res["width"] >= 560 and res["height"] >= 280
    assert "<svg" in res["svg"] and res["svg"].rstrip().endswith("</svg>")
    mol = Chem.MolFromSmiles(res["smiles"])
    assert mol is not None
    assert rdMolDescriptors.CalcMolFormula(mol) == res["formula"]

    info = depict_peptide("M[Oxidation]GS[Phospho]G")
    assert info["length"] == 4
    assert info["formula"] == "C12H23N4O10PS"


def test_long_peptide_renders_and_cache_is_isolated() -> None:
    res = depict_peptide(LONG)
    assert res["length"] == 45
    assert res["formula"] == "C227H375N67O66S"
    assert len(res["svg"]) > 100_000
    res["warnings"].append("x")
    again = depict_peptide(LONG)
    assert "x" not in again["warnings"]
    assert again["svg"] == res["svg"]


def test_canvas_size_and_validation() -> None:
    _info, mol = build_peptide("DEVD")
    w, h = canvas_size(mol)
    assert (w, h) >= (560, 280)
    assert canvas_size(mol, 1000, 500) == (1000, 500)
    w2, h2 = canvas_size(mol, width=1000)
    assert w2 == 1000 and h2 > 0
    w3, h3 = canvas_size(mol, height=400)
    assert h3 == 400 and w3 > 0
    for bad in ({"width": 0}, {"width": -5}, {"height": 9000}):
        with pytest.raises(DepictionError, match="像素"):
            canvas_size(mol, **bad)


def test_render_png_bytes() -> None:
    _info, mol = build_peptide("DEVD")
    w, h = canvas_size(mol, 640, 320)
    png = render_structure_png(mol, w, h)
    assert png.startswith(b"\x89PNG\r\n\x1a\n")
    svg = render_structure_svg(mol, w, h)
    assert "<svg" in svg


# --------------------------------------------------------------------------
# 拒绝策略（不猜测结构）
# --------------------------------------------------------------------------


def test_refuse_formula_only_residue_lists_position() -> None:
    with pytest.raises(DepictionError) as ei:
        depict_peptide("GX[Formula:C4H7NO]")
    exc = ei.value
    assert exc.unresolved and exc.unresolved[0]["pos"] == 2
    assert exc.unresolved[0]["label"] == "X[Formula:C4H7NO]"
    assert "仅有元素组成" in exc.unresolved[0]["reason"]
    assert "位置 2" in str(exc)
    assert "不猜测结构" in str(exc)


@pytest.mark.parametrize(
    ("seq", "pos", "fragment"),
    [
        ("S[Formula:HO3P]G", 1, "仅有元素组成"),
        ("M[Trioxidation]G", 1, "未内置侧链修饰"),
        ("M[Oxidation][Methyl]G", 1, "多个修饰"),
        ("X[Aib][Oxidation]G", 1, "额外修饰"),
        ("[Dimethyl]-G", None, "未内置 N 端修饰"),
        ("[Trimethyl]-G", None, "未内置 N 端修饰"),
        ("[trifluoro]-G", None, "未内置 N 端修饰"),
        ("[Acetyl][Methyl]-G", None, "N 端有多个修饰"),
    ],
)
def test_refuse_unknown_and_excess_mods(seq: str, pos: int | None, fragment: str) -> None:
    with pytest.raises(DepictionError) as ei:
        depict_peptide(seq)
    entry = ei.value.unresolved[0]
    assert entry["pos"] == pos
    assert fragment in entry["reason"]
    if pos is not None:
        assert f"位置 {pos}" in str(ei.value)


def test_multiple_unresolved_parts_are_all_listed() -> None:
    with pytest.raises(DepictionError) as ei:
        depict_peptide("GX[Formula:C4H7NO]M[Trioxidation]")
    assert [u["pos"] for u in ei.value.unresolved] == [2, 3]
    assert [u["label"] for u in ei.value.unresolved] == ["X[Formula:C4H7NO]", "M[Trioxidation]"]


def test_rdkit_missing_degrades_honestly(monkeypatch) -> None:
    monkeypatch.setitem(sys.modules, "rdkit", None)
    with pytest.raises(DepictionError, match="RDKit 未安装"):
        depict._rdkit()

    def _boom():
        raise DepictionError("RDKit 未安装，无法渲染整肽二维结构式。安装：pip install rdkit")

    monkeypatch.setattr(depict, "_rdkit", _boom)
    st = describe_structure(parse_sequence("GGW"))
    assert st.status == "未渲染" and "RDKit 未安装" in st.reason and st.svg == ""


# --------------------------------------------------------------------------
# 报告 / JSON / 落盘
# --------------------------------------------------------------------------


def test_describe_structure_statuses() -> None:
    ok = describe_structure(parse_sequence("DEVD"))
    assert ok.status == "已渲染" and ok.svg and ok.hill_formula == "C18H28N4O11"
    assert ok.mono_mass == pytest.approx(476.1755, abs=1e-3)
    assert ok.source == DEPICTION_SOURCE and ok.template_version

    bad = describe_structure(parse_sequence("GX[Formula:C4H7NO]"))
    assert bad.status == "未渲染" and bad.svg == "" and bad.hill_formula == ""
    assert "不猜测结构" in bad.reason
    assert bad.unresolved[0]["pos"] == 2 and bad.unresolved[0]["label"] == "X[Formula:C4H7NO]"


def test_report_and_store_include_structure_asset(tmp_path: Path) -> None:
    raw = "[Acetyl]-DEVD-[Amidated]"
    report = analyze(raw, AnalysisContext(), slug="struct-demo")
    assert report.structure.status == "已渲染"
    assert report.structure.hill_formula == report.profile.formula == "C20H31N5O11"
    assert report.structure.mono_mass == pytest.approx(report.profile.mw_monoisotopic)
    assert "<svg" in report.structure.svg

    bare_json = render_json(report)
    assert bare_json["structure"]["file"] is None
    assert "svg" not in bare_json["structure"]
    assert bare_json["structure"]["status"] == "已渲染"
    bare_md = render_markdown(report)
    assert "### 1.1 二维结构式（线性前体）" in bare_md
    assert "已生成但未落盘" in bare_md
    assert "assets/v1/structure.svg" not in bare_md

    store = ReportStore(tmp_path)
    json_path, md_path = store.save(report)
    asset = json_path.parent / "assets" / "v1" / "structure.svg"
    assert asset.is_file()
    text = asset.read_text(encoding="utf-8")
    assert "<svg" in text and text.rstrip().endswith("</svg>")

    data = json.loads(json_path.read_text(encoding="utf-8"))
    assert data["structure"]["file"] == "assets/v1/structure.svg"
    assert data["structure"]["source"] == DEPICTION_SOURCE
    assert data["structure"]["smiles"] == report.structure.smiles
    assert "svg" not in data["structure"]
    md = md_path.read_text(encoding="utf-8")
    assert "![二维结构式（线性前体）](assets/v1/structure.svg)" in md
    assert "规范 SMILES" in md


def test_unrenderable_sequence_reported_not_faked(tmp_path: Path) -> None:
    report = analyze("GX[Formula:C4H7NO]", AnalysisContext(), slug="no-struct")
    assert report.structure.status == "未渲染"
    assert report.structure.unresolved[0]["pos"] == 2
    md = render_markdown(report)
    assert "二维结构式：未渲染" in md and "位置 2" in md and "assets/v1/structure.svg" not in md
    data = render_json(report)
    assert data["structure"]["file"] is None

    store = ReportStore(tmp_path)
    json_path, md_path = store.save(report)
    assert not (json_path.parent / "assets" / "v1" / "structure.svg").exists()
    assert "位置 2" in md_path.read_text(encoding="utf-8")


def test_cyclization_drawn_and_unsited_label_noted() -> None:
    report = analyze("DEVD", AnalysisContext(cyclization="head-to-tail", labels=["Biotin"]))
    st = report.structure
    assert st.status == "已渲染"
    assert st.form == "头尾成环"
    assert st.hill_formula == "C18H26N4O10"  # 线性前体 -H2O
    assert "-H2O（头尾成环）" in st.formula_delta
    assert any("头尾成环" in n and "第 1 位 D" in n for n in st.notes)
    assert any("Biotin" in n and "未指定连接位点" in n and "未体现" in n for n in st.notes)
    plain = analyze("DEVD", AnalysisContext())
    assert plain.structure.form == "线性前体" and plain.structure.formula_delta == ""
    assert plain.structure.hill_formula == "C18H28N4O11"
    assert plain.structure.formula_delta == ""


def test_options_from_context_maps_all_fields() -> None:
    ctx = AnalysisContext(
        cyclization="disulfide",
        disulfides=["1-3"],
        lactams=["2-4"],
        labels=["Biotin@N"],
        protected="fmoc-tbu",
        triazoles=["N-2"],
        thioethers=["1-5"],
    )
    assert options_from_context(ctx) == DepictOptions(
        cyclization="disulfide",
        disulfides=("1-3",),
        lactams=("2-4",),
        labels=("Biotin@N",),
        protected="fmoc-tbu",
        triazoles=("N-2",),
        thioethers=("1-5",),
    )
    assert options_from_context(AnalysisContext()) == DepictOptions()


# --------------------------------------------------------------------------
# 结构变化：头尾成环 / 二硫键 / 侧链内酰胺 / 标记 / 保护形式 / 三维构象
# --------------------------------------------------------------------------


def test_head_to_tail_cyclization_draws_ring() -> None:
    res = depict_peptide("DEVD", options=DepictOptions(cyclization="head-to-tail"))
    assert res["form"] == "头尾成环"
    assert res["formula"] == "C18H26N4O10"
    assert res["mono_mass"] == pytest.approx(458.1649, abs=1e-3)
    assert res["formula_delta"] == "-H2O（头尾成环）"
    mol = Chem.MolFromSmiles(res["smiles"])
    assert rdMolDescriptors.CalcNumRings(mol) == 1
    cooh = Chem.MolFromSmarts("[CX3](=O)[OX2H1]")
    assert len(mol.GetSubstructMatches(cooh)) == 3  # 仅剩 3 个侧链羧基，C 端已参与成环
    assert len(mol.GetSubstructMatches(Chem.MolFromSmarts("[NX3H2][CX4]"))) == 0

    ga = depict_peptide("GA", options=DepictOptions(cyclization="head-to-tail"))
    assert ga["formula"] == "C5H8N2O2"
    assert rdMolDescriptors.CalcNumRings(Chem.MolFromSmiles(ga["smiles"])) == 1
    assert any("第 1 位 G" in n and "第 2 位 A" in n for n in ga["notes"])


@pytest.mark.parametrize(
    ("seq", "opts", "fragment"),
    [
        ("G", DepictOptions(cyclization="head-to-tail"), "至少需要 2 个残基"),
        ("[Acetyl]-GA", DepictOptions(cyclization="head-to-tail"), "游离 N 端"),
        ("GA-[Amidated]", DepictOptions(cyclization="head-to-tail"), "游离羧基"),
        ("GA", DepictOptions(cyclization="head-to-tail", protected="fmoc-tbu"), "头尾成环冲突"),
        ("GA", DepictOptions(cyclization="head-to-tail", labels=("Biotin@N",)), "已参与头尾成环"),
        ("GA", DepictOptions(cyclization="lasso"), "未支持的环化方式"),
    ],
)
def test_head_to_tail_refusals(seq: str, opts: DepictOptions, fragment: str) -> None:
    with pytest.raises(DepictionError) as ei:
        depict_peptide(seq, options=opts)
    assert fragment in str(ei.value)
    assert "不猜测结构" in str(ei.value)


def test_disulfide_bonds() -> None:
    res = depict_peptide("CGC", options=DepictOptions(disulfides=("1-3",)))
    assert res["form"] == "线性前体 + 二硫键"
    assert res["formula"] == "C8H13N3O4S2"
    assert res["mono_mass"] == pytest.approx(279.0347, abs=1e-3)
    assert res["formula_delta"] == "-H2（二硫键 1-3）"
    mol = Chem.MolFromSmiles(res["smiles"])
    assert len(mol.GetSubstructMatches(Chem.MolFromSmarts("[#16]-[#16]"))) == 1
    assert any("二硫键" in n and "第 1 位 C" in n and "第 3 位 C" in n for n in res["notes"])

    two = depict_peptide("CCCC", options=DepictOptions(disulfides=("1-2", "3-4")))
    assert two["formula"] == "C12H18N4O5S4"
    assert two["formula_delta"] == "-H2（二硫键 1-2）；-H2（二硫键 3-4）"
    two_mol = Chem.MolFromSmiles(two["smiles"])
    assert len(two_mol.GetSubstructMatches(Chem.MolFromSmarts("[#16]-[#16]"))) == 2

    # D-Cys 未修饰同样可参与二硫键
    dc = depict_peptide("X[D-C]GX[D-C]", options=DepictOptions(disulfides=("1-3",)))
    assert dc["formula"] == "C8H13N3O4S2"


@pytest.mark.parametrize(
    ("seq", "disulfides", "fragment"),
    [
        ("CGC", ("1-2",), "不是未修饰的 Cys"),
        ("CGC", ("1-1",), "两个不同的 Cys"),
        ("CGC", ("1-5",), "超出序列范围"),
        ("CGC", ("a-b",), "格式应为 i-j"),
        ("CCCC", ("1-2", "1-3"), "已出现在其他二硫键配对中"),
        ("C[Carbamidomethyl]GC", ("1-3",), "不是未修饰的 Cys"),
    ],
)
def test_disulfide_refusals(seq: str, disulfides: tuple[str, ...], fragment: str) -> None:
    with pytest.raises(DepictionError) as ei:
        depict_peptide(seq, options=DepictOptions(disulfides=disulfides))
    assert fragment in str(ei.value)


def test_cyclization_hint_without_sites_only_notes() -> None:
    ss = depict_peptide("CGC", options=DepictOptions(cyclization="disulfide"))
    assert ss["form"] == "线性前体" and ss["formula_delta"] == ""
    assert any("未给出二硫键配对" in n and "未体现" in n for n in ss["notes"])
    lac = depict_peptide("KE", options=DepictOptions(cyclization="sidechain"))
    assert lac["form"] == "线性前体" and lac["formula_delta"] == ""
    assert any("未给出成环位点对" in n and "未体现" in n for n in lac["notes"])


def test_sidechain_lactam() -> None:
    res = depict_peptide("KE", options=DepictOptions(lactams=("1-2",)))
    assert res["form"] == "线性前体 + 侧链内酰胺"
    assert res["formula"] == "C11H19N3O4"
    assert res["mono_mass"] == pytest.approx(257.1376, abs=1e-3)
    assert res["formula_delta"] == "-H2O（侧链内酰胺 1-2）"
    mol = Chem.MolFromSmiles(res["smiles"])
    assert rdMolDescriptors.CalcNumRings(mol) == 1
    assert len(mol.GetSubstructMatches(Chem.MolFromSmarts("[CX3](=O)[NX3]"))) == 2  # 主链酰胺 + 侧链内酰胺
    assert len(mol.GetSubstructMatches(Chem.MolFromSmarts("[CX3](=O)[OX2H1]"))) == 1
    assert len(mol.GetSubstructMatches(Chem.MolFromSmarts("[NX3H2][CX4]"))) == 1
    assert any("侧链内酰胺" in n and "第 1 位 K" in n and "第 2 位 E" in n for n in res["notes"])

    # 配对顺序可交换（胺基残基 EK 中 K 在第 2 位）
    rev = depict_peptide("EK", options=DepictOptions(lactams=("1-2",)))
    assert rev["formula"] == "C11H19N3O4"
    assert rev["formula_delta"] == "-H2O（侧链内酰胺 2-1）"
    assert any("第 2 位 K 侧链伯胺 — 第 1 位 E 侧链羧基" in n for n in rev["notes"])

    # D-Lys / D-Glu 与 Dap/Glu 同样支持
    assert depict_peptide("X[D-K]X[D-E]", options=DepictOptions(lactams=("1-2",)))["formula"] == "C11H19N3O4"
    dap = depict_peptide("X[Dap]E", options=DepictOptions(lactams=("1-2",)))
    assert dap["formula"] == "C8H13N3O4"
    assert any("未指定手性中心" in w for w in dap["warnings"])


@pytest.mark.parametrize(
    ("seq", "lactams", "fragment"),
    [
        ("KQ", ("1-2",), "位置 1 为 K、位置 2 为 Q"),
        ("KE", ("1-1",), "两个不同的残基"),
        ("KE", ("1-5",), "超出序列范围"),
        ("KE", ("1",), "格式应为 i-j"),
        ("KEKG", ("1-2", "3-2"), "已出现在其他侧链内酰胺配对中"),
        ("K[Acetyl]E", ("1-2",), "位置 1 为 K[Acetyl]"),
    ],
)
def test_lactam_refusals(seq: str, lactams: tuple[str, ...], fragment: str) -> None:
    with pytest.raises(DepictionError) as ei:
        depict_peptide(seq, options=DepictOptions(lactams=lactams))
    assert fragment in str(ei.value)


def test_lactam_conflicts_with_label_and_protected() -> None:
    with pytest.raises(DepictionError) as ei:
        depict_peptide("KEG", options=DepictOptions(lactams=("1-2",), labels=("Biotin@K1",)))
    assert "已用于侧链内酰胺成键" in str(ei.value)
    with pytest.raises(DepictionError) as ei2:
        depict_peptide("KE", options=DepictOptions(lactams=("1-2",), protected="fmoc-tbu"))
    assert "与侧链内酰胺冲突" in str(ei2.value)


def test_site_label_acylation() -> None:
    n_lab = depict_peptide("DEVD", options=DepictOptions(labels=("Biotin@N",)))
    assert n_lab["form"] == "线性前体 + 标记/偶联物"
    assert n_lab["formula"] == "C28H42N6O13S"
    assert n_lab["mono_mass"] == pytest.approx(702.2531, abs=1e-3)
    assert n_lab["formula_delta"] == "+C10H14N2O2S（Biotin@N）"
    assert any("连接至 N 端" in n and "第 1 位 D" in n for n in n_lab["notes"])
    assert any("(3aS,4S,6aR)" in n for n in n_lab["notes"])
    mol_n = Chem.MolFromSmiles(n_lab["smiles"])
    assert len(mol_n.GetSubstructMatches(Chem.MolFromSmarts("[NX3H2][CX4]"))) == 0
    assert len(mol_n.GetSubstructMatches(Chem.MolFromSmarts("[#16]"))) == 1

    lin = depict_peptide("DEVDK")
    assert lin["formula"] == "C24H40N6O12"
    assert len(Chem.MolFromSmiles(lin["smiles"]).GetSubstructMatches(Chem.MolFromSmarts("[NX3H2][CX4]"))) == 2
    k_lab = depict_peptide("DEVDK", options=DepictOptions(labels=("Biotin@K5",)))
    assert k_lab["formula"] == "C34H54N8O14S"
    assert k_lab["formula_delta"] == "+C10H14N2O2S（Biotin@K5）"
    assert any("第 5 位 K 侧链伯胺" in n for n in k_lab["notes"])
    mol_k = Chem.MolFromSmiles(k_lab["smiles"])
    assert len(mol_k.GetSubstructMatches(Chem.MolFromSmarts("[NX3H2][CX4]"))) == 1  # 仅剩 N 端伯胺

    # 位点写法：纯位置 / D-别名前缀 / Orn / N 端 Pro（仲胺）
    assert depict_peptide("DEVDK", options=DepictOptions(labels=("Biotin@5",)))["smiles"] == k_lab["smiles"]
    assert depict_peptide("X[D-K]", options=DepictOptions(labels=("Biotin@D-K1",)))["formula"] == "C16H28N4O4S"
    assert depict_peptide("X[D-K]", options=DepictOptions(labels=("Biotin@K1",)))["formula"] == "C16H28N4O4S"
    orn = depict_peptide("X[Orn]G", options=DepictOptions(labels=("Biotin@1",)))
    assert orn["formula"] == "C17H29N5O5S"
    assert any("位置 1 Orn" in w and "未指定手性中心" in w for w in orn["warnings"])
    pro = depict_peptide("PDEVD", options=DepictOptions(labels=("Biotin@N",)))
    assert pro["formula"] == "C33H49N7O14S"


def test_unsited_label_is_only_noted() -> None:
    res = depict_peptide("DEVDK", options=DepictOptions(labels=("Biotin",)))
    assert res["form"] == "线性前体" and res["formula"] == "C24H40N6O12"
    assert res["formula_delta"] == ""
    assert any("未指定连接位点" in n and "Biotin" in n and "未体现" in n for n in res["notes"])
    same = depict_peptide("[Acetyl]-G", options=DepictOptions(labels=("Acetyl",)))
    assert same["formula"] == "C4H7NO3"
    assert any("已含同名修饰" in n for n in same["notes"])


def test_fluorescent_label_templates_match_pubchem() -> None:
    tpl = _tpl()
    labels = tpl["labels"]
    assert {"Biotin", "5-FAM", "6-FAM", "FITC", "Cy5", "DOTA", "NOTA"} <= set(labels)
    acid_patt = Chem.MolFromSmarts("[CX3](=O)[OX2H1]")
    iso_patt = Chem.MolFromSmarts("[NX2]=[CX2]=[SX1]")
    expected = {
        "5-FAM": ("carboxyl", "C21H12O7", 376.0583),
        "6-FAM": ("carboxyl", "C21H12O7", 376.0583),
        "FITC": ("isothiocyanate", "C21H11NO5S", 389.0358),
        "Cy5": ("carboxyl", "C33H40N2O8S2", 656.2226),
        "DOTA": ("carboxyl", "C16H28N4O8", 404.1907),
        "NOTA": ("carboxyl", "C12H21N3O6", 303.1430),
    }
    for name, (reactive, formula, mono) in expected.items():
        spec = labels[name]
        assert spec["reactive"] == reactive
        assert spec["source"].startswith("PubChem CID ")
        mol = Chem.MolFromSmiles(spec["smiles"])
        assert mol is not None
        assert rdMolDescriptors.CalcMolFormula(mol) == formula
        assert Descriptors.ExactMolWt(mol) == pytest.approx(mono, abs=1e-3)
    mol5 = Chem.MolFromSmiles(labels["5-FAM"]["smiles"])
    mol6 = Chem.MolFromSmiles(labels["6-FAM"]["smiles"])
    assert Chem.MolToSmiles(mol5) != Chem.MolToSmiles(mol6)
    assert len(mol5.GetSubstructMatches(acid_patt)) == 1
    assert len(mol6.GetSubstructMatches(acid_patt)) == 1
    fitc = Chem.MolFromSmiles(labels["FITC"]["smiles"])
    assert len(fitc.GetSubstructMatches(acid_patt)) == 0
    assert len(fitc.GetSubstructMatches(iso_patt)) == 1

    cy5 = Chem.MolFromSmiles(labels["Cy5"]["smiles"])
    assert len(cy5.GetSubstructMatches(acid_patt)) == 1
    assert Chem.GetFormalCharge(cy5) == 0
    assert sum(1 for a in cy5.GetAtoms() if a.GetSymbol() == "N" and a.GetFormalCharge() == 1) == 1
    assert sum(1 for a in cy5.GetAtoms() if a.GetSymbol() == "O" and a.GetFormalCharge() == -1) == 1

    for name, n_acid in (("DOTA", 4), ("NOTA", 3)):
        mol = Chem.MolFromSmiles(labels[name]["smiles"])
        matches = mol.GetSubstructMatches(acid_patt)
        assert len(matches) == n_acid
        # 各羧基对称等价：任去一个羧基 OH 所得酰基片段规范 SMILES 一致
        fragments = set()
        for _c_idx, _o_dbl, oh_idx in matches:
            rw = Chem.RWMol(mol)
            rw.RemoveAtom(oh_idx)
            frag = rw.GetMol()
            Chem.SanitizeMol(frag)
            fragments.add(Chem.MolToSmiles(frag))
        assert len(fragments) == 1


def test_acyl_carboxyl_selection_symmetry_rules() -> None:
    symmetric = Chem.MolFromSmiles("O=C(O)CCC(=O)O")
    assert symmetric is not None
    c_idx, oh_idx = depict._select_acyl_carboxyl(Chem, symmetric)
    assert symmetric.GetAtomWithIdx(c_idx).GetSymbol() == "C"
    assert symmetric.GetAtomWithIdx(oh_idx).GetSymbol() == "O"

    non_equiv = Chem.MolFromSmiles("N[C@@H](CC(=O)O)C(=O)O")
    assert non_equiv is not None
    with pytest.raises(DepictionError) as ei:
        depict._select_acyl_carboxyl(Chem, non_equiv)
    assert "多个非等价羧基" in str(ei.value)

    no_acid = Chem.MolFromSmiles("CCO")
    assert no_acid is not None
    with pytest.raises(DepictionError) as ei2:
        depict._select_acyl_carboxyl(Chem, no_acid)
    assert "不含游离羧基" in str(ei2.value)


def test_isothiocyanate_label_forms_thiourea() -> None:
    res = depict_peptide("DEVD", options=DepictOptions(labels=("FITC@N",)))
    assert res["form"] == "线性前体 + 标记/偶联物"
    assert res["formula"] == "C39H39N5O16S"
    assert res["mono_mass"] == pytest.approx(865.2113, abs=1e-3)
    assert res["formula_delta"] == "+C21H11NO5S（FITC@N）"
    assert any("硫脲键" in n and "连接至 N 端" in n and "不脱去小分子" in n for n in res["notes"])
    assert any("PubChem CID 18730" in n and "异硫氰酸酯" in n for n in res["notes"])
    mol = Chem.MolFromSmiles(res["smiles"])
    thiourea = Chem.MolFromSmarts("[NX3][CX3](=[SX1])[NX3]")
    assert len(mol.GetSubstructMatches(thiourea)) == 1
    assert len(mol.GetSubstructMatches(Chem.MolFromSmarts("[NX2]=[CX2]=[SX1]"))) == 0
    # DEVD 的 4 个游离羧基（2×Asp、Glu、C 端）未参与标记反应
    assert len(mol.GetSubstructMatches(Chem.MolFromSmarts("[CX3](=O)[OX2H1]"))) == 4

    k_lab = depict_peptide("DEVDK", options=DepictOptions(labels=("FITC@K5",)))
    assert k_lab["formula"] == "C45H51N7O17S"
    assert k_lab["mono_mass"] == pytest.approx(993.3062, abs=1e-3)
    assert k_lab["formula_delta"] == "+C21H11NO5S（FITC@K5）"
    assert any("硫脲键" in n and "连接至第 5 位 K 侧链伯胺" in n for n in k_lab["notes"])
    mol_k = Chem.MolFromSmiles(k_lab["smiles"])
    assert len(mol_k.GetSubstructMatches(thiourea)) == 1
    assert len(mol_k.GetSubstructMatches(Chem.MolFromSmarts("[NX3H2][CX4]"))) == 1  # 仅剩 N 端伯胺


def test_carboxyl_fluorophore_labels_acylate() -> None:
    fam5 = depict_peptide("DEVD", options=DepictOptions(labels=("5-FAM@N",)))
    assert fam5["form"] == "线性前体 + 标记/偶联物"
    assert fam5["formula"] == "C39H38N4O17"
    assert fam5["mono_mass"] == pytest.approx(834.2232, abs=1e-3)
    assert fam5["formula_delta"] == "+C21H10O6（5-FAM@N）"
    assert any("酰胺键" in n and "连接至 N 端" in n and "脱去 H2O" in n for n in fam5["notes"])
    assert any("PubChem CID 123755" in n for n in fam5["notes"])
    mol5 = Chem.MolFromSmiles(fam5["smiles"])
    # 5-FAM 的羧基已成酰胺；DEVD 的 4 个游离羧基未参与反应
    assert len(mol5.GetSubstructMatches(Chem.MolFromSmarts("[CX3](=O)[OX2H1]"))) == 4
    assert len(mol5.GetSubstructMatches(Chem.MolFromSmarts("[NX2]=[CX2]=[SX1]"))) == 0

    fam6 = depict_peptide("DEVDK", options=DepictOptions(labels=("6-FAM@K5",)))
    assert fam6["formula"] == "C45H50N6O18"
    assert fam6["mono_mass"] == pytest.approx(962.3182, abs=1e-3)
    assert fam6["formula_delta"] == "+C21H10O6（6-FAM@K5）"
    assert any("酰胺键" in n and "连接至第 5 位 K 侧链伯胺" in n for n in fam6["notes"])
    assert any("PubChem CID 76806" in n for n in fam6["notes"])
    mol6 = Chem.MolFromSmiles(fam6["smiles"])
    assert len(mol6.GetSubstructMatches(Chem.MolFromSmarts("[CX3](=O)[OX2H1]"))) == 4
    assert len(mol6.GetSubstructMatches(Chem.MolFromSmarts("[NX3H2][CX4]"))) == 1  # 仅剩 N 端伯胺

    both = depict_peptide("KDEVD", options=DepictOptions(labels=("5-FAM@K1", "6-FAM@N")))
    assert both["formula"] == "C66H60N6O24"
    assert both["formula_delta"] == "+C21H10O6（5-FAM@K1）；+C21H10O6（6-FAM@N）"
    assert any("连接至第 1 位 K 侧链伯胺" in n for n in both["notes"])
    assert any("连接至 N 端" in n for n in both["notes"])


def test_cy5_dota_nota_labels_acylate_at_primary_amines() -> None:
    acid_patt = Chem.MolFromSmarts("[CX3](=O)[OX2H1]")
    amide_patt = Chem.MolFromSmarts("[CX3](=O)[NX3]")
    cy5 = depict_peptide("DEVD", options=DepictOptions(labels=("Cy5@N",)))
    assert cy5["form"] == "线性前体 + 标记/偶联物"
    assert cy5["formula"] == "C51H66N6O18S2"
    assert cy5["mono_mass"] == pytest.approx(1114.3875, abs=1e-3)
    assert cy5["formula_delta"] == "+C33H38N2O7S2（Cy5@N）"
    assert any("酰胺键" in n and "连接至 N 端" in n and "脱去 H2O" in n for n in cy5["notes"])
    assert any("PubChem CID 17758493" in n and "内盐" in n for n in cy5["notes"])
    mol_cy5 = Chem.MolFromSmiles(cy5["smiles"])
    # Cy5 的己酸端羧基已成酰胺；DEVD 的 4 个游离羧基未参与反应；内盐 N+/O- 电荷保留
    assert len(mol_cy5.GetSubstructMatches(acid_patt)) == 4
    assert len(mol_cy5.GetSubstructMatches(amide_patt)) == 4
    assert sum(1 for a in mol_cy5.GetAtoms() if a.GetSymbol() == "N" and a.GetFormalCharge() == 1) == 1
    assert sum(1 for a in mol_cy5.GetAtoms() if a.GetSymbol() == "O" and a.GetFormalCharge() == -1) == 1
    assert Chem.GetFormalCharge(mol_cy5) == 0
    assert len(mol_cy5.GetSubstructMatches(Chem.MolFromSmarts("[NX3H2][CX4]"))) == 0

    dota = depict_peptide("DEVDK", options=DepictOptions(labels=("DOTA@K5",)))
    assert dota["formula"] == "C40H66N10O19"
    assert dota["mono_mass"] == pytest.approx(990.4506, abs=1e-3)
    assert dota["formula_delta"] == "+C16H26N4O7（DOTA@K5）"
    assert any("酰胺键" in n and "连接至第 5 位 K 侧链伯胺" in n for n in dota["notes"])
    assert any("PubChem CID 121841" in n and "对称等价" in n and "不体现金属离子配位" in n for n in dota["notes"])
    mol_dota = Chem.MolFromSmiles(dota["smiles"])
    # DOTA 4 个羧基中 1 个成酰胺、3 个游离；DEVDK 4 个游离羧基未参与反应 → 共 7 个游离羧基
    assert len(mol_dota.GetSubstructMatches(acid_patt)) == 7
    assert len(mol_dota.GetSubstructMatches(Chem.MolFromSmarts("[NX3H2][CX4]"))) == 1  # 仅剩 N 端伯胺

    nota = depict_peptide("DEVD", options=DepictOptions(labels=("NOTA@N",)))
    assert nota["formula"] == "C30H47N7O16"
    assert nota["mono_mass"] == pytest.approx(761.3079, abs=1e-3)
    assert nota["formula_delta"] == "+C12H19N3O5（NOTA@N）"
    assert any("PubChem CID 124326" in n and "不体现金属离子配位" in n for n in nota["notes"])
    mol_nota = Chem.MolFromSmiles(nota["smiles"])
    # NOTA 3 个羧基中 1 个成酰胺、2 个游离；DEVD 4 个游离羧基 → 共 6 个
    assert len(mol_nota.GetSubstructMatches(acid_patt)) == 6
    assert len(mol_nota.GetSubstructMatches(Chem.MolFromSmarts("[NX3H2][CX4]"))) == 0

    combo = depict_peptide("KDEVD", options=DepictOptions(labels=("DOTA@K1", "NOTA@N")))
    assert combo["formula"] == "C52H85N13O24"
    assert combo["formula_delta"] == "+C16H26N4O7（DOTA@K1）；+C12H19N3O5（NOTA@N）"
    assert any("连接至第 1 位 K 侧链伯胺" in n for n in combo["notes"])
    assert any("连接至 N 端" in n for n in combo["notes"])
    mol_combo = Chem.MolFromSmiles(combo["smiles"])
    # DEVDK 4 + DOTA 游离 3 + NOTA 游离 2 = 9 个游离羧基；两个伯胺均被酰化
    assert len(mol_combo.GetSubstructMatches(acid_patt)) == 9
    assert len(mol_combo.GetSubstructMatches(Chem.MolFromSmarts("[NX3H2][CX4]"))) == 0


@pytest.mark.parametrize(
    ("seq", "labels", "fragment"),
    [
        ("DEVD", ("PEG@N",), "未内置标记/偶联物 PEG"),
        ("DEVD", ("@N",), "名称不能为空"),
        ("DEVD", ("Biotin@",), "未指定 Biotin 的连接位点"),
        ("DEVD", ("Biotin@X",), "无法识别的连接位点"),
        ("DEVD", ("Biotin@N1",), "位点前缀 N 与第 1 位残基 D 不符"),
        ("DEVD", ("Biotin@9",), "超出序列范围"),
        ("DEVD", ("Biotin@K4",), "位点前缀 K 与第 4 位残基 D 不符"),
        ("DEVD", ("Biotin@4",), "没有可用的侧链伯胺连接位点"),
        ("K[Acetyl]G", ("Biotin@K1",), "带修饰"),
        ("[Acetyl]-K", ("Biotin@N",), "N 端已有修饰"),
        ("KK", ("Biotin@K1", "Biotin@K1"), "已有其他标记"),
        ("KK", ("Biotin@N", "Biotin@N"), "N 端已有其他标记"),
    ],
)
def test_label_refusals(seq: str, labels: tuple[str, ...], fragment: str) -> None:
    with pytest.raises(DepictionError) as ei:
        depict_peptide(seq, options=DepictOptions(labels=labels))
    assert fragment in str(ei.value)


def test_protected_form_templates_match_group_nets() -> None:
    tpl = _tpl()
    forms = depict._expanded_protected_forms(tpl)
    assert set(forms) == {
        "fmoc-tbu", "fmoc-tbu-pmc", "fmoc-tbu-acm", "boc-bzl",
        "fmoc-tbu-mtt", "fmoc-tbu-alloc", "fmoc-tbu-ivdde", "fmoc-tbu-dde",
        "fmoc-tbu-mob", "fmoc-tbu-stbu", "fmoc-tbu-mmt", "fmoc-tbu-bom", "fmoc-tbu-mts", "fmoc-tbu-mtr",
        "boc-bzl-nitro", "boc-bzl-z", "boc-bzl-mob",
    }
    for name, pform in forms.items():
        assert pform["nterm_group"] in pform["groups"], name
        base_sets = [
            (tpl["natural_units"], pform["natural_units"], pform["natural_groups"]),
            (tpl["d_units"], pform["d_units"], pform["d_groups"]),
            (tpl["alias_units"], pform["alias_units"], pform["alias_groups"]),
        ]
        for base, prot, mapping in base_sets:
            assert set(prot) == set(base), name
            assert set(mapping) <= set(prot), name
            for key in base:
                b = _parse_formula(rdMolDescriptors.CalcMolFormula(Chem.MolFromSmiles(base[key] + "O")))
                p = _parse_formula(rdMolDescriptors.CalcMolFormula(Chem.MolFromSmiles(prot[key] + "O")))
                expected = dict(b)
                if key in mapping:
                    assert mapping[key] in pform["groups"], (name, key, mapping[key])
                    for sym, n in _parse_formula(pform["groups"][mapping[key]]).items():
                        expected[sym] = expected.get(sym, 0) + n
                assert {k: v for k, v in p.items() if v} == {k: v for k, v in expected.items() if v}, (name, key)
        # 保护单元手性：天然 L / D-型翻转与游离单元一致
        for aa, unit in pform["natural_units"].items():
            if aa == "G":
                continue
            assert _alpha_cip(unit) == ("R" if aa == "C" else "S"), (name, aa)
            assert _alpha_cip(pform["d_units"][aa]) == ("S" if aa == "C" else "R"), (name, aa)
    # fmoc-tbu 的单残基取代变体：只替换一个侧链保护基，其余保护单元与基团映射与 fmoc-tbu 相同
    base = forms["fmoc-tbu"]
    for name, side, grp, grp_formula in (
        ("fmoc-tbu-pmc", "R", "Pmc", "C14H18O3S"),
        ("fmoc-tbu-acm", "C", "Acm", "C3H5NO"),
    ):
        v = forms[name]
        assert v["nterm_prefix"] == base["nterm_prefix"]
        assert v["nterm_group"] == base["nterm_group"]
        assert v["cterm_suffix"] == base["cterm_suffix"]
        for sec, mkey in (
            ("natural_units", "natural_groups"),
            ("d_units", "d_groups"),
            ("alias_units", "alias_groups"),
        ):
            assert set(v[sec]) == set(base[sec]), (name, sec)
            assert set(v[mkey]) == set(base[mkey]), (name, mkey)
            for aa in base[sec]:
                if aa == side:
                    assert v[mkey][aa] == grp and v[sec][aa] != base[sec][aa], (name, sec, aa)
                else:
                    assert v[sec][aa] == base[sec][aa], (name, sec, aa)
                    assert v[mkey].get(aa) == base[mkey].get(aa), (name, mkey, aa)
        old_grp = base["natural_groups"][side]
        remaining = {
            g
            for m in (v["natural_groups"], v["d_groups"], v["alias_groups"])
            for g in m.values()
        }
        expected_groups = (set(base["groups"]) - {old_grp}) | {grp}
        if old_grp in remaining:
            expected_groups.add(old_grp)
        assert set(v["groups"]) == expected_groups
        assert v["groups"][grp] == grp_formula
    # boc-bzl：N 端 Boc；侧链保护映射与未保护残基
    boc = forms["boc-bzl"]
    assert boc["nterm_group"] == "Boc" and boc["nterm_prefix"] == "O=C(OC(C)(C)C)"
    assert set(boc["groups"]) == {"Boc", "OBzl", "Bzl", "2-BrZ", "Acm", "2-ClZ", "Tos", "DNP", "For"}
    assert boc["natural_groups"] == {
        "S": "Bzl", "T": "Bzl", "C": "Acm", "D": "OBzl", "E": "OBzl",
        "K": "2-ClZ", "R": "Tos", "H": "DNP", "Y": "2-BrZ", "W": "For",
    }
    assert boc["d_groups"] == boc["natural_groups"]
    assert boc["alias_groups"] == {"Orn": "2-ClZ", "Dab": "2-ClZ", "Dap": "2-ClZ"}
    # 标记/偶联物 Biotin 游离酸与 N 端前缀同一构型
    prefixes = tpl["nterm_prefixes"]
    assert Chem.MolToSmiles(Chem.MolFromSmiles(tpl["labels"]["Biotin"])) == Chem.MolToSmiles(
        Chem.MolFromSmiles(prefixes["Biotin"] + "O")
    )


def test_protected_form_renders_known_building_blocks() -> None:
    opts = DepictOptions(protected="fmoc-tbu")
    g = depict_peptide("G", options=opts)
    assert g["form"] == "Fmoc/tBu 保护形式"
    assert g["formula"] == "C17H15NO4"  # Fmoc-Gly-OH
    assert g["formula_delta"] == "+C15H10O2（Fmoc/tBu 保护形式）"
    k = depict_peptide("K", options=opts)
    assert k["formula"] == "C26H32N2O6"  # Fmoc-Lys(Boc)-OH
    assert k["formula_delta"] == "+C20H18O4（Fmoc/tBu 保护形式）"
    r = depict_peptide("R", options=opts)
    assert r["formula"] == "C34H40N4O7S"  # Fmoc-Arg(Pbf)-OH
    assert any("仅表示保护前体结构" in n for n in r["notes"])
    assert any("Nτ-Trt" in n for n in r["notes"])
    h = depict_peptide("H", options=opts)
    assert h["formula"] == "C40H33N3O4"  # Fmoc-His(Trt)-OH

    chain = depict_peptide("DEVDKCR", options=opts)
    lin = depict_peptide("DEVDKCR")
    # Fmoc + D×2/E OtBu + K Boc + C Trt + R Pbf = C64H72O7S
    assert chain["formula_delta"] == "+C64H72O7S（Fmoc/tBu 保护形式）"
    assert chain["formula"] == "C97H129N11O21S2"
    assert chain["mono_mass"] == pytest.approx(1847.8806, abs=1e-3)
    assert chain["smiles"] != lin["smiles"]
    assert chain["avg_mass"] > lin["avg_mass"]

    # 非天然别名侧链保护（Orn→Boc）与未指定手性告警
    orn = depict_peptide("X[Orn]G", options=opts)
    assert orn["formula"] == "C27H33N3O7"
    assert any("位置 1 Orn" in w and "未指定手性中心" in w for w in orn["warnings"])
    # 保护形式下仍允许 C 端修饰；--protected none 与默认一致
    amide = depict_peptide("DEVDK-[Amidated]", options=opts)
    assert amide["formula"] == "C56H83N7O15"
    assert amide["formula_delta"] == "+C32H42O4（Fmoc/tBu 保护形式）"
    assert depict_peptide("G", options=DepictOptions(protected="none"))["smiles"] == depict_peptide("G")["smiles"]


def test_protected_form_pmc_variant() -> None:
    opts = DepictOptions(protected="fmoc-tbu-pmc")
    r = depict_peptide("R", options=opts)
    assert r["form"] == "Fmoc/tBu-Pmc 保护形式"
    assert r["formula"] == "C35H42N4O7S"  # Fmoc-Arg(Pmc)-OH
    assert r["formula_delta"] == "+C29H28O5S（Fmoc/tBu-Pmc 保护形式）"
    assert r["mono_mass"] == pytest.approx(662.2774, abs=1e-3)
    assert any("Pmc" in n and "C14H18O3S" in n for n in r["notes"])
    assert any("arg_sulfonyl_transfer" in n for n in r["notes"])
    # 其余残基与 fmoc-tbu 相同（Cys 仍是 Trt）
    assert depict_peptide("C", options=opts)["formula"] == "C37H31NO4S"
    assert depict_peptide("K", options=opts)["formula"] == "C26H32N2O6"
    chain = depict_peptide("DEVDKCR", options=opts)
    assert chain["formula_delta"] == "+C65H74O7S（Fmoc/tBu-Pmc 保护形式）"
    assert chain["formula"] == "C98H131N11O21S2"
    assert chain["mono_mass"] == pytest.approx(1861.8962, abs=1e-3)


def test_protected_form_acm_variant() -> None:
    opts = DepictOptions(protected="fmoc-tbu-acm")
    c = depict_peptide("C", options=opts)
    assert c["form"] == "Fmoc/tBu-Cys(Acm) 保护形式"
    assert c["formula"] == "C21H22N2O5S"  # Fmoc-Cys(Acm)-OH
    assert c["formula_delta"] == "+C18H15NO3（Fmoc/tBu-Cys(Acm) 保护形式）"
    assert c["mono_mass"] == pytest.approx(414.1249, abs=1e-3)
    assert any("Acm" in n and "乙酰氨甲基" in n for n in c["notes"])
    # 其余残基与 fmoc-tbu 相同（Arg 仍是 Pbf，His 仍是 Trt）
    assert depict_peptide("R", options=opts)["formula"] == "C34H40N4O7S"
    assert depict_peptide("H", options=opts)["formula"] == "C40H33N3O4"
    chain = depict_peptide("DEVDKCR", options=opts)
    assert chain["formula_delta"] == "+C48H63NO8S（Fmoc/tBu-Cys(Acm) 保护形式）"
    assert chain["formula"] == "C81H120N12O22S2"
    assert chain["mono_mass"] == pytest.approx(1676.8082, abs=1e-3)


def test_protected_form_boc_bzl_building_blocks() -> None:
    opts = DepictOptions(protected="boc-bzl")
    g = depict_peptide("G", options=opts)
    assert g["form"] == "Boc/Bzl 保护形式"
    assert g["formula"] == "C7H13NO4"  # Boc-Gly-OH
    assert g["formula_delta"] == "+C5H8O2（Boc/Bzl 保护形式）"
    assert g["mono_mass"] == pytest.approx(175.0845, abs=1e-3)
    # 已知保护氨基酸：分子式与 PubChem 参考条目一致
    building_blocks = {
        "K": "C19H27ClN2O6",   # Boc-Lys(2-ClZ)-OH
        "R": "C18H28N4O6S",    # Boc-Arg(Tos)-OH
        "H": "C17H19N5O8",     # Boc-His(DNP)-OH
        "C": "C11H20N2O5S",    # Boc-Cys(Acm)-OH
        "Y": "C22H24BrNO7",    # Boc-Tyr(2-BrZ)-OH
        "D": "C16H21NO6",      # Boc-Asp(OBzl)-OH
        "S": "C15H21NO5",      # Boc-Ser(Bzl)-OH
        "W": "C17H20N2O5",     # Boc-Trp(For)-OH
    }
    for seq, formula in building_blocks.items():
        assert depict_peptide(seq, options=opts)["formula"] == formula, seq
    # Asn/Gln 侧链不保护，仅 N 端 Boc
    assert depict_peptide("N", options=opts)["formula"] == "C9H16N2O5"
    assert depict_peptide("Q", options=opts)["formula"] == "C10H18N2O5"
    assert any("Nτ-DNP" in n for n in depict_peptide("H", options=opts)["notes"])
    # 链、非天然别名 Orn→2-ClZ 与 C 端修饰
    chain = depict_peptide("DEVDKCR", options=opts)
    assert chain["formula_delta"] == "+C44H42ClNO7S（Boc/Bzl 保护形式）"
    assert chain["formula"] == "C77H99ClN12O21S2"
    assert chain["mono_mass"] == pytest.approx(1626.6178, abs=1e-3)
    orn = depict_peptide("X[Orn]G", options=opts)
    assert orn["formula"] == "C20H28ClN3O7"
    assert any("位置 1 Orn" in w and "未指定手性中心" in w for w in orn["warnings"])
    amide = depict_peptide("DEVDK-[Amidated]", options=opts)
    assert amide["formula"] == "C58H72ClN7O15"
    assert amide["formula_delta"] == "+C34H31ClO4（Boc/Bzl 保护形式）"


@pytest.mark.parametrize(
    ("seq", "opts", "fragment"),
    [
        ("G", DepictOptions(protected="boc"), "未内置保护形式 boc"),
        ("G", DepictOptions(protected="pmc"), "未内置保护形式 pmc"),
        ("[Acetyl]-G", DepictOptions(protected="fmoc-tbu"), "与 N 端修饰冲突"),
        ("[Acetyl]-G", DepictOptions(protected="boc-bzl"), "与 N 端修饰冲突"),
        ("GA", DepictOptions(protected="boc-bzl", cyclization="head-to-tail"), "头尾成环冲突"),
        ("CGC", DepictOptions(protected="fmoc-tbu", disulfides=("1-3",)), "与二硫键冲突"),
        ("CGC", DepictOptions(protected="fmoc-tbu-acm", disulfides=("1-3",)), "与二硫键冲突"),
        ("DEVD", DepictOptions(protected="fmoc-tbu", labels=("Biotin@N",)), "与位点标记冲突"),
        ("DEVD", DepictOptions(protected="fmoc-tbu-pmc", labels=("Biotin@N",)), "与位点标记冲突"),
        ("KE", DepictOptions(protected="boc-bzl", lactams=("1-2",)), "与侧链内酰胺冲突"),
        ("S[Phospho]G", DepictOptions(protected="fmoc-tbu"), "未内置侧链修饰 S[Phospho] 的保护模板"),
        ("S[Phospho]G", DepictOptions(protected="boc-bzl"), "未内置侧链修饰 S[Phospho] 的保护模板"),
        ("K[Acetyl]G", DepictOptions(protected="fmoc-tbu"), "未内置侧链修饰 K[Acetyl] 的保护模板"),
        ("X[Aib][Oxidation]G", DepictOptions(protected="fmoc-tbu"), "加额外修饰"),
    ],
)
def test_protected_form_refusals(seq: str, opts: DepictOptions, fragment: str) -> None:
    with pytest.raises(DepictionError) as ei:
        depict_peptide(seq, options=opts)
    assert fragment in str(ei.value)


def test_conformer_3d_generation() -> None:
    assert "conformer" not in depict_peptide("GA")
    res = depict_peptide("GA", conformer_3d=True)
    cf = res["conformer"]
    assert cf["status"] == "已生成"
    assert "ETKDGv3" in cf["method"] and ("MMFF94" in cf["method"] or "UFF" in cf["method"])
    assert cf["seed"] == CONFORMER_SEED == 0xF00D
    assert cf["atoms"] == 20  # GA：C5H10N2O3 加氢后 20 原子
    assert isinstance(cf["energy_kcal_mol"], float)
    assert "单一低能构象" in cf["note"]
    assert res["sdf"].rstrip().endswith("$$$$")
    mol = Chem.MolFromMolBlock(res["sdf"])
    assert mol is not None and mol.GetNumConformers() == 1
    conf = mol.GetConformer()
    assert conf.Is3D()
    assert any(abs(conf.GetAtomPosition(i).z) > 1e-3 for i in range(mol.GetNumAtoms()))
    assert mol.GetProp("_Name") == res["proforma"]

    # 成环 + 二硫键结构同样可生成三维构象
    ring = depict_peptide("CGC", options=DepictOptions(disulfides=("1-3",)), conformer_3d=True)
    assert ring["conformer"]["status"] == "已生成"
    ring_mol = Chem.MolFromMolBlock(ring["sdf"])
    assert ring_mol is not None and len(ring_mol.GetSubstructMatches(Chem.MolFromSmarts("[#16]-[#16]"))) == 1


def test_conformer_failure_is_reported_honestly(monkeypatch) -> None:
    from rdkit.Chem import AllChem

    monkeypatch.setattr(AllChem, "EmbedMolecule", lambda *a, **k: -1)
    _info, mol = build_peptide("GA")
    meta, sdf = build_conformer(mol, name="GA")
    assert meta["status"] == "未生成" and sdf == ""
    assert "嵌入失败" in meta["note"]
    res = depict_peptide("GA", conformer_3d=True)
    assert res["conformer"]["status"] == "未生成" and res["sdf"] == ""
    assert "<svg" in res["svg"]  # 三维失败不影响二维渲染


def test_conformer_ensemble_generation() -> None:
    res = depict_peptide("GA", conformer_3d=True, conformer_ensemble=6)
    cf = res["conformer"]
    assert cf["status"] == "已生成"
    assert "构象系综" in cf["method"] and cf["seed"] == CONFORMER_SEED
    assert cf["atoms"] == 20
    ens = cf["ensemble"]
    assert ens["requested"] == 6 and ens["embedded"] == 6
    assert 1 <= ens["kept"] <= 6
    assert ens["rmsd_threshold_angstrom"] == 0.5
    energies = ens["energies_kcal_mol"]
    assert len(energies) == ens["kept"]
    assert energies == sorted(energies)
    assert cf["energy_kcal_mol"] == pytest.approx(min(energies))
    assert ens["energy_max_kcal_mol"] == pytest.approx(max(energies))
    assert "去重保留" in cf["note"] and "有限采样" in cf["note"] and "Boltzmann" in cf["note"]
    records = [b for b in res["sdf"].split("$$$$\n") if b.strip()]
    assert len(records) == ens["kept"]
    for idx, block in enumerate(records, 1):
        mol = Chem.MolFromMolBlock(block, removeHs=False)
        assert mol is not None and mol.GetNumConformers() == 1 and mol.GetConformer().Is3D()
        assert mol.GetProp("_Name").startswith(f"{res['proforma']} conf {idx}/{ens['kept']}")

    # 显式系综数量隐含三维构象；默认仍是单一构象
    implied = depict_peptide("GA", conformer_ensemble=3)
    assert implied["conformer"]["status"] == "已生成"
    assert implied["conformer"]["ensemble"]["requested"] == 3
    single = depict_peptide("GA", conformer_3d=True)
    assert "ensemble" not in single["conformer"] and "单一低能构象" in single["conformer"]["note"]


def test_conformer_ensemble_rmsd_pruning(monkeypatch) -> None:
    from rdkit.Chem import AllChem

    _info, mol = build_peptide("GA")
    monkeypatch.setattr(AllChem, "GetConformerRMS", lambda *a, **k: 0.1)
    meta, sdf = build_conformer(mol, name="GA", ensemble=5)
    assert meta["status"] == "已生成"
    assert meta["ensemble"]["requested"] == 5 and meta["ensemble"]["embedded"] == 5
    assert meta["ensemble"]["kept"] == 1 and sdf.count("$$$$") == 1
    assert meta["energy_kcal_mol"] == pytest.approx(min(meta["ensemble"]["energies_kcal_mol"]))
    monkeypatch.setattr(AllChem, "GetConformerRMS", lambda *a, **k: 1.0)
    meta2, sdf2 = build_conformer(mol, name="GA", ensemble=5)
    assert meta2["ensemble"]["kept"] == 5 and sdf2.count("$$$$") == 5


def test_conformer_ensemble_failure_is_reported_honestly(monkeypatch) -> None:
    from rdkit.Chem import AllChem

    monkeypatch.setattr(AllChem, "EmbedMultipleConfs", lambda *a, **k: [])
    _info, mol = build_peptide("GA")
    meta, sdf = build_conformer(mol, name="GA", ensemble=4)
    assert meta["status"] == "未生成" and sdf == ""
    assert "嵌入失败" in meta["note"]
    assert meta["ensemble"]["requested"] == 4
    assert meta["ensemble"]["embedded"] == 0 and meta["ensemble"]["kept"] == 0
    res = depict_peptide("GA", conformer_ensemble=4)
    assert res["conformer"]["status"] == "未生成" and res["sdf"] == "" and "<svg" in res["svg"]


@pytest.mark.parametrize("bad", [0, 21, -1, 2.5, "x", True])
def test_conformer_ensemble_rejects_invalid_counts(bad) -> None:
    with pytest.raises(DepictionError) as ei:
        depict_peptide("GA", conformer_ensemble=bad)
    assert "构象系综数量须为 1–20 的整数" in str(ei.value)
    with pytest.raises(DepictionError):
        describe_structure(parse_sequence("GA"), conformer_ensemble=bad)
    _info, mol = build_peptide("GA")
    with pytest.raises(DepictionError):
        build_conformer(mol, ensemble=bad)


def test_report_markdown_and_json_for_modified_structure(tmp_path: Path) -> None:
    report = analyze(
        "KECC",
        AnalysisContext(lactams=["1-2"], disulfides=["3-4"], labels=["Biotin@N"]),
        slug="mod-struct",
    )
    st = report.structure
    assert st.status == "已渲染"
    assert st.form == "线性前体 + 二硫键 + 侧链内酰胺 + 标记/偶联物"
    assert st.hill_formula == "C27H41N7O8S3"
    assert st.formula_delta == "-H2（二硫键 3-4）；-H2O（侧链内酰胺 1-2）；+C10H14N2O2S（Biotin@N）"
    md = render_markdown(report)
    assert f"### 1.1 二维结构式（{st.form}）" in md
    assert f"![二维结构式（{st.form}）](assets/v1/structure.svg)" not in md  # 未落盘时没有图片路径
    assert "与「第 1 节线性前体档案 + 结构变化（" in md
    assert "-H2（二硫键 3-4）" in md and "（Biotin@N）" in md
    bare = render_json(report)
    assert bare["structure"]["form"] == st.form
    assert bare["structure"]["formula_delta"] == st.formula_delta
    assert bare["structure"]["conformer"] is None
    assert bare["structure"]["file"] is None and bare["structure"]["sdf_file"] is None
    assert "sdf" not in bare["structure"]
    store = ReportStore(tmp_path)
    json_path, md_path = store.save(report)
    data = json.loads(json_path.read_text(encoding="utf-8"))
    assert data["structure"]["file"] == "assets/v1/structure.svg"
    assert data["structure"]["sdf_file"] is None
    assert data["structure"]["form"] == st.form
    assert (json_path.parent / "assets" / "v1" / "structure.svg").is_file()
    assert not (json_path.parent / "assets" / "v1" / "structure_3d.sdf").exists()
    saved_md = md_path.read_text(encoding="utf-8")
    assert f"![二维结构式（{st.form}）](assets/v1/structure.svg)" in saved_md


def test_report_protected_form_heading_and_notes() -> None:
    report = analyze("DEVD", AnalysisContext(protected="fmoc-tbu"), slug="prot-demo")
    st = report.structure
    assert st.status == "已渲染" and st.form == "Fmoc/tBu 保护形式"
    assert st.hill_formula == "C45H62N4O13"
    assert st.formula_delta == "+C27H34O2（Fmoc/tBu 保护形式）"
    md = render_markdown(report)
    assert "### 1.1 二维结构式（Fmoc/tBu 保护形式）" in md
    assert "结构形式：Fmoc/tBu 保护形式" in md
    assert "仅表示保护前体结构" in md
    data = render_json(report)
    assert data["structure"]["form"] == "Fmoc/tBu 保护形式"
    assert data["structure"]["formula_delta"] == st.formula_delta

    pmc_report = analyze("DEVD", AnalysisContext(protected="fmoc-tbu-pmc"), slug="prot-pmc-demo")
    assert pmc_report.structure.status == "已渲染"
    assert pmc_report.structure.form == "Fmoc/tBu-Pmc 保护形式"
    assert pmc_report.structure.hill_formula == "C45H62N4O13"
    assert "结构形式：Fmoc/tBu-Pmc 保护形式" in render_markdown(pmc_report)


def test_report_reflects_structure_option_refusal() -> None:
    report = analyze(
        "DEVD",
        AnalysisContext(cyclization="head-to-tail", labels=["Biotin@N"]),
        slug="bad-combo",
    )
    st = report.structure
    assert st.status == "未渲染"
    assert any(u["label"] == "Biotin@N" and "头尾成环" in u["reason"] for u in st.unresolved)
    md = render_markdown(report)
    assert "二维结构式：未渲染" in md and "`Biotin@N`：" in md
    data = render_json(report)
    assert data["structure"]["file"] is None and data["structure"]["sdf_file"] is None


def test_report_and_store_include_3d_conformer(tmp_path: Path) -> None:
    report = analyze("GA", AnalysisContext(), slug="conf-demo", conformer_3d=True)
    st = report.structure
    assert st.status == "已渲染" and st.conformer and st.conformer["status"] == "已生成"
    assert st.sdf.rstrip().endswith("$$$$")
    bare_md = render_markdown(report)
    assert "三维构象：已生成" in bare_md and "已生成但未落盘" in bare_md
    assert "SDF 文件：[assets/v1/structure_3d.sdf]" not in bare_md
    bare = render_json(report)
    assert bare["structure"]["conformer"]["status"] == "已生成"
    assert bare["structure"]["sdf_file"] is None and "sdf" not in bare["structure"]
    store = ReportStore(tmp_path)
    json_path, md_path = store.save(report)
    sdf_path = json_path.parent / "assets" / "v1" / "structure_3d.sdf"
    assert sdf_path.is_file()
    assert sdf_path.read_text(encoding="utf-8").rstrip().endswith("$$$$")
    data = json.loads(json_path.read_text(encoding="utf-8"))
    assert data["structure"]["sdf_file"] == "assets/v1/structure_3d.sdf"
    assert data["structure"]["file"] == "assets/v1/structure.svg"
    assert "sdf" not in data["structure"]
    md = md_path.read_text(encoding="utf-8")
    assert "三维构象：已生成" in md
    assert "SDF 文件：[assets/v1/structure_3d.sdf](assets/v1/structure_3d.sdf)" in md


def test_conformer_not_generated_for_unrenderable() -> None:
    st = describe_structure(parse_sequence("GX[Formula:C4H7NO]"), conformer_3d=True)
    assert st.status == "未渲染" and st.conformer is None and st.sdf == ""


def test_report_and_store_include_conformer_ensemble(tmp_path: Path) -> None:
    report = analyze("GA", AnalysisContext(), slug="ens-demo", conformer_ensemble=4)
    st = report.structure
    assert st.status == "已渲染" and st.conformer and st.conformer["status"] == "已生成"
    assert st.conformer["ensemble"]["requested"] == 4
    md = render_markdown(report)
    assert "三维构象：已生成" in md and "最低能量" in md and "构象系综" in md
    bare = render_json(report)
    assert bare["structure"]["conformer"]["ensemble"]["requested"] == 4
    assert bare["structure"]["sdf_file"] is None
    store = ReportStore(tmp_path)
    json_path, _md_path = store.save(report)
    data = json.loads(json_path.read_text(encoding="utf-8"))
    assert data["structure"]["sdf_file"] == "assets/v1/structure_3d.sdf"
    sdf_text = (json_path.parent / "assets" / "v1" / "structure_3d.sdf").read_text(encoding="utf-8")
    assert sdf_text.count("$$$$") == data["structure"]["conformer"]["ensemble"]["kept"]


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------


def test_cli_depict_files_json_and_stdout(tmp_path: Path, capsys) -> None:
    svg = tmp_path / "out" / "devd.svg"
    png = tmp_path / "out" / "devd.png"
    code = main(["depict", "[Acetyl]-DEVD-[Amidated]", "--svg", str(svg), "--png", str(png), "--json"])
    assert code == 0
    data = json.loads(capsys.readouterr().out)
    assert data["formula"] == "C20H31N5O11"
    assert data["length"] == 4
    assert data["svg_file"] == str(svg) and data["png_file"] == str(png)
    assert data["width"] >= 560 and "svg" not in data
    assert "<svg" in svg.read_text(encoding="utf-8")
    assert png.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")

    text_svg = tmp_path / "text.svg"
    assert main(["depict", "G", "--svg", str(text_svg)]) == 0
    out = capsys.readouterr().out
    assert "序列" in out and "分子式" in out and "SMILES" in out and str(text_svg) in out
    assert text_svg.is_file()

    assert main(["depict", "G"]) == 0
    out = capsys.readouterr().out
    assert out.lstrip().startswith("<?xml") or out.lstrip().startswith("<svg")
    assert "<svg" in out and out.rstrip().endswith("</svg>")

    assert main(["depict", "DEVD", "--width", "700", "--json"]) == 0
    sized = json.loads(capsys.readouterr().out)
    assert sized["width"] == 700 and sized["height"] > 0
    assert sized["svg_file"] == "" and sized["png_file"] == ""


def test_cli_depict_refusals_and_errors_exit_2(tmp_path: Path, capsys) -> None:
    assert main(["depict", "X[Formula:C4H7NO]"]) == 2
    err = capsys.readouterr().err
    assert "无法渲染" in err and "位置 1" in err and "不猜" in err
    assert main(["depict", "Ac-DEVD-NH2"]) == 2
    assert "建议" in capsys.readouterr().err
    assert main(["depict", "DEVD", "--width", "-3"]) == 2
    assert "像素" in capsys.readouterr().err
    assert main(["depict"]) == 2
    assert main(["depict", "X[Formula:C4H7NO]", "--png", str(tmp_path / "x.png")]) == 2
    assert "位置 1" in capsys.readouterr().err


def test_cli_rules_reports_depiction_templates(capsys) -> None:
    assert main(["rules"]) == 0
    out = capsys.readouterr().out
    assert f"depiction@{depiction_template_version()}" in out


def test_cli_depict_structural_options(capsys) -> None:
    assert main(["depict", "DEVD", "--cyclization", "head-to-tail", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["form"] == "头尾成环" and data["formula"] == "C18H26N4O10"
    assert data["formula_delta"] == "-H2O（头尾成环）"

    assert main([
        "depict", "KECC", "--lactam", "1-2", "--disulfide", "3-4", "--label", "Biotin@N", "--json"
    ]) == 0
    combo = json.loads(capsys.readouterr().out)
    assert combo["formula"] == "C27H41N7O8S3"
    assert combo["form"] == "线性前体 + 二硫键 + 侧链内酰胺 + 标记/偶联物"

    assert main(["depict", "DEVDK", "--label", "Biotin", "--json"]) == 0
    legacy = json.loads(capsys.readouterr().out)
    assert legacy["formula"] == "C24H40N6O12"
    assert any("未指定连接位点" in n for n in legacy["notes"])

    assert main(["depict", "G", "--protected", "fmoc-tbu", "--json"]) == 0
    prot = json.loads(capsys.readouterr().out)
    assert prot["formula"] == "C17H15NO4" and prot["form"] == "Fmoc/tBu 保护形式"
    assert prot["formula_delta"] == "+C15H10O2（Fmoc/tBu 保护形式）"

    assert main(["depict", "R", "--protected", "fmoc-tbu-pmc", "--json"]) == 0
    pmc = json.loads(capsys.readouterr().out)
    assert pmc["formula"] == "C35H42N4O7S" and pmc["form"] == "Fmoc/tBu-Pmc 保护形式"
    assert pmc["formula_delta"] == "+C29H28O5S（Fmoc/tBu-Pmc 保护形式）"
    assert main(["depict", "C", "--protected", "fmoc-tbu-acm", "--json"]) == 0
    acm = json.loads(capsys.readouterr().out)
    assert acm["formula"] == "C21H22N2O5S" and acm["form"] == "Fmoc/tBu-Cys(Acm) 保护形式"
    assert acm["formula_delta"] == "+C18H15NO3（Fmoc/tBu-Cys(Acm) 保护形式）"
    assert main(["depict", "G", "--protected", "boc-bzl", "--json"]) == 0
    boc = json.loads(capsys.readouterr().out)
    assert boc["formula"] == "C7H13NO4" and boc["form"] == "Boc/Bzl 保护形式"
    assert boc["formula_delta"] == "+C5H8O2（Boc/Bzl 保护形式）"


def test_cli_depict_sdf_and_conformer(tmp_path: Path, capsys) -> None:
    sdf = tmp_path / "out" / "ga.sdf"
    svg = tmp_path / "out" / "ga.svg"
    assert main(["depict", "GA", "--sdf", str(sdf), "--svg", str(svg), "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["sdf_file"] == str(sdf) and data["svg_file"] == str(svg)
    assert "sdf" not in data
    assert data["conformer"]["status"] == "已生成"
    assert data["conformer"]["seed"] == CONFORMER_SEED
    assert svg.is_file()
    mol = Chem.MolFromMolBlock(sdf.read_text(encoding="utf-8"))
    assert mol is not None and mol.GetNumConformers() == 1

    assert main(["depict", "GA", "--conformer-3d", "--json"]) == 0
    meta = json.loads(capsys.readouterr().out)
    assert meta["conformer"]["status"] == "已生成"
    assert meta["sdf_file"] == "" and "sdf" not in meta

    out_sdf = tmp_path / "out" / "ga2.sdf"
    assert main(["depict", "GA", "--sdf", str(out_sdf)]) == 0
    text = capsys.readouterr().out
    assert "三维构象：已生成" in text and "SDF" in text and str(out_sdf) in text
    assert out_sdf.is_file()


def test_cli_depict_new_refusals_exit_2(tmp_path: Path, capsys, monkeypatch) -> None:
    assert main(["depict", "CGC", "--disulfide", "1-2"]) == 2
    assert "不是未修饰的 Cys" in capsys.readouterr().err
    assert main(["depict", "[Acetyl]-GA", "--cyclization", "head-to-tail"]) == 2
    assert "游离 N 端" in capsys.readouterr().err
    assert main(["depict", "KE", "--lactam", "1-2", "--protected", "fmoc-tbu"]) == 2
    assert "与侧链内酰胺冲突" in capsys.readouterr().err
    assert main(["depict", "DEVD", "--protected", "boc"]) == 2
    assert "未内置保护形式" in capsys.readouterr().err
    assert main(["depict", "CGC", "--disulfide", "1-3", "--protected", "fmoc-tbu-acm"]) == 2
    assert "与二硫键冲突" in capsys.readouterr().err
    assert main(["depict", "DEVD", "--label", "PEG@N"]) == 2
    assert "未内置标记/偶联物" in capsys.readouterr().err
    assert main(["depict", "GA", "--conformer-ensemble", "0", "--json"]) == 2
    assert "构象系综数量须为 1–20" in capsys.readouterr().err
    assert main(["depict", "GA", "--conformer-ensemble", "21", "--json"]) == 2
    assert "构象系综数量须为 1–20" in capsys.readouterr().err
    # 三维构象生成失败时 --sdf 拒绝写文件（退出码 2），不编造结构
    import pepsynth.cli as cli_mod

    monkeypatch.setattr(
        cli_mod,
        "build_conformer",
        lambda mol, **kw: ({"status": "未生成", "note": "测试注入失败"}, ""),
    )
    x_sdf = tmp_path / "x.sdf"
    assert main(["depict", "GA", "--sdf", str(x_sdf), "--json"]) == 2
    assert "三维构象未生成" in capsys.readouterr().err
    assert not x_sdf.exists()


def test_cli_analyze_with_structure_options(tmp_path: Path, capsys) -> None:
    out = tmp_path / "out"
    assert main([
        "analyze", "KECC", "--lactam", "1-2", "--disulfide", "3-4", "--label", "Biotin@N",
        "--name", "combo-demo", "--out", str(out), "--conformer-3d",
    ]) == 0
    stdout = capsys.readouterr().out
    assert "结构式：已渲染" in stdout and "三维构象：已生成" in stdout
    combo_slug = slugify("KECC", "combo-demo")
    json_path = out / "reports" / combo_slug / "v1.json"
    data = json.loads(json_path.read_text(encoding="utf-8"))
    assert data["structure"]["form"] == "线性前体 + 二硫键 + 侧链内酰胺 + 标记/偶联物"
    assert data["structure"]["hill_formula"] == "C27H41N7O8S3"
    assert data["structure"]["file"] == "assets/v1/structure.svg"
    assert data["structure"]["sdf_file"] == "assets/v1/structure_3d.sdf"
    assert data["structure"]["conformer"]["status"] == "已生成"
    assert (json_path.parent / "assets" / "v1" / "structure.svg").is_file()
    assert (json_path.parent / "assets" / "v1" / "structure_3d.sdf").is_file()
    md = (out / "reports" / combo_slug / "v1.md").read_text(encoding="utf-8")
    assert "### 1.1 二维结构式（线性前体 + 二硫键 + 侧链内酰胺 + 标记/偶联物）" in md
    assert "三维构象：已生成" in md
    assert "SDF 文件：[assets/v1/structure_3d.sdf](assets/v1/structure_3d.sdf)" in md

    assert main([
        "analyze", "DEVD", "--protected", "fmoc-tbu", "--name", "prot-demo", "--out", str(out)
    ]) == 0
    capsys.readouterr()
    prot_slug = slugify("DEVD", "prot-demo")
    prot = json.loads((out / "reports" / prot_slug / "v1.json").read_text(encoding="utf-8"))
    assert prot["structure"]["form"] == "Fmoc/tBu 保护形式"
    assert prot["structure"]["hill_formula"] == "C45H62N4O13"
    assert prot["structure"]["sdf_file"] is None
    md_prot = (out / "reports" / prot_slug / "v1.md").read_text(encoding="utf-8")
    assert "### 1.1 二维结构式（Fmoc/tBu 保护形式）" in md_prot

    assert main([
        "analyze", "DEVD", "--protected", "boc-bzl", "--name", "boc-demo", "--out", str(out)
    ]) == 0
    capsys.readouterr()
    boc_slug = slugify("DEVD", "boc-demo")
    boc = json.loads((out / "reports" / boc_slug / "v1.json").read_text(encoding="utf-8"))
    assert boc["structure"]["form"] == "Boc/Bzl 保护形式"
    assert boc["structure"]["hill_formula"] == "C44H54N4O13"
    assert boc["structure"]["formula_delta"] == "+C26H26O2（Boc/Bzl 保护形式）"
    md_boc = (out / "reports" / boc_slug / "v1.md").read_text(encoding="utf-8")
    assert "### 1.1 二维结构式（Boc/Bzl 保护形式）" in md_boc


def test_cli_depict_fluorescent_labels(capsys) -> None:
    assert main(["depict", "DEVD", "--label", "FITC@N", "--json"]) == 0
    fitc = json.loads(capsys.readouterr().out)
    assert fitc["form"] == "线性前体 + 标记/偶联物"
    assert fitc["formula"] == "C39H39N5O16S"
    assert fitc["formula_delta"] == "+C21H11NO5S（FITC@N）"
    assert main(["depict", "DEVD", "--label", "5-FAM@N", "--json"]) == 0
    fam5 = json.loads(capsys.readouterr().out)
    assert fam5["formula"] == "C39H38N4O17"
    assert fam5["formula_delta"] == "+C21H10O6（5-FAM@N）"
    assert main(["depict", "DEVDK", "--label", "6-FAM@K5", "--json"]) == 0
    fam6 = json.loads(capsys.readouterr().out)
    assert fam6["formula"] == "C45H50N6O18"
    assert main(["depict", "DEVD", "--label", "Cy5@N", "--json"]) == 0
    cy5 = json.loads(capsys.readouterr().out)
    assert cy5["formula"] == "C51H66N6O18S2"
    assert cy5["formula_delta"] == "+C33H38N2O7S2（Cy5@N）"
    assert main(["depict", "DEVDK", "--label", "DOTA@K5", "--json"]) == 0
    dota = json.loads(capsys.readouterr().out)
    assert dota["formula"] == "C40H66N10O19"
    assert dota["formula_delta"] == "+C16H26N4O7（DOTA@K5）"
    assert main(["depict", "DEVD", "--label", "NOTA@N", "--json"]) == 0
    nota = json.loads(capsys.readouterr().out)
    assert nota["formula"] == "C30H47N7O16"
    assert nota["formula_delta"] == "+C12H19N3O5（NOTA@N）"


def test_cli_depict_and_analyze_conformer_ensemble(tmp_path: Path, capsys) -> None:
    sdf = tmp_path / "out" / "ga_ens.sdf"
    assert main(["depict", "GA", "--conformer-ensemble", "5", "--sdf", str(sdf), "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    cf = data["conformer"]
    assert cf["status"] == "已生成" and cf["ensemble"]["requested"] == 5
    assert 1 <= cf["ensemble"]["kept"] <= 5
    assert sdf.is_file() and sdf.read_text(encoding="utf-8").count("$$$$") == cf["ensemble"]["kept"]

    out = tmp_path / "out"
    assert main([
        "analyze", "GA", "--conformer-ensemble", "4", "--name", "ens-cli", "--out", str(out)
    ]) == 0
    stdout = capsys.readouterr().out
    assert "结构式：已渲染" in stdout and "三维构象：已生成" in stdout
    slug = slugify("GA", "ens-cli")
    js = out / "reports" / slug / "v1.json"
    payload = json.loads(js.read_text(encoding="utf-8"))
    assert payload["structure"]["conformer"]["ensemble"]["requested"] == 4
    assert payload["structure"]["sdf_file"] == "assets/v1/structure_3d.sdf"
    md = (out / "reports" / slug / "v1.md").read_text(encoding="utf-8")
    assert "三维构象：已生成" in md and "构象系综" in md and "最低能量" in md

    assert main(["analyze", "GA", "--conformer-ensemble", "21", "--stdout"]) == 2
    assert "构象系综数量须为 1–20" in capsys.readouterr().err


def _mol_formula(smiles: str) -> str:
    mol = Chem.MolFromSmiles(smiles)
    assert mol is not None, smiles
    return rdMolDescriptors.CalcMolFormula(mol)


def test_extended_template_groups_families_and_signed_formula() -> None:
    tpl = _tpl()
    assert tpl["version"].startswith("2026-")
    assert _alpha_cip(tpl["alias_units"]["S5"]) == "S"
    assert _alpha_cip(tpl["alias_units"]["R8"]) == "R"
    assert _alpha_cip(tpl["alias_units"]["3-I-Tyr"]) == "S"

    assert depict._signed_formula({"H": -1, "N": 1, "O": 2}) == "NO2-H"
    assert depict._signed_formula({"Ga": 1, "H": -3}) == "Ga-H3"
    assert depict._signed_formula({"C": 2, "H": 4, "O": 2}) == "C2H4O2"
    assert _parse_formula("H-1NO2") == {"H": -1, "N": 1, "O": 2}

    groups = tpl["protecting_groups"]
    assert len(groups) == 26
    assert {"Acm", "Alloc", "Boc", "Bom", "Bzl", "2-BrZ", "2-ClZ", "Dde", "DNP", "For",
            "ivDde", "Mob", "Mtr", "Mts", "Mtt", "NO2", "OBzl", "OtBu", "Pbf", "Pmc",
            "tBu", "Tos", "Trt", "Z", "StBu", "Mmt"} == set(groups)
    for gname, group in groups.items():
        gf = _parse_formula(group["formula"])
        for key, unit in group["units"].items():
            if key in tpl["natural_units"]:
                base = tpl["natural_units"][key]
            elif key.startswith("D-"):
                base = tpl["d_units"][key[2:]]
            elif key in tpl["d_units"]:
                base = tpl["d_units"][key]
            else:
                base = tpl["alias_units"][key]
            base_counts = _parse_formula(_mol_formula(base + "O"))
            unit_counts = _parse_formula(_mol_formula(unit + "O"))
            diff = {
                sym: unit_counts.get(sym, 0) - base_counts.get(sym, 0)
                for sym in set(unit_counts) | set(base_counts)
            }
            diff = {k: v for k, v in diff.items() if v}
            assert diff == gf, (gname, key, diff, gf)

    metals = tpl["chelation_metals"]
    assert len(metals) == 13
    for element in ("Ga", "In", "Lu", "Y", "Gd", "Sm", "Eu", "Tb", "Ho", "Yb", "Ac", "Sc"):
        assert metals[element]["charge"] == 3
    assert metals["Cu"]["charge"] == 2
    assert "不体现金属离子配位" in tpl["label_notes"]["DOTA"]
    assert "不体现金属离子配位" in tpl["label_notes"]["NOTA"]

    assert set(tpl["salts"]) == {
        "tfa", "acetate", "formate", "hcl",
        "mesylate", "tosylate", "phosphate", "sulfate",
        "citrate", "succinate", "maleate", "oxalate",
    }
    for salt in tpl["salts"].values():
        assert _mol_formula(salt["smiles"]) == salt["formula"]

    free_peg = {1: "C6H10O6", 2: "C8H14O7", 3: "C10H18O8", 4: "C12H22O9"}
    free_mpeg = {1: "C5H10O4", 2: "C7H14O5", 3: "C9H18O6", 4: "C11H22O7"}
    for n in range(1, 5):
        peg = depict._label_material(tpl, f"PEG{n}")
        mpeg = depict._label_material(tpl, f"mPEG{n}")
        assert _mol_formula(peg["smiles"]) == free_peg[n]
        assert _mol_formula(mpeg["smiles"]) == free_mpeg[n]
        assert peg["n"] == n and mpeg["n"] == n
        assert "PubChem CID" in peg["source"] and "PubChem CID" in mpeg["source"]
    assert "90039" in depict._label_material(tpl, "PEG1")["source"]
    assert "9839663" in depict._label_material(tpl, "PEG4")["source"]
    assert "27642" in depict._label_material(tpl, "mPEG1")["source"]
    for bad, fragment in (
        ("PEG", "未内置标记/偶联物 PEG"),
        ("mPEG", "未内置标记/偶联物 mPEG"),
        ("PEG0", "仅支持 n=1–24"),
        ("PEG25", "仅支持 n=1–24"),
        ("mPEG25", "仅支持 n=1–24"),
        ("PEG-NHS", "PEG 类须写明离散聚合度"),
        ("mPEG-NHS", "PEG 类须写明离散聚合度"),
    ):
        with pytest.raises(DepictionError) as exc:
            depict._label_material(tpl, bad)
        assert fragment in str(exc.value), bad


def test_extended_static_labels_acylate_and_close_mass_balance() -> None:
    cases = {
        "Cy3": ("C49H64N6O18S2", "+C31H36N2O7S2（Cy3@N）", 1088.3719, "126969904"),
        "Cy7": ("C53H68N6O18S2", "+C35H40N2O7S2（Cy7@N）", 1140.4032, "92134856"),
        "Azide": ("C21H31N7O12", "+C3H3N3O（Azide@N）", 573.2031, "155604"),
        "Alkyne": ("C23H32N4O12", "+C5H4O（Alkyne@N）", 556.2017, "22464"),
        "Maleimide": ("C28H39N5O14", "+C10H11NO3（Maleimide@N）", 669.2494, "573683"),
        "DBCO": ("C37H41N5O13", "+C19H13NO2（DBCO@N）", 763.2701, "91757805"),
    }
    for name, (formula, delta, mass, cid) in cases.items():
        res = depict_peptide("DEVD", options=DepictOptions(labels=(f"{name}@N",)))
        assert res["ok"] is True
        assert res["formula"] == formula
        assert res["formula_delta"] == delta
        assert res["mono_mass"] == pytest.approx(mass, abs=2e-3)
        assert res["formal_charge"] == 0
        assert any(cid in note for note in res["notes"])
        mol = Chem.MolFromSmiles(res["smiles"])
        assert rdMolDescriptors.CalcMolFormula(mol) == formula
        if name in ("Cy3", "Cy7"):
            assert any(a.GetFormalCharge() == 1 for a in mol.GetAtoms())
            assert any(a.GetFormalCharge() == -1 for a in mol.GetAtoms())
        if name == "Azide":
            assert any(a.GetFormalCharge() == -1 for a in mol.GetAtoms())
            assert any(a.GetFormalCharge() == 1 for a in mol.GetAtoms())

    combo = depict_peptide(
        "K",
        options=DepictOptions(labels=("Azide@N", "Alkyne@K1")),
    )
    assert combo["formula"] == "C14H21N5O4"
    assert combo["formula_delta"] == "+C3H3N3O（Azide@N）；+C5H4O（Alkyne@K1）"


def test_peg_family_discrete_lengths_render_and_refuse_ambiguous() -> None:
    peg_deltas = {1: "C6H8O5", 2: "C8H12O6", 3: "C10H16O7", 4: "C12H20O8"}
    mpeg_deltas = {1: "C5H8O3", 2: "C7H12O4", 3: "C9H16O5", 4: "C11H20O6"}
    for n, delta in peg_deltas.items():
        res = depict_peptide("K", options=DepictOptions(labels=(f"PEG{n}@N",)))
        assert res["formula_delta"] == f"+{delta}（PEG{n}@N）"
        assert res["ok"] is True
        assert any("PubChem CID" in note for note in res["notes"])
        assert any("HOOC-CH2-(O-CH2-CH2)n-O-CH2-COOH" in note for note in res["notes"])
    for n, delta in mpeg_deltas.items():
        res = depict_peptide("K", options=DepictOptions(labels=(f"mPEG{n}@N",)))
        assert res["formula_delta"] == f"+{delta}（mPEG{n}@N）"
        assert res["ok"] is True
        assert any("PubChem CID" in note for note in res["notes"])
        assert any("CH3O-(CH2-CH2-O)n-CH2-COOH" in note for note in res["notes"])

    peg4 = depict_peptide("K", options=DepictOptions(labels=("PEG4@N",)))
    assert peg4["formula"] == "C18H34N2O10"
    assert peg4["mono_mass"] == pytest.approx(438.22135, abs=2e-3)
    mpeg1 = depict_peptide("K", options=DepictOptions(labels=("mPEG1@K1",)))
    assert mpeg1["formula"] == "C11H22N2O5"
    assert mpeg1["formula_delta"] == "+C5H8O3（mPEG1@K1）"
    combo = depict_peptide(
        "X[S5]X[R8]",
        options=DepictOptions(
            cyclization="staple",
            staples=("1-2",),
            labels=("PEG4@N",),
        ),
    )
    assert combo["formula"] == "C29H50N2O11"
    assert combo["formula_delta"] == "-C2H4（订书肽 1-2）；+C12H20O8（PEG4@N）"
    assert combo["ok"] is True

    for bad, fragment in (
        ("PEG@N", "未内置标记/偶联物 PEG"),
        ("PEG@K1", "PEG 类须写明离散聚合度"),
        ("PEG0@N", "PEG 聚合度超出内置换算范围"),
        ("PEG25@N", "PEGn 仅支持 n=1–24"),
        ("PEG-NHS@N", "PEG 类须写明离散聚合度"),
    ):
        with pytest.raises(DepictionError) as exc:
            depict_peptide("K", options=DepictOptions(labels=(bad,)))
        assert fragment in str(exc.value), bad


def test_protected_variants_render_and_close_mass_balance() -> None:
    cases = {
        "fmoc-tbu-mtt": ("K", "C41H40N2O4", "+C35H26O2", 624.2988),
        "fmoc-tbu-alloc": ("K", "C25H28N2O6", "+C19H14O4", 452.1947),
        "fmoc-tbu-ivdde": ("K", "C34H42N2O6", "+C28H28O4", 574.3043),
        "fmoc-tbu-dde": ("K", "C31H36N2O6", "+C25H22O4", 532.2573),
        "fmoc-tbu-mob": ("C", "C26H25NO5S", "+C23H18O3", 463.1453),
        "fmoc-tbu-bom": ("H", "C29H27N3O5", "+C23H18O3", 497.1951),
        "fmoc-tbu-mts": ("R", "C30H34N4O6S", "+C24H20O4S", 578.2199),
        "fmoc-tbu-mtr": ("R", "C31H36N4O7S", "+C25H22O5S", 608.2305),
        "boc-bzl-nitro": ("R", "C11H21N5O6", "+C5H7NO4", 319.1492),
        "boc-bzl-z": ("K", "C19H28N2O6", "+C13H14O4", 380.1947),
        "boc-bzl-mob": ("C", "C16H23NO5S", "+C13H16O3", 341.1297),
    }
    for key, (seq, formula, delta, mass) in cases.items():
        res = depict_peptide(seq, options=DepictOptions(protected=key))
        assert res["ok"] is True, key
        form = res["form"]
        assert res["formula"] == formula, key
        assert res["formula_delta"] == f"{delta}（{form}）", key
        assert res["mono_mass"] == pytest.approx(mass, abs=2e-3), key
        assert res["formal_charge"] == 0
        assert any("variant_of" in note for note in res["notes"]), key
        assert any("仅表示保护前体结构" in note for note in res["notes"]), key
        mol = Chem.MolFromSmiles(res["smiles"])
        assert rdMolDescriptors.CalcMolFormula(mol) == formula

    orn = depict_peptide("X[Orn]", options=DepictOptions(protected="boc-bzl-z"))
    assert orn["formula"] == "C18H25ClN2O6"
    assert orn["formula_delta"] == "+C13H13ClO4（Boc/Bzl-Lys(Z) 保护形式）"


def test_protect_overrides_and_refusals() -> None:
    kk = depict_peptide("KK", options=DepictOptions(protected="fmoc-tbu", protections=("K1=Alloc",)))
    assert kk["ok"] is True
    assert kk["formula"] == "C36H48N4O9"
    assert kk["mono_mass"] == pytest.approx(680.3421, abs=2e-3)
    assert kk["form"] == "Fmoc/tBu 保护形式（覆盖：K1→Alloc）"
    assert kk["formula_delta"] == "+C24H22O6（Fmoc/tBu 保护形式（覆盖：K1→Alloc））"
    assert any("正交性与脱除条件未验证" in note for note in kk["notes"])

    two = depict_peptide("KX[D-K]", options=DepictOptions(protected="fmoc-tbu", protections=("K=Mtt",)))
    assert two["formula"] == "C67H68N4O5"
    assert two["mono_mass"] == pytest.approx(1008.519, abs=3e-3)
    assert two["form"] == "Fmoc/tBu 保护形式（覆盖：K→Mtt）"
    assert two["formula_delta"] == "+C55H42O2（Fmoc/tBu 保护形式（覆盖：K→Mtt））"

    pos = depict_peptide("K", options=DepictOptions(protected="fmoc-tbu", protections=("1=Alloc",)))
    assert pos["formula"] == "C25H28N2O6"
    assert pos["form"] == "Fmoc/tBu 保护形式（覆盖：1→Alloc）"

    darg = depict_peptide(
        "KX[D-R]",
        options=DepictOptions(protected="fmoc-tbu", protections=("D-R2=NO2",)),
    )
    assert darg["formula"] == "C32H43N7O9"
    assert darg["mono_mass"] == pytest.approx(669.3122, abs=2e-3)
    assert darg["form"] == "Fmoc/tBu 保护形式（覆盖：D-R2→NO2）"

    orn = depict_peptide(
        "KX[Orn]",
        options=DepictOptions(protected="boc-bzl", protections=("Orn2=Z",)),
    )
    assert orn["formula"] == "C32H43ClN4O9"
    assert orn["mono_mass"] == pytest.approx(662.2719, abs=2e-3)
    assert orn["form"] == "Boc/Bzl 保护形式（覆盖：Orn2→Z）"
    assert orn["formula_delta"] == "+C21H19ClO6（Boc/Bzl 保护形式（覆盖：Orn2→Z））"

    bad_cases = [
        ("K", DepictOptions(protections=("K=Mtt",)), "覆盖保护基需同时指定 --protected 基础形式"),
        ("K", DepictOptions(protected="bogus"), "未内置保护形式 bogus"),
        ("K", DepictOptions(protected="bogus", protections=("K=Mtt",)), "保护形式 bogus 未内置，无法应用 --protect 覆盖"),
        ("K", DepictOptions(protected="fmoc-tbu", protections=("K=Foo",)), "未内置保护基 Foo 的结构模板"),
        ("K", DepictOptions(protected="fmoc-tbu", protections=("KWhoops",)), "--protect 格式应为 TARGET=GROUP"),
        ("K", DepictOptions(protected="fmoc-tbu", protections=("=Mtt",)), "目标与保护基均不能为空"),
        ("K", DepictOptions(protected="fmoc-tbu", protections=("foo=Mtt",)), "无法识别的 --protect 目标 foo"),
        ("K", DepictOptions(protected="fmoc-tbu", protections=("K5=Mtt",)), "--protect 位点 K5 超出序列范围"),
        ("K", DepictOptions(protected="fmoc-tbu", protections=("R1=Mtt",)), "位点前缀 R 与第 1 位残基 K 不符"),
        ("K", DepictOptions(protected="fmoc-tbu", protections=("K1=OtBu",)), "保护基 OtBu 不适用于第 1 位残基 K"),
        ("K", DepictOptions(protected="fmoc-tbu", protections=("C=Mtt",)), "保护基 Mtt 不适用于残基 C"),
        ("K[Acetyl]G", DepictOptions(protected="fmoc-tbu", protections=("K1=Mtt",)), "带修饰，--protect 不能覆盖带额外修饰的残基"),
        ("KK", DepictOptions(protected="fmoc-tbu", protections=("K1=Mtt", "K1=Alloc")), "位点 1 重复指定"),
    ]
    for seq, opts, fragment in bad_cases:
        with pytest.raises(DepictionError) as exc:
            depict_peptide(seq, options=opts)
        assert fragment in str(exc.value), (seq, opts, fragment)


def test_sidechain_to_backbone_lactams_render_and_refuse() -> None:
    for pair, canonical in (("N-2", "N-2"), ("2-N", "N-2"), ("1-C", "1-C"), ("C-1", "1-C")):
        res = depict_peptide("KE", options=DepictOptions(cyclization="sidechain", lactams=(pair,)))
        assert res["ok"] is True, pair
        assert res["formula"] == "C11H19N3O4"
        assert res["mono_mass"] == pytest.approx(257.1376, abs=2e-3)
        assert res["formula_delta"] == f"-H2O（侧链-主链内酰胺 {canonical}）"
        assert res["form"] == "线性前体 + 侧链-主链内酰胺"
        if canonical == "N-2":
            assert any("第 1 位 K 的 N 端 α-氨基 — 第 2 位 E 侧链羧基" in n for n in res["notes"])
        else:
            assert any("第 1 位 K 侧链伯胺 — 第 2 位 E 的 C 端 α-羧基" in n for n in res["notes"])
        mol = Chem.MolFromSmiles(res["smiles"])
        assert rdMolDescriptors.CalcMolFormula(mol) == "C11H19N3O4"

    bad_cases = [
        ("KE", DepictOptions(lactams=("N-C",)), "头尾成环，请改用 --cyclization head-to-tail"),
        ("KE", DepictOptions(lactams=("C-N",)), "头尾成环，请改用 --cyclization head-to-tail"),
        ("KE", DepictOptions(lactams=("N-N",)), "两端不能同为 N 或同为 C"),
        ("KE", DepictOptions(lactams=("C-C",)), "两端不能同为 N 或同为 C"),
        ("KE", DepictOptions(lactams=("Nx",)), "侧链内酰胺配对格式应为 i-j"),
        ("KE", DepictOptions(lactams=("N-5",)), "侧链内酰胺位置超出序列范围（1–2）"),
        ("[Acetyl]-KE", DepictOptions(lactams=("N-2",)), "N 端已有修饰，N 端 α-氨基不能参与侧链-主链内酰胺"),
        ("KE-[Amidated]", DepictOptions(lactams=("1-C",)), "C 端已有修饰，C 端 α-羧基不能参与侧链-主链内酰胺"),
        ("KE", DepictOptions(cyclization="head-to-tail", lactams=("N-2",)), "N 端已参与头尾成环"),
        ("KE", DepictOptions(cyclization="head-to-tail", lactams=("1-C",)), "C 端已参与头尾成环"),
        ("KK", DepictOptions(lactams=("N-2",)), "侧链-主链内酰胺 N-2 需要第 2 位为未修饰侧链羧基（Asp/Glu）"),
        ("EE", DepictOptions(lactams=("1-C",)), "侧链-主链内酰胺 1-C 需要第 1 位为未修饰侧链伯胺（Lys/Orn/Dab/Dap）"),
        ("KE", DepictOptions(lactams=("N-2", "N-2")), "N 端 α-氨基已用于其他侧链-主链内酰胺成键"),
        ("KE", DepictOptions(lactams=("1-C", "1-C")), "C 端 α-羧基已用于其他侧链-主链内酰胺成键"),
        ("KE", DepictOptions(protected="fmoc-tbu", lactams=("N-2",)), "与侧链内酰胺冲突"),
        ("KE", DepictOptions(lactams=("N-2",), labels=("Biotin@N",)), "N 端 α-氨基已用于侧链-主链内酰胺成键，不能再连接标记/偶联物"),
        ("KE", DepictOptions(lactams=("1-C",), labels=("Biotin@K1",)), "位置 1 的侧链氨基已用于侧链内酰胺成键，不能再连接标记/偶联物"),
    ]
    for seq, opts, fragment in bad_cases:
        with pytest.raises(DepictionError) as exc:
            depict_peptide(seq, options=opts)
        assert fragment in str(exc.value), (seq, opts, fragment)


def test_hydrocarbon_staple_pairs_render_and_refuse() -> None:
    sf = depict_peptide(
        "X[S5]X[R8]",
        options=DepictOptions(cyclization="staple", staples=("1-2",)),
    )
    assert sf["ok"] is True
    assert sf["formula"] == "C17H30N2O3"
    assert sf["mono_mass"] == pytest.approx(310.2256, abs=2e-3)
    assert sf["formula_delta"] == "-C2H4（订书肽 1-2）"
    assert sf["form"] == "线性前体 + 订书肽"
    assert any("经 RCM 关环形成 C=C（脱去 C2H4）" in n for n in sf["notes"])
    assert any("未指定 E/Z 立体化学" in n for n in sf["notes"])
    assert any("不判断 i,i+4/i,i+7 间距是否适配" in n for n in sf["notes"])
    assert any("S5/R8 模板仅表示其游离氨基酸结构" in n for n in sf["notes"])
    mol = Chem.MolFromSmiles(sf["smiles"])
    assert rdMolDescriptors.CalcMolFormula(mol) == "C17H30N2O3"

    ss = depict_peptide("X[S5]GX[S5]", options=DepictOptions(cyclization="staple", staples=("1-3",)))
    assert ss["formula"] == "C16H27N3O4"
    assert ss["mono_mass"] == pytest.approx(325.2002, abs=2e-3)
    assert ss["formula_delta"] == "-C2H4（订书肽 1-3）"

    rs = depict_peptide("X[R8]AX[S5]", options=DepictOptions(cyclization="staple", staples=("1-3",)))
    assert rs["ok"] is True and rs["formula_delta"] == "-C2H4（订书肽 1-3）"

    prompt = depict_peptide("X[S5]X[R8]", options=DepictOptions(cyclization="staple"))
    assert prompt["form"] == "线性前体"
    assert any("环化提示 --cyclization staple 未给出订书肽配对" in n for n in prompt["notes"])

    bad_cases = [
        ("AGA", DepictOptions(staples=("1-3",)), "不是未修饰的 S5 或 R8 订书肽残基"),
        ("X[S5][Phospho]X[R8]", DepictOptions(staples=("1-2",)), "不是未修饰的 S5 或 R8 订书肽残基"),
        ("X[S5]X[R8]X[S5]", DepictOptions(staples=("1-2", "2-3")), "已出现在其他订书肽配对中（每个烯基残基只关环一次）"),
        ("X[S5]X[R8]", DepictOptions(staples=("1-1",)), "订书肽需要两个不同的残基"),
        ("X[S5]X[R8]", DepictOptions(staples=("1-3",)), "订书肽位置超出序列范围（1–2）"),
        ("X[S5]X[R8]", DepictOptions(staples=("ab",)), "订书肽配对格式应为 i-j"),
        ("X[S5]X[R8]", DepictOptions(protected="fmoc-tbu", staples=("1-2",)), "与订书肽成环冲突"),
    ]
    for seq, opts, fragment in bad_cases:
        with pytest.raises(DepictionError) as exc:
            depict_peptide(seq, options=opts)
        assert fragment in str(exc.value), (seq, opts, fragment)


def test_diaryl_ether_pairs_render_and_refuse() -> None:
    res = depict_peptide(
        "X[3-I-Tyr]Y",
        options=DepictOptions(cyclization="diaryl-ether", diaryl_ethers=("1-2",)),
    )
    assert res["ok"] is True
    assert res["formula"] == "C18H18N2O5"
    assert res["mono_mass"] == pytest.approx(342.1216, abs=2e-3)
    assert res["formula_delta"] == "-HI（二芳基醚 1-2）"
    assert res["form"] == "线性前体 + 二芳基醚"
    assert any("脱去 HI，形成 C–O 键" in n for n in res["notes"])
    assert any("Ullmann 型偶联连接" in n for n in res["notes"])
    assert any("不推断其他区域异构/副反应或反应条件" in n for n in res["notes"])
    mol = Chem.MolFromSmiles(res["smiles"])
    assert rdMolDescriptors.CalcMolFormula(mol) == "C18H18N2O5"

    rev = depict_peptide(
        "X[3-I-Tyr]AY",
        options=DepictOptions(cyclization="diaryl-ether", diaryl_ethers=("3-1",)),
    )
    assert rev["formula"] == "C21H23N3O6"
    assert rev["formula_delta"] == "-HI（二芳基醚 1-3）"

    dy = depict_peptide(
        "X[3-I-Tyr]X[D-Y]",
        options=DepictOptions(cyclization="diaryl-ether", diaryl_ethers=("1-2",)),
    )
    assert dy["formula"] == "C18H18N2O5"
    assert dy["formula_delta"] == "-HI（二芳基醚 1-2）"

    prompt = depict_peptide("X[3-I-Tyr]Y", options=DepictOptions(cyclization="diaryl-ether"))
    assert prompt["form"] == "线性前体"
    assert any("环化提示 --cyclization diaryl-ether 未给出二芳基醚配对" in n for n in prompt["notes"])

    bad_cases = [
        ("YY", DepictOptions(diaryl_ethers=("1-2",)), "需要一侧为未修饰 3-I-Tyr（邻碘酚）残基、另一侧为未修饰 Tyr 残基"),
        ("GG", DepictOptions(diaryl_ethers=("1-2",)), "位置 1 为 G、位置 2 为 G"),
        ("X[3-I-Tyr]X[3-I-Tyr]", DepictOptions(diaryl_ethers=("1-2",)), "位置 1 为 3-I-Tyr、位置 2 为 3-I-Tyr"),
        ("X[3-I-Tyr]YY", DepictOptions(diaryl_ethers=("1-2", "3-1")), "已出现在其他二芳基醚配对中（每个残基只成键一次）"),
        ("X[3-I-Tyr]Y", DepictOptions(diaryl_ethers=("1-4",)), "二芳基醚位置超出序列范围（1–2）"),
        ("X[3-I-Tyr]Y", DepictOptions(diaryl_ethers=("zz",)), "二芳基醚配对格式应为 i-j"),
        ("X[3-I-Tyr]Y", DepictOptions(diaryl_ethers=("1-1",)), "二芳基醚需要两个不同的残基"),
        ("X[3-I-Tyr]Y", DepictOptions(protected="fmoc-tbu", diaryl_ethers=("1-2",)), "与二芳基醚成环冲突"),
    ]
    for seq, opts, fragment in bad_cases:
        with pytest.raises(DepictionError) as exc:
            depict_peptide(seq, options=opts)
        assert fragment in str(exc.value), (seq, opts, fragment)


def test_metal_chelation_binds_dota_nota_and_closes_charge_mass() -> None:
    ga = depict_peptide("K", options=DepictOptions(labels=("DOTA@K1",), metals=("Ga@K1",)))
    assert ga["ok"] is True
    assert ga["formula"] == "C22H37GaN6O9"
    assert ga["mono_mass"] == pytest.approx(598.1878, abs=2e-3)
    assert ga["formal_charge"] == 0
    assert ga["form"] == "线性前体 + 标记/偶联物 + 金属螯合"
    assert ga["formula_delta"] == "+C16H26N4O7（DOTA@K1）；+Ga-H3（金属螯合 Ga@K1）"
    assert any("DOTA 4 个叔胺 N + 3 个去质子化游离羧基" in n for n in ga["notes"])
    assert any("不指定配位几何、轴向水、第二配位层、抗衡离子或同位素" in n for n in ga["notes"])
    assert "->" in ga["smiles"]
    mol = Chem.MolFromSmiles(ga["smiles"])
    assert rdMolDescriptors.CalcMolFormula(mol) == "C22H37GaN6O9"
    assert Chem.GetFormalCharge(mol) == 0

    for spec in ("Ga@DOTA@K1", "Ga@K1", "Ga", "ga@k1"):
        same = depict_peptide("K", options=DepictOptions(labels=("DOTA@K1",), metals=(spec,)))
        assert same["formula"] == "C22H37GaN6O9", spec
    assert depict_peptide(
        "K", options=DepictOptions(labels=("DOTA@K1",), metals=("Ga@DOTA@K1",))
    )["formula_delta"] == "+C16H26N4O7（DOTA@K1）；+Ga-H3（金属螯合 Ga@DOTA@K1）"

    cu = depict_peptide("K", options=DepictOptions(labels=("DOTA@K1",), metals=("Cu@K1",)))
    assert cu["formula"] == "C22H37CuN6O9"
    assert cu["mono_mass"] == pytest.approx(592.1918, abs=2e-3)
    assert cu["formal_charge"] == -1
    assert cu["formula_delta"] == "+C16H26N4O7（DOTA@K1）；+Cu-H3（金属螯合 Cu@K1）"
    assert any("总形式电荷 +2 − 去质子化 = -1" in n for n in cu["notes"])

    lu = depict_peptide(
        "K", options=DepictOptions(labels=("DOTA@K1",), metals=("Lu@DOTA@K1",))
    )
    assert lu["formula"] == "C22H37LuN6O9"
    assert lu["mono_mass"] == pytest.approx(704.203, abs=3e-3)
    assert lu["formal_charge"] == 0

    nota_ga = depict_peptide(
        "K", options=DepictOptions(labels=("NOTA@N",), metals=("Ga@NOTA@N",))
    )
    assert nota_ga["formula"] == "C18H31GaN5O7"
    assert nota_ga["mono_mass"] == pytest.approx(498.1479, abs=2e-3)
    assert nota_ga["formal_charge"] == 1
    assert nota_ga["formula_delta"] == "+C12H19N3O5（NOTA@N）；+Ga-H2（金属螯合 Ga@NOTA@N）"
    assert any("NOTA 3 个叔胺 N + 2 个去质子化游离羧基" in n for n in nota_ga["notes"])
    assert "->" in nota_ga["smiles"]

    nota_cu = depict_peptide(
        "K", options=DepictOptions(labels=("NOTA@N",), metals=("Cu@N",))
    )
    assert nota_cu["formula"] == "C18H31CuN5O7"
    assert nota_cu["mono_mass"] == pytest.approx(492.1519, abs=2e-3)
    assert nota_cu["formal_charge"] == 0

    multi = depict_peptide(
        "K",
        options=DepictOptions(
            labels=("DOTA@K1", "NOTA@N"),
            metals=("Ga@K1", "Cu@N"),
        ),
    )
    assert multi["formula"] == "C34H54CuGaN9O14"
    assert multi["mono_mass"] == pytest.approx(944.2342, abs=3e-3)
    assert multi["formal_charge"] == 0
    assert multi["formula_delta"] == (
        "+C16H26N4O7（DOTA@K1）；+C12H19N3O5（NOTA@N）；"
        "+Ga-H3（金属螯合 Ga@K1）；+Cu-H2（金属螯合 Cu@N）"
    )
    assert multi["smiles"].count("->") >= 10
    assert "[Ga+3]" in multi["smiles"] and "[Cu+2]" in multi["smiles"]

    bad_cases = [
        ("K", DepictOptions(metals=("Ga",)), "找不到可连接的螯合剂标记（DOTA/NOTA/TETA/EDTA/NTA"),
        ("K", DepictOptions(labels=("Biotin@N",), metals=("Ga@N",)), "找不到可连接的螯合剂标记（DOTA/NOTA/TETA/EDTA/NTA"),
        ("K", DepictOptions(labels=("DOTA@K1",), metals=("Al@K1",)), "未内置金属 Al 的螯合模板（不猜测价态/配位"),
        ("K", DepictOptions(labels=("DOTA@K1",), metals=("Ga@K2",)), "--metal 目标 K2 未匹配到可用于 Ga 的螯合剂标记（DOTA/NOTA/TETA/EDTA/NTA"),
        ("K", DepictOptions(labels=("DOTA@K1",), metals=("Ga@N",)), "--metal 目标 N 未匹配到可用于 Ga 的螯合剂标记（DOTA/NOTA/TETA/EDTA/NTA"),
        ("K", DepictOptions(labels=("DOTA@K1", "NOTA@N"), metals=("Ga",)), "存在多个可连接标记（DOTA@K1、NOTA@N），请用 Ga@TARGET 指定"),
        ("K", DepictOptions(labels=("DOTA@K1",), metals=("Ga@K1", "Cu@K1")), "标记 DOTA@K1 已结合其他金属（每个螯合剂标记只结合一个金属离子）"),
        ("K", DepictOptions(labels=("DOTA@K1",), metals=("@K1",)), "金属元素不能为空"),
        ("K", DepictOptions(protected="fmoc-tbu", labels=("DOTA@K1",), metals=("Ga@K1",)), "与金属螯合冲突"),
        ("K", DepictOptions(labels=("DOTA@K1",), metals=("Ga@K1",), salts=("tfa:1",)), "--salt 与 --metal 不能组合"),
    ]
    for seq, opts, fragment in bad_cases:
        with pytest.raises(DepictionError) as exc:
            depict_peptide(seq, options=opts)
        assert fragment in str(exc.value), (seq, opts, fragment)


def test_salt_forms_render_as_neutral_stoichiometric_adducts_and_refuse() -> None:
    cases = {
        "tfa:2": ("C10H16F6N2O6", 374.0913, "+C4H2F6O4（2×三氟乙酸（TFA），盐形式）"),
        "acetate:1": ("C8H18N2O4", 206.1267, "+C2H4O2（1×乙酸（AcOH），盐形式）"),
        "formate:1": ("C7H16N2O4", 192.111, "+CH2O2（1×甲酸（FA），盐形式）"),
        "hcl:1": ("C6H15ClN2O2", 182.0822, "+HCl（1×盐酸（HCl），盐形式）"),
    }
    for spec, (formula, mass, delta) in cases.items():
        res = depict_peptide("K", options=DepictOptions(salts=(spec,)))
        assert res["ok"] is True, spec
        assert res["formula"] == formula
        assert res["mono_mass"] == pytest.approx(mass, abs=2e-3)
        assert res["formal_charge"] == 0
        assert res["formula_delta"] == delta
        assert res["form"] == "线性前体 + 盐形式"
        assert "." in res["smiles"]
        assert any("按中性化学计量加合物" in n for n in res["notes"])
        assert any("不指定质子转移/质子化位点或离子对" in n for n in res["notes"])
        assert any("仅表示组成与质量" in n for n in res["notes"])

    upper = depict_peptide("K", options=DepictOptions(salts=("TFA:2",)))
    assert upper["formula"] == "C10H16F6N2O6"
    maxed = depict_peptide("K", options=DepictOptions(salts=("tfa:20",)))
    assert maxed["formula"] == "C46H34F60N2O42"

    double = depict_peptide("K", options=DepictOptions(salts=("acetate:1", "hcl:1")))
    assert double["formula"] == "C8H19ClN2O4"
    assert double["formula_delta"] == (
        "+C2H4O2（1×乙酸（AcOH），盐形式）；+HCl（1×盐酸（HCl），盐形式）"
    )

    bio = depict_peptide(
        "DEVD",
        options=DepictOptions(labels=("Biotin@N",), salts=("tfa:1",)),
    )
    assert bio["formula"] == "C30H43F3N6O15S"
    assert bio["formula_delta"] == "+C10H14N2O2S（Biotin@N）；+C2HF3O2（1×三氟乙酸（TFA），盐形式）"
    assert bio["form"] == "线性前体 + 标记/偶联物 + 盐形式"

    bad_cases = [
        ("K", DepictOptions(salts=("tfa",)), "盐形式需显式给出化学计量（如 tfa:2、acetate:1）"),
        ("K", DepictOptions(salts=("tfa:0",)), "盐化学计量 0 超出支持范围（1–20；须为正整数）"),
        ("K", DepictOptions(salts=("tfa:-1",)), "盐化学计量 -1 超出支持范围（1–20；须为正整数）"),
        ("K", DepictOptions(salts=("tfa:21",)), "盐化学计量 21 超出支持范围（1–20；须为正整数）"),
        ("K", DepictOptions(salts=("lactate:1",)), "未内置盐形式 lactate（仅内置酸加成盐：tfa、acetate、formate、hcl"),
        ("K", DepictOptions(salts=("na:1",)), "碱金属/碱土金属盐（Na/K/Ca/Mg）未内置"),
        ("K", DepictOptions(salts=("K:1",)), "碱金属/碱土金属盐（Na/K/Ca/Mg）未内置"),
        ("K", DepictOptions(protected="fmoc-tbu", salts=("tfa:1",)), "与盐形式冲突"),
    ]
    for seq, opts, fragment in bad_cases:
        with pytest.raises(DepictionError) as exc:
            depict_peptide(seq, options=opts)
        assert fragment in str(exc.value), (seq, opts, fragment)


def test_new_options_flow_through_context_report_cli_and_cache(tmp_path: Path, capsys) -> None:
    ctx = AnalysisContext(
        protected="fmoc-tbu",
        protections=["K1=Alloc"],
        cyclization="staple",
        staples=["1-2"],
        diaryl_ethers=["1-2"],
        labels=["DOTA@K1"],
        metals=["Ga@K1"],
        salts=["tfa:1"],
    )
    assert options_from_context(ctx) == DepictOptions(
        cyclization="staple",
        staples=("1-2",),
        diaryl_ethers=("1-2",),
        protections=("K1=Alloc",),
        labels=("DOTA@K1",),
        protected="fmoc-tbu",
        metals=("Ga@K1",),
        salts=("tfa:1",),
    )

    rep = analyze("K", AnalysisContext(labels=["DOTA@K1"], metals=["Cu@K1"]))
    data = render_json(rep)
    assert data["structure"]["formal_charge"] == -1
    md = render_markdown(rep)
    assert "形式电荷：-1" in md
    plain = analyze("K", AnalysisContext())
    assert render_json(plain)["structure"]["formal_charge"] == 0
    assert "形式电荷" not in render_markdown(plain)

    unre = analyze("K", AnalysisContext(labels=["PEG@N"]))
    assert unre.structure.status == "未渲染"
    assert "未内置标记/偶联物 PEG" in unre.structure.reason

    # CLI: 新选项与 JSON/报告透传
    assert main([
        "depict", "K", "--label", "DOTA@K1", "--metal", "Cu@K1", "--json"
    ]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    assert payload["formula"] == "C22H37CuN6O9"
    assert payload["formal_charge"] == -1
    assert payload["form"] == "线性前体 + 标记/偶联物 + 金属螯合"

    assert main([
        "depict", "X[S5]X[R8]", "--cyclization", "staple", "--staple", "1-2", "--json"
    ]) == 0
    staple = json.loads(capsys.readouterr().out)
    assert staple["form"] == "线性前体 + 订书肽"
    assert staple["formula"] == "C17H30N2O3"

    assert main([
        "depict", "X[3-I-Tyr]Y", "--cyclization", "diaryl-ether", "--diaryl-ether", "1-2", "--json"
    ]) == 0
    diaryl = json.loads(capsys.readouterr().out)
    assert diaryl["form"] == "线性前体 + 二芳基醚"
    assert diaryl["formula"] == "C18H18N2O5"

    assert main([
        "depict", "KK", "--protected", "fmoc-tbu", "--protect", "K1=Alloc", "--json"
    ]) == 0
    prot = json.loads(capsys.readouterr().out)
    assert prot["form"] == "Fmoc/tBu 保护形式（覆盖：K1→Alloc）"
    assert prot["formula"] == "C36H48N4O9"

    assert main(["depict", "KE", "--lactam", "N-2", "--json"]) == 0
    lac = json.loads(capsys.readouterr().out)
    assert lac["formula"] == "C11H19N3O4"

    assert main(["depict", "K", "--salt", "tfa:2", "--json"]) == 0
    salt = json.loads(capsys.readouterr().out)
    assert salt["form"] == "线性前体 + 盐形式"
    assert salt["formula"] == "C10H16F6N2O6"

    assert main([
        "depict", "K", "--label", "PEG@N", "--json"
    ]) == 2
    assert "未内置标记/偶联物 PEG" in capsys.readouterr().err
    assert main([
        "depict", "K", "--label", "DOTA@K1", "--metal", "Al@K1", "--json"
    ]) == 2
    assert "未内置金属 Al 的螯合模板" in capsys.readouterr().err
    assert main(["depict", "K", "--salt", "tfa", "--json"]) == 2
    assert "盐形式需显式给出化学计量" in capsys.readouterr().err
    assert main(["depict", "K", "--protect", "K=Mtt", "--json"]) == 2
    assert "覆盖保护基需同时指定 --protected 基础形式" in capsys.readouterr().err

    out = tmp_path / "out"
    assert main([
        "analyze", "K", "--label", "DOTA@K1", "--metal", "Cu@K1",
        "--name", "metal-cli", "--out", str(out),
    ]) == 0
    stdout = capsys.readouterr().out
    assert "结构式：已渲染（线性前体 + 标记/偶联物 + 金属螯合）" in stdout
    slug = slugify("K", "metal-cli")
    report_json = json.loads((out / "reports" / slug / "v1.json").read_text(encoding="utf-8"))
    assert report_json["structure"]["formal_charge"] == -1
    report_md = (out / "reports" / slug / "v1.md").read_text(encoding="utf-8")
    assert "形式电荷：-1" in report_md

    # 缓存键包含新字段：同一序列不同金属/盐不串结果
    ga = depict_peptide("K", options=DepictOptions(labels=("DOTA@K1",), metals=("Ga@K1",)))
    cu = depict_peptide("K", options=DepictOptions(labels=("DOTA@K1",), metals=("Cu@K1",)))
    salt_cached = depict_peptide("K", options=DepictOptions(salts=("tfa:1",)))
    plain_cached = depict_peptide("K")
    assert ga["formula"] != cu["formula"] != salt_cached["formula"] != plain_cached["formula"]
    hits_before = depict._depict_cached.cache_info().hits
    ga2 = depict_peptide("K", options=DepictOptions(labels=("DOTA@K1",), metals=("Ga@K1",)))
    assert ga2["formula"] == ga["formula"]
    assert depict._depict_cached.cache_info().hits == hits_before + 1


# --------------------------------------------------------------------------
# 方向1：可用性提示（只升级报错/只读检查文案，不改变拒绝或绘制规则）
# --------------------------------------------------------------------------


def _depict_error(seq: str, opts: DepictOptions | None = None) -> str:
    with pytest.raises(DepictionError) as exc:
        depict_peptide(seq, options=opts)
    return str(exc.value)


def test_protect_error_hints_candidate_targets() -> None:
    msg = _depict_error("KSK", DepictOptions(protected="fmoc-tbu", protections=("Mtt",)))
    assert "Mtt 是保护基名：请写成 TARGET=Mtt" in msg
    assert "序列中 Mtt 适用位点：K1、K3" in msg
    assert "--protect K=Mtt 或 --protect K1=Mtt" in msg

    msg = _depict_error("KSK", DepictOptions(protected="fmoc-tbu", protections=("C=Mtt",)))
    assert "保护基 Mtt 不适用于残基 C" in msg
    assert "序列中 Mtt 适用位点：K1、K3" in msg

    msg = _depict_error("KSK", DepictOptions(protected="fmoc-tbu", protections=("R1=Mtt",)))
    assert "位点前缀 R 与第 1 位残基 K 不符" in msg
    assert "序列中 Mtt 适用位点：K1、K3" in msg

    msg = _depict_error("KSK", DepictOptions(protected="fmoc-tbu", protections=("K=mtt",)))
    assert "未内置保护基 mtt 的结构模板" in msg
    assert "是否指 Mtt（保护基名区分大小写）" in msg

    msg = _depict_error("KSK", DepictOptions(protected="fmoc-tbu", protections=("K1=OtBu",)))
    assert "第 1 位 K 可用保护基：" in msg
    assert "Mtt" in msg
    assert "序列中没有其他 OtBu 可覆盖位点" in msg

    msg = _depict_error("KSK", DepictOptions(protected="fmoc-tbu", protections=("K=Foo",)))
    assert "未内置保护基 Foo 的结构模板" in msg
    assert "K 可用保护基：" in msg

    msg = _depict_error("KSK", DepictOptions(protected="fmoc-tbu", protections=("foo=Mtt",)))
    assert "无法识别的 --protect 目标 foo" in msg
    assert "本序列可覆盖位点：K1、K3" in msg
    assert "S2" in msg

    msg = _depict_error("KSK", DepictOptions(protections=("K=Mtt",)))
    assert "覆盖保护基需同时指定 --protected 基础形式" in msg
    assert "可选保护形式：none、fmoc-tbu" in msg
    assert "本序列可覆盖位点：K1、K3" in msg


def test_peg_error_hints_discrete_options() -> None:
    msg = _depict_error("K", DepictOptions(labels=("PEG@N",)))
    assert "未内置标记/偶联物 PEG" in msg
    assert "PEG 类须写明离散聚合度（如 PEG4、mPEG12，n=1–24）" in msg
    assert "可选离散写法：PEG1–PEG24、mPEG1–mPEG24" in msg

    msg = _depict_error("K", DepictOptions(labels=("mPEG@N",)))
    assert "未内置标记/偶联物 mPEG" in msg
    assert "可选离散写法：PEG1–PEG24、mPEG1–mPEG24" in msg

    msg = _depict_error("K", DepictOptions(labels=("PEG25@N",)))
    assert "PEG 聚合度超出内置换算范围：PEG25" in msg
    assert "可选：PEG1–PEG24" in msg

    msg = _depict_error("K", DepictOptions(labels=("mPEG0@N",)))
    assert "PEG 聚合度超出内置换算范围：mPEG0" in msg
    assert "可选：mPEG1–mPEG24" in msg


def test_metal_and_salt_error_hints_list_options() -> None:
    msg = _depict_error("K", DepictOptions(labels=("DOTA@K1",), metals=("Al@K1",)))
    assert "未内置金属 Al 的螯合模板" in msg
    assert "已内置金属及形式电荷：" in msg
    assert "Ga（+3）" in msg and "Cu（+2）" in msg
    assert "可用标记：DOTA@K1（示例：Ga@DOTA@K1）" in msg

    msg = _depict_error("K", DepictOptions(metals=("Ga@DOTA@K1",)))
    assert "找不到可连接的螯合剂标记（DOTA/NOTA/TETA/EDTA/NTA" in msg
    assert "可用连接位点：@N、@K1" in msg
    assert "示例：--label DOTA@N --metal Ga@DOTA@N" in msg
    assert "已内置金属（形式电荷）：Ga（+3）" in msg

    msg = _depict_error("K", DepictOptions(labels=("DOTA@K1",), metals=("@DOTA@K1",)))
    assert "金属元素不能为空" in msg
    assert "可用标记：DOTA@K1" in msg

    msg = _depict_error("K", DepictOptions(labels=("DOTA@K1", "NOTA@N"), metals=("Ga",)))
    assert "请用 Ga@TARGET 指定（如 Ga@DOTA@K1 或 Ga@NOTA@N）" in msg

    msg = _depict_error("KSK", DepictOptions(labels=("DOTA@K1",), metals=("Ga@K2",)))
    assert "--metal 目标 K2 未匹配到可用于 Ga 的螯合剂标记（DOTA/NOTA/TETA/EDTA/NTA" in msg
    assert "示例：Ga@DOTA@K1" in msg

    msg = _depict_error("K", DepictOptions(salts=("tfa",)))
    assert "盐形式需显式给出化学计量" in msg
    assert "tfa 是内置盐" in msg
    assert "tfa:<正整数>" in msg

    msg = _depict_error("K", DepictOptions(salts=("tfa=2",)))
    assert (
        "内置盐及写法示例：tfa:1、acetate:1、formate:1、hcl:1、mesylate:1、tosylate:1、"
        "phosphate:1、sulfate:1、citrate:1、succinate:1、maleate:1、oxalate:1"
    ) in msg

    msg = _depict_error("K", DepictOptions(salts=("lactate:1",)))
    assert "未内置盐形式 lactate" in msg
    assert (
        "可用写法：tfa:1、acetate:1、formate:1、hcl:1、mesylate:1、tosylate:1、"
        "phosphate:1、sulfate:1、citrate:1、succinate:1、maleate:1、oxalate:1"
    ) in msg


def test_label_site_error_hints_list_candidates() -> None:
    msg = _depict_error("DEVD", DepictOptions(labels=("Biotin@",)))
    assert "未指定 Biotin 的连接位点" in msg
    assert "可用连接位点：@N" in msg

    msg = _depict_error("DEVD", DepictOptions(labels=("Biotin@X",)))
    assert "无法识别的连接位点 X" in msg
    assert "可用连接位点：@N" in msg

    msg = _depict_error("DEVD", DepictOptions(labels=("Biotin@4",)))
    assert "没有可用的侧链伯胺连接位点" in msg
    assert "可用连接位点：@N" in msg

    msg = _depict_error("KSK", DepictOptions(labels=("Biotin@",)))
    assert "可用连接位点：@N、@K1、@K3" in msg

    msg = _depict_error("[Acetyl]-K", DepictOptions(labels=("Biotin@N",)))
    assert "N 端已有修饰" in msg
    assert "可用连接位点：@K1" in msg

    meta, _mol = build_peptide("KSK", options=DepictOptions(labels=("Biotin",)))
    notes = "\n".join(meta["notes"])
    assert "二维结构式未体现该标记" in notes
    assert "可用连接位点：@N、@K1、@K3" in notes


def test_protect_list_readonly_check(tmp_path: Path, capsys) -> None:
    data = depict.list_protect_options("KSK", protected="fmoc-tbu")
    assert data["ok"] is True
    assert data["proforma"] == "KSK"
    assert data["protected"] == "fmoc-tbu"
    assert "none" in data["protected_options"] and "fmoc-tbu" in data["protected_options"]
    pos1, pos2, pos3 = data["positions"]
    assert pos1["site"] == "K1" and pos1["base_group"] == "Boc"
    assert pos1["overridable"] is True and pos1["type_selector"] == "K"
    assert "Mtt" in pos1["available_groups"]
    assert pos2["residue"] == "S" and pos2["base_group"] == "tBu"
    assert "tBu" in pos2["available_groups"] and "Mtt" not in pos2["available_groups"]
    assert pos3["site"] == "K3"

    none_data = depict.list_protect_options("KSK")
    assert none_data["protected"] == "none"
    assert none_data["positions"][0]["base_group"] == ""
    assert "none" in none_data["protected_options"]

    orn = depict.list_protect_options("KX[Orn]", protected="fmoc-tbu")
    assert orn["positions"][1]["type_selector"] == "Orn"
    assert orn["positions"][1]["site"] == "Orn2"
    assert "Mtt" in orn["positions"][1]["available_groups"]

    s5 = depict.list_protect_options("KX[S5]", protected="fmoc-tbu")
    assert s5["positions"][1]["overridable"] is False
    assert s5["positions"][1]["available_groups"] == []
    assert s5["positions"][1]["note"]

    with pytest.raises(DepictionError) as exc:
        depict.list_protect_options("KSK", protected="bogus")
    assert "未内置保护形式 bogus" in str(exc.value)

    assert main(["depict", "KSK", "--protected", "fmoc-tbu", "--protect-list"]) == 0
    out = capsys.readouterr().out
    assert "位点 1 K｜基础保护基：Boc｜可用 --protect 保护基：" in out
    assert "--protect K=<GROUP>" in out
    assert "位点 3 K" in out

    assert main(["depict", "KSK", "--protected", "fmoc-tbu", "--protect-list", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    assert payload["positions"][0]["site"] == "K1"
    assert payload["positions"][1]["base_group"] == "tBu"

    assert main(["depict", "KSK", "--protected", "bogus", "--protect-list"]) == 2
    assert "未内置保护形式 bogus" in capsys.readouterr().err

    out_dir = tmp_path / "protect-list-out"
    assert main(
        ["analyze", "KSK", "--protected", "fmoc-tbu", "--protect-list", "--out", str(out_dir)]
    ) == 0
    assert "位点 1 K" in capsys.readouterr().out
    assert not out_dir.exists()


# --------------------------------------------------------------------------
# 方向2：证据元数据与人工核实（保护基/金属的脱除条件、正交性、来源、verified 签署）
#         与金属螯合物三维构象禁用
# --------------------------------------------------------------------------

_META_FIELDS = (
    "removal_conditions",
    "orthogonality",
    "sources",
    "verified",
    "verified_by",
    "verified_on",
)


def test_metadata_schema_defaults_unverified() -> None:
    tpl = _tpl()
    groups = tpl["protecting_groups"]
    assert len(groups) == 26
    for key, entry in groups.items():
        for field in _META_FIELDS:
            assert field in entry, (key, field)
        assert entry["verified"] is False, key
        assert entry["verified_by"] == "" and entry["verified_on"] == "", key
        assert entry["sources"] == [], key
        assert isinstance(entry["removal_conditions"], str), key
        assert isinstance(entry["orthogonality"], str), key
    assert "TFA" in groups["Boc"]["removal_conditions"]
    assert "正交保护" in groups["Mtt"]["orthogonality"]
    assert groups["Pbf"]["removal_conditions"] == ""

    metals = tpl["chelation_metals"]
    for key, entry in metals.items():
        assert isinstance(entry, dict), key
        assert entry["charge"] in (2, 3), key
        for field in _META_FIELDS:
            assert field in entry, (key, field)
        assert entry["verified"] is False and entry["sources"] == [], key
        assert entry["removal_conditions"] == "" and entry["orthogonality"] == "", key

    assert depict._metal_charge(3) == 3 and depict._metal_charge({"charge": 2}) == 2
    assert depict._metal_lib_txt({"Ga": 3, "Cu": {"charge": 2}}) == "Ga（+3）、Cu（+2）"
    assert depict._metal_lib_txt(metals).startswith("Ga（+3）")
    assert tpl["version"] == depiction_template_version()


def test_protected_form_metadata_unverified_goes_to_to_verify() -> None:
    res = depict_peptide("KSK", options=DepictOptions(protected="fmoc-tbu"))
    meta = res["metadata"]
    assert [(m["kind"], m["key"]) for m in meta] == [
        ("protecting_group", "Fmoc"),
        ("protecting_group", "Boc"),
        ("protecting_group", "tBu"),
    ]
    for m in meta:
        assert m["verified"] is False and m["conclusion"] == "" and m["evidence"] == []
        assert m["unverified_reason"]
    assert "不在 protecting_groups 元数据表内" in meta[0]["unverified_reason"]
    boc = meta[1]
    assert boc["title"] == "保护基 Boc（叔丁氧羰基）"
    assert boc["removal_conditions"] == "TFA 酸解脱除"
    assert len(res["to_verify"]) == 3
    assert all("未核实—待验证" in t for t in res["to_verify"])
    assert any("保护基 Boc" in t and "TFA 酸解脱除" in t and "来源：未提供" in t for t in res["to_verify"])
    text = depict.render_depiction_text(res)
    assert "待验证（保护基/金属元数据" in text
    assert "已核实元数据" not in text
    assert "保护基 Fmoc" in text
    json.dumps(res, ensure_ascii=False)

    res2 = depict_peptide(
        "KSK", options=DepictOptions(protected="fmoc-tbu", protections=("K1=Mtt",))
    )
    keys = [m["key"] for m in res2["metadata"]]
    assert "Mtt" in keys and keys.count("Mtt") == 1
    mtt = [m for m in res2["metadata"] if m["key"] == "Mtt"][0]
    assert "正交保护" in mtt["orthogonality"]
    assert any("保护基 Mtt" in t for t in res2["to_verify"])

    plain = depict_peptide("KSK")
    assert plain["metadata"] == [] and plain["to_verify"] == []


def test_metal_metadata_unverified_goes_to_to_verify() -> None:
    res = depict_peptide("K", options=DepictOptions(labels=("DOTA@K1",), metals=("Ga@K1",)))
    assert len(res["metadata"]) == 1
    rec = res["metadata"][0]
    assert rec["kind"] == "chelation_metal" and rec["key"] == "Ga"
    assert rec["title"] == "金属 Ga（电荷 +3）"
    assert rec["verified"] is False and rec["conclusion"] == ""
    assert rec["removal_conditions"] == "" and rec["orthogonality"] == ""
    assert len(res["to_verify"]) == 1
    assert "金属 Ga（电荷 +3）" in res["to_verify"][0]
    assert "脱除/脱金属条件与正交性未核实—待验证" in res["to_verify"][0]
    text = depict.render_depiction_text(res)
    assert "待验证（保护基/金属元数据" in text
    assert "金属 Ga（电荷 +3）" in text
    json.dumps(res, ensure_ascii=False)

    cu = depict_peptide("K", options=DepictOptions(labels=("DOTA@K1",), metals=("Cu@K1",)))
    assert cu["metadata"][0]["title"] == "金属 Cu（电荷 +2）"


def test_verified_template_metadata_only_written_as_conclusion(monkeypatch) -> None:
    tpl = copy.deepcopy(_tpl())
    tpl["protecting_groups"]["Boc"].update(
        {
            "verified": True,
            "verified_by": "Ian",
            "verified_on": "2026-12-16",
            "sources": [
                {"type": "doi", "id": "10.0000/test", "note": "测试来源"},
                {"type": "vendor", "id": "CAT-1"},
            ],
            "orthogonality": "与 Fmoc 正交（测试）",
        }
    )
    # 标记 verified: true 但缺签署人/日期/来源 → 仍不得写成结论
    tpl["protecting_groups"]["tBu"].update({"verified": True})
    monkeypatch.setattr(depict, "_templates", lambda: tpl)
    depict._depict_cached.cache_clear()

    res = depict_peptide("KSK", options=DepictOptions(protected="fmoc-tbu"))
    by_key = {m["key"]: m for m in res["metadata"]}
    boc = by_key["Boc"]
    assert boc["verified"] is True
    assert boc["verified_via"] == "内置模板（depiction.yaml）"
    assert "脱除条件——TFA 酸解脱除" in boc["conclusion"]
    assert "正交性——与 Fmoc 正交（测试）" in boc["conclusion"]
    assert "DOI 10.0000/test（测试来源）" in boc["conclusion"]
    assert "签署：Ian，2026-12-16" in boc["conclusion"]
    ev = "\n".join(boc["evidence"])
    assert "文献：DOI 10.0000/test" in ev
    assert "数据库：厂商 CAT-1" in ev
    assert "厂商说明书/目录信息（非独立文献）" in ev
    assert "人工填写：Ian · 2026-12-16" in ev

    tbu = by_key["tBu"]
    assert tbu["verified"] is False and tbu["conclusion"] == ""
    assert "模板标记 verified: true，但缺少" in tbu["unverified_reason"]
    assert "签署人 verified_by" in tbu["unverified_reason"]
    assert "来源 sources" in tbu["unverified_reason"]

    assert not any("保护基 Boc" in t for t in res["to_verify"])
    assert any("保护基 tBu" in t and "缺少" in t for t in res["to_verify"])
    assert any("保护基 Fmoc" in t for t in res["to_verify"])

    text = depict.render_depiction_text(res)
    assert "已核实元数据（人工文献核实并签署，作为结论）：" in text
    assert "保护基 Boc（叔丁氧羰基）：脱除条件——TFA 酸解脱除；正交性——与 Fmoc 正交（测试）" in text

    rep = analyze("KSK", AnalysisContext(protected="fmoc-tbu"))
    md = render_markdown(rep)
    assert "- 已核实元数据（人工文献核实并签署，作为结论）：" in md
    assert "保护基 Boc（叔丁氧羰基）：脱除条件——TFA 酸解脱除" in md
    assert "- 待验证：" in md
    assert rep.structure.to_verify and rep.to_verify_count() >= len(rep.structure.to_verify)
    data = render_json(rep)
    assert data["structure"]["metadata"][1]["verified"] is True
    assert data["structure"]["to_verify"]
    json.dumps(data, ensure_ascii=False)


def test_annotate_sign_protecting_group_and_metal(tmp_path: Path, capsys) -> None:
    out_dir = tmp_path / "out"
    rc = main(
        [
            "annotate", "--target", "protecting_group", "--key", "Mtt", "--field", "verified",
            "--value", "1% TFA/DCM 可选择性脱除（测试结论）", "--author", "Ian",
            "--date", "2026-12-16", "--note", "DOI 10.0000/test", "--out", str(out_dir),
        ]
    )
    assert rc == 0
    printed = capsys.readouterr().out
    assert "target=protecting_group" in printed
    assert "保护基/金属元数据：已核实内容写成结论，未核实仍列入「待验证」。" in printed

    # 缺 author / note / 非 verified 字段均拒绝（退出码 1，不追加）
    assert main(
        ["annotate", "--target", "protecting_group", "--key", "Mtt", "--field", "verified",
         "--value", "x", "--note", "DOI 10.0/x", "--out", str(out_dir)]
    ) == 1
    assert "--author（签署人）" in capsys.readouterr().err
    assert main(
        ["annotate", "--target", "protecting_group", "--key", "Mtt", "--field", "verified",
         "--value", "x", "--author", "Ian", "--out", str(out_dir)]
    ) == 1
    assert "--note（依据/来源" in capsys.readouterr().err
    assert main(
        ["annotate", "--target", "chelation_metal", "--key", "Ga", "--field", "not_verified",
         "--value", "x", "--author", "Ian", "--note", "y", "--out", str(out_dir)]
    ) == 1
    assert "--field 固定填 verified" in capsys.readouterr().err

    manual_path = out_dir / "manual.yaml"
    entries = load_manual(manual_path, ["KSK"])
    assert len(entries) == 1
    assert entries[0].target == "protecting_group" and entries[0].key == "Mtt"

    ctx = AnalysisContext(protected="fmoc-tbu", protections=("K1=Mtt",))
    rep = analyze("KSK", ctx, manual=entries)
    st = rep.structure
    mtt = [m for m in st.metadata if m["key"] == "Mtt"][0]
    assert mtt["verified"] is True
    assert mtt["verified_via"] == "人工签署（annotate）"
    assert mtt["verified_by"] == "Ian" and mtt["verified_on"] == "2026-12-16"
    assert "人工核实签署：Ian，2026-12-16" in mtt["conclusion"]
    assert "1% TFA/DCM 可选择性脱除（测试结论）" in mtt["conclusion"]
    assert "依据/来源：DOI 10.0000/test" in mtt["conclusion"]
    assert any("人工填写：Ian · 2026-12-16" in e for e in mtt["evidence"])
    assert not any("保护基 Mtt" in t for t in st.to_verify)
    assert any("保护基 Boc" in t for t in st.to_verify)
    assert [(e.target, e.key, e.field) for e in rep.manual_entries] == [
        ("protecting_group", "Mtt", "verified")
    ]
    md = render_markdown(rep)
    assert "- 已核实元数据（人工文献核实并签署，作为结论）：" in md
    assert "人工核实签署：Ian，2026-12-16" in md
    assert "| protecting_group | Mtt | verified |" in md
    assert "1% TFA/DCM 可选择性脱除（测试结论）" in md
    assert rep.to_verify_count() == (
        len(rep.profile.unknowns)
        + sum(len(r.to_verify) for r in rep.risks)
        + sum(len(d.to_verify) for d in rep.dimensions)
        + sum(len(s.to_verify) for s in rep.strategies)
        + len(rep.properties.gaps)
        + len(st.to_verify)
        + sum(len(c.to_verify) for c in rep.coupling_advice)
        + sum(len(a.to_verify) for a in rep.swelling_advice)
    )

    # 金属签署：key 大小写不敏感（ga → Ga）
    sign = main(
        [
            "annotate", "--target", "chelation_metal", "--key", "ga", "--field", "verified",
            "--value", "50% TFA 可脱金属（测试结论）", "--author", "Ian",
            "--date", "2026-12-16", "--note", "CSD TEST01", "--out", str(out_dir),
        ]
    )
    assert sign == 0
    capsys.readouterr()
    entries = load_manual(manual_path, ["KSK"])
    ctx_metal = AnalysisContext(labels=("DOTA@K1",), metals=("Ga@K1",))
    rep_metal = analyze("KSK", ctx_metal, manual=entries)
    ga = rep_metal.structure.metadata[0]
    assert ga["kind"] == "chelation_metal" and ga["key"] == "Ga"
    assert ga["verified"] is True
    assert "人工核实签署：Ian，2026-12-16" in ga["conclusion"]
    assert rep_metal.structure.to_verify == []
    assert len(rep_metal.manual_entries) == 1


def test_manual_signature_requires_complete_fields_and_matching_key() -> None:
    ctx = AnalysisContext(protected="fmoc-tbu", protections=("K1=Mtt",))
    incomplete = [
        ManualEntry(target="protecting_group", key="Mtt", field="verified", value="结论",
                    author="", date="2026-12-16", note="DOI 10.0000/test"),
        ManualEntry(target="protecting_group", key="Mtt", field="verified", value="结论",
                    author="Ian", date="2026-12-16", note=""),
        ManualEntry(target="protecting_group", key="Pbf", field="verified", value="结论",
                    author="Ian", date="2026-12-16", note="DOI 10.0000/test"),
    ]
    rep = analyze("KSK", ctx, manual=incomplete)
    assert all(not m["verified"] for m in rep.structure.metadata)
    assert rep.manual_entries == []
    assert any("保护基 Mtt" in t for t in rep.structure.to_verify)
    assert "- 已核实元数据" not in render_markdown(rep)


def test_metal_conformer_is_blocked(tmp_path: Path, capsys) -> None:
    opts = DepictOptions(labels=("DOTA@K1",), metals=("Ga@K1",))
    _info, mol = build_peptide("K", options=opts)
    cmeta, sdf = build_conformer(mol, name="Ga-DOTA-K", ensemble=3)
    assert cmeta["status"] == "未生成"
    assert cmeta["blocked"] is True
    assert sdf == ""
    assert cmeta["atoms"] == 0 and cmeta["energy_kcal_mol"] is None
    assert "金属螯合物不生成三维构象（检测到金属元素：Ga）" in cmeta["note"]
    assert "dative" in cmeta["note"]
    assert "不代表真实配位几何" in cmeta["note"]
    assert cmeta["ensemble"]["kept"] == 0

    res = depict_peptide("K", options=opts, conformer_3d=True)
    assert res["svg"] and res["conformer"]["status"] == "未生成"
    assert res["conformer"]["blocked"] is True
    assert res["sdf"] == ""
    res_ens = depict_peptide("K", options=opts, conformer_ensemble=3)
    assert res_ens["conformer"]["status"] == "未生成"

    rep = analyze(
        "K",
        AnalysisContext(labels=("DOTA@K1",), metals=("Ga@K1",)),
        conformer_3d=True,
        slug="metal-3d-test",
    )
    st = rep.structure
    assert st.status == "已渲染" and st.svg
    assert st.conformer["status"] == "未生成" and st.conformer["blocked"] is True
    assert st.sdf == ""
    data = render_json(rep)
    assert data["structure"]["sdf_file"] is None
    assert "金属螯合物不生成三维构象" in st.conformer["note"]
    assert any("金属 Ga（电荷 +3）" in t for t in st.to_verify)
    md = render_markdown(rep, {"structure": "assets/v1/structure.svg"})
    assert "三维构象：未生成。金属螯合物不生成三维构象" in md
    assert "金属 Ga（电荷 +3）" in md
    json.dumps(data, ensure_ascii=False)

    store = ReportStore(tmp_path / "out")
    store.save(rep)
    report_dir = tmp_path / "out" / "reports" / "metal-3d-test"
    assert (report_dir / "assets" / "v1" / "structure.svg").exists()
    assert not (report_dir / "assets" / "v1" / "structure_3d.sdf").exists()

    sdf_path = tmp_path / "ga.sdf"
    assert main(
        ["depict", "K", "--label", "DOTA@K1", "--metal", "Ga@K1", "--sdf", str(sdf_path)]
    ) == 2
    err = capsys.readouterr().err
    assert "三维构象未生成，无法写入 SDF：金属螯合物不生成三维构象" in err
    assert not sdf_path.exists()
    assert main(
        ["depict", "K", "--label", "DOTA@K1", "--metal", "Ga@K1", "--conformer-3d", "--json"]
    ) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["conformer"]["status"] == "未生成" and payload["conformer"]["blocked"] is True
    assert payload["metadata"][0]["key"] == "Ga" and payload["to_verify"]
    assert not payload["sdf_file"]

    _i, ga_mol = build_peptide("GA")
    ok_meta, ok_sdf = build_conformer(ga_mol, name="GA")
    assert ok_meta["status"] == "已生成" and ok_meta["blocked"] is False and ok_sdf


def test_cli_depict_json_includes_metadata_but_not_sdf_body(tmp_path: Path, capsys) -> None:
    assert main(["depict", "KSK", "--protected", "fmoc-tbu", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert [m["key"] for m in payload["metadata"]] == ["Fmoc", "Boc", "tBu"]
    assert len(payload["to_verify"]) == 3
    assert all(m["verified"] is False for m in payload["metadata"])
    assert "svg" not in payload and "sdf" not in payload
    # manual-init 模板注释包含新 target 说明
    out_dir = tmp_path / "manual-out"
    assert main(["manual-init", "--out", str(out_dir)]) == 0
    capsys.readouterr()
    text = (out_dir / "manual.yaml").read_text(encoding="utf-8")
    assert "protecting_group | chelation_metal" in text
    assert "field 固定填 verified" in text
    assert "value 写核实结论" in text



# --------------------------------------------------------------------------
# 方向3：内置模板扩充（新染料/螯合剂/保护基/盐 + 三唑/硫醚环化反应模板）
# --------------------------------------------------------------------------


def _label_fragments_equivalent(mol, n_acid: int) -> bool:
    patt = Chem.MolFromSmarts("[CX3](=O)[OX2H1]")
    matches = mol.GetSubstructMatches(patt)
    if len(matches) != n_acid:
        return False
    fragments = set()
    for _c_idx, _o_dbl, oh_idx in matches:
        rw = Chem.RWMol(mol)
        rw.RemoveAtom(oh_idx)
        frag = rw.GetMol()
        Chem.SanitizeMol(frag)
        fragments.add(Chem.MolToSmiles(frag))
    return len(fragments) == 1


def test_direction3_new_labels_and_chelator_templates_match_pubchem() -> None:
    tpl = _tpl()
    labels = tpl["labels"]
    acid_patt = Chem.MolFromSmarts("[CX3](=O)[OX2H1]")
    expected = {
        "AMCA": (129367, "C12H11NO4", 233.0688),
        "Mca": (342221, "C12H10O5", 234.0528),
        "Abz": (227, "C7H7NO2", 137.0477),
        "5-TAMRA": (2762602, "C25H22N2O5", 430.1529),
        "6-TAMRA": (2762604, "C25H22N2O5", 430.1529),
    }
    for name, (cid, formula, mono) in expected.items():
        spec = labels[name]
        assert spec["reactive"] == "carboxyl"
        assert spec["source"].startswith(f"PubChem CID {cid}")
        mol = Chem.MolFromSmiles(spec["smiles"])
        assert mol is not None, name
        assert rdMolDescriptors.CalcMolFormula(mol) == formula, name
        assert Descriptors.ExactMolWt(mol) == pytest.approx(mono, abs=1e-3), name
        assert Chem.GetFormalCharge(mol) == 0, name
        assert len(mol.GetSubstructMatches(acid_patt)) == 1, name
    tamra5 = Chem.MolFromSmiles(labels["5-TAMRA"]["smiles"])
    tamra6 = Chem.MolFromSmiles(labels["6-TAMRA"]["smiles"])
    assert Chem.MolToSmiles(tamra5) != Chem.MolToSmiles(tamra6)
    # 罗丹明类闭环内酯式：两个二甲氨基 N + 四环体系（氧杂蒽 + 内酯）
    for mol in (tamra5, tamra6):
        assert rdMolDescriptors.CalcNumRings(mol) == 5
        assert sum(1 for a in mol.GetAtoms() if a.GetSymbol() == "N") == 2
    for name in ("5-TAMRA", "6-TAMRA"):
        assert "闭环内酯式" in tpl["label_notes"][name]

    chel = tpl["chelators"]
    assert set(chel) == {"DOTA", "NOTA", "TETA", "EDTA", "NTA"}
    expect_chel = {
        "DOTA": (4, 3),
        "NOTA": (3, 2),
        "TETA": (4, 3),
        "EDTA": (2, 3),
        "NTA": (1, 2),
    }
    for name, (n_d, o_d) in expect_chel.items():
        assert chel[name]["n_donors"] == n_d and chel[name]["o_donors"] == o_d, name
        assert name in labels, name
        assert "不体现金属离子配位" in tpl["label_notes"][name], name
    expected_chel = {
        "EDTA": (6049, "C10H16N2O8", 292.0907, 4),
        "NTA": (8758, "C6H9NO6", 191.0430, 3),
        "TETA": (450233, "C18H32N4O8", 432.2220, 4),
    }
    for name, (cid, formula, mono, n_acid) in expected_chel.items():
        spec = labels[name]
        assert spec["reactive"] == "carboxyl"
        assert spec["source"].startswith(f"PubChem CID {cid}")
        mol = Chem.MolFromSmiles(spec["smiles"])
        assert mol is not None, name
        assert rdMolDescriptors.CalcMolFormula(mol) == formula, name
        assert Descriptors.ExactMolWt(mol) == pytest.approx(mono, abs=1e-3), name
        assert _label_fragments_equivalent(mol, n_acid), name

    # 新荧光标记经羧基酰化闭环渲染（酰胺键，脱去 H2O）
    rendered = {
        "AMCA@K1": ("AMCA", "C18H23N3O5", 361.1638, 233.0688),
        "Mca@K1": ("Mca", "C18H22N2O6", 362.1478, 234.0528),
        "Abz@K1": ("Abz", "C13H19N3O3", 265.1426, 137.0477),
        "5-TAMRA@K1": ("5-TAMRA", "C31H34N4O6", 558.2478, 430.1529),
        "6-TAMRA@K1": ("6-TAMRA", "C31H34N4O6", 558.2478, 430.1529),
    }
    for label, (key, formula, mono, _label_mono) in rendered.items():
        res = depict_peptide("K", options=DepictOptions(labels=(label,)))
        assert res["ok"] is True, label
        assert res["formula"] == formula, label
        assert res["mono_mass"] == pytest.approx(mono, abs=2e-3), label
        assert res["formal_charge"] == 0
        assert res["form"] == "线性前体 + 标记/偶联物"
        assert res["formula_delta"].startswith("+") and f"（{label}）" in res["formula_delta"]
        assert f"PubChem CID {expected[key][0]}" in "\n".join(res["notes"])
        mol = Chem.MolFromSmiles(res["smiles"])
        assert rdMolDescriptors.CalcMolFormula(mol) == formula


def test_direction3_chelator_labels_bind_metals_and_close_charge_mass() -> None:
    edta = depict_peptide("K", options=DepictOptions(labels=("EDTA@K1",), metals=("Ga@EDTA@K1",)))
    assert edta["formula"] == "C16H25GaN4O9"
    assert edta["mono_mass"] == pytest.approx(486.0877, abs=2e-3)
    assert edta["formal_charge"] == 0
    assert edta["form"] == "线性前体 + 标记/偶联物 + 金属螯合"
    assert edta["formula_delta"] == "+C10H14N2O7（EDTA@K1）；+Ga-H3（金属螯合 Ga@EDTA@K1）"
    assert any("EDTA 2 个叔胺 N + 3 个去质子化游离羧基" in n for n in edta["notes"])
    assert any("总形式电荷 +3 − 去质子化 = +0" in n for n in edta["notes"])
    assert "->" in edta["smiles"]

    edta_cu = depict_peptide("K", options=DepictOptions(labels=("EDTA@K1",), metals=("Cu@EDTA@K1",)))
    assert edta_cu["formula"] == "C16H25CuN4O9"
    assert edta_cu["mono_mass"] == pytest.approx(480.0918, abs=2e-3)
    assert edta_cu["formal_charge"] == -1
    assert "[Cu+2]" in edta_cu["smiles"]

    nta = depict_peptide("K", options=DepictOptions(labels=("NTA@K1",), metals=("Ga@NTA@K1",)))
    assert nta["formula"] == "C12H19GaN3O7"
    assert nta["mono_mass"] == pytest.approx(386.0479, abs=2e-3)
    assert nta["formal_charge"] == 1
    assert nta["formula_delta"] == "+C6H7NO5（NTA@K1）；+Ga-H2（金属螯合 Ga@NTA@K1）"
    assert any("NTA 1 个叔胺 N + 2 个去质子化游离羧基" in n for n in nta["notes"])

    teta = depict_peptide("K", options=DepictOptions(labels=("TETA@K1",), metals=("Ga@TETA@K1",)))
    assert teta["formula"] == "C24H41GaN6O9"
    assert teta["mono_mass"] == pytest.approx(626.2191, abs=2e-3)
    assert teta["formal_charge"] == 0
    assert teta["formula_delta"] == "+C18H30N4O7（TETA@K1）；+Ga-H3（金属螯合 Ga@TETA@K1）"
    assert any("TETA 4 个叔胺 N + 3 个去质子化游离羧基" in n for n in teta["notes"])

    multi = depict_peptide(
        "K", options=DepictOptions(labels=("DOTA@N", "EDTA@K1"), metals=("Ga@N", "Lu@K1"))
    )
    assert multi["formula"] == "C32H48GaLuN8O16"
    assert multi["mono_mass"] == pytest.approx(1044.1852, abs=4e-3)
    assert multi["formal_charge"] == 0
    assert multi["formula_delta"] == (
        "+C16H26N4O7（DOTA@N）；+C10H14N2O7（EDTA@K1）；"
        "+Ga-H3（金属螯合 Ga@N）；+Lu-H3（金属螯合 Lu@K1）"
    )
    assert "[Ga+3]" in multi["smiles"] and "[Lu+3]" in multi["smiles"]
    assert multi["smiles"].count("->") >= 7

    bad_cases = [
        ("KK", DepictOptions(labels=("EDTA@K1",), metals=("Ga@K2",)),
         "--metal 目标 K2 未匹配到可用于 Ga 的螯合剂标记"),
        ("K", DepictOptions(labels=("NTA@K1",), metals=("Ga@NTA@K1", "Cu@NTA@K1")),
         "每个螯合剂标记只结合一个金属离子"),
        ("K", DepictOptions(labels=("EDTA@K1",), metals=("Ga@EDTA@K1",), salts=("tfa:1",)),
         "--salt 与 --metal 不能组合"),
        ("K", DepictOptions(labels=("EDTA",), metals=("Ga@EDTA@K1",)), "找不到可连接的螯合剂标记"),
    ]
    for seq, opts, fragment in bad_cases:
        with pytest.raises(DepictionError) as exc:
            depict_peptide(seq, options=opts)
        assert fragment in str(exc.value), (seq, opts, fragment)


def test_direction3_new_salts_render_as_neutral_adducts(capsys) -> None:
    cases = {
        "mesylate:1": ("C7H18N2O5S", 242.0936, "+CH4O3S（1×甲磺酸（MsOH），盐形式）"),
        "tosylate:1": ("C13H22N2O5S", 318.1249, "+C7H8O3S（1×对甲苯磺酸（TsOH），盐形式）"),
        "phosphate:1": ("C6H17N2O6P", 244.0824, "+H3O4P（1×磷酸，盐形式）"),
        "sulfate:1": ("C6H16N2O6S", 244.0729, "+H2O4S（1×硫酸，盐形式）"),
        "citrate:1": ("C12H22N2O9", 338.1325, "+C6H8O7（1×柠檬酸，盐形式）"),
        "succinate:1": ("C10H20N2O6", 264.1321, "+C4H6O4（1×琥珀酸，盐形式）"),
        "maleate:1": ("C10H18N2O6", 262.1165, "+C4H4O4（1×马来酸，盐形式）"),
        "oxalate:1": ("C8H16N2O6", 236.1008, "+C2H2O4（1×草酸，盐形式）"),
    }
    for spec, (formula, mass, delta) in cases.items():
        res = depict_peptide("K", options=DepictOptions(salts=(spec,)))
        assert res["ok"] is True, spec
        assert res["formula"] == formula, spec
        assert res["mono_mass"] == pytest.approx(mass, abs=2e-3), spec
        assert res["formal_charge"] == 0, spec
        assert res["formula_delta"] == delta, spec
        assert res["form"] == "线性前体 + 盐形式"
        assert "." in res["smiles"]
        assert any("不指定质子转移/质子化位点或离子对" in n for n in res["notes"])

    multi = depict_peptide("K", options=DepictOptions(salts=("mesylate:1", "oxalate:2")))
    assert multi["formula"] == "C11H22N2O13S"
    assert multi["formula_delta"] == (
        "+CH4O3S（1×甲磺酸（MsOH），盐形式）；+C4H4O8（2×草酸，盐形式）"
    )
    upper = depict_peptide("K", options=DepictOptions(salts=("TOSYLATE:1",)))
    assert upper["formula"] == "C13H22N2O5S"
    assert main(["depict", "K", "--salt", "citrate:1", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["formula"] == "C12H22N2O9" and payload["form"] == "线性前体 + 盐形式"


def test_direction3_stbu_and_mmt_groups_and_variants_render() -> None:
    tpl = _tpl()
    for grp, formula in (("StBu", "C4H8S"), ("Mmt", "C20H16O")):
        entry = tpl["protecting_groups"][grp]
        assert entry["formula"] == formula
        assert entry["verified"] is False and entry["sources"] == []
        assert isinstance(entry["removal_conditions"], str) and entry["removal_conditions"]
        assert set(entry["units"]) == {"C", "D-C"}
        assert "PubChem CID" in entry["source"]

    stbu = depict_peptide("CK", options=DepictOptions(protected="fmoc-tbu-stbu"))
    assert stbu["form"] == "Fmoc/tBu-Cys(StBu) 保护形式"
    assert stbu["formula"] == "C33H45N3O7S2"
    assert stbu["mono_mass"] == pytest.approx(659.2699, abs=3e-3)
    assert stbu["formula_delta"] == "+C24H26O4S（Fmoc/tBu-Cys(StBu) 保护形式）"
    assert any("variant_of=fmoc-tbu" in n for n in stbu["notes"])
    assert [m["key"] for m in stbu["metadata"]] == ["Fmoc", "StBu", "Boc"]
    assert any("保护基 StBu（叔丁硫基）" in t and "未核实—待验证" in t for t in stbu["to_verify"])

    mmt = depict_peptide("CK", options=DepictOptions(protected="fmoc-tbu-mmt"))
    assert mmt["form"] == "Fmoc/tBu-Cys(Mmt) 保护形式"
    assert mmt["formula"] == "C49H53N3O8S"
    assert mmt["mono_mass"] == pytest.approx(843.3553, abs=3e-3)
    assert mmt["formula_delta"] == "+C40H34O5（Fmoc/tBu-Cys(Mmt) 保护形式）"
    assert "Mmt" in [m["key"] for m in mmt["metadata"]]

    # --protect 覆盖同样可用，产物与变体一致
    override_stbu = depict_peptide(
        "CK", options=DepictOptions(protected="fmoc-tbu", protections=("C=StBu",))
    )
    assert override_stbu["formula"] == stbu["formula"]
    assert override_stbu["smiles"] == stbu["smiles"]
    assert override_stbu["form"] == "Fmoc/tBu 保护形式（覆盖：C→StBu）"
    override_mmt = depict_peptide(
        "CK", options=DepictOptions(protected="fmoc-tbu", protections=("C=Mmt",))
    )
    assert override_mmt["formula"] == mmt["formula"]
    assert override_mmt["smiles"] == mmt["smiles"]

    # 未保护 Cys 的 fmoc-tbu 不含 StBu/Mmt 净增；D-Cys 同样可保护
    plain = depict_peptide("CK", options=DepictOptions(protected="fmoc-tbu"))
    assert plain["formula"] != stbu["formula"] and plain["formula"] != mmt["formula"]
    d_cys = depict_peptide(
        "X[D-C]K", options=DepictOptions(protected="fmoc-tbu", protections=("C=Mmt",))
    )
    assert d_cys["formula"] == mmt["formula"]
    assert d_cys["smiles"] != mmt["smiles"]  # D-Cys 构型保留

    protect = depict.list_protect_options("CK", protected="fmoc-tbu")
    c_pos = protect["positions"][0]
    assert c_pos["residue"] == "C" and c_pos["base_group"] == "Trt"
    assert "StBu" in c_pos["available_groups"] and "Mmt" in c_pos["available_groups"]
    assert "fmoc-tbu-stbu" in protect["protected_options"]
    assert "fmoc-tbu-mmt" in protect["protected_options"]


def test_direction3_triazole_cyclization_renders_and_refuses(capsys) -> None:
    opts = DepictOptions(
        cyclization="triazole",
        labels=("Azide@N", "Alkyne@K1"),
        triazoles=("N-1",),
    )
    res = depict_peptide("KA", options=opts)
    assert res["ok"] is True
    assert res["formula"] == "C17H26N6O5"
    assert res["mono_mass"] == pytest.approx(394.1965, abs=2e-3)
    assert res["formal_charge"] == 0
    assert res["form"] == "线性前体 + 三唑环化 + 标记/偶联物"
    assert res["formula_delta"] == (
        "+C3H3N3O（Azide@N）；+C5H4O（Alkyne@K1）；"
        "±0（三唑环化 Azide@N+Alkyne@K1，原子守恒）"
    )
    notes = "\n".join(res["notes"])
    assert "三唑环化：Azide@N + Alkyne@K1；" in notes
    assert "1,4-二取代 1,2,3-三唑" in notes
    assert "不表示 1,5-异构体" in notes
    mol = Chem.MolFromSmiles(res["smiles"])
    assert rdMolDescriptors.CalcMolFormula(mol) == "C17H26N6O5"
    assert len(mol.GetSubstructMatches(Chem.MolFromSmarts("[CX2]#[CX2]"))) == 0
    assert len(mol.GetSubstructMatches(Chem.MolFromSmarts("[N-]=[N+]=N"))) == 0
    assert len(mol.GetSubstructMatches(Chem.MolFromSmarts("c1cnnn1"))) == 1
    assert rdMolDescriptors.CalcNumRings(mol) == 2  # 三唑环 + 侧链-主链大环
    assert "[N+]" not in res["smiles"] and "[N-]" not in res["smiles"]

    # 位点顺序与标记参数顺序均不影响产物
    rev = depict_peptide(
        "KA",
        options=DepictOptions(
            cyclization="triazole",
            labels=("Alkyne@K1", "Azide@N"),
            triazoles=("1-N",),
        ),
    )
    assert rev["smiles"] == res["smiles"] and rev["formula"] == res["formula"]
    # 不带 --cyclization 也可由 --triazole 直接触发成环
    bare = depict_peptide(
        "KA", options=DepictOptions(labels=("Azide@N", "Alkyne@K1"), triazoles=("N-1",))
    )
    assert bare["smiles"] == res["smiles"]
    assert bare["form"] == "线性前体 + 三唑环化 + 标记/偶联物"

    # 两个独立配对：N 端叠氮+K1 炔、K2 炔+K3 叠氮
    two = depict_peptide(
        "KKK",
        options=DepictOptions(
            cyclization="triazole",
            labels=("Azide@N", "Alkyne@K1", "Alkyne@K2", "Azide@K3"),
            triazoles=("N-1", "2-3"),
        ),
    )
    assert two["formula"] == "C34H52N12O8"
    assert two["mono_mass"] == pytest.approx(756.4031, abs=3e-3)
    assert two["formal_charge"] == 0
    assert two["formula_delta"].count("±0（三唑环化") == 2
    assert "±0（三唑环化 Azide@N+Alkyne@K1，原子守恒）" in two["formula_delta"]
    assert "±0（三唑环化 Azide@K3+Alkyne@K2，原子守恒）" in two["formula_delta"]
    mol2 = Chem.MolFromSmiles(two["smiles"])
    assert len(mol2.GetSubstructMatches(Chem.MolFromSmarts("c1cnnn1"))) == 2

    hint = depict_peptide(
        "KA",
        options=DepictOptions(cyclization="triazole", labels=("Azide@N", "Alkyne@K1")),
    )
    assert hint["form"] == "线性前体 + 标记/偶联物"
    assert any("环化提示 --cyclization triazole 未给出三唑环化配对" in n for n in hint["notes"])

    bad_cases = [
        ("KA", DepictOptions(labels=("Azide@N", "Alkyne@K1"), triazoles=("N",)),
         "三唑环化配对格式应为 SITE1-SITE2"),
        ("KA", DepictOptions(labels=("Azide@N", "Alkyne@K1"), triazoles=("1-1",)),
         "三唑环化需要两个不同的位点"),
        ("KA", DepictOptions(labels=("Azide@N", "Alkyne@K1"), triazoles=("N-9",)),
         "三唑环化位置 9 超出序列范围（1–2）"),
        ("KA", DepictOptions(labels=("Azide@N", "Alkyne@K1"), triazoles=("N-2",)),
         "三唑环化位点 2 没有标记/偶联物"),
        ("KK", DepictOptions(labels=("Azide@N", "Biotin@K1", "Alkyne@K2"), triazoles=("N-1",)),
         "三唑环化位点 1 的标记为 Biotin@K1，不是 Azide 或 Alkyne"),
        ("KK", DepictOptions(labels=("Azide@N", "Azide@K1"), triazoles=("N-1",)),
         "当前位点 N 与 1 均为 Azide 标记"),
        ("KKK", DepictOptions(
            labels=("Azide@N", "Alkyne@K1", "Alkyne@K2", "Azide@K3"), triazoles=("N-1", "N-2")
         ), "标记 Azide@N 已出现在其他三唑环化配对中"),
        ("KA", DepictOptions(protected="fmoc-tbu", labels=("Azide@N", "Alkyne@K1"), triazoles=("N-1",)),
         "保护形式 Fmoc/tBu 保护形式 与三唑环化冲突"),
    ]
    for seq, o, fragment in bad_cases:
        with pytest.raises(DepictionError) as exc:
            depict_peptide(seq, options=o)
        assert fragment in str(exc.value), (seq, o, fragment)

    assert main(
        [
            "depict", "KA", "--label", "Azide@N", "--label", "Alkyne@K1",
            "--cyclization", "triazole", "--triazole", "N-1", "--json",
        ]
    ) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["form"] == "线性前体 + 三唑环化 + 标记/偶联物"
    assert payload["formula"] == "C17H26N6O5"
    assert "±0（三唑环化 Azide@N+Alkyne@K1，原子守恒）" in payload["formula_delta"]


def test_direction3_thioether_cyclization_renders_and_refuses(capsys) -> None:
    opts = DepictOptions(
        cyclization="thioether",
        labels=("Maleimide@K1",),
        thioethers=("1-2",),
    )
    res = depict_peptide("KC", options=opts)
    assert res["ok"] is True
    assert res["formula"] == "C19H30N4O6S"
    assert res["mono_mass"] == pytest.approx(442.1886, abs=2e-3)
    assert res["formal_charge"] == 0
    assert res["form"] == "线性前体 + 硫醚环化 + 标记/偶联物"
    assert res["formula_delta"] == (
        "+C10H11NO3（Maleimide@K1）；±0（硫醚环化 Maleimide@K1+Cys2，原子守恒）"
    )
    notes = "\n".join(res["notes"])
    assert "硫醚环化：Maleimide@K1 + 第 2 位 C；" in notes
    assert "Michael 加成" in notes
    assert "不表示水解/开环或反应条件" in notes
    mol = Chem.MolFromSmiles(res["smiles"])
    assert rdMolDescriptors.CalcMolFormula(mol) == "C19H30N4O6S"
    assert len(mol.GetSubstructMatches(Chem.MolFromSmarts("[CX3]=[CX3]"))) == 0
    assert len(mol.GetSubstructMatches(Chem.MolFromSmarts("[CX4][SX2]"))) == 2
    assert rdMolDescriptors.CalcNumRings(mol) == 2  # 琥珀酰亚胺环 + 大环
    assert any(a.GetSymbol() == "S" and a.GetTotalNumHs() == 0 for a in mol.GetAtoms())

    rev = depict_peptide(
        "KC",
        options=DepictOptions(cyclization="thioether", labels=("Maleimide@K1",), thioethers=("2-1",)),
    )
    assert rev["smiles"] == res["smiles"] and rev["formula"] == res["formula"]
    nterm = depict_peptide(
        "KC",
        options=DepictOptions(cyclization="thioether", labels=("Maleimide@N",), thioethers=("N-2",)),
    )
    assert nterm["formula"] == "C19H30N4O6S"
    assert nterm["formula_delta"] == (
        "+C10H11NO3（Maleimide@N）；±0（硫醚环化 Maleimide@N+Cys2，原子守恒）"
    )
    assert nterm["smiles"] != res["smiles"]  # N 端连接与 Lys 侧链连接为不同大环
    nterm_mol = Chem.MolFromSmiles(nterm["smiles"])
    assert rdMolDescriptors.CalcMolFormula(nterm_mol) == "C19H30N4O6S"
    assert len(nterm_mol.GetSubstructMatches(Chem.MolFromSmarts("[CX3]=[CX3]"))) == 0
    bare = depict_peptide("KC", options=DepictOptions(labels=("Maleimide@K1",), thioethers=("1-2",)))
    assert bare["smiles"] == res["smiles"]
    assert bare["form"] == "线性前体 + 硫醚环化 + 标记/偶联物"

    hint = depict_peptide("KC", options=DepictOptions(cyclization="thioether", labels=("Maleimide@K1",)))
    assert hint["form"] == "线性前体 + 标记/偶联物"
    assert any("环化提示 --cyclization thioether 未给出硫醚环化配对" in n for n in hint["notes"])

    bad_cases = [
        ("KC", DepictOptions(labels=("Maleimide@K1",), thioethers=("1",)),
         "硫醚环化配对格式应为 SITE1-SITE2"),
        ("KC", DepictOptions(labels=("Maleimide@K1",), thioethers=("1-1",)),
         "硫醚环化需要两个不同的位点"),
        ("KC", DepictOptions(labels=("Maleimide@K1",), thioethers=("1-5",)),
         "硫醚环化位置 5 超出序列范围（1–2）"),
        ("KA", DepictOptions(labels=("Maleimide@K1",), thioethers=("1-2",)),
         "硫醚环化位点 2 既不是未修饰 Cys 残基，也未连接 Maleimide 标记（当前为 A）"),
        ("KC", DepictOptions(labels=("Biotin@K1",), thioethers=("1-2",)),
         "硫醚环化位点 1 的标记为 Biotin@K1，不是 Maleimide"),
        ("KK", DepictOptions(labels=("Maleimide@K1",), thioethers=("1-2",)),
         "硫醚环化位点 2 既不是未修饰 Cys 残基，也未连接 Maleimide 标记（当前为 K）"),
        ("CC", DepictOptions(thioethers=("1-2",)),
         "当前位点 1、2 均为 Cys，未找到 Maleimide 标记"),
        ("KK", DepictOptions(labels=("Maleimide@K1", "Maleimide@K2"), thioethers=("1-2",)),
         "当前位点 1、2 均连接 Maleimide 标记，未找到 Cys 位点"),
        ("KC", DepictOptions(thioethers=("N-2",)),
         "硫醚环化位点 N 未连接 Maleimide 标记（N 端不能作为 Cys 位点）"),
        ("KCC", DepictOptions(labels=("Maleimide@K1",), disulfides=("2-3",), thioethers=("1-2",)),
         "位置 2 的 Cys 已用于二硫键配对，不能再参与硫醚环化"),
        ("KCCK", DepictOptions(labels=("Maleimide@K1", "Maleimide@K4"), thioethers=("1-2", "4-2")),
         "位置 2 已出现在其他硫醚环化配对中"),
        ("KCC", DepictOptions(labels=("Maleimide@K1",), thioethers=("1-2", "1-3")),
         "标记 Maleimide@K1 已出现在其他硫醚环化配对中"),
        ("KC", DepictOptions(protected="fmoc-tbu", labels=("Maleimide@K1",), thioethers=("1-2",)),
         "保护形式 Fmoc/tBu 保护形式 与硫醚环化冲突"),
    ]
    for seq, o, fragment in bad_cases:
        with pytest.raises(DepictionError) as exc:
            depict_peptide(seq, options=o)
        assert fragment in str(exc.value), (seq, o, fragment)

    assert main(
        ["depict", "KC", "--label", "Maleimide@K1", "--thioether", "1-2", "--json"]
    ) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["form"] == "线性前体 + 硫醚环化 + 标记/偶联物"
    assert payload["formula"] == "C19H30N4O6S"
    assert "±0（硫醚环化 Maleimide@K1+Cys2，原子守恒）" in payload["formula_delta"]


def test_direction3_context_report_and_cache_isolation() -> None:
    base = depict_peptide("KA", options=DepictOptions(labels=("Azide@N", "Alkyne@K1")))
    cyc = depict_peptide(
        "KA",
        options=DepictOptions(
            labels=("Azide@N", "Alkyne@K1"), triazoles=("N-1",), cyclization="triazole"
        ),
    )
    assert base["formula"] == cyc["formula"]  # 原子守恒
    assert base["smiles"] != cyc["smiles"]
    assert base["form"] != cyc["form"]
    again = depict_peptide("KA", options=DepictOptions(labels=("Azide@N", "Alkyne@K1")))
    assert again["smiles"] == base["smiles"]
    info0 = depict._depict_cached.cache_info()
    depict_peptide("KA", options=DepictOptions(labels=("Azide@N", "Alkyne@K1")))
    info1 = depict._depict_cached.cache_info()
    assert info1.hits == info0.hits + 1 and info1.currsize == info0.currsize
    depict_peptide(
        "KA",
        options=DepictOptions(
            labels=("Azide@N", "Alkyne@K1"), triazoles=("N-1",), cyclization="triazole"
        ),
    )
    info2 = depict._depict_cached.cache_info()
    assert info2.hits == info1.hits + 1 and info2.currsize == info1.currsize

    base_th = depict_peptide("KC", options=DepictOptions(labels=("Maleimide@K1",)))
    cyc_th = depict_peptide(
        "KC",
        options=DepictOptions(labels=("Maleimide@K1",), thioethers=("1-2",), cyclization="thioether"),
    )
    assert base_th["formula"] == cyc_th["formula"]
    assert base_th["smiles"] != cyc_th["smiles"]

    rep = analyze(
        "KA",
        AnalysisContext(
            cyclization="triazole", labels=["Azide@N", "Alkyne@K1"], triazoles=["N-1"]
        ),
    )
    st = rep.structure
    assert st.status == "已渲染" and st.svg
    assert st.form == "线性前体 + 三唑环化 + 标记/偶联物"
    assert st.hill_formula == "C17H26N6O5"
    assert "±0（三唑环化 Azide@N+Alkyne@K1，原子守恒）" in st.formula_delta

    rep_th = analyze(
        "KC",
        AnalysisContext(cyclization="thioether", labels=["Maleimide@K1"], thioethers=["1-2"]),
    )
    assert rep_th.structure.status == "已渲染"
    assert rep_th.structure.form == "线性前体 + 硫醚环化 + 标记/偶联物"
    assert rep_th.structure.hill_formula == "C19H30N4O6S"

    with pytest.raises(DepictionError) as exc:
        depict_peptide("KA", options=DepictOptions(cyclization="lasso"))
    msg = str(exc.value)
    assert "未支持的环化方式 lasso" in msg
    assert "triazole" in msg and "thioether" in msg


# --------------------------------------------------------------------------
# 方向4：用户自定义模板 overlay（本地 YAML，只增不改，标注未经内置核验，仍走闭环校验）
# --------------------------------------------------------------------------


def _write_overlay(tmp_path: Path, data, name: str = "overlay.yaml") -> Path:
    path = tmp_path / name
    if isinstance(data, str):
        path.write_text(data, encoding="utf-8")
    else:
        path.write_text(
            yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8"
        )
    return path


def _overlay_error(tmp_path: Path, data, *, merge: bool = False) -> str:
    path = _write_overlay(tmp_path, data, "bad.yaml")
    with pytest.raises(OverlayError) as exc:
        ov = load_overlay(str(path))
        if merge:
            merge_overlay(_tpl(), ov)
    return str(exc.value)


def _boc_units() -> dict:
    return copy.deepcopy(_tpl()["protecting_groups"]["Boc"]["units"])


def _full_overlay() -> dict:
    tpl = _tpl()
    return {
        "version": "0.1",
        "name": "测试 overlay",
        "description": "测试用自定义模板",
        "labels": {
            "MyDye": {
                "smiles": "CC(=O)O",
                "source": "内部记录 T-1",
                "note": "自述：乙酸酰化",
            },
            "MyDyeNCS": {
                "smiles": "CN=C=S",
                "source": "内部记录 T-2",
                "reactive": "isothiocyanate",
            },
            "MyDOTA": {
                "smiles": tpl["labels"]["DOTA"]["smiles"],
                "source": "内部记录 C-1",
            },
        },
        "salts": {
            "lactate": {
                "smiles": "CC(O)C(=O)O",
                "formula": "C3H6O3",
                "name": "乳酸（LacOH）",
                "source": "内部记录 S-1",
            }
        },
        "protecting_groups": {
            "BocX": {
                "name": "BocX（测试）",
                "formula": tpl["protecting_groups"]["Boc"]["formula"],
                "units": copy.deepcopy(tpl["protecting_groups"]["Boc"]["units"]),
                "source": "内部记录 G-1",
                "removal_conditions": "自述：酸解脱除",
                "orthogonality": "自述：与 Fmoc 正交",
                "note": "自述备注",
            }
        },
        "protected_forms": {
            "fmoc-tbu-bocx": {
                "variant_of": "fmoc-tbu",
                "overrides": {"K": "BocX"},
                "source": "内部记录 F-1",
            }
        },
        "chelators": {
            "MyDOTA": {"n_donors": 4, "o_donors": 3, "source": "内部记录 C-1"},
        },
        "chelation_metals": {
            "Zr": {
                "charge": 4,
                "source": "内部记录 M-1",
                "removal_conditions": "自述：酸性条件脱除",
                "orthogonality": "自述：与 Fmoc/tBu 不兼容需另行评估",
            }
        },
    }


def test_direction4_overlay_loader_and_merge_are_additive(tmp_path: Path) -> None:
    path = _write_overlay(tmp_path, _full_overlay())
    ov = load_overlay(str(path))
    assert ov.name == "测试 overlay" and ov.version == "0.1"
    assert ov.path == str(path)
    assert set(ov.entries) == {
        "labels", "salts", "protecting_groups", "protected_forms", "chelators", "chelation_metals"
    }
    label = ov.entries["labels"]["MyDye"]
    assert label["custom"] is True
    assert label["reactive"] == "carboxyl" and label["source"] == "内部记录 T-1"
    group = ov.entries["protecting_groups"]["BocX"]
    assert group["custom"] is True and group["verified"] is False
    assert group["verified_by"] == "" and group["verified_on"] == ""
    assert group["sources"] == [{"type": "other", "id": "内部记录 G-1"}]
    metal = ov.entries["chelation_metals"]["Zr"]
    assert metal["custom"] is True and metal["verified"] is False and metal["charge"] == 4
    assert metal["sources"] == [{"type": "other", "id": "内部记录 M-1"}]
    form = ov.entries["protected_forms"]["fmoc-tbu-bocx"]
    assert form["custom"] is True and form["variant_of"] == "fmoc-tbu"
    assert any("用户自定义模板，未经内置核验" in n for n in form["notes"])
    assert ov.source_for("labels", "MyDye") == "内部记录 T-1"
    assert ov.source_for("labels", "Nope") == ""

    base = _tpl()
    before = copy.deepcopy(base)
    merged = merge_overlay(base, ov)
    assert base == before  # 只增不改：内置模板不被修改
    assert "MyDye" not in base["labels"] and "MyDye" not in base["label_notes"]
    assert "MyDye" in merged["labels"] and "Biotin" in merged["labels"]
    assert merged["labels"]["MyDye"]["custom"] is True
    assert merged["labels"]["MyDye"]["reactive"] == "carboxyl"
    assert merged["label_notes"]["MyDye"] == (
        "用户自定义模板，未经内置核验；来源：内部记录 T-1；自述：乙酸酰化"
    )
    assert merged["salts"]["lactate"]["custom"] is True
    assert merged["protecting_groups"]["BocX"]["custom"] is True
    assert merged["protected_forms"]["fmoc-tbu-bocx"]["custom"] is True
    assert merged["chelators"]["MyDOTA"]["custom"] is True
    assert merged["chelation_metals"]["Zr"]["custom"] is True
    assert "Zr" not in base["chelation_metals"]

    # 名称缺省用文件名、版本缺省「未注明」；数字版本转字符串；typed source 识别
    minimal = _write_overlay(
        tmp_path, {"labels": {"Mini": {"smiles": "CC(=O)O", "source": "x"}}}, "mini_ov.yaml"
    )
    mini = load_overlay(str(minimal))
    assert mini.name == "mini_ov" and mini.version == "未注明"
    numeric = _write_overlay(
        tmp_path,
        {"version": 2, "labels": {"Mini": {"smiles": "CC(=O)O", "source": "x"}}},
        "num_ov.yaml",
    )
    assert load_overlay(str(numeric)).version == "2"
    doi = _write_overlay(
        tmp_path,
        {
            "protecting_groups": {
                "BocDOI": {
                    "name": "BocDOI",
                    "formula": "C5H8O2",
                    "units": _boc_units(),
                    "source": "doi:10.1000/example",
                }
            }
        },
        "doi_ov.yaml",
    )
    assert load_overlay(str(doi)).entries["protecting_groups"]["BocDOI"]["sources"] == [
        {"type": "doi", "id": "10.1000/example"}
    ]

    # overlay 文件指纹：空路径 → ""，缺失 → "missing"，内容变更 → 指纹变化
    assert overlay_signature("") == ""
    assert overlay_signature(str(tmp_path / "missing.yaml")) == "missing"
    sig1 = overlay_signature(str(path))
    assert len(sig1) == 64
    path.write_text(path.read_text(encoding="utf-8") + "\n# changed\n", encoding="utf-8")
    assert overlay_signature(str(path)) != sig1


def test_direction4_overlay_schema_validation_rejects_bad_entries(tmp_path: Path) -> None:
    def label(**kw):
        entry = {"smiles": "CC(=O)O", "source": "内部记录 T-1"}
        entry.update(kw)
        return {"labels": {"MyDye": entry}}

    def group(**kw):
        entry = {"name": "G", "formula": "C2H2O", "units": _boc_units(), "source": "内部记录 G-1"}
        entry.update(kw)
        return {"protecting_groups": {"G": entry}}

    def pform(**kw):
        entry = {"variant_of": "fmoc-tbu", "overrides": {"K": "Boc"}, "source": "内部记录 F-1"}
        entry.update(kw)
        return {"protected_forms": {"x": entry}}

    def metal(**kw):
        entry = {"charge": 4, "source": "内部记录 M-1"}
        entry.update(kw)
        return {"chelation_metals": {"Zr": entry}}

    def chel(**kw):
        entry = {"n_donors": 1, "o_donors": 1, "source": "内部记录 C-1"}
        entry.update(kw)
        return {"chelators": {"MyChel": entry}}

    cases = [
        ("", "未定义任何自定义模板"),
        ("- a\n- b\n", "顶层必须是映射"),
        ("just a string\n", "顶层必须是映射"),
        ("labels: [\n", "YAML 解析失败"),
        ("labels:\n  A:\n    smiles: CC(=O)O\n    source: x\n  A:\n    smiles: CCC(=O)O\n    source: y\n",
         "重复键 'A'"),
        ({"version": "1", "foo": 1}, "不允许顶层字段 foo"),
        ({"version": [1], **label()}, "version 必须是字符串或数字"),
        ({"labels": []}, "labels 必须是以模板名为键的映射"),
        ({"labels": {" A": {"smiles": "CC(=O)O", "source": "x"}}}, "模板名首尾不能有空白"),
        ({"labels": {"A@B": {"smiles": "CC(=O)O", "source": "x"}}}, "名称无效"),
        ({"labels": {"PEG3": {"smiles": "CC(=O)O", "source": "x"}}}, "PEGn/mPEGn"),
        ({"labels": {"MyDye": {"smiles": "CC(=O)O"}}}, "缺少 source"),
        ({"labels": {"MyDye": {"smiles": "CC(=O)O", "source": "   "}}}, "缺少 source"),
        (label(source=123), "source 必须是字符串"),
        (label(verified=True), "不允许字段 verified"),
        (label(reactive_site="N"), "不允许字段 reactive_site"),
        ({"labels": {"MyDye": "CC(=O)O"}}, "必须是映射"),
        ({"labels": {"MyDye": {"source": "x"}}}, "缺少 smiles"),
        (label(reactive="amine"), "只能是 carboxyl 或 isothiocyanate"),
        (label(smiles="CC(=O)[O-]"), "必须是电中性分子"),
        (label(smiles="CCO"), "不含游离羧基"),
        (label(smiles="OC(=O)C(C)CC(=O)O"), "含多个非等价羧基"),
        (label(smiles="CC(=O)O", reactive="isothiocyanate"), "不是单一异硫氰酸酯"),
        ({"salts": {"Lactate": {"smiles": "CC(O)C(=O)O", "formula": "C3H6O3", "name": "乳酸", "source": "x"}}},
         "键名须为小写字母开头"),
        ({"salts": {"lactate": {"smiles": "CC(O)C(=O)O", "formula": "C3H6O4", "name": "乳酸", "source": "x"}}},
         "与 smiles 的分子式不一致"),
        ({"salts": {"lactate": {"smiles": "CC(O)C(=O)[O-]", "formula": "C3H5O3", "name": "乳酸", "source": "x"}}},
         "必须是电中性分子"),
        ({"salts": {"lactate": {"smiles": "CC(O)C(=O)O", "formula": "C3H6O3", "source": "x"}}}, "缺少 name"),
        (group(units={"Z": "CC(=O)O"}), "残基选择器 'Z' 无效"),
        (group(units={"K": "CC(=O)O"}), "缺少 D-K"),
        (group(units={"D-K": "CC(=O)O"}), "缺少 K（D-K 必须与 L 型选择器成对）"),
        (group(units={}), "必须是非空映射"),
        (group(units={"K": "CC(=O)[O-]", "D-K": "CC(=O)[O-]"}), "必须是电中性分子"),
        ({"protecting_groups": {"G": {"name": "G", "units": _boc_units(), "source": "x"}}}, "缺少 formula"),
        (pform(notes="abc"), "notes 必须是字符串列表"),
        (pform(variant_of="x"), "不能指向自身"),
        ({"protected_forms": {"x": {"overrides": {"K": "Boc"}, "source": "s"}}}, "缺少 variant_of"),
        (pform(overrides={}), "必须是非空映射"),
        (pform(overrides={"D-K": "Boc"}), "残基选择器 'D-K' 无效"),
        (chel(n_donors=-1), "必须是非负整数"),
        (chel(n_donors=True), "必须是非负整数"),
        (chel(n_donors="1"), "必须是非负整数"),
        (chel(n_donors=0, o_donors=0), "不能同时为 0"),
        ({"chelation_metals": {"zr": {"charge": 2, "source": "x"}}}, "元素符号须为规范写法"),
        ({"chelation_metals": {"Xx": {"charge": 2, "source": "x"}}}, "不是有效元素符号"),
        ({"chelation_metals": {"C": {"charge": 4, "source": "x"}}}, "不是金属元素"),
        (metal(charge=0), "charge 必须是 1–8 的整数"),
        (metal(charge=9), "charge 必须是 1–8 的整数"),
        (metal(charge="3"), "charge 必须是 1–8 的整数"),
        (metal(charge=True), "charge 必须是 1–8 的整数"),
        ({"chelation_metals": {"Zr": {"charge": 4}}}, "缺少 source"),
    ]
    for data, fragment in cases:
        msg = _overlay_error(tmp_path, data)
        assert fragment in msg, (data, fragment, msg)
    path = _write_overlay(tmp_path, "", "empty.yaml")
    with pytest.raises(OverlayError) as exc:
        load_overlay(str(path))
    assert "未定义任何自定义模板" in str(exc.value)
    with pytest.raises(OverlayError) as exc:
        load_overlay("")
    assert "路径不能为空" in str(exc.value)
    with pytest.raises(OverlayError) as exc:
        load_overlay(str(tmp_path / "nope.yaml"))
    assert "文件不存在或不是文件" in str(exc.value)


def test_direction4_overlay_merge_rejects_override_and_bad_references(tmp_path: Path) -> None:
    collision_cases = [
        ({"labels": {"Biotin": {"smiles": "CC(=O)O", "source": "x"}}},
         "labels.Biotin 与内置模板同名"),
        ({"salts": {"tfa": {"smiles": "CC(=O)O", "formula": "C2H4O2", "name": "x", "source": "y"}}},
         "salts.tfa 与内置盐同名"),
        ({"protecting_groups": {"Boc": {"name": "x", "formula": "C5H8O2", "units": _boc_units(), "source": "y"}}},
         "protecting_groups.Boc 与内置保护基同名"),
        ({"protected_forms": {"fmoc-tbu": {"variant_of": "boc-bzl", "overrides": {"K": "Boc"}, "source": "y"}}},
         "protected_forms.fmoc-tbu 与内置保护形式同名"),
        ({"chelators": {"DOTA": {"n_donors": 4, "o_donors": 3, "source": "y"}}},
         "chelators.DOTA 与内置螯合剂同名"),
        ({"chelation_metals": {"Ga": {"charge": 3, "source": "y"}}},
         "chelation_metals.Ga 与内置金属同名"),
    ]
    for data, fragment in collision_cases:
        msg = _overlay_error(tmp_path, data, merge=True)
        assert fragment in msg, (data, fragment, msg)
        assert "只增不改" in msg and "不得覆盖内置模板" in msg

    ref_cases = [
        ({"protected_forms": {"x": {"variant_of": "nope", "overrides": {"K": "Boc"}, "source": "s"}}},
         "引用的基础形式 nope 不存在"),
        ({"protected_forms": {
            "a": {"variant_of": "b", "overrides": {"K": "Boc"}, "source": "s"},
            "b": {"variant_of": "a", "overrides": {"K": "Boc"}, "source": "s"},
        }}, "循环引用（a → b → a）"),
        ({"protected_forms": {"x": {"variant_of": "fmoc-tbu", "overrides": {"K": "Nope"}, "source": "s"}}},
         "引用的保护基 Nope 未定义"),
        ({"protected_forms": {"x": {"variant_of": "fmoc-tbu", "overrides": {"K": "StBu"}, "source": "s"}}},
         "保护基 StBu 缺少残基 K 的保护单元"),
        ({"chelators": {"MyChel": {"n_donors": 1, "o_donors": 1, "source": "s"}}},
         "需要同名标记模板"),
    ]
    for data, fragment in ref_cases:
        msg = _overlay_error(tmp_path, data, merge=True)
        assert fragment in msg, (data, fragment, msg)
    msg = _overlay_error(
        tmp_path,
        {"protected_forms": {"x": {"variant_of": "fmoc-tbu", "overrides": {"K": "StBu"}, "source": "s"}}},
        merge=True,
    )
    assert "适用残基：C" in msg and "protected_forms.x.overrides.K" in msg

    # overlay 错误经 depict_peptide 包装为 DepictionError（带文件路径）；只增不改
    p = _write_overlay(tmp_path, {"labels": {"Biotin": {"smiles": "CC(=O)O", "source": "x"}}}, "ov.yaml")
    msg = _depict_error("K", DepictOptions(labels=("Biotin@N",), overlay=str(p)))
    assert "模板 overlay" in msg and "labels.Biotin 与内置模板同名" in msg


def test_direction4_overlay_custom_label_salt_and_protected_form(tmp_path: Path) -> None:
    p = _write_overlay(tmp_path, _full_overlay())
    ov_path = str(p)

    res = depict_peptide("K", options=DepictOptions(labels=("MyDye@N",), overlay=ov_path))
    assert res["ok"] is True
    assert res["formula"] == "C8H16N2O3"
    assert res["mono_mass"] == pytest.approx(188.1161, abs=2e-3)
    assert res["formal_charge"] == 0
    assert res["form"] == "线性前体 + 标记/偶联物"
    assert res["overlay"] == {"file": str(p), "name": "测试 overlay", "version": "0.1"}
    assert res["custom_templates"] == [{"kind": "label", "key": "MyDye", "source": "内部记录 T-1"}]
    notes = "\n".join(res["notes"])
    assert "标记/偶联物 MyDye：用户自定义模板，未经内置核验；来源：内部记录 T-1；自述：乙酸酰化" in notes
    assert "本次使用 标记/偶联物 MyDye（来源：内部记录 T-1）" in notes
    assert "仍经同一套分子式/单同位素质量/形式电荷闭环校验，不作为内置证据" in notes
    text = depict.render_depiction_text(res)
    assert f"模板overlay：{str(p)}（名称 测试 overlay，版本 0.1）" in text
    assert "自定义模板（未经内置核验）：\n  - 标记/偶联物 MyDye（来源：内部记录 T-1）" in text

    ncs = depict_peptide("K", options=DepictOptions(labels=("MyDyeNCS@K1",), overlay=ov_path))
    assert ncs["formula"] == "C8H17N3O2S"
    assert ncs["mono_mass"] == pytest.approx(219.1041, abs=2e-3)
    assert ncs["formula_delta"] == "+C2H3NS（MyDyeNCS@K1）"
    assert any("异硫氰酸酯" in n or "硫脲" in n for n in ncs["notes"])
    assert ncs["custom_templates"] == [{"kind": "label", "key": "MyDyeNCS", "source": "内部记录 T-2"}]

    salt = depict_peptide("K", options=DepictOptions(salts=("lactate:2",), overlay=ov_path))
    assert salt["formula"] == "C12H26N2O8"
    assert salt["mono_mass"] == pytest.approx(326.1689, abs=3e-3)
    assert salt["formula_delta"] == "+C6H12O6（2×乳酸（LacOH），盐形式）"
    assert salt["form"] == "线性前体 + 盐形式"
    assert salt["custom_templates"] == [{"kind": "salt", "key": "lactate", "source": "内部记录 S-1"}]
    assert "盐形式 lactate：用户自定义模板，未经内置核验（来源：内部记录 S-1）" in salt["notes"]

    form = depict_peptide("KSK", options=DepictOptions(protected="fmoc-tbu-bocx", overlay=ov_path))
    assert form["form"] == "fmoc-tbu-bocx 保护形式"
    assert form["formula"] == "C44H65N5O11"
    assert form["mono_mass"] == pytest.approx(839.4681, abs=3e-3)
    assert form["formula_delta"] == "+C29H34O6（fmoc-tbu-bocx 保护形式）"
    assert form["custom_templates"] == [
        {"kind": "protecting_group", "key": "BocX", "source": "内部记录 G-1"},
        {"kind": "protected_form", "key": "fmoc-tbu-bocx", "source": "内部记录 F-1"},
    ]
    form_notes = "\n".join(form["notes"])
    assert "用户自定义模板，未经内置核验（来源：内部记录 F-1）" in form_notes
    assert "本次使用 保护基 BocX（来源：内部记录 G-1）、保护形式 fmoc-tbu-bocx（来源：内部记录 F-1）" in form_notes
    form_verify = "\n".join(form["to_verify"])
    assert (
        "保护基 BocX（测试）：脱除条件与正交性未核实—待验证（用户自定义模板，未经内置核验；"
        "用户自述描述不作为结论——脱除条件：自述：酸解脱除；正交性：自述：与 Fmoc 正交；"
        "自述说明：自述备注；来源：其它 内部记录 G-1）"
    ) in form_verify
    bocx = [m for m in form["metadata"] if m["key"] == "BocX"]
    assert len(bocx) == 1
    assert bocx[0]["kind"] == "protecting_group"
    assert bocx[0]["custom"] is True
    assert bocx[0]["verified"] is False and bocx[0]["verified_via"] == ""
    assert bocx[0]["unverified_reason"] == "用户自定义模板，未经内置核验"
    assert bocx[0]["note"] == "自述备注"
    assert bocx[0]["sources"] == [{"type": "other", "label": "其它", "id": "内部记录 G-1", "note": ""}]
    builtin_lines = [t for t in form["to_verify"] if "保护基 Fmoc" in t or "保护基 tBu" in t]
    assert len(builtin_lines) == 2 and all("内置候选描述不作为结论" in t for t in builtin_lines)

    override = depict_peptide(
        "KSK", options=DepictOptions(protected="fmoc-tbu", protections=("K=BocX",), overlay=ov_path)
    )
    assert override["formula"] == form["formula"]
    assert override["smiles"] == form["smiles"]
    assert override["form"] == "Fmoc/tBu 保护形式（覆盖：K→BocX）"
    assert override["custom_templates"] == [
        {"kind": "protecting_group", "key": "BocX", "source": "内部记录 G-1"}
    ]

    unused = _write_overlay(
        tmp_path,
        {"labels": {"OtherDye": {"smiles": "CC(=O)O", "source": "内部记录 U-1"}}},
        "unused.yaml",
    )
    plain = depict_peptide("K", options=DepictOptions(overlay=str(unused)))
    assert plain["custom_templates"] == []
    assert plain["overlay"] == {"file": str(unused), "name": "unused", "version": "未注明"}
    assert any("已加载，本次结构未使用其中的自定义模板" in n for n in plain["notes"])

    msg = _depict_error("K", DepictOptions(labels=("MyDye@N",)))
    assert "未内置标记/偶联物 MyDye 的结构模板" in msg


def test_direction4_overlay_custom_chelator_and_metal(tmp_path: Path) -> None:
    p = _write_overlay(tmp_path, _full_overlay())
    ov_path = str(p)

    zr = depict_peptide(
        "K", options=DepictOptions(labels=("MyDOTA@K1",), metals=("Zr@MyDOTA@K1",), overlay=ov_path)
    )
    assert zr["ok"] is True
    assert zr["formula"] == "C22H37N6O9Zr"
    assert zr["mono_mass"] == pytest.approx(619.1669, abs=3e-3)
    assert zr["formal_charge"] == 1
    assert zr["form"] == "线性前体 + 标记/偶联物 + 金属螯合"
    assert zr["formula_delta"] == "+C16H26N4O7（MyDOTA@K1）；+Zr-H3（金属螯合 Zr@MyDOTA@K1）"
    assert zr["custom_templates"] == [
        {"kind": "label", "key": "MyDOTA", "source": "内部记录 C-1"},
        {"kind": "chelator", "key": "MyDOTA", "source": "内部记录 C-1"},
        {"kind": "chelation_metal", "key": "Zr", "source": "内部记录 M-1"},
    ]
    zr_notes = "\n".join(zr["notes"])
    assert "配位按 MyDOTA 4 个 N 给体 + 3 个去质子化游离羧基 计，总形式电荷 +4 − 去质子化 = +1" in zr_notes
    assert (
        "螯合剂 MyDOTA：用户自定义模板，未经内置核验（给体数 N=4、O=3 为使用者自述，"
        "来源：内部记录 C-1）；仍按给体数校验并与结构闭环核对。"
    ) in zr_notes
    assert (
        "金属 Zr：用户自定义模板，未经内置核验（形式电荷 +4 为使用者自述，来源：内部记录 M-1）；"
        "配位与质量仍按闭环校验。"
    ) in zr_notes
    zr_rec = [m for m in zr["metadata"] if m["key"] == "Zr"]
    assert len(zr_rec) == 1
    assert zr_rec[0]["custom"] is True and zr_rec[0]["verified"] is False
    assert zr_rec[0]["unverified_reason"] == "用户自定义模板，未经内置核验"
    zr_verify = "\n".join(zr["to_verify"])
    assert (
        "金属 Zr（电荷 +4）：脱除/脱金属条件与正交性未核实—待验证（用户自定义模板，未经内置核验；"
        "用户自述描述不作为结论——脱除/脱金属条件：自述：酸性条件脱除；"
        "正交性：自述：与 Fmoc/tBu 不兼容需另行评估；来源：其它 内部记录 M-1）"
    ) in zr_verify

    ga = depict_peptide(
        "K", options=DepictOptions(labels=("MyDOTA@K1",), metals=("Ga@MyDOTA@K1",), overlay=ov_path)
    )
    assert ga["formula"] == "C22H37GaN6O9"
    assert ga["mono_mass"] == pytest.approx(598.1878, abs=3e-3)
    assert ga["formal_charge"] == 0
    assert ga["custom_templates"] == [
        {"kind": "label", "key": "MyDOTA", "source": "内部记录 C-1"},
        {"kind": "chelator", "key": "MyDOTA", "source": "内部记录 C-1"},
    ]
    ga_metal = [m for m in ga["metadata"] if m["key"] == "Ga"][0]
    assert ga_metal["custom"] is False
    ga_verify = "\n".join(ga["to_verify"])
    assert "金属 Ga（电荷 +3）" in ga_verify and "内置候选描述不作为结论" in ga_verify
    assert "金属 Ga：用户自定义模板" not in "\n".join(ga["notes"])


def test_direction4_overlay_closed_loop_and_self_report_refusals(tmp_path: Path) -> None:
    data = _full_overlay()
    data["protecting_groups"]["BadG"] = {
        "name": "BadG",
        "formula": "C5H9NO2",
        "units": {"K": "CC(C)(C)OC(=O)", "D-K": "CC(C)(C)OC(=O)"},
        "source": "内部记录 B-1",
    }
    data["protected_forms"]["fmoc-tbu-badg"] = {
        "variant_of": "fmoc-tbu",
        "overrides": {"K": "BadG"},
        "source": "内部记录 B-1",
    }
    bad_form = _write_overlay(tmp_path, data, "bad_form.yaml")
    msg = _depict_error("KSK", DepictOptions(protected="fmoc-tbu-badg", overlay=str(bad_form)))
    assert "结构模板拼接结果与内置解析不一致，拒绝渲染" in msg
    assert "本次使用用户自定义模板（未经内置核验）：保护基 BadG、保护形式 fmoc-tbu-badg" in msg

    data2 = _full_overlay()
    data2["chelators"]["MyDOTA"]["n_donors"] = 3
    bad_chelate = _write_overlay(tmp_path, data2, "bad_chelate.yaml")
    msg = _depict_error(
        "K",
        DepictOptions(labels=("MyDOTA@K1",), metals=("Zr@MyDOTA@K1",), overlay=str(bad_chelate)),
    )
    assert (
        "用户自定义螯合剂 MyDOTA（未经内置核验）的配位给体数与声明不符"
        "（实际 N 4/声明 3，实际游离羧基 3/声明 3），拒绝渲染"
    ) in msg
    assert "请核对 overlay chelators.MyDOTA 的 n_donors/o_donors" in msg

    msg = _depict_error("K", DepictOptions(overlay=str(tmp_path / "nope.yaml")))
    assert "文件不存在或不是文件" in msg


def test_direction4_overlay_protect_list_and_context(tmp_path: Path) -> None:
    p = _write_overlay(tmp_path, _full_overlay())
    ctx = AnalysisContext(overlay=str(p))
    assert ctx.overlay == str(p)
    assert options_from_context(ctx).overlay == str(p)

    data = depict.list_protect_options("KSK", protected="fmoc-tbu-bocx", overlay=str(p))
    assert data["overlay"] == {"file": str(p), "name": "测试 overlay", "version": "0.1"}
    assert data["custom_groups"] == ["BocX"]
    assert data["custom_protected_forms"] == ["fmoc-tbu-bocx"]
    assert "fmoc-tbu-bocx" in data["protected_options"]
    assert data["protected_name"] == "fmoc-tbu-bocx 保护形式"
    assert data["positions"][0]["base_group"] == "BocX"
    assert "BocX" in data["positions"][0]["available_groups"]
    assert "overlay 自定义保护基/保护形式为未经内置核验模板" in data["note"]
    text = depict.render_protect_list_text(data)
    assert f"模板overlay：{str(p)}（名称 测试 overlay，版本 0.1）" in text
    assert "自定义保护基（未经内置核验）：BocX" in text
    assert "自定义保护形式（未经内置核验）：fmoc-tbu-bocx" in text
    assert "位点 1 K｜基础保护基：BocX｜" in text

    base = depict.list_protect_options("KSK", protected="fmoc-tbu")
    assert base["overlay"] is None
    assert base["custom_groups"] == [] and base["custom_protected_forms"] == []
    assert "fmoc-tbu-bocx" not in base["protected_options"]
    with pytest.raises(DepictionError):
        depict.list_protect_options("KSK", protected="fmoc-tbu-bocx")
    bad = _write_overlay(tmp_path, {"labels": {"X": {"smiles": "CC(=O)O"}}}, "bad.yaml")
    with pytest.raises(DepictionError) as exc:
        depict.list_protect_options("KSK", overlay=str(bad))
    assert "缺少 source" in str(exc.value)


def test_direction4_overlay_report_json_markdown_and_cli(tmp_path: Path, capsys) -> None:
    p = _write_overlay(tmp_path, _full_overlay())
    rep = analyze("K", AnalysisContext(labels=["MyDye@N"], overlay=str(p)))
    st = rep.structure
    assert st.status == "已渲染" and st.svg
    assert st.form == "线性前体 + 标记/偶联物"
    assert st.hill_formula == "C8H16N2O3"
    assert st.overlay == {"file": str(p), "name": "测试 overlay", "version": "0.1"}
    assert st.custom_templates == [{"kind": "label", "key": "MyDye", "source": "内部记录 T-1"}]

    md = render_markdown(rep, {"structure": "assets/v1/structure.svg"})
    assert "含 overlay 自定义模板（未经内置核验）" in md
    assert f"- 模板 overlay：`{p}`（名称 测试 overlay，版本 0.1）" in md
    assert "- 用户自定义模板（未经内置核验）：" in md
    assert "  - 标记/偶联物 `MyDye`（来源：内部记录 T-1）" in md
    assert "仍经同一套分子式/单同位素质量/形式电荷闭环校验，不作为内置证据" in md

    data = render_json(rep)
    assert data["structure"]["overlay"] == {"file": str(p), "name": "测试 overlay", "version": "0.1"}
    assert data["structure"]["custom_templates"] == [
        {"kind": "label", "key": "MyDye", "source": "内部记录 T-1"}
    ]

    assert main(["analyze", "K", "--label", "MyDye@N", "--overlay", str(p), "--stdout"]) == 0
    out_md = capsys.readouterr().out
    assert "- 用户自定义模板（未经内置核验）：" in out_md
    assert "标记/偶联物 `MyDye`（来源：内部记录 T-1）" in out_md

    assert main(["depict", "K", "--label", "MyDye@N", "--overlay", str(p), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["formula"] == "C8H16N2O3" and payload["form"] == "线性前体 + 标记/偶联物"
    assert payload["overlay"] == {"file": str(p), "name": "测试 overlay", "version": "0.1"}
    assert payload["custom_templates"] == [{"kind": "label", "key": "MyDye", "source": "内部记录 T-1"}]

    assert main(
        ["depict", "K", "--label", "MyDye@N", "--overlay", str(p), "--svg", str(tmp_path / "k.svg")]
    ) == 0
    txt = capsys.readouterr().out
    assert "模板overlay：" in txt and "自定义模板（未经内置核验）：" in txt
    assert "标记/偶联物 MyDye（来源：内部记录 T-1）" in txt

    assert main(["depict", "KSK", "--protected", "fmoc-tbu-bocx", "--protect-list", "--overlay", str(p)]) == 0
    plist = capsys.readouterr().out
    assert "自定义保护基（未经内置核验）：BocX" in plist
    assert "自定义保护形式（未经内置核验）：fmoc-tbu-bocx" in plist
    assert main(
        ["depict", "KSK", "--protected", "fmoc-tbu-bocx", "--protect-list", "--overlay", str(p), "--json"]
    ) == 0
    plist_json = json.loads(capsys.readouterr().out)
    assert plist_json["overlay"]["name"] == "测试 overlay"
    assert plist_json["custom_groups"] == ["BocX"]
    assert plist_json["custom_protected_forms"] == ["fmoc-tbu-bocx"]
    assert main(["analyze", "KSK", "--protected", "fmoc-tbu", "--protect-list", "--overlay", str(p)]) == 0
    assert "自定义保护基（未经内置核验）：BocX" in capsys.readouterr().out
    assert main(
        ["depict", "KSK", "--protected", "fmoc-tbu", "--protect", "K=BocX", "--overlay", str(p), "--json"]
    ) == 0
    override = json.loads(capsys.readouterr().out)
    assert override["formula"] == "C44H65N5O11"
    assert override["custom_templates"] == [
        {"kind": "protecting_group", "key": "BocX", "source": "内部记录 G-1"}
    ]

    out_dir = tmp_path / "out"
    assert main(["analyze", "K", "--label", "MyDye@N", "--overlay", str(p), "--out", str(out_dir)]) == 0
    capsys.readouterr()
    saved = json.loads(next(out_dir.rglob("v1.json")).read_text(encoding="utf-8"))
    assert saved["structure"]["overlay"]["name"] == "测试 overlay"
    assert saved["structure"]["custom_templates"] == [
        {"kind": "label", "key": "MyDye", "source": "内部记录 T-1"}
    ]
    saved_md = next(out_dir.rglob("v1.md")).read_text(encoding="utf-8")
    assert "- 用户自定义模板（未经内置核验）：" in saved_md

    bad = _write_overlay(tmp_path, {"labels": {"MyDye": {"smiles": "CC(=O)O"}}}, "bad.yaml")
    assert main(["depict", "K", "--label", "MyDye@N", "--overlay", str(bad), "--json"]) == 2
    err = capsys.readouterr().err
    assert "错误：" in err and "缺少 source" in err
    assert main(["depict", "KSK", "--protected", "fmoc-tbu", "--protect-list", "--overlay", str(bad)]) == 2
    assert "缺少 source" in capsys.readouterr().err
    out_bad = tmp_path / "out_bad"
    assert main(["analyze", "K", "--label", "MyDye@N", "--overlay", str(bad), "--out", str(out_bad)]) == 0
    capsys.readouterr()
    bad_md = next(out_bad.rglob("v1.md")).read_text(encoding="utf-8")
    assert "二维结构式：未渲染。模板 overlay" in bad_md and "缺少 source" in bad_md
    bad_rep = analyze("K", AnalysisContext(labels=["MyDye@N"], overlay=str(bad)))
    assert bad_rep.structure.status == "未渲染"
    assert "缺少 source" in bad_rep.structure.reason


def test_direction4_overlay_cache_isolation(tmp_path: Path) -> None:
    p1 = _write_overlay(
        tmp_path,
        {"labels": {"MyDye": {"smiles": "CC(=O)O", "source": "内部记录 T-1"}}},
        "ov1.yaml",
    )
    r1 = depict_peptide("K", options=DepictOptions(labels=("MyDye@N",), overlay=str(p1)))
    assert r1["formula"] == "C8H16N2O3"
    info0 = depict._depict_cached.cache_info()
    r1b = depict_peptide("K", options=DepictOptions(labels=("MyDye@N",), overlay=str(p1)))
    info1 = depict._depict_cached.cache_info()
    assert r1b["smiles"] == r1["smiles"]
    assert info1.hits == info0.hits + 1 and info1.currsize == info0.currsize

    # 同一路径文件内容变更 → 指纹变化 → 不得命中旧缓存
    p1.write_text(
        yaml.safe_dump(
            {"labels": {"MyDye": {"smiles": "CCC(=O)O", "source": "内部记录 T-2"}}},
            allow_unicode=True,
        ),
        encoding="utf-8",
    )
    r2 = depict_peptide("K", options=DepictOptions(labels=("MyDye@N",), overlay=str(p1)))
    assert r2["formula"] == "C9H18N2O3"
    assert r2["smiles"] != r1["smiles"]
    assert r2["custom_templates"][0]["source"] == "内部记录 T-2"

    # 两个不同路径的 overlay 定义同名但不同 SMILES → 互不污染
    p2 = _write_overlay(
        tmp_path,
        {"labels": {"MyDye": {"smiles": "CCCC(=O)O", "source": "内部记录 T-3"}}},
        "ov2.yaml",
    )
    r3 = depict_peptide("K", options=DepictOptions(labels=("MyDye@N",), overlay=str(p2)))
    assert r3["formula"] == "C10H20N2O3"
    assert r3["custom_templates"][0]["source"] == "内部记录 T-3"

    # 不带 overlay 的调用仍拒绝自定义标记，且不受带 overlay 的缓存影响
    for _ in range(2):
        with pytest.raises(DepictionError):
            depict_peptide("K", options=DepictOptions(labels=("MyDye@N",)))


# --------------------------------------------------------------------------
# 方向5：表示能力扩展（同位素 / 轴向水 / 反离子 / 显式质子化 / 树脂 / 支化 PEG）
# --------------------------------------------------------------------------


def test_direction5_templates_add_branched_peg_counterions_and_resins() -> None:
    tpl = _tpl()
    assert tpl["version"] == "2026-12-29.1"
    assert depiction_template_version() == "2026-12-29.1"

    fams = tpl["branched_label_families"]
    assert set(fams) == {"2armPEG", "3armPEG"}
    for key, arms, label in (("2armPEG", 2, "二臂"), ("3armPEG", 3, "三臂")):
        fam = fams[key]
        assert fam["arms"] == arms and fam["n_min"] == 1 and fam["n_max"] == 24
        assert fam["arm_prefix"] == "CO" and fam["arm_repeat"] == "CCO" and fam["arm_suffix"] == "C"
        assert fam["reactive"] == "carboxyl"
        assert "每条臂 n=1–24" in fam["description"] and label in fam["description"]
        assert fam["source"] and "非特定厂商产品" in fam["source"]
        assert f"{key}n" in tpl["label_notes"]
    assert "二臂支化 mPEG 羧酸" in tpl["label_notes"]["2armPEGn"]
    assert "总重复单元数 2n" in tpl["label_notes"]["2armPEGn"]
    assert "三臂支化 mPEG 羧酸" in tpl["label_notes"]["3armPEGn"]
    assert "总重复单元数 3n" in tpl["label_notes"]["3armPEGn"]
    assert "不指向特定厂商产品或支化度分布" in tpl["label_notes"]["2armPEGn"]

    ci = tpl["counterions"]
    assert set(ci) == {"cl", "br", "tfa", "acetate", "formate", "mesylate", "tosylate", "na", "k"}
    for key in ("cl", "br", "tfa", "acetate", "formate", "mesylate", "tosylate"):
        assert ci[key]["charge"] == -1, key
    for key in ("na", "k"):
        assert ci[key]["charge"] == 1, key
    for key, entry in ci.items():
        ion = Chem.MolFromSmiles(entry["smiles"])
        assert ion is not None, key
        assert Chem.GetFormalCharge(ion) == entry["charge"], key
        formula = re.sub(r"[+-]\d*$", "", rdMolDescriptors.CalcMolFormula(ion))
        assert formula == entry["formula"], key
        assert entry["name"] and entry["source"] and entry["note"]

    resins = tpl["resins"]
    assert set(resins) == {"wang", "2-ctc", "rink-amide", "sieber"}
    expected_formulas = {"wang": "C8H9O2", "2-ctc": "C19H14ClO", "rink-amide": "C16H18NO3", "sieber": "C14H12NO2"}
    for key, entry in resins.items():
        mol = Chem.MolFromSmiles(entry["smiles"])
        assert mol is not None and entry["smiles"].count("*") == 1, key
        assert entry["formula"] == expected_formulas[key], key
        assert rdMolDescriptors.CalcMolFormula(mol).replace("*", "") == entry["formula"], key
        assert entry["reactive"] in {"hydroxyl", "amine"}, key
        assert entry["name"] and entry["cleavage"] and entry["source"] and entry["note"]
    assert "C 端为游离羧酸" in resins["wang"]["cleavage"]
    assert "C 端为酰胺" in resins["rink-amide"]["cleavage"]
    assert "2-氯三苯甲基" in resins["2-ctc"]["description"]
    assert resins["sieber"]["reactive"] == "amine"
    assert "C 端为酰胺" in resins["sieber"]["cleavage"] and "1% TFA" in resins["sieber"]["cleavage"]
    assert "Sieber" in resins["sieber"]["source"] and "10.1016/S0040-4039(00)96055-6" in resins["sieber"]["source"]
    assert "氧杂蒽" in resins["sieber"]["description"]
    assert "四种连接子" in tpl["resin_notes"]["scope"] and "sieber" in tpl["resin_notes"]["scope"]
    assert tpl["resin_notes"]["scope"]
    assert "protonation" in tpl["salt_notes"] and "counterion" in tpl["salt_notes"]["combination"]


def test_direction5_branched_peg_labels_render_and_refuse(tmp_path: Path) -> None:
    tpl = _tpl()
    lm2 = depict._label_material(tpl, "2armPEG1")
    assert lm2["family"] == "2armPEG" and lm2["n"] == 1 and lm2["arms"] == 2
    assert lm2["display"] == "2armPEG1" and lm2["reactive"] == "carboxyl"
    assert lm2["note_key"] == "2armPEGn"
    assert lm2["smiles"] == "O=C(O)COC(COCCOC)COCCOC"
    lm3 = depict._label_material(tpl, "3armPEG2")
    assert lm3["family"] == "3armPEG" and lm3["n"] == 2 and lm3["arms"] == 3
    assert lm3["display"] == "3armPEG2" and lm3["note_key"] == "3armPEGn"

    r2 = depict_peptide("K", options=DepictOptions(labels=("2armPEG1@N",)))
    assert r2["ok"] is True
    assert r2["formula"] == "C17H34N2O8"
    assert r2["mono_mass"] == pytest.approx(394.2315, abs=2e-3)
    assert r2["formal_charge"] == 0
    assert r2["form"] == "线性前体 + 标记/偶联物"
    assert r2["formula_delta"] == "+C11H20O6（2armPEG1@N）"
    assert any("离散通式 2armPEGn（二臂支化 mPEG 羧酸，n=1–24）" in n for n in r2["notes"])
    assert any("总重复单元数 2n" in n for n in r2["notes"])
    assert any("不指向特定厂商产品或支化度分布" in n for n in r2["notes"])

    r3 = depict_peptide("K", options=DepictOptions(labels=("3armPEG2@N",)))
    assert r3["formula"] == "C28H56N2O13"
    assert r3["mono_mass"] == pytest.approx(628.3782, abs=2e-3)
    assert r3["formula_delta"] == "+C22H42O11（3armPEG2@N）"
    assert any("离散通式 3armPEGn（三臂支化 mPEG 羧酸，n=1–24）" in n for n in r3["notes"])
    assert any("总重复单元数 3n" in n for n in r3["notes"])

    upper = depict_peptide("K", options=DepictOptions(labels=("2armPEG2@N",)))
    lower = depict_peptide("K", options=DepictOptions(labels=("2armpeg2@N",)))
    assert upper["formula"] == lower["formula"] == "C21H42N2O10"
    assert upper["mono_mass"] == pytest.approx(482.2839, abs=2e-3)
    assert upper["formula_delta"] == "+C15H28O8（2armPEG2@N）"
    assert lower["formula_delta"] == "+C15H28O8（2armpeg2@N）"

    bad_cases = [
        ("2armPEG0@N", "PEG 聚合度超出内置换算范围：2armPEG0"),
        ("2armPEG0@N", "2armPEGn 仅支持每条臂 n=1–24；可选：2armPEG1–2armPEG24，须显式写出离散聚合度"),
        ("3armPEG25@N", "PEG 聚合度超出内置换算范围：3armPEG25"),
        ("3armPEG25@N", "3armPEGn 仅支持每条臂 n=1–24；可选：3armPEG1–3armPEG24"),
        ("4armPEG1@N", "未内置标记/偶联物 4armPEG1 的结构模板"),
        ("4armPEG1@N", "可选支化写法：2armPEG1–2armPEG24、3armPEG1–3armPEG24"),
        ("PEG@N", "可选支化写法：2armPEG1–2armPEG24、3armPEG1–3armPEG24"),
    ]
    for label, fragment in bad_cases:
        msg = _depict_error("K", DepictOptions(labels=(label,)))
        assert fragment in msg, (label, fragment)

    bad = _write_overlay(
        tmp_path,
        {"labels": {"2armPEG3": {"smiles": "CC(=O)O", "source": "内部记录 T-1"}}},
        "bad_branch.yaml",
    )
    with pytest.raises(OverlayError) as exc:
        load_overlay(str(bad))
    assert "与内置支化 PEG 通式（2armPEGn/3armPEGn）命名冲突" in str(exc.value)


def test_direction5_isotope_metals_adjust_exact_mass_only() -> None:
    base = depict_peptide("K", options=DepictOptions(labels=("DOTA@K1",), metals=("Ga@K1",)))
    ga68 = depict_peptide("K", options=DepictOptions(labels=("DOTA@K1",), metals=("68Ga@K1",)))
    assert ga68["formula"] == base["formula"] == "C22H37GaN6O9"
    assert ga68["formal_charge"] == 0
    assert ga68["mono_mass"] == pytest.approx(597.1902, abs=2e-3)
    assert base["mono_mass"] - ga68["mono_mass"] == pytest.approx(0.9976, abs=3e-3)
    assert ga68["formula_delta"] == "+C16H26N4O7（DOTA@K1）；+Ga-H3（金属螯合 68Ga@K1）"
    assert "[68Ga+3]" in ga68["smiles"]
    assert any(
        "指定为核素 68Ga（质量数 68；核素质量 67.927980 Da，取自 RDKit 周期表）" in n
        for n in ga68["notes"]
    )
    assert any("相对最常见同位素（68.925574 Da）精确质量差 -0.997594 Da" in n for n in ga68["notes"])
    assert any(
        "分子式不体现同位素差异；不表示同位素丰度/比活度/放射化学纯度或核素来源" in n
        for n in ga68["notes"]
    )
    metal_note = next(n for n in ga68["notes"] if n.startswith("金属螯合："))
    assert metal_note.startswith("金属螯合：68Ga（形式电荷 +3）")
    assert "精确质量按指定核素（68Ga）与其余元素最常见同位素组成" in metal_note
    assert "不指定配位几何、轴向水、第二配位层或抗衡离子" in metal_note
    assert ga68["metadata"][0]["title"] == "金属 68Ga（电荷 +3）"
    assert ga68["metadata"][0]["key"] == "Ga"
    assert base["metadata"][0]["title"] == "金属 Ga（电荷 +3）"
    assert any("不指定配位几何、轴向水、第二配位层、抗衡离子或同位素" in n for n in base["notes"])

    lu = depict_peptide("K", options=DepictOptions(labels=("DOTA@K1",), metals=("177Lu@K1",)))
    assert lu["formula"] == "C22H37LuN6O9"
    assert lu["mono_mass"] == pytest.approx(706.206, abs=3e-3)
    assert lu["formal_charge"] == 0
    assert "[177Lu+3]" in lu["smiles"]
    assert lu["formula_delta"] == "+C16H26N4O7（DOTA@K1）；+Lu-H3（金属螯合 177Lu@K1）"

    cu = depict_peptide("K", options=DepictOptions(labels=("DOTA@K1",), metals=("64Cu@K1",)))
    assert cu["formula"] == "C22H37CuN6O9" and cu["formal_charge"] == -1
    assert cu["mono_mass"] == pytest.approx(593.192, abs=3e-3)
    assert "[64Cu+2]" in cu["smiles"]

    multi = depict_peptide(
        "K", options=DepictOptions(labels=("DOTA@K1", "NOTA@N"), metals=("68Ga@K1", "In@N"))
    )
    assert multi["formula"] == "C34H54GaInN9O14"
    assert multi["mono_mass"] == pytest.approx(995.2109, abs=3e-3)
    assert [m["title"] for m in multi["metadata"]] == ["金属 68Ga（电荷 +3）", "金属 In（电荷 +3）"]
    assert any("指定为核素 68Ga" in n for n in multi["notes"])
    assert not any("核素 In" in n for n in multi["notes"])

    bad_cases = [
        (
            "0Ga@K1",
            "无法识别的金属/核素写法 0Ga：同位素写法为 <质量数><元素符号>（如 68Ga、177Lu、64Cu，质量数为正整数）",
        ),
        ("Ga68@K1", "无法识别的金属/核素写法 Ga68：同位素写法为 <质量数><元素符号>"),
        ("300Ga@K1", "未收录核素 300Ga（核素质量未内置，不猜测同位素质量"),
        ("300Ga@K1", "示例：Ga@DOTA@K1 或 68Ga@DOTA@K1"),
        ("89Zr@K1", "未内置金属 89Zr 的螯合模板（不猜测价态/配位"),
    ]
    for spec, fragment in bad_cases:
        msg = _depict_error("K", DepictOptions(labels=("DOTA@K1",), metals=(spec,)))
        assert fragment in msg, (spec, fragment)


def test_direction5_axial_water_is_explicit_metal_ligand() -> None:
    base = depict_peptide("K", options=DepictOptions(labels=("DOTA@N",), metals=("68Ga@N",)))
    hydrated = depict_peptide(
        "K", options=DepictOptions(labels=("DOTA@N",), metals=("68Ga@N",), axial_water=2)
    )
    assert hydrated["form"] == "线性前体 + 标记/偶联物 + 金属螯合 + 轴向水"
    assert hydrated["formula"] == "C22H41GaN6O11"
    assert hydrated["mono_mass"] == pytest.approx(633.2113, abs=3e-3)
    assert hydrated["formal_charge"] == 0
    assert hydrated["formula_delta"] == (
        "+C16H26N4O7（DOTA@N）；+Ga-H3（金属螯合 68Ga@N）；+H4O2（轴向水 2×H2O，68Ga@N）"
    )
    assert hydrated["smiles"].count("<-[OH2]") == 2
    assert hydrated["mono_mass"] - base["mono_mass"] == pytest.approx(2 * H2O_MONO, abs=3e-3)
    metal_note = next(n for n in hydrated["notes"] if n.startswith("金属螯合："))
    assert "精确质量按指定核素（68Ga）与其余元素最常见同位素组成，并计入轴向水 2×H2O" in metal_note
    assert "不指定配位几何、第二配位层或抗衡离子" in metal_note
    wn = next(n for n in hydrated["notes"] if n.startswith("轴向水："))
    assert "按显式声明为每个金属螯合中心添加 2 个水分子配体" in wn
    assert "共 1 个金属中心、2×H2O" in wn
    assert "水分子数目由使用者给出，非内置结论" in wn
    assert "不推断实际配位数/配位几何/水分子取向/质子交换或第二配位层" in wn
    assert "精确质量与分子式计入这些 H2O" in wn

    zero = depict_peptide(
        "K", options=DepictOptions(labels=("DOTA@N",), metals=("68Ga@N",), axial_water=0)
    )
    assert zero["formula"] == base["formula"] and zero["formula_delta"] == base["formula_delta"]
    assert zero["form"] == base["form"]
    assert not any(n.startswith("轴向水：") for n in zero["notes"])

    multi = depict_peptide(
        "K",
        options=DepictOptions(
            labels=("NOTA@N", "NOTA@K1"), metals=("In@N", "In@K1"), axial_water=1
        ),
    )
    assert multi["formula"] == "C30H52In2N8O14"
    assert multi["mono_mass"] == pytest.approx(978.1681, abs=4e-3)
    assert multi["formal_charge"] == 2
    assert multi["formula_delta"].count("+H2O（轴向水 1×H2O，In@") == 2
    assert multi["smiles"].count("<-[OH2]") == 2
    assert any("共 2 个金属中心、2×H2O" in n for n in multi["notes"])

    assert "--axial-water 需配合 --metal" in _depict_error("K", DepictOptions(axial_water=2))
    for n in (5, -1):
        msg = _depict_error(
            "K", DepictOptions(labels=("DOTA@N",), metals=("Ga@N",), axial_water=n)
        )
        assert f"轴向水数目须为 0–4 的整数（当前：{n}）" in msg
        assert "不推断实际配位数或配位几何，轴向水只能显式声明" in msg
    msg = _depict_error(
        "K", DepictOptions(labels=("DOTA@N",), metals=("Ga@N",), axial_water="abc")  # type: ignore[arg-type]
    )
    assert "轴向水数目须为 0–4 的整数（当前：-1）" in msg
    msg = _depict_error(
        "K",
        DepictOptions(labels=("DOTA@N",), metals=("Ga@N",), axial_water=1, salts=("tfa:1",)),
    )
    assert "--salt 与 --metal 不能组合" in msg


def test_direction5_counterions_balance_metal_charge_and_refuse() -> None:
    in_cl = depict_peptide(
        "K", options=DepictOptions(labels=("NOTA@N",), metals=("In@N",), counterions=("cl:1",))
    )
    assert in_cl["ok"] is True
    assert in_cl["form"] == "线性前体 + 标记/偶联物 + 金属螯合 + 反离子"
    assert in_cl["formula"] == "C18H31ClInN5O7"
    assert in_cl["mono_mass"] == pytest.approx(579.0951, abs=3e-3)
    assert in_cl["formal_charge"] == 0
    assert in_cl["formula_delta"] == (
        "+C12H19N3O5（NOTA@N）；+In-H2（金属螯合 In@N）；+Cl（1×氯离子（Cl⁻），反离子）"
    )
    assert "[In+3]" in in_cl["smiles"] and ".[Cl-]" in in_cl["smiles"]
    assert any(
        "反离子：1×氯离子（Cl⁻）（电荷 -1；来源：盐酸（PubChem CID 313）的共轭碱；单原子离子模板）" in n
        for n in in_cl["notes"]
    )
    assert any(
        "用于平衡金属螯合物净形式电荷 +1（Σ 反离子电荷×计量 = -1，总形式电荷 0）" in n
        for n in in_cl["notes"]
    )
    assert any("不指定离子对、溶剂化、质子化位点或实际溶液物种" in n for n in in_cl["notes"])
    assert any("分子式/精确质量包含反离子" in n for n in in_cl["notes"])
    metal_note = next(n for n in in_cl["notes"] if n.startswith("金属螯合："))
    assert "不指定配位几何、轴向水、第二配位层或同位素" in metal_note

    cu_na = depict_peptide(
        "K", options=DepictOptions(labels=("DOTA@N",), metals=("Cu@N",), counterions=("na:1",))
    )
    assert cu_na["formula"] == "C22H37CuN6NaO9"
    assert cu_na["mono_mass"] == pytest.approx(615.1816, abs=3e-3)
    assert cu_na["formal_charge"] == 0
    assert cu_na["formula_delta"] == (
        "+C16H26N4O7（DOTA@N）；+Cu-H3（金属螯合 Cu@N）；+Na（1×钠离子（Na⁺），反离子）"
    )
    assert ".[Na+]" in cu_na["smiles"]
    assert any("1×钠离子（Na⁺）（电荷 +1；来源：单原子离子结构模板（不指向特定化合物 CID））" in n for n in cu_na["notes"])
    assert any("用于平衡金属螯合物净形式电荷 -1（Σ 反离子电荷×计量 = +1，总形式电荷 0）" in n for n in cu_na["notes"])

    in_ac = depict_peptide(
        "K", options=DepictOptions(labels=("NOTA@N",), metals=("In@N",), counterions=("acetate:1",))
    )
    assert in_ac["formula"] == "C20H34InN5O9"
    assert in_ac["mono_mass"] == pytest.approx(603.1395, abs=3e-3)
    assert in_ac["formula_delta"].endswith("+C2H3O2（1×乙酸根（AcO⁻），反离子）")
    assert "CC(=O)[O-]" in in_ac["smiles"]

    ga68_cl = depict_peptide(
        "K", options=DepictOptions(labels=("NOTA@N",), metals=("68Ga@N",), counterions=("cl:1",))
    )
    assert ga68_cl["formula"] == "C18H31ClGaN5O7"
    assert ga68_cl["mono_mass"] == pytest.approx(532.1192, abs=3e-3)
    assert "[68Ga+3]" in ga68_cl["smiles"] and ".[Cl-]" in ga68_cl["smiles"]
    ga_note = next(n for n in ga68_cl["notes"] if n.startswith("金属螯合："))
    assert "不指定配位几何、轴向水或第二配位层" in ga_note
    assert "同位素" not in ga_note.split("不指定")[1].split("；")[0]
    assert "抗衡离子" not in ga_note.split("不指定")[1].split("；")[0]

    multi = depict_peptide(
        "K",
        options=DepictOptions(
            labels=("NOTA@N", "NOTA@K1"),
            metals=("In@N", "In@K1"),
            counterions=("cl:2",),
        ),
    )
    assert multi["formula"] == "C30H48Cl2In2N8O12"
    assert multi["mono_mass"] == pytest.approx(1012.0846, abs=4e-3)
    assert multi["formal_charge"] == 0
    assert multi["formula_delta"].endswith("+Cl2（2×氯离子（Cl⁻），反离子）")
    assert multi["smiles"].count("[Cl-]") == 2
    assert any("用于平衡金属螯合物净形式电荷 +2（Σ 反离子电荷×计量 = -2，总形式电荷 0）" in n for n in multi["notes"])

    bad_cases = [
        (
            DepictOptions(labels=("DOTA@N",), metals=("Ga@N",), counterions=("cl:1",)),
            "金属螯合物净形式电荷为 0，无需反离子",
        ),
        (
            DepictOptions(labels=("DOTA@N",), metals=("Cu@N",), counterions=("tfa:1",)),
            "反离子电荷不匹配：金属螯合物净形式电荷 -1，需要 Σ(反离子电荷×计量) = +1，当前为 -1",
        ),
        (
            DepictOptions(labels=("DOTA@N",), metals=("Cu@N",), counterions=("cl:1",)),
            "反离子电荷不匹配：金属螯合物净形式电荷 -1，需要 Σ(反离子电荷×计量) = +1，当前为 -1",
        ),
        (
            DepictOptions(labels=("NOTA@N", "NOTA@K1"), metals=("In@N", "In@K1"), counterions=("cl:1",)),
            "反离子电荷不匹配：金属螯合物净形式电荷 +2，需要 Σ(反离子电荷×计量) = -2，当前为 -1",
        ),
        (
            DepictOptions(counterions=("cl:1",)),
            "--counterion 仅用于平衡 --metal 金属螯合物的形式电荷（不用于游离肽或盐形式；盐形式/质子化请用 --salt/--protonate）",
        ),
        (
            DepictOptions(labels=("NOTA@N",), metals=("In@N",), counterions=("cl:1", "CL:1")),
            "反离子 cl 重复指定（同一反离子只写一次并用计量表示，如 cl:2）",
        ),
        (
            DepictOptions(labels=("NOTA@N",), metals=("In@N",), counterions=("nitrate:1",)),
            "未内置反离子 nitrate（内置：cl（-1）、br（-1）、tfa（-1）、acetate（-1）、formate（-1）、mesylate（-1）、tosylate（-1）、na（+1）、k（+1）；不猜测其他反离子）",
        ),
        (
            DepictOptions(labels=("NOTA@N",), metals=("In@N",), counterions=("cl",)),
            "反离子需显式给出化学计量（如 cl:1、tfa:1、na:1），不按电荷自动猜测",
        ),
        (
            DepictOptions(labels=("NOTA@N",), metals=("In@N",), counterions=("cl:0",)),
            "反离子化学计量 0 超出支持范围（1–20；须为正整数）",
        ),
        (
            DepictOptions(labels=("NOTA@N",), metals=("In@N",), counterions=("cl:21",)),
            "反离子化学计量 21 超出支持范围（1–20；须为正整数）",
        ),
    ]
    for opts, fragment in bad_cases:
        msg = _depict_error("K", opts)
        assert fragment in msg, (opts, fragment)

    msg = _depict_error(
        "K",
        DepictOptions(labels=("NOTA@N",), metals=("In@N",), counterions=("cl:1",), salts=("tfa:1",)),
    )
    assert "--salt 与 --metal 不能组合" in msg


def test_direction5_explicit_protonation_requires_monoprotic_salt() -> None:
    tpl = _tpl()
    site_counts = {}
    for key in ("tfa", "acetate", "formate", "hcl", "mesylate", "tosylate", "phosphate", "sulfate", "citrate", "succinate", "maleate", "oxalate"):
        acid = Chem.MolFromSmiles(tpl["salts"][key]["smiles"])
        assert acid is not None, key
        site_counts[key] = len(depict._acid_sites(Chem, acid))
    assert site_counts == {
        "tfa": 1, "acetate": 1, "formate": 1, "hcl": 1, "mesylate": 1, "tosylate": 1,
        "phosphate": 0, "sulfate": 2, "citrate": 3, "succinate": 2, "maleate": 2, "oxalate": 2,
    }

    neutral = depict_peptide("GK", options=DepictOptions(salts=("tfa:1",)))
    prot = depict_peptide(
        "GK", options=DepictOptions(salts=("tfa:1",), protonations=("N",))
    )
    assert prot["ok"] is True
    assert prot["form"] == "线性前体 + 盐形式 + 显式质子化"
    assert neutral["form"] == "线性前体 + 盐形式"
    assert prot["formula"] == neutral["formula"] == "C10H18F3N3O5"
    assert prot["mono_mass"] == pytest.approx(317.1199, abs=2e-3)
    assert prot["mono_mass"] == pytest.approx(neutral["mono_mass"], abs=1e-6)
    assert prot["formal_charge"] == 0
    assert prot["formula_delta"] == (
        "+H（显式质子化 N 端）；+C2F3O2（1×三氟乙酸（TFA），盐形式；其中 1 分子提供质子）"
    )
    assert "[NH3+]" in prot["smiles"] and "O=C([O-])C(F)(F)F" in prot["smiles"]
    assert any(
        "其中 1 个酸分子各提供 1 个质子给显式质子化位点，去质子化为一份共轭碱阴离子（−1）并与质子化位点（+1）配对绘制" in n
        for n in prot["notes"]
    )
    assert any(
        "显式质子化：N 端 加质子（形式电荷 +1；伯胺 –NH3⁺，N 端 Pro 为 –NH2⁺–）；由 1 个 三氟乙酸（TFA） 分子提供质子" in n
        for n in prot["notes"]
    )
    assert any(
        "总形式电荷不变（0），分子式/精确质量与中性盐加合物相同（仅质子转移）；只表示显式指定的 1:1 离子对示意，不表示 pKa/质子化平衡/其他质子化位点或实际溶液物种" in n
        for n in prot["notes"]
    )
    assert any("按中性化学计量加合物（肽·1 酸）表示组成" in n for n in neutral["notes"])

    hcl = depict_peptide("GK", options=DepictOptions(salts=("hcl:1",), protonations=("N",)))
    assert hcl["formula"] == "C8H18ClN3O3"
    assert hcl["mono_mass"] == pytest.approx(239.1037, abs=2e-3)
    assert hcl["formula_delta"] == "+H（显式质子化 N 端）；+Cl（1×盐酸（HCl），盐形式；其中 1 分子提供质子）"
    assert "[Cl-]" in hcl["smiles"] and "[NH3+]" in hcl["smiles"]

    lys = depict_peptide("GK", options=DepictOptions(salts=("tfa:1",), protonations=("K2",)))
    assert lys["formula"] == "C10H18F3N3O5"
    assert lys["mono_mass"] == pytest.approx(317.1199, abs=2e-3)
    assert lys["formula_delta"] == "+H（显式质子化 第 2 位 K 侧链伯胺）；+C2F3O2（1×三氟乙酸（TFA），盐形式；其中 1 分子提供质子）"
    assert "CCCC[NH3+]" in lys["smiles"]
    assert any("显式质子化：第 2 位 K 侧链伯胺 加质子" in n for n in lys["notes"])
    by_index = depict_peptide("GK", options=DepictOptions(salts=("tfa:1",), protonations=("2",)))
    assert by_index["formula_delta"] == lys["formula_delta"] and by_index["smiles"] == lys["smiles"]

    both = depict_peptide(
        "GK", options=DepictOptions(salts=("tfa:2",), protonations=("N", "K2"))
    )
    assert both["formula"] == "C12H19F6N3O7"
    assert both["mono_mass"] == pytest.approx(431.1127, abs=2e-3)
    assert both["formal_charge"] == 0
    assert both["formula_delta"] == (
        "+H（显式质子化 N 端）；+H（显式质子化 第 2 位 K 侧链伯胺）；"
        "+C4F6O4（2×三氟乙酸（TFA），盐形式；其中 2 分子提供质子）"
    )
    assert both["smiles"].count("O=C([O-])C(F)(F)F") == 2
    assert both["smiles"].count("[NH3+]") == 2
    assert any("其中 2 个酸分子各提供 1 个质子给显式质子化位点" in n for n in both["notes"])

    partial = depict_peptide(
        "GK",
        options=DepictOptions(salts=("tfa:1", "acetate:1"), protonations=("N",)),
    )
    assert partial["formula"] == "C12H22F3N3O7"
    assert partial["mono_mass"] == pytest.approx(377.141, abs=2e-3)
    assert partial["formal_charge"] == 0
    assert partial["formula_delta"] == (
        "+H（显式质子化 N 端）；+C2F3O2（1×三氟乙酸（TFA），盐形式；其中 1 分子提供质子）；"
        "+C2H4O2（1×乙酸（AcOH），盐形式）"
    )
    assert partial["smiles"].count("O=C([O-])C(F)(F)F") == 1
    assert "CC(=O)O" in partial["smiles"] and "CC(=O)[O-]" not in partial["smiles"]
    assert any(
        "盐形式：1 × 乙酸（AcOH）；按中性化学计量加合物（肽·1 酸）表示组成，在图中与肽并列绘制，不指定质子转移/离子对（本盐记录未用于显式质子化位点）" in n
        for n in partial["notes"]
    )
    assert not any("其中 0 个酸分子" in n for n in partial["notes"])

    split = depict_peptide(
        "GKK", options=DepictOptions(salts=("tfa:1", "hcl:1"), protonations=("N", "K2"))
    )
    assert split["formula"] == "C16H31ClF3N5O6"
    assert split["mono_mass"] == pytest.approx(481.1915, abs=2e-3)
    assert split["formal_charge"] == 0
    assert split["formula_delta"] == (
        "+H（显式质子化 N 端）；+H（显式质子化 第 2 位 K 侧链伯胺）；"
        "+C2F3O2（1×三氟乙酸（TFA），盐形式；其中 1 分子提供质子）；"
        "+Cl（1×盐酸（HCl），盐形式；其中 1 分子提供质子）"
    )
    assert any("由 1 个 三氟乙酸（TFA） 分子提供质子" in n for n in split["notes"])
    assert any("由 1 个 盐酸（HCl） 分子提供质子" in n for n in split["notes"])

    bad_cases = [
        ("GK", DepictOptions(protonations=("N",)), "--protonate 需配合 --salt NAME:COUNT 且所用盐须为一元酸"),
        ("GK", DepictOptions(salts=("lactate:1",), protonations=("N",)), "--protonate 未找到有效的 --salt 记录"),
        (
            "GK",
            DepictOptions(salts=("phosphate:1",), protonations=("N",)),
            "盐 phosphate 的酸模板不是一元酸（可去质子化位点 0 个）：显式质子化需一元酸",
        ),
        (
            "GK",
            DepictOptions(salts=("oxalate:1",), protonations=("N",)),
            "盐 oxalate 的酸模板不是一元酸（可去质子化位点 2 个）",
        ),
        (
            "GK",
            DepictOptions(salts=("tfa:1",), protonations=("N", "K2")),
            "显式质子化位点数 2 超过 --salt 酸分子总数 1：每个质子化位点需要一个酸分子提供质子",
        ),
        (
            "[Myristoyl]-GK",
            DepictOptions(salts=("tfa:1",), protonations=("N",)),
            "N 端已有修饰，不能作为显式质子化位点",
        ),
        (
            "K",
            DepictOptions(labels=("DOTA@N",), salts=("tfa:1",), protonations=("N",)),
            "N 端已有标记/偶联物，不能作为显式质子化位点",
        ),
        (
            "GK",
            DepictOptions(salts=("tfa:1",), protonations=("N",), cyclization="head-to-tail"),
            "N 端已参与头尾成环，不能作为显式质子化位点",
        ),
        (
            "KE",
            DepictOptions(lactams=("N-2",), salts=("tfa:1",), protonations=("N",)),
            "N 端 α-氨基已用于侧链-主链内酰胺成键，不能作为显式质子化位点",
        ),
        (
            "GK",
            DepictOptions(labels=("Biotin@K2",), salts=("tfa:1",), protonations=("K2",)),
            "位置 2 已有标记/偶联物占用侧链氨基，不能作为显式质子化位点",
        ),
        (
            "KD",
            DepictOptions(lactams=("1-2",), salts=("tfa:1",), protonations=("K1",)),
            "位置 1 的侧链氨基已用于内酰胺成键，不能作为显式质子化位点",
        ),
        (
            "GD",
            DepictOptions(salts=("tfa:1",), protonations=("D2",)),
            "位置 2 残基 D 没有可用的侧链伯胺质子化位点（仅未修饰 Lys/Orn/Dab/Dap 侧链伯胺；N 端写 N）",
        ),
        (
            "GK",
            DepictOptions(salts=("tfa:1",), protonations=("K",)),
            "无法识别的质子化位点 K（N 端写 N；侧链伯胺写 [前缀]位置，如 K4 或 4）",
        ),
        (
            "GK",
            DepictOptions(salts=("tfa:1",), protonations=("X2",)),
            "位点前缀 X 与第 2 位残基 K 不符",
        ),
        (
            "GK",
            DepictOptions(salts=("tfa:1",), protonations=("K9",)),
            "质子化位点 K9 超出序列范围（1–2）",
        ),
        ("GK", DepictOptions(salts=("tfa:2",), protonations=("N", "N")), "N 端显式质子化位点重复指定"),
        ("GK", DepictOptions(salts=("tfa:2",), protonations=("K2", "2")), "位置 2 的显式质子化位点重复指定"),
    ]
    for seq, opts, fragment in bad_cases:
        msg = _depict_error(seq, opts)
        assert fragment in msg, (seq, opts, fragment)


def test_direction5_resin_linkers_attach_and_refuse(tmp_path: Path, capsys) -> None:
    expected = {
        "wang": (
            "C16H24N3O4",
            322.1767,
            "+C8H7O（Wang 树脂，脱去 H2O）",
            "树脂结合态：Wang 树脂（4-羟甲基苯氧甲基聚苯乙烯连接子（Wang 树脂））",
            "TFA 裂解后 C 端为游离羧酸（-COOH）",
            "COC(=O)",
        ),
        "2-ctc": (
            "C27H29ClN3O3",
            478.1897,
            "+C19H12Cl（2-CTC 树脂，脱去 H2O）",
            "树脂结合态：2-CTC 树脂（2-氯三苯甲基氯树脂连接子（以 2-氯三苯甲基醇式连接子表示））",
            "TFA 裂解后 C 端为游离羧酸（-COOH）",
            "C(OC(=O)",
        ),
        "rink-amide": (
            "C24H33N4O5",
            457.2451,
            "+C16H16NO2（Rink amide 树脂，脱去 H2O）",
            "树脂结合态：Rink amide 树脂（4-(2',4'-二甲氧基苯基-氨甲基)苯氧甲基连接子（Rink amide 树脂））",
            "TFA 裂解后 C 端为酰胺（-CONH2）",
            "NC(=O)",
        ),
    }
    for resin, (formula, mass, delta, note_head, cleavage, frag) in expected.items():
        res = depict_peptide("GK", options=DepictOptions(resin=resin))
        assert res["ok"] is True, resin
        assert res["form"] == "线性前体 + 树脂结合态"
        assert res["formula"] == formula
        assert res["mono_mass"] == pytest.approx(mass, abs=3e-3)
        assert res["formal_charge"] == 0
        assert res["formula_delta"] == delta
        assert res["smiles"].startswith("*") and frag in res["smiles"]
        mol = Chem.MolFromSmiles(res["smiles"])
        assert mol is not None
        assert sum(1 for atom in mol.GetAtoms() if atom.GetAtomicNum() == 0) == 1
        got_formula = re.sub(r"[+-]\d*$", "", rdMolDescriptors.CalcMolFormula(mol)).replace("*", "")
        assert got_formula == formula
        resin_note = next(n for n in res["notes"] if n.startswith("树脂结合态："))
        assert resin_note.startswith(note_head)
        assert "净增 " + delta.split("（")[0].lstrip("+") in resin_note
        assert "SMILES 中 * 为聚合物载体连接点（载体聚合物链/交联度/粒径/载量不绘制）" in resin_note
        assert cleavage in resin_note
        assert "仅表示连接子结构，不表示树脂载量/连接效率/残余连接子或裂解条件" in resin_note
        assert "模板来源：内置连接子结构模板" in resin_note
        meta, sdf = build_conformer(mol, name=f"GK-{resin}", ensemble=3)
        assert meta["status"] == "未生成" and meta["blocked"] is True and sdf == ""
        assert meta["atoms"] == 0 and meta["energy_kcal_mol"] is None
        assert "树脂结合态不生成三维构象（树脂连接子含聚合物载体连接点 *）" in meta["note"]
        assert meta["ensemble"]["kept"] == 0

    upper = depict_peptide("GK", options=DepictOptions(resin="WANG"))
    assert upper["formula"] == "C16H24N3O4"
    none = depict_peptide("GK", options=DepictOptions(resin="none"))
    plain = depict_peptide("GK")
    assert none["formula"] == plain["formula"] == "C8H17N3O3"
    assert none["form"] == plain["form"] and none["formula_delta"] == plain["formula_delta"]
    assert not any(n.startswith("树脂结合态：") for n in none["notes"])

    prot_form = depict_peptide("GK", options=DepictOptions(resin="wang", protected="fmoc-tbu"))
    assert prot_form["form"] == "线性前体 + Fmoc/tBu 保护形式 + 树脂结合态"
    assert prot_form["formula"] == "C36H42N3O8"
    assert prot_form["mono_mass"] == pytest.approx(644.2972, abs=3e-3)
    assert prot_form["formula_delta"] == (
        "+C20H18O4（Fmoc/tBu 保护形式）；+C8H7O（Wang 树脂，脱去 H2O）"
    )
    peg = depict_peptide("K", options=DepictOptions(labels=("2armPEG1@N",), resin="wang"))
    assert peg["form"] == "线性前体 + 标记/偶联物 + 树脂结合态"
    assert peg["formula"] == "C25H41N2O9"
    assert peg["mono_mass"] == pytest.approx(513.2812, abs=3e-3)
    assert peg["formula_delta"] == "+C11H20O6（2armPEG1@N）；+C8H7O（Wang 树脂，脱去 H2O）"
    rink_bio = depict_peptide("K", options=DepictOptions(labels=("Biotin@N",), resin="rink-amide"))
    assert rink_bio["formula"] == "C32H44N5O6S"
    assert rink_bio["form"] == "线性前体 + 标记/偶联物 + 树脂结合态"
    ss = depict_peptide("CGGC", options=DepictOptions(disulfides=("1-4",), resin="wang"))
    assert ss["form"] == "线性前体 + 二硫键 + 树脂结合态"
    assert ss["formula"] == "C18H23N4O6S2"
    assert ss["formula_delta"] == "-H2（二硫键 1-4）；+C8H7O（Wang 树脂，脱去 H2O）"

    bad_cases = [
        ("GK-[Amidated]", DepictOptions(resin="wang"), "树脂结合态需要 C 端游离羧基（-COOH），当前 C 端不是游离羧酸"),
        ("GK", DepictOptions(resin="wang", cyclization="head-to-tail"), "头尾成环占用 C 端羧基，与树脂结合态冲突"),
        ("KK", DepictOptions(lactams=("2-C",), resin="wang"), "侧链-主链内酰胺（i-C）占用 C 端羧基，与树脂结合态冲突"),
        ("GK", DepictOptions(resin="tentagel"), "未内置树脂 tentagel（可选：wang、2-ctc、rink-amide、sieber；不猜测树脂/连接子结构）"),
        ("GK", DepictOptions(resin="wang", salts=("tfa:1",)), "树脂结合态只能与共价修饰组合"),
        ("GK", DepictOptions(labels=("DOTA@N",), metals=("Ga@N",), resin="wang"), "树脂结合态只能与共价修饰组合"),
        (
            "K",
            DepictOptions(labels=("NOTA@N",), metals=("In@N",), counterions=("cl:1",), resin="wang"),
            "树脂结合态只能与共价修饰组合",
        ),
        ("GK", DepictOptions(salts=("tfa:1", "acetate:1"), protonations=("N",), resin="wang"), "树脂结合态只能与共价修饰组合"),
        (
            "K",
            DepictOptions(labels=("DOTA@N",), metals=("Ga@N",), axial_water=1, resin="wang"),
            "树脂结合态只能与共价修饰组合",
        ),
    ]
    for seq, opts, fragment in bad_cases:
        msg = _depict_error(seq, opts)
        assert fragment in msg, (seq, opts, fragment)

    res = depict_peptide("GK", options=DepictOptions(resin="wang"), conformer_3d=True)
    assert res["svg"] and res["conformer"]["status"] == "未生成"
    assert res["conformer"]["blocked"] is True and res["sdf"] == ""
    sdf_path = tmp_path / "resin.sdf"
    assert main(["depict", "GK", "--resin", "wang", "--sdf", str(sdf_path)]) == 2
    err = capsys.readouterr().err
    assert "三维构象未生成，无法写入 SDF：树脂结合态不生成三维构象（树脂连接子含聚合物载体连接点 *）" in err
    assert not sdf_path.exists()


def test_direction5_options_context_report_cli_and_cache(tmp_path: Path, capsys) -> None:
    ctx = AnalysisContext(axial_water=2, counterions=["cl:1"], protonations=["N"], resin="wang")
    assert options_from_context(ctx) == DepictOptions(
        axial_water=2, counterions=("cl:1",), protonations=("N",), resin="wang"
    )

    rep = analyze(
        "K",
        AnalysisContext(
            labels=["NOTA@N"], metals=["68Ga@N"], axial_water=1, counterions=["cl:1"]
        ),
    )
    assert rep.structure.status == "已渲染"
    assert rep.structure.form == "线性前体 + 标记/偶联物 + 金属螯合 + 轴向水 + 反离子"
    assert rep.structure.hill_formula == "C18H33ClGaN5O8"
    assert "轴向水 1×H2O" in rep.structure.formula_delta
    assert "反离子" in rep.structure.formula_delta
    data = render_json(rep)
    assert data["context"]["axial_water"] == 1
    assert data["context"]["counterions"] == ["cl:1"]
    assert data["structure"]["form"] == rep.structure.form
    md = render_markdown(rep)
    assert rep.structure.form in md
    assert "反离子：" in md and "轴向水：" in md
    json.dumps(data, ensure_ascii=False)

    rep_prot = analyze("GK", AnalysisContext(salts=["tfa:1"], protonations=["N"]))
    assert rep_prot.structure.form == "线性前体 + 盐形式 + 显式质子化"
    assert rep_prot.structure.hill_formula == "C10H18F3N3O5"
    assert "显式质子化" in rep_prot.structure.formula_delta

    rep_resin = analyze("GK", AnalysisContext(resin="wang"), conformer_3d=True, slug="resin-3d-test")
    assert rep_resin.structure.status == "已渲染"
    assert rep_resin.structure.form == "线性前体 + 树脂结合态"
    assert rep_resin.structure.conformer["status"] == "未生成"
    assert rep_resin.structure.conformer["blocked"] is True
    assert rep_resin.structure.sdf == ""
    assert "树脂结合态不生成三维构象" in render_markdown(rep_resin)

    assert main([
        "depict", "K", "--label", "NOTA@N", "--metal", "68Ga@N",
        "--axial-water", "1", "--counterion", "cl:1", "--json",
    ]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["form"] == "线性前体 + 标记/偶联物 + 金属螯合 + 轴向水 + 反离子"
    assert payload["formula"] == "C18H33ClGaN5O8"
    assert payload["formula_delta"] == (
        "+C12H19N3O5（NOTA@N）；+Ga-H2（金属螯合 68Ga@N）；"
        "+H2O（轴向水 1×H2O，68Ga@N）；+Cl（1×氯离子（Cl⁻），反离子）"
    )

    assert main(["depict", "GK", "--salt", "tfa:1", "--protonate", "N", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["form"] == "线性前体 + 盐形式 + 显式质子化"
    assert payload["formula"] == "C10H18F3N3O5"

    assert main(["depict", "GK", "--resin", "wang", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["form"] == "线性前体 + 树脂结合态"
    assert payload["formula"] == "C16H24N3O4"

    assert main(["depict", "GK", "--resin", "wang", "--conformer-3d", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["conformer"]["status"] == "未生成" and payload["conformer"]["blocked"] is True
    assert not payload["sdf_file"]

    assert main(["depict", "K", "--label", "3armPEG2@N", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["form"] == "线性前体 + 标记/偶联物"
    assert payload["formula"] == "C28H56N2O13"

    assert main(["depict", "K", "--label", "DOTA@N", "--metal", "Ga68@N", "--json"]) == 2
    assert "无法识别的金属/核素写法 Ga68" in capsys.readouterr().err
    assert main(["depict", "GK", "--resin", "wang", "--salt", "tfa:1", "--json"]) == 2
    assert "树脂结合态只能与共价修饰组合" in capsys.readouterr().err

    out_dir = tmp_path / "out"
    assert main(["analyze", "GK", "--resin", "wang", "--out", str(out_dir)]) == 0
    capsys.readouterr()
    saved = json.loads(next(out_dir.rglob("v1.json")).read_text(encoding="utf-8"))
    assert saved["structure"]["form"] == "线性前体 + 树脂结合态"
    assert saved["context"]["resin"] == "wang"
    assert saved["structure"]["hill_formula"] == "C16H24N3O4"

    r_ga = depict_peptide("K", options=DepictOptions(labels=("DOTA@K1",), metals=("Ga@K1",)))
    info_a = depict._depict_cached.cache_info()
    r_68 = depict_peptide("K", options=DepictOptions(labels=("DOTA@K1",), metals=("68Ga@K1",)))
    info_b = depict._depict_cached.cache_info()
    assert info_b.misses == info_a.misses + 1 and info_b.currsize == info_a.currsize + 1
    assert r_68["mono_mass"] != r_ga["mono_mass"]
    r_68b = depict_peptide("K", options=DepictOptions(labels=("DOTA@K1",), metals=("68Ga@K1",)))
    info_c = depict._depict_cached.cache_info()
    assert r_68b["smiles"] == r_68["smiles"] and info_c.hits == info_b.hits + 1

    r_salt = depict_peptide("GK", options=DepictOptions(salts=("tfa:1",)))
    r_prot = depict_peptide("GK", options=DepictOptions(salts=("tfa:1",), protonations=("N",)))
    assert r_salt["form"] != r_prot["form"] and r_prot["smiles"].count("[NH3+]") == 1
    r_resin = depict_peptide("GK", options=DepictOptions(resin="wang"))
    assert r_resin["form"] == "线性前体 + 树脂结合态" and r_resin["formula"] != r_salt["formula"]



# ---------------------------------------------------------------------------
# 残基单字母标注（atomNote）：与裸序列逐位一致，全有或全无
# ---------------------------------------------------------------------------


def _note_letters(mol) -> list[tuple[str, int]]:
    return [
        (a.GetProp("atomNote"), a.GetIdx())
        for a in mol.GetAtoms()
        if a.HasProp("atomNote")
    ]


def test_residue_letter_notes_linear_matches_stripped() -> None:
    info, mol = build_peptide("[Acetyl]-X[Aib]DGMCWKRHD-[Amidated]")
    notes = _note_letters(mol)
    assert "".join(letter for letter, _ in notes) == "XDGMCWKRHD"
    assert len(notes) == 10
    idxs = [idx for _, idx in notes]
    assert idxs == sorted(idxs)
    svg = render_structure_svg(mol, *canvas_size(mol, 1400, None))
    assert "<svg" in svg


def test_residue_letter_notes_edit_paths_match_stripped() -> None:
    cases = [
        ("RGD", "RGD", DepictOptions(cyclization="head-to-tail")),
        ("CGC", "CGC", DepictOptions(disulfides=("1-3",))),
        ("D", "D", DepictOptions(lactams=("N-1",))),
        ("AX[S5]AX[R8]A", "AXAXA", DepictOptions(staples=("2-4",))),
        ("K", "K", DepictOptions(labels=("Biotin@K1",))),
        ("K", "K", DepictOptions(labels=("DOTA@K1",), metals=("Ga",))),
        ("K", "K", DepictOptions(salts=("hcl:1",))),
        ("K", "K", DepictOptions(protected="fmoc-tbu")),
        ("GK", "GK", DepictOptions(resin="wang")),
    ]
    for seq, want, opts in cases:
        _info, mol = build_peptide(seq, options=opts)
        notes = _note_letters(mol)
        assert "".join(letter for letter, _ in notes) == want, seq


def test_residue_letter_notes_beta_amino_acid_falls_back_to_backbone_n() -> None:
    _info, mol = build_peptide("X[5-Ava]GX[3-I-Tyr]")
    notes = _note_letters(mol)
    assert "".join(letter for letter, _ in notes) == "XGX"
    first_symbol = mol.GetAtomWithIdx(notes[0][1]).GetSymbol()
    assert first_symbol == "N"  # 5-Ava 无 α-碳，标注回退到骨架 N


def test_residue_letter_notes_leave_smiles_and_mass_untouched() -> None:
    info, mol = build_peptide("X[Aib]G")
    bare = Chem.MolFromSmiles(info["smiles"])
    assert bare is not None
    assert rdMolDescriptors.CalcMolFormula(bare) == info["formula"]
    assert abs(float(Descriptors.ExactMolWt(bare)) - info["mono_mass"]) < 1e-6


# ---------------------------------------------------------------------------
# 画板 molblock：锚点带 molFileAlias 单字母，Ketcher 载入用
# ---------------------------------------------------------------------------


def _alias_pairs(molblock: str) -> list[tuple[str, str]]:
    lines = molblock.splitlines()
    pairs: list[tuple[str, str]] = []
    for i, line in enumerate(lines):
        if line.startswith("A  ") and line[3:].strip().isdigit():
            pairs.append((line[3:].strip(), lines[i + 1].strip()))
    return pairs


def test_molblock_alias_letters_match_stripped() -> None:
    info, _mol = build_peptide("LLDHFD")
    molblock = info["molblock"]
    assert molblock.startswith("\n") or "V2000" in molblock.splitlines()[3]
    pairs = _alias_pairs(molblock)
    assert [letter for _idx, letter in pairs] == ["L", "L", "D", "H\u200b", "F", "D"]
    # alias 原子序号（molfile 1 基）与 atomNote 锚点（RDKit 0 基）一致
    _info2, mol = build_peptide("LLDHFD")
    note_idxs = sorted(idx for _letter, idx in _note_letters(mol))
    assert sorted(int(idx) - 1 for idx, _letter in pairs) == note_idxs
    # molblock 可被 RDKit 正常回读（Ketcher 之外的消费方不受 alias 影响）
    parsed = Chem.MolFromMolBlock(molblock)
    assert parsed is not None
    assert parsed.GetNumAtoms() == mol.GetNumAtoms()


def test_molblock_alias_edit_paths_match_stripped() -> None:
    for seq, want, opts in [
        ("RGD", "RGD", DepictOptions(cyclization="head-to-tail")),
        ("CGC", "CGC", DepictOptions(disulfides=("1-3",))),
        ("K", "K", DepictOptions(protected="fmoc-tbu")),
    ]:
        info, _mol = build_peptide(seq, options=opts)
        pairs = _alias_pairs(info["molblock"])
        assert [letter for _idx, letter in pairs] == list(want), seq


def test_molblock_alias_props_do_not_leak_into_smiles_or_later_exports() -> None:
    info, mol = build_peptide("LLDHFD")
    assert info["molblock"]
    assert all(not a.HasProp("molFileAlias") for a in mol.GetAtoms())
    assert not any("molFileAlias" in line for line in info["molblock"].splitlines() if line.startswith("M  "))


def test_describe_structure_carries_molblock_for_rendered() -> None:
    from pepsynth.parsing import parse_sequence

    st = describe_structure(parse_sequence("LLDHFD"))
    assert st.status == "已渲染"
    assert st.molblock
    assert [letter for _idx, letter in _alias_pairs(st.molblock)] == ["L", "L", "D", "H\u200b", "F", "D"]


def test_molblock_his_alias_avoids_ketcher_h_subscript() -> None:
    # Ketcher 对文本恰为 "H" 的 alias 追加 implicitH+1 下标（bundle flQ 渲染 Q+1），
    # 组氨酸锚点会显示成 H2；alias 以零宽空格结尾规避，其余字母不受影响
    info, _mol = build_peptide("KLLLFHD")
    letters = [letter for _idx, letter in _alias_pairs(info["molblock"])]
    assert letters == ["K", "L", "L", "L", "F", "H\u200b", "D"]
    assert all(letter != "H" for letter in letters)
    # chiral flag 置 1：Ketcher 显示 ABS（绝对构型）而非误导性的 AND Enantiomer
    counts = info["molblock"].splitlines()[3]
    assert counts[12:15] == "  1"
    parsed = Chem.MolFromMolBlock(info["molblock"])
    assert parsed is not None
