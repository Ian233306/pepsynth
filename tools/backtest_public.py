"""公开数据回测。

用 UniProt reviewed 的真实短肽序列（长度 2–60）跑完整分析流程，产出三类结论：

1. **鲁棒性**：解析失败率、流程崩溃率、失败原因分布。
2. **数值交叉校验**：本工具自算的平均分子量 vs UniProt 独立标注的整数质量。
3. **覆盖与盲区**：24 条风险规则在真实序列上的触发频率，找出从未触发的规则；
   策略、维度、机理、待验证项的分布。

用法：
    python tools/backtest_public.py
    python tools/backtest_public.py --limit 500
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import statistics
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pepsynth import __version__
from pepsynth.models import AnalysisContext, Level
from pepsynth.parsing import ParseError
from pepsynth.pipeline import analyze
from pepsynth.rules.loader import mechanisms, risk_rules, rules_version, strategy_templates

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "public"
INPUT = DATA / "uniprot_peptides.tsv"

# UniProt 的 Mass 字段是四舍五入到整数的平均分子量，允许 ±1 Da 的偏差。
MW_TOLERANCE = 1.0

# 这些规则依赖非天然残基或工艺上下文，天然序列回测里不触发属于预期。
CONTEXT_RULES = {
    "RSK-NNA-01",
    "RSK-NNA-02",
    "RSK-NNA-03",
    "RSK-NNA-04",
    "RSK-CTX-01",
    "RSK-CTX-02",
}

LENGTH_BUCKETS = [(2, 10), (11, 20), (21, 30), (31, 40), (41, 60)]

ROW_FIELDS = [
    "accession",
    "sequence",
    "uniprot_mass",
    "status",
    "error",
    "length",
    "mw_average",
    "mw_monoisotopic",
    "formula",
    "net_charge",
    "gravy",
    "pI",
    "risks",
    "strategies",
    "to_verify",
]


def load_rows(path: Path, limit: int | None) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh, delimiter="\t"))
    return rows[:limit] if limit else rows


def bucket_of(length: int) -> str:
    for lo, hi in LENGTH_BUCKETS:
        if lo <= length <= hi:
            return f"{lo}–{hi}"
    return "其他"


_POSITION_PREFIX_RE = re.compile(r"^位置\s*\d+\s*的\s*")


def normalize_error(message: str) -> str:
    """把错误信息归一成可统计的类别（去掉位置号）。"""
    text = _POSITION_PREFIX_RE.sub("", message.splitlines()[0]).strip()
    if "X 残基未提供结构" in text or "未提供结构的 X 残基" in text:
        return "X 残基未提供结构（工具按设计拒绝猜测）"
    if "歧义残基" in text:
        return "歧义残基 B/Z/J（工具按设计拒绝猜测）"
    if "修饰无法识别" in text:
        return "修饰无法识别"
    if "质量无法计算" in text:
        return "质量无法计算"
    if "amino acids must be uppercase" in text:
        return "含非标准残基字母"
    return text[:80]


def run(rows: list[dict[str, str]]) -> tuple[dict, list[dict]]:
    ctx = AnalysisContext()
    detail: list[dict] = []
    parse_errors: Counter[str] = Counter()
    crashes: Counter[str] = Counter()
    rule_hits: Counter[str] = Counter()
    strategy_hits: Counter[str] = Counter()
    mech_hits: Counter[str] = Counter()
    mech_unrecorded: Counter[str] = Counter()
    dim_levels: dict[str, Counter[str]] = defaultdict(Counter)
    length_buckets: Counter[str] = Counter()
    cterm_forms: Counter[str] = Counter()
    nterm_forms: Counter[str] = Counter()
    charge_not_counted = 0
    mw_deltas: list[tuple[float, str, str]] = []
    to_verify_counts: list[int] = []
    n_ok = 0

    started = time.perf_counter()
    for row in rows:
        seq = row["sequence"].strip()
        if not seq:
            continue
        record: dict = {
            "accession": row.get("accession", ""),
            "sequence": seq,
            "uniprot_mass": row.get("mass", ""),
            "status": "",
            "error": "",
        }
        try:
            report = analyze(seq, ctx=ctx)
        except ParseError as exc:
            parse_errors[normalize_error(exc.message)] += 1
            record.update(status="parse_error", error=normalize_error(exc.message))
            detail.append(record)
            continue
        except Exception as exc:  # 回测要的是「哪里会炸」，不是「不该炸」
            crashes[f"{type(exc).__name__}: {str(exc)[:80]}"] += 1
            record.update(status="crash", error=f"{type(exc).__name__}: {str(exc)[:80]}")
            detail.append(record)
            continue

        n_ok += 1
        p = report.profile
        record.update(
            status="ok",
            length=p.length,
            mw_average=round(p.mw_average, 4) if p.mw_average is not None else "",
            mw_monoisotopic=round(p.mw_monoisotopic, 4) if p.mw_monoisotopic is not None else "",
            formula=p.formula or "",
            net_charge=round(p.net_charge, 3) if p.net_charge is not None else "",
            gravy=round(p.gravy, 3) if p.gravy is not None else "",
            pI=round(p.pI, 2) if p.pI is not None else "",
            risks=";".join(f"{r.id}({r.level.value})" for r in report.risks),
            strategies=";".join(s.id for s in report.strategies),
            to_verify=report.to_verify_count(),
        )
        detail.append(record)

        length_buckets[bucket_of(p.length)] += 1
        cterm_forms[p.c_term_form] += 1
        nterm_forms[p.n_term_form] += 1
        if p.charge_not_counted:
            charge_not_counted += 1
        to_verify_counts.append(report.to_verify_count())
        for r in report.risks:
            rule_hits[r.id] += 1
        for s in report.strategies:
            strategy_hits[s.id] += 1
        for m in report.mechanisms:
            if m.status == "已收录":
                mech_hits[m.key] += 1
            else:
                mech_unrecorded[m.key] += 1
        for d in report.dimensions:
            dim_levels[d.key][d.level.value] += 1

        ref = row.get("mass", "").strip()
        if ref and p.mw_average is not None:
            try:
                delta = p.mw_average - float(ref)
            except ValueError:
                continue
            mw_deltas.append((delta, row.get("accession", ""), seq))

    elapsed = time.perf_counter() - started

    all_rule_ids = [r["id"] for r in risk_rules()]
    never_triggered = [rid for rid in all_rule_ids if rule_hits[rid] == 0]
    all_strategy_ids = [t["id"] for t in strategy_templates()]

    abs_deltas = [abs(d) for d, _, _ in mw_deltas]
    out_of_tolerance = sorted(
        ((d, acc, seq) for d, acc, seq in mw_deltas if abs(d) > MW_TOLERANCE),
        key=lambda x: -abs(x[0]),
    )

    summary = {
        "tool_version": __version__,
        "rules_version": rules_version(),
        "input_rows": len(rows),
        "unique_sequences": len({r["sequence"] for r in rows}),
        "analyzed_ok": n_ok,
        "parse_error_total": sum(parse_errors.values()),
        "crash_total": sum(crashes.values()),
        "parse_errors": dict(parse_errors),
        "crashes": dict(crashes),
        "elapsed_seconds": round(elapsed, 1),
        "ms_per_sequence": round(elapsed / max(len(rows), 1) * 1000, 2),
        "mw_cross_check": {
            "compared": len(mw_deltas),
            "tolerance_da": MW_TOLERANCE,
            "max_abs_delta": round(max(abs_deltas), 4) if abs_deltas else None,
            "mean_abs_delta": round(statistics.fmean(abs_deltas), 4) if abs_deltas else None,
            "out_of_tolerance": len(out_of_tolerance),
            "worst": [
                {"delta": round(d, 3), "accession": acc, "sequence": seq}
                for d, acc, seq in out_of_tolerance[:20]
            ],
        },
        "length_buckets": dict(sorted(length_buckets.items())),
        "n_term_forms": dict(nterm_forms),
        "c_term_forms": dict(cterm_forms),
        "charge_not_counted_sequences": charge_not_counted,
        "rule_hits": {rid: rule_hits[rid] for rid in all_rule_ids},
        "rules_never_triggered": never_triggered,
        "rules_never_triggered_excluding_context": [
            rid for rid in never_triggered if rid not in CONTEXT_RULES
        ],
        "strategy_hits": {sid: strategy_hits[sid] for sid in all_strategy_ids},
        "mechanism_hits": dict(mech_hits),
        "mechanisms_unrecorded": dict(mech_unrecorded),
        "mechanisms_never_referenced": [k for k in mechanisms() if mech_hits[k] == 0],
        "dimension_levels": {k: dict(v) for k, v in dim_levels.items()},
        "to_verify": {
            "min": min(to_verify_counts) if to_verify_counts else None,
            "median": statistics.median(to_verify_counts) if to_verify_counts else None,
            "max": max(to_verify_counts) if to_verify_counts else None,
        },
    }
    return summary, detail


def render_markdown(s: dict) -> str:
    mw = s["mw_cross_check"]
    lines = [
        "# 公开数据回测报告",
        "",
        f"- 工具版本：`{s['tool_version']}`",
        f"- 规则库版本：`{s['rules_version']}`",
        f"- 数据源：UniProt reviewed，长度 2–60（`tools/fetch_uniprot_peptides.py`）",
        f"- 输入行数：{s['input_rows']}（去重后 {s['unique_sequences']} 条序列）",
        f"- 耗时：{s['elapsed_seconds']} s（{s['ms_per_sequence']} ms/条）",
        "",
        "## 1. 鲁棒性",
        "",
        f"- 分析成功：{s['analyzed_ok']}",
        f"- 解析失败：{s['parse_error_total']}",
        f"- 流程崩溃：{s['crash_total']}",
        "",
    ]
    if s["parse_errors"]:
        lines += ["解析失败原因：", ""]
        lines += [f"- {k}：{v}" for k, v in sorted(s["parse_errors"].items(), key=lambda x: -x[1])]
        lines.append("")
    if s["crashes"]:
        lines += ["**崩溃（必须修）**：", ""]
        lines += [f"- {k}：{v}" for k, v in sorted(s["crashes"].items(), key=lambda x: -x[1])]
        lines.append("")

    lines += [
        "## 2. 分子量交叉校验（本工具 vs UniProt 标注）",
        "",
        f"- 比对条数：{mw['compared']}",
        f"- 容差：±{mw['tolerance_da']} Da（UniProt 质量为四舍五入整数）",
        f"- 最大偏差：{mw['max_abs_delta']} Da",
        f"- 平均偏差：{mw['mean_abs_delta']} Da",
        f"- 超容差条数：{mw['out_of_tolerance']}",
        "",
    ]
    if mw["worst"]:
        lines += ["| 偏差 (Da) | Accession | 序列 |", "| --- | --- | --- |"]
        lines += [f"| {w['delta']} | {w['accession']} | `{w['sequence']}` |" for w in mw["worst"]]
        lines.append("")

    lines += ["## 3. 序列分布", "", "| 长度区间 | 条数 |", "| --- | --- |"]
    lines += [f"| {k} | {v} |" for k, v in s["length_buckets"].items()]
    lines += [
        "",
        f"- N 端形式：{s['n_term_forms']}",
        f"- C 端形式：{s['c_term_forms']}",
        f"- 有「净电荷未计入项」的序列：{s['charge_not_counted_sequences']}",
        f"- 每条序列待验证项数：最小 {s['to_verify']['min']} / 中位 {s['to_verify']['median']} / 最大 {s['to_verify']['max']}",
        "",
        "## 4. 风险规则触发频率",
        "",
        "| 规则 | 触发数 | 占比 |",
        "| --- | --- | --- |",
    ]
    total = max(s["analyzed_ok"], 1)
    lines += [
        f"| {rid} | {n} | {n / total * 100:.1f}% |" for rid, n in s["rule_hits"].items()
    ]
    lines += ["", f"- 从未触发：{s['rules_never_triggered'] or '无'}"]
    unexpected = s["rules_never_triggered_excluding_context"]
    lines += [
        f"- 其中**不依赖上下文却从未触发**（需要查）：{unexpected or '无'}",
        "",
        "## 5. 策略分布",
        "",
        "| 策略 | 出现数 |",
        "| --- | --- |",
    ]
    lines += [f"| {sid} | {n} |" for sid, n in s["strategy_hits"].items()]
    lines += ["", "## 6. 维度等级分布", "", "| 维度 | 高 | 中 | 低 | 未知 |", "| --- | --- | --- | --- | --- |"]
    for key, levels in s["dimension_levels"].items():
        lines.append(
            f"| {key} | {levels.get('高', 0)} | {levels.get('中', 0)} | "
            f"{levels.get('低', 0)} | {levels.get('未知', 0)} |"
        )
    lines += [
        "",
        "## 7. 机理引用",
        "",
        f"- 已收录机理被引用次数：{s['mechanism_hits']}",
        f"- 未收录机理（进入人工队列）：{s['mechanisms_unrecorded'] or '无'}",
        f"- 库中从未被引用的机理：{s['mechanisms_never_referenced'] or '无'}",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--limit", type=int, default=None, help="只跑前 N 条")
    args = ap.parse_args()

    if not INPUT.exists():
        print(f"缺少输入文件：{INPUT}，先运行 tools/fetch_uniprot_peptides.py", file=sys.stderr)
        return 1

    rows = load_rows(INPUT, args.limit)
    summary, detail = run(rows)

    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / "backtest_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (DATA / "backtest_report.md").write_text(render_markdown(summary), encoding="utf-8")
    if detail:
        with (DATA / "backtest_rows.csv").open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=ROW_FIELDS, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(detail)

    print(f"分析成功 {summary['analyzed_ok']} / 解析失败 {summary['parse_error_total']} / 崩溃 {summary['crash_total']}")
    print(f"分子量超容差 {summary['mw_cross_check']['out_of_tolerance']} 条（最大偏差 {summary['mw_cross_check']['max_abs_delta']} Da）")
    print(f"从未触发的非上下文规则：{summary['rules_never_triggered_excluding_context'] or '无'}")
    print(f"报告：{DATA / 'backtest_report.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
