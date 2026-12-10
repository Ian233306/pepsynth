"""下载公开多肽序列集（UniProt reviewed，长度 2–60）用于回测。

用法：
    python tools/fetch_uniprot_peptides.py                 # 全量 ~1.8 万条
    python tools/fetch_uniprot_peptides.py --limit 2000    # 只取前 2000 条

数据来源：UniProt REST API。`Mass` 字段是 UniProt 独立标注的平均分子量（整数），
回测时用作与本工具自算值交叉校验的外部参照。
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
OUT_PATH = ROOT / "data" / "public" / "uniprot_peptides.tsv"

API = "https://rest.uniprot.org/uniprotkb/search"
QUERY = "reviewed:true AND length:[2 TO 60]"
FIELDS = ["accession", "id", "protein_name", "organism_name", "length", "mass", "sequence"]
PAGE_SIZE = 500

# UniProt TSV 的表头是展示名而非字段 id，下载后统一改回规范键名。
HEADER_MAP = {
    "Entry": "accession",
    "Entry Name": "id",
    "Protein names": "protein_name",
    "Organism": "organism_name",
    "Length": "length",
    "Mass": "mass",
    "Sequence": "sequence",
}


def fetch(limit: int | None) -> tuple[list[dict[str, str]], str]:
    params = {
        "query": QUERY,
        "format": "tsv",
        "fields": ",".join(FIELDS),
        "size": PAGE_SIZE,
    }
    rows: list[dict[str, str]] = []
    release = ""
    url = API
    headers = {"Accept": "text/plain"}
    while url:
        resp = requests.get(url, params=params if url == API else None, headers=headers, timeout=120)
        resp.raise_for_status()
        release = resp.headers.get("X-UniProt-Release", release)
        reader = csv.DictReader(resp.iter_lines(decode_unicode=True), delimiter="\t")
        for raw in reader:
            row = {HEADER_MAP[k]: v for k, v in raw.items() if k in HEADER_MAP}
            if row.get("sequence"):
                rows.append(row)
        if limit is not None and len(rows) >= limit:
            return rows[:limit], release
        link = resp.headers.get("Link", "")
        # Link 头里的 URL 含逗号（fields=accession,id,...），不能按逗号切分。
        match = re.search(r'<([^>]+)>\s*;\s*rel="next"', link)
        url = match.group(1) if match else ""
        if url:
            time.sleep(0.1)
    return rows, release


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--limit", type=int, default=None, help="最多下载多少条")
    args = ap.parse_args()

    rows, release = fetch(args.limit)
    if not rows:
        print("未取到数据", file=sys.stderr)
        return 1

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUT_PATH.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDS, delimiter="\t")
        writer.writeheader()
        writer.writerows(rows)

    print(f"UniProt release: {release}")
    print(f"条目数: {len(rows)}")
    print(f"写入: {OUT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
