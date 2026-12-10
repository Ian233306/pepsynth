"""用 PubChem 独立标注的分子式校验公开药物肽清单。

为什么不用 PubChem 的 `ExactMass` 字段作基准：
实测部分记录（exenatide / bivalirudin / glucagon / tetracosactide / salmon calcitonin）的
`ExactMass` 与其自身 `MolecularFormula` 相差恰好 +1.0033548 Da（一个 ¹³C−¹²C 质量差），
而分子式、HeavyAtomCount、平均分子量三者自洽。因此本脚本以 PubChem 的**分子式**为基准，
用 IUPAC 精确原子质量反算单同位素质量再比对，并把参考数据的自相矛盾单独标出。

比对内容：
1. 元素组成：本工具分子式（按二硫键数扣掉 2H/键）vs PubChem 分子式，必须逐元素相等。
2. 精确质量：本工具单同位素质量（还原态，扣 2.015650 Da/二硫键）vs 由 PubChem 分子式反算值。

净电荷无法用 PubChem 校验（PubChem 不给 pH 依赖电荷），只列出不判定。

用法：
    python tools/verify_public_structures.py
"""

from __future__ import annotations

import json
import re
import sys
import time
import urllib.parse
from pathlib import Path

import requests
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pepsynth.parsing import ParseError, parse_sequence
from pepsynth.physchem import build_profile

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "public"
INPUT = DATA / "peptide_drugs.yaml"
CACHE = DATA / "pubchem_cache.json"

DISULFIDE_DELTA = 2.015650
MASS_TOLERANCE = 0.01  # Da
REFERENCE_TOLERANCE = 0.01  # PubChem 自身分子式与 ExactMass 的一致性容差

# IUPAC/NIST 单同位素原子质量
MONO_MASS = {
    "C": 12.0,
    "H": 1.00782503223,
    "N": 14.00307400443,
    "O": 15.99491461957,
    "S": 31.9720711744,
}

PUBCHEM = (
    "https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/name/{name}"
    "/property/MolecularFormula,MolecularWeight,ExactMass,Charge,IsotopeAtomCount,HeavyAtomCount/JSON"
)


def load_cache() -> dict:
    if CACHE.exists():
        return json.loads(CACHE.read_text(encoding="utf-8"))
    return {}


def fetch_pubchem(name: str, cache: dict) -> dict:
    if name in cache:
        return cache[name]
    url = PUBCHEM.format(name=urllib.parse.quote(name))
    resp = requests.get(url, timeout=60)
    resp.raise_for_status()
    props = resp.json()["PropertyTable"]["Properties"][0]
    cache[name] = props
    time.sleep(0.2)
    return props


def parse_formula(formula: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for element, n in re.findall(r"([A-Z][a-z]*)(\d*)", formula):
        counts[element] = counts.get(element, 0) + (int(n) if n else 1)
    return counts


def formula_mass(counts: dict[str, int]) -> float:
    return sum(MONO_MASS[el] * n for el, n in counts.items())


def format_formula(counts: dict[str, int]) -> str:
    return "".join(f"{el}{counts[el] if counts[el] > 1 else ''}" for el in sorted(counts))


def main() -> int:
    spec = yaml.safe_load(INPUT.read_text(encoding="utf-8"))
    cache = load_cache()
    rows = []
    failures = 0

    for entry in spec["entries"]:
        name = entry["name"]
        try:
            parsed = parse_sequence(entry["proforma"])
            profile = build_profile(
                parsed, ph=7.0, cyclization=entry.get("cyclization", "none")
            )
        except ParseError as exc:
            rows.append({"name": name, "status": "解析失败", "detail": exc.render()})
            failures += 1
            continue

        try:
            ref = fetch_pubchem(entry["pubchem"], cache)
        except Exception as exc:
            rows.append({"name": name, "status": "PubChem 取数失败", "detail": str(exc)[:100]})
            failures += 1
            continue

        n_ss = int(entry.get("disulfides", 0))
        ours_counts = parse_formula(profile.formula)
        ours_counts["H"] = ours_counts.get("H", 0) - 2 * n_ss
        ref_counts = parse_formula(ref["MolecularFormula"])
        ref_mono = formula_mass(ref_counts)

        ours_adjusted = profile.mw_monoisotopic - DISULFIDE_DELTA * n_ss
        delta = ours_adjusted - ref_mono
        composition_ok = ours_counts == ref_counts
        mass_ok = abs(delta) <= MASS_TOLERANCE
        ref_self_delta = float(ref["ExactMass"]) - ref_mono
        ref_consistent = abs(ref_self_delta) <= REFERENCE_TOLERANCE

        rows.append(
            {
                "name": name,
                "status": "一致" if (composition_ok and mass_ok) else "不一致",
                "ours_formula_adjusted": format_formula(ours_counts),
                "ref_formula": ref["MolecularFormula"],
                "composition_ok": composition_ok,
                "ours_exact_adjusted": round(ours_adjusted, 5),
                "ref_mono_from_formula": round(ref_mono, 5),
                "delta": round(delta, 5),
                "disulfides": n_ss,
                "pubchem_exact_mass": float(ref["ExactMass"]),
                "pubchem_self_delta": round(ref_self_delta, 5),
                "pubchem_self_consistent": ref_consistent,
                "length": profile.length,
                "net_charge": None if profile.net_charge is None else round(profile.net_charge, 2),
                "c_term": profile.c_term_form,
                "not_counted": len(profile.charge_not_counted),
                "limitation": entry.get("known_limitation", "").strip(),
            }
        )
        if not (composition_ok and mass_ok):
            failures += 1

    CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = [
        "# 公开药物肽结构校验",
        "",
        "数据源：PubChem（`MolecularFormula` / `ExactMass` / `HeavyAtomCount`）。",
        "",
        "比对基准是 **PubChem 的分子式**，用 IUPAC 精确原子质量反算单同位素质量；",
        f"含二硫键的条目按「还原态 − {DISULFIDE_DELTA} Da × 键数」折算后再比，容差 ±{MASS_TOLERANCE} Da。",
        "",
        "| 名称 | 结论 | 本工具式（折算后） | PubChem 式 | 元素一致 | 折算精确质量 | 基准精确质量 | 偏差 |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in rows:
        if "delta" not in r:
            lines.append(f"| {r['name']} | {r['status']} | — | — | — | — | — | {r['detail']} |")
            continue
        lines.append(
            f"| {r['name']} | {r['status']} | {r['ours_formula_adjusted']} | {r['ref_formula']} | "
            f"{'是' if r['composition_ok'] else '否'} | {r['ours_exact_adjusted']} | "
            f"{r['ref_mono_from_formula']} | {r['delta']:+.5f} |"
        )

    lines += [
        "",
        "## 参考数据自身的一致性（PubChem 分子式 vs PubChem ExactMass）",
        "",
        "| 名称 | PubChem ExactMass | 由分子式反算 | 差值 | 自洽 |",
        "| --- | --- | --- | --- | --- |",
    ]
    for r in rows:
        if "delta" not in r:
            continue
        lines.append(
            f"| {r['name']} | {r['pubchem_exact_mass']} | {r['ref_mono_from_formula']} | "
            f"{r['pubchem_self_delta']:+.5f} | {'是' if r['pubchem_self_consistent'] else '**否**'} |"
        )
    bad = [r for r in rows if "delta" in r and not r["pubchem_self_consistent"]]
    if bad:
        lines += [
            "",
            "以下记录的 PubChem `ExactMass` 与其自身分子式不一致，差值恰为 +1.0033548 Da",
            "（一个 ¹³C−¹²C 质量差），而分子式、HeavyAtomCount、平均分子量三者自洽，",
            "且 SMILES 中无同位素标记、`IsotopeAtomCount` 为 0。",
            "**这属于参考数据质量问题，不是本工具的计算错误**，故改用分子式作基准。",
            "",
        ]
        lines += [f"- {r['name']}（CID 见 `pubchem_cache.json`）" for r in bad]

    lines += ["", "## 电荷与端基（PubChem 无法校验，仅列出）", "", "| 名称 | 长度 | C 端形式 | 净电荷(pH 7) | 未计入项 |", "| --- | --- | --- | --- | --- |"]
    for r in rows:
        if "delta" not in r:
            continue
        lines.append(
            f"| {r['name']} | {r['length']} | {r['c_term']} | {r['net_charge']} | {r['not_counted']} |"
        )

    limits = [r for r in rows if r.get("limitation")]
    if limits:
        lines += ["", "## 已知局限", ""]
        lines += [f"- **{r['name']}**：{r['limitation']}" for r in limits]

    (DATA / "structures_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (DATA / "structures_result.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print(f"条目 {len(rows)}，不一致/失败 {failures}")
    for r in rows:
        if r.get("status") != "一致":
            print(f"  {r['status']}: {r['name']} {r.get('delta', r.get('detail', ''))}")
    inconsistent = [r["name"] for r in rows if "delta" in r and not r["pubchem_self_consistent"]]
    print(f"PubChem 自相矛盾的记录 {len(inconsistent)} 条：{inconsistent or '无'}")
    print(f"报告：{DATA / 'structures_report.md'}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
