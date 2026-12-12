"""命令行入口：analyze / parse / rules / manual-init。"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime
from pathlib import Path

from . import __version__
from .blocks import BlockError, analyze_block, render_block_markdown, resolve_smiles, slugify_block
from .evidence import EVIDENCE_LABELS
from .models import AnalysisContext, to_jsonable
from .parsing import ParseError, parse_sequence
from .physchem import build_profile
from .pipeline import analyze
from .properties import load_predictions
from .property_models import run_peptiverse
from .report import render_markdown
from .rules.loader import (
    dimensions,
    fallback_strategies,
    load,
    mechanisms,
    risk_rules,
    rules_version,
    strategy_templates,
)
from .store import (
    MANUAL_FILENAME,
    BlockStore,
    ReportStore,
    append_manual_entry,
    init_manual,
    load_manual,
    slugify,
)


def _force_utf8() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors="replace")


def _read_sequence(args: argparse.Namespace) -> str:
    if getattr(args, "file", None):
        text = Path(args.file).read_text(encoding="utf-8")
        lines = [
            ln.strip()
            for ln in text.splitlines()
            if ln.strip() and not ln.startswith(">") and not ln.startswith(";")
        ]
        if not lines:
            raise ParseError("输入文件为空", 0, "请确认文件内容不是只有 FASTA 标题行")
        return "".join(lines)
    if not args.sequence:
        raise ParseError("未提供序列", 0, "请传入序列字符串，或用 --file 指定文件")
    return args.sequence.strip()


def _build_context(args: argparse.Namespace) -> AnalysisContext:
    return AnalysisContext(
        ph=args.ph,
        cyclization=args.cyclization,
        labels=list(args.label or []),
        target_mass_mg=args.target_mass_mg,
        resin_loading_mmol_g=args.resin_loading,
        excess_equiv=args.excess,
    )


def _cmd_parse(args: argparse.Namespace) -> int:
    parsed = parse_sequence(_read_sequence(args))
    profile = build_profile(parsed, ph=args.ph)
    print(json.dumps(to_jsonable(profile), ensure_ascii=False, indent=2))
    return 0


def _cmd_rules(args: argparse.Namespace) -> int:
    print(f"规则库版本：{rules_version()}")
    print(f"风险规则：{len(risk_rules())} 条")
    print(f"机理条目：{len(mechanisms())} 条")
    print(f"策略模板：{len(strategy_templates())} 条（另含 {len(fallback_strategies())} 条兜底）")
    print(f"工业维度：{len(dimensions())} 维")
    print(f"砌块官能团：{len(load('blocks').get('functional_groups', []))} 类")
    print()
    print("证据类型：")
    for key, label in EVIDENCE_LABELS.items():
        print(f"  {key.value}\t{label}")
    return 0


def _cmd_manual_init(args: argparse.Namespace) -> int:
    store = ReportStore(Path(args.out))
    created = init_manual(store.manual_path)
    if created:
        print(f"已创建 {store.manual_path}")
    else:
        print(f"{store.manual_path} 已存在，未改动")
    return 0


def _cmd_annotate(args: argparse.Namespace) -> int:
    key = args.key.strip()
    field = args.field.strip()
    value = args.value.strip()
    if not key or not field or not value:
        raise ValueError("--key / --field / --value 均不能为空")
    store = ReportStore(Path(args.out))
    entry = {
        "sequence": args.sequence.strip() or "*",
        "target": args.target,
        "key": key,
        "field": field,
        "value": value,
        "author": args.author,
        "date": args.date or date.today().isoformat(),
        "note": args.note,
    }
    append_manual_entry(store.manual_path, entry)
    print(f"已追加到 {store.manual_path}")
    print(f"  target={entry['target']}  key={entry['key']}  field={entry['field']}")
    print("下次 analyze 时合入报告并保留痕迹（第 6 节）。")
    return 0


def _cmd_analyze(args: argparse.Namespace) -> int:
    sequence = _read_sequence(args)
    ctx = _build_context(args)
    store = ReportStore(Path(args.out))
    slug = slugify(sequence, args.name)
    manual = load_manual(
        store.manual_path,
        [sequence, parse_sequence(sequence).stripped],
    )
    predictions_status = ""
    if args.peptiverse and args.predictions:
        print("--peptiverse 与 --predictions 不能同时使用（二选一）", file=sys.stderr)
        return 2
    predictions = load_predictions(Path(args.predictions)) if args.predictions else None
    if args.peptiverse:
        raw_path = (
            None
            if args.stdout
            else store.root / "properties" / slug / f"{datetime.now():%Y%m%dT%H%M%S%f}.json"
        )
        predictions, predictions_status = run_peptiverse(sequence, raw_path)
        if predictions is None:
            print(f"外部模型：{predictions_status}", file=sys.stderr)
        else:
            print(f"外部模型：{predictions_status}")
            if raw_path is not None:
                print(f"  原始输出：{raw_path}")
    report = analyze(
        sequence,
        ctx,
        manual=manual,
        report_version=store.latest_version(slug) + 1,
        supersedes=store.last_report_path(slug),
        slug=slug,
        predictions=predictions,
        predictions_status=predictions_status,
    )

    if args.stdout:
        print(render_markdown(report))
        return 0

    json_path, md_path = store.save(report)
    counts = report.counts()
    print(f"序列：{report.profile.proforma}")
    print(f"长度：{report.profile.length}　分子量：{report.profile.mw_monoisotopic:.4f} Da")
    print(f"风险项：{counts['risk_count']}　策略：{counts['strategy_count']}　维度：{counts['dimension_count']}")
    print(f"未知维度：{counts['unknown_count']}　待验证项：{counts['to_verify_count']}")
    print(f"报告版本：v{report.report_version}（slug: {slug}）")
    print(f"Markdown：{md_path}")
    print(f"JSON    ：{json_path}")
    return 0


def _cmd_block(args: argparse.Namespace) -> int:
    smiles, _alias = resolve_smiles(args.input)
    store = BlockStore(Path(args.out))
    slug = slugify_block(smiles, args.name)
    report = analyze_block(
        args.input,
        version=store.latest_version(slug) + 1,
        supersedes=store.last_json_path(slug),
        slug=slug,
        out_root=Path(args.out),
    )
    if args.stdout:
        print(render_block_markdown(report))
        return 0
    json_path, md_path = store.save(report)
    print(f"砌块：{report.smiles}（{report.formula}，{report.mw_monoisotopic:.4f} Da）")
    print(f"评分：{report.score} 分 → {report.level.value}；官能团 {len(report.features)} 类；"
          f"待验证 {len(report.to_verify)} 项")
    print(f"路线状态：{report.route.status}")
    print(f"Markdown：{md_path}")
    print(f"JSON    ：{json_path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pepsynth",
        description="多肽合成方案分析工具（证据工作台）：序列 → 风险 → 策略 → 工业困难点 → 报告",
    )
    parser.add_argument("--version", action="version", version=f"pepsynth {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    def add_common(p: argparse.ArgumentParser) -> None:
        p.add_argument("sequence", nargs="?", default="", help="ProForma 2.1 序列，如 [Acetyl]-DEVD-[Amidated]")
        p.add_argument("--file", help="从文件读取序列（自动跳过 FASTA 标题行）")
        p.add_argument("--ph", type=float, default=7.0, help="净电荷计算 pH（默认 7.0）")

    p_analyze = sub.add_parser("analyze", help="生成完整分析报告（Markdown + JSON）")
    add_common(p_analyze)
    p_analyze.add_argument("--name", default="", help="报告名（影响 slug），默认用序列")
    p_analyze.add_argument("--out", default="out", help="输出根目录（默认 out）")
    p_analyze.add_argument("--cyclization", default="none",
                           choices=["none", "head-to-tail", "sidechain", "disulfide"],
                           help="环化方式（默认 none）")
    p_analyze.add_argument("--label", action="append", default=[],
                           help="标记/偶联物，可重复，如 --label Biotin")
    p_analyze.add_argument("--target-mass-mg", type=float, default=None, help="目标产量 mg")
    p_analyze.add_argument("--resin-loading", type=float, default=None, help="树脂载量 mmol/g")
    p_analyze.add_argument("--excess", type=float, default=None, help="每步氨基酸过量倍数")
    p_analyze.add_argument("--predictions", default="",
                           help="外部模型输出 JSON（如 PeptiVerse 结果），合入性质预测一节")
    p_analyze.add_argument("--peptiverse", action="store_true",
                           help="运行本地 PeptiVerse 性质模型（需配置 PEPSYNTH_PEPTIVERSE_PYTHON/ROOT）")
    p_analyze.add_argument("--stdout", action="store_true", help="只打印 Markdown，不落盘")
    p_analyze.set_defaults(func=_cmd_analyze)

    p_parse = sub.add_parser("parse", help="只解析序列并输出理化参数 JSON")
    add_common(p_parse)
    p_parse.set_defaults(func=_cmd_parse)

    p_rules = sub.add_parser("rules", help="查看规则库版本与条目数")
    p_rules.set_defaults(func=_cmd_rules)

    p_manual = sub.add_parser("manual-init", help=f"在输出目录创建 {MANUAL_FILENAME} 模板")
    p_manual.add_argument("--out", default="out", help="输出根目录（默认 out）")
    p_manual.set_defaults(func=_cmd_manual_init)

    p_annotate = sub.add_parser("annotate", help="向 manual.yaml 追加人工填写/标注（自动留痕）")
    p_annotate.add_argument("--target", required=True,
                            choices=["dimension", "risk", "mechanism", "profile"],
                            help="填写对象类型")
    p_annotate.add_argument("--key", required=True,
                            help="维度 key / 风险编号 / 机理 key / 档案字段名")
    p_annotate.add_argument("--field", required=True, help="字段名，如 实测裂解收率")
    p_annotate.add_argument("--value", required=True, help="填写内容")
    p_annotate.add_argument("--author", default="", help="填写人")
    p_annotate.add_argument("--date", default="", help="填写日期（默认今天）")
    p_annotate.add_argument("--note", default="", help="备注")
    p_annotate.add_argument("--sequence", default="*",
                            help="限定序列（ProForma 或裸序列；默认 * 对所有序列生效）")
    p_annotate.add_argument("--out", default="out", help="输出根目录（默认 out）")
    p_annotate.set_defaults(func=_cmd_annotate)

    p_block = sub.add_parser("block", help="非天然氨基酸砌块规划（SMILES 或内置别名）")
    p_block.add_argument("input", help="游离氨基酸 SMILES，或内置别名（如 Aib / Orn）")
    p_block.add_argument("--name", default="", help="结果名（影响 slug），默认用输入")
    p_block.add_argument("--out", default="out", help="输出根目录（默认 out）")
    p_block.add_argument("--stdout", action="store_true", help="只打印 Markdown，不落盘")
    p_block.set_defaults(func=_cmd_block)

    return parser


def main(argv: list[str] | None = None) -> int:
    _force_utf8()
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (ParseError, BlockError) as exc:
        if isinstance(exc, ParseError):
            print(exc.render(), file=sys.stderr)
        else:
            print(f"错误：{exc}", file=sys.stderr)
        return 2
    except (OSError, ValueError) as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
