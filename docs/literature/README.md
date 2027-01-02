# docs/literature

参考书/文献的结构化索引与文献要点库说明：只存**事实性书目信息**与**自拟中文译名/摘要**，不含原文段落、机理图或表格数据；原文版权归原出版社。

| 文件 | 内容 |
| --- | --- |
| `pepsynth/rules/literature.yaml`（数据在 rules/，此处说明） | **文献要点库** `literature@2027-01-02.1`：35 条唯一 DOI（覆盖机理库 38 处已核验引用），每条含 id/citation/doi/pmid/kind、points（自写要点 text + 结构化 conditions + scope）、applies_to（mechanisms/risks/residues）、可选 yang2016 anchors、status（metadata_verified 与 content_reviewed 分开；初始 content_reviewed 全 false） |
| `yang2016_side_reactions_toc.yaml` | Yi Yang《Side Reactions in Peptide Synthesis》（Academic Press / Elsevier 与清华大学出版社，2016，ISBN 978-0-12-801009-9，书 DOI `10.1016/B978-0-12-801009-9`）的章/节/小节结构：14 章 + 127 个节/小节 + 3 个附录/索引项，含章节 DOI、PDF 顺序页码、中文译名，以及可直接对应的 pepsynth 风险/机理 id（如有）。 |
| `literature_yaml_proposal.md` | 文献要点库的 schema、覆盖、接入点与验证（已实施 2027-01-02）。 |

## 用途

- 报告第 2 节（每个风险）与第 5 节（每个机理）下按 `applies_to` 展示对应文献要点（`草稿—待人工核对` / 已人工核对（签署人，日期））。
- `/evidence/` 证据库新增「文献要点库」分节，可用「人工签署」表单签署（`target=literature`、`field=content_reviewed`、author/note 必填），或 CLI：`python -m pepsynth annotate --target literature --key LIT-ASP-02 --field content_reviewed --value "…" --author Ian --note "SRC 6.1.2 p.129"`。签署只追加 `manual.yaml`，不改写 `literature.yaml`。
- `anchors` 指向 `yang2016_side_reactions_toc.yaml` 的章节/PDF 页作人工交叉核对（不是原文献出处）。
- Appendix I（PDF p.322–345）是「按平均 Δmass 查修饰类型与拟议副反应方案」的速查表来源。

## 生成与核对方式

- 该书 PDF 无书签、无目录页；用 PyMuPDF 读取文本层按字体提取：章标题 22pt Optima Bold、节/小节标题 11pt Optima Bold、章首页含 `http://dx.doi.org/10.1016/B978-0-12-801009-9.000NN-X`，提取结果 14 章 / 127 个节与小节 / 3 个附录与索引。
- **页码为 PDF 顺序页（1-based）**：前 5 页为封面/版权/前言（Preface p.4–5），且部分扫描页无页眉页码导致漂移不固定（如 PDF p.6 = 书内印刷 p.1，PDF p.37 = 印刷 p.33）。引用时请统一用 PDF 页或章节 DOI。
- 中文译名是本仓库自拟（便于检索），英文原题以 PDF 文本层为准。
