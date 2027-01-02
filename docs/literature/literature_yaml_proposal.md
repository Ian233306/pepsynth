# `literature.yaml` 草案：schema 与 20 条样例（待确认后实施）

> 目的：把规则库现有文献从「书目引用」升级为**可操作的文献要点 + 条件**，让报告能按实际触发的风险给出「具体情况」的文献依据。
> 本目录的 `literature.sample.yaml` 是**草案**（未接入 `pepsynth/rules/`、未改代码/测试），先请确认 schema 与样例。

## 1. Schema（每条文献一条 entry）

```yaml
- id: LIT-ASP-02                    # 稳定唯一；LIT-<主题>-NN
  citation: "Michels T et al. (2012) ... Organic Letters."
  doi: "10.1021/ol3007925"          # 必填；与 mechanisms.yaml 已核 DOI 一致
  pmid: "23025410"                  # 可选；无记录写「无 PMID（检索来源+日期）」；书章写「不适用（专著章节）」
  kind: primary                     # primary | review | book_chapter | patent | dataset
  points:                           # 要点列表（自写中文，不抄原文；每条一句）
    - text: "在哌啶 Fmoc 脱除液中加入少量有机酸可显著抑制 aspartimide，且效果与酸强度几乎无关。"
      conditions: "哌啶 Fmoc 脱除液 + 少量有机酸"   # 文献明确给出的条件；无则留空
      scope: "Fmoc-SPPS 抑制策略"                  # 适用范围 / 边界
  applies_to:                       # 绑定现行规则 id（校验引用闭合）
    mechanisms: [aspartimide]
    risks: [RSK-SID-01, RSK-SID-02, RSK-SID-03]
    residues: [Asp]
  anchors:                          # 可选：参考书交叉定位（人工核对用，不是原文献出处）
    - book: yang2016
      sections: ["6.1.2"]
      pdf_pages: [129]
      note: "相关章节（交叉核对）"
  status:
    metadata_verified: true         # 书目元数据已 Crossref/PubMed 核对
    metadata_verified_on: "2026-12-29"
    content_reviewed: false         # 要点内容待 Ian 对照原文核对并签署
    content_reviewed_by: ""
    content_reviewed_on: ""
    draft_source: "规则库 pathway/注释回填（AI 整理草稿，待 Ian 对照原文）"
```

设计要点：
- **两层核验分开**：`metadata_verified`（现有 38 条已做过）≠ `content_reviewed`（要点是否有原文依据）。未签署前报告只标「文献要点（草稿，待人工核对）」，**不进结论**。
- `conditions` / `scope` 是「具体情况分析」的核心：报告按触发的 `risks` / `mechanisms` / 序列残基筛出对应 `points`，把条件与适用范围一起展示。
- `anchors` 只做交叉核对定位；节号/PDF 页来自 `docs/literature/yang2016_side_reactions_toc.yaml`（已逐条回验）。
- 版权：只存自写摘要与书目，不存原文段落/图片。

## 2. 样例覆盖（20 条，全部取自现有 10 个机理的 38 条已核验文献）

| 机理 | 样例 entry | 要点/条件示例 |
| --- | --- | --- |
| aspartimide | LIT-ASP-01 Kong 2025（综述）、LIT-ASP-02 Michels 2012、LIT-ASP-03 Lauer 1995 | 哌啶脱保护液 + 少量有机酸抑制；序列依赖（Asp-Gly/Asp-Ser 易感） |
| diketopiperazine | LIT-DKP-01 Yang 2022、LIT-DKP-02 Wang 2022 | 2% DBU/5% 哌嗪/NMP 替代哌啶；Pro 在倒数第二位最易 DKP |
| pyroglutamate | LIT-PYR-01 DiMarchi 1982、LIT-PYR-02 Orlowska 1987 | 弱酸催化 N 端 Gln 环化；序列依赖 |
| racemization | LIT-RAC-01 Ye 2005、LIT-RAC-02 Palasek 2007 | DEPBT 低消旋；微波增强下需同时控消旋与 aspartimide |
| oxidation | LIT-OXI-01 Huang 1999、LIT-OXI-02 Nandhini 2023 | K/R/B 裂解液 15–55% Met 亚砜；TFA 裂解可伴 S-烷基化 |
| arg_sulfonyl_transfer | LIT-ARG-01 Stierandová 1994、LIT-ARG-02 Beck-Sickinger 1991 | Pmc→Trp 转移程度取决于残基间距；Arg 磺化原始报道 |
| acyl_migration | LIT-ACYL-01 Martinez 1979、LIT-ACYL-02 Carpino 2005 | active ester 偶联 O-酰化（His 肽更明显）；TFA 脱保护促 N→O 迁移 |
| asn_succinimide | LIT-ASN-01 Geiger & Clarke 1987、LIT-ASN-02 Clarke 1987 | 五元琥珀酰亚胺中间体；Asn-Gly 最易自发形成 |
| lys_acylation | LIT-LYS-01 Isidro-Llobet 2009 | Lys ε-NH2 保护与正交性；保护不当致酰化支化 |
| tyr_acylation | LIT-TYR-01 King 1990、LIT-TYR-02 Yang 2016 ch.3 | Reagent K（TFA/酚/水/苯硫甲醚/EDT）抑制烷基化；Tyr O-磺化框架 |

## 3. 确认后怎么接入（计划，未开始）

1. 文件迁到 `pepsynth/rules/literature.yaml`；`loader._FILES` 增加之，版本进入 `rules_version`（会改变现有断言，需要同步测试/README/桌面测试）。
2. `report.py`：在触发机理/风险的「证据」处按 `applies_to` 附「文献要点」；草稿带「草稿—待人工核对」标签，已核对显示「已核对（Ian，日期）」。
3. `/evidence/` 证据库新增 literature 分节；是否把 `content_reviewed` 纳入 `annotate` 签署（需确认）。
4. CLI：`python -m pepsynth literature [--id/--doi/--mechanism]` 查询。
5. 测试：id/DOI 唯一、`applies_to` 引用闭合、`content_reviewed` 与签署字段一致、`anchors.sections` 存在于 toc YAML。

## 4. 待确认

- schema 字段名与粒度是否 OK（尤其 `points[].conditions/scope` 用自由文本还是结构化字段）？
- 首版只做 20 条样例，还是把剩余 18 条一并补齐（共 38 条）？
- `content_reviewed` 是否接入 `/evidence/` 签署流程？
- 是否让 `literature@...` 进入 `rules_version`？
