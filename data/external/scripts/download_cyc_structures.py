"""Download official CycPeptMPDB 3D MOL files (vacuum/chloroform/water).

Resumable; verifies MOL blocks and 3D coordinates; logs missing variants.
Env: CYC_WORKERS (default 4), CYC_LIMIT (smoke test), CYC_VARIANTS (comma list).
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import requests

BASE = Path(__file__).resolve().parents[3] / "data/external/cycpeptmpdb"
SRC = BASE / "CycPeptMPDB_Peptide_All.csv"
OUT = BASE / "structures"
INV = BASE / "structures_inventory.csv"
MISSING = BASE / "structures_missing.csv"
SUMMARY = BASE / "structures_summary.json"
LOG = BASE / "structures_download.log"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0 Safari/537.36"
ROOT = "http://cycpeptmpdb.com/static//peptides"

VARIANTS = {
    "vacuum": ("mol", "CycPeptMPDB_ID_{id}.mol", None),
    "chloroform": ("mol_CHCl3", "CycPeptMPDB_ID_{id}_CHCl3.mol", "CHCl3_3DPSA"),
    "water": ("mol_H2O", "CycPeptMPDB_ID_{id}_H2O.mol", "H2O_3DPSA"),
}

WORKERS = int(os.environ.get("CYC_WORKERS", "4"))
LIMIT = int(os.environ.get("CYC_LIMIT", "0"))
ONLY = [v.strip() for v in os.environ.get("CYC_VARIANTS", "").split(",") if v.strip()]
RETRIES = 3
MAX_NET_FAIL = 25

log_lock = threading.Lock()
write_lock = threading.Lock()
fail_lock = threading.Lock()
local = threading.local()
net_failures = 0
stop_event = threading.Event()


def log(msg: str) -> None:
    line = f"{datetime.now(timezone.utc).isoformat(timespec='seconds')} {msg}"
    with log_lock:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
        print(line, flush=True)


def session() -> requests.Session:
    if not hasattr(local, "s"):
        s = requests.Session()
        s.headers.update({"User-Agent": UA})
        local.s = s
    return local.s


def valid_mol(path: Path) -> bool:
    if not path.exists() or path.stat().st_size < 500:
        return False
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    return "M  END" in text and "\n" in text


def mol_stats(path: Path) -> tuple[int, int]:
    atoms = 0
    z_nonzero = 0
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return 0, 0
    for line in lines[4:]:
        if line.startswith("M  END"):
            break
        parts = line.split()
        if len(parts) >= 4:
            try:
                z = float(parts[2])
            except ValueError:
                continue
            atoms += 1
            if abs(z) > 1e-6:
                z_nonzero += 1
    return atoms, z_nonzero


def read_ids() -> list[dict]:
    with open(SRC, encoding="utf-8-sig", errors="replace", newline="") as f:
        rows = list(csv.DictReader(f))
    if LIMIT:
        rows = rows[:LIMIT]
    return rows


def one(row: dict, variant: str) -> tuple[str, str, str, int, str, str]:
    global net_failures
    pid = str(row["ID"]).strip()
    folder, pattern, gate = VARIANTS[variant]
    path = OUT / variant / pattern.format(id=pid)
    path.parent.mkdir(parents=True, exist_ok=True)
    url = f"{ROOT}/{folder}/{pattern.format(id=pid)}"
    if gate and not (row.get(gate) or "").strip():
        return pid, variant, "no_3DPSA", 0, "", url
    if valid_mol(path):
        atoms, z = mol_stats(path)
        return pid, variant, "cached", path.stat().st_size, f"atoms={atoms};z_nonzero={z}", url
    last_err = ""
    for attempt in range(1, RETRIES + 1):
        if stop_event.is_set():
            return pid, variant, "SKIP circuit_open", 0, "", url
        try:
            time.sleep(0.05)
            r = session().get(url, timeout=60)
            if r.status_code == 200:
                content = r.content
                text = content.decode("utf-8", errors="replace")
                if "M  END" not in text:
                    last_err = "INVALID no M_END"
                else:
                    path.write_bytes(content)
                    atoms, z = mol_stats(path)
                    with fail_lock:
                        net_failures = 0
                    return pid, variant, "ok", len(content), f"atoms={atoms};z_nonzero={z}", url
            elif r.status_code == 404:
                return pid, variant, "404", 0, "", url
            else:
                last_err = f"HTTP {r.status_code}"
        except Exception as exc:  # noqa: BLE001
            last_err = repr(exc)[:160]
        if attempt < RETRIES:
            time.sleep(1.5 * attempt)
    with fail_lock:
        net_failures += 1
        if net_failures >= MAX_NET_FAIL and not stop_event.is_set():
            log(f"CIRCUIT_OPEN after {net_failures} consecutive network failures")
            stop_event.set()
    return pid, variant, f"ERROR {last_err}", 0, "", url


def main() -> None:
    rows = read_ids()
    variants = ONLY or list(VARIANTS.keys())
    OUT.mkdir(parents=True, exist_ok=True)
    log(f"START ids={len(rows)} variants={variants} workers={WORKERS} limit={LIMIT}")
    jobs = [(row, v) for row in rows for v in variants]
    counts: dict[tuple[str, str], int] = {}
    bytes_total = 0
    inv_exists = INV.exists()
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        futs = {ex.submit(one, row, v): (row, v) for row, v in jobs}
        done = 0
        for fut in as_completed(futs):
            pid, variant, status, size, note, url = fut.result()
            done += 1
            key = (variant, status.split()[0])
            counts[key] = counts.get(key, 0) + 1
            if status in ("ok", "cached", "404", "no_3DPSA", "SKIP") or status.startswith("ERROR"):
                with write_lock:
                    with open(INV, "a", encoding="utf-8", newline="") as f:
                        w = csv.writer(f)
                        if not inv_exists:
                            w.writerow(["id", "variant", "status", "bytes", "sha256", "note", "url", "checked_at"])
                            inv_exists = True
                        sha = ""
                        if status in ("ok", "cached"):
                            p = OUT / variant / VARIANTS[variant][1].format(id=pid)
                            if p.exists():
                                sha = hashlib.sha256(p.read_bytes()).hexdigest()
                                bytes_total += size
                        w.writerow([pid, variant, status, size, sha, note, url,
                                    datetime.now(timezone.utc).isoformat(timespec="seconds")])
            if status in ("404", "no_3DPSA") or status.startswith("ERROR"):
                with write_lock:
                    with open(MISSING, "a", encoding="utf-8", newline="") as f:
                        w = csv.writer(f)
                        if f.tell() == 0:
                            w.writerow(["id", "variant", "reason", "url", "checked_at"])
                        w.writerow([pid, variant, status, url,
                                    datetime.now(timezone.utc).isoformat(timespec="seconds")])
            if done % 100 == 0:
                log(f"PROGRESS {done}/{len(jobs)} " + " ".join(f"{v}:{s}={c}" for (v, s), c in sorted(counts.items())))
            if stop_event.is_set():
                for f in futs:
                    f.cancel()
                log(f"STOPPED {done}/{len(jobs)}")
                break
    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source_csv": str(SRC.relative_to(BASE)),
        "source_url_pattern": f"{ROOT}/{{folder}}/{{file}}",
        "ids": len(rows),
        "variants": variants,
        "counts": {f"{v}|{s}": c for (v, s), c in sorted(counts.items())},
        "bytes_downloaded_this_run": bytes_total,
        "circuit_open": stop_event.is_set(),
    }
    with open(SUMMARY, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    log(f"DONE ids={len(rows)} jobs={len(jobs)} " + " ".join(f"{v}:{s}={c}" for (v, s), c in sorted(counts.items())))


if __name__ == "__main__":
    main()
