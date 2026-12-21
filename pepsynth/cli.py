"""命令行入口：analyze / parse / rules / manual-init。"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime
from pathlib import Path

from . import __version__
from .blocks import BlockError, analyze_block, render_block_markdown, resolve_smiles, slugify_block
from .depict import (
    DepictionError,
    DepictOptions,
    build_conformer,
    build_peptide,
    canvas_size,
    depiction_template_version,
    list_protect_options,
    render_depiction_text,
    render_protect_list_text,
    render_structure_png,
    render_structure_svg,
)
from .evidence import EVIDENCE_LABELS
from .ketcher import KetcherError, check_sequence, convert_structure, render_check_text, render_conversion_text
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
        disulfides=list(args.disulfide or []),
        lactams=list(args.lactam or []),
        protected=args.protected,
        staples=list(args.staple or []),
        diaryl_ethers=list(args.diaryl_ether or []),
        protections=list(args.protect or []),
        metals=list(args.metal or []),
        salts=list(args.salt or []),
        triazoles=list(args.triazole or []),
        thioethers=list(args.thioether or []),
        overlay=getattr(args, "overlay", ""),
        target_mass_mg=args.target_mass_mg,
        resin_loading_mmol_g=args.resin_loading,
        excess_equiv=args.excess,
        axial_water=args.axial_water,
        counterions=list(args.counterion or []),
        protonations=list(args.protonate or []),
        resin=args.resin,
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
    print(f"整肽结构模板：depiction@{depiction_template_version()}")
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
    sign_target = args.target in ("protecting_group", "chelation_metal")
    if sign_target:
        if field != "verified":
            raise ValueError(
                "protecting_group / chelation_metal 用于保护基/金属元数据人工核实签署，"
                "--field 固定填 verified；--value 写核实结论（脱除条件/正交性），"
                "--note 写依据/来源（DOI/PMID/CSD/厂商）"
            )
        if not args.author.strip():
            raise ValueError("protecting_group / chelation_metal 人工核实签署必须填写 --author（签署人）")
        if not args.note.strip():
            raise ValueError(
                "protecting_group / chelation_metal 人工核实签署必须填写 --note（依据/来源，如 DOI/PMID/CSD/厂商）"
            )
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
    if sign_target:
        print("  保护基/金属元数据：已核实内容写成结论，未核实仍列入「待验证」。")
    return 0


def _cmd_analyze(args: argparse.Namespace) -> int:
    sequence = _read_sequence(args)
    if args.protect_list:
        print(
            render_protect_list_text(
                list_protect_options(sequence, protected=args.protected, overlay=args.overlay)
            )
        )
        return 0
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
        conformer_3d=args.conformer_3d,
        conformer_ensemble=args.conformer_ensemble,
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
    if report.structure.status == "已渲染":
        extra = ""
        if report.structure.conformer:
            extra = f"；三维构象：{report.structure.conformer.get('status', '')}"
        print(f"结构式：已渲染（{report.structure.form}）{extra}")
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


def _cmd_draw(args: argparse.Namespace) -> int:
    if args.convert is not None:
        raw = args.convert
        if raw == "-":
            raw = sys.stdin.read()
        else:
            candidate = Path(raw)
            if candidate.suffix.lower() in (".mol", ".sdf", ".molfile") and candidate.is_file():
                raw = candidate.read_text(encoding="utf-8")
        result = convert_structure(raw, kind=args.kind, base=args.base, fmt=args.format)
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            print(render_conversion_text(result))
        return 0
    if args.check is not None:
        result = check_sequence(args.check)
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            print(render_check_text(result))
        return 0
    from .ketcher_server import serve

    return serve(host=args.host, port=args.port, open_browser=not args.no_browser)


def _cmd_desktop(args: argparse.Namespace) -> int:
    from .desktop import run

    return run(workspace=args.workspace, port=args.port)


def _depict_options_from_args(args: argparse.Namespace) -> DepictOptions:
    return DepictOptions(
        cyclization=args.cyclization,
        disulfides=tuple(args.disulfide or ()),
        lactams=tuple(args.lactam or ()),
        labels=tuple(args.label or ()),
        protected=args.protected,
        staples=tuple(args.staple or ()),
        diaryl_ethers=tuple(args.diaryl_ether or ()),
        protections=tuple(args.protect or ()),
        metals=tuple(args.metal or ()),
        salts=tuple(args.salt or ()),
        triazoles=tuple(args.triazole or ()),
        thioethers=tuple(args.thioether or ()),
        overlay=args.overlay,
        axial_water=args.axial_water,
        counterions=tuple(args.counterion or ()),
        protonations=tuple(args.protonate or ()),
        resin=args.resin,
    )


def _cmd_depict(args: argparse.Namespace) -> int:
    sequence = _read_sequence(args)
    if args.protect_list:
        data = list_protect_options(sequence, protected=args.protected, overlay=args.overlay)
        if args.json:
            print(json.dumps(data, ensure_ascii=False, indent=2))
        else:
            print(render_protect_list_text(data))
        return 0
    options = _depict_options_from_args(args)
    info, mol = build_peptide(sequence, options=options)
    width, height = canvas_size(mol, args.width or None, args.height or None)
    want_stdout_svg = not (args.svg or args.png or args.json or args.sdf)
    svg = ""
    png = b""
    if args.svg or want_stdout_svg:
        svg = render_structure_svg(mol, width, height)
    if args.png:
        png = render_structure_png(mol, width, height)
    info = dict(info)
    ensemble = args.conformer_ensemble
    if args.conformer_3d or args.sdf or ensemble != 1:
        cmeta, sdf = build_conformer(mol, name=info["proforma"], ensemble=ensemble)
        info["conformer"] = cmeta
        info["sdf"] = sdf
    svg_path = png_path = sdf_path = ""
    if args.svg:
        path = Path(args.svg)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(svg, encoding="utf-8")
        svg_path = str(path)
    if args.png:
        path = Path(args.png)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(png)
        png_path = str(path)
    if args.sdf:
        conformer = info.get("conformer") or {}
        if conformer.get("status") != "已生成":
            raise DepictionError(
                f"三维构象未生成，无法写入 SDF：{conformer.get('note', '未知原因')}"
            )
        path = Path(args.sdf)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(info["sdf"], encoding="utf-8")
        sdf_path = str(path)
    if want_stdout_svg:
        print(svg, end="" if svg.endswith("\n") else "\n")
        return 0
    if args.json:
        payload = dict(info)
        payload.pop("sdf", None)
        payload.update(
            {
                "width": width,
                "height": height,
                "svg_file": svg_path,
                "png_file": png_path,
                "sdf_file": sdf_path,
            }
        )
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0
    print(
        render_depiction_text(
            info, width=width, height=height, svg_path=svg_path, png_path=png_path, sdf_path=sdf_path
        )
    )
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
                           choices=["none", "head-to-tail", "sidechain", "disulfide", "staple", "diaryl-ether", "triazole", "thioether"],
                           help="环化方式（默认 none；sidechain/disulfide/staple/diaryl-ether/triazole/thioether 需配合对应的 --lactam/--disulfide/--staple/--diaryl-ether/--triazole/--thioether 指定配对或反应位点）")
    p_analyze.add_argument("--label", action="append", default=[],
                           help="标记/偶联物，可重复；NAME 只记说明，NAME@N 或 NAME@<残基位置>（如 Biotin@N、Biotin@K4）绘制连接结构（内置：Biotin、5-FAM、6-FAM、FITC、Cy5、Cy3、Cy7、AMCA、Mca、Abz、5-TAMRA、6-TAMRA、Azide、Alkyne、Maleimide、DBCO、DOTA、NOTA、EDTA、NTA、TETA、离散 PEGn/mPEGn、支化 2armPEGn/3armPEGn，n=1–24）")
    p_analyze.add_argument("--disulfide", action="append", default=[], metavar="I-J",
                           help="二硫键配对（两个 Cys 的 1-based 位置，如 --disulfide 1-3），可重复")
    p_analyze.add_argument("--lactam", action="append", default=[], metavar="PAIR",
                           help="内酰胺配对，可重复：i-j（侧链-侧链，如 --lactam 1-5）、N-j（N 端 α-氨基–侧链羧基，如 N-2）或 i-C（侧链伯胺–C 端 α-羧基，如 1-C）")
    p_analyze.add_argument("--protected", default="none",
                           help="保护形式（默认 none；SPPS 保护前体：fmoc-tbu、fmoc-tbu-pmc、fmoc-tbu-acm、boc-bzl 及 fmoc-tbu-mtt/alloc/ivdde/dde/mob/stbu/mmt/bom/mts/mtr、boc-bzl-nitro/z/mob 变体）")
    p_analyze.add_argument("--protect", action="append", default=[], metavar="TARGET=GROUP",
                           help="覆盖保护基，可重复（需配合 --protected 基础形式）：TARGET 为残基类型（K/C/H/R/Orn/D-K/D-Lys 等）或位点（K3/3），GROUP 为内置 protecting_groups（如 --protect K=Mtt、K3=Alloc）")
    p_analyze.add_argument("--protect-list", dest="protect_list", action="store_true",
                           help="只读检查：列出序列各位点的基础保护基与可用 --protect 保护基（不渲染、不落盘；配 --protected 查看基础保护基）")
    p_analyze.add_argument("--staple", action="append", default=[], metavar="I-J",
                           help="烃基订书肽配对（两个未修饰 S5/R8 残基位置，如 --staple 4-8），可重复")
    p_analyze.add_argument("--diaryl-ether", action="append", default=[], metavar="I-J",
                           help="二芳基醚配对（未修饰 3-I-Tyr 与 Tyr 位置，如 --diaryl-ether 2-9），可重复")
    p_analyze.add_argument("--metal", action="append", default=[], metavar="ELEMENT[@TARGET]",
                           help="金属螯合，可重复；绑定到 --label 连接的螯合剂标记 DOTA/NOTA/EDTA/NTA/TETA（如 --metal Ga@DOTA@K5 或 --metal Ga@NOTA@N），支持核素写法（如 68Ga@DOTA@N、177Lu@DOTA@N，质量数+元素符号），仅内置 chelation_metals 列表")
    p_analyze.add_argument("--salt", action="append", default=[], metavar="NAME:COUNT",
                           help="盐形式（须显式化学计量，如 --salt tfa:2、--salt acetate:1），可重复；仅内置酸加成盐 tfa/acetate/formate/hcl/mesylate/tosylate/phosphate/sulfate/citrate/succinate/maleate/oxalate，按中性计量加合物绘制")
    p_analyze.add_argument("--resin", default="", metavar="NAME",
                           help="树脂结合态连接子（内置 wang / 2-ctc / rink-amide；只绘制连接子结构与 C 端成酯/成酰胺并脱去 H2O，不绘制聚合物载体；不与盐形式/金属/反离子/质子化/轴向水组合；C 端须为游离羧酸）")
    p_analyze.add_argument("--protonate", action="append", default=[], metavar="SITE",
                           help="显式质子化位点，可重复（N 端写 N，侧链写 [前缀]位置 如 K4/4；仅限游离 N 端或未修饰 Lys/Orn/Dab/Dap 侧链伯胺）；须配合一元酸 --salt，由酸分子提供质子并以共轭碱（−1）配对绘制")
    p_analyze.add_argument("--counterion", action="append", default=[], metavar="NAME:COUNT",
                           help="金属螯合物反离子（须显式化学计量，如 --counterion cl:1，可重复）；仅内置 cl/br/tfa/acetate/formate/mesylate/tosylate/na/k；仅用于平衡 --metal 金属螯合物的净形式电荷")
    p_analyze.add_argument("--axial-water", type=int, default=0, metavar="N",
                           help="为每个金属螯合中心显式添加 N 个轴向水配体（0–4，默认 0；须配合 --metal；不推断配位数/配位几何）")
    p_analyze.add_argument("--triazole", action="append", default=[], metavar="SITE1-SITE2",
                           help="三唑环化配对（叠氮-炔烃点击环加成，如 --triazole N-2 或 3-5），可重复；一侧须为 --label Azide@SITE、另一侧为 --label Alkyne@SITE")
    p_analyze.add_argument("--thioether", action="append", default=[], metavar="SITE1-SITE2",
                           help="硫醚环化配对（Cys 巯基-马来酰亚胺加成，如 --thioether 2-5 或 N-6），可重复；一侧须为 --label Maleimide@SITE、另一侧为未修饰 Cys 残基（顺序任意）")
    p_analyze.add_argument("--conformer-3d", action="store_true",
                           help="额外生成三维构象 SDF（ETKDGv3 + MMFF94，单一低能构象，不代表构象系综）")
    p_analyze.add_argument("--conformer-ensemble", type=int, default=1, metavar="N",
                           help="三维构象系综数量 1–20（默认 1=单一构象；>1 时自动隐含 --conformer-3d，按对齐 RMSD 去重，属有限采样）")
    p_analyze.add_argument("--overlay", default="", metavar="FILE",
                           help="用户自定义模板 overlay YAML（只增不改内置模板）：可用段 labels/salts/protecting_groups/protected_forms/chelators/chelation_metals，每项必须提供 source；报告标注「用户自定义模板，未经内置核验」，仍走分子式/单同位素质量/形式电荷闭环校验")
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

    p_annotate = sub.add_parser(
        "annotate",
        help="向 manual.yaml 追加人工填写/标注（自动留痕）；target=protecting_group|chelation_metal 为保护基/金属元数据核实签署",
    )
    p_annotate.add_argument("--target", required=True,
                            choices=["dimension", "risk", "mechanism", "profile",
                                     "protecting_group", "chelation_metal"],
                            help="填写对象类型（protecting_group/chelation_metal：保护基/金属元数据人工核实签署）")
    p_annotate.add_argument("--key", required=True,
                            help="维度 key / 风险编号 / 机理 key / 档案字段名 / 保护基名（如 Mtt）/ 金属元素（如 Ga）")
    p_annotate.add_argument("--field", required=True,
                            help="字段名，如 实测裂解收率；protecting_group/chelation_metal 固定填 verified")
    p_annotate.add_argument("--value", required=True,
                            help="填写内容；protecting_group/chelation_metal 写核实结论（脱除条件/正交性）")
    p_annotate.add_argument("--author", default="", help="填写人（protecting_group/chelation_metal 必填，作为签署人）")
    p_annotate.add_argument("--date", default="", help="填写日期（默认今天）")
    p_annotate.add_argument("--note", default="",
                            help="备注；protecting_group/chelation_metal 必填：依据/来源（DOI/PMID/CSD/厂商）")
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

    p_draw = sub.add_parser("draw", help="交互结构绘图（Ketcher）：绘制修饰/非天然残基 → ProForma 片段")
    p_draw.add_argument("--convert", default=None, metavar="STRUCT",
                        help="非交互换算：SMILES、molfile 文件路径，或 -（stdin）→ ProForma 片段")
    p_draw.add_argument("--kind", default="residue", choices=["residue", "modification"],
                        help="residue=非天然残基（X[Formula:…]）；modification=修饰残基（AA[Formula:…]）")
    p_draw.add_argument("--base", default="", help="修饰残基的碱基（20 种天然氨基酸单字母，如 S）")
    p_draw.add_argument("--format", default="auto", choices=["auto", "smiles", "molfile"],
                        help="--convert 输入格式（默认 auto 自动识别）")
    p_draw.add_argument("--check", default=None, metavar="SEQUENCE",
                        help="非交互校验：用内置 ProForma 解析器校验序列并输出理化量")
    p_draw.add_argument("--json", action="store_true", help="--convert / --check 以 JSON 输出")
    p_draw.add_argument("--host", default="127.0.0.1", help="绘图服务监听地址（默认仅本机 127.0.0.1）")
    p_draw.add_argument("--port", type=int, default=8765, help="绘图服务端口（默认 8765）")
    p_draw.add_argument("--no-browser", action="store_true", help="启动绘图服务后不自动打开浏览器")
    p_draw.set_defaults(func=_cmd_draw)

    p_desktop = sub.add_parser(
        "desktop", help="打开桌面窗口（只读报告 + 绘图入口；需要 pywebview，安装：pip install -e \".[desktop]\"）"
    )
    p_desktop.add_argument(
        "--workspace", default=None, metavar="PATH",
        help=r"工作区目录（与 --out 等价；默认 %%USERPROFILE%%\Documents\pepsynth-workspace，可指向已有 out 目录）",
    )
    p_desktop.add_argument("--port", type=int, default=0, help="本地服务端口（默认 0 = 系统自动分配）")
    p_desktop.set_defaults(func=_cmd_desktop)

    p_depict = sub.add_parser("depict", help="整肽二维结构式渲染：ProForma 序列 → SVG / PNG（RDKit），可选 SDF 三维构象")
    p_depict.add_argument("sequence", nargs="?", default="", help="ProForma 2.1 序列，如 [Acetyl]-DEVD-[Amidated]")
    p_depict.add_argument("--file", help="从文件读取序列（自动跳过 FASTA 标题行）")
    p_depict.add_argument("--svg", default="", metavar="FILE",
                          help="SVG 输出路径（未指定任何输出时 SVG 打印到 stdout）")
    p_depict.add_argument("--png", default="", metavar="FILE", help="PNG 输出路径（RDKit Cairo 绘制）")
    p_depict.add_argument("--sdf", default="", metavar="FILE", help="三维构象 SDF 输出路径（ETKDGv3 + MMFF94）")
    p_depict.add_argument("--cyclization", default="none",
                          choices=["none", "head-to-tail", "sidechain", "disulfide", "staple", "diaryl-ether", "triazole", "thioether"],
                          help="环化方式（默认 none；sidechain/disulfide/staple/diaryl-ether/triazole/thioether 需配合对应的 --lactam/--disulfide/--staple/--diaryl-ether/--triazole/--thioether 指定配对或反应位点）")
    p_depict.add_argument("--disulfide", action="append", default=[], metavar="I-J",
                          help="二硫键配对（两个 Cys 的位置，如 1-3），可重复")
    p_depict.add_argument("--lactam", action="append", default=[], metavar="PAIR",
                          help="内酰胺配对，可重复：i-j（侧链-侧链，如 1-5）、N-j（N 端 α-氨基–侧链羧基，如 N-2）或 i-C（侧链伯胺–C 端 α-羧基，如 1-C）")
    p_depict.add_argument("--label", action="append", default=[], metavar="NAME[@SITE]",
                          help="标记/偶联物，可重复；NAME 只记说明，NAME@N 或 NAME@<残基位置>（如 Biotin@N、Biotin@K4）绘制连接结构（内置：Biotin、5-FAM、6-FAM、FITC、Cy5、Cy3、Cy7、AMCA、Mca、Abz、5-TAMRA、6-TAMRA、Azide、Alkyne、Maleimide、DBCO、DOTA、NOTA、EDTA、NTA、TETA、离散 PEGn/mPEGn、支化 2armPEGn/3armPEGn，n=1–24）")
    p_depict.add_argument("--protected", default="none",
                          help="保护形式（默认 none；SPPS 保护前体：fmoc-tbu、fmoc-tbu-pmc、fmoc-tbu-acm、boc-bzl 及 fmoc-tbu-mtt/alloc/ivdde/dde/mob/stbu/mmt/bom/mts/mtr、boc-bzl-nitro/z/mob 变体）")
    p_depict.add_argument("--protect", action="append", default=[], metavar="TARGET=GROUP",
                          help="覆盖保护基，可重复（需配合 --protected 基础形式）：TARGET 为残基类型（K/C/H/R/Orn/D-K/D-Lys 等）或位点（K3/3），GROUP 为内置 protecting_groups（如 --protect K=Mtt、K3=Alloc）")
    p_depict.add_argument("--protect-list", dest="protect_list", action="store_true",
                          help="只读检查：列出序列各位点的基础保护基与可用 --protect 保护基（不渲染、不落盘；配 --protected 查看基础保护基，配 --json 输出 JSON）")
    p_depict.add_argument("--staple", action="append", default=[], metavar="I-J",
                          help="烃基订书肽配对（两个未修饰 S5/R8 残基位置，如 --staple 4-8），可重复")
    p_depict.add_argument("--diaryl-ether", action="append", default=[], metavar="I-J",
                          help="二芳基醚配对（未修饰 3-I-Tyr 与 Tyr 位置，如 --diaryl-ether 2-9），可重复")
    p_depict.add_argument("--metal", action="append", default=[], metavar="ELEMENT[@TARGET]",
                          help="金属螯合，可重复；绑定到 --label 连接的螯合剂标记 DOTA/NOTA/EDTA/NTA/TETA（如 --metal Ga@DOTA@K5 或 --metal Ga@NOTA@N），仅内置 chelation_metals 列表")
    p_depict.add_argument("--salt", action="append", default=[], metavar="NAME:COUNT",
                          help="盐形式（须显式化学计量，如 --salt tfa:2、--salt acetate:1），可重复；仅内置酸加成盐 tfa/acetate/formate/hcl/mesylate/tosylate/phosphate/sulfate/citrate/succinate/maleate/oxalate，按中性计量加合物绘制")
    p_depict.add_argument("--resin", default="", metavar="NAME",
                          help="树脂结合态连接子（内置 wang / 2-ctc / rink-amide；只绘制连接子结构与 C 端成酯/成酰胺并脱去 H2O，不绘制聚合物载体；不与盐形式/金属/反离子/质子化/轴向水组合；C 端须为游离羧酸）")
    p_depict.add_argument("--protonate", action="append", default=[], metavar="SITE",
                          help="显式质子化位点，可重复（N 端写 N，侧链写 [前缀]位置 如 K4/4；仅限游离 N 端或未修饰 Lys/Orn/Dab/Dap 侧链伯胺）；须配合一元酸 --salt，由酸分子提供质子并以共轭碱（−1）配对绘制")
    p_depict.add_argument("--counterion", action="append", default=[], metavar="NAME:COUNT",
                          help="金属螯合物反离子（须显式化学计量，如 --counterion cl:1，可重复）；仅内置 cl/br/tfa/acetate/formate/mesylate/tosylate/na/k；仅用于平衡 --metal 金属螯合物的净形式电荷")
    p_depict.add_argument("--axial-water", type=int, default=0, metavar="N",
                          help="为每个金属螯合中心显式添加 N 个轴向水配体（0–4，默认 0；须配合 --metal；不推断配位数/配位几何）")
    p_depict.add_argument("--triazole", action="append", default=[], metavar="SITE1-SITE2",
                          help="三唑环化配对（叠氮-炔烃点击环加成，如 --triazole N-2 或 3-5），可重复；一侧须为 --label Azide@SITE、另一侧为 --label Alkyne@SITE")
    p_depict.add_argument("--thioether", action="append", default=[], metavar="SITE1-SITE2",
                          help="硫醚环化配对（Cys 巯基-马来酰亚胺加成，如 --thioether 2-5 或 N-6），可重复；一侧须为 --label Maleimide@SITE、另一侧为未修饰 Cys 残基（顺序任意）")
    p_depict.add_argument("--conformer-3d", action="store_true",
                          help="同时生成三维构象元数据（配合 --sdf 写文件；单一低能构象，不代表构象系综）")
    p_depict.add_argument("--conformer-ensemble", type=int, default=1, metavar="N",
                          help="三维构象系综数量 1–20（默认 1=单一构象；>1 时生成多构象并按对齐 RMSD 去重，SDF 逐条记录；属有限采样）")
    p_depict.add_argument("--overlay", default="", metavar="FILE",
                          help="用户自定义模板 overlay YAML（只增不改内置模板）：可用段 labels/salts/protecting_groups/protected_forms/chelators/chelation_metals，每项必须提供 source；输出标注「用户自定义模板，未经内置核验」，仍走分子式/单同位素质量/形式电荷闭环校验；--protect-list 时一并列出自定义保护基/保护形式")
    p_depict.add_argument("--width", type=int, default=0, help="画布宽度 px（默认按二维坐标自动）")
    p_depict.add_argument("--height", type=int, default=0, help="画布高度 px（默认按二维坐标自动）")
    p_depict.add_argument("--json", action="store_true", help="输出渲染元数据 JSON（不含 SVG / SDF 正文）")
    p_depict.set_defaults(func=_cmd_depict)

    return parser


def main(argv: list[str] | None = None) -> int:
    _force_utf8()
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (ParseError, BlockError, KetcherError, DepictionError) as exc:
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
