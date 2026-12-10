"""命令行：子命令、退出码与 UTF-8 输出。"""

from __future__ import annotations

import json
from pathlib import Path

from pepsynth.cli import main


def test_rules_subcommand(capsys) -> None:
    assert main(["rules"]) == 0
    out = capsys.readouterr().out
    assert "风险规则" in out
    assert "工业维度" in out


def test_parse_subcommand_outputs_json(capsys) -> None:
    assert main(["parse", "DEVD"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["stripped_sequence"] == "DEVD"
    assert data["length"] == 4


def test_parse_error_exits_with_code_2(capsys) -> None:
    assert main(["parse", "Ac-DEVD-NH2"]) == 2
    assert "建议" in capsys.readouterr().err


def test_analyze_stdout(capsys) -> None:
    assert main(["analyze", "DEVD", "--stdout"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("---")
    assert "sequence:" in out


def test_analyze_writes_files_and_versions(tmp_path: Path, capsys) -> None:
    out_dir = tmp_path / "out"
    assert main(["analyze", "DEVD", "--name", "demo", "--out", str(out_dir)]) == 0
    assert main(["analyze", "DEVD", "--name", "demo", "--out", str(out_dir)]) == 0
    capsys.readouterr()

    index = json.loads((out_dir / "index.json").read_text(encoding="utf-8"))
    entry = next(iter(index.values()))
    assert entry["latest"] == 2
    assert [v["version"] for v in entry["versions"]] == [1, 2]
    assert entry["versions"][1]["supersedes"].endswith("v1.json")


def test_manual_init(tmp_path: Path, capsys) -> None:
    out_dir = tmp_path / "out"
    assert main(["manual-init", "--out", str(out_dir)]) == 0
    assert (out_dir / "manual.yaml").exists()
    capsys.readouterr()
    assert main(["manual-init", "--out", str(out_dir)]) == 0
    assert "已存在" in capsys.readouterr().out


def test_analyze_reads_sequence_from_file(tmp_path: Path, capsys) -> None:
    fasta = tmp_path / "seq.txt"
    fasta.write_text(">test peptide\nDEVD\n", encoding="utf-8")
    assert main(["analyze", "--file", str(fasta), "--stdout"]) == 0
    assert "DEVD" in capsys.readouterr().out
