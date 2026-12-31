"""Build a provenance manifest for downloaded external peptide datasets."""
from __future__ import annotations

import csv
import hashlib
import json
import os
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parents[3] / "data/external"
EXCLUDE_DIRS = {".probe", "scripts"}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def csv_info(path: Path, delimiter: str = ",") -> dict:
    with open(path, encoding="utf-8-sig", errors="replace", newline="") as f:
        reader = csv.reader(f, delimiter=delimiter)
        header = next(reader, [])
        rows = sum(1 for _ in reader)
    return {"rows": rows, "cols": len(header), "header": header[:12]}


def fasta_info(path: Path) -> dict:
    text = path.read_text(encoding="utf-8", errors="replace")
    return {"sequences": sum(1 for line in text.splitlines() if line.startswith(">"))}


def jsonl_info(path: Path) -> dict:
    n = 0
    ids = set()
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            n += 1
            try:
                ids.add(str(json.loads(line).get("id", "")))
            except Exception:
                pass
    return {"rows": n, "unique_ids": len(ids)}


def csv_activity_ids(path: Path) -> tuple[set[str], Counter]:
    ids: set[str] = set()
    measures: Counter = Counter()
    if not path.exists():
        return ids, measures
    with open(path, encoding="utf-8-sig", errors="replace", newline="") as f:
        for row in csv.DictReader(f):
            pid = (row.get("Peptide ID") or "").strip()
            if pid:
                ids.add(pid)
            measure = (row.get("Activity Measure") or row.get("Activity Measure for Lysis") or "").strip()
            if measure:
                measures[measure] += 1
    return ids, measures


def dir_digest(path: Path, pattern: str = "*") -> dict:
    files = sorted(p for p in path.glob(pattern) if p.is_file())
    lines = [f"{p.name}:{sha256(p)}" for p in files]
    return {
        "file_count": len(files),
        "total_bytes": sum(p.stat().st_size for p in files),
        "digest": hashlib.sha256("\n".join(lines).encode()).hexdigest(),
    }


def file_entry(path: Path, info: dict | None = None) -> dict:
    entry = {
        "path": str(path.relative_to(BASE)).replace("\\", "/"),
        "bytes": path.stat().st_size,
        "sha256": sha256(path),
    }
    if info:
        entry.update(info)
    return entry


def read_json(path: Path) -> dict:
    if not path.exists():
        return {}
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def count_files(path: Path, pattern: str) -> int:
    return len([p for p in path.glob(pattern) if p.is_file()]) if path.exists() else 0


def inventory_entry(path: Path) -> dict | None:
    if not path.exists():
        return None
    with open(path, encoding="utf-8-sig", errors="replace", newline="") as f:
        rows = sum(1 for _ in csv.reader(f)) - 1
    return file_entry(path, {"rows": max(rows, 0)})


def zip_entry(path: Path, package_json: Path) -> dict | None:
    if not path.exists():
        return None
    entry = file_entry(path)
    pkg = read_json(package_json)
    for key in ("mol_counts", "pdb_files", "pdb_cif_files", "md_representative_files"):
        if key in pkg:
            entry[key] = pkg[key]
    return entry


def main() -> None:
    manifest = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "base": BASE.relative_to(BASE.parents[1]).as_posix(),
        "databases": {},
        "checks": {},
        "known_gaps": [],
    }

    # CycPeptMPDB
    cyc = BASE / "cycpeptmpdb"
    cyc_files = []
    for p in sorted(cyc.glob("*.csv")):
        cyc_files.append(file_entry(p, csv_info(p)))
    cyc_all = next(p for p in cyc.glob("CycPeptMPDB_Peptide_All.csv"))
    with open(cyc_all, encoding="utf-8-sig", errors="replace", newline="") as f:
        cyc_ids = {r["ID"] for r in csv.DictReader(f)}
    cyc_assay_union = set()
    for p in sorted(cyc.glob("CycPeptMPDB_Peptide_Assay_*.csv")):
        with open(p, encoding="utf-8-sig", errors="replace", newline="") as f:
            cyc_assay_union |= {r["ID"] for r in csv.DictReader(f)}
    with open(cyc / "CycPeptMPDB_Monomer_All.csv", encoding="utf-8-sig", errors="replace", newline="") as f:
        monomers = list(csv.DictReader(f))
    monomer_ids = {r["ID"] for r in monomers}
    monomer_types = Counter((r.get("Monomer_Type") or "").strip() for r in monomers)
    natural_analog_populated = sum(1 for r in monomers if (r.get("Natural_Analog") or "").strip())
    analog_files = sorted(cyc.glob("CycPeptMPDB_Monomer_Analog_*.csv"))
    analog_union = set()
    for p in analog_files:
        with open(p, encoding="utf-8-sig", errors="replace", newline="") as f:
            analog_union |= {r["ID"] for r in csv.DictReader(f)}
    manifest["databases"]["cycpeptmpdb"] = {
        "source": "http://cycpeptmpdb.com/download/",
        "license_note": "下载页与 Usage 页未找到明确许可文本；按论文引用，公开再分发前需向作者确认。",
        "files": cyc_files,
        "coverage": {
            "peptide_all_unique_ids": len(cyc_ids),
            "assay_union_unique_ids": len(cyc_assay_union),
            "assay_ids_not_in_all": len(cyc_assay_union - cyc_ids),
            "monomer_all_rows": len(monomers),
            "monomer_types": dict(monomer_types),
            "monomer_natural_analog_populated": natural_analog_populated,
            "monomer_analog_files": len(analog_files),
            "monomer_analog_union_ids": len(analog_union),
            "monomer_analog_covers_all": analog_union == monomer_ids,
        },
    }

    cyc_struct = cyc / "structures"
    manifest["databases"]["cycpeptmpdb"]["structures"] = {
        "source": {
            "download_page": "http://cycpeptmpdb.com/download/",
            "peptide_page_pattern": "http://cycpeptmpdb.com/peptides/id_<ID>/",
            "mol_patterns": {
                "vacuum": "http://cycpeptmpdb.com/static//peptides/mol/CycPeptMPDB_ID_<ID>.mol",
                "chloroform": "http://cycpeptmpdb.com/static//peptides/mol_CHCl3/CycPeptMPDB_ID_<ID>_CHCl3.mol",
                "water": "http://cycpeptmpdb.com/static//peptides/mol_H2O/CycPeptMPDB_ID_<ID>_H2O.mol",
            },
        },
        "files_present": {
            "vacuum_mol": count_files(cyc_struct / "vacuum", "*.mol"),
            "chloroform_mol": count_files(cyc_struct / "chloroform", "*.mol"),
            "water_mol": count_files(cyc_struct / "water", "*.mol"),
        },
        "expected": {
            "smiles_helm": 8466,
            "vacuum_mol": 7451,
            "chloroform_mol": 7451,
            "water_mol": 7451,
            "note": "1,015 条肽的 CHCl3/H2O 3DPSA 为空且无任何官方 3D MOL（vacuum 亦 404）；三个变体期望数均为 7,451。",
        },
        "download_summary": read_json(cyc / "structures_summary.json"),
        "smiles_package": read_json(cyc_struct / "smiles_package_summary.json"),
        "rdkit_check": read_json(cyc_struct / "smiles_rdkit_check.json"),
        "inventory": inventory_entry(cyc / "structures_inventory.csv"),
        "missing": inventory_entry(cyc / "structures_missing.csv"),
        "zip": zip_entry(cyc / "CycPeptMPDB_3D_SMILES.zip", cyc / "cyc_structure_package.json"),
        "notes": [
            "MOL 文件为 CycPeptMPDB 官方逐肽 3D 结构（真空/氯仿/水），未在本地生成构象。",
            "SMILES/HELM 来自官方 CycPeptMPDB_Peptide_All.csv，SMILES 共 8,466 条。",
            "下载器校验 M  END、原子数与 z 坐标非零；氯仿/水缺失由官方 3DPSA 列为空决定。",
        ],
    }

    # NPMMPD
    npmm = BASE / "npmmpd"
    npmm_files = []
    for p in [npmm / "Overall.csv", npmm / "PAMPA.csv", npmm / "Caco-2.csv", npmm / "MDCK.csv", npmm / "RRCK.csv", npmm / "Others.csv"]:
        npmm_files.append(file_entry(p, csv_info(p)))
    for p in sorted((npmm / "endpoints").glob("*.csv")):
        npmm_files.append(file_entry(p, csv_info(p)))
    with open(npmm / "Overall.csv", encoding="utf-8-sig", errors="replace", newline="") as f:
        overall = list(csv.DictReader(f))
    manifest["databases"]["npmmpd"] = {
        "source": "https://swemacrocycledb.com/download",
        "license_note": "About 页未找到明确许可文本；站点声明数据可下载用于建模；公开再分发前需核实论文/Figshare 许可。",
        "files": npmm_files,
        "coverage": {
            "overall_rows": len(overall),
            "overall_unique_ids": len({r.get("ID") for r in overall}),
            "assays": {
                "PAMPA": 3985, "Caco-2": 1808, "MDCK": 679, "RRCK": 7, "Others": 106,
            },
            "endpoint_files": len(list((npmm / "endpoints").glob("*.csv"))),
            "endpoint_note": "endpoints/ 下 29 个 CSV 是同一批数据的多端点视图，存在重叠，不能相加；顶层 PAMPA/Caco-2/MDCK/RRCK/Others 按 assay 互斥，合计 6,585 行。",
            "site_note": "站点 About 页仍写 4,602 unique / 5,638 datapoints；当前下载文件为 4,776 unique / 6,585 rows（Last Data Update June 2026）。",
        },
    }

    # Hemolytik
    hemo = BASE / "hemolytik"
    hemo_files = []
    for p in sorted(hemo.glob("*.txt")):
        if p.name == "scrape.log":
            continue
        hemo_files.append(file_entry(p, csv_info(p, delimiter="\t")))
    for p in sorted((hemo / "hemopi").glob("*.fa")):
        hemo_files.append(file_entry(p, fasta_info(p)))
    detail_jsonl = hemo / "hemolytik_details.jsonl"
    detail_info = jsonl_info(detail_jsonl) if detail_jsonl.exists() else {"rows": 0, "unique_ids": 0}
    if detail_jsonl.exists():
        hemo_files.append(file_entry(detail_jsonl, detail_info))
    with open(hemo / "allsequences.txt", encoding="utf-8-sig", errors="replace", newline="") as f:
        hemo_rows = list(csv.DictReader(f, delimiter="\t"))
    hemo_nonnatural = sum(
        1 for r in hemo_rows
        if (r.get("Non-natural-modification") or "").strip() not in ("", "None")
    )
    hemo_linear = Counter((r.get("Linear/Cyclic") or "").strip() for r in hemo_rows)
    hemo_stereo = Counter((r.get("L/D/Mix") or "").strip() for r in hemo_rows)
    manifest["databases"]["hemolytik"] = {
        "source": "https://webs.iiitd.edu.in/raghava/hemolytik/",
        "detail_source": "https://webs.iiitd.edu.in/raghava/hemolytik/display.php?details=<ID>",
        "availability": "unavailable",
        "availability_note": (
            "2026-12-15 Ian 决定先记为不可用数据源：官方站点（webs.iiitd.edu.in/raghava/hemolytik/ 及父路径）"
            "与旧域名 crdd.osdd.net/raghava/hemolytik/ 均不可达，Wayback 无结构 ZIP 快照。"
            "保留本地已下载部分（序列表、6 分表、HemoPI FASTA、134 条详情），不再安排抓取/下载；"
            "若站点恢复或获官方数据副本再重开。"
        ),
        "license_note": "Acknowledgment 页未找到明确许可文本；免费学术访问；公开再分发前需核实。",
        "files": hemo_files,
        "details_raw": dir_digest(hemo / "details", "*.html"),
        "coverage": {
            "allsequences_rows": len(hemo_rows),
            "nonnatural_modified_rows": hemo_nonnatural,
            "linear_cyclic": dict(hemo_linear),
            "stereochemistry": dict(hemo_stereo),
            "split_tables_sum": 2950,
            "split_note": "六张 natural/non-natural 分表合计 2,950，比总表少 20 条；分表含重复序列（naturalseqL 2,388 行仅 1,519 个唯一序列），且 naturalseqL 从 ID 1002 开始。总表 allsequences.txt 为权威序列清单。",
            "detail_rows": detail_info,
        },
    }

    manifest["databases"]["hemolytik"]["structures"] = {
        "status": "unavailable",
        "downloaded": 0,
        "official_zips": [
            "https://webs.iiitd.edu.in/raghava/hemolytik/str_mod/allstructures.zip",
            "https://webs.iiitd.edu.in/raghava/hemolytik/str_mod/naturallinear.zip",
            "https://webs.iiitd.edu.in/raghava/hemolytik/str_mod/naturalcyclic.zip",
            "https://webs.iiitd.edu.in/raghava/hemolytik/str_mod/nonnaturalcyclic.zip",
            "https://webs.iiitd.edu.in/raghava/hemolytik/str_mod/nonnaturallinear.zip",
            "https://webs.iiitd.edu.in/raghava/hemolytik/str_mod/Dlinear.zip",
            "https://webs.iiitd.edu.in/raghava/hemolytik/str_mod/Dcyclic.zip",
        ],
        "last_probe": (
            "2026-12-13 UTC: HTTPS SSLEOFError; HTTP RemoteDisconnected. "
            "2026-12-15 复核: webs.iiitd.edu.in/raghava/（父路径）与旧官方域名 crdd.osdd.net/raghava/hemolytik/ 同样失败"
            "（HTTPS SSLEOFError / HTTP RemoteDisconnected）；Wayback 仅存首页快照（2026-11-02），"
            "7 个 ZIP 在 webs/crdd 两域名下均无快照。未使用代理/缓存绕过。"
        ),
        "user_report": "2026-12-15 用户报告 Hemolytik 网站已关闭。",
        "note": "2026-12-15 Ian 决定先记为不可用数据源；结构 ZIP 0/7、详情 134/2,970 保留为缺口记录，不再追补。若站点恢复或获官方数据副本，放入 str_mod/ 后重跑校验与清单。",
    }

    # DBAASP
    dba = BASE / "dbaasp"
    dba_files = []
    for p in sorted(dba.glob("dbaasp_*")):
        if p.suffix not in (".csv", ".fasta") or p.name.startswith("dbaasp_details"):
            continue
        if p.suffix == ".fasta":
            dba_files.append(file_entry(p, fasta_info(p)))
        else:
            dba_files.append(file_entry(p, csv_info(p)))
    dba_by_name = {Path(e["path"]).name: e for e in dba_files}

    pep_path = dba / "dbaasp_peptides.csv"
    pep_ids = set()
    complexity = Counter()
    synthesis = Counter()
    seq_features = Counter()
    if pep_path.exists():
        with open(pep_path, encoding="utf-8-sig", errors="replace", newline="") as f:
            for row in csv.DictReader(f):
                pid = (row.get("ID") or "").strip()
                if pid:
                    pep_ids.add(pid)
                complexity[(row.get("COMPLEXITY") or "").strip()] += 1
                synthesis[(row.get("SYNTHESIS TYPE") or "").strip()] += 1
                s = row.get("SEQUENCE") or ""
                if "X" in s:
                    seq_features["contains_X"] += 1
                if re.search(r"[a-z]", s):
                    seq_features["contains_lowercase"] += 1
                if " " in s.strip():
                    seq_features["contains_space"] += 1

    hemo_ids, hemo_measures = csv_activity_ids(dba / "dbaasp_hemolytic_cytotoxic.csv")
    target_ids, target_measures = csv_activity_ids(dba / "dbaasp_target_activity.csv")
    ab_ids, ab_measures = csv_activity_ids(dba / "dbaasp_antibiofilm.csv")
    fasta_path = dba / "dbaasp_fasta.fasta"
    fasta_n = fasta_info(fasta_path)["sequences"] if fasta_path.exists() else None

    em = dba / "export_manifest.json"
    export_manifest = json.load(open(em, encoding="utf-8")) if em.exists() else {}
    manifest["databases"]["dbaasp"] = {
        "source": "https://dbaasp.org/exports/",
        "license_note": "DBAASP Terms: data openly available and may be accessed, downloaded, copied, used, adapted, and redistributed without restriction; attribution required.",
        "files": dba_files,
        "raw_segments": dir_digest(dba / "raw", "*"),
        "export_manifest": str(em.relative_to(BASE)).replace("\\", "/") if em.exists() else None,
        "coverage": {
            "peptides_rows": dba_by_name.get("dbaasp_peptides.csv", {}).get("rows"),
            "peptides_unique_ids": len(pep_ids),
            "hemolytic_cytotoxic_rows": dba_by_name.get("dbaasp_hemolytic_cytotoxic.csv", {}).get("rows"),
            "hemolytic_cytotoxic_unique_ids": len(hemo_ids),
            "target_activity_rows": dba_by_name.get("dbaasp_target_activity.csv", {}).get("rows"),
            "target_activity_unique_ids": len(target_ids),
            "antibiofilm_rows": dba_by_name.get("dbaasp_antibiofilm.csv", {}).get("rows"),
            "antibiofilm_unique_ids": len(ab_ids),
            "fasta_sequences": fasta_n,
            "fasta_missing_vs_peptides": (len(pep_ids) - fasta_n) if fasta_n is not None else None,
            "multichain_rows": complexity.get("Multimer", 0) + complexity.get("Multi-Peptide", 0),
            "fasta_note": "FASTA 共 24,871 条；671 条多链记录（Multimer 435 + Multi-Peptide 236）未进入 FASTA，其序列仍在 dbaasp_peptides.csv 中以空格分隔多链。非核糖体肽 FASTA 前缀为 DBAASPN_，核糖体为 DBAASPR_，合成为 DBAASPS_。",
            "complexity": dict(complexity),
            "synthesis_type": dict(synthesis),
            "sequence_features": dict(seq_features),
            "hemolytic_activity_measures_top": hemo_measures.most_common(12),
            "target_activity_measures_top": target_measures.most_common(12),
        },
    }

    dba_struct = dba / "structures"
    dba_detail = dba / "dbaasp_details.jsonl"
    dba_detail_info = jsonl_info(dba_detail) if dba_detail.exists() else {"rows": 0, "unique_ids": 0}
    dba_build = read_json(dba_struct / "dbaasp_structure_summary.json")
    manifest["databases"]["dbaasp"]["structures"] = {
        "source": {
            "detail_api": "https://dbaasp.org/peptides/<id>",
            "pdb_download": "https://files.rcsb.org/download/<PDBID>.pdb",
            "md_representative_api": "https://dbaasp.org/peptides/<entity_id>/mds-models/representative-structure",
        },
        "detail_extract": dba_detail_info,
        "detail_download_summary": read_json(dba / "dbaasp_details_summary.json"),
        "smiles": dba_build.get("smiles", {}),
        "rdkit_check": read_json(dba_struct / "dbaasp_smiles_rdkit_check.json"),
        "pdb_index": dba_build.get("pdb", {}),
        "md_index": dba_build.get("md_model", {}),
        "files_present": {
            "pdb": count_files(dba_struct / "pdb", "*.pdb"),
            "pdb_cif": count_files(dba_struct / "pdb_cif", "*.cif"),
            "md_representative": count_files(dba_struct / "md_representative", "*.pdb"),
        },
        "download_summary": read_json(dba_struct / "dbaasp_structures_download_summary.json"),
        "inventory": inventory_entry(dba_struct / "dbaasp_structures_inventory.csv"),
        "missing": inventory_entry(dba_struct / "dbaasp_structures_missing.csv"),
        "zip": zip_entry(dba / "DBAASP_3D_SMILES.zip", dba / "dbaasp_structure_package.json"),
        "notes": [
            "SMILES 从 DBAASP 详情 API 逐条提取；同一肽可有多条互变异构体 SMILES，按官方 smiles.id 标注。",
            "多链肽的 SMILES/PDB 在 monomer 级；索引同时保留 peptide_id 与 monomer_id，不把单体 SMILES 拼成复合物 SMILES。",
            "实验 3D 结构从 RCSB 下载标准 4 字符 PDB；DBAASP 的 1XKM_1 等链后缀映射到 1XKM。",
            "6 个条目 RCSB 仅提供 mmCIF（4V7L、8AN9、8ANO、8AOO、9D7R、9DFC），以官方 .cif 放入 pdb_cif/。",
            "名称/URL 冲突见 pdb_id_resolution.json：77NRF_2 为笔误，实际条目 7NRF；2NOV 保留（2N0V 亦存在，pdbFileUrl 指向 2NOV）；4 条 pdbUrl 为 UNRE 占位。",
            "MD 模型仅打包官方 representative PDB（约 10–35 KB/条）；DCD/PSF 轨迹已索引但未下载。",
        ],
    }

    # PubChem protected amino acid monomers
    pcm = BASE / "pubchem_monomers"
    pcm_summary = read_json(pcm / "download_summary.json")
    pcm_csv = pcm / "monomers.csv"
    pcm_csv_info = csv_info(pcm_csv) if pcm_csv.exists() else None
    pcm_counts = pcm_summary.get("status_counts") or {}
    pcm_files = [
        file_entry(p)
        for p in (pcm_csv, pcm / "raw" / "pubchem_monomers.jsonl",
                  pcm / "provenance.json", pcm / "README.md",
                  pcm / "SHA256SUMS.txt", pcm / "PubChem_ProtectedAminoAcids.zip")
        if p.exists()
    ]
    manifest["databases"]["pubchem_monomers"] = {
        "source": "https://pubchem.ncbi.nlm.nih.gov/rest/pug",
        "license_note": "PubChem 数据为公共领域声明（无使用限制）；逐条记录含 CID 与 source_url 可回溯官方条目。",
        "files": pcm_files,
        "coverage": {
            "targets": pcm_summary.get("targets"),
            "retrieved": pcm_summary.get("retrieved"),
            "status_counts": pcm_counts,
            "sdf_3d": pcm_summary.get("sdf_3d"),
            "sdf_2d": pcm_summary.get("sdf_2d"),
            "csv_rows": pcm_csv_info.get("rows") if pcm_csv_info else None,
            "generated_at": pcm_summary.get("generated_at"),
            "zip_sha256": pcm_summary.get("zip_sha256"),
        },
    }

    # Cross-database checks
    cyc_smiles_rows = read_json(cyc / "structures" / "smiles_package_summary.json").get("smiles_rows")
    dba_rdkit = read_json(dba / "structures" / "dbaasp_smiles_rdkit_check.json")

    def missing_kind(kind: str) -> int:
        path = dba_struct / "dbaasp_structures_missing.csv"
        if not path.exists():
            return 0
        with open(path, encoding="utf-8-sig", errors="replace", newline="") as f:
            return sum(1 for r in csv.DictReader(f) if (r.get("kind") or "").strip() == kind)

    dba_pdb_missing = missing_kind("pdb")
    dba_md_missing = missing_kind("md")
    manifest["checks"] = {
        "pubchem_monomers_all_retrieved": (
            pcm_summary.get("retrieved") == pcm_summary.get("targets")
        ) if pcm_summary else None,
        "pubchem_monomers_csv_rows_match_targets": (
            pcm_csv_info.get("rows") == pcm_summary.get("targets")
        ) if pcm_csv_info and pcm_summary else None,
        "pubchem_monomers_sdf_per_target": (
            (pcm_summary.get("sdf_3d", 0) + pcm_summary.get("sdf_2d", 0))
            == pcm_summary.get("retrieved", 0)
            - pcm_counts.get("not_found", 0)
            - pcm_counts.get("parse_failed", 0)
        ) if pcm_summary else None,
        "pubchem_monomers_no_parse_or_stereo_failures": (
            pcm_counts.get("parse_failed", 0) == 0
            and pcm_counts.get("stereo_same_as_L", 0) == 0
        ) if pcm_summary else None,
        "cyc_assay_union_matches_all": len(cyc_assay_union) == len(cyc_ids) and not (cyc_assay_union - cyc_ids),
        "cyc_monomer_analog_covers_all": analog_union == monomer_ids,
        "cyc_smiles_rows_8466": cyc_smiles_rows == 8466,
        "cyc_smiles_rdkit_parseable": read_json(cyc / "structures" / "smiles_rdkit_check.json").get("bad") == 0,
        "cyc_vacuum_mol_7451": count_files(cyc / "structures" / "vacuum", "*.mol") == 7451,
        "cyc_chloroform_mol_7451": count_files(cyc / "structures" / "chloroform", "*.mol") == 7451,
        "cyc_water_mol_7451": count_files(cyc / "structures" / "water", "*.mol") == 7451,
        "npmmpd_assay_rows_sum": 3985 + 1808 + 679 + 7 + 106,
        "npmmpd_assay_sum_equals_overall": (3985 + 1808 + 679 + 7 + 106) == len(overall),
        "dbaasp_peptides_unique_25542": len(pep_ids) == 25542,
        "dbaasp_hemolytic_unique_14221": len(hemo_ids) == 14221,
        "dbaasp_fasta_sequences_24871": (fasta_n == 24871) if fasta_n is not None else None,
        "dbaasp_detail_rows_25542": dba_detail_info["rows"] == 25542,
        "dbaasp_smiles_rdkit_parseable": (dba_rdkit.get("bad") == 0) if dba_rdkit else None,
        "dbaasp_pdb_files_match_index": (
            count_files(dba / "structures" / "pdb", "*.pdb")
            + count_files(dba / "structures" / "pdb_cif", "*.cif")
            + dba_pdb_missing
        ) == (dba_build.get("pdb", {}).get("unique_pdb_ids") or -1),
        "dbaasp_md_files_match_index": (
            count_files(dba / "structures" / "md_representative", "*.pdb") + dba_md_missing
        ) == (dba_build.get("md_model", {}).get("unique_entity_ids") or -1),
        "hemolytik_detail_complete": detail_info["rows"] == 2970,
        "hemolytik_split_sum_matches_all": 2950 == len(hemo_rows),
        "hemolytik_structure_zips_present": count_files(hemo, "str_mod/*.zip") > 0,
    }

    manifest["known_gaps"] = [
        "CycPeptMPDB 3D 结构为逐肽 MOL（真空/氯仿/水），非单一 SDF 批量包；1,015 条肽官方无任何 3D MOL（真空 404、CHCl3/H2O 3DPSA 为空）。",
        "CycPeptMPDB 3D MOL 只做格式与坐标非零检查，未做几何优化、手性或构象一致性复核。",
        "Hemolytik 六张分表并非总表完整分区（少 20 条，且含重复序列）；以 allsequences.txt 为准。",
        f"Hemolytik 活性值需逐条详情页解析；当前仅 {detail_info['rows']}/2,970，站点在抓取 134 条后触发限流/TLS 拒绝；2026-12-15 用户报告网站已关闭、Ian 决定先记为不可用数据源，剩余 2,836 条不再追补（缺口保留记录）。",
        "Hemolytik 官方结构 ZIP（str_mod/allstructures.zip 及六个分类包）0/7：2026-12-13 探测 HTTPS SSLEOFError、HTTP RemoteDisconnected，2026-12-15 复核父路径与旧域名 crdd.osdd.net 同样不可达，用户报告网站已关闭；Wayback 无 ZIP 快照；未使用代理/缓存绕过；2026-12-15 Ian 决定先记为不可用数据源，不再追补（缺口保留记录）。",
        "NPMMPD 站点当前数据量大于 About/论文中的 4,602 unique / 5,638 datapoints；清单同时保留两组数字。",
        "CycPeptMPDB/NPMMPD/Hemolytik 未找到明确再分发许可；公开再分发前需向数据方确认。",
        "DBAASP SMILES 从详情 API 逐条提取；同一肽可有多条互变异构体 SMILES；部分肽无 SMILES/PDB/MD 模型，已在索引与缺口清单中保留。",
        "DBAASP 实验 PDB 以 RCSB 4 字符标准条目打包（链后缀映射到标准 ID）；6 个条目仅 RCSB mmCIF（已放入 pdb_cif/）；77NRF_2→7NRF 名称笔误已按 pdbUrl 解析，2NOV/2N0V 歧义保留名称 ID，4 条 pdbUrl 为 UNRE 占位。",
        "DBAASP MD 仅打包 representative PDB，DCD/PSF 轨迹已索引但未下载；个别实体 presign/S3 返回 404（如 peptide 806），记入 missing CSV。",
        "DBAASP FASTA 为 24,871 条，少于肽表 25,542：671 条多链记录未导出到 FASTA，但序列仍保存在 dbaasp_peptides.csv（多链以空格分隔）。",
        "DBAASP target-activity 覆盖 24,919 个肽，623 个肽无靶标活性记录；antibiofilm 覆盖 773 个肽。",
        "3D 结构仅做格式与坐标非零检查，未做外部几何/能量复核；未知性质仍应显示「未知—待验证」。",
        "本次仅完成数据下载与校验，尚未把外部数据规范化或接入 pepsynth。",
    ]

    if pcm_counts.get("not_found"):
        manifest["known_gaps"].append(
            f"PubChem 单体包：{pcm_counts['not_found']} 个目标官方无条目（not_found，别名轨迹见 pubchem_monomers/provenance.json）；status_counts 其余项见 coverage。"
        )
    if pcm_counts.get("formula_mismatch"):
        manifest["known_gaps"].append(
            f"PubChem 单体包：{pcm_counts['formula_mismatch']} 条 formula_mismatch（PubChem 记录与预期分子式不符，保留待人工复核）。"
        )
    manifest["known_gaps"].append(
        "结构数据三层架构：building-block 级官方机读数据 = PubChem 单体包（174 目标：17 protected_forms"
        "全面板 + blocks.yaml 全部非天然残基别名，SMILES/InChI/SDF）；"
        "环肽/修饰肽参考结构 = CycPeptMPDB + DBAASP 结构包；完整受保护肽整肽结构 = pepsynth depict 管线按需生成"
        "（外部源只到单体级，无全保护肽收录）；三层组合说明见 STRUCTURE_SOURCES.md。"
    )

    out = BASE / "MANIFEST.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print("WROTE", out, flush=True)
    print(json.dumps(manifest["checks"], ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
