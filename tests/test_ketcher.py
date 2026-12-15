"""Ketcher 交互结构绘图：结构换算、序列校验、CLI 与本地 HTTP 服务。

测试不启动真实浏览器；Ketcher 前端产物本身用存在性/大小检查，交互逻辑由
/api/convert 与 /api/check 的 HTTP 用例覆盖。
"""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

pytest.importorskip("rdkit")

from rdkit import Chem  # noqa: E402

from pepsynth.cli import main  # noqa: E402
from pepsynth.ketcher import (  # noqa: E402
    KETCHER_DIR,
    KETCHER_VERSION,
    KetcherError,
    check_sequence,
    convert_structure,
    ketcher_assets_status,
)
from pepsynth.ketcher_server import create_server  # noqa: E402

AIB_SMILES = "CC(C)(N)C(=O)O"


def test_residue_aib_conversion() -> None:
    r = convert_structure(AIB_SMILES, kind="residue")
    assert r["ok"] is True
    assert r["token"] == "X[Formula:C4H7NO]"
    assert r["drawn"]["formula"] == "C4H9NO2"
    assert r["drawn"]["monoisotopic_mass"] == pytest.approx(103.063329, abs=1e-5)
    assert r["residue_formula"] == "C4H7NO"
    assert r["residue_monoisotopic_mass"] == pytest.approx(85.052764, abs=1e-5)
    assert r["check"]["proforma"] == "X[Formula:C4H7NO]"
    assert r["check"]["mono_mass"] == pytest.approx(r["drawn"]["monoisotopic_mass"], abs=1e-4)
    assert r["check"]["hill_formula"] == "C4H9NO2"
    assert "Aib" in r["alias_matches"] and "Abu" in r["alias_matches"]
    assert r["natural_formula_matches"] == []
    assert any("Aib" in n for n in r["notes"])


def test_natural_formula_match_is_flagged_not_asserted() -> None:
    r = convert_structure("N[C@@H](C)C(=O)O", kind="residue")
    assert r["token"] == "X[Formula:C3H5NO]"
    assert r["natural_formula_matches"] == ["A"]
    assert "Sar" in r["alias_matches"]  # 同分异构体同时列出，不宣称同一性
    assert any("可能为同分异构体" in n for n in r["notes"])


def test_modification_phosphoserine() -> None:
    r = convert_structure("N[C@@H](COP(=O)(O)O)C(=O)O", kind="modification", base="S")
    assert r["token"] == "S[Formula:HO3P]"
    assert r["base"] == "S"
    assert r["delta_formula"] == "HO3P"
    assert r["delta_monoisotopic_mass"] == pytest.approx(79.966331, abs=1e-5)
    assert r["check"]["mono_mass"] == pytest.approx(185.008924, abs=1e-5)
    assert r["drawn"]["chiral_centers"] == 1
    assert r["drawn"]["defined_stereo_centers"] == 1
    assert any("只记录元素组成变化，不记录手性" in w for w in r["warnings"])


def test_modification_acetyl_lysine_and_nmethyl_glycine() -> None:
    lys = convert_structure("N[C@@H](CCCCNC(C)=O)C(=O)O", kind="modification", base="K")
    assert lys["token"] == "K[Formula:C2H2O]"
    assert lys["delta_monoisotopic_mass"] == pytest.approx(42.010565, abs=1e-5)
    assert lys["check"]["mono_mass"] == pytest.approx(188.116092, abs=1e-5)

    sar = convert_structure("CNCC(=O)O", kind="modification", base="G")
    assert sar["token"] == "G[Formula:CH2]"
    assert sar["delta_monoisotopic_mass"] == pytest.approx(14.015650, abs=1e-5)


def test_modification_negative_delta_is_supported() -> None:
    # 脱氢丁氨酸（Thr 去 H2O）：差值写作 H-2O-1
    r = convert_structure("CC=C(N)C(=O)O", kind="modification", base="T")
    assert r["token"] == "T[Formula:H-2O-1]"
    assert r["delta_formula"] == "H-2O-1"
    assert r["delta_monoisotopic_mass"] == pytest.approx(-18.010565, abs=1e-5)
    assert r["check"]["mono_mass"] == pytest.approx(101.047678, abs=1e-5)


def test_modification_met_sulfoxide() -> None:
    r = convert_structure("CS(=O)CC[C@@H](N)C(=O)O", kind="modification", base="M")
    assert r["token"] == "M[Formula:O]"
    assert r["delta_monoisotopic_mass"] == pytest.approx(15.994915, abs=1e-5)
    assert r["drawn"]["formula"] == "C5H11NO3S"


def test_modification_noop_and_bad_base_rejected() -> None:
    with pytest.raises(KetcherError, match="差值为 0"):
        convert_structure("N[C@@H](C)C(=O)O", kind="modification", base="A")
    with pytest.raises(KetcherError, match="20 种天然氨基酸"):
        convert_structure("N[C@@H](C)C(=O)O", kind="modification", base="")
    with pytest.raises(KetcherError, match="20 种天然氨基酸"):
        convert_structure("N[C@@H](C)C(=O)O", kind="modification", base="Z")
    with pytest.raises(KetcherError, match="20 种天然氨基酸"):
        convert_structure("N[C@@H](C)C(=O)O", kind="modification", base="B")
    with pytest.raises(KetcherError, match="未知绘图模式"):
        convert_structure("N[C@@H](C)C(=O)O", kind="other")


def test_invalid_inputs_rejected() -> None:
    with pytest.raises(KetcherError, match="输入为空"):
        convert_structure("   ")
    with pytest.raises(KetcherError, match="SMILES 无法解析"):
        convert_structure("not a smiles")
    with pytest.raises(KetcherError, match="不相连的片段"):
        convert_structure("CC(=O)[O-].[Na+]")
    with pytest.raises(KetcherError, match="净电荷不为 0"):
        convert_structure("CC(=O)[O-]")
    with pytest.raises(KetcherError, match="通配原子"):
        convert_structure("*NCC(=O)O")
    with pytest.raises(KetcherError, match="同位素"):
        convert_structure("[13CH3]C(N)C(=O)O")
    with pytest.raises(KetcherError, match="自由基"):
        convert_structure("[CH3]")
    with pytest.raises(KetcherError, match="氮原子"):
        convert_structure("CC(=O)O", kind="residue")
    with pytest.raises(KetcherError, match="羧基"):
        convert_structure("NCC(=O)OC", kind="residue")
    with pytest.raises(KetcherError, match="完整氨基酸骨架"):
        convert_structure("OP(=O)(O)O", kind="modification", base="S")


def test_zwitterion_converts_with_warning() -> None:
    r = convert_structure("[NH3+]CC(=O)[O-]", kind="residue")
    assert r["token"] == "X[Formula:C2H3NO]"
    assert r["drawn"]["formula"] == "C2H5NO2"
    assert any("两性离子" in w for w in r["warnings"])


def test_stereo_warning_marks_unspecified_centers() -> None:
    defined = convert_structure("N[C@@H](C)C(=O)O", kind="residue")
    assert any("1 个手性中心（1 个已指定构型）" in w for w in defined["warnings"])
    unassigned = convert_structure("CNC(C)C(=O)O", kind="residue")
    assert any("手性中心（0 个已指定构型）" in w for w in unassigned["warnings"])


def test_ketcher_molblock_with_leading_blank_line() -> None:
    mol = Chem.MolFromSmiles(AIB_SMILES)
    assert mol is not None
    plain = Chem.MolToMolBlock(mol)
    assert plain.startswith("\n")  # RDKit 同样输出空标题行（Ketcher/Indigo 风格）
    no_leading = plain.lstrip("\n")
    for text, fmt in ((plain, "molfile"), (no_leading, "molfile"), (plain, "auto")):
        r = convert_structure(text, kind="residue", fmt=fmt)
        assert r["token"] == "X[Formula:C4H7NO]"
        assert r["drawn"]["source_format"] == "molfile"


def test_v3000_molblock_supported() -> None:
    mol = Chem.MolFromSmiles(AIB_SMILES)
    assert mol is not None
    r = convert_structure(Chem.MolToV3KMolBlock(mol), kind="residue")
    assert r["token"] == "X[Formula:C4H7NO]"


def test_empty_molblock_zero_atoms_rejected() -> None:
    empty = "\n  -INDIGO-12152600562D\n\n  0  0  0  0  0  0  0  0  0  0999 V2000\nM  END\n"
    with pytest.raises(KetcherError, match="没有任何原子"):
        convert_structure(empty, kind="residue", fmt="molfile")


def test_check_sequence_roundtrip_and_errors() -> None:
    token = convert_structure(AIB_SMILES, kind="residue")["token"]
    ok = check_sequence(f"G{token}")
    assert ok["length"] == 2
    assert ok["formula"] == "C6H12N2O3"
    assert ok["mono_mass"] == pytest.approx(160.0848, abs=1e-4)
    assert ok["residues"][0] == {"pos": 1, "aa": "G", "mods": []}
    assert ok["residues"][1] == {"pos": 2, "aa": "X", "mods": ["Formula:C4H7NO"]}

    mod = convert_structure("N[C@@H](COP(=O)(O)O)C(=O)O", kind="modification", base="S")["token"]
    full = check_sequence(f"G{mod}G")
    assert full["length"] == 3
    assert full["formula"] == "C7H14N3O8P"
    assert full["mono_mass"] == pytest.approx(299.051851, abs=1e-4)
    assert full["residues"][1]["mods"] == ["Formula:HO3P"]

    with pytest.raises(KetcherError, match="输入"):
        check_sequence("   ")
    with pytest.raises(KetcherError, match="序列内部出现"):
        check_sequence("G-X[Formula:C4H7NO]")


def test_cli_draw_convert_and_check(capsys) -> None:
    assert main(["draw", "--convert", AIB_SMILES, "--kind", "residue"]) == 0
    out = capsys.readouterr().out
    assert "X[Formula:C4H7NO]" in out
    assert "残基单同位素质量 85.052764 Da" in out

    assert main(["draw", "--convert", "N[C@@H](COP(=O)(O)O)C(=O)O", "--kind", "modification",
                 "--base", "S", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["token"] == "S[Formula:HO3P]"
    assert data["delta_monoisotopic_mass"] == pytest.approx(79.966331, abs=1e-5)

    assert main(["draw", "--check", "GS[Formula:HO3P]G", "--json"]) == 0
    checked = json.loads(capsys.readouterr().out)
    assert checked["length"] == 3
    assert checked["formula"] == "C7H14N3O8P"

    assert main(["draw", "--check", "GS[Formula:HO3P]G"]) == 0
    assert "299.051851 Da" in capsys.readouterr().out


def test_generated_tokens_flow_into_analyze(capsys) -> None:
    residue = convert_structure(AIB_SMILES, kind="residue")["token"]
    mod = convert_structure("N[C@@H](COP(=O)(O)O)C(=O)O", kind="modification", base="S")["token"]
    assert main(["analyze", f"G{residue}", "--stdout"]) == 0
    out1 = capsys.readouterr().out
    assert "GX[Formula:C4H7NO]" in out1 and "风险" in out1
    assert main(["analyze", f"G{mod}G", "--stdout"]) == 0
    out2 = capsys.readouterr().out
    assert "GS[Formula:HO3P]G" in out2


def test_cli_draw_convert_from_mol_file(tmp_path: Path, capsys) -> None:
    mol = Chem.MolFromSmiles(AIB_SMILES)
    assert mol is not None
    path = tmp_path / "aib.mol"
    path.write_text(Chem.MolToMolBlock(mol), encoding="utf-8")
    assert main(["draw", "--convert", str(path), "--kind", "residue"]) == 0
    assert "X[Formula:C4H7NO]" in capsys.readouterr().out


def test_cli_draw_errors_return_2(capsys) -> None:
    assert main(["draw", "--convert", "CC(=O)O", "--kind", "residue"]) == 2
    assert "氮原子" in capsys.readouterr().err
    assert main(["draw", "--convert", "N[C@@H](C)C(=O)O", "--kind", "modification", "--base", "A"]) == 2
    assert "差值为 0" in capsys.readouterr().err
    assert main(["draw", "--convert", "N[C@@H](C)C(=O)O", "--kind", "modification", "--base", "Z"]) == 2
    assert "20 种天然氨基酸" in capsys.readouterr().err
    assert main(["draw", "--check", "G-X"]) == 2
    assert "内部出现" in capsys.readouterr().err


def test_ketcher_assets_present() -> None:
    status = ketcher_assets_status()
    assert status["available"] is True, status
    assert status["ketcher_version"] == KETCHER_VERSION
    index = (Path(KETCHER_DIR) / "index.html").read_text(encoding="utf-8")
    assert 'id="ketcher-root"' in index and '/static/ui.js' in index and '/static/app.js' in index
    ui = (Path(KETCHER_DIR) / "ui.js").read_text(encoding="utf-8")
    assert "/api/convert" in ui and "/api/check" in ui
    app = Path(KETCHER_DIR) / "app.js"
    assert app.stat().st_size > 10_000_000  # 打包产物内嵌 Indigo WASM 与 React/Ketcher
    assert (Path(KETCHER_DIR) / "app.css").stat().st_size > 50_000
    assert (Path(KETCHER_DIR) / "THIRD_PARTY_NOTICES.md").is_file()
    assert (Path(KETCHER_DIR) / "LICENSE-APACHE-2.0.txt").is_file()


@pytest.fixture()
def draw_server():
    server = create_server("127.0.0.1", 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)


def _post(url: str, payload: object | None = None, raw: bytes | None = None):
    data = raw if raw is not None else json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8"))


def _get(url: str):
    try:
        with urllib.request.urlopen(url, timeout=15) as resp:
            return resp.status, resp.headers.get("Content-Type", ""), resp.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.headers.get("Content-Type", ""), exc.read()


def test_http_index_static_and_meta(draw_server: str) -> None:
    status, ctype, body = _get(draw_server + "/")
    assert status == 200 and "text/html" in ctype
    text = body.decode("utf-8")
    assert "交互结构绘图（Ketcher）" in text and 'id="ketcher-root"' in text

    status, ctype, body = _get(draw_server + "/static/ui.js")
    assert status == 200 and "javascript" in ctype
    assert b"/api/convert" in body

    status, ctype, body = _get(draw_server + "/api/meta")
    assert status == 200 and "application/json" in ctype
    meta = json.loads(body.decode("utf-8"))
    assert meta["ketcher_version"] == KETCHER_VERSION
    assert len(meta["standard_aa"]) == 20
    assert {"code": "S", "three": "Ser", "cn": "丝氨酸"} in meta["standard_aa"]
    assert meta["assets"]["available"] is True

    with urllib.request.urlopen(draw_server + "/static/app.js", timeout=15) as resp:
        assert resp.status == 200
        assert "javascript" in resp.headers.get("Content-Type", "")
        assert int(resp.headers["Content-Length"]) > 10_000_000


def test_http_not_found_and_traversal_blocked(draw_server: str) -> None:
    for path in ("/nope", "/static/ui.js/../../ketcher.py", "/static/..%2Fketcher.py", "/api/other"):
        status, _, _ = _get(draw_server + path)
        assert status == 404, path


def test_http_convert_and_check_endpoints(draw_server: str) -> None:
    status, data = _post(draw_server + "/api/convert", {"struct": AIB_SMILES, "kind": "residue"})
    assert status == 200 and data["token"] == "X[Formula:C4H7NO]"

    mol = Chem.MolFromSmiles("N[C@@H](COP(=O)(O)O)C(=O)O")
    assert mol is not None
    molfile = Chem.MolToMolBlock(mol)
    status, data = _post(
        draw_server + "/api/convert",
        {"struct": molfile, "format": "molfile", "kind": "modification", "base": "S"},
    )
    assert status == 200
    assert data["token"] == "S[Formula:HO3P]"
    assert data["drawn"]["source_format"] == "molfile"

    status, data = _post(draw_server + "/api/convert", {"struct": "CC(=O)O", "kind": "residue"})
    assert status == 400 and data["ok"] is False and "氮原子" in data["error"]

    status, data = _post(draw_server + "/api/convert", {"struct": "", "kind": "residue"})
    assert status == 400 and "输入为空" in data["error"]

    status, data = _post(draw_server + "/api/check", {"sequence": "GS[Formula:HO3P]G"})
    assert status == 200 and data["length"] == 3
    assert data["formula"] == "C7H14N3O8P"

    status, data = _post(draw_server + "/api/check", {"sequence": "G-X"})
    assert status == 400 and data["ok"] is False and "内部出现" in data["error"]

    status, data = _post(draw_server + "/api/check", raw=b"{not json")
    assert status == 400 and data["ok"] is False

    status, data = _post(draw_server + "/api/check", raw=b"[1, 2]")
    assert status == 400 and "JSON 对象" in data["error"]

    status, data = _post(draw_server + "/api/check", raw=b"")
    assert status == 400 and "请求体为空" in data["error"]
