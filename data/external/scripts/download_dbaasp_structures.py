"""Download DBAASP experimental PDB entries and MD representative PDB models.

Resumable; verifies PDB content; writes SHA-256 inventory.
Env: DBAASP_STRUCT_WORKERS (default 6), DBAASP_STRUCT_LIMIT (smoke),
     DBAASP_STRUCT_KINDS (pdb,md).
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

BASE = Path(__file__).resolve().parents[3] / "data/external/dbaasp"
STRUCT = BASE / "structures"
PDB_IDS = STRUCT / "dbaasp_pdb_ids.txt"
MD_INDEX = STRUCT / "dbaasp_md_index.csv"
INV = STRUCT / "dbaasp_structures_inventory.csv"
MISSING = STRUCT / "dbaasp_structures_missing.csv"
SUMMARY = STRUCT / "dbaasp_structures_download_summary.json"
LOG = STRUCT / "dbaasp_structures_download.log"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0 Safari/537.36"
RCSB = "https://files.rcsb.org/download/{pdb_id}.pdb"
PRESIGN = "https://dbaasp.org/peptides/{entity_id}/mds-models/representative-structure"
WORKERS = int(os.environ.get("DBAASP_STRUCT_WORKERS", "6"))
LIMIT = int(os.environ.get("DBAASP_STRUCT_LIMIT", "0"))
KINDS = [k.strip() for k in os.environ.get("DBAASP_STRUCT_KINDS", "pdb,md").split(",") if k.strip()]
RETRIES = 3
MAX_NET_FAIL = 30

write_lock = threading.Lock()
log_lock = threading.Lock()
fail_lock = threading.Lock()
local = threading.local()
net_failures = 0
stop_event = threading.Event()
inv_ready = INV.exists()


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


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def valid_pdb(path: Path) -> bool:
    if not path.exists() or path.stat().st_size < 500:
        return False
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    return ("ATOM" in text or "HETATM" in text) and "END" in text


def pdb_ids() -> list[str]:
    if not PDB_IDS.exists():
        return []
    ids = []
    for line in PDB_IDS.read_text(encoding="utf-8").split():
        i = line.strip().upper()
        if len(i) == 4 and i not in ids:
            ids.append(i)
    return ids[:LIMIT] if LIMIT else ids


def md_entities() -> list[tuple[str, str]]:
    if not MD_INDEX.exists():
        return []
    seen = set()
    out = []
    with open(MD_INDEX, encoding="utf-8-sig", errors="replace", newline="") as f:
        for row in csv.DictReader(f):
            entity_type = row.get("entity_type", "").strip()
            entity_id = row.get("entity_id", "").strip()
            if not entity_type or not entity_id or entity_id in seen:
                continue
            seen.add(entity_id)
            out.append((entity_type, entity_id))
    return out[:LIMIT] if LIMIT else out


def record(kind: str, ident: str, entity_type: str, path: Path, status: str, size: int, url: str) -> None:
    global inv_ready
    with write_lock:
        with open(INV, "a", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            if not inv_ready:
                w.writerow(["kind", "id", "entity_type", "status", "bytes", "sha256", "path", "url", "checked_at"])
                inv_ready = True
            sha = sha256(path) if status in ("ok", "cached") and path.exists() else ""
            w.writerow([kind, ident, entity_type, status, size, sha,
                        str(path.relative_to(BASE)) if path.exists() else "",
                        url, datetime.now(timezone.utc).isoformat(timespec="seconds")])


def record_missing(kind: str, ident: str, entity_type: str, reason: str, url: str) -> None:
    with write_lock:
        with open(MISSING, "a", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            if f.tell() == 0:
                w.writerow(["kind", "id", "entity_type", "reason", "url", "checked_at"])
            w.writerow([kind, ident, entity_type, reason, url,
                        datetime.now(timezone.utc).isoformat(timespec="seconds")])


def do_pdb(pdb_id: str) -> tuple[str, str, int]:
    path = STRUCT / "pdb" / f"{pdb_id}.pdb"
    path.parent.mkdir(parents=True, exist_ok=True)
    url = RCSB.format(pdb_id=pdb_id)
    if valid_pdb(path):
        record("pdb", pdb_id, "", path, "cached", path.stat().st_size, url)
        return pdb_id, "cached", path.stat().st_size
    last = ""
    for attempt in range(1, RETRIES + 1):
        if stop_event.is_set():
            return pdb_id, "SKIP circuit_open", 0
        try:
            r = session().get(url, timeout=120)
            if r.status_code == 200 and len(r.content) > 500:
                path.write_bytes(r.content)
                if valid_pdb(path):
                    record("pdb", pdb_id, "", path, "ok", len(r.content), url)
                    return pdb_id, "ok", len(r.content)
                path.unlink(missing_ok=True)
                last = "INVALID pdb content"
            elif r.status_code in (404, 410):
                record_missing("pdb", pdb_id, "", f"HTTP {r.status_code}", url)
                record("pdb", pdb_id, "", path, f"HTTP {r.status_code}", 0, url)
                return pdb_id, f"HTTP {r.status_code}", 0
            else:
                last = f"HTTP {r.status_code}"
        except Exception as exc:  # noqa: BLE001
            last = repr(exc)[:180]
        if attempt < RETRIES:
            time.sleep(2.0 * attempt)
    record_missing("pdb", pdb_id, "", last, url)
    record("pdb", pdb_id, "", path, "ERROR", 0, url)
    return pdb_id, f"ERROR {last}", 0


def do_md(entity_type: str, entity_id: str) -> tuple[str, str, str, int]:
    ident = entity_id
    path = STRUCT / "md_representative" / f"{ident}.pdb"
    path.parent.mkdir(parents=True, exist_ok=True)
    endpoint = PRESIGN.format(entity_id=entity_id)
    if valid_pdb(path):
        record("md", ident, entity_type, path, "cached", path.stat().st_size, endpoint)
        return entity_type, entity_id, "cached", path.stat().st_size
    last = ""
    for attempt in range(1, RETRIES + 1):
        if stop_event.is_set():
            return entity_type, entity_id, "SKIP circuit_open", 0
        try:
            r = session().get(endpoint, timeout=90)
            if r.status_code == 200 and r.text.strip().startswith("http"):
                presigned = r.text.strip()
                p = session().get(presigned, timeout=120)
                if p.status_code == 200 and len(p.content) > 500:
                    path.write_bytes(p.content)
                    if valid_pdb(path):
                        record("md", ident, entity_type, path, "ok", len(p.content), endpoint)
                        return entity_type, entity_id, "ok", len(p.content)
                    path.unlink(missing_ok=True)
                    last = "INVALID md pdb content"
                else:
                    last = f"S3 HTTP {p.status_code}"
            elif r.status_code in (400, 403, 404):
                record_missing("md", ident, entity_type, f"presign HTTP {r.status_code}", endpoint)
                record("md", ident, entity_type, path, f"HTTP {r.status_code}", 0, endpoint)
                return entity_type, entity_id, f"HTTP {r.status_code}", 0
            else:
                last = f"presign HTTP {r.status_code}"
        except Exception as exc:  # noqa: BLE001
            last = repr(exc)[:180]
        if attempt < RETRIES:
            time.sleep(2.0 * attempt)
    record_missing("md", ident, entity_type, last, endpoint)
    record("md", ident, entity_type, path, "ERROR", 0, endpoint)
    return entity_type, entity_id, f"ERROR {last}", 0


def main() -> None:
    STRUCT.mkdir(parents=True, exist_ok=True)
    jobs = []
    if "pdb" in KINDS:
        jobs += [("pdb", i) for i in pdb_ids()]
    if "md" in KINDS:
        jobs += [("md", (t, i)) for t, i in md_entities()]
    log(f"START jobs={len(jobs)} kinds={KINDS} workers={WORKERS} limit={LIMIT}")
    ok = cached = missing = err = 0
    bytes_total = 0
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        futs = {}
        for kind, payload in jobs:
            if kind == "pdb":
                futs[ex.submit(do_pdb, payload)] = (kind, payload)
            else:
                futs[ex.submit(do_md, payload[0], payload[1])] = (kind, payload)
        for n, fut in enumerate(as_completed(futs), 1):
            res = fut.result()
            kind0 = futs[fut][0]
            status = res[2] if kind0 == "md" else res[1]
            if status == "ok":
                ok += 1
                bytes_total += res[-1]
            elif status == "cached":
                cached += 1
            elif status.startswith("HTTP"):
                missing += 1
            elif status.startswith("SKIP"):
                pass
            else:
                err += 1
            if n % 100 == 0 or n == len(jobs):
                log(f"PROGRESS {n}/{len(jobs)} ok={ok} cached={cached} missing={missing} err={err}")
            if stop_event.is_set():
                for f in futs:
                    f.cancel()
                log(f"STOPPED {n}/{len(jobs)}")
                break
    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "jobs": len(jobs),
        "kinds": KINDS,
        "ok": ok,
        "cached": cached,
        "missing_or_4xx": missing,
        "errors": err,
        "bytes_downloaded": bytes_total,
        "workers": WORKERS,
        "circuit_open": stop_event.is_set(),
    }
    with open(SUMMARY, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    log(f"DONE ok={ok} cached={cached} missing={missing} err={err} bytes={bytes_total}")


if __name__ == "__main__":
    main()
