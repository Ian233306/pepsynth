# docs/literature

参考书/文献的结构化索引：只存**事实性书目信息**与**自拟中文译名/摘要**，不含原文段落、机理图或表格数据；原文版权归原出版社。

| 文件 | 内容 |
| --- | --- |
| `yang2016_side_reactions_toc.yaml` | Yi Yang《Side Reactions in Peptide Synthesis》（Academic Press / Elsevier 与清华大学出版社，2016，ISBN 978-0-12-801009-9，书 DOI `10.1016/B978-0-12-801009-9`）的章/节/小节结构：14 章 + 127 个节/小节 + 3 个附录/索引项，含章节 DOI、PDF 顺序页码、中文译名，以及可直接对应的 pepsynth 风险/机理 id（如有）。 |

## 用途

- 作为后续 `pepsynth/rules/literature.yaml` 的章节/页定位锚：每节可用章节 DOI `10.1016/B978-0-12-801009-9.000NN-X` 与 PDF 页码引用。
- Appendix I（PDF p.322–345）是「按平均 Δmass 查修饰类型与拟议副反应方案」的速查表来源（`Average Δmass | Modification | Proposed side reaction scheme | References`）。
- `pepsynth` 字段只标「直接对应」现有 `sequence_risks.yaml` / `mechanisms.yaml` 的编号；未对应章节留空，不表示无关联。

## 生成与核对方式

- 该书 PDF 无书签、无目录页；用 PyMuPDF 读取文本层按字体提取：章标题 22pt Optima Bold、节/小节标题 11pt Optima Bold、章首页含 `http://dx.doi.org/10.1016/B978-0-12-801009-9.000NN-X`，提取结果 14 章 / 127 个节与小节 / 3 个附录与索引。
- **页码为 PDF 顺序页（1-based）**：前 5 页为封面/版权/目录缺失的过渡页（Preface 在 p.4–5），且部分扫描页无页眉页码导致漂移不固定（如 PDF p.6 = 书内印刷 p.1，PDF p.37 = 印刷 p.33）。引用时请统一用 PDF 页或章节 DOI，不要直接用书内印刷页码换算。
- 中文译名是本仓库自拟（便于检索），英文原题以 PDF 文本层为准。
