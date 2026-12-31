"""Fetch DBAASP peptide details into a resumable extracted JSONL.

Extracts SMILES, PDB references, and MD representative-structure metadata.
Env: DBAASP_WORKERS (default 6), DBAASP_LIMIT (smoke), DBAASP_IDS_FILE.
"""
from __future__ import annotations

import csv
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import requests

BASE = Path(__file__).resolve().parents[3] / "data/external/dbaasp"
PEPS = BASE / "dbaasp_peptides.csv"
OUT = BASE / "dbaasp_details.jsonl"
MISSING = BASE / "dbaasp_details_missing.csv"
LOG = BASE / "dbaasp_details_scrape.log"
SUMMARY = BASE / "dbaasp_details_summary.json"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0 Safari/537.36"
API = "https://dbaasp.org/peptides"
WORKERS = int(os.environ.get("DBAASP_WORKERS", "6"))
LIMIT = int(os.environ.get("DBAASP_LIMIT", "0"))
RETRIES = 3
MAX_NET_FAIL = 30

write_lock = threading.Lock()
log_lock = threading.Lock()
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
        s.headers.update({"User-Agent": UA, "Accept": "application/json"})
        local.s = s
    return local.s


def source_ids() -> list[str]:
    path = Path(os.environ.get("DBAASP_IDS_FILE", str(PEPS)))
    ids: list[str] = []
    seen: set[str] = set()
    with open(path, encoding="utf-8-sig", errors="replace", newline="") as f:
        if path.suffix.lower() == ".csv":
            for row in csv.DictReader(f):
                i = str(row.get("ID") or row.get("id") or "").strip()
                if i and i not in seen:
                    seen.add(i)
                    ids.append(i)
        else:
            for line in f:
                i = line.strip()
                if i and i not in seen:
                    seen.add(i)
                    ids.append(i)
    if LIMIT:
        ids = ids[:LIMIT]
    return ids


def done_ids() -> set[str]:
    done: set[str] = set()
    if not OUT.exists():
        return done
    with open(OUT, encoding="utf-8") as f:
        for line in f:
            try:
                obj = json.loads(line)
                done.add(str(obj.get("id") or obj.get("dbaaspId") or ""))
            except Exception:
                pass
    return done


def extract(d: dict) -> dict:
    def smi_list(items):
        out = []
        for s in items or []:
            if not isinstance(s, dict):
                continue
            out.append({
                "smiles": s.get("smiles"),
                "id": s.get("id"),
                "pubChemCid": s.get("pubChemCid"),
                "description": s.get("description"),
                "smilesImageUrl": s.get("smilesImageUrl"),
                "manuallyEdited": s.get("manuallyEdited"),
            })
        return out

    def model(m):
        if not isinstance(m, dict):
            return None
        return {
            "protocolId": m.get("protocolId"),
            "protocolDescription": m.get("protocolDescription"),
            "representativeStructure": m.get("representativeStructure"),
            "secondaryStructure": m.get("secondaryStructure"),
            "selfConsistency": m.get("selfConsistency"),
            "trajectoryDCD": m.get("trajectoryDCD"),
            "trajectoryPSF": m.get("trajectoryPSF"),
        }

    monomers = []
    for m in d.get("monomers") or []:
        if not isinstance(m, dict):
            continue
        monomers.append({
            "id": m.get("id"),
            "dbaaspId": m.get("dbaaspId"),
            "sequence": m.get("sequence"),
            "name": m.get("name") or m.get("majorName"),
            "sequenceLength": m.get("sequenceLength"),
            "complexity": (m.get("complexity") or {}).get("name") if isinstance(m.get("complexity"), dict) else m.get("complexity"),
            "pdbs": m.get("pdbs") or [],
            "structureModel": model(m.get("structureModel")),
            "smiles": smi_list(m.get("smiles")),
        })

    return {
        "id": d.get("id"),
        "dbaaspId": d.get("dbaaspId"),
        "name": d.get("name") or d.get("majorName"),
        "sequence": d.get("sequence"),
        "sequenceLength": d.get("sequenceLength"),
        "complexity": (d.get("complexity") or {}).get("name") if isinstance(d.get("complexity"), dict) else d.get("complexity"),
        "synthesisType": d.get("synthesisType"),
        "smiles": smi_list(d.get("smiles")),
        "pdbs": d.get("pdbs") or [],
        "structureModel": model(d.get("structureModel")),
        "monomers": monomers,
        "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "http_status": 200,
        "source_url": f"{API}/{d.get('id')}",
    }


def one(pid: str) -> tuple[str, str, int]:
    global net_failures
    last_err = ""
    for attempt in range(1, RETRIES + 1):
        if stop_event.is_set():
            return pid, "SKIP circuit_open", 0
        try:
            r = session().get(f"{API}/{pid}", timeout=120)
            if r.status_code == 200:
                d = r.json()
                row = extract(d)
                row["id"] = d.get("id") or pid
                with write_lock:
                    with open(OUT, "a", encoding="utf-8") as f:
                        f.write(json.dumps(row, ensure_ascii=False) + "\n")
                with fail_lock:
                    net_failures = 0
                return pid, "ok", len(r.content)
            if r.status_code in (400, 404):
                with write_lock:
                    with open(MISSING, "a", encoding="utf-8", newline="") as f:
                        w = csv.writer(f)
                        if f.tell() == 0:
                            w.writerow(["id", "http_status", "checked_at"])
                        w.writerow([pid, r.status_code, datetime.now(timezone.utc).isoformat(timespec="seconds")])
                return pid, f"HTTP {r.status_code}", 0
            last_err = f"HTTP {r.status_code}"
        except Exception as exc:  # noqa: BLE001
            last_err = repr(exc)[:180]
        if attempt < RETRIES:
            time.sleep(2.0 * attempt)
    with fail_lock:
        net_failures += 1
        if net_failures >= MAX_NET_FAIL and not stop_event.is_set():
            log(f"CIRCUIT_OPEN after {net_failures} consecutive network failures")
            stop_event.set()
    return pid, f"ERROR {last_err}", 0


def main() -> None:
    ids = source_ids()
    done = done_ids()
    todo = [i for i in ids if i not in done]
    log(f"START source={len(ids)} done={len(done)} todo={len(todo)} workers={WORKERS} limit={LIMIT}")
    ok = bad = err = 0
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        futs = {ex.submit(one, i): i for i in todo}
        for n, fut in enumerate(as_completed(futs), 1):
            pid, status, size = fut.result()
            if status == "ok":
                ok += 1
            elif status.startswith("HTTP 4"):
                bad += 1
            elif status.startswith("SKIP"):
                pass
            else:
                err += 1
                log(f"{pid} {status}")
            if n % 100 == 0 or n == len(todo):
                rate = n / max(time.time() - t0, 1e-6)
                eta_min = (len(todo) - n) / rate / 60 if rate > 0 else 0
                log(f"PROGRESS {n}/{len(todo)} ok={ok} missing={bad} err={err} rate={rate:.2f}/s eta_min={eta_min:.0f}")
            if stop_event.is_set():
                for f in futs:
                    f.cancel()
                log(f"STOPPED {n}/{len(todo)}")
                break
    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source_ids": len(ids),
        "already_done": len(done),
        "attempted": len(todo),
        "ok": ok,
        "missing_http_4xx": bad,
        "errors": err,
        "rows_total": len(done_ids()),
        "workers": WORKERS,
        "circuit_open": stop_event.is_set(),
        "output": OUT.name,
    }
    with open(SUMMARY, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    log(f"DONE ok={ok} missing={bad} err={err} rows_total={summary['rows_total']}")


if __name__ == "__main__":
    main()
