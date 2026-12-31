"""Build CycPeptMPDB SMILES/HELM package from the official peptide CSV."""
from __future__ import annotations

import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parents[3] / "data/external/cycpeptmpdb"
SRC = BASE / "CycPeptMPDB_Peptide_All.csv"
OUT = BASE / "structures"
SMI = OUT / "cycpeptmpdb_smiles.smi"
HELM = OUT / "cycpeptmpdb_helm.csv"
SUMMARY = OUT / "smiles_package_summary.json"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with open(SRC, encoding="utf-8-sig", errors="replace", newline="") as f:
        rows = list(csv.DictReader(f))
    seen = set()
    bad = []
    with open(SMI, "w", encoding="utf-8", newline="\n") as fs, \
         open(HELM, "w", encoding="utf-8", newline="") as fh:
        wh = csv.writer(fh)
        wh.writerow(["CycPeptMPDB_ID", "SMILES", "HELM", "HELM_URL", "Sequence", "Source"])
        for row in rows:
            pid = str(row.get("ID", "")).strip()
            smiles = (row.get("SMILES") or "").strip()
            helm = (row.get("HELM") or "").strip()
            if not pid or not smiles or any(c.isspace() for c in smiles):
                bad.append(pid or "?")
                continue
            if pid in seen:
                bad.append(pid)
                continue
            seen.add(pid)
            fs.write(f"{smiles}\tCycPeptMPDB_ID_{pid}\n")
            wh.writerow([pid, smiles, helm, row.get("HELM_URL", ""), row.get("Sequence", ""), row.get("Source", "")])
    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source_csv": SRC.name,
        "source_url": "http://cycpeptmpdb.com/download/",
        "rows_in_source": len(rows),
        "smiles_rows": len(seen),
        "bad_rows": bad,
        "smiles_file": {"name": SMI.name, "bytes": SMI.stat().st_size, "sha256": sha256(SMI)},
        "helm_file": {"name": HELM.name, "bytes": HELM.stat().st_size, "sha256": sha256(HELM)},
        "format_note": "SMILES file: <SMILES>\\t<CycPeptMPDB_ID_#>; HELM CSV preserves official HELM/URL/Sequence columns.",
    }
    with open(SUMMARY, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
