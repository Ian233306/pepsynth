"""Verify structure packages: counts, statuses, ZIP integrity, 3D coordinate flags."""
from __future__ import annotations

import csv
import json
import zipfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parents[3] / "data/external"


def csv_rows(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, encoding="utf-8-sig", errors="replace", newline="") as f:
        return list(csv.DictReader(f))


def count_files(path: Path, pattern: str) -> int:
    return len([p for p in path.glob(pattern) if p.is_file()]) if path.exists() else 0


def zip_check(path: Path) -> dict:
    if not path.exists():
        return {"present": False}
    with zipfile.ZipFile(path) as zf:
        bad = zf.testzip()
        names = zf.namelist()
    return {"present": True, "entries": len(names), "testzip_bad": bad,
            "bytes": path.stat().st_size}


def main() -> None:
    cyc = BASE / "cycpeptmpdb"
    dba = BASE / "dbaasp"
    cyc_inv = csv_rows(cyc / "structures_inventory.csv")
    dba_inv = csv_rows(dba / "structures" / "dbaasp_structures_inventory.csv")
    cyc_counts = Counter((r.get("variant"), r.get("status")) for r in cyc_inv)
    dba_counts = Counter((r.get("kind"), r.get("status")) for r in dba_inv)
    z0 = 0
    for r in cyc_inv:
        if r.get("status") not in ("ok", "cached"):
            continue
        note = r.get("note") or ""
        if "z_nonzero=0" in note:
            z0 += 1
    cyc_smi = 0
    smi_path = cyc / "structures" / "cycpeptmpdb_smiles.smi"
    if smi_path.exists():
        cyc_smi = sum(1 for line in smi_path.read_text(encoding="utf-8").splitlines() if line.strip())
    out = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "cyc": {
            "zip": zip_check(cyc / "CycPeptMPDB_3D_SMILES.zip"),
            "mol_files": {
                "vacuum": count_files(cyc / "structures" / "vacuum", "*.mol"),
                "chloroform": count_files(cyc / "structures" / "chloroform", "*.mol"),
                "water": count_files(cyc / "structures" / "water", "*.mol"),
            },
            "smiles_lines": cyc_smi,
            "inventory_status": {f"{v}|{s}": n for (v, s), n in sorted(cyc_counts.items())},
            "mol_z_nonzero_zero": z0,
            "missing_rows": len(csv_rows(cyc / "structures_missing.csv")),
        },
        "dbaasp": {
            "zip": zip_check(dba / "DBAASP_3D_SMILES.zip"),
            "pdb_files": count_files(dba / "structures" / "pdb", "*.pdb"),
            "pdb_cif_files": count_files(dba / "structures" / "pdb_cif", "*.cif"),
            "md_files": count_files(dba / "structures" / "md_representative", "*.pdb"),
            "inventory_status": {f"{k}|{s}": n for (k, s), n in sorted(dba_counts.items())},
            "missing_rows": len(csv_rows(dba / "structures" / "dbaasp_structures_missing.csv")),
        },
    }
    path = BASE / "STRUCTURE_VERIFICATION.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
