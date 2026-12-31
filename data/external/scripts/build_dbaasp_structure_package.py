"""Build DBAASP SMILES/PDB/MD indexes from extracted detail JSONL."""
from __future__ import annotations

import csv
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parents[3] / "data/external/dbaasp"
SRC = BASE / "dbaasp_details.jsonl"
OUT = BASE / "structures"
SMI = OUT / "dbaasp_smiles_top_level.smi"
SMILES_CSV = OUT / "dbaasp_smiles_all.csv"
PDB_INDEX = OUT / "dbaasp_pdb_index.csv"
PDB_IDS = OUT / "dbaasp_pdb_ids.txt"
MD_INDEX = OUT / "dbaasp_md_index.csv"
MD_IDS = OUT / "dbaasp_md_entity_ids.txt"
SUMMARY = OUT / "dbaasp_structure_summary.json"
PDB_RE = re.compile(r"^[0-9A-Za-z]{4}")
RESOLUTION = OUT / "pdb_id_resolution.json"


def load_overrides() -> dict[str, str]:
    if not RESOLUTION.exists():
        return {}
    try:
        data = json.load(open(RESOLUTION, encoding="utf-8"))
    except Exception:
        return {}
    return {k: v.get("chosen", "") for k, v in (data.get("overrides") or {}).items() if v.get("chosen")}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def clean(value) -> str:
    return str(value or "").strip()


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    errors = 0
    if SRC.exists():
        with open(SRC, encoding="utf-8") as f:
            for line in f:
                try:
                    obj = json.loads(line)
                except Exception:
                    continue
                if obj.get("http_status") != 200:
                    errors += 1
                    continue
                rows.append(obj)

    seen_smiles = set()
    smi_rows = smi_lines = 0
    csv_rows = []
    peptides_with_top = set()
    peptides_with_mono_smiles = set()
    top_smiles_count = mono_smiles_count = 0
    bad_smiles = []

    for obj in rows:
        pid = clean(obj.get("id"))
        url = f"https://dbaasp.org/peptides/{pid}"
        for k, s in enumerate(obj.get("smiles") or []):
            val = clean(s.get("smiles"))
            if not val or any(c.isspace() for c in val):
                bad_smiles.append((pid, "peptide", s.get("id")))
                continue
            sid = clean(s.get("id")) or str(k)
            label = f"DBAASP:{pid}:{sid}"
            line = f"{val}\t{label}\n"
            if line not in seen_smiles:
                seen_smiles.add(line)
                smi_lines += 1
            csv_rows.append([pid, "peptide", "", sid, val, clean(s.get("pubChemCid")),
                             clean(s.get("description")), s.get("manuallyEdited"), url])
            smi_rows += 1
            top_smiles_count += 1
            peptides_with_top.add(pid)
        for m in obj.get("monomers") or []:
            mid = clean(m.get("id"))
            for k, s in enumerate(m.get("smiles") or []):
                val = clean(s.get("smiles"))
                if not val or any(c.isspace() for c in val):
                    bad_smiles.append((pid, f"monomer:{mid}", s.get("id")))
                    continue
                sid = clean(s.get("id")) or str(k)
                csv_rows.append([pid, "monomer", mid, sid, val, clean(s.get("pubChemCid")),
                                 clean(s.get("description")), s.get("manuallyEdited"), url])
                mono_smiles_count += 1
                peptides_with_mono_smiles.add(pid)

    with open(SMI, "w", encoding="utf-8", newline="\n") as f:
        for line in sorted(seen_smiles):
            f.write(line)
    with open(SMILES_CSV, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["peptide_id", "level", "monomer_id", "smiles_id", "smiles", "pubChemCid",
                    "description", "manuallyEdited", "source_url"])
        w.writerows(csv_rows)

    pdb_rows = []
    pdb_ids = set()
    peptides_with_pdb = set()
    overrides = load_overrides()
    for obj in rows:
        pid = clean(obj.get("id"))
        url = f"https://dbaasp.org/peptides/{pid}"
        entries = [("", p) for p in (obj.get("pdbs") or [])]
        for m in obj.get("monomers") or []:
            mid = clean(m.get("id"))
            entries.extend((mid, p) for p in (m.get("pdbs") or []))
        for mid, p in entries:
            name = clean(p.get("name"))
            if not name:
                continue
            m4 = PDB_RE.match(name)
            if not m4:
                continue
            pdb_id = overrides.get(f"{pid}|{name}") or m4.group(0).upper()
            pdb_ids.add(pdb_id)
            peptides_with_pdb.add(pid)
            pdb_rows.append([pid, mid, name, pdb_id, clean(p.get("pdbFileUrl")),
                             clean(p.get("pdbUrl")), url])
    with open(PDB_INDEX, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["peptide_id", "monomer_id", "pdb_name", "pdb_id", "pdb_file_url", "pdb_url", "source_url"])
        w.writerows(pdb_rows)
    with open(PDB_IDS, "w", encoding="utf-8", newline="\n") as f:
        for pdb_id in sorted(pdb_ids):
            f.write(pdb_id + "\n")

    md_rows = []
    md_entities = set()
    md_peptide_entities = set()
    md_monomer_entities = set()
    peptides_with_md = set()

    def add_md(pid, entity_type, entity_id, model):
        if not entity_id or not isinstance(model, dict):
            return
        md_entities.add((entity_type, str(entity_id)))
        peptides_with_md.add(pid)
        if entity_type == "peptide":
            md_peptide_entities.add(str(entity_id))
        else:
            md_monomer_entities.add(str(entity_id))
        md_rows.append([
            pid, entity_type, str(entity_id), model.get("protocolId"),
            clean(model.get("representativeStructure")), clean(model.get("trajectoryDCD")),
            clean(model.get("trajectoryPSF")), f"https://dbaasp.org/peptides/{pid}",
            f"https://dbaasp.org/peptides/{entity_id}/mds-models/representative-structure",
        ])

    for obj in rows:
        pid = clean(obj.get("id"))
        add_md(pid, "peptide", pid, obj.get("structureModel"))
        for m in obj.get("monomers") or []:
            add_md(pid, "monomer", clean(m.get("id")), m.get("structureModel"))
    with open(MD_INDEX, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["peptide_id", "entity_type", "entity_id", "protocol_id", "representative_structure",
                    "trajectory_dcd", "trajectory_psf", "source_url", "asset_endpoint"])
        w.writerows(md_rows)
    with open(MD_IDS, "w", encoding="utf-8", newline="\n") as f:
        for entity_type, entity_id in sorted(md_entities):
            f.write(f"{entity_type}\t{entity_id}\n")

    missing_path = BASE / "dbaasp_details_missing.csv"
    detail_missing = 0
    if missing_path.exists():
        with open(missing_path, encoding="utf-8-sig", errors="replace") as f:
            detail_missing = max(sum(1 for _ in f) - 1, 0)
    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "detail_rows_ok": len(rows),
        "detail_rows_error": errors,
        "detail_missing_4xx": detail_missing,
        "smiles": {
            "peptides_with_top_level": len(peptides_with_top),
            "top_level_entries": top_smiles_count,
            "peptides_with_monomer_level": len(peptides_with_mono_smiles),
            "monomer_level_entries": mono_smiles_count,
            "unique_smi_lines": smi_lines,
            "bad_smiles_entries": len(bad_smiles),
            "smi_file": {"name": SMI.name, "bytes": SMI.stat().st_size, "sha256": sha256(SMI)},
            "csv_file": {"name": SMILES_CSV.name, "bytes": SMILES_CSV.stat().st_size, "sha256": sha256(SMILES_CSV)},
        },
        "pdb": {
            "pdb_references": len(pdb_rows),
            "unique_pdb_ids": len(pdb_ids),
            "peptides_with_pdb": len(peptides_with_pdb),
            "resolved_overrides": len(overrides),
            "index_file": {"name": PDB_INDEX.name, "bytes": PDB_INDEX.stat().st_size, "sha256": sha256(PDB_INDEX)},
            "ids_file": {"name": PDB_IDS.name, "lines": len(pdb_ids), "sha256": sha256(PDB_IDS)},
        },
        "md_model": {
            "entities": len(md_entities),
            "unique_entity_ids": len({eid for _, eid in md_entities}),
            "peptide_entities": len(md_peptide_entities),
            "monomer_entities": len(md_monomer_entities),
            "peptides_with_md": len(peptides_with_md),
            "index_file": {"name": MD_INDEX.name, "bytes": MD_INDEX.stat().st_size, "sha256": sha256(MD_INDEX)},
            "ids_file": {"name": MD_IDS.name, "lines": len(md_entities), "sha256": sha256(MD_IDS)},
        },
        "notes": [
            "PDB chain-suffixed names (e.g. 1XKM_1) are mapped to the 4-character RCSB entry; download canonical PDB files.",
            "pdb_id_resolution.json records name/URL conflicts: 77NRF_2 -> 7NRF (extra leading 7 in DBAASP name; RCSB 77NR=404, 7NRF=200); 2NOV kept although 2N0V also exists (pdbFileUrl points to 2NOV); four UNRE pdbUrl placeholders keep their name IDs.",
            "MD representative files are official DBAASP modeled PDBs; DCD/PSF trajectories are indexed but not included.",
        ],
    }
    with open(SUMMARY, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
