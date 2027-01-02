# 文献要点库（`pepsynth/rules/literature.yaml`）设计（已实施 2027-01-02）

> 状态：已实施（v1）。本文件为设计与验收说明；数据文件位于 `pepsynth/rules/literature.yaml`（`literature@2027-01-02.1`）。

## 1. 目标与原则

- 把规则库现有文献从「书目引用」升级为**可操作要点 + 条件 + 适用范围**，报告按实际触发的风险/机理给出对应文献要点。
- 结构化与自由文本**混合**：
  - `points[].conditions` 是**结构化 dict**（键必须在 `condition_keys` 白名单内：`sequence_context / resin / linker / protection / coupling_reagent / base / additive / acid / cleavage / solvent / temperature / time / stage`）——只填文献明确给出的条件，未提及留空 `{}`，不推测；
  - `points[].text`（一句话自写中文摘要）与 `points[].scope`（适用范围/边界）是自由文本。
- 两层核验分开：`status.metadata_verified`（书目元数据 Crossref/PubMed 已核）≠ `status.content_reviewed`（要点是否对照原文核对）。**初始全部 `content_reviewed: false`**（要点由现有规则库 pathway/references 注释回填，AI 整理草稿，待 Ian 对照原文签署）。
- 不摘录原文段落/图/表；仅存自写摘要与书目。`anchors` 只指 `docs/literature/yang2016_side_reactions_toc.yaml` 的章节/PDF 页作交叉核对，不表示该书是原文献出处。

## 2. Schema

```yaml
version: "2027-01-02.1"
condition_keys: [sequence_context, resin, linker, protection, coupling_reagent, base, additive, acid, cleavage, solvent, temperature, time, stage]
entries:
  - id: LIT-ASP-02                     # 稳定唯一，LIT-<主题>-NN
    citation: "Michels T et al. (2012) ... Organic Letters."
    doi: "10.1021/ol3007925"           # 必填，与 mechanisms.yaml 已核 DOI 一致
    pmid: "23025410"                   # 可选；无记录写说明；书章写「不适用（专著章节）」
    kind: primary                      # primary | review | book_chapter | patent | dataset
    points:
      - text: "在哌啶 Fmoc 脱除液中加入少量有机酸可显著抑制 aspartimide，且效果与酸强度几乎无关。"
        conditions: {base: 哌啶, additive: 少量有机酸}
        scope: "Fmoc-SPPS 抑制策略"
    applies_to: {mechanisms: [aspartimide], risks: [RSK-SID-01, RSK-SID-02, RSK-SID-03], residues: [Asp]}
    anchors: [{book: yang2016, sections: ["6.1.2"], pdf_pages: [129], note: "相关章节（交叉核对，非原文出处）"}]
    status:
      metadata_verified: true
      metadata_verified_on: "2026-12-29"
      content_reviewed: false
      content_reviewed_by: ""
      content_reviewed_on: ""
      draft_source: "规则库 mechanisms.yaml 的 pathway/description 与 references 注释回填（AI 整理草稿，待 Ian 对照原文核对并签署）"
```

## 3. 覆盖（35 条唯一 DOI，覆盖机理库 38 处引用）

- 10 个机理的 references 共 38 条引用，去重后 35 条唯一 DOI（Martinez 1979、Beck-Sickinger 1991、Stierandová 1994 各被 2 个机理共享，合并为一条、`applies_to` 多挂）。
- 每机理条数：aspartimide 4、diketopiperazine 3、pyroglutamate 3、racemization 4、oxidation 3、arg_sulfonyl_transfer 4、acyl_migration 5、asn_succinimide 3、lys_acylation 2、tyr_acylation 4（共享条目计入两处）。
- 测试 `tests/test_literature.py::test_literature_covers_all_mechanism_references` 锁定「机理库 DOI 集合 == literature DOI 集合」。

## 4. 接入点（已实施）

| 位置 | 行为 |
| --- | --- |
| `rules/loader.py` | `_FILES` 加 `literature` → `rules_version` 以 ` / literature@2027-01-02.1` 结尾；`literature_entries()`；`validate_cross_links()` 校验 id/doi/points/`applies_to` 引用闭合 |
| `report.py` | 每个触发的风险（第 2 节）与机理（第 5 节）下追加「文献要点」；每条显示 `id [状态] citation：要点；条件：k=v；范围：…`；状态为 `草稿—待人工核对` 或 `已人工核对（签署人，日期）` |
| `store.py` | `MANUAL_TARGETS` 加 `literature`；`build_manual_entry` 对 `target=literature` 强制 `field=content_reviewed` 且 `author/note` 必填 |
| `pipeline.py` | `apply_manual` 识别 `target=literature`（key 为存在的文献 id）并计入 `manual_entries`（第 7 节留痕）；不改写 `literature.yaml` |
| `desktop_server.py` | `/api/evidence` 新增 `literature` 分节（35 条，`sign_target=literature`，fields 含 要点/条件/范围/关联机理/关联风险/原文锚点，`verified` = `content_reviewed`）；`/api/annotate` 复用同一校验 |
| `web/app/evidence.js` | 签署表单对 `literature` 固定 `content_reviewed`（`SIGN_FIELDS`），placeholder 适配 |
| `cli.py` | `annotate --target literature --key LIT-… --field content_reviewed --value … --author … --note …` |

## 5. 验证

- `pytest`：**568 passed, 1 skipped**（新增 `tests/test_literature.py` 9 项 + `tests/test_desktop.py` 签署/证据库同步）；loader `validate_cross_links` 强制 `conditions` 为结构化字典且键属于 `condition_keys` 白名单、`scope` 非空（非法条件键即拒）。
- `/api/evidence`：10 个分节 161 条，其中 6 个可签署分节共 123 条（新增 literature 35 条）。
- 报告 `analyze NGKY`：`LIT-ASN-01` 等对应条目以「草稿—待人工核对」出现并带结构化条件；签署 `LIT-ASN-01` 后该条翻「已人工核对（Ian，2027-01-02）」，其余仍草稿；未触发的 aspartimide 对应条目（LIT-ASP-*）不出现。
