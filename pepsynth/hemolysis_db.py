"""DBAASP 溶血/细胞毒性实验记录查询（只读、精确匹配、不改写原始记录）。

数据源：DBAASP 官方导出表 peptides-hemolytic-and-cytotoxic-activities.csv
（本地默认 ``data/external/dbaasp/dbaasp_hemolytic_cytotoxic.csv``）；同目录
``dbaasp_peptides.csv`` 若存在，用于补充条目名、复杂度、N/C 端修饰标注。

环境变量：
    PEPSYNTH_DBAASP_HEMOLYTIC_CSV  覆盖溶血/细胞毒性表路径
    PEPSYNTH_DBAASP_PEPTIDES_CSV   覆盖条目元数据表路径（默认同目录 dbaasp_peptides.csv）

边界：
- 只索引未修饰的标准 20 种 L-氨基酸序列（大写、仅 ACDEFGHIKLMNPQRSTVWY）；
  DBAASP 表中含 D-构型小写字母、括号、数字、X 的序列不进入索引，也不做模糊匹配。
- 有元数据表时，非 Monomer 或序列与溶血表不一致的条目跳过（如 Multimer「K」）。
- 命中后仅原样提供实验条目；不推算 HC50，不把不同细胞/单位/条件的记录
  汇总成「溶血/不溶血」结论。
"""

from __future__ import annotations

import csv
import os
import re
from dataclasses import dataclass
from pathlib import Path

ENV_HEMOLYTIC_CSV = "PEPSYNTH_DBAASP_HEMOLYTIC_CSV"
ENV_PEPTIDES_CSV = "PEPSYNTH_DBAASP_PEPTIDES_CSV"

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_HEMOLYTIC_CSV = ROOT / "data" / "external" / "dbaasp" / "dbaasp_hemolytic_cytotoxic.csv"
PEPTIDES_FILENAME = "dbaasp_peptides.csv"

CANONICAL = re.compile(r"^[ACDEFGHIKLMNPQRSTVWY]+$")

_CACHE: dict[tuple, "HemolysisTable"] = {}


def is_canonical(sequence: str) -> bool:
    return bool(CANONICAL.fullmatch((sequence or "").strip()))


@dataclass(frozen=True)
class HemolysisRecord:
    peptide_id: str
    sequence: str
    cell: str
    measure: str
    concentration: str
    unit: str
    note: str
    reference: str
    has_meta: bool = False
    name: str = ""
    n_term: str = ""
    c_term: str = ""

    @property
    def is_erythrocyte(self) -> bool:
        return "erythrocyte" in self.cell.lower()


@dataclass
class HemolysisTable:
    path: Path
    peptides_path: Path | None
    by_sequence: dict[str, list[HemolysisRecord]]
    row_count: int
    skipped_noncanonical: int
    skipped_nonmonomer: int

    def lookup(self, sequence: str) -> list[HemolysisRecord]:
        seq = (sequence or "").strip()
        if not CANONICAL.fullmatch(seq):
            return []
        return list(self.by_sequence.get(seq, ()))

    @property
    def label(self) -> str:
        try:
            return self.path.resolve().relative_to(ROOT).as_posix()
        except ValueError:
            return str(self.path)


def resolve_paths() -> tuple[Path, Path | None]:
    hem_env = os.environ.get(ENV_HEMOLYTIC_CSV, "").strip()
    hem = Path(hem_env) if hem_env else DEFAULT_HEMOLYTIC_CSV
    pep_env = os.environ.get(ENV_PEPTIDES_CSV, "").strip()
    if pep_env:
        pep: Path | None = Path(pep_env)
    else:
        sibling = hem.with_name(PEPTIDES_FILENAME)
        pep = sibling if sibling.is_file() else None
    if pep is not None and not pep.is_file():
        pep = None
    return hem, pep


def _file_sig(path: Path | None) -> tuple | None:
    if path is None:
        return None
    try:
        st = path.stat()
    except OSError:
        return (str(path), None, None)
    return (str(path.resolve()), st.st_mtime_ns, st.st_size)


def _load_meta(path: Path | None) -> dict[str, dict[str, str]]:
    meta: dict[str, dict[str, str]] = {}
    if path is None or not path.is_file():
        return meta
    with open(path, encoding="utf-8-sig", newline="", errors="replace") as f:
        for row in csv.DictReader(f):
            pid = (row.get("ID") or "").strip()
            if pid:
                meta[pid] = row
    return meta


def load_table(path: Path | None = None, peptides_path: Path | None = None) -> HemolysisTable:
    if path is None:
        path, default_pep = resolve_paths()
        if peptides_path is None:
            peptides_path = default_pep
    elif peptides_path is None:
        sibling = Path(path).with_name(PEPTIDES_FILENAME)
        peptides_path = sibling if sibling.is_file() else None

    hem = Path(path)
    if not hem.is_file():
        raise FileNotFoundError(str(hem))

    key = (_file_sig(hem), _file_sig(peptides_path))
    cached = _CACHE.get(key)
    if cached is not None:
        return cached

    meta = _load_meta(peptides_path)
    by_sequence: dict[str, list[HemolysisRecord]] = {}
    row_count = 0
    skipped_noncanonical = 0
    skipped_nonmonomer = 0
    with open(hem, encoding="utf-8-sig", newline="", errors="replace") as f:
        for row in csv.DictReader(f):
            row_count += 1
            seq = (row.get("Peptide Sequence") or "").strip()
            if not CANONICAL.fullmatch(seq):
                skipped_noncanonical += 1
                continue
            pid = (row.get("Peptide ID") or "").strip()
            m = meta.get(pid)
            name = n_term = c_term = ""
            has_meta = m is not None
            if m is not None:
                complexity = (m.get("COMPLEXITY") or "").strip()
                pseq = (m.get("SEQUENCE") or "").strip()
                if (complexity and complexity != "Monomer") or (pseq and pseq != seq):
                    skipped_nonmonomer += 1
                    continue
                name = (m.get("NAME") or "").strip()
                n_term = (m.get("N TERMINUS") or "").strip()
                c_term = (m.get("C TERMINUS") or "").strip()
            rec = HemolysisRecord(
                peptide_id=pid,
                sequence=seq,
                cell=(row.get("Target Cell") or "").strip(),
                measure=(row.get("Activity Measure for Lysis") or "").strip(),
                concentration=(row.get("Peptide Concentration") or "").strip(),
                unit=(row.get("Unit") or "").strip(),
                note=(row.get("Note") or "").strip(),
                reference=(row.get("Reference") or "").strip(),
                has_meta=has_meta,
                name=name,
                n_term=n_term,
                c_term=c_term,
            )
            by_sequence.setdefault(seq, []).append(rec)

    table = HemolysisTable(
        path=hem,
        peptides_path=peptides_path if meta else None,
        by_sequence=by_sequence,
        row_count=row_count,
        skipped_noncanonical=skipped_noncanonical,
        skipped_nonmonomer=skipped_nonmonomer,
    )
    if len(_CACHE) >= 4:
        _CACHE.clear()
    _CACHE[key] = table
    return table
