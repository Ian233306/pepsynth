"""整肽二维结构式渲染：模板校验、拼接、拒绝策略、CLI 与报告落盘。

测试不启动浏览器；SVG/PNG 用字节特征校验，模板化学正确性用 RDKit 交叉验证。
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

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
from pepsynth.models import AnalysisContext  # noqa: E402
from pepsynth.parsing import parse_sequence  # noqa: E402
from pepsynth.pipeline import analyze  # noqa: E402
from pepsynth.report import render_json, render_markdown  # noqa: E402
from pepsynth.residues import H2O_MONO, NON_NATURAL  # noqa: E402
from pepsynth.rules.loader import load  # noqa: E402
from pepsynth.store import ReportStore, slugify  # noqa: E402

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
    for sym, n in re.findall(r"([A-Z][a-z]?)(\d*)", text):
        counts[sym] = counts.get(sym, 0) + (int(n) if n else 1)
    return counts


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
    assert "assets/structure.svg" not in bare_md

    store = ReportStore(tmp_path)
    json_path, md_path = store.save(report)
    asset = json_path.parent / "assets" / "structure.svg"
    assert asset.is_file()
    text = asset.read_text(encoding="utf-8")
    assert "<svg" in text and text.rstrip().endswith("</svg>")

    data = json.loads(json_path.read_text(encoding="utf-8"))
    assert data["structure"]["file"] == "assets/structure.svg"
    assert data["structure"]["source"] == DEPICTION_SOURCE
    assert data["structure"]["smiles"] == report.structure.smiles
    assert "svg" not in data["structure"]
    md = md_path.read_text(encoding="utf-8")
    assert "![二维结构式（线性前体）](assets/structure.svg)" in md
    assert "规范 SMILES" in md


def test_unrenderable_sequence_reported_not_faked(tmp_path: Path) -> None:
    report = analyze("GX[Formula:C4H7NO]", AnalysisContext(), slug="no-struct")
    assert report.structure.status == "未渲染"
    assert report.structure.unresolved[0]["pos"] == 2
    md = render_markdown(report)
    assert "二维结构式：未渲染" in md and "位置 2" in md and "assets/structure.svg" not in md
    data = render_json(report)
    assert data["structure"]["file"] is None

    store = ReportStore(tmp_path)
    json_path, md_path = store.save(report)
    assert not (json_path.parent / "assets" / "structure.svg").exists()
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
    )
    assert options_from_context(ctx) == DepictOptions(
        cyclization="disulfide",
        disulfides=("1-3",),
        lactams=("2-4",),
        labels=("Biotin@N",),
        protected="fmoc-tbu",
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
    assert {"Biotin", "5-FAM", "6-FAM", "FITC"} <= set(labels)
    acid_patt = Chem.MolFromSmarts("[CX3](=O)[OX2H1]")
    iso_patt = Chem.MolFromSmarts("[NX2]=[CX2]=[SX1]")
    expected = {
        "5-FAM": ("carboxyl", "C21H12O7", 376.0583),
        "6-FAM": ("carboxyl", "C21H12O7", 376.0583),
        "FITC": ("isothiocyanate", "C21H11NO5S", 389.0358),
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


@pytest.mark.parametrize(
    ("seq", "labels", "fragment"),
    [
        ("DEVD", ("Cy5@N",), "未内置标记/偶联物 Cy5"),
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
    forms = tpl["protected_forms"]
    assert set(forms) == {"fmoc-tbu", "fmoc-tbu-pmc", "fmoc-tbu-acm", "boc-bzl"}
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
    assert f"![二维结构式（{st.form}）](assets/structure.svg)" not in md  # 未落盘时没有图片路径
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
    assert data["structure"]["file"] == "assets/structure.svg"
    assert data["structure"]["sdf_file"] is None
    assert data["structure"]["form"] == st.form
    assert (json_path.parent / "assets" / "structure.svg").is_file()
    assert not (json_path.parent / "assets" / "structure_3d.sdf").exists()
    saved_md = md_path.read_text(encoding="utf-8")
    assert f"![二维结构式（{st.form}）](assets/structure.svg)" in saved_md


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
    assert "SDF 文件：[assets/structure_3d.sdf]" not in bare_md
    bare = render_json(report)
    assert bare["structure"]["conformer"]["status"] == "已生成"
    assert bare["structure"]["sdf_file"] is None and "sdf" not in bare["structure"]
    store = ReportStore(tmp_path)
    json_path, md_path = store.save(report)
    sdf_path = json_path.parent / "assets" / "structure_3d.sdf"
    assert sdf_path.is_file()
    assert sdf_path.read_text(encoding="utf-8").rstrip().endswith("$$$$")
    data = json.loads(json_path.read_text(encoding="utf-8"))
    assert data["structure"]["sdf_file"] == "assets/structure_3d.sdf"
    assert data["structure"]["file"] == "assets/structure.svg"
    assert "sdf" not in data["structure"]
    md = md_path.read_text(encoding="utf-8")
    assert "三维构象：已生成" in md
    assert "SDF 文件：[assets/structure_3d.sdf](assets/structure_3d.sdf)" in md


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
    assert data["structure"]["sdf_file"] == "assets/structure_3d.sdf"
    sdf_text = (json_path.parent / "assets" / "structure_3d.sdf").read_text(encoding="utf-8")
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
    assert main(["depict", "DEVD", "--label", "Cy5@N"]) == 2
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
    assert data["structure"]["file"] == "assets/structure.svg"
    assert data["structure"]["sdf_file"] == "assets/structure_3d.sdf"
    assert data["structure"]["conformer"]["status"] == "已生成"
    assert (json_path.parent / "assets" / "structure.svg").is_file()
    assert (json_path.parent / "assets" / "structure_3d.sdf").is_file()
    md = (out / "reports" / combo_slug / "v1.md").read_text(encoding="utf-8")
    assert "### 1.1 二维结构式（线性前体 + 二硫键 + 侧链内酰胺 + 标记/偶联物）" in md
    assert "三维构象：已生成" in md
    assert "SDF 文件：[assets/structure_3d.sdf](assets/structure_3d.sdf)" in md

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
    assert payload["structure"]["sdf_file"] == "assets/structure_3d.sdf"
    md = (out / "reports" / slug / "v1.md").read_text(encoding="utf-8")
    assert "三维构象：已生成" in md and "构象系综" in md and "最低能量" in md

    assert main(["analyze", "GA", "--conformer-ensemble", "21", "--stdout"]) == 2
    assert "构象系综数量须为 1–20" in capsys.readouterr().err
