"""Package structure downloads into reproducible ZIP archives.

Usage: python package_structures.py cyc|dbaasp
"""
from __future__ import annotations

import hashlib
import json
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parents[3] / "data/external"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def add_file(zf: zipfile.ZipFile, path: Path, arcname: str) -> int:
    if not path.exists() or not path.is_file():
        return 0
    zf.write(path, arcname)
    return 1


def add_tree(zf: zipfile.ZipFile, root: Path, arcroot: str, pattern: str) -> int:
    n = 0
    if not root.exists():
        return 0
    for p in sorted(root.glob(pattern)):
        if p.is_file():
            zf.write(p, f"{arcroot}/{p.name}")
            n += 1
    return n


def cyc() -> None:
    db = BASE / "cycpeptmpdb"
    out = db / "CycPeptMPDB_3D_SMILES.zip"
    summary = {}
    sp = db / "structures" / "structures_summary.json"
    if sp.exists():
        summary = json.load(open(sp, encoding="utf-8"))
    smiles_summary = {}
    smp = db / "structures" / "smiles_package_summary.json"
    if smp.exists():
        smiles_summary = json.load(open(smp, encoding="utf-8"))
    counts = summary.get("counts", {})
    readme = f"""CycPeptMPDB 3D structures + SMILES/HELM
=========================================
Generated: {datetime.now(timezone.utc).isoformat(timespec='seconds')}
Official source: http://cycpeptmpdb.com/download/
Per-peptide pages: http://cycpeptmpdb.com/peptides/id_<ID>/

Contents
--------
smiles/cycpeptmpdb_smiles.smi        8,466 official SMILES (SMILES<TAB>CycPeptMPDB_ID_#)
smiles/cycpeptmpdb_helm.csv          8,466 HELM strings with official HELM URL + sequence
mol_vacuum/                          Official 3D MOL, original/vacuum
mol_chloroform/                      Official 3D MOL, chloroform
mol_water/                           Official 3D MOL, water

Availability
------------
Download run: {json.dumps(counts, ensure_ascii=False)}
SMILES package: {json.dumps(smiles_summary.get('smiles_rows'), ensure_ascii=False)} rows
1,015 peptides have no official 3D MOL at all (vacuum file 404; CHCl3/H2O 3DPSA empty).
All structures are official CycPeptMPDB files; no conformers were generated locally.
License: no explicit redistribution text found on the download/Usage pages; cite the
CycPeptMPDB paper and confirm with the authors before public redistribution.
"""
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        zf.writestr("README.txt", readme)
        add_file(zf, db / "structures" / "cycpeptmpdb_smiles.smi", "smiles/cycpeptmpdb_smiles.smi")
        add_file(zf, db / "structures" / "cycpeptmpdb_helm.csv", "smiles/cycpeptmpdb_helm.csv")
        add_file(zf, db / "structures" / "smiles_package_summary.json", "smiles/smiles_package_summary.json")
        add_file(zf, db / "structures" / "smiles_rdkit_check.json", "smiles/smiles_rdkit_check.json")
        n_vac = add_tree(zf, db / "structures" / "vacuum", "mol_vacuum", "*.mol")
        n_chl = add_tree(zf, db / "structures" / "chloroform", "mol_chloroform", "*.mol")
        n_wat = add_tree(zf, db / "structures" / "water", "mol_water", "*.mol")
        add_file(zf, db / "structures_inventory.csv", "inventory/structures_inventory.csv")
        add_file(zf, db / "structures_missing.csv", "inventory/structures_missing.csv")
        add_file(zf, db / "structures_summary.json", "inventory/structures_summary.json")
    info = {
        "zip": str(out.relative_to(BASE)).replace("\\", "/"),
        "bytes": out.stat().st_size,
        "sha256": sha256(out),
        "mol_counts": {"vacuum": n_vac, "chloroform": n_chl, "water": n_wat},
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    (db / "cyc_structure_package.json").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(info, ensure_ascii=False, indent=2))


def dbaasp() -> None:
    db = BASE / "dbaasp"
    st = db / "structures"
    out = db / "DBAASP_3D_SMILES.zip"
    build = {}
    bp = st / "dbaasp_structure_summary.json"
    if bp.exists():
        build = json.load(open(bp, encoding="utf-8"))
    dl = {}
    dp = st / "dbaasp_structures_download_summary.json"
    if dp.exists():
        dl = json.load(open(dp, encoding="utf-8"))
    n_pdb = len(list((st / "pdb").glob("*.pdb"))) if (st / "pdb").exists() else 0
    n_cif = len(list((st / "pdb_cif").glob("*.cif"))) if (st / "pdb_cif").exists() else 0
    n_md = len(list((st / "md_representative").glob("*.pdb"))) if (st / "md_representative").exists() else 0
    readme = f"""DBAASP 3D structures + SMILES
=============================
Generated: {datetime.now(timezone.utc).isoformat(timespec='seconds')}
Official source: https://dbaasp.org/
Detail API: https://dbaasp.org/peptides/<id>
Terms: openly available; attribution required.

Contents
--------
smiles/dbaasp_smiles_top_level.smi  Peptide-level official SMILES (one line per SMILES entry)
smiles/dbaasp_smiles_all.csv        Peptide- and monomer-level SMILES with PubChem CID
pdb/<PDBID>.pdb                     Canonical RCSB entries referenced by DBAASP (chain suffixes mapped to 4-char ID)
pdb_cif/<PDBID>.cif                 mmCIF fallback for entries RCSB serves only in mmCIF (large complexes)
md_representative/<entity_id>.pdb   Official DBAASP MD representative 3D PDB models
indexes/                            PDB and MD indexes, downloaded-file inventory, missing lists

Counts
------
Index build: {json.dumps(build.get('smiles', {}), ensure_ascii=False)}
PDB index: {json.dumps(build.get('pdb', {}), ensure_ascii=False)}
MD index: {json.dumps(build.get('md_model', {}), ensure_ascii=False)}
Download: {json.dumps(dl, ensure_ascii=False)}
Files present: pdb={n_pdb}, pdb_cif={n_cif}, md_representative={n_md}

Scope notes
-----------
- Experimental 3D structures are downloaded as canonical RCSB PDB entries; DBAASP
  chain-suffixed names such as 1XKM_1 map to entry 1XKM.
- Six entries have no PDB-format file at RCSB (large complexes 4V7L, 9D7R, 9DFC
  and 8AN9, 8ANO, 8AOO); their official mmCIF files are included under pdb_cif/.
- DBAASP name "77NRF_2" is a typo for 7NRF (extra leading 7); the official pdbUrl
  is authoritative and entry 7NRF is included. See indexes/pdb_id_resolution.json.
- MD trajectories (DCD/PSF, including with-water variants) are indexed but NOT
  included in this ZIP; only the official representative PDB is packaged.
- Some DBAASP peptides have no SMILES, PDB, or MD model; they remain in the
  indexes with their available fields and are counted as gaps.
- No structures were generated or altered locally.
"""
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        zf.writestr("README.txt", readme)
        add_file(zf, st / "dbaasp_smiles_top_level.smi", "smiles/dbaasp_smiles_top_level.smi")
        add_file(zf, st / "dbaasp_smiles_all.csv", "smiles/dbaasp_smiles_all.csv")
        add_file(zf, st / "dbaasp_smiles_rdkit_check.json", "smiles/dbaasp_smiles_rdkit_check.json")
        n_pdb = add_tree(zf, st / "pdb", "pdb", "*.pdb")
        n_cif = add_tree(zf, st / "pdb_cif", "pdb_cif", "*.cif")
        n_md = add_tree(zf, st / "md_representative", "md_representative", "*.pdb")
        for name in [
            "dbaasp_pdb_index.csv", "dbaasp_pdb_ids.txt", "dbaasp_md_index.csv",
            "dbaasp_md_entity_ids.txt", "dbaasp_structure_summary.json",
            "dbaasp_structures_inventory.csv", "dbaasp_structures_missing.csv",
            "dbaasp_structures_download_summary.json", "pdb_id_resolution.json",
        ]:
            add_file(zf, st / name, f"indexes/{name}")
    info = {
        "zip": str(out.relative_to(BASE)).replace("\\", "/"),
        "bytes": out.stat().st_size,
        "sha256": sha256(out),
        "pdb_files": n_pdb,
        "pdb_cif_files": n_cif,
        "md_representative_files": n_md,
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    (db / "dbaasp_structure_package.json").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(info, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("cyc", "dbaasp"):
        raise SystemExit("usage: package_structures.py cyc|dbaasp")
    {"cyc": cyc, "dbaasp": dbaasp}[sys.argv[1]]()
