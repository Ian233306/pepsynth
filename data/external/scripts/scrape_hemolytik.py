"""Scrape Hemolytik peptide detail pages into raw HTML + JSONL.

Resumable: existing raw pages are parsed, IDs already in JSONL are skipped.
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
from bs4 import BeautifulSoup

BASE = Path(__file__).resolve().parents[3] / "data/external/hemolytik"
DETAILS = BASE / "details"
DETAILS.mkdir(parents=True, exist_ok=True)
OUT = BASE / "hemolytik_details.jsonl"
LOG = BASE / "scrape.log"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0 Safari/537.36"
WORKERS = int(os.environ.get("HEMO_WORKERS", "1"))
DELAY = float(os.environ.get("HEMO_DELAY", "1.5"))
MAX_CONSECUTIVE_FAILURES = int(os.environ.get("HEMO_MAX_FAIL", "8"))

with open(BASE / "allsequences.txt", encoding="utf-8", newline="") as f:
    IDS = []
    seen = set()
    for row in csv.DictReader(f, delimiter="\t"):
        i = (row.get("ID") or "").strip()
        if i and i not in seen:
            seen.add(i)
            IDS.append(i)

LABELS = (
    "Hemolytik ID", "PMID", "YEAR", "SEQUENCE", "LENGTH", "NAME",
    "C-ter Modification", "N-ter Modification", "Linear/Cyclic",
    "Stereochemistry", "Non-Natural", "NATURE", "ACTIVITY", "RBCs SOURCE",
    "SMILES", "DSSP",
)

write_lock = threading.Lock()
log_lock = threading.Lock()
local = threading.local()
fail_lock = threading.Lock()
consecutive_failures = 0
stop_event = threading.Event()


def session() -> requests.Session:
    if not hasattr(local, "s"):
        s = requests.Session()
        s.headers.update({"User-Agent": UA})
        local.s = s
    return local.s


def log(msg: str) -> None:
    line = f"{datetime.now(timezone.utc).isoformat(timespec='seconds')} {msg}"
    with log_lock:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
        print(line, flush=True)


def parse(html: str) -> dict:
    soup = BeautifulSoup(html, "lxml")
    cells = [" ".join(td.get_text(" ", strip=True).split()) for td in soup.find_all("td")]
    cells = [c for c in cells if c]
    found: dict[str, list[str]] = {}
    for j, c in enumerate(cells[:-1]):
        if c in LABELS:
            found.setdefault(c, []).append(cells[j + 1])
    row = {}
    for label in LABELS:
        key = {
            "Hemolytik ID": "id", "PMID": "pmid", "YEAR": "year",
            "SEQUENCE": "sequence", "LENGTH": "length", "NAME": "name",
            "C-ter Modification": "cter_mod", "N-ter Modification": "nter_mod",
            "Linear/Cyclic": "linear_cyclic", "Stereochemistry": "stereochemistry",
            "Non-Natural": "non_natural", "NATURE": "nature", "ACTIVITY": "activity",
            "RBCs SOURCE": "rbc_source", "SMILES": "smiles", "DSSP": "dssp",
        }[label]
        vals = found.get(label, [])
        row[key] = " | ".join(vals)
    return row


def existing_ids() -> set[str]:
    ids = set()
    if OUT.exists():
        with open(OUT, encoding="utf-8") as f:
            for line in f:
                try:
                    ids.add(str(json.loads(line).get("id", "")))
                except Exception:
                    pass
    return ids


def one(i: str) -> tuple[str, str]:
    global consecutive_failures
    raw_path = DETAILS / f"{i}.html"
    if raw_path.exists() and raw_path.stat().st_size > 2000:
        html = raw_path.read_text(encoding="utf-8", errors="replace")
        status = 200
        fetched = "cached"
    else:
        if stop_event.is_set():
            return i, "SKIP site unavailable"
        status = 0
        html = ""
        fetched = ""
        last_err = ""
        for attempt in range(1, 5):
            try:
                time.sleep(DELAY)
                r = session().get(
                    f"https://webs.iiitd.edu.in/raghava/hemolytik/display.php?details={i}",
                    timeout=90,
                )
                status = r.status_code
                if status == 200:
                    html = r.content.decode("utf-8", errors="replace")
                    fetched = datetime.now(timezone.utc).isoformat(timespec="seconds")
                    raw_path.write_text(html, encoding="utf-8")
                    with fail_lock:
                        consecutive_failures = 0
                    break
                last_err = f"HTTP {status}"
            except Exception as exc:  # noqa: BLE001
                last_err = repr(exc)[:200]
            if attempt < 4:
                time.sleep(5 * attempt * attempt)
        else:
            with fail_lock:
                consecutive_failures += 1
                if consecutive_failures >= MAX_CONSECUTIVE_FAILURES:
                    if not stop_event.is_set():
                        log(f"CIRCUIT_OPEN after {consecutive_failures} consecutive failures")
                    stop_event.set()
            return i, f"ERROR {last_err}"
    row = parse(html)
    if not (row.get("sequence") or row.get("activity")):
        if fetched and fetched != "cached":
            raw_path.unlink(missing_ok=True)
        return i, "INVALID empty parse"
    row["id"] = i
    row["http_status"] = status
    row["fetched_at"] = fetched
    row["source_url"] = f"https://webs.iiitd.edu.in/raghava/hemolytik/display.php?details={i}"
    with write_lock:
        with open(OUT, "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return i, "ok"


def main() -> None:
    done = existing_ids()
    todo = [i for i in IDS if i not in done]
    log(f"START total_ids={len(IDS)} existing={len(done)} todo={len(todo)} workers={WORKERS} delay={DELAY}")
    ok = err = skipped = 0
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        futs = {ex.submit(one, i): i for i in todo}
        for n, fut in enumerate(as_completed(futs), 1):
            i, status = fut.result()
            if status == "ok":
                ok += 1
            elif status.startswith("SKIP"):
                skipped += 1
            else:
                err += 1
                log(f"{i} {status}")
            if n % 25 == 0:
                log(f"PROGRESS {n}/{len(todo)} ok={ok} err={err} skipped={skipped}")
            if stop_event.is_set():
                for f in futs:
                    f.cancel()
                log(f"STOPPED at {n}/{len(todo)} pending_futures_cancelled")
                break
    log(f"DONE ok={ok} err={err} skipped={skipped} total_rows={len(existing_ids())} circuit_open={stop_event.is_set()}")


if __name__ == "__main__":
    main()
