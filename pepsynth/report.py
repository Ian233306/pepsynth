"""报告渲染：Markdown（含 YAML frontmatter，可入 Obsidian）与 JSON。

两个格式共用同一个 Report 对象，字段结构一致。
"""

from __future__ import annotations

from .models import Level, Report, StructureDepiction
from .overlay import custom_kind_label
from .rules.loader import load as _load_rules


def _yaml_str(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _yaml_list(values: list[str]) -> str:
    if not values:
        return "[]"
    return "[" + ", ".join(_yaml_str(v) for v in values) + "]"


def render_frontmatter(report: Report) -> str:
    counts = report.counts()
    profile = report.profile
    mods = profile.nterm_mods + profile.cterm_mods
    mods += [f"{r.label}" for r in profile.residues if r.mods or r.alias]
    lines = [
        "---",
        f"sequence: {_yaml_str(profile.proforma)}",
        f"sequence_raw: {_yaml_str(profile.input_raw)}",
        f"length: {profile.length}",
        f"modifications: {_yaml_list(mods)}",
        f"date: {_yaml_str(report.generated_at)}",
        f"tool_version: {_yaml_str(report.tool_version)}",
        f"rules_version: {_yaml_str(report.rules_version)}",
        f"report_version: {report.report_version}",
        f"supersedes: {_yaml_str(report.supersedes or '')}",
        f"strategy_count: {counts['strategy_count']}",
        f"risk_count: {counts['risk_count']}",
        f"dimension_count: {counts['dimension_count']}",
        f"unknown_dimension_count: {counts['unknown_count']}",
        f"to_verify_count: {counts['to_verify_count']}",
        "tags: [peptide, synthesis-analysis]",
        "---",
    ]
    return "\n".join(lines)


def _bullets(items: list[str], indent: str = "") -> list[str]:
    return [f"{indent}- {item}" for item in items] if items else [f"{indent}- （无）"]


def _literature_lines(report: Report, *, risk_id: str = "", mech_key: str = "") -> list[str]:
    """按触发的风险/机理附文献要点；content_reviewed 只在人工签署后成立，否则标草稿。"""
    entries = _load_rules("literature").get("entries") or []
    signed = {
        e.key: e
        for e in report.manual_entries
        if e.target == "literature" and e.field == "content_reviewed"
    }
    matched = []
    for ent in entries:
        applies = ent.get("applies_to") or {}
        if risk_id and risk_id in (applies.get("risks") or []):
            matched.append(ent)
        elif mech_key and mech_key in (applies.get("mechanisms") or []):
            matched.append(ent)
    if not matched:
        return []
    lines: list[str] = []
    for ent in matched:
        eid = str(ent.get("id") or "")
        rev = signed.get(eid)
        status = f"已人工核对（{rev.author}，{rev.date}）" if rev else "草稿—待人工核对"
        citation = str(ent.get("citation") or "")
        for point in ent.get("points") or []:
            parts = [str(point.get("text") or "")]
            cond = point.get("conditions") or {}
            if isinstance(cond, dict):
                cond_txt = "；".join(f"{k}={v}" for k, v in cond.items() if str(v).strip())
            else:
                cond_txt = str(cond).strip()
            if cond_txt:
                parts.append(f"条件：{cond_txt}")
            scope = str(point.get("scope") or "").strip()
            if scope:
                parts.append(f"范围：{scope}")
            lines.append(f"{eid} [{status}] {citation}：{'；'.join(parts)}")
    return lines


def _diagram_lines(m, asset_path: str | None) -> list[str]:
    if not m.diagram_file:
        return ["- 电子流示意图：未提供—待人工提供（本工具不自动生成箭头）"]
    path = asset_path or f"pepsynth/rules/{m.diagram_file}"
    status = (
        f"已人工复核（{m.diagram_reviewed_by or '复核人未记'}，{m.diagram_reviewed_on or '日期未记'}）"
        if m.diagram_reviewed
        else "草稿—待人工复核"
    )
    caption = m.diagram_caption or f"{m.name} 电子流示意图"
    lines = [
        f"- 电子流示意图：静态预置，{status}；非自动生成",
        f"  ![{caption}]({path})",
    ]
    if m.diagram_note:
        lines.append(f"  - 注：{m.diagram_note}")
    return lines


def _structure_lines(
    st: StructureDepiction, asset_path: str | None, sdf_asset_path: str | None = None
) -> list[str]:
    form = st.form or "线性前体"
    caption = f"二维结构式（{form}）"
    out = [f"### 1.1 {caption}", ""]
    if st.status == "已渲染":
        if asset_path:
            out.append(f"![{caption}]({asset_path})")
        else:
            out.append(
                "- 二维结构式：已生成但未落盘（--stdout 模式不写文件）；"
                '可用 `python -m pepsynth depict "<序列>" --svg FILE` 导出。'
            )
        out.append("")
        how = (
            f"内置残基/修饰结构模板 `{st.source}@{st.template_version}` 拼接 + RDKit 布局绘制"
        )
        if st.custom_templates:
            how += "；含 overlay 自定义模板（未经内置核验）"
        if st.form and st.form != "线性前体":
            how += f"；结构形式：{form}"
        else:
            how += "；仅线性前体结构"
        out.append(f"- 渲染方式：{how}")
        out.append(
            "- 残基标注：每个残基的 α-碳附近标有单字母简写，与上方「裸序列」自左向右逐位一一对应"
            "（非天然残基/别名统一记作 X；个别无 α-碳的残基标在骨架 N 上）"
        )
        if st.overlay:
            ov = st.overlay
            out.append(
                f"- 模板 overlay：`{ov.get('file', '')}`（名称 {ov.get('name', '')}，版本 {ov.get('version', '?')}）"
            )
        if st.custom_templates:
            out.append("- 用户自定义模板（未经内置核验）：")
            for item in st.custom_templates:
                out.append(
                    f"  - {custom_kind_label(item.get('kind', ''))} `{item.get('key', '')}`"
                    f"（来源：{item.get('source', '')}）"
                )
        elif st.overlay:
            out.append("- 本次未使用 overlay 中的自定义模板；结构式仅由内置模板绘制")
        if st.formula_delta:
            out.append(
                f"- 一致性校验：SMILES 分子式 {st.hill_formula}、单同位素质量 {st.mono_mass:.4f} Da，"
                f"与「第 1 节线性前体档案 + 结构变化（{st.formula_delta}）」的期望值一致（容差 0.005 Da）；"
                "第 1 节序列档案为输入线性序列的组成，不含结构变化/保护基"
            )
        else:
            out.append(
                f"- 一致性校验：SMILES 分子式 {st.hill_formula}、单同位素质量 {st.mono_mass:.4f} Da，"
                "与第 1 节序列档案一致（容差 0.005 Da）"
            )
        out.append(f"- 规范 SMILES：`{st.smiles}`")
        if getattr(st, "formal_charge", 0):
            out.append(f"- 形式电荷：{st.formal_charge:+d}")
        if st.notes:
            out.append("- 说明：")
            out.extend(_bullets(st.notes, "  "))
        if st.warnings:
            out.append("- 警告：")
            out.extend(_bullets(st.warnings, "  "))
        verified_meta = [m for m in (st.metadata or []) if m.get("verified")]
        if verified_meta:
            out.append("- 已核实元数据（人工文献核实并签署，作为结论）：")
            for m in verified_meta:
                out.append(f"  - {m.get('conclusion', '')}")
                for ev in m.get("evidence") or []:
                    out.append(f"    - {ev}")
        if st.to_verify:
            out.append("- 待验证：")
            out.extend(_bullets(st.to_verify, "  "))
            out.append(
                "  - 核实签署方式：`python -m pepsynth annotate --target protecting_group|chelation_metal "
                "--key <保护基名或金属元素> --field verified --value <核实结论> --author <签署人> "
                "--note <依据/来源 DOI/PMID/CSD/厂商>`，或在 `pepsynth/rules/depiction.yaml` 补齐 "
                "sources/verified_by/verified_on；未核实内容不写成结论"
            )
        if st.conformer:
            if st.conformer.get("status") == "已生成":
                energy = st.conformer.get("energy_kcal_mol")
                is_ensemble = isinstance(st.conformer.get("ensemble"), dict)
                e_label = "最低能量" if is_ensemble else "能量"
                e_txt = f"，{e_label} {energy:.2f} kcal/mol" if isinstance(energy, (int, float)) else ""
                out.append(
                    f"- 三维构象：已生成（{st.conformer.get('method', '')}，"
                    f"{st.conformer.get('atoms', 0)} 原子{e_txt}，随机种子 {st.conformer.get('seed', '')}）"
                )
                if sdf_asset_path:
                    out.append(f"  - SDF 文件：[{sdf_asset_path}]({sdf_asset_path})")
                else:
                    out.append(
                        "- SDF：已生成但未落盘（--stdout 模式不写文件）；"
                        '可用 `python -m pepsynth depict "<序列>" --sdf FILE` 导出。'
                    )
                out.append(
                    f"  - 注：{st.conformer.get('note') or '单一低能构象，不代表构象系综或真实溶液构象。'}"
                )
            else:
                out.append(f"- 三维构象：未生成。{st.conformer.get('note', '')}")
    else:
        out.append(f"- 二维结构式：未渲染。{st.reason}")
        if st.unresolved:
            out.append("- 未能绘制的位置/原因：")
            for item in st.unresolved:
                pos = f"位置 {item['pos']} " if item.get("pos") else ""
                label = f"`{item['label']}`：" if item.get("label") else ""
                out.append(f"  - {pos}{label}{item['reason']}")
    out.append("")
    return out


def render_markdown(report: Report, assets: dict[str, str] | None = None) -> str:
    profile = report.profile
    out: list[str] = [render_frontmatter(report), ""]
    out.append(f"# 多肽合成方案分析 · {profile.proforma}")
    out.append("")
    out.append(
        "> 定位：证据工作台。工具生成候选、计算可计算项、暴露数据缺口；"
        "机理与工业判断由人做。安全与放行字段不填推测值。"
    )
    out.append("")

    # 1 序列档案
    out.append("## 1. 序列档案")
    out.append("")
    out.append("| 项 | 值 |")
    out.append("| --- | --- |")
    out.append(f"| 规范化序列 | `{profile.proforma}` |")
    out.append(f"| 裸序列 | `{profile.stripped_sequence}` |")
    out.append(f"| 长度 | {profile.length} |")
    out.append(f"| 分子量（单同位素 / 平均） | {profile.mw_monoisotopic:.4f} / {profile.mw_average:.4f} Da |")
    out.append(f"| 化学式 | {profile.formula} |")
    out.append(f"| 净电荷 | {profile.net_charge:+.2f}（{profile.charge_basis}） |")
    out.append(f"| N 端 / C 端形式 | {profile.n_term_form} / {profile.c_term_form} |")
    out.append(f"| GRAVY | {profile.gravy:.3f} |" if profile.gravy is not None else "| GRAVY | 未知 |")
    out.append(
        f"| 疏水残基占比 | {profile.hydrophobic_fraction:.1%} |"
        if profile.hydrophobic_fraction is not None
        else "| 疏水残基占比 | 未知 |"
    )
    out.append(
        "| 非天然残基位置 | "
        + (
            "、".join(f"{p} {profile.label_at(p)}" for p in profile.non_natural)
            if profile.non_natural
            else "无"
        )
        + " |"
    )
    out.append("")
    if profile.charge_not_counted:
        out.append("**净电荷未计入项**")
        out.append("")
        out.extend(_bullets(profile.charge_not_counted))
        out.append("")
    if profile.unknowns:
        out.append("**未知—待验证**")
        out.append("")
        out.extend(_bullets(profile.unknowns))
        out.append("")
    if profile.notes:
        out.append("**备注**")
        out.append("")
        out.extend(_bullets(profile.notes))
        out.append("")
    assets = assets or {}
    out.extend(
        _structure_lines(
            report.structure,
            assets.get("structure"),
            assets.get("structure_sdf"),
        )
    )

    # 2 风险
    out.append(f"## 2. 序列风险清单（{len(report.risks)} 项）")
    out.append("")
    if not report.risks:
        out.append("未检出规则库覆盖的风险项。这不代表无风险，只代表规则库未覆盖。")
        out.append("")
    for risk in report.risks:
        out.append(f"### {risk.id} {risk.title} · 风险 {risk.level.value}")
        out.append("")
        out.append(f"- 类别：{risk.category}")
        out.append(f"- 位置：{risk.positions if risk.positions else '全序列'}")
        if risk.note:
            out.append(f"- 触发依据：{risk.note}")
        out.append(f"- 说明：{risk.description}")
        if risk.mechanism_keys:
            out.append(f"- 关联机理：{'、'.join(risk.mechanism_keys)}")
        out.append("- 对策：")
        out.extend(_bullets(risk.countermeasures, "  "))
        out.append("- 来源：")
        out.extend(_bullets([e.render() for e in risk.evidence], "  "))
        lit_lines = _literature_lines(report, risk_id=risk.id)
        if lit_lines:
            out.append("- 文献要点（草稿不构成结论；已人工核对须经 manual.yaml 签署）：")
            out.extend(_bullets(lit_lines, "  "))
        out.append("- 待验证：")
        out.extend(_bullets(risk.to_verify, "  "))
        out.append("")

    # 3 策略
    out.append(f"## 3. 合成策略候选（{len(report.strategies)} 条）")
    out.append("")
    for i, s in enumerate(report.strategies, 1):
        tag = "推荐" if s.recommended else "备选/不推荐"
        out.append(f"### 3.{i} {s.name} · {tag}")
        out.append("")
        out.append(f"- 编号：{s.id}")
        out.append(f"- 方法：{s.method}")
        out.append(f"- 树脂与 linker：{s.resin_linker}")
        out.append(f"- 保护基策略：{s.protection}")
        out.append(f"- 片段化：{s.fragmentation}")
        out.append(f"- 偶联计划：{s.coupling_plan}")
        out.append(f"- 依据：{s.rationale}")
        if s.caveats:
            out.append("- 注意：")
            out.extend(_bullets(s.caveats, "  "))
        out.append("- 来源：")
        out.extend(_bullets([e.render() for e in s.evidence], "  "))
        out.append("- 待验证：")
        out.extend(_bullets(s.to_verify, "  "))
        out.append("")

    # 3.x 缩合试剂建议（规则库转录，未经核验）
    advice_base = len(report.strategies)
    out.append(f"### 3.{advice_base + 1} 缩合试剂建议（按已触发风险场景）")
    out.append("")
    out.append(
        "以下为规则库（coupling_solvency）对已收录对策与文献的整理转录，全部条目 "
        "verified=false，未经逐条核验；使用前须按各条待验证项人工核对。"
    )
    out.append("")
    for c in report.coupling_advice:
        out.append(f"- **{c.key} {c.name}** · 匹配：{c.matched_by}")
        if c.matched_risks:
            out.append(f"  - 触发风险：{'、'.join(c.matched_risks)}")
        out.append(f"  - 首选：{c.first_choice}")
        if c.alternatives:
            out.append("  - 备选：")
            out.extend(_bullets(c.alternatives, "    "))
        out.append(f"  - 依据：{c.rationale}")
        if c.literature:
            out.append("  - 来源文献（未经核验）：")
            out.extend(_bullets(c.literature, "    "))
        else:
            out.append("  - 来源文献：库内暂无对应文献条目，待补")
        if c.to_verify:
            out.append("  - 待验证：")
            out.extend(_bullets(c.to_verify, "    "))
    out.append("")

    out.append(f"### 3.{advice_base + 2} 树脂溶胀与溶剂体系（按候选策略树脂）")
    out.append("")
    out.append(
        "以下为规则库（coupling_solvency）按树脂材质整理的溶胀/溶剂参考，全部条目 "
        "verified=false，未经逐条核验；溶胀状态以所用树脂牌号的实测为准。"
    )
    out.append("")
    for a in report.swelling_advice:
        out.append(f"- **{a.key} {a.name}** · 匹配策略：{'、'.join(a.matched_strategies)}")
        out.append(f"  - 适用树脂：{a.resins}")
        out.append(f"  - 溶胀：{a.swelling}")
        out.append(f"  - 偶联溶剂：{a.coupling_solvent}")
        if a.notes:
            out.append("  - 注意：")
            out.extend(_bullets(a.notes, "    "))
        if a.literature:
            out.append("  - 来源文献（未经核验）：")
            out.extend(_bullets(a.literature, "    "))
        else:
            out.append("  - 来源文献：库内暂无对应文献条目，待补")
        if a.to_verify:
            out.append("  - 待验证：")
            out.extend(_bullets(a.to_verify, "    "))
    out.append("")

    # 4 维度
    out.append(f"## 4. 工业困难点清单（{len(report.dimensions)} 维）")
    out.append("")
    out.append("| 维度 | 风险等级 |")
    out.append("| --- | --- |")
    for d in report.dimensions:
        out.append(f"| {d.name} | {d.level.value} |")
    out.append("")
    for i, d in enumerate(report.dimensions, 1):
        out.append(f"### 4.{i} {d.name} · 风险 {d.level.value}")
        out.append("")
        if d.note:
            out.append(f"{d.note}")
            out.append("")
        out.append("- 工具自动项：")
        out.extend(_bullets(d.auto_items, "  "))
        out.append("- 必须由人提供/判断：")
        out.extend(_bullets(d.manual_items, "  "))
        out.append("- 来源：")
        out.extend(_bullets([e.render() for e in d.evidence], "  "))
        out.append("- 待验证：")
        out.extend(_bullets(d.to_verify, "  "))
        out.append("")

    # 5 机理
    out.append(f"## 5. 特征机理（{len(report.mechanisms)} 条）")
    out.append("")
    if not report.mechanisms:
        out.append("本次分析未触发机理库中的条目。")
        out.append("")
    for m in report.mechanisms:
        out.append(f"### {m.key} · {m.name} · {m.status}")
        out.append("")
        out.append(f"- 触发来源：{'、'.join(m.triggered_by) or '（无）'}")
        if m.related_risks:
            out.append(f"- 关联风险规则：{'、'.join(m.related_risks)}")
        if m.related_dimensions:
            out.append(f"- 关联维度：{'、'.join(m.related_dimensions)}")
        if m.manual_notes:
            out.append("- 人工标注（见第 7 节痕迹）：")
            out.extend(_bullets(m.manual_notes, "  "))
        if m.status == "未收录":
            out.append("- 机理未收录：需要人工标注，本工具不自动生成机理描述或电子流箭头。")
            out.append("")
            continue
        out.append(f"- 机理：{m.description}")
        out.append(f"- 路径：{m.pathway}")
        out.extend(_diagram_lines(m, (assets or {}).get(m.key)))
        out.append("- 抑制策略：")
        out.extend(_bullets(m.suppression, "  "))
        if m.references:
            out.append(f"- 来源文献（{'已核实' if m.references_verified else '待核实'}）：")
            out.extend(_bullets(m.references, "  "))
            if m.verification_note:
                out.append(f"- 核实说明：{m.verification_note}")
        else:
            out.append("- 来源文献：待补（进入人工标注队列）")
        lit_lines = _literature_lines(report, mech_key=m.key)
        if lit_lines:
            out.append("- 文献要点（草稿—待人工核对；已人工核对须经 manual.yaml 签署）：")
            out.extend(_bullets(lit_lines, "  "))
        out.append("")

    coverage = _load_rules("mechanisms").get("residue_mechanism_coverage") or []
    if coverage:
        out.append(f"### 残基特征机理覆盖（{len(coverage)} 种天然氨基酸）")
        out.append("")
        out.append("惰性侧链残基显式标「无特征侧链副反应」，仅一般偶联/消旋/疏水风险，不编造特征机理。")
        out.append("")
        out.append("| 残基 | 名称 | 特征机理 | 说明 |")
        out.append("| --- | --- | --- | --- |")
        for c in coverage:
            keys = c.get("characteristic") or []
            mech_cell = "、".join(keys) if keys else "（无特征侧链副反应）"
            out.append(f"| {c.get('residue', '')} | {c.get('name', '')} | {mech_cell} | {c.get('note', '')} |")
        out.append("")

    # 6 性质预测（适用域）
    out.append("## 6. 性质预测（适用域）")
    out.append("")
    if report.properties.external_model:
        out.append(f"外部模型：{report.properties.external_model}")
        out.append("")
    out.append("| 性质 | 结果 | 状态 | 适用域/边界 |")
    out.append("| --- | --- | --- | --- |")
    for item in report.properties.items:
        note = f"（{item.note}）" if item.note else ""
        value = f"{item.value}{note}".replace("|", "\\|")
        applicability = item.applicability.replace("|", "\\|")
        out.append(f"| {item.label} | {value} | {item.status} | {applicability} |")
    out.append("")
    if report.properties.gaps:
        out.append("**未接入/待补数据**")
        out.append("")
        out.extend(_bullets(report.properties.gaps))
        out.append("")
    if report.properties.source_note:
        out.append(f"> {report.properties.source_note}")
        out.append("")

    # 7 人工填写
    out.append("## 7. 人工填写记录")
    out.append("")
    if not report.manual_entries:
        out.append("本次分析未合入人工填写内容。")
        out.append("")
    else:
        out.append("| 目标 | 键 | 字段 | 值 | 填写人 | 日期 | 备注 |")
        out.append("| --- | --- | --- | --- | --- | --- | --- |")
        for e in report.manual_entries:
            out.append(
                f"| {e.target} | {e.key} | {e.field} | {e.value} | {e.author} | {e.date} | {e.note} |"
            )
        out.append("")

    # 8 汇总
    counts = report.counts()
    out.append("## 8. 汇总")
    out.append("")
    out.append(f"- 风险项：{counts['risk_count']}")
    out.append(f"- 策略候选：{counts['strategy_count']}")
    out.append(f"- 维度覆盖：{counts['dimension_count']} 维（全部覆盖）")
    out.append(f"- 等级为「未知」的维度：{counts['unknown_count']}")
    out.append(f"- 待验证项：{counts['to_verify_count']}")
    out.append(f"- 报告版本：v{report.report_version}" + (f"（取代 {report.supersedes}）" if report.supersedes else ""))
    out.append("")

    unknown_dims = [d.name for d in report.dimensions if d.level is Level.UNKNOWN]
    if unknown_dims:
        out.append("**等级为「未知—待验证」的维度**：" + "、".join(unknown_dims))
        out.append("")

    return "\n".join(out)


def render_json(report: Report, assets: dict[str, str] | None = None) -> dict:
    data = report.to_dict()
    assets = assets or {}
    for mech in data.get("mechanisms", []):
        source = mech.pop("diagram_file", "")
        caption = mech.pop("diagram_caption", "")
        reviewed = mech.pop("diagram_reviewed", False)
        reviewed_by = mech.pop("diagram_reviewed_by", "")
        reviewed_on = mech.pop("diagram_reviewed_on", "")
        note = mech.pop("diagram_note", "")
        if source:
            mech["diagram"] = {
                "file": assets.get(mech["key"], f"pepsynth/rules/{source}"),
                "source": f"pepsynth/rules/{source}",
                "caption": caption,
                "reviewed": reviewed,
                "reviewed_by": reviewed_by,
                "reviewed_on": reviewed_on,
                "note": note,
            }
        else:
            mech["diagram"] = None
    structure = data.get("structure")
    if isinstance(structure, dict):
        svg = structure.pop("svg", "")
        sdf = structure.pop("sdf", "")
        structure.pop("molblock", "")
        structure["file"] = (
            assets.get("structure") if structure.get("status") == "已渲染" and svg else None
        )
        conformer = structure.get("conformer")
        sdf_ok = (
            structure.get("status") == "已渲染"
            and bool(sdf)
            and isinstance(conformer, dict)
            and conformer.get("status") == "已生成"
        )
        structure["sdf_file"] = assets.get("structure_sdf") if sdf_ok else None
    return data
