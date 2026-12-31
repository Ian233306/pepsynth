"""Download DBAASP public export segments (CSV/FASTA) with provenance manifest."""
from __future__ import annotations

import csv
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

BASE = Path(__file__).resolve().parents[3] / "data/external/dbaasp"
RAW = BASE / "raw"
RAW.mkdir(parents=True, exist_ok=True)
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0 Safari/537.36"
S = requests.Session()
S.headers.update({"User-Agent": UA, "Referer": "https://dbaasp.org/search"})

JOBS = [
    {
        "key": "peptides",
        "endpoint": "peptides.csv",
        "total": 25542,
        "params": {},
        "kind": "csv",
    },
    {
        "key": "hemolytic_cytotoxic",
        "endpoint": "peptides-hemolytic-and-cytotoxic-activities.csv",
        "total": 14221,
        "params": {"hemolyticAndCytotoxicActivitie.value": "on"},
        "kind": "csv",
    },
    {
        "key": "target_activity",
        "endpoint": "peptides-activity-against-target-species.csv",
        "total": 25542,
        "params": {},
        "kind": "csv",
    },
    {
        "key": "antibiofilm",
        "endpoint": "peptides-antibiofilm-activities.csv",
        "total": 25542,
        "params": {},
        "kind": "csv",
    },
    {
        "key": "fasta",
        "endpoint": "peptides.fasta",
        "total": 25542,
        "params": {},
        "kind": "fasta",
    },
]


def fetch(url: str, params: dict) -> requests.Response:
    last = None
    for attempt in range(1, 4):
        try:
            r = S.get(url, params=params, timeout=120)
            if r.status_code == 200:
                return r
            last = f"HTTP {r.status_code}: {r.text[:120]}"
        except Exception as exc:  # noqa: BLE001
            last = repr(exc)
        time.sleep(2.0 * attempt)
    raise RuntimeError(last or "unknown error")


def main() -> None:
    manifest = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": "https://dbaasp.org",
        "terms": "Open access; attribution required (https://dbaasp.org/terms-and-conditions)",
        "jobs": {},
    }
    for job in JOBS:
        key = job["key"]
        endpoint = job["endpoint"]
        kind = job["kind"]
        total = job["total"]
        segments = (total + 999) // 1000
        suffix = ".fasta" if kind == "fasta" else ".csv"
        combined_path = BASE / f"dbaasp_{key}{suffix}"
        seg_records = []
        combined_rows = 0
        combined_peptides = set()
        header = None
        mode = "w" if kind == "fasta" else "w"
        with open(combined_path, mode, encoding="utf-8", newline="" if kind == "csv" else None) as out:
            writer = csv.writer(out) if kind == "csv" else None
            for seg in range(segments):
                offset = seg * 1000
                params = dict(job["params"])
                params["X-GOOGLE-RECAPTCHA-RESPONSE"] = ""
                params["offset"] = offset
                params["limit"] = min(1000, total - offset)
                url = f"https://dbaasp.org/exports/{endpoint}"
                r = fetch(url, params)
                raw_path = RAW / f"{key}_{offset:05d}{suffix}"
                raw_path.write_bytes(r.content)
                rows = None
                uniq = None
                if kind == "csv":
                    text = r.content.decode("utf-8-sig", errors="replace")
                    parsed = list(csv.reader(text.splitlines()))
                    if not parsed:
                        raise RuntimeError(f"empty CSV segment {key} offset {offset}")
                    seg_header = parsed[0]
                    data = parsed[1:]
                    if header is None:
                        header = seg_header
                        writer.writerow(header)
                    elif seg_header != header:
                        raise RuntimeError(f"header mismatch {key} offset {offset}")
                    for row in data:
                        writer.writerow(row)
                    rows = len(data)
                    combined_rows += rows
                    if data:
                        idx = 0  # both peptides.csv (ID) and activity CSVs (Peptide ID)
                        uniq = {row[idx] for row in data if row}
                        combined_peptides.update(uniq)
                else:
                    text = r.content.decode("utf-8", errors="replace")
                    if text and not text.endswith("\n"):
                        text += "\n"
                    out.write(text)
                    rows = sum(1 for line in text.splitlines() if line.startswith(">"))
                    combined_rows += rows
                seg_records.append({
                    "offset": offset,
                    "limit": params["limit"],
                    "http_status": r.status_code,
                    "bytes": len(r.content),
                    "rows": rows,
                    "unique_ids": len(uniq) if uniq is not None else None,
                    "raw_file": str(raw_path.relative_to(BASE)),
                })
                print(f"{key} offset={offset} bytes={len(r.content)} rows={rows}", flush=True)
                time.sleep(0.6)
        manifest["jobs"][key] = {
            "url": f"https://dbaasp.org/exports/{endpoint}",
            "params": job["params"],
            "total_peptides": total,
            "segments": seg_records,
            "combined_file": str(combined_path.relative_to(BASE)),
            "combined_rows": combined_rows,
            "combined_unique_peptide_ids": len(combined_peptides) if kind == "csv" else None,
            "header": header,
        }
    with open(BASE / "export_manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
