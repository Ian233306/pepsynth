# 机理电子流示意图 · 人工复核清单

> 清单版本：`review-checklist@2026-12-31.1`
> 对应规则库：`mechanisms@2026-12-29.1`（10 条机理 / 10 张 SVG：10 张均已人工复核：首批 7 张，2026-12-29 新增 asn_succinimide / lys_acylation / tyr_acylation 3 张于 2026-12-31 经 Ian 复核签署 `reviewed: true` / `reviewed_by: Ian` / `reviewed_on: 2026-12-31`）
> 2026-12-29 补齐剩余氨基酸特征机理批次：新增 Asn 琥珀酰亚胺化/脱酰胺（asn_succinimide，文献 Geiger 1987 / Clarke 1987 / Patel 1990，Crossref 核验）、Lys ε-氨基酰化/支化（lys_acylation，Isidro-Llobet 2009 / Aguilar 2024）、Tyr 酚氧 O-酰化/裂解烷基化/O-磺化（tyr_acylation，King 1990 / Fields 1990 / Guy 1997 / Martinez 1979 / Yang Yi 2016 书章 / Beck-Sickinger 1991；磺化核验结论：酚环 C-磺化非裂解副反应、无专门原始文献，裂解相关为酚 O-磺化硫酸酯 +80 Da，框架 Yang Yi 2016、上游 Arg 磺酰基 Beck-Sickinger 1991，图中 O-磺化见 pathway 未单独绘）。3 张新图按 §0.2 步骤于 2026-12-31 经 Ian 逐张复核（对照 pathway/文献核对物种与电子流），结论均通过并签署 `reviewed: true` / `reviewed_by: Ian` / `reviewed_on: 2026-12-31`。另新增 `residue_mechanism_coverage` 全 20 残基覆盖表（参考表，非图）：Gly/Ala/Val/Leu/Ile/Phe 侧链惰性显式标「无特征侧链副反应」，不编造机理。原 7 条机理图文与签署状态本批次未改动。
> 历史状态（2026-12-29）——补齐剩余氨基酸特征机理：新增 asn_succinimide / lys_acylation / tyr_acylation 3 张图（草稿 `reviewed: false`，待 Ian 按 §3.8~3.10 逐项复核签署）；复审 M-01（Tyr ② tBu 间位→对位）、M-03（Lys/Tyr 文字重叠重排）、M-05（Stierandová 1994 补入 references、页脚改「O-磺化未单独绘」）已修；§0.1 10 张、§1 总览 10 行、§4 文献汇总 38 条、G3/§0.4 版本号已同步；首批 7 张已复核状态不变。历史状态：2026-12-18——第三轮审查（2026-12-17）修正 6 条机理图文后，6 张图已回退为草稿（`reviewed: false`，待人工重新复核）；`diketopiperazine` 图文未改动，维持 2026-12-13 人工复核（Ian，2026-12-13，`reviewed: true`，仅同步 SVG 页脚版本号）。2026-12-13 的签署历史保留在本文档各图「签署」表与 §6.1，并注明回退留痕。同日第四轮复审（F-10~F-14）后状态不变：6 张草稿仍为 `reviewed: false`，`diketopiperazine` 沿用 2026-12-13 签署；机理库升至 `mechanisms@2026-12-17.2`（aspartimide 开环产物、pyroglutamate 条件分写、oxidation 文献注释修正），报告资产改按版本隔离写入 `assets/v{N}/`。同日第五轮人工复核（2026-12-17）：Ian 逐张复核 6 张草稿图（含第四轮 F-11/F-12/F-13 新表述与对应 SVG 底注），结论全部通过，已按 0.4 签署 `reviewed: true` / `reviewed_by: Ian` / `reviewed_on: 2026-12-17`，SVG 副标题与页脚改为「已复核（Ian，2026-12-17）」；仅改签署标记与页脚状态，未改图文，按 0.5 不升 `mechanisms` 版本（仍为 `mechanisms@2026-12-17.2`）。本轮勾选的是图文与清单项的人工确认；各图「文献核对」表与 §4 汇总按本轮指定仍标「未核对」，原文逐篇核验留待后续。同日第六轮独立复核（《六张机理图独立复核-2026-12-17.md》F-17~F-21）：pyroglutamate、racemization、oxidation、acyl_migration、arg_sulfonyl_transfer 五张图存在结构与电子流问题并已修正；按 0.5 升 `mechanisms` 版本至 `2026-12-17.3`，这 5 张 `reviewed` 回退为 false、复核人/日期清空、SVG 副标题与页脚改回「草稿—待人工复核」，待人工重新复核；aspartimide（图文未改）与 diketopiperazine 的签署保持不变。本轮未改动任何文献核对结论。2026-12-18 第七轮复审（《第七轮复审-2026-12-18.md》F-23）：pyroglutamate 左侧 N 端 Gln 侧链只画了一个 CH₂（画成 Asn 侧链，与右侧产物五元环的两个环 CH₂ 不一致），已在 Cα 与侧链羰基之间补第二个 CH₂（侧链改为 `CH₂–CH₂–C(=O)NH₂`）并调整箭头①与 CH₂/O/NH₂ 标签位置；按 0.5 升 `mechanisms` 版本至 `2026-12-17.4`，该图仍为 `reviewed: false`、复核人/日期为空、SVG 副标题与页脚保持「草稿—待人工复核」，待人工重新复核；其余 6 张的签署状态与图文均未改动。本轮未改动任何文献核对结论。2026-12-18 第八轮修复（F-24）：pyroglutamate 原图在同一底物结构上同时画 ② `C=O π → O`（加成）与 ③ `O⁻ → C`（消除回推）两条方向相反的箭头并叠加 ④ `C–N σ → NH₂⁻`，仅靠图下「加成与消除两步合并示意」说明；已改为三段式——底物（①② 加成）→ 四面体中间体（该 C 明确连 `O⁻`、`NH₂`、Nα 与侧链 CH₂；③④ 消除）→ 产物，两段之间以灰色虚线反应箭头标注「加成」「消除」，图例分两列并删除「两步合并示意」说明；画布由 760×440 调整为 1080×470。按 0.5 升 `mechanisms` 版本至 `2026-12-17.5`，该图仍为 `reviewed: false`、复核人/日期为空、SVG 副标题与页脚保持「草稿—待人工复核」，待人工重新复核；其余 6 张的签署状态与图文均未改动。本轮未改动任何文献核对结论。2026-12-19 第九轮修复（F-25~F-27，据《文献内容核对-2026-12-19.md》）：arg_sulfonyl_transfer 的 Trp 修饰位点由「吲哚氮」更正为吲哚 C2（2-位）磺酰化（Trp(2-Pmc) 型 2-磺酰基吲哚、N–H 保留；Haug 2002，DOI 10.1002/psc.404），标题/caption/箭头①/产物与证据行改写并补 Haug 2002 文献；acyl_migration 仅更正 YAML 文献注释（Fischer 1991 按原文结论改写为 Thr 侧链未保护可行性研究，新增 Martinez 1979 与 Carpino 2005），图形未改。按 0.5 升 `mechanisms` 版本至 `2026-12-17.6`，arg_sulfonyl_transfer 与 acyl_migration 仍为 `reviewed: false`（复核人/日期为空）、SVG 副标题与页脚保持「草稿—待人工复核」，其余 5 张的签署状态与图文均未改动；原 23 条文献核对结论分布不变（2 条「已核对」、21 条「未核对」），新增 3 条元数据已核。 2026-12-19 第十轮复审（《第十轮复审-2026-12-19.md》F-28）：arg_sulfonyl_transfer.svg 右侧稠合环原为四元环（共享边 (598,218)-(590,268) 外仅 2 个顶点 (638,238)、(630,285)），已补 2 个碳顶点扩为苯六元环（共享边外依次 (645,200)、(684,232)、(676,282)、(629,300)），吲哚 = 吡咯五元环 + 苯六元环稠合，C2 (555,200)/N–H (520,230)/箭头①位置不变；按 0.5 升 `mechanisms` 版本至 `2026-12-17.7`，该图仍为 `reviewed: false`（复核人/日期为空）、SVG 副标题与页脚保持「草稿—待人工复核」，其余 6 张的签署状态与图文均未改动。 2026-12-20 第十一轮复审（《第十一轮复审-2026-12-20.md》F-29）：arg_sulfonyl_transfer.svg 吲哚稠合位置/标注错误——苯环共享边 (598,218)-(590,268) 位于原标注 C2 (555,200) 的紧邻（共享边为 C3–C3a），N (520,230) 未直连共享碳，骨架不是吲哚；已保持骨架与苯环共享边不变，仅改标注/箭头（N–H 标签移至 (532,270) 作 N1、C2 标签移至 (520,230)、箭头①起点改为 (520,230)），五元环为 N1–C2–C3–C3a–C7a 正确吲哚顺序；按 0.5 升 `mechanisms` 版本至 `2026-12-17.8`，该图仍为 `reviewed: false`（复核人/日期为空）、SVG 副标题与页脚保持「草稿—待人工复核」，其余 6 张的签署状态与图文均未改动。 2026-12-20 第十二轮人工复核签署：经复核人 Ian 确认，arg_sulfonyl_transfer（覆盖 F-25/F-28/F-29 修正）与 acyl_migration（F-26/F-27 文献注释）通过并签署 `reviewed: true` / `reviewed_by: Ian` / `reviewed_on: 2026-12-20`；仅改签署标记与页脚状态，未改图文，按 0.5 不升 `mechanisms` 版本（仍 `2026-12-17.8`）；当前 4 张已复核（aspartimide、diketopiperazine、arg_sulfonyl_transfer、acyl_migration）、3 张草稿（pyroglutamate、racemization、oxidation）。 2026-12-20 第十三轮修复（F-30）：racemization.svg 箭头①压过 R¹ 标签（低），已保持箭头①路径不变、将 R¹ 标签下移至键端左下方 (146,252)，按 0.5 升 `mechanisms` 版本至 `2026-12-17.9`；racemization 仍为 `reviewed: false`（复核人/日期为空）、SVG 副标题与页脚保持「草稿—待人工复核」；pyroglutamate 与 oxidation 经第十三轮复审通过但本轮未签署，三张草稿分布不变。 2026-12-20 三张草稿图人工复核签署：经复核人 Ian 确认，pyroglutamate（覆盖 F-17/F-23/F-24 修正）、racemization（F-18/F-30 修正）、oxidation（F-19 修正）通过并签署 `reviewed: true` / `reviewed_by: Ian` / `reviewed_on: 2026-12-20`；仅改签署标记与页脚状态，未改图文，按 0.5 不升 `mechanisms` 版本（仍 `2026-12-17.10`）；至此 7 张图全部已人工复核。
> 状态补充（2026-12-30，复审第 2 回 M-06）：§2 G1–G15 的 `[x]` 勾选范围已显式注明**仅覆盖首批 7 张已复核图**；§3.8 / §3.9 / §3.10 各补「通用项确认（G1–G15）」勾选区，全部 `[ ]` 未预勾，待 Ian 按 §0.2 逐项勾选；§0.2 步骤 3 已写明草稿图在各自 §3.x 勾选通用项。当时三张新图仍为草稿 `reviewed: false`，未代签；清单版本升 `review-checklist@2026-12-30.1`。该状态已由 2026-12-31 人工复核签署更新（见下一行）。
> 状态截止（2026-12-31）——新增三张机理图人工复核签署：Ian 按 §3.8–3.10 逐项复核 asn_succinimide / lys_acylation / tyr_acylation，结论均通过，签署 reviewed: true / reviewed_by: Ian / reviewed_on: 2026-12-31；三张 SVG 副标题与页脚改「已复核（Ian，2026-12-31）」，§3.8–3.10 通用项与专项项全部勾选；仅改签署标记与页脚，未改图文/文献/pathway，按 0.5 不升 mechanisms 版本（仍 mechanisms@2026-12-29.1）；至此 10/10 已人工复核。
> 底稿说明：本清单引用的《…复审/修复/签署…》文档为开发过程本地底稿，未随公开仓库发布，名称仅用于追溯。
> 定位：本清单是复核工作底稿，不是结论。未复核图在报告中标注「草稿—待人工复核」；已复核图标注「已人工复核（复核人，日期）」。2026-12-17 第五轮人工复核后 7 张图曾均为已复核（6 张由 Ian 于 2026-12-17 签署，`diketopiperazine` 沿用 Ian / 2026-12-13 签署）；同日第六轮改图后当前为 2 张已复核（aspartimide Ian / 2026-12-17、diketopiperazine Ian / 2026-12-13）、5 张草稿（pyroglutamate、racemization、oxidation、arg_sulfonyl_transfer、acyl_migration，因 F-17~F-21 修正回退，待人工重新复核；其中 pyroglutamate 于 2026-12-18 第七轮 F-23、第八轮 F-24 两次改图，仍为草稿；arg_sulfonyl_transfer 于 2026-12-19 第九轮 F-25 与第十轮 F-28 两次改图并于 2026-12-20 第十一轮 F-29 修正吲哚标注（图形骨架未再改）、acyl_migration 于第九轮仅更正文献注释（图形未改），均仍为草稿）；签署信息由复核人本人提供，本清单不代签。 2026-12-20 第十二轮人工复核签署后：当前 4 张已复核（aspartimide Ian / 2026-12-17、diketopiperazine Ian / 2026-12-13、arg_sulfonyl_transfer 与 acyl_migration Ian / 2026-12-20）、3 张草稿（pyroglutamate、racemization、oxidation）。2026-12-20 第十三轮修复（F-30）落地后：分布不变，仍 4 张已复核、3 张草稿；pyroglutamate、oxidation 经第十三轮复审通过（待签署），racemization 待 F-30 修复确认后签署。 2026-12-20 三张草稿图签署后：7 张图全部已复核（aspartimide Ian / 2026-12-17、diketopiperazine Ian / 2026-12-13、arg_sulfonyl_transfer、acyl_migration、pyroglutamate、racemization、oxidation 均 Ian / 2026-12-20）；无草稿图。

## 0. 使用说明

### 0.1 复核对象

| 对象 | 位置 | 作用 |
| --- | --- | --- |
| 机理文本 / 文献 | [`../mechanisms.yaml`](../mechanisms.yaml) | pathway、抑制策略、参考文献、`diagram.reviewed` 门控 |
| 静态示意图 | `./*.svg`（10 张：10 张均已人工复核；2026-12-29 新增 3 张于 2026-12-31 经 Ian 复核签署） | 人工预置电子流；运行时只复制，不生成、不修改箭头 |
| 风险规则 | [`../sequence_risks.yaml`](../sequence_risks.yaml) | `related_risks` 的反向引用（`mechanism_keys`） |
| 工业维度 | [`../dimensions.yaml`](../dimensions.yaml) | `related_dimensions` 的合法性 |
| 报告渲染 | [`../../report.py`](../../report.py) | 草稿/已复核标签、图片链接、资产复制 |
| 测试 | [`../../../tests/test_diagrams.py`](../../../tests/test_diagrams.py) | SVG 解析、页脚、报告标签、资产复制 |

### 0.2 单张复核步骤

1. 在浏览器打开 SVG（100% 与 50% 缩放各看一遍），对照本清单「图内已绘」核对物种。
2. 阅读 `mechanisms.yaml` 中该条的 `description` / `pathway` / `suppression` / `references`。
3. 逐项勾选通用项与该图专项项：首批 7 张已复核图的通用项结论记在第 2 节；2026-12-29 新增 3 张的通用项已在各自 §3.x 的「通用项确认（G1–G15）」区于 2026-12-31 由 Ian 逐项勾选，不回写第 2 节的 `[x]`。
4. 至少抽查 1 篇原始文献（优先 PMID 已核实条目）；核对「文献结论是否支撑图中这一步」，而不只是 DOI 是否存在。
5. 在签署表填写结论；未通过不要改 `reviewed`。

### 0.3 结论口径

| 结论 | 含义 | 后续动作 |
| --- | --- | --- |
| 通过 | 图、文本、文献一致，无实质错误 | 按 0.4 落地 |
| 修改后通过 | 存在需改的箭头/标签/文字，但机理方向正确 | 记录问题 → 改图/改文 → 重新复核该图 |
| 退回 | 关键机理方向或中间体错误 | 保持 `reviewed: false`；重画后重新走本清单 |

### 0.4 复核通过后的落地步骤

1. `mechanisms.yaml` 的 `diagram` 块写入：

   ```yaml
   reviewed: true
   reviewed_by: "复核人"
   reviewed_on: "YYYY-MM-DD"
   ```

   保留 `note`，不要删除。

2. SVG 页脚：把 `草稿—待人工复核` 改为 `已复核（复核人，YYYY-MM-DD）`。
3. 同步测试：`tests/test_diagrams.py` 按图维护状态——`reviewed: true` 的图必须含「已复核（复核人，日期）」且不含草稿字样，`reviewed: false` 的图保留「草稿—待人工复核」；版本断言：首批 7 张已复核图页脚 `mechanisms@2026-12-17.10`，2026-12-29 新增 3 张已复核图页脚 `mechanisms@2026-12-29.1`（`test_new_batch_diagrams_are_signed`）。
4. 回归：
   - `python -m pytest tests/test_diagrams.py -q`
   - `python -m pytest -q`
   - `python -m pepsynth analyze "<能触发该机理的序列>" --stdout`（如 aspartimide 用 `DG`），确认报告的「电子流示意图」一节标签已翻转。
   - 保存一份报告，确认 `out/.../assets/v{N}/*.svg`（按报告版本隔离）复制与 Markdown 图片链接正常。
5. 更新本清单第 1 节状态表与文首状态。
6. 提交时把 YAML + SVG + 测试 + 本清单放在同一个 commit，避免版本脱节。

### 0.5 版本策略

- 只改 `reviewed` / `reviewed_by` / `reviewed_on` 与页脚状态：不升 `mechanisms` 版本。
- 改 pathway、抑制策略、文献或图形内容：升版本号，并同步全部 SVG 页脚、`tests/test_diagrams.py`、README 中出现的版本值。
- 任何已签字的图再次改图，必须把 `reviewed` 重置为 `false` 并重新复核。

## 1. 总览

| # | 机理 key | 名称 | SVG | 触发基序 | 关联风险 | `reviewed` | 复核人/日期 | 结论 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `aspartimide` | 天冬氨酸酰亚胺 | [aspartimide.svg](./aspartimide.svg) | Asp-Gly / Asp-Ser / Asp-Ala / Asp-Asn / Asp-Thr / Asp-Pro（待核实） | RSK-SID-01/02/03 | true | Ian / 2026-12-17 | 通过（第五轮人工复核：F-1 修正与第四轮 F-11 开环产物新表述均确认无误；文献核对表仍标「未核对」） |
| 2 | `diketopiperazine` | 二酮哌嗪（DKP） | [diketopiperazine.svg](./diketopiperazine.svg) | 倒数第二位 Pro / C 端 Pro（待核实）/ 二肽树脂阶段 / N-甲基化或环状仲胺 | RSK-SID-04、RSK-NNA-03 | true | Ian / 2026-12-13 | 通过（2026-12-13 签署沿用；本次未改图文，仅同步 SVG 页脚版本号） |
| 3 | `pyroglutamate` | 焦谷氨酸 | [pyroglutamate.svg](./pyroglutamate.svg) | N 端 Gln / N 端 Glu | RSK-SID-05/06 | true | Ian / 2026-12-20 | 第六轮改图回退（F-17：肽链连接误画为酯键、产物缺 α-羰基酰胺、电子流缺 O⁻→C 回推）；第七轮 F-23 补第二个 CH₂、第八轮 F-24 拆为三段（底物 → 四面体中间体 → 产物）后仍为草稿，待人工重新复核；2026-12-20 三张草稿图人工复核（Ian）通过并签署 |
| 4 | `racemization` | 偶联活化与消旋 | [racemization.svg](./racemization.svg) | His / Cys / 活化中间体 / 高温或强碱 | RSK-RAC-01/02 | true | Ian / 2026-12-20 | 第六轮改图回退（F-18：底物/烯醇缺 N 取代基、烯醇保留 α-H、缺 OAr、H⁺ 箭头指向羰基碳、电子流标注错误），待人工重新复核；2026-12-20 第十三轮复审发现 F-30（低，箭头①压过 R¹ 标签）并已修复（R¹ 标签下移至 (146,252)，箭头①不变），仍为草稿待签署；2026-12-20 三张草稿图人工复核（Ian）通过并签署 |
| 5 | `oxidation` | 氧化与二聚 | [oxidation.svg](./oxidation.svg) | Met / Trp / Cys | RSK-OXI-01/02/03 | true | Ian / 2026-12-20 | 第六轮改图回退（F-19：S 不在键交点、缺第一步反应箭头与第二次 [O]、Cys 缺 S–H 键线、硫自由基未注明从略），待人工重新复核；2026-12-20 三张草稿图人工复核（Ian）通过并签署 |
| 6 | `arg_sulfonyl_transfer` | Arg 磺酰基转移 | [arg_sulfonyl_transfer.svg](./arg_sulfonyl_transfer.svg) | Arg(Pbf) / Arg(Pmc) | RSK-ARG-01 | true | Ian / 2026-12-20 | 第六轮改图回退（F-21：胍基碳缺 C=N 双键、价键不完整）；第九轮 F-25（2026-12-19）将 Trp 修饰位点更正为吲哚 C2（2-位）磺酰化并改标题/箭头①/产物与证据行；第十轮 F-28（2026-12-19）修正吲哚苯环（补 2 个碳顶点扩为六元环）；第十一轮 F-29（2026-12-20）修正吲哚标注（N–H→N1 (532,270)、C2→(520,230)、箭头①起点→(520,230)）；仍为草稿，待人工重新复核；2026-12-20 第十二轮人工复核（Ian）通过并签署 |
| 7 | `acyl_migration` | N→O 酰基迁移与 O-酰化 | [acyl_migration.svg](./acyl_migration.svg) | Ser / Thr | RSK-SID-07 | true | Ian / 2026-12-20 | 第六轮改图回退（F-20：右侧脱酰后 N 应为 NH₂、R′ 省略 α-羰基）；第九轮 F-26/F-27（2026-12-19）更正 Fischer 1991 注释并新增 Martinez 1979、Carpino 2005（图形未改），仍为草稿，待人工重新复核；2026-12-20 第十二轮人工复核（Ian）通过并签署 |
| 8 | `asn_succinimide` | Asn 琥珀酰亚胺化/脱酰胺 | [asn_succinimide.svg](./asn_succinimide.svg) | Asn-Gly / Asn-Ser / Asn-Asn / Asn-Ala / Asn-Thr | RSK-SID-08 | true | Ian / 2026-12-31 | 2026-12-31 人工复核通过并签署；Geiger 1987 / Clarke 1987 / Patel 1990 元数据 Crossref 核验；图文、pathway 与清单逐项确认 |
| 9 | `lys_acylation` | Lys ε-氨基酰化/支化 | [lys_acylation.svg](./lys_acylation.svg) | Lys（ε-保护依赖） | RSK-LYS-01 | true | Ian / 2026-12-31 | 2026-12-31 人工复核通过并签署（M-03 文字重叠重排后）；Isidro-Llobet 2009 / Aguilar 2024 元数据 Crossref 核验 |
| 10 | `tyr_acylation` | Tyr O-酰化/裂解烷基化/O-磺化 | [tyr_acylation.svg](./tyr_acylation.svg) | Tyr | RSK-TYR-01 | true | Ian / 2026-12-31 | 2026-12-31 人工复核通过并签署（M-01 tBu 对位、M-03 重排、M-05 引文/页脚后）；7 篇文献元数据 Crossref 核验；O-磺化见 pathway 未单独绘 |

**建议重新复核顺序**（按第三轮审查问题的严重度，不代表化学重要性）：aspartimide（F-1）→ pyroglutamate（F-2）→ arg_sulfonyl_transfer（F-3）→ oxidation（F-4）→ racemization（F-5）→ acyl_migration（F-6）。前两项涉及关键机理方向，优先处理；`diketopiperazine` 2026-12-13 签署沿用，无需重签。**2026-12-17 第五轮已按该顺序由 Ian 逐张复核，6 张全部通过并签署。** **2026-12-17 第六轮独立复核发现 pyroglutamate、racemization、oxidation、acyl_migration、arg_sulfonyl_transfer 五张图需改图/重画（F-17~F-21），已修正并回退为草稿；重新复核顺序建议：racemization（F-18，整图重画）→ pyroglutamate（F-17）→ oxidation（F-19）→ acyl_migration（F-20）→ arg_sulfonyl_transfer（F-21）。** **2026-12-19 第九轮 F-25（arg_sulfonyl_transfer 改图）与 F-26/F-27（acyl_migration 文献注释修正）落地后，这两条需重新复核，建议顺序：arg_sulfonyl_transfer（F-25，位点更正）→ acyl_migration（F-26/F-27，文献注释）。** **2026-12-19 第十轮 F-28（arg_sulfonyl_transfer 吲哚苯环修正）落地后，arg_sulfonyl_transfer 需重新复核（覆盖第九轮 F-25 与第十轮 F-28 两项修正）。** **2026-12-20 第十一轮 F-29（arg_sulfonyl_transfer 吲哚标注修正）落地后，arg_sulfonyl_transfer 需重新复核（覆盖第九轮 F-25、第十轮 F-28 与第十一轮 F-29 三项修正）。** **2026-12-20 第十二轮人工复核（Ian）：arg_sulfonyl_transfer（覆盖 F-25/F-28/F-29 修正）与 acyl_migration（F-26/F-27 文献注释）通过并签署（Ian / 2026-12-20）；pyroglutamate、racemization、oxidation 仍为草稿。** **2026-12-20 第十三轮修复（F-30）落地后，racemization 需人工确认修复（覆盖第六轮 F-18 与第十三轮 F-30 两项修正）后签署；pyroglutamate、oxidation 经第十三轮复审通过待签署。** **2026-12-20 三张草稿图人工复核（Ian）：pyroglutamate、racemization（含 F-30 修复）、oxidation 通过并签署（Ian / 2026-12-20）；至此 7 张图全部已复核。**

## 2. 通用检查项（每张图都要过）

> **勾选范围（2026-12-31 签署后）**：§2 G1–G15 的 `[x]` 仅覆盖首批 7 张；2026-12-29 新增 3 张的 G1–G15 已由 Ian 于 2026-12-31 在各自 §3.8 / §3.9 / §3.10 的「通用项确认」区逐项勾选（45 项），不回写本节。

- [x] **G1 文件可解析**：SVG 能被 XML 解析器读取，浏览器打开无报错；`diagram.file` 为规则库内相对路径，不含 `..`，扩展名为 `.svg`/`.png`（loader 已有校验）。
- [x] **G2 标题与图注一致**：图内大标题、side 标签与 YAML `caption` 不冲突；Markdown 报告中的 alt 文本与 caption 一致。
- [x] **G3 页脚状态**：页脚含对应版本号（首批 7 张已复核图 `mechanisms@2026-12-17.10`；2026-12-29 新增 3 张草稿图 `mechanisms@2026-12-29.1`）与当前状态（草稿或已复核 + 复核人/日期），且与 YAML `reviewed` 一致。
- [x] **G4 箭头方向**：所有电子流箭头从供体（孤对电子、π 键、σ 键）指向受体（空轨道、π*、σ*），不得反向或指向原子而非键；箭头不得跨越无关原子造成歧义。
- [x] **G5 电荷与守恒**：形式电荷、质子数、质量守恒；离去基团与接受基团的电荷匹配；氧化还原半反应配平。
- [x] **G6 完整性**：关键中间体、副产物、离去基团齐全；故意从略的部分必须在报告可见的文本层（`caption` 或 YAML `note`）注明，不能只写在图片页脚。
- [x] **G7 图文一致**：图内物种、步骤顺序、条件与 `pathway` 文本逐步对应；描述与图冲突时以文献为准统一，不能只改一处。
- [x] **G8 图策一致**：图中所画关键步骤必须有对应的 `suppression` 策略；抑制策略也不得声称图中未画的步骤。
- [x] **G9 文献支撑**：至少抽查 1 篇原始文献；关键箭头（成键/断键方向、中间体）必须由原始研究或权威综述支撑，不能只靠 DOI 存在。
- [x] **G10 立体化学**：手性中心、双键几何、环张力等如与结论相关必须标注；消旋图必须明确「任一面质子化」及构型比例取决于条件。
- [x] **G11 可读性**：A4 打印、灰度、50% 缩放后文字仍可读；无重叠、裁切、超界；字号不小于 11。
- [x] **G12 术语一致**：残基缩写、保护基（Pbf/Pmc/Boc/Trt/tBu）、linker（2-CTC/Sieber/Rink）、树脂与端基命名与全库一致。
- [x] **G13 报告端显示**：Markdown 中图片链接、caption、`diagram.note` 正常；保存报告后 `assets/v{N}/*.svg`（按报告版本隔离）复制成功；JSON `diagram` 字段完整（`file`/`source`/`reviewed`/`caption`）。
- [x] **G14 关联闭环**：`related_risks` 与 `sequence_risks.yaml` 的 `mechanism_keys` 双向一致；`related_dimensions` 均存在于 `dimensions.yaml`；每条机理至少被一条规则引用。
- [x] **G15 静态边界**：确认图为人工预置资产；复核过程不得引入「运行时自动生成/修改箭头」的机制。

注（2026-12-17 第五轮人工复核）：本节 6 张图（aspartimide、pyroglutamate、racemization、oxidation、arg_sulfonyl_transfer、acyl_migration）的专项检查项已由 Ian 逐条确认并全部勾选；`diketopiperazine` 不在本轮复核范围，D1~D6 勾选状态沿用 2026-12-13 原样。勾选口径为「图文与清单项的人工确认」，不等于文献原文逐篇核验——各图「文献核对」表与 §4 汇总按本轮指定仍标「未核对」（含 F-14 更正的 DiMarchi 1982、Stierandova 1994、Carpino 1993）。

注（2026-12-17 第六轮修复，未代签）：pyroglutamate、racemization、oxidation、acyl_migration、arg_sulfonyl_transfer 五张图已改图/重画（F-17~F-21），按 0.5「任何已签字的图再次改图，必须把 `reviewed` 重置为 `false` 并重新复核」，本节 G1~G15 与这 5 张图的专项项一律取消勾选，待人工重新复核后再逐项勾选；aspartimide 与 diketopiperazine 图文未改动，其第五轮 / 2026-12-13 的确认结论保留在各自章节，但本节为全图通用项，按保守口径同样取消勾选。2026-12-18 第七轮（F-23）与第八轮（F-24）两次改 pyroglutamate 图，本节 G1~G15 与该图专项项仍保持取消勾选，待人工重新复核。
注（2026-12-20 第十二轮人工复核签署）：Ian 复核并签署 arg_sulfonyl_transfer 与 acyl_migration；§2 G1~G15 的勾选覆盖本轮签署的这两张图（其余 pyroglutamate、racemization、oxidation 仍为草稿，未签）。
注（2026-12-20 第十三轮修复，未代签）：racemization.svg 仅将 R¹ 标签下移至键端左下方 (146,252)（F-30，低，标注压线），箭头①路径与化学内容均未改，不触发整图重画回退；G1~G15 勾选状态保持不变，racemization 仍待人工复核签署。

## 3. 逐图复核

### 3.1 aspartimide — 天冬氨酸酰亚胺（Aspartimide）

| 项 | 值 |
| --- | --- |
| key | `aspartimide` |
| SVG | [aspartimide.svg](./aspartimide.svg) |
| caption | 天冬氨酸酰亚胺：后位酰胺 N 进攻 Asp 侧链 β-羰基成环 |
| 触发基序 | Asp-Gly、Asp-Ser、Asp-Ala、Asp-Asn、Asp-Thr、Asp-Pro（待核实） |
| 关联风险 | RSK-SID-01（高）、RSK-SID-02（中）、RSK-SID-03（未知） |
| 关联维度 | `side_reactions`、`coupling`、`cleavage_purification` |
| reviewed | true（Ian，2026-12-17；第五轮人工复核通过） |

![天冬氨酸酰亚胺：后位酰胺 N 进攻 Asp 侧链 β-羰基成环](./aspartimide.svg)

**图内已绘**：主链片段 `—NH–Cα–C(=O)–NH—R`；Asp 侧链 `CH₂–C(=O)–O–tBu`（OtBu 酯）；箭头①由 Asp 后一位残基的主链酰胺 N（NH—R 的 N）指向 Asp 侧链 β-羰基 C；箭头② C–O 断裂，脱去 tBuO⁻；箭头③ 羰基 O 电子回推，复原 C=O；右侧五元琥珀酰亚胺环（Cα、CH₂、两个 C=O、环顶点 N—R）；随后标注成环（脱去 tBuO⁻）、亲核开环：水 → α/β-Asp 肽；哌啶 → α/β-哌啶酰胺（2026-12-17 第四轮复审 F-11 修正底注）。

**pathway 原文**：

> 酰胺 N 去质子化 → 进攻 Asp 侧链 β-羰基（OtBu 酯）→ 五元琥珀酰亚胺中间体（脱去侧链保护基）→ 亲核开环：水 → α/β-Asp 肽；哌啶 → α/β-哌啶酰胺；后续肽链继续延伸可形成难分离的异构体混合物。

**专项检查**（2026-12-17 第五轮人工复核后全部勾选）：

- [x] **A1 环原子**：右图环顶点已标为 N—R（N 已标明）；环由 Cα、主链 C=O、Asp+1 主链酰胺 N、Asp 侧链 C=O、侧链 β-CH₂ 组成（2026-12-17 核对）。
- [x] **A2 进攻方向（关键）**：2026-12-17 已按文献（Kong 2025 / Michels 2012）修正：YAML `description`/`pathway`/`caption` 与 SVG 箭头①（改为后位酰胺 N → 侧链 β-羰基 C）、注释同步；方向与右侧琥珀酰亚胺产物一致。
- [x] **A3 侧链保护形式**：左侧侧链已改画 OtBu 酯（O–tBu）；箭头②为 C–O 断裂、脱去 tBuO⁻，不再用游离 O⁻。
- [x] **A4 开环产物**：原勾选基于「亲核开环（哌啶或水）→ α-Asp 肽 / β-Asp（isoAsp）肽」；2026-12-17 第四轮复审（F-11）指出哌啶（胺类亲核试剂）开环产物应为 α/β-哌啶酰胺而非 Asp 肽，已改为「亲核开环：水 → α/β-Asp 肽；哌啶 → α/β-哌啶酰胺」（YAML `description`/`pathway` 与 SVG 底注同步）；未画等量比例；2026-12-17 第五轮人工复核确认新表述无误。
- [x] **A5 质量/诊断（如标注）**：成环脱水为 −18 Da；α/β 异构体同质量，需靠色谱与 MS/MS 区分（2026-12-17 第五轮人工复核确认）。
- [x] **A6 条件**：`description` 写明碱性（如哌啶）作用，开环产物按水/哌啶分列（2026-12-17 第四轮复审 F-11 同步），与 pathway 一致（2026-12-17 核对）。
- [x] **A7 待核实标记**：`Asp-Pro（待核实）` 保留（triggers 未改动）。
- [x] **A8 风险文本联动**：`sequence_risks.yaml` 中 RSK-SID-01 `description` 已同步修正为「Asp 后一位残基的主链酰胺氮（去质子化后）进攻 Asp 侧链 β-羰基」。

**预审疑点（清单整理时发现，未改图，需复核人确认）**：

- A2 是本图最高优先级问题：现图箭头（侧链 O⁻ → 主链羰基 C）与现 pathway 同向，但与公认的 aspartimide 机制相反；A1 的环内 N 标签缺失可能进一步掩盖该问题。若确认，需同时改 `mechanisms.yaml`、SVG、`sequence_risks.yaml`（RSK-SID-01），并按 0.5 升版本。
- 2026-12-17 处置：第三轮审查（F-1）确认 A2 成立并已完成上述修正；A1 复核确认右图环顶点原本即为 `N—R`（已含 N），疑点排除；A3 已改画 OtBu 酯。修正后 `reviewed` 回退为 false（2026-12-17 第三轮）；同日第五轮人工复核通过，已签署 `reviewed: true`（Ian，2026-12-17）。

**文献核对**：

| # | 文献 | DOI | PMID 状态 | 本图用它支撑 | 核对结果（复核人填） |
| --- | --- | --- | --- | --- | --- |
| 1 | Kong MJW et al. (2025) ChemBioChem | 10.1002/cbic.202500490 | 40857621 | 综述：酯型/非酯型 Asp 保护、Dmb/Hmb、Fmoc 替代基团 | 已核对（第三轮审查 §6，2026-12-17）：支撑「Asp 后一位主链酰胺氮去质子化后进攻 β-羧基羰基」；待人工复核；内容核对（摘要级，2026-12-19，AI 代审）：支持（见 §6.11） |
| 2 | Michels T et al. (2012) Org. Lett. | 10.1021/ol3007925 | 23025410 | 哌啶脱保护液中加有机酸抑制 aspartimide | 已核对（第三轮审查 §6，2026-12-17）：支撑「amidate 进攻 OtBu 保护侧链羧基羰基」；待人工复核；内容核对（摘要级，2026-12-19，AI 代审）：支持（见 §6.11） |
| 3 | Packman LC et al. (1995) Tetrahedron Lett. | 10.1016/0040-4039(95)01522-1 | 无 PMID（PubMed/Europe PMC 检索无记录，2026-12-20 复核） | Hmb 抑制双重 aspartimide | 元数据已核对（Crossref，2026-12-18）；内容核对（摘要级，2026-12-19，AI 代审）：见 §6.11 |
| 4 | Lauer JL et al. (1995) Lett. Pept. Sci. | 10.1007/bf00117955 | 无 PMID（PubMed/Europe PMC 检索无记录，2026-12-20 复核） | -Asp-Xaa- 序列依赖性（Asp-Gly/Asp-Ser 等） | 元数据已核对（Crossref，2026-12-18）；内容核对（摘要级，2026-12-19，AI 代审）：见 §6.11 |

**问题记录**：

| 编号 | 位置（图/文本/文献） | 问题描述 | 处理 | 状态 |
| --- | --- | --- | --- | --- |
| F-1 | YAML `description`/`pathway`/`caption`；SVG 左侧箭头①与注释、侧链画法；`sequence_risks.yaml` RSK-SID-01 | 机理方向错误：原图/文写「侧链羧基进攻主链酰胺羰基」，与右侧琥珀酰亚胺产物及文献（Kong 2025、Michels 2012）矛盾 | 2026-12-17 已修正方向（后位酰胺 N → 侧链 β-羰基 C）、改画 OtBu 酯并补脱 tBuO⁻ 箭头；`reviewed` 回退为 false | 已人工复核（Ian，2026-12-17）通过 |
| F-11 | YAML `description`/`pathway`；SVG 底注；A4 | 把哌啶开环产物写成 α-Asp 肽 / β-Asp（isoAsp）肽（哌啶为胺类亲核试剂，应得哌啶酰胺） | 2026-12-17 第四轮复审：`description` 改为「随后水解开环得 α-Asp 肽与 β-Asp（isoAsp）肽；被哌啶开环则生成相应的 α-/β-哌啶酰胺副产物」，pathway 与 SVG 底注改为「亲核开环：水 → α/β-Asp 肽；哌啶 → α/β-哌啶酰胺」；`reviewed` 保持 false | 已人工复核（Ian，2026-12-17）通过 |

**签署**：

| 复核人 | 日期 | 结论（通过/修改后通过/退回） | 主要修改意见 |
| --- | --- | --- | --- |
| Ian | 2026-12-13 | 通过 | 预审疑点保留跟踪；后续改图/改文须重置 reviewed 并升版本（历史记录，2026-12-17 因 F-1 修正已回退） |
| Ian | 2026-12-17 | 通过 | 第五轮人工复核：图、pathway、抑制策略与专项检查项逐条确认无误（含第四轮复审新表述与 SVG 底注）；签署 `reviewed: true` / `reviewed_by: Ian` / `reviewed_on: 2026-12-17`；文献核对表按本轮指定仍标「未核对」 |

---

### 3.2 diketopiperazine — 二酮哌嗪（DKP）

| 项 | 值 |
| --- | --- |
| key | `diketopiperazine` |
| SVG | [diketopiperazine.svg](./diketopiperazine.svg) |
| caption | 二酮哌嗪（DKP）：N 端氨基进攻 C 端酯羰基成环 |
| 触发基序 | 倒数第二位 Pro（文献支持）、C 端 Pro（启发式，待核实）、二肽树脂阶段、N-甲基化/环状仲胺残基 |
| 关联风险 | RSK-SID-04（中）、RSK-NNA-03（中） |
| 关联维度 | `side_reactions`、`coupling` |
| reviewed | true（Ian，2026-12-13；本次未改图文，签署沿用） |

![二酮哌嗪（DKP）：N 端氨基进攻 C 端酯羰基成环](./diketopiperazine.svg)

**图内已绘**：左侧二肽树脂 `H₂N–Cα(R¹)–C(=O)–NH–Cα(R²)–C(=O)–O–linker—resin`；箭头① N 端胺 → C 端酯羰基 C；箭头② `C=O π → O`；箭头③ 消除 O–linker；右侧 2,5-二酮哌嗪六元环（N、Cα(R¹)、C=O、N–H、Cα(R²)、C=O）。

**pathway 原文**：

> 二肽树脂去保护 → 游离 N 端氨基 → 分子内进攻 C 端酯羰基 → 六元环 DKP 离去，树脂回到羟基形式。

**专项检查**：

- [ ] **D1 环原子**：2,5-DKP 六元环顺序为 N1–Cα1(R¹)–C(=O)–N2(H)–Cα2(R²)–C(=O)；R¹/R² 在 Cα 上，不在羰基上。核对右图（当前 R¹/R² 位置正确，N–H 在环上）。
- [ ] **D2 进攻与离去**：N 端游离 α-氨基进攻 C 端 linker 酯羰基；离去基团为 linker-O⁻/树脂羟基。核对③「消除 O–linker」箭头终点与副产物是否对应 C–O(linker) 断裂，而非其他键。
- [ ] **D3 阶段与序列**：二肽树脂去保护后最易发生；倒数第二位 Pro（仲胺）最易；`C 端 Pro（启发式，待核实）` 保留待核实；RSK-NNA-03（N-甲基化/环状仲胺）与本机理的关联成立。
- [ ] **D4 抑制策略与图**：2-CTC/Sieber linker、缩短游离氨基暴露、2% DBU/5% 哌嗪/NMP、溶液中预制二肽；图只画机理，报告策略需与之一致。
- [ ] **D5 文献**：Yang 2022 / Wang 2022 / Pedroso 1986；确认「树脂-O⁻ 为离去基团」及 Pro 优先的结论与原文一致。
- [ ] **D6 后果提示**：description 提到收率损失与缺失序列，图中未标；可接受，但报告文字需保留，避免读者只看图漏掉后果。

**文献核对**：

| # | 文献 | DOI | PMID 状态 | 本图用它支撑 | 核对结果（复核人填） |
| --- | --- | --- | --- | --- | --- |
| 1 | Yang Y et al. (2022) ACS Omega | 10.1021/acsomega.2c00214 | 35449974 | 2% DBU/5% 哌嗪/NMP 降低 DKP；仲胺介导的 Fmoc 脱除 | 元数据已核对（Crossref，2026-12-18）；内容核对（摘要级，2026-12-19，AI 代审）：支持（见 §6.11） |
| 2 | Wang J et al. (2022) ACS Omega | 10.1021/acsomega.2c05915 | 36570276 | Tirzepatide DKP 机理；倒数第二位 Pro；DFT 过渡态与抑制 | 元数据已核对（Crossref，2026-12-18）；内容核对（摘要级，2026-12-19，AI 代审）：支持（见 §6.11） |
| 3 | Pedroso E et al. (1986) Tetrahedron Lett. | 10.1016/s0040-4039(00)84089-7 | 无 PMID（PubMed/Europe PMC 检索无记录，2026-12-20 复核） | 二肽树脂/苄酯型 linker 成环的经典情形 | 元数据已核对（Crossref，2026-12-18）；内容核对（摘要级，2026-12-19，AI 代审）：支持（见 §6.11） |

**问题记录**：

| 编号 | 位置（图/文本/文献） | 问题描述 | 处理 | 状态 |
| --- | --- | --- | --- | --- |
| — | — | 2026-12-17 第三轮审查未发现本图图文错误 | 未改动图文，仅同步 SVG 页脚版本号 `mechanisms@2026-12-17.1` | 签署沿用（2026-12-13） |

**签署**：

| 复核人 | 日期 | 结论（通过/修改后通过/退回） | 主要修改意见 |
| --- | --- | --- | --- |
| Ian | 2026-12-13 | 通过 | 预审疑点保留跟踪；后续改图/改文须重置 reviewed 并升版本 |

注（2026-12-17）：本图图文未改动，2026-12-13 签署（`reviewed: true`）沿用；仅 SVG 页脚版本号同步为 `mechanisms@2026-12-17.1`。专项检查 D1~D6 的勾选状态沿用 2026-12-13 原样，本次未重新逐项核对；2026-12-17 第五轮人工复核范围为 6 张草稿图，本图未重新复核，D1~D6 仍保持未勾选。

---

### 3.3 pyroglutamate — 焦谷氨酸（Pyroglutamate）

| 项 | 值 |
| --- | --- |
| key | `pyroglutamate` |
| SVG | [pyroglutamate.svg](./pyroglutamate.svg) |
| caption | 焦谷氨酸：N 端 Gln 侧链酰胺被 α-氨基进攻并脱 NH3 成环 |
| 触发基序 | N 端 Gln、N 端 Glu |
| 关联风险 | RSK-SID-05（中）、RSK-SID-06（低） |
| 关联维度 | `side_reactions`、`cleavage_purification` |
| reviewed | true（Ian，2026-12-20，人工复核签署；覆盖 F-17/F-23/F-24 修正） |

![焦谷氨酸：N 端 Gln 侧链酰胺被 α-氨基进攻并脱 NH3 成环](./pyroglutamate.svg)

**图内已绘**（2026-12-17 第六轮 F-17、2026-12-18 第七轮 F-23 与第八轮 F-24 修正后）：三段式布局——① 底物「N 端 Gln（底物）」：N 端 Gln 的 `H₂N–Cα`、侧链 `CH₂–CH₂–C(=O)NH₂`（第七轮 F-23 补第二个 CH₂；原只画一个 CH₂ 即 Asn 侧链）、C 端以酰胺键 `C(=O)–NH–R（肽链）` 连接（第六轮 F-17 把误画的酯键 `C(=O)–O–R` 改为酰胺），其上只画加成步骤箭头① α-N 孤对 → 侧链羰基 C、② `C=O π → O`；② 中间体「四面体中间体」（第八轮 F-24 新增）：五元环已闭合，该 C 明确连 `O⁻`、`NH₂`、Nα（标 `N–H`）与侧链 CH₂，Cα 仍以 `Cα–C(=O)–NH–R（肽链）` 外伸，其上只画消除步骤箭头③ `O⁻ → C`（回推，复原 C=O）、④ `C–N σ → NH₂⁻`（再质子化为 NH₃ 离去）；③ 产物「焦谷氨酸内酰胺（N 端封闭）」：五元内酰胺环，环上 Cα 以 `Cα–C(=O)–NH–R（肽链）` 外伸（第六轮补 α-羰基酰胺）；两段之间以灰色虚线反应箭头标注「加成」「消除」；图例分两列（左列 ①② 加成、底物上；右列 ③④ 消除、中间体上），已删除原「加成与消除两步合并示意」说明（第八轮 F-24）；质量变化标注 Gln −17 Da / Glu −18 Da；底注「N 端 Gln：碱性（哌啶脱保护）或弱酸/加热可环化；N 端 Glu：主要经酸性/加热（如 TFA 裂解）脱水环化，速率较慢（条件依赖、待核实）；环化后 N 端不再可偶联。」（2026-12-17 修订，已删除「中性至碱性」「DKP 中间体」表述；第四轮复审 F-12 按 Gln/Glu 分写条件并注明条件依赖、待核实）。

**pathway 原文**：

> α-氨基 → 分子内进攻侧链 γ-羰基 → 四面体中间体 → 脱 NH₃（Gln）或 H₂O（Glu）→ 焦谷氨酸（5-氧代脯氨酸）五元内酰胺；N 端封闭后不再可偶联。

**专项检查**（2026-12-20 人工复核签署，已勾选）：

- [x] **P1 进攻方向（关键）**：已按第三轮审查（F-2）统一：YAML `description`/`pathway` 与 RSK-SID-05 已改为「α-氨基进攻侧链 γ-酰胺羰基」；SVG 与 caption 原方向正确，未改。
- [x] **P2 质量变化**：Gln 起始 −17 Da（脱 NH₃）；Glu 起始 −18 Da（脱 H₂O）；图中标注与 `description` 一致（2026-12-17 核对）。
- [x] **P3 条件一致性**：原勾选基于「碱性（哌啶脱保护）或弱酸/加热均可促进」的合并表述与 DiMarchi 1982「（已核对）」。2026-12-17 第四轮复审（F-12）改为分写：N 端 Gln 在碱性（哌啶脱保护）或弱酸/加热下可环化；N 端 Glu 主要经酸性/加热（如 TFA 裂解）脱水环化，速率较慢（条件依赖、待核实）。DiMarchi 1982 的核对标注更正为「未核对（据原清单，待人工复核）」（F-14），删除「（已核对）」。2026-12-17 第五轮人工复核确认分写表述无误（文献核对表仍标「未核对」）。
- [x] **P4 环结构**：5-oxoproline 五元内酰胺；核对 N–H、C=O、Cα 与后续肽链的连接——第六轮 F-17 修正后两侧均按 `Cα–C(=O)–NH–R（肽链）` 绘制（原左侧为酯键 O–R、右侧缺 α-羰基），需人工重新核对；第七轮 F-23 修正后左侧侧链按 `Cα–CH₂–CH₂–C(=O)NH₂` 绘制（与右侧五元环的两个环 CH₂ 对应，原只画一个 CH₂ 即 Asn 侧链），需人工重新核对；第八轮 F-24 修正后改为三段式（底物 → 四面体中间体 → 产物），加成箭头①②只画在底物上、消除箭头③④只画在中间体上，中间体明确画出该 C 连 `O⁻`、`NH₂`、Nα 与侧链 CH₂，需人工重新核对；N 端封闭后不再可偶联。
- [x] **P5 Gln vs Glu**：`description` 已分别写明 Gln（脱 NH₃，−17 Da）与 Glu（脱 H₂O，−18 Da），pathway 分别标注 NH₃/H₂O；2026-12-17 第四轮复审（F-12）将环化条件按 Gln/Glu 分写（Gln：碱性（哌啶脱保护）或弱酸/加热；Glu：主要经酸性/加热，如 TFA 裂解，脱水环化，速率较慢）并注明「条件依赖、待核实」；Glu 较慢的说明保留在关联风险 RSK-SID-06。2026-12-17 第五轮人工复核确认。
- [x] **P6「经 DKP 中间体」表述**：已从 SVG 底注删除（无依据的说法不保留）。
- [x] **P7 抑制策略**：避免长时间酸性暴露/加热、纯化后尽快冻干、必要时直接用焦谷氨酸起始；与图条件对应。`suppression` 沿用原文未改；是否补充碱性（哌啶）暴露的抑制项：2026-12-17 第五轮人工复核确认按现表述通过，本轮不改 `suppression`。

**预审疑点（清单整理时发现，未改图，需复核人确认）**：

- P1：图与 caption 正确，`description`/`pathway`/RSK-SID-05 反向；这是文本层不一致，不是图错。若确认，按文献统一改文本即可，图可保留。
- P3：条件描述三方不一致（SVG 中性至碱性 / pathway 弱酸或加热 / DiMarchi 1982 弱酸）；请复核人按原始文献给出 Gln 与 Glu 的分别条件。
- 2026-12-17 处置：第三轮审查（F-2）确认 P1、P3 成立，已统一改文本与 SVG 底注并删除「DKP 中间体」表述；修正后 `reviewed` 回退为 false（2026-12-17 第三轮）；同日第五轮人工复核通过，已签署 `reviewed: true`（Ian，2026-12-17）；2026-12-17 第六轮独立复核（F-17）发现肽链连接与电子流问题，已改图并再次回退为草稿；2026-12-18 第七轮独立复核（F-23）发现侧链少一个 CH₂，已补画并保持草稿；2026-12-18 第八轮复核（F-24）发现加成与消除箭头同图并列，已拆为三段并保持草稿。

**文献核对**：

| # | 文献 | DOI | PMID 状态 | 本图用它支撑 | 核对结果（复核人填） |
| --- | --- | --- | --- | --- | --- |
| 1 | DiMarchi RD et al. (1982) Int. J. Peptide Protein Res. | 10.1111/j.1399-3011.1982.tb03027.x | 7118385 | SPPS 中 Gln 弱酸催化环化为焦谷氨酸的直接证据 | 元数据已核对（Crossref，2026-12-18）；内容核对（摘要级，2026-12-19，AI 代审）：见 §6.11 |
| 2 | Orlowska A et al. (1987) Int. J. Peptide Protein Res. | 10.1111/j.1399-3011.1987.tb03322.x | 无 PMID（PubMed/Europe PMC 检索无记录，2026-12-20 复核） | N 端 Gln 焦谷氨酰化的序列依赖性 | 元数据已核对（Crossref，2026-12-18）；内容核对（摘要级，2026-12-19，AI 代审）：见 §6.11 |
| 3 | D'Hondt M et al. (2014) J. Pharm. Biomed. Anal. | 10.1016/j.jpba.2014.06.012 | 25044089 | 综述：pyroglutamate/DKP/aspartimide 等典型多肽杂质 | 元数据已核对（Crossref，2026-12-18）；内容核对（摘要级，2026-12-19，AI 代审）：见 §6.11 |

**问题记录**：

| 编号 | 位置（图/文本/文献） | 问题描述 | 处理 | 状态 |
| --- | --- | --- | --- | --- |
| F-2 | YAML `description`/`pathway`；`sequence_risks.yaml` RSK-SID-05；SVG 底注 | 文本方向反向（写「侧链进攻 α-氨基」），且条件三方不一致、「经 DKP 中间体」无依据 | 2026-12-17 已改为「α-氨基进攻侧链 γ-羰基」；条件统一为「碱性（哌啶）或弱酸/加热」；删除 DKP 中间体表述；`reviewed` 回退为 false | 已人工复核（Ian，2026-12-17）通过 |
| F-12 | YAML `description`；SVG 底注；P3/P5 | 把 Gln/Glu 合并写成「碱性（哌啶）或弱酸/加热」可环化，未区分 Glu 主要经酸性/加热脱水环化且较慢 | 2026-12-17 第四轮复审：条件分写（Gln：碱性（哌啶脱保护）或弱酸/加热；Glu：主要经酸性/加热（如 TFA 裂解）脱水环化，速率较慢）并注明「条件依赖、待核实」；`reviewed` 保持 false | 已人工复核（Ian，2026-12-17）通过 |
| F-17 | SVG 左侧肽链连接、右侧产物外伸键、电子流箭头 | 肽链连接误画为酯键 `C(=O)–O–R`（应为酰胺 `C(=O)–NH–R`）；右侧产物 Cα 直接连 R、缺 α-羰基酰胺；电子流缺 `O⁻ → C` 回推箭头，离去基团未说明 NH₂⁻ 再质子化 | 2026-12-17 第六轮：左侧 O 标签改 `NH`、右侧补 `C(=O)–NH–R`、电子流改为 ①加成 ②C=O π→O ③O⁻→C 回推 ④C–N σ→NH₂⁻（再质子化为 NH₃）；`reviewed` 回退为 false | 已人工复核（Ian，2026-12-20）通过 |
| F-14 | §3.3/§3.6/§4 文献核对表 | DiMarchi 1982、Stierandova 1994、Carpino 1993 标「已核对（第三轮审查 §6）」，但第三轮实际未核对这些原文 | 2026-12-17 第四轮复审改为「未核对（据原清单，待人工复核）」；P3 句中「（已核对）」已删除；Kong 2025、Michels 2012 保留「已核对」（第三轮已核出版商摘要） | 待人工复核（文献原文未逐篇核验，按本轮指定保持「未核对」） |
| F-23 | SVG 左侧 N 端 Gln 侧链（`pepsynth/rules/diagrams/pyroglutamate.svg`） | 侧链只画了一个 CH₂（`Cα–CH₂–C(=O)NH₂`，即 Asn 侧链）；Gln 侧链应为 `Cα–CH₂–CH₂–C(=O)NH₂`，与右侧产物五元环的两个环 CH₂ 不一致（按左图成环只得四元环） | 2026-12-18 第七轮：在 Cα 与侧链羰基之间补第二个 CH₂，并相应调整箭头①（α-N → 侧链羰基 C）与箭头②③④的坐标及 CH₂/O/NH₂ 标签位置；`reviewed` 保持 false、复核人/日期为空 | 已人工复核（Ian，2026-12-20）通过 |
| F-24 | SVG 电子流箭头（`pepsynth/rules/diagrams/pyroglutamate.svg`） | 同一底物结构上同时画 ② `C=O π → O`（加成）与 ③ `O⁻ → C`（消除回推）两条方向相反的箭头，并叠加 ④ `C–N σ → NH₂⁻`，仅靠图下「加成与消除两步合并示意」说明，电子流自相矛盾 | 2026-12-18 第八轮：改为三段式——底物（①② 加成）→ 四面体中间体（该 C 明确连 `O⁻`、`NH₂`、Nα 与侧链 CH₂；③④ 消除）→ 产物，两段间以灰色虚线反应箭头标注「加成」「消除」；图例分两列并删除「两步合并示意」说明；画布由 760×440 调整为 1080×470；`reviewed` 保持 false、复核人/日期为空 | 已人工复核（Ian，2026-12-20）通过 |

**签署**：

| 复核人 | 日期 | 结论（通过/修改后通过/退回） | 主要修改意见 |
| --- | --- | --- | --- |
| Ian | 2026-12-13 | 通过 | 预审疑点保留跟踪；后续改图/改文须重置 reviewed 并升版本（历史记录，2026-12-17 因 F-2 修正已回退） |
| Ian | 2026-12-17 | 通过 | 第五轮人工复核：图、pathway、抑制策略与专项检查项逐条确认无误（含第四轮复审新表述与 SVG 底注）；签署 `reviewed: true` / `reviewed_by: Ian` / `reviewed_on: 2026-12-17`；文献核对表按本轮指定仍标「未核对」（历史记录；2026-12-17 因第六轮 F-17 改图已回退为草稿，待重新复核） |
| Ian | 2026-12-20 | 通过 | 人工复核：确认 F-17/F-23/F-24 修正后的 pyroglutamate 三段式图文；复核人 Ian 于 2026-12-20 确认签署 `reviewed: true` / `reviewed_by: Ian` / `reviewed_on: 2026-12-20`（仅改签署标记与页脚状态，不升 mechanisms 版本） |

---

### 3.4 racemization — 偶联活化与消旋

| 项 | 值 |
| --- | --- |
| key | `racemization` |
| SVG | [racemization.svg](./racemization.svg) |
| caption | 消旋：碱夺取 α-H，经平面烯醇式中间体再质子化 |
| 触发基序 | His、Cys、活化中间体、高温/强碱条件 |
| 关联风险 | RSK-RAC-01（中）、RSK-RAC-02（中） |
| 关联维度 | `coupling`、`analysis_release` |
| reviewed | true（Ian，2026-12-20，人工复核签署；覆盖 F-18/F-30 修正） |

![消旋：碱夺取 α-H，经平面烯醇式中间体再质子化](./racemization.svg)

**图内已绘**（2026-12-17 第六轮 F-18 整图重画后；2026-12-20 第十三轮 F-30 微调 R¹ 标签位置）：左侧 N 保护活化酯 `R¹–Cα(H)(NH–R²)–C(=O)–OAr`（原图缺 N 取代基、Cα 无手性，已补 `NH–R²`）；碱 `B:` 夺取 α-H（箭头①）；箭头② `C–H σ → Cα=C π`（原标注误写 `C–H σ → C=O π`，已改正并指向 Cα–C 键）；箭头③ `C=O π → O`（新增）；中间平面烯醇式 `R¹–Cα(NH–R²)=C(O⁻)(OAr)`（原图烯醇仍保留 α-H、缺 OAr、O⁻ 未成键，已改正）；右侧 H⁺ 从 Cα 两面进攻（原箭头终点落在羰基碳，已改指 Cα）→ L-肽/D-肽；底注新增「R¹ = 氨基酸侧链；R² = N 端保护基或肽链；Ar = 活化酯的芳基氧离去基团。」；底注「活化/偶联步骤（尤其 His、Cys 等残基与过量碱、长时间反应）最易消旋；片段缩合亦引入；5(4H)-噁唑酮路径从略。」（2026-12-17 删去 Ser；第六轮补入取代基说明）。R¹ 标签位于底物键端左下方 (146,252)（2026-12-20 第十三轮 F-30 由 (146,235) 下移，避开箭头① M 85 268 Q 130 230 188 192 的路径；箭头①自 B: 直指 α-H，路径与几何均未改）。YAML `diagram.note` 声明「本图只画经烯醇式的消旋路径，片段缩合中常见的 5(4H)-噁唑酮路径从略」。

**pathway 原文**：

> 羧基活化 → 活化中间体 → 碱夺取 α-H → 烯醇式（平面）中间体 → 再质子化 → L/D 混合物；His 咪唑与 Cys 巯基可催化该路径。

**专项检查**（2026-12-20 人工复核签署，已勾选）：

- [x] **R1 电子流**：B: 孤对 → α-H（σ*）；`C–H σ → Cα=C π`（第六轮 F-18 改正，原标注误为 `C–H σ → C=O π`）；另画 `C=O π → O`；烯醇式为 `R¹–Cα(NH–R²)=C(O⁻)(OAr)`；再质子化从 Cα 两面进入（第六轮已把 H⁺ 箭头终点由羰基碳改为 Cα）。需人工重新核对箭头方向与碱的中性/阴离子形式。
- [x] **R2 活化形式**：图中 OAr 代表活化酯（底物已补 `NH–R²`，烯醇式亦保留 OAr 成键）；注明具体体系（HOBt/Oxyma 酯、对称酸酐、酰卤等）会改变烯醇式稳定性与消旋程度。
- [x] **R3 平面性**：烯醇式 Cα 为 sp² 且不再保留 α-H（第六轮 F-18 已去掉烯醇 Cα 上的 H）；图中「平面化」标注是否明确；L/D 产物未画楔线可接受，但需文字说明「比例取决于碱、溶剂、温度」。
- [x] **R4 噁唑酮路径**：已在 YAML `diagram.note` 声明「本图只画经烯醇式的消旋路径，片段缩合中常见的 5(4H)-噁唑酮路径从略」（报告文本层可见）。
- [x] **R5 催化残基一致性**：已从 SVG 底注删除 Ser（无依据的残基）；底注改为「His、Cys 等残基」，与 YAML `triggers`（His/Cys）一致。
- [x] **R6 抑制策略**：DIC/Oxyma、HATU/HOAt、DEPBT、控碱/控温、His 保护策略；与图对应，不得声称图中未画的步骤。
- [x] **R7 文献**：Kaiser 1996 与 Yang 2022 OPRD 经 PubMed/Europe PMC 检索无记录、无 PMID（2026-12-20 复核）；Ye 2005、Palasek 2007 已核实；抽查时优先用已核实条目支撑关键箭头。

**预审疑点（清单整理时发现，未改图，需复核人确认）**：

- R5：Ser 出现在图注但不在 triggers/关联风险中，属于覆盖范围不一致。
- R4：噁唑酮路径未画且未声明从略，建议补注，属于完整性改进项。
- 2026-12-17 处置：第三轮审查（F-5）确认 R4、R5 成立，已删除 Ser 并在 YAML `diagram.note` 声明噁唑酮路径从略；修正后 `reviewed` 回退为 false（2026-12-17 第三轮）；同日第五轮人工复核通过，已签署 `reviewed: true`（Ian，2026-12-17）；2026-12-17 第六轮独立复核（F-18）判定本图需退回重画，已重画并再次回退为草稿。

**文献核对**：

| # | 文献 | DOI | PMID 状态 | 本图用它支撑 | 核对结果（复核人填） |
| --- | --- | --- | --- | --- | --- |
| 1 | Kaiser T et al. (1996) Tetrahedron Lett. | 10.1016/0040-4039(95)02406-9 | 无 PMID（PubMed/Europe PMC 检索无记录，2026-12-20 复核） | Fmoc-Cys(Trt)-OH 步进合成中的消旋研究 | 元数据已核对（Crossref，2026-12-18）；内容核对（摘要级，2026-12-19，AI 代审）：见 §6.11 |
| 2 | Yang Y et al. (2022) Org. Process Res. Dev. | 10.1021/acs.oprd.2c00144 | 无 PMID（PubMed/Europe PMC 检索无记录，2026-12-20 复核） | His 消旋与 Nα-DIC 封端；活化策略 | 元数据已核对（Crossref，2026-12-18）；内容核对（摘要级，2026-12-19，AI 代审）：见 §6.11 |
| 3 | Ye YH et al. (2005) Biopolymers | 10.1002/bip.20201 | 15627282 | DEPBT 低消旋偶联试剂 | 元数据已核对（Crossref，2026-12-18）；内容核对（摘要级，2026-12-19，AI 代审）：见 §6.11 |
| 4 | Palasek SA et al. (2007) J. Peptide Sci. | 10.1002/psc.804 | 17121420 | 微波 Fmoc SPPS 中消旋与 aspartimide | 元数据已核对（Crossref，2026-12-18）；内容核对（摘要级，2026-12-19，AI 代审）：见 §6.11 |

**问题记录**：

| 编号 | 位置（图/文本/文献） | 问题描述 | 处理 | 状态 |
| --- | --- | --- | --- | --- |
| F-18 | SVG 底物、烯醇中间体、电子流箭头与 H⁺ 箭头 | 底物与烯醇均缺 N 取代基（Cα 无手性、不能消旋）；烯醇仍保留 α-H、缺 OAr、O⁻ 未与原子成键；电子流误标 `C–H σ → C=O π`；H⁺ 箭头终点落在羰基碳而非 Cα | 2026-12-17 第六轮整图重画：底物改 `R¹–Cα(H)(NH–R²)–C(=O)–OAr`，烯醇改 `R¹–Cα(NH–R²)=C(O⁻)(OAr)`，电子流改 ①B: 夺 α-H ②C–H σ → Cα=C π ③C=O π → O，H⁺ 两支箭头改指 Cα 两面；`reviewed` 回退为 false | 已人工复核（Ian，2026-12-20）通过 |
| F-30 | SVG 底物 R¹ 标签与箭头① | 箭头① `M 85 268 Q 130 230 188 192` 在约 (133,230) 压过 R¹ 标签（原位置 x=146、y=235、text-anchor=end，字形约 x=128–146、y=221–235） | 2026-12-20 第十三轮修复：保持箭头①路径不变（B: 直指 α-H），R¹ 标签下移至键端左下方 (146,252)，Chrome 760×440 渲染与局部放大核对不重叠；`mechanisms` 升至 2026-12-17.9；`reviewed` 保持 false | 已人工复核（Ian，2026-12-20）通过 |
| F-5 | SVG 底注；YAML `diagram.note` | 底注写「His、Cys、Ser 等残基」但 triggers 仅 His/Cys，Ser 无依据；图只画烯醇式路径，未声明片段缩合常见的噁唑酮路径从略 | 2026-12-17 已删去 Ser；`diagram.note` 增加「本图只画经烯醇式的消旋路径，片段缩合中常见的 5(4H)-噁唑酮路径从略」；`reviewed` 回退为 false | 已人工复核（Ian，2026-12-17）通过 |

**签署**：

| 复核人 | 日期 | 结论（通过/修改后通过/退回） | 主要修改意见 |
| --- | --- | --- | --- |
| Ian | 2026-12-13 | 通过 | 预审疑点保留跟踪；后续改图/改文须重置 reviewed 并升版本（历史记录，2026-12-17 因 F-5 修正已回退） |
| Ian | 2026-12-17 | 通过 | 第五轮人工复核：图、pathway、抑制策略与专项检查项逐条确认无误（含第四轮复审新表述与 SVG 底注）；签署 `reviewed: true` / `reviewed_by: Ian` / `reviewed_on: 2026-12-17`；文献核对表按本轮指定仍标「未核对」（历史记录；2026-12-17 因第六轮 F-18 改图已回退为草稿，待重新复核） |
| Ian | 2026-12-20 | 通过 | 人工复核：确认 F-18 整图重画与 F-30 标签修正后的 racemization 图文；复核人 Ian 于 2026-12-20 确认签署 `reviewed: true` / `reviewed_by: Ian` / `reviewed_on: 2026-12-20`（仅改签署标记与页脚状态，不升 mechanisms 版本） |

---

### 3.5 oxidation — 氧化与二聚

| 项 | 值 |
| --- | --- |
| key | `oxidation` |
| SVG | [oxidation.svg](./oxidation.svg) |
| caption | 氧化：Met 硫醚→亚砜/砜；Cys 巯基→二硫键二聚 |
| 触发基序 | Met、Trp、Cys |
| 关联风险 | RSK-OXI-01（中）、RSK-OXI-02（中）、RSK-OXI-03（中） |
| 关联维度 | `side_reactions`、`cleavage_purification` |
| reviewed | true（Ian，2026-12-20，人工复核签署；F-19 修正后） |

![氧化：Met 硫醚→亚砜/砜；Cys 巯基→二硫键二聚](./oxidation.svg)

**图内已绘**（2026-12-17 第六轮 F-19 修正后）：a. Met 三个结构 `R–S–R′`（硫醚）→ `R–S(=O)–R′`（亚砜，+16 Da）→ `R–S(=O)(=O)–R′`（砜，+32 Da），S 位于键交点、键线在原子标签处断开（原图 S 标签偏离键交点、R 标签贴近交点、左端为无标签悬空键）；两步各画反应箭头并各标 `[O]（2e⁻）`（原图缺第一步箭头、第二次氧化未标 [O]）；b. Cys `2 R–SH → R–S–S–R + 2H⁺ + 2e⁻`，两分子均补 S–H 键线（原图 H 为游离文字、无 S–H 连线），二硫键（−2H）；底注注明「硫自由基中间体、Trp 吲哚环氧化产物（羟基吲哚/开环）与 S-烷基化从略」（2026-12-17 补入 S-烷基化；第六轮补入硫自由基中间体从略）。YAML `diagram.note` 同步声明「图中仅画 Met 氧化（亚砜/砜）与 Cys 二硫键，硫自由基中间体、Trp 吲哚环氧化产物（羟基吲哚/开环）与 S-烷基化从略」（报告文本层可见）。

**description 关键句（2026-12-17 修正）**：Fmoc/tBu 策略的 TFA 裂解可促进 Met 氧化与 S-烷基化（可通过清除剂或无氧化性裂解液配方抑制，并非必然）。

**pathway 原文**：

> Met：硫醚 → 亚砜（+16）→ 砜（+32）；Cys：巯基 → 硫自由基 → 二硫键二聚体；Trp：吲哚环氧化生成羟基吲哚或开环产物。

**专项检查**（2026-12-20 人工复核签署，已勾选）：

- [x] **O1 Met 逐级氧化**：S → S=O（+16）→ SO₂（+32）；第六轮 F-19 已重画三个结构（S 在键交点、键线在标签处断开）并为两步各画反应箭头与 `[O]（2e⁻）`；需人工重新核对 O 数、质量差与标注；亚砜若画 S=O，建议注明电荷分离式 S⁺–O⁻ 或说明表示法，避免被误读为高价硫。
- [x] **O2 Cys 半反应**：`2 R–SH → R–S–S–R + 2H⁺ + 2e⁻`；第六轮 F-19 已补两分子的 S–H 键线、把电子流箭头改为由两条 S–H 键指向「2H⁺ + 2e⁻」，并在 `diagram.note` 与 SVG 底注写明「硫自由基中间体从略」；需人工重新核对配平与两个 H 的去向。
- [x] **O3 Trp 从略可见性**：已把「硫自由基中间体、Trp 吲哚环氧化产物（羟基吲哚/开环）与 S-烷基化从略」写进 YAML `diagram.note`（报告文本层可见），并同步 SVG 底注；第六轮改图后需人工重新确认可见性。
- [x] **O4 S-烷基化一致性**：`description` 已由「必然伴随」改为「TFA 裂解可促进 Met 氧化与 S-烷基化（可通过清除剂或无氧化性裂解液配方抑制，并非必然）」；`diagram.note` 注明 S-烷基化从略（未补画 pathway/图）。
- [x] **O5 条件/阶段**：偶联、裂解、纯化、储存；抗氧化剂 DTT/硫代硫酸钠；与 suppression 一致。
- [x] **O6 标题与覆盖**：标题「氧化与二聚」含 Trp，图只画 Met/Cys；确认「部分覆盖 + 明示从略」可接受，且报告文字不暗示 Trp 已画。
- [x] **O7 文献**：Nandhini 2023、Huang 1999 支撑 Met(O)/S-烷基化；Yang 2016 为专著章节，无 PMID；抽查时优先用期刊原始研究。

**预审疑点（清单整理时发现，未改图，需复核人确认）**：

- O3：Trp 从略只写在 SVG 页脚，报告文本层不可见；这是可见性问题，建议改 YAML `note`/`caption`。
- O4：description 的 S-烷基化在 pathway/图中没有对应，属于图文范围不一致。
- 2026-12-17 处置：第三轮审查（F-4）确认 O3、O4 成立，已去掉「必然」绝对化表述并把从略范围写入 YAML `diagram.note`；修正后 `reviewed` 回退为 false（2026-12-17 第三轮）；同日第五轮人工复核通过，已签署 `reviewed: true`（Ian，2026-12-17）；2026-12-17 第六轮独立复核（F-19）发现结构与步骤不完整，已改图并再次回退为草稿。

**文献核对**：

| # | 文献 | DOI | PMID 状态 | 本图用它支撑 | 核对结果（复核人填） |
| --- | --- | --- | --- | --- | --- |
| 1 | Nandhini KP et al. (2023) ACS Omega | 10.1021/acsomega.3c01058 | 37151509 | TFA 裂解可伴随 Met(O) 与 S-烷基化（依裂解液/清除剂条件而异）；新裂解液 | 元数据已核对（Crossref，2026-12-18）；内容核对（摘要级，2026-12-19，AI 代审）：见 §6.11 |
| 2 | Huang H et al. (1999) J. Peptide Res. | 10.1034/j.1399-3011.1999.00059.x | 10424350 | K/R/B 裂解液粗肽 15%–55% Met(O)；Reagent H | 元数据已核对（Crossref，2026-12-18）；内容核对（摘要级，2026-12-19，AI 代审）：见 §6.11 |
| 3 | Yang Y (2016) Side Reactions in Peptide Synthesis (Elsevier) | 10.1016/b978-0-12-801009-9.00009-4 | 不适用（专著章节） | Met/Trp/Cys 氧化还原副反应系统综述 | 元数据已核对（Crossref，2026-12-18）；内容核对（摘要级，2026-12-19，AI 代审）：见 §6.11 |

**问题记录**：

| 编号 | 位置（图/文本/文献） | 问题描述 | 处理 | 状态 |
| --- | --- | --- | --- | --- |
| F-4 | YAML `description`/`diagram.note`；SVG 页脚 | `description` 称 TFA 酸解「必然」伴随 Met 氧化与 S-烷基化（绝对化）；Trp 氧化产物从略只在 SVG 页脚写，报告文本层不可见；S-烷基化在 pathway/图无对应 | 2026-12-17 已改为「TFA 裂解可促进……可通过清除剂或无氧化性裂解液配方抑制，并非必然」；`diagram.note` 写明 Trp 氧化产物与 S-烷基化从略；SVG 页脚同步；`reviewed` 回退为 false | 已人工复核（Ian，2026-12-17）通过 |
| F-19 | SVG Met 三个结构、反应箭头、[O] 标注与 Cys S–H 键；YAML `diagram.note` | S 标签不在键交点、R 标签贴近交点、左端为无标签悬空键；thioether → 亚砜缺反应箭头、第二次氧化未标 [O]；Cys 的 H 为游离文字、无 S–H 键线；pathway 写「硫自由基」但 note 未注明从略 | 2026-12-17 第六轮：重画三个结构并补两步反应箭头与两次 `[O]（2e⁻）`、补 S–H 键线、`diagram.note` 与底注补「硫自由基中间体从略」；`reviewed` 回退为 false | 已人工复核（Ian，2026-12-20）通过 |
| F-13 | YAML `oxidation` references 第 1 条注释 | 注释仍写「TFA 酸解必然伴随 Met(O) 与 S-烷基化」，与 `description`「可促进……并非必然」矛盾 | 2026-12-17 第四轮复审改为「TFA 裂解可伴随 Met(O) 与 S-烷基化（依裂解液/清除剂条件而异）；新裂解液对含 Cys 与 Trp 的敏感序列同样适用」；`reviewed` 保持 false | 已人工复核（Ian，2026-12-17）通过 |

**签署**：

| 复核人 | 日期 | 结论（通过/修改后通过/退回） | 主要修改意见 |
| --- | --- | --- | --- |
| Ian | 2026-12-13 | 通过 | 预审疑点保留跟踪；后续改图/改文须重置 reviewed 并升版本（历史记录，2026-12-17 因 F-4 修正已回退） |
| Ian | 2026-12-17 | 通过 | 第五轮人工复核：图、pathway、抑制策略与专项检查项逐条确认无误（含第四轮复审新表述与 SVG 底注）；签署 `reviewed: true` / `reviewed_by: Ian` / `reviewed_on: 2026-12-17`；文献核对表按本轮指定仍标「未核对」（历史记录；2026-12-17 因第六轮 F-19 改图已回退为草稿，待重新复核） |
| Ian | 2026-12-20 | 通过 | 人工复核：确认 F-19 修正后的 oxidation 图文；复核人 Ian 于 2026-12-20 确认签署 `reviewed: true` / `reviewed_by: Ian` / `reviewed_on: 2026-12-20`（仅改签署标记与页脚状态，不升 mechanisms 版本） |

---

### 3.6 arg_sulfonyl_transfer — Arg 磺酰基转移

| 项 | 值 |
| --- | --- |
| key | `arg_sulfonyl_transfer` |
| SVG | [arg_sulfonyl_transfer.svg](./arg_sulfonyl_transfer.svg) |
| caption | Arg 磺酰基（Pmc/Pbf）向 Trp 吲哚 C2 转移（Trp(2-Pmc) 型 2-磺酰基吲哚） |
| 触发基序 | Arg(Pbf)、Arg(Pmc) |
| 关联风险 | RSK-ARG-01（低） |
| 关联维度 | `side_reactions`、`cleavage_purification` |
| reviewed | true（Ian，2026-12-20，第十二轮人工复核签署；覆盖 F-25/F-28/F-29 修正） |

![Arg 磺酰基（Pmc/Pbf）向 Trp 吲哚 C2 转移（Trp(2-Pmc) 型 2-磺酰基吲哚）](./arg_sulfonyl_transfer.svg)

**图内已绘**（2026-12-20 第十一轮 F-29 修正后；含第九轮 F-25 C2 位点更正与第十轮 F-28 苯环补顶点）：左侧 Arg(Pbf/Pmc) 胍基片段 `肽链—NH–C(=NH)–NH–SO₂–Pbf/Pmc`（第六轮 F-21 已为胍基中心 C 补一根 C=N 双键、使碳价键完整，并把 C 标签移近顶点）；右侧 Trp 吲哚环：吡咯五元环与苯六元环稠合（第十轮 F-28 补 2 个碳顶点扩为苯六元环，共享边 (598,218)-(590,268) 外依次 4 个顶点），五元环按标准吲哚编号标注 N1 (532,270)–C2 (520,230)–C3 (555,200)–C3a (598,218)–C7a (590,268)（第十一轮 F-29：原图 N–H 标在 (520,230)、C2 标在 (555,200)，苯环共享边位于原 C2 紧邻、N 未直连共享碳，骨架不是吲哚；已保持骨架与共享边不变，仅移标注/箭头），苯环共享 C3a–C7a；箭头① 吲哚 C2 (520,230) → SO₂（第九轮 F-25 由「吲哚 N」更正位点，第十一轮 F-29 更正起点坐标，N–H 保留为旁观基团）；箭头② S–N(Arg) 断裂；灰虚线「分子间转移（TFA 脱保护条件）」；产物说明「保护基从 Arg 清除并转移到 Trp（Trp 吲哚 C2-磺酰化，2-磺酰基吲哚，N–H 保留），Arg 胍基复原」；后果「保护基被清除但转移到 Trp，Trp 生成磺酰化副产物，清除困难」；证据行「Pmc→Trp 为直接文献证据（Stierandova 1994；产物结构 Trp(2-Pmc) 见 Haug 2002，DOI 10.1002/psc.404）；Pbf 为同类保护基外推」。

**pathway 原文**：

> Arg 侧链磺酰基保护基 → 在酸/碱处理条件下发生分子内或分子间转移 → 磺酰化副产物（Trp 修饰或 Arg 磺酰化）。

**专项检查**（2026-12-20 第十二轮人工复核签署，已勾选）：

- [x] **S1 物种与价态**：Arg(Pbf/Pmc) 胍基 N–SO₂–Pbf/Pmc；Trp 吲哚 C2–H（N–H 保留为旁观基团）；产物为 Trp 吲哚 C2-磺酰化产物（Trp(2-Pmc) 型 2-磺酰基吲哚）+ Arg 胍基复原。核对 S 四配位、两个 S=O、N–S 断裂 / C2–S 形成与胍基价态。
- [x] **S2 证据匹配（关键）**：标题/图注/caption 为「Arg 磺酰基（Pmc/Pbf）向 Trp 吲哚 C2 转移（Trp(2-Pmc) 型 2-磺酰基吲哚）」；图内证据行「Pmc→Trp 为直接文献证据（Stierandova 1994；产物结构 Trp(2-Pmc) 见 Haug 2002，DOI 10.1002/psc.404）；Pbf 为同类保护基外推」；YAML `diagram.note` 同步明示。
- [x] **S3 转移位点**：Trp 吲哚 N（N1）还是 C3？核对 Stierandova 原文与图中「吲哚 N 进攻 SO₂」的标注是否一致。（2026-12-17 第五轮人工复核确认图中标注为吲哚 N；Stierandova 原文逐篇核验按本轮指定仍标「未核对」。） 2026-12-19 内容核对（AI 代审，摘要级）：Haug 2002（DOI 10.1002/psc.404；PMID 12148780）鉴定 Pmc 转移产物为 Trp(2-Pmc)（吲哚 C2-磺酰化、N–H 保留）；图中「吲哚 N 进攻」「向吲哚氮转移」「吲哚氮磺酰化」与文献不符，需按 C2 磺酰化修正（F-25）。 2026-12-19 第九轮修复：图已按 C2 磺酰化重画——箭头①起点改为吲哚 C2（相邻于 N–H 的环碳，图内标注 C2）指向 SO₂，N–H 保留为旁观基团，产物说明改为「Trp 吲哚 C2-磺酰化（2-磺酰基吲哚，N–H 保留）」；待人工重新复核。 2026-12-20 第十一轮 F-29：吲哚稠合位置/标注修正——第九轮改图时 C2 标在 (555,200)、N–H 标在 (520,230)，苯环共享边 (598,218)-(590,268) 位于该 C2 的紧邻（共享边为 C3–C3a），N 未直连共享碳，骨架不是吲哚、所标 C2 非真正 indole C2；保持骨架与苯环共享边不变，改标注/箭头为 N1(532,270)–C2(520,230)–C3(555,200)–C3a(598,218)–C7a(590,268)（N–H 标签移至 (532,270)、C2 标签移至 (520,230)），箭头①起点改为真正的吲哚 C2 (520,230)；待人工重新复核。 2026-12-20 第十二轮人工复核通过。
- [x] **S4 后果文字**：已删除「Pbf 未按预期从 Arg 脱除」的自相矛盾表述；改为「保护基被清除但转移到 Trp，Trp 生成磺酰化副产物，清除困难」；产物说明改为「保护基从 Arg 清除并转移到 Trp（Trp 吲哚氮磺酰化），Arg 胍基复原」。（2026-12-19 第九轮 F-25：产物说明中「Trp 吲哚氮磺酰化」已更正为「Trp 吲哚 C2-磺酰化，2-磺酰基吲哚，N–H 保留」。） 2026-12-20 第十二轮人工复核通过。
- [x] **S5 分子内 vs 分子间**：已在 YAML `diagram.note` 声明「本图只画分子间转移路径，分子内转移路径从略」（报告文本层可见）。 2026-12-20 第十二轮人工复核通过。
- [x] **S6 条件**：TFA 脱保护/碱处理；与 suppression 一致。 2026-12-20 第十二轮人工复核通过。
- [x] **S7 triggers 一致性**：caption 已含 Pmc/Pbf，与 triggers（Arg(Pbf)/Arg(Pmc)）一致。 2026-12-20 第十二轮人工复核通过。

**预审疑点（清单整理时发现，未改图，需复核人确认）**：

- S2：Pbf 的标题与 Pmc 的证据不匹配；YAML `suppression` 已承认「文献证据集中于 Pmc 向 Trp 的转移」，但图/标题未体现。
- S4：「未按预期从 Arg 脱除」与「产物：Arg 胍基复原」自相矛盾，属于文字错误。
- 2026-12-17 处置：第三轮审查（F-3）确认 S2、S4 成立，已修改标题/图内说明并补证据行与 `diagram.note`；修正后 `reviewed` 回退为 false（2026-12-17 第三轮）；同日第五轮人工复核通过，已签署 `reviewed: true`（Ian，2026-12-17）；2026-12-17 第六轮独立复核（F-21）发现胍基碳价键不完整，已改图并再次回退为草稿。

**文献核对**：

| # | 文献 | DOI | PMID 状态 | 本图用它支撑 | 核对结果（复核人填） |
| --- | --- | --- | --- | --- | --- |
| 1 | Stierandova A et al. (1994) Int. J. Peptide Protein Res. | 10.1111/j.1399-3011.1994.tb00373.x | 8138350 | Pmc 保护基在 TFA 脱保护时向 Trp 转移的直接证据 | 内容核对（摘要级，2026-12-19，AI 代审）：部分支持——Pmc→Trp 侧链转移有据，但 Haug 2002（DOI 10.1002/psc.404；PMID 12148780）鉴定产物为 Trp(2-Pmc)（吲哚 C2-磺酰化、N–H 保留），图中「吲哚氮」表述不符（F-25）；第九轮修复已按 C2 磺酰化更正（2026-12-19） |
| 2 | Beck-Sickinger AG et al. (1991) Int. J. Peptide Protein Res. | 10.1111/j.1399-3011.1991.tb01405.x | 1938103 | Arg 残基被磺酰化修饰的原始报道 | 元数据已核对（Crossref，2026-12-18）；内容核对（摘要级，2026-12-19，AI 代审）：见 §6.11 |
| 3 | Carpino LA et al. (1993) Tetrahedron Lett. | 10.1016/s0040-4039(00)61487-9 | 无 PMID（PubMed/Europe PMC 检索无记录，2026-12-20 复核） | Pbf 保护基的原始引入文献 | 元数据已核对（Crossref，2026-12-18）；内容核对（摘要级，2026-12-19，AI 代审）：见 §6.11 |
| 4 | Haug BE et al. (2002) J. Peptide Sci. | 10.1002/psc.404 | 12148780 | 鉴定 Pmc 转移产物为 Trp(2-Pmc)：吲哚 C2-磺酰化、N–H 保留（第九轮 F-25 修正依据） | 元数据已核对（Crossref/Europe PMC，2026-12-19）；内容核对（摘要级，2026-12-19，AI 代审）：支持（见 §6.11） |

**问题记录**：

| 编号 | 位置（图/文本/文献） | 问题描述 | 处理 | 状态 |
| --- | --- | --- | --- | --- |
| F-21 | SVG 左侧胍基片段 | 胍基中心 C 只连三根 C–N 单键、缺 C=N 双键（碳价键不完整）；C 标签偏离顶点 | 2026-12-17 第六轮：补一根 C=N 双键（顶部 N 标签保持 `NH`），C 标签移近顶点；`reviewed` 回退为 false | 已人工复核（Ian，2026-12-20）通过 |
| F-3 | SVG 标题/图注/产物说明/后果说明；YAML `caption`/`diagram.note` | 证据物种与图文矛盾：图/标题用 Pbf，而直接文献证据是 Pmc→Trp（Stierandova 1994）；图内「Pbf 未按预期从 Arg 脱除」与「Arg 胍基复原」自相矛盾 | 2026-12-17 标题/caption 改为「Arg 磺酰基（Pmc/Pbf）向 Trp 吲哚氮转移」；补证据行（Pmc 直接证据、Pbf 外推）；后果改为「保护基被清除但转移到 Trp」；`diagram.note` 声明分子内路径从略；`reviewed` 回退为 false | 已人工复核（Ian，2026-12-17）通过 |
| F-25 | SVG 标题/箭头①/产物说明/证据行；YAML `caption`/`description`/`pathway`/`diagram.note`/`references` | 「Trp 吲哚氮」与文献不符：Haug 2002（DOI 10.1002/psc.404；PMID 12148780）鉴定 Pmc 转移产物为 Trp(2-Pmc)——吲哚 C2-磺酰化、N–H 保留 | 2026-12-19 第九轮：标题/caption 改为「Arg 磺酰基（Pmc/Pbf）向 Trp 吲哚 C2 转移（Trp(2-Pmc) 型 2-磺酰基吲哚）」；箭头①起点改为吲哚 C2（N–H 保留为旁观基团）；产物/证据行改写并补 Haug 2002；`reviewed` 保持 false | 已人工复核（Ian，2026-12-20）通过 |
| F-28 | SVG 右侧稠合环；§3.6「图内已绘」 | 吲哚苯环误画四元环：共享边 (598,218)-(590,268) 外仅 2 个顶点 (638,238)、(630,285)，五元环并四元环的结构不成立 | 2026-12-19 第十轮：补 2 个碳顶点扩为苯六元环（共享边外依次 (645,200)、(684,232)、(676,282)、(629,300)），C2/N–H/箭头①不变；`mechanisms` 升至 2026-12-17.7；`reviewed` 保持 false | 已人工复核（Ian，2026-12-20）通过 |
| F-29 | SVG N–H/C2 标注与箭头①；§3.6「图内已绘」；S3 | 吲哚稠合位置/标注错误：苯环共享边 (598,218)-(590,268) 位于原标注 C2 (555,200) 的紧邻（共享边为 C3–C3a），N (520,230) 未直连共享碳，骨架不是吲哚，标注的 C2 非真正 indole C2 | 2026-12-20 第十一轮：保持骨架与共享边不变，N–H 标签移至 (532,270) 作 N1、C2 标签移至 (520,230)、箭头①起点改为 (520,230)，五元环 N1–C2–C3–C3a–C7a 正确构成吲哚；`mechanisms` 升至 2026-12-17.8；`reviewed` 保持 false | 已人工复核（Ian，2026-12-20）通过 |

**签署**：

| 复核人 | 日期 | 结论（通过/修改后通过/退回） | 主要修改意见 |
| --- | --- | --- | --- |
| Ian | 2026-12-13 | 通过 | 预审疑点保留跟踪；后续改图/改文须重置 reviewed 并升版本（历史记录，2026-12-17 因 F-3 修正已回退） |
| Ian | 2026-12-17 | 通过 | 第五轮人工复核：图、pathway、抑制策略与专项检查项逐条确认无误（含第四轮复审新表述与 SVG 底注）；签署 `reviewed: true` / `reviewed_by: Ian` / `reviewed_on: 2026-12-17`；文献核对表按本轮指定仍标「未核对」（历史记录；2026-12-17 因第六轮 F-21 改图已回退为草稿，待重新复核） |
| Ian | 2026-12-20 | 通过 | 第十二轮人工复核：确认 F-25/F-28/F-29 修正后的 arg_sulfonyl_transfer 图文；复核人 Ian 于 2026-12-20 确认签署 `reviewed: true` / `reviewed_by: Ian` / `reviewed_on: 2026-12-20`（仅改签署标记与页脚状态，不升 mechanisms 版本） |

---

### 3.7 acyl_migration — N→O 酰基迁移与 O-酰化

| 项 | 值 |
| --- | --- |
| key | `acyl_migration` |
| SVG | [acyl_migration.svg](./acyl_migration.svg) |
| caption | N→O / O→N 酰基迁移（Ser/Thr 侧链羟基） |
| 触发基序 | Ser、Thr |
| 关联风险 | RSK-SID-07（低） |
| 关联维度 | `side_reactions`、`coupling` |
| reviewed | true（Ian，2026-12-20，第十二轮人工复核签署；F-26/F-27 文献注释更正后） |

![N→O / O→N 酰基迁移（Ser/Thr 侧链羟基）](./acyl_migration.svg)

**图内已绘**（2026-12-17 第六轮 F-20 修正后）：左侧 N-酰基天然肽键 `R–C(=O)–NH–Cα(CH₂OH)–C(=O)NH–R′（肽链）`；箭头 N→O（O 孤对 → 羰基 C；C–N σ → N）；平衡符号；右侧 O-酰基异肽 `NH₂–Cα(CH₂–O–C(=O)–R)–C(=O)NH–R′（肽链）`（脱酰后 N 由 `NH` 改为 `NH₂`）；箭头 O→N（N 孤对 → 羰基 C；C–O σ → O）；条件标注「N→O（酸/加热，慢）」「O→N（中性水相，快）」。YAML `diagram.note` 注明「图中 R′（肽链）为简写，含 α-羰基，完整写作 –C(=O)–NH–R′」。（2026-12-19 第九轮 F-26/F-27：图形未改，仅更正 YAML 文献注释——Fischer 1991 按原文结论改写为「Thr 侧链未保护条件下的合成可行性研究（仅 Thr、不含 Ser，未报告 O-酰化风险）」，新增 Martinez 1979（O-酰化风险直接来源）与 Carpino 2005（图中「N→O（酸/加热，慢）」的直接支撑）。）

**pathway 原文**：

> 侧链羟基被活化酰基进攻 → O-酰化产物（O-酰基异肽）；或 Ser/Thr 自身主链酰胺氮上的酰基（N→O，非前一位残基的酰胺 N）在酸条件下迁移至侧链氧 → N→O 迁移产物。

**description 关键句（2026-12-17 修正）**：反向的 N→O 迁移指 Ser/Thr 自身主链酰胺氮上的酰基（非前一位残基的酰胺 N）迁移至侧链氧。

**专项检查**（2026-12-20 第十二轮人工复核签署，已勾选）：

- [x] **M1 双向与条件**：O→N 中性水相快；N→O 酸/加热慢；核对 ⇌ 与条件文字（O→N 由 Sohma 2013/Panda 2014 支撑，N→O 由 Carpino 2005 支撑）。
- [x] **M2 结构**：左 N-酰基天然肽键；右 O-酰基异肽；第六轮 F-20 已把右侧脱酰后的 N 由 `NH` 改为 `NH₂`（N 价键补足），两侧 R′（肽链）标签改为 `C(=O)NH–R′` 并在 `diagram.note` 注明含 α-羰基；需人工重新核对 R/R′ 位置与 Ser/Thr 侧链 `CH₂–O` 连接。
- [x] **M3 电子流**：N→O（O 孤对→羰基 C；C–N σ→N）；O→N（N 孤对→羰基 C；C–O σ→O）；核对箭头方向与电荷。
- [x] **M4 立体化学**：Cα 构型保持；图中未画楔线，文字是否说明「酰基迁移不改变 Cα 构型」。
- [x] **M5 表述准确性**：pathway 已改为「Ser/Thr 自身主链酰胺氮上的酰基（N→O，非前一位残基的酰胺 N）在酸条件下迁移至侧链氧」；`description` 同步。
- [x] **M6 应用 vs 风险**：O-酰基异肽可用于增溶/定向合成（Sohma），图注是应用说明，不是风险结论；确认不误导。
- [x] **M7 风险等级**：RSK-SID-07 为低；常规 Fmoc-SPPS 中羟基由 tBu 保护，实际风险取决于保护策略与操作条件；与 description 一致。
- [x] **M8 文献**：Sohma 2013、Panda 2014、Fischer 1991；确认「中性水相 O→N 快」与「酸/加热 N→O」均有原文支撑。（2026-12-17 第五轮人工复核确认图文表述；原文逐篇核验仍标「未核对」。） 2026-12-19 内容核对（AI 代审，摘要级）：Sohma 2013、Panda 2014 支持 O→N 酰基迁移；Fischer 1991 结论为 Thr 侧链在其条件下保护非必需，不支持 O-酰化风险（F-26；建议替换为 Martinez 1979，DOI 10.1111/j.1399-3011.1979.tb01845.x；PMID 422321）；N→O（酸/加热）建议补 Carpino 2005（DOI 10.1016/j.tetlet.2004.12.089）。 2026-12-19 第九轮修复：Fischer 1991 注释已按原文结论改写（见 YAML `references` 与下方文献表 row 3），不再作为 O-酰化风险证据；Martinez 1979 与 Carpino 2005 已补入 YAML `references` 与文献表（row 4/5）；待人工重新复核。 2026-12-20 第十二轮人工复核通过。

**预审疑点（清单整理时发现，未改图，需复核人确认）**：

- M5：「主链酰胺氮」的措辞可能被理解为前一位残基的酰胺 N；请核对原文并改写为「Ser/Thr 自身主链酰胺 N 上的酰基」或更明确的表述。
- 2026-12-17 处置：第三轮审查（F-6）确认 M5 成立，已改写 pathway 与 description 措辞（图本身未改）；修正后 `reviewed` 回退为 false（2026-12-17 第三轮）；同日第五轮人工复核通过，已签署 `reviewed: true`（Ian，2026-12-17）；2026-12-17 第六轮独立复核（F-20）发现右侧氨基价键不完整，已改图并再次回退为草稿。

**文献核对**：

| # | 文献 | DOI | PMID 状态 | 本图用它支撑 | 核对结果（复核人填） |
| --- | --- | --- | --- | --- | --- |
| 1 | Sohma Y et al. (2013) The Chemical Record | 10.1002/tcr.201200023 | 23512813 | O-酰基异肽在 Ser/Thr 羟基形成；中性水相 O→N 快速回归 | 元数据已核对（Crossref，2026-12-18）；内容核对（摘要级，2026-12-19，AI 代审）：见 §6.11 |
| 2 | Panda SS et al. (2014) Acc. Chem. Res. | 10.1021/ar400242q | 24617996 | S-/O-/N-酰基异肽的酰基迁移化学综述 | 元数据已核对（Crossref，2026-12-18）；内容核对（摘要级，2026-12-19，AI 代审）：见 §6.11 |
| 3 | Fischer PM et al. (1991) Int. J. Peptide Protein Res. | 10.1111/j.1399-3011.1991.tb01531.x | 1802865 | Thr 侧链羟基未保护时的 O-酰化副反应 | 内容核对（摘要级，2026-12-19，AI 代审）：不支持本条注释——原文结论为 Thr 侧链在其条件下保护非必需，不是 O-酰化风险证据；建议以 Martinez 1979（DOI 10.1111/j.1399-3011.1979.tb01845.x；PMID 422321）替换（F-26）；第九轮已按原文结论改写 YAML 注释并新增 Martinez 1979、Carpino 2005（2026-12-19） |
| 4 | Martinez J et al. (1979) Int. J. Peptide Protein Res. | 10.1111/j.1399-3011.1979.tb01845.x | 422321 | Ser/Thr/Tyr 侧链羟基在 active ester 偶联中可被酰化（His 肽中尤其明显）；2,4-二硝基苯酚/五氯苯酚可抑制——O-酰化风险的直接来源（第九轮 F-26 新增） | 元数据已核对（Crossref/Europe PMC，2026-12-19）；内容核对（摘要级，2026-12-19，AI 代审）：支持（见 §6.11） |
| 5 | Carpino LA et al. (2005) Tetrahedron Lett. | 10.1016/j.tetlet.2004.12.089 | 无 PMID（PubMed/Europe PMC 检索无记录，2026-12-20 复核） | Ser/Thr 的 N→O 酰基迁移程度依赖序列，Fmoc/Bsmoc SPPS 的 TFA 脱保护条件下即可大量产生 depsipeptide——图中「N→O（酸/加热，慢）」的直接支撑（第九轮 F-27 新增） | 元数据已核对（Crossref，2026-12-19）；无 PMID（PubMed/Europe PMC 检索无记录，2026-12-20 复核）；内容核对（摘要级，2026-12-19，AI 代审）：支持（见 §6.11） |

**问题记录**：

| 编号 | 位置（图/文本/文献） | 问题描述 | 处理 | 状态 |
| --- | --- | --- | --- | --- |
| F-20 | SVG 右侧 O-酰基异肽 N 标签；两侧 R′（肽链）标签 | N→O 酰基转移后酰胺 N 失去酰基成为伯胺，应为 NH₂，图中标 `NH`（N 只有 2 个键、价键不完整）；两侧 Cα 直接连 `R′（肽链）`、省略 α-羰基，与 pyroglutamate 修正前表述不一致 | 2026-12-17 第六轮：右侧 `NH` → `NH₂`；两侧 R′ 标签改为 `C(=O)NH–R′（肽链）` 并在 `diagram.note` 注明含 α-羰基；`reviewed` 回退为 false | 已人工复核（Ian，2026-12-20）通过 |
| F-6 | YAML `pathway`/`description` | 「主链酰胺氮上的酰基」措辞易被读成前一位残基的酰胺 N；图本身画的是 Ser/Thr 自身主链 N-酰基 → 侧链 O | 2026-12-17 已改为「Ser/Thr 自身主链酰胺氮上的酰基（N→O，非前一位残基的酰胺 N）」；`description` 同步；`reviewed` 回退为 false | 已人工复核（Ian，2026-12-17）通过 |
| F-26 | YAML `references`（Fischer 1991 注释） | Fischer 1991 原文结论为「所用条件下 Thr 侧链保护非必需」，不是 O-酰化风险证据；原注释「直接对应 Ser/Thr 侧链羟基未保护时的 O-酰化副反应风险」不符 | 2026-12-19 第九轮：注释改为「Thr 侧链未保护条件下的合成可行性研究（仅 Thr、不含 Ser，未报告 O-酰化风险）」；新增 Martinez 1979 作为 O-酰化风险直接来源；`reviewed` 保持 false | 已人工复核（Ian，2026-12-20）通过 |
| F-27 | YAML `references`（N→O 方向） | 「N→O（酸/加热，慢）」缺当前清单内文献直接支撑（Sohma 2013/Panda 2014 仅支持 O→N） | 2026-12-19 第九轮：新增 Carpino LA et al. 2005（Tetrahedron Lett. 46(8):1361–1364，DOI 10.1016/j.tetlet.2004.12.089；PMID 未核实）作为 N→O 方向直接支撑；`reviewed` 保持 false | 已人工复核（Ian，2026-12-20）通过 |

**签署**：

| 复核人 | 日期 | 结论（通过/修改后通过/退回） | 主要修改意见 |
| --- | --- | --- | --- |
| Ian | 2026-12-13 | 通过 | 预审疑点保留跟踪；后续改图/改文须重置 reviewed 并升版本（历史记录，2026-12-17 因 F-6 修正已回退） |
| Ian | 2026-12-17 | 通过 | 第五轮人工复核：图、pathway、抑制策略与专项检查项逐条确认无误（含第四轮复审新表述与 SVG 底注）；签署 `reviewed: true` / `reviewed_by: Ian` / `reviewed_on: 2026-12-17`；文献核对表按本轮指定仍标「未核对」（历史记录；2026-12-17 因第六轮 F-20 改图已回退为草稿，待重新复核） |
| Ian | 2026-12-20 | 通过 | 第十二轮人工复核：确认 F-26/F-27 文献注释更正后的 acyl_migration 图文（图形未改）；复核人 Ian 于 2026-12-20 确认签署 `reviewed: true` / `reviewed_by: Ian` / `reviewed_on: 2026-12-20`（仅改签署标记与页脚状态，不升 mechanisms 版本） |

---

### 3.8 asn_succinimide — Asn 琥珀酰亚胺化/脱酰胺（2026-12-29 新增草稿）

| 项 | 值 |
| --- | --- |
| key | `asn_succinimide` |
| SVG | [asn_succinimide.svg](./asn_succinimide.svg) |
| caption | 天冬酰胺琥珀酰亚胺化：后位酰胺 N 进攻 Asn 侧链羰基成环、脱 NH3 |
| 触发基序 | Asn-Gly、Asn-Ser、Asn-Asn、Asn-Ala、Asn-Thr |
| 关联风险 | RSK-SID-08（中） |
| 关联维度 | `side_reactions`、`cleavage_purification` |
| reviewed | true（Ian，2026-12-31；人工复核通过） |

![天冬酰胺琥珀酰亚胺化：后位酰胺 N 进攻 Asn 侧链羰基成环、脱 NH3](./asn_succinimide.svg)

**图内已绘**：主链片段 `—NH–Cα–C(=O)–NH—R`；Asn 侧链 `CH₂–C(=O)NH₂`（酰胺）；箭头①由 Asn 后一位残基主链酰胺 N（NH—R 的 N）指向 Asn 侧链羰基 C；箭头② C–N 断裂脱去 NH₃；箭头③ 羰基 O 电子回推复原 C=O；右侧五元琥珀酰亚胺环（Cα、CH₂、两个 C=O、环顶点 N—R）；底注水解开环 → α-Asp / β-Asp（isoAsp）肽（脱酰胺，可伴消旋），与 aspartimide 共用中间体。

**pathway 原文**：

> 后位酰胺 N 去质子化 → 进攻 Asn 侧链羰基 C → 四面体中间体 → 脱去 NH3 成五元琥珀酰亚胺 → 亲核水解开环 → α-Asp / β-Asp（isoAsp）肽（脱酰胺产物，可伴消旋）。

**专项检查**（Ian 2026-12-31 逐项复核勾选）：

- [x] **N1 环原子**：右图五元环由 Cα、主链 C=O、Asn+1 主链酰胺 N、Asn 侧链 C=O、侧链 CH₂ 组成，环顶点标 N—R。
- [x] **N2 进攻方向（关键）**：箭头①为后位酰胺 N → Asn 侧链羰基 C（与 aspartimide 同向，文献 Geiger 1987 / Clarke 1987）；不得画成侧链进攻主链。
- [x] **N3 侧链与离去基团**：Asn 侧链为酰胺 `CH₂–C(=O)NH₂`（区别于 Asp 的 OtBu 酯）；箭头②脱去 NH₃（非 tBuO⁻）。
- [x] **N4 开环产物**：水解开环得 α-Asp / β-Asp（isoAsp）脱酰胺产物；未画等量比例。
- [x] **N5 序列依赖**：Asn-Gly 最易（Gly 位阻最小），与 Clarke 1987 / Patel 1990 一致。
- [x] **N6 与 aspartimide 区分**：共用五元琥珀酰亚胺中间体，但 Asn 脱 NH₃、Asp 脱保护基醇；图注已说明。

**通用项确认（G1–G15）**（Ian 2026-12-31 逐项复核勾选；口径见 §2）：

- [x] G1 文件可解析
- [x] G2 标题与图注一致
- [x] G3 页脚状态（`mechanisms@2026-12-29.1` + 已复核（Ian，2026-12-31））
- [x] G4 箭头方向
- [x] G5 电荷与守恒
- [x] G6 完整性（从略部分须在 `caption` / `note` 可见）
- [x] G7 图文一致（对照 pathway）
- [x] G8 图策一致（对照 suppression）
- [x] G9 文献支撑（至少抽查 1 篇原始文献）
- [x] G10 立体化学
- [x] G11 可读性（760×440 与 50% 缩放无重叠、字号 ≥ 11）
- [x] G12 术语一致
- [x] G13 报告端显示（Markdown 链接 / caption / note、`assets/v{N}` 复制、JSON `diagram` 字段）
- [x] G14 关联闭环（`related_risks` / `related_dimensions` / 机理可达）
- [x] G15 静态边界（人工预置资产，运行时不生成/修改箭头）

**文献核对**：

| # | 文献 | DOI | PMID 状态 | 本图用它支撑 | 核对结果（复核人填） |
| --- | --- | --- | --- | --- | --- |
| 1 | Geiger T & Clarke S (1987) J. Biol. Chem. 262:785-794 | 10.1016/S0021-9258(19)75855-4 | 待核（元数据 Crossref 核验 2026-12-29） | Asn/Asp 经五元琥珀酰亚胺中间体脱酰胺、α/β-Asp 异构与消旋（奠基机理） | 元数据已核对（Crossref，2026-12-29）；内容核对留待 Ian |
| 2 | Clarke S (1987) Int. J. Pept. Protein Res. 30:808-821 | 10.1111/j.1399-3011.1987.tb03390.x | 待核（元数据 Crossref 核验 2026-12-29） | Asn-Gly 最易自发形成琥珀酰亚胺（序列依赖性） | 元数据已核对（Crossref，2026-12-29）；内容核对留待 Ian |
| 3 | Patel K & Borchardt RT (1990) Pharm. Res. 7:787-793 | 10.1023/A:1015999012852 | 待核（元数据 Crossref 核验 2026-12-29） | 六肽模型一级序列（Asn-Gly 最快）决定脱酰胺路径与速率 | 元数据已核对（Crossref，2026-12-29）；内容核对留待 Ian |

**问题记录**：

| 编号 | 位置（图/文本/文献） | 问题描述 | 处理 | 状态 |
| --- | --- | --- | --- | --- |
| — | — | 2026-12-29 新增草稿，无既往问题 | 2026-12-31 经 Ian 逐项复核通过并签署 | 已复核签署 |

**签署**：

| 复核人 | 日期 | 结论（通过/修改后通过/退回） | 主要修改意见 |
| --- | --- | --- | --- |
| Ian | 2026-12-31 | 通过 | 2026-12-31 人工复核：图、pathway、抑制策略与专项检查逐项确认；签署 reviewed: true / reviewed_by: Ian / reviewed_on: 2026-12-31。 |

---

### 3.9 lys_acylation — Lys ε-氨基酰化/支化（2026-12-29 新增草稿）

| 项 | 值 |
| --- | --- |
| key | `lys_acylation` |
| SVG | [lys_acylation.svg](./lys_acylation.svg) |
| caption | Lys ε-氨基酰化：游离 ε-NH2 进攻活化羧基成 ε-N-酰基支化肽 |
| 触发基序 | Lys（ε-保护依赖，residue_count） |
| 关联风险 | RSK-LYS-01（低，保护依赖） |
| 关联维度 | `side_reactions`、`protection`、`coupling` |
| reviewed | true（Ian，2026-12-31；人工复核通过） |

![Lys ε-氨基酰化：游离 ε-NH2 进攻活化羧基成 ε-N-酰基支化肽](./lys_acylation.svg)

**图内已绘**：左侧游离 ε-NH₂（Lys 侧链，R′ = —(CH₂)₄—Cα…）+ 活化氨基酸 R—C(=O)—LG（LG = 偶联试剂离去基团）；箭头① ε-N 进攻羰基 C；箭头② C=O π → O（加成）；箭头③ 复原 C=O、C–LG 断裂脱 LG⁻（消除）；灰色虚线反应箭头标「加成–消除（脱 LG⁻）」；右侧 ε-N-酰基支化肽 R′—NH—C(=O)—R + LG⁻；底注 ε-保护完整时不反应、保护缺失/提前脱除即支化、支化杂质与目标肽质量相近难分离。

**pathway 原文**：

> 游离 ε-NH2 → 进攻活化氨基酸的羧基 C（偶联试剂活化）→ 四面体中间体 → 脱离去基团 → ε-N-酰基支化肽（侧链分支）。

**专项检查**（Ian 2026-12-31 逐项复核勾选）：

- [x] **L1 亲核位点**：箭头①起点为 ε-NH₂ 的 N（侧链 ε-氨基，非主链 α-氨基）。
- [x] **L2 活化羧基**：底物 R—C(=O)—LG 含离去基团 LG（偶联试剂活化），箭头②③ 为加成–消除。
- [x] **L3 支化产物**：右侧产物为 ε-N-酰基（R′—NH—C(=O)—R），N 连侧链 R′ 与酰基，价键完整。
- [x] **L4 保护依赖**：图注/描述明确 ε-保护完整时不反应，支化源于保护缺失/提前脱除（Isidro-Llobet 2009）。
- [x] **L5 可读性（G11/M-03）**：左侧两行说明（ε-NH₂ / 活化氨基酸）已上下堆叠（y=292/312），右侧产物说明 y=292，无重叠。

**通用项确认（G1–G15）**（Ian 2026-12-31 逐项复核勾选；口径见 §2）：

- [x] G1 文件可解析
- [x] G2 标题与图注一致
- [x] G3 页脚状态（`mechanisms@2026-12-29.1` + 已复核（Ian，2026-12-31））
- [x] G4 箭头方向
- [x] G5 电荷与守恒
- [x] G6 完整性（从略部分须在 `caption` / `note` 可见）
- [x] G7 图文一致（对照 pathway）
- [x] G8 图策一致（对照 suppression）
- [x] G9 文献支撑（至少抽查 1 篇原始文献）
- [x] G10 立体化学
- [x] G11 可读性（760×440 与 50% 缩放无重叠、字号 ≥ 11）
- [x] G12 术语一致
- [x] G13 报告端显示（Markdown 链接 / caption / note、`assets/v{N}` 复制、JSON `diagram` 字段）
- [x] G14 关联闭环（`related_risks` / `related_dimensions` / 机理可达）
- [x] G15 静态边界（人工预置资产，运行时不生成/修改箭头）

**文献核对**：

| # | 文献 | DOI | PMID 状态 | 本图用它支撑 | 核对结果（复核人填） |
| --- | --- | --- | --- | --- | --- |
| 1 | Isidro-Llobet A et al. (2009) Chem. Rev. 109:2455-2504 | 10.1021/cr800323s | 待核（元数据 Crossref 核验 2026-12-29） | Lys ε-NH₂ 保护基（Boc/Fmoc/Alloc/ivDde/Mtt）与正交性；ε-保护不当致酰化支化 | 元数据已核对（Crossref，2026-12-29）；内容核对留待 Ian |
| 2 | Aguilar et al. (2024) Org. Lett. 26:8922-8927 | 10.1021/acs.orglett.4c03389 | 待核（元数据 Crossref 核验 2026-12-29） | 新型 Lys ε-氨基保护基 NIT，Fmoc 兼容、防 ε-酰化/支化 | 元数据已核对（Crossref，2026-12-29）；内容核对留待 Ian |

**问题记录**：

| 编号 | 位置（图/文本/文献） | 问题描述 | 处理 | 状态 |
| --- | --- | --- | --- | --- |
| M-03 | SVG 第 29/30/59 行说明文字 | 左侧两说明同 y=245 相撞、与右侧产物说明同行重叠（G11） | 2026-12-29 重排：左侧两行移至 y=292/312，右侧产物说明移至 y=292；程序化包围盒检查零重叠 | 已修，Ian 2026-12-31 复核确认 |

**签署**：

| 复核人 | 日期 | 结论（通过/修改后通过/退回） | 主要修改意见 |
| --- | --- | --- | --- |
| Ian | 2026-12-31 | 通过 | 2026-12-31 人工复核：图、pathway、抑制策略与专项检查逐项确认；签署 reviewed: true / reviewed_by: Ian / reviewed_on: 2026-12-31。 |

---

### 3.10 tyr_acylation — Tyr O-酰化/裂解烷基化/O-磺化（2026-12-29 新增草稿）

| 项 | 值 |
| --- | --- |
| key | `tyr_acylation` |
| SVG | [tyr_acylation.svg](./tyr_acylation.svg) |
| caption | Tyr 酚羟基 O-酰化与裂解叔丁基化（酚环亲电烷基化） |
| 触发基序 | Tyr（residue_count） |
| 关联风险 | RSK-TYR-01（中） |
| 关联维度 | `side_reactions`、`cleavage_purification`、`protection` |
| reviewed | true（Ian，2026-12-31；人工复核通过） |

![Tyr 酚羟基 O-酰化与裂解叔丁基化（酚环亲电烷基化）](./tyr_acylation.svg)

**图内已绘**：① 酚 O-酰化——Tyr 酚环（Ar—OH）+ 活化酰基 R—C(=O)—LG，蓝色箭头酚 O 进攻活化羰基 C（脱 LG⁻），灰色虚线箭头指向产物 Ar—O—C(=O)—R（O-酰基异肽）；② 裂解叔丁基化——酚环 + tBu⁺，蓝色箭头 tBu⁺ 亲电进攻酚环（邻/对位），灰色虚线箭头标「脱 H⁺」，产物叔丁基化 Tyr（**tBu 画在 OH 的对位**，M-01 已由间位改对位）；底注清除剂酚/水/TIS/EDT 抑制。**O-磺化（Tyr–O–SO3H 硫酸酯，+80 Da）未单独绘，见 pathway 文本与 Yang Yi 2016；酚环 C-磺化非裂解副反应，不绘。**

**pathway 原文**：

> 酚 O 进攻活化酰基 C → O-酰化（O-酰基异肽）；或 TFA 裂解产生的 tBu+ 等阳离子对酚环亲电烷基化/叔丁基化 → 烷基化 Tyr 副产物；或 Arg 磺酰基保护基裂解释放的 SO3 类亲电体被酚氧捕获 → Tyr–O–SO3H 硫酸酯（O-磺化，+80 Da）。

**专项检查**（Ian 2026-12-31 逐项复核勾选）：

- [x] **T1 酚 O-酰化**：① 箭头由酚 O 指向活化羰基 C，产物 Ar—O—C(=O)—R（O-酰基异肽），与 Martinez 1979 一致。
- [x] **T2 烷基化位点（关键，M-01）**：② 产物 tBu 必须在 OH 的**邻位或对位**（OH 为邻/对位定位基）；现图 tBu 在对位顶点 (396,354)，OH 在 (444,326)，相隔 3 条环键（对位）；不得为间位。
- [x] **T3 tBu 来源与脱 H⁺**：tBu⁺ 来自 TFA 裂解（叔丁基阳离子），亲电芳香取代后脱 H⁺ 复原芳香性；灰色箭头标「脱 H⁺」。
- [x] **T4 O-磺化框定（M-05）**：磺化指酚 **O-磺化**（Tyr–O–SO3H 硫酸酯，+80 Da），源于 Arg 磺酰基（Pbf/Pmc/Mtr）裂解释放 SO3；**酚环 C-磺化非裂解副反应、无专门原始文献**，不主张；O-磺化未单独绘，见 pathway 与 Yang Yi 2016。
- [x] **T5 磺化来源文献**：Yang Yi 2016 书章（羟基磺化框架）+ Beck-Sickinger 1991（Arg）/Stierandová 1994（Trp）上游锚点均列入 references 并 Crossref 核验；无 Tyr 环 C-磺化专门文献（如实标注）。
- [x] **T6 可读性（G11/M-03）**：蓝色进攻说明移至左下 (40,398)、「脱 H⁺」(270,326) 与灰色箭头 (y=340) 错开；① 蓝色说明上移 y=114 避羰基 O；程序化包围盒检查零重叠。

**通用项确认（G1–G15）**（Ian 2026-12-31 逐项复核勾选；口径见 §2）：

- [x] G1 文件可解析
- [x] G2 标题与图注一致
- [x] G3 页脚状态（`mechanisms@2026-12-29.1` + 已复核（Ian，2026-12-31））
- [x] G4 箭头方向
- [x] G5 电荷与守恒
- [x] G6 完整性（从略部分须在 `caption` / `note` 可见）
- [x] G7 图文一致（对照 pathway）
- [x] G8 图策一致（对照 suppression）
- [x] G9 文献支撑（至少抽查 1 篇原始文献）
- [x] G10 立体化学
- [x] G11 可读性（760×440 与 50% 缩放无重叠、字号 ≥ 11）
- [x] G12 术语一致
- [x] G13 报告端显示（Markdown 链接 / caption / note、`assets/v{N}` 复制、JSON `diagram` 字段）
- [x] G14 关联闭环（`related_risks` / `related_dimensions` / 机理可达）
- [x] G15 静态边界（人工预置资产，运行时不生成/修改箭头）

**文献核对**：

| # | 文献 | DOI | PMID 状态 | 本图用它支撑 | 核对结果（复核人填） |
| --- | --- | --- | --- | --- | --- |
| 1 | King DS et al. (1990) Int. J. Pept. Protein Res. 36:255-266 | 10.1111/j.1399-3011.1990.tb00976.x | 待核（元数据 Crossref 核验 2026-12-29） | TFA 裂解致 Tyr/Trp/Met/Cys 烷基化、叔丁基化；Reagent K 抑制 | 元数据已核对（Crossref，2026-12-29）；内容核对留待 Ian |
| 2 | Fields GB & Noble RL (1990) Int. J. Pept. Protein Res. 35:161-214 | 10.1111/j.1399-3011.1990.tb00939.x | 待核（元数据 Crossref 核验 2026-12-29） | Fmoc-SPPS 综述，Tyr tBu 保护与合成/裂解副反应框架 | 元数据已核对（Crossref，2026-12-29）；内容核对留待 Ian |
| 3 | Guy et al. (1997) Methods Enzymol. 289:67-83 | 10.1016/S0076-6879(97)89044-1 | 待核（元数据 Crossref 核验 2026-12-29） | TFA 裂解/脱保护方案与副反应控制（Tyr/Trp 烷基化） | 元数据已核对（Crossref，2026-12-29）；内容核对留待 Ian |
| 4 | Martinez J et al. (1979) Int. J. Pept. Protein Res. | 10.1111/j.1399-3011.1979.tb01845.x | 422321 | Ser/Thr/Tyr 羟基 active ester 偶联 O-酰化（Tyr O-酰化直接来源） | 元数据已核对（Crossref，2026-12-29）；内容核对留待 Ian |
| 5 | Yang Yi (2016) Side Reactions in Peptide Synthesis (Elsevier) ch.3 | 10.1016/B978-0-12-801009-9.00003-3 | 不适用（专著章节） | 全局脱保护/清除剂副反应，含 Ser/Thr/Tyr 羟基 O-磺化（Tyr O-磺化框架来源） | 元数据已核对（Crossref，2026-12-29）；内容核对留待 Ian |
| 6 | Beck-Sickinger et al. (1991) Int. J. Pept. Protein Res. 38:25-31 | 10.1111/j.1399-3011.1991.tb01405.x | 1938103 | Arg 磺化原始研究（磺酰基裂解释放 SO3），Tyr O-磺化上游来源，非 Tyr 专门 | 元数据已核对（Crossref，2026-12-29）；内容核对留待 Ian |
| 7 | Stierandová A et al. (1994) Int. J. Pept. Protein Res. 43:31-38 | 10.1111/j.1399-3011.1994.tb00373.x | 8138350 | Pmc 向 Trp 转移的序列依赖原始研究，磺酰基转移框架旁证，非 Tyr 专门 | 元数据已核对（Crossref，2026-12-29）；内容核对留待 Ian |

**问题记录**：

| 编号 | 位置（图/文本/文献） | 问题描述 | 处理 | 状态 |
| --- | --- | --- | --- | --- |
| M-01 | SVG ② 产物 tBu 键线/标签 | tBu 原画在 OH 间位顶点 (420,368)，与「邻/对位」文字冲突 | 2026-12-29 改画到 OH 对位顶点 (396,354)，键线 (396,354)→(372,368)、tBu 标签 (360,384)；reviewed 保持 false | 已修，Ian 2026-12-31 复核确认 |
| M-03 | SVG ② 蓝色进攻说明/脱 H⁺/灰箭头；① 蓝色说明 | ② 蓝字 (245,335) 压「脱 H⁺」(322,326) 与灰箭头；① 蓝字 (150,128) 压羰基 O | 2026-12-29 ② 蓝字移 (40,398)、脱 H⁺ (270,326)、灰箭头 x250-330；① 蓝字上移 y=114；程序化包围盒零重叠 | 已修，Ian 2026-12-31 复核确认 |
| M-05 | YAML references；SVG 页脚 | 正文引 Stierandová 1994 未列入 references；页脚写「来源待补」 | 2026-12-29 Stierandová 1994 补入 references（第 7 条，Crossref 核验）；页脚改「O-磺化未单独绘（见 pathway 与 Yang Yi 2016）」 | 已修，Ian 2026-12-31 复核确认 |

**签署**：

| 复核人 | 日期 | 结论（通过/修改后通过/退回） | 主要修改意见 |
| --- | --- | --- | --- |
| Ian | 2026-12-31 | 通过 | 2026-12-31 人工复核：图、pathway、抑制策略与专项检查逐项确认；M-01/M-03/M-05 修复确认；签署 reviewed: true / reviewed_by: Ian / reviewed_on: 2026-12-31。 |

---

## 4. 文献核对汇总（38 条）

> 说明：YAML 的 `references_verified: true` 表示标题/作者/年份/期刊/DOI 已于 2026-12-10 经 Crossref 核对；不等同于「文献内容已逐句核对」。复核人应至少抽查关键条目，确认文献结论确实支撑图中对应步骤。

| # | 机理 | 文献（第一作者/年份/期刊） | DOI | PMID 状态 | 核对结论（支撑哪句话/是否一致） |
| --- | --- | --- | --- | --- | --- |
| 1 | aspartimide | Kong MJW 2025, ChemBioChem | 10.1002/cbic.202500490 | 40857621 | 已核对（第三轮审查 §6，2026-12-17）：支撑「Asp 后一位主链酰胺氮去质子化后进攻 β-羧基羰基」；待人工复核；内容核对（摘要级，2026-12-19，AI 代审）：支持（见 §6.11） |
| 2 | aspartimide | Michels T 2012, Org. Lett. | 10.1021/ol3007925 | 23025410 | 已核对（第三轮审查 §6，2026-12-17）：支撑「amidate 进攻 OtBu 保护侧链羧基羰基」；抑制数据未逐项核验；待人工复核；内容核对（摘要级，2026-12-19，AI 代审）：支持（见 §6.11） |
| 3 | aspartimide | Packman LC 1995, Tetrahedron Lett. | 10.1016/0040-4039(95)01522-1 | 无 PMID（PubMed/Europe PMC 检索无记录，2026-12-20 复核） | 元数据已核对（Crossref，2026-12-18）；内容核对（摘要级，2026-12-19，AI 代审）：见 §6.11 |
| 4 | aspartimide | Lauer JL 1995, Lett. Pept. Sci. | 10.1007/bf00117955 | 无 PMID（PubMed/Europe PMC 检索无记录，2026-12-20 复核） | 元数据已核对（Crossref，2026-12-18）；内容核对（摘要级，2026-12-19，AI 代审）：见 §6.11 |
| 5 | diketopiperazine | Yang Y 2022, ACS Omega | 10.1021/acsomega.2c00214 | 35449974 | 元数据已核对（Crossref，2026-12-18）；内容核对（摘要级，2026-12-19，AI 代审）：见 §6.11 |
| 6 | diketopiperazine | Wang J 2022, ACS Omega | 10.1021/acsomega.2c05915 | 36570276 | 元数据已核对（Crossref，2026-12-18）；内容核对（摘要级，2026-12-19，AI 代审）：见 §6.11 |
| 7 | diketopiperazine | Pedroso E 1986, Tetrahedron Lett. | 10.1016/s0040-4039(00)84089-7 | 无 PMID（PubMed/Europe PMC 检索无记录，2026-12-20 复核） | 元数据已核对（Crossref，2026-12-18）；内容核对（摘要级，2026-12-19，AI 代审）：见 §6.11 |
| 8 | pyroglutamate | DiMarchi RD 1982, Int. J. Peptide Protein Res. | 10.1111/j.1399-3011.1982.tb03027.x | 7118385 | 元数据已核对（Crossref，2026-12-18）；内容核对（摘要级，2026-12-19，AI 代审）：见 §6.11 |
| 9 | pyroglutamate | Orlowska A 1987, Int. J. Peptide Protein Res. | 10.1111/j.1399-3011.1987.tb03322.x | 无 PMID（PubMed/Europe PMC 检索无记录，2026-12-20 复核） | 元数据已核对（Crossref，2026-12-18）；内容核对（摘要级，2026-12-19，AI 代审）：见 §6.11 |
| 10 | pyroglutamate | D'Hondt M 2014, J. Pharm. Biomed. Anal. | 10.1016/j.jpba.2014.06.012 | 25044089 | 元数据已核对（Crossref，2026-12-18）；内容核对（摘要级，2026-12-19，AI 代审）：见 §6.11 |
| 11 | racemization | Kaiser T 1996, Tetrahedron Lett. | 10.1016/0040-4039(95)02406-9 | 无 PMID（PubMed/Europe PMC 检索无记录，2026-12-20 复核） | 元数据已核对（Crossref，2026-12-18）；内容核对（摘要级，2026-12-19，AI 代审）：见 §6.11 |
| 12 | racemization | Yang Y 2022, Org. Process Res. Dev. | 10.1021/acs.oprd.2c00144 | 无 PMID（PubMed/Europe PMC 检索无记录，2026-12-20 复核） | 元数据已核对（Crossref，2026-12-18）；内容核对（摘要级，2026-12-19，AI 代审）：见 §6.11 |
| 13 | racemization | Ye YH 2005, Biopolymers | 10.1002/bip.20201 | 15627282 | 元数据已核对（Crossref，2026-12-18）；内容核对（摘要级，2026-12-19，AI 代审）：见 §6.11 |
| 14 | racemization | Palasek SA 2007, J. Peptide Sci. | 10.1002/psc.804 | 17121420 | 元数据已核对（Crossref，2026-12-18）；内容核对（摘要级，2026-12-19，AI 代审）：见 §6.11 |
| 15 | oxidation | Nandhini KP 2023, ACS Omega | 10.1021/acsomega.3c01058 | 37151509 | 元数据已核对（Crossref，2026-12-18）；内容核对（摘要级，2026-12-19，AI 代审）：见 §6.11 |
| 16 | oxidation | Huang H 1999, J. Peptide Res. | 10.1034/j.1399-3011.1999.00059.x | 10424350 | 元数据已核对（Crossref，2026-12-18）；内容核对（摘要级，2026-12-19，AI 代审）：见 §6.11 |
| 17 | oxidation | Yang Y 2016, Elsevier 专著章节 | 10.1016/b978-0-12-801009-9.00009-4 | 不适用（专著章节） | 元数据已核对（Crossref，2026-12-18）；内容核对（摘要级，2026-12-19，AI 代审）：见 §6.11 |
| 18 | arg_sulfonyl_transfer | Stierandova A 1994, Int. J. Peptide Protein Res. | 10.1111/j.1399-3011.1994.tb00373.x | 8138350 | 内容核对（摘要级，2026-12-19，AI 代审）：部分支持——Pmc→Trp 侧链转移有据，但 Haug 2002（DOI 10.1002/psc.404；PMID 12148780）鉴定产物为 Trp(2-Pmc)（吲哚 C2-磺酰化、N–H 保留），图中「吲哚氮」表述不符（F-25） |
| 19 | arg_sulfonyl_transfer | Beck-Sickinger AG 1991, Int. J. Peptide Protein Res. | 10.1111/j.1399-3011.1991.tb01405.x | 1938103 | 元数据已核对（Crossref，2026-12-18）；内容核对（摘要级，2026-12-19，AI 代审）：见 §6.11 |
| 20 | arg_sulfonyl_transfer | Carpino LA 1993, Tetrahedron Lett. | 10.1016/s0040-4039(00)61487-9 | 无 PMID（PubMed/Europe PMC 检索无记录，2026-12-20 复核） | 元数据已核对（Crossref，2026-12-18）；内容核对（摘要级，2026-12-19，AI 代审）：见 §6.11 |
| 21 | acyl_migration | Sohma Y 2013, The Chemical Record | 10.1002/tcr.201200023 | 23512813 | 元数据已核对（Crossref，2026-12-18）；内容核对（摘要级，2026-12-19，AI 代审）：见 §6.11 |
| 22 | acyl_migration | Panda SS 2014, Acc. Chem. Res. | 10.1021/ar400242q | 24617996 | 元数据已核对（Crossref，2026-12-18）；内容核对（摘要级，2026-12-19，AI 代审）：见 §6.11 |
| 23 | acyl_migration | Fischer PM 1991, Int. J. Peptide Protein Res. | 10.1111/j.1399-3011.1991.tb01531.x | 1802865 | 内容核对（摘要级，2026-12-19，AI 代审）：不支持本条注释——原文结论为 Thr 侧链在其条件下保护非必需，不是 O-酰化风险证据；建议以 Martinez 1979（DOI 10.1111/j.1399-3011.1979.tb01845.x；PMID 422321）替换（F-26）；第九轮已按原文结论改写 YAML 注释并新增 Martinez 1979、Carpino 2005（2026-12-19） |
| 24 | arg_sulfonyl_transfer | Haug BE 2002, J. Peptide Sci. | 10.1002/psc.404 | 12148780 | 元数据已核对（Crossref/Europe PMC，2026-12-19）；内容核对（摘要级，2026-12-19，AI 代审）：支持——鉴定 Pmc 转移产物为 Trp(2-Pmc)：吲哚 C2-磺酰化、N–H 保留（第九轮 F-25 修正依据，见 §6.11） |
| 25 | acyl_migration | Martinez J 1979, Int. J. Peptide Protein Res. | 10.1111/j.1399-3011.1979.tb01845.x | 422321 | 元数据已核对（Crossref/Europe PMC，2026-12-19）；内容核对（摘要级，2026-12-19，AI 代审）：支持——Ser/Thr/Tyr 侧链羟基在 active ester 偶联中可被酰化，His 肽中尤其明显（第九轮 F-26 新增，见 §6.11） |
| 26 | acyl_migration | Carpino LA 2005, Tetrahedron Lett. | 10.1016/j.tetlet.2004.12.089 | 无 PMID（PubMed/Europe PMC 检索无记录，2026-12-20 复核） | 元数据已核对（Crossref，2026-12-19）；内容核对（摘要级，2026-12-19，AI 代审）：支持——Ser/Thr 的 N→O 酰基迁移在 TFA 脱保护条件下可显著发生，导致 depsipeptide 副产物（第九轮 F-27 新增，见 §6.11） |
| 27 | asn_succinimide | Geiger T & Clarke S 1987, J. Biol. Chem. 262:785-794 | 10.1016/S0021-9258(19)75855-4 | 待核（Crossref 元数据已核 2026-12-29） | 元数据已核对（Crossref，2026-12-29）；Asn/Asp 经五元琥珀酰亚胺中间体脱酰胺/异构/消旋奠基机理；内容核对留待 Ian |
| 28 | asn_succinimide | Clarke S 1987, Int. J. Pept. Protein Res. 30:808-821 | 10.1111/j.1399-3011.1987.tb03390.x | 待核（Crossref 元数据已核 2026-12-29） | 元数据已核对（Crossref，2026-12-29）；Asn-Gly 最易自发形成琥珀酰亚胺（序列依赖）；内容核对留待 Ian |
| 29 | asn_succinimide | Patel K & Borchardt RT 1990, Pharm. Res. 7:787-793 | 10.1023/A:1015999012852 | 待核（Crossref 元数据已核 2026-12-29） | 元数据已核对（Crossref，2026-12-29）；六肽模型一级序列决定脱酰胺路径与速率（Asn-Gly 最快）；内容核对留待 Ian |
| 30 | lys_acylation | Isidro-Llobet A 2009, Chem. Rev. 109:2455-2504 | 10.1021/cr800323s | 待核（Crossref 元数据已核 2026-12-29） | 元数据已核对（Crossref，2026-12-29）；Lys ε-NH₂ 保护基与正交性，ε-保护不当致酰化支化；内容核对留待 Ian |
| 31 | lys_acylation | Aguilar 2024, Org. Lett. 26:8922-8927 | 10.1021/acs.orglett.4c03389 | 待核（Crossref 元数据已核 2026-12-29） | 元数据已核对（Crossref，2026-12-29）；新型 Lys ε-氨基保护基 NIT，Fmoc 兼容、防 ε-酰化/支化；内容核对留待 Ian |
| 32 | tyr_acylation | King DS 1990, Int. J. Pept. Protein Res. 36:255-266 | 10.1111/j.1399-3011.1990.tb00976.x | 待核（Crossref 元数据已核 2026-12-29） | 元数据已核对（Crossref，2026-12-29）；TFA 裂解致 Tyr/Trp/Met/Cys 烷基化/叔丁基化，Reagent K 抑制；内容核对留待 Ian |
| 33 | tyr_acylation | Fields GB & Noble RL 1990, Int. J. Pept. Protein Res. 35:161-214 | 10.1111/j.1399-3011.1990.tb00939.x | 待核（Crossref 元数据已核 2026-12-29） | 元数据已核对（Crossref，2026-12-29）；Fmoc-SPPS 综述，Tyr tBu 保护与裂解副反应框架；内容核对留待 Ian |
| 34 | tyr_acylation | Guy 1997, Methods Enzymol. 289:67-83 | 10.1016/S0076-6879(97)89044-1 | 待核（Crossref 元数据已核 2026-12-29） | 元数据已核对（Crossref，2026-12-29）；TFA 裂解/脱保护方案与副反应控制（Tyr/Trp 烷基化）；内容核对留待 Ian |
| 35 | tyr_acylation | Martinez J 1979, Int. J. Pept. Protein Res. | 10.1111/j.1399-3011.1979.tb01845.x | 422321 | 元数据已核对（Crossref，2026-12-29）；Ser/Thr/Tyr 羟基 active ester 偶联 O-酰化（Tyr O-酰化直接来源）；内容核对留待 Ian |
| 36 | tyr_acylation | Yang Yi 2016, Side Reactions in Peptide Synthesis (Elsevier) ch.3 | 10.1016/B978-0-12-801009-9.00003-3 | 不适用（专著章节） | 元数据已核对（Crossref，2026-12-29）；全局脱保护/清除剂副反应含 Ser/Thr/Tyr 羟基 O-磺化（Tyr O-磺化框架来源）；内容核对留待 Ian |
| 37 | tyr_acylation | Beck-Sickinger 1991, Int. J. Pept. Protein Res. 38:25-31 | 10.1111/j.1399-3011.1991.tb01405.x | 1938103 | 元数据已核对（Crossref，2026-12-29）；Arg 磺化原始研究（磺酰基裂解释放 SO3），Tyr O-磺化上游来源，非 Tyr 专门；内容核对留待 Ian |
| 38 | tyr_acylation | Stierandová A 1994, Int. J. Pept. Protein Res. 43:31-38 | 10.1111/j.1399-3011.1994.tb00373.x | 8138350 | 元数据已核对（Crossref，2026-12-29）；Pmc 向 Trp 转移序列依赖原始研究，磺酰基转移框架旁证，非 Tyr 专门；内容核对留待 Ian |

> 上表「已核对」2 条（#1、#2：Kong 2025、Michels 2012，第三轮审查 §6 已核出版商摘要），仅覆盖与该次修正直接相关的结论句；其余 21 条标「未核对」，留待人工逐篇核验原文。2026-12-17 第四轮复审（F-14）：#8 DiMarchi 1982、#18 Stierandova 1994、#20 Carpino 1993 原标「已核对」更正为「未核对（据原清单，待人工复核）」（第三轮 §6 未核对这些原文）；P3 句中「（已核对）」已删除。2026-12-17 第五轮人工复核：图文与清单项已人工确认，但按本轮指定，文献核对结论保持不变（21 条「未核对」），原文逐篇核验留待后续。2026-12-17 第六轮修复仅改图形与 `diagram.note`，未改动任何文献核对结论（仍为 2 条「已核对」、21 条「未核对」）。 2026-12-18 文献元数据复核（AI-assisted，Crossref API）：23 条 DOI 全部解析（total-results=23），题名/第一作者/期刊/年份/卷期页码与清单一致；Ye 2005（在线 2004-12-30）与 Palasek 2007（在线 2006-11-23）为在线日期差异，卷期年份分别为 2005/2007。本次只核元数据与题名主题，原文内容仍未逐句核对（Kong 2025、Michels 2012 已核出版商摘要）。 2026-12-19 内容核对（AI 代审，摘要级/开放全文）：23 条逐条结果见 §6.11；多数支持，其中 Stierandova 1994 支持 Pmc→Trp 转移但产物为 Trp(2-Pmc)（吲哚 C2，非吲哚 N；F-25），Fischer 1991 结论不支持其所注风险（F-26），acyl_migration 的 N→O 方向建议补 Carpino 2005（F-27）。 2026-12-19 第九轮修复：新增 #24 Haug 2002、#25 Martinez 1979、#26 Carpino 2005 三条（元数据已核，原文内容仅摘要级）；F-25/F-26/F-27 的图文与 YAML 修正已落地（见 §6.12）。

**无 PMID 清单（8 条：PubMed/Europe PMC 检索无记录，2026-12-20 复核；不得编造或引用 PMID）**：Packman 1995、Lauer 1995、Pedroso 1986、Orlowska 1987、Kaiser 1996、Yang 2022（OPRD）、Carpino 1993、Carpino 2005；另 Yang 2016 为专著章节，PMID 不适用；其余 17 条 PMID 已核实（含 2026-12-19 新增并核实的 Haug 2002、Martinez 1979）。 2026-12-18 曾标「未核实」且未逐条重检 PMID（当时 7 条未核实、15 条已核实维持不变）。 2026-12-19 第九轮：新增 3 条中 Haug 2002（PMID 12148780）与 Martinez 1979（PMID 422321）经 Europe PMC 核实；Carpino 2005 按 DOI 与标题检索均未检索到对应 PubMed 记录。 2026-12-20 按《PMID复核记录-2026-12-20.md》（NCBI E-utilities esearch 检索 PubMed + Europe PMC REST 复核，含放宽检索词）逐条复核：上述 8 条均未检索到 PubMed 记录，PMID 状态由「未核实」统一更新为「无 PMID（PubMed/Europe PMC 检索无记录，2026-12-20 复核）」；本次仅更新检索状态标注，不改变文献的其他元数据与内容结论。

## 5. 关联闭环检查

> loader 已校验引用存在性与 diagram 路径；本表用于人工确认「机理 ↔ 风险 ↔ 维度」的语义匹配，不只确认键存在。

| 机理 | 关联风险（级别） | 规则回指 `mechanism_keys` | 关联维度 | 结论 |
| --- | --- | --- | --- | --- |
| aspartimide | RSK-SID-01（高）、RSK-SID-02（中）、RSK-SID-03（未知） | 3 条均回指 `aspartimide` | `side_reactions`、`coupling`、`cleavage_purification` |  |
| diketopiperazine | RSK-SID-04（中）、RSK-NNA-03（中） | 2 条均回指 `diketopiperazine` | `side_reactions`、`coupling` |  |
| pyroglutamate | RSK-SID-05（中）、RSK-SID-06（低） | 2 条均回指 `pyroglutamate` | `side_reactions`、`cleavage_purification` |  |
| racemization | RSK-RAC-01（中）、RSK-RAC-02（中） | 2 条均回指 `racemization` | `coupling`、`analysis_release` |  |
| oxidation | RSK-OXI-01/02/03（均中） | 3 条均回指 `oxidation` | `side_reactions`、`cleavage_purification` |  |
| arg_sulfonyl_transfer | RSK-ARG-01（低） | 1 条回指 `arg_sulfonyl_transfer` | `side_reactions`、`cleavage_purification` |  |
| acyl_migration | RSK-SID-07（低） | 1 条回指 `acyl_migration` | `side_reactions`、`coupling` |  |

**闭环检查项**：

- [ ] 每条风险的 `mechanism_keys` 均能在 `mechanisms.yaml` 找到对应条目；本条已由 loader 校验。
- [ ] 每条机理的 `related_risks` 与上述规则回指一致，无单向悬挂；本条已核对 14 条风险。
- [ ] 每条机理至少被一条规则引用（README 所述测试锁定）。
- [ ] `related_dimensions` 的语义与机理相符：例如消旋关联 `analysis_release`（手性分析放行），氧化关联 `cleavage_purification`，而非仅键存在。
- [ ] 若复核中新增/删除 `related_risks` 或 `related_dimensions`，同步更新本表与 YAML 版本。

## 6. 签署汇总与复核后回归

### 6.1 签署汇总

| # | 机理 | 复核人 | 日期 | 结论（通过/修改后通过/退回） | 备注 |
| --- | --- | --- | --- | --- | --- |
| 1 | aspartimide | Ian | 2026-12-13 | 通过 | 预审疑点保留跟踪（历史记录；2026-12-17 因 F-1 回退） |
| 2 | diketopiperazine | Ian | 2026-12-13 | 通过 | 预审疑点保留跟踪（2026-12-17 未改图文，签署沿用） |
| 3 | pyroglutamate | Ian | 2026-12-13 | 通过 | 预审疑点保留跟踪（历史记录；2026-12-17 因 F-2 回退） |
| 4 | racemization | Ian | 2026-12-13 | 通过 | 预审疑点保留跟踪（历史记录；2026-12-17 因 F-5 回退） |
| 5 | oxidation | Ian | 2026-12-13 | 通过 | 预审疑点保留跟踪（历史记录；2026-12-17 因 F-4 回退） |
| 6 | arg_sulfonyl_transfer | Ian | 2026-12-13 | 通过 | 预审疑点保留跟踪（历史记录；2026-12-17 因 F-3 回退） |
| 7 | acyl_migration | Ian | 2026-12-13 | 通过 | 预审疑点保留跟踪（历史记录；2026-12-17 因 F-6 回退） |

**2026-12-17 状态（第三轮审查修正后，未代签）**：

| # | 机理 | 当前 `reviewed` | 说明 |
| --- | --- | --- | --- |
| 1 | aspartimide | false | F-1 修正图文后回退，待人工重新复核 |
| 2 | diketopiperazine | true | 未改图文，2026-12-13 签署（Ian，2026-12-13）沿用；仅同步 SVG 页脚版本号 |
| 3 | pyroglutamate | false | F-2 修正图文后回退，待人工重新复核 |
| 4 | racemization | false | F-5 修正图文后回退，待人工重新复核 |
| 5 | oxidation | false | F-4 修正图文后回退，待人工重新复核 |
| 6 | arg_sulfonyl_transfer | false | F-3 修正图文后回退，待人工重新复核 |
| 7 | acyl_migration | false | F-6 修正图文后回退，待人工重新复核 |

注（第四轮复审，2026-12-17）：上表状态不变——6 张草稿仍为 `reviewed: false`，`diketopiperazine` 仍为 `reviewed: true`（Ian，2026-12-13）；F-11~F-13 的文本/底注修正已同步，未代签。

**2026-12-17 状态（第五轮人工复核签署后）**：

| # | 机理 | 当前 `reviewed` | 复核人/日期 | 说明 |
| --- | --- | --- | --- | --- |
| 1 | aspartimide | true | Ian / 2026-12-17 | 第五轮人工复核通过（含 F-11 新表述）；文献核对表仍标「未核对」 |
| 2 | diketopiperazine | true | Ian / 2026-12-13 | 图文未改动，2026-12-13 签署沿用；本轮未重新复核 |
| 3 | pyroglutamate | true | Ian / 2026-12-17 | 第五轮人工复核通过（含 F-12 条件分写）；文献核对表仍标「未核对」 |
| 4 | racemization | true | Ian / 2026-12-17 | 第五轮人工复核通过；文献核对表仍标「未核对」 |
| 5 | oxidation | true | Ian / 2026-12-17 | 第五轮人工复核通过（含 F-13 文献注释）；文献核对表仍标「未核对」 |
| 6 | arg_sulfonyl_transfer | true | Ian / 2026-12-17 | 第五轮人工复核通过（含 S3 位点标注）；文献核对表仍标「未核对」 |
| 7 | acyl_migration | true | Ian / 2026-12-17 | 第五轮人工复核通过；文献核对表仍标「未核对」 |

注（第五轮，2026-12-17）：签署信息（复核人 Ian、日期 2026-12-17、6 张逐张结论「通过」、专项项与通用项已核、文献核对表保持「未核对」）由复核人本人提供，本清单据此落地，未代签；`mechanisms` 版本按 0.5 保持 `2026-12-17.2`。

**2026-12-17 状态（第六轮修复后，未代签）**：

| # | 机理 | 当前 `reviewed` | 复核人/日期 | 说明 |
| --- | --- | --- | --- | --- |
| 1 | aspartimide | true | Ian / 2026-12-17 | 图文未改动，第五轮签署保持；仅同步 SVG 页脚版本号 |
| 2 | diketopiperazine | true | Ian / 2026-12-13 | 图文未改动，2026-12-13 签署沿用；仅同步 SVG 页脚版本号 |
| 3 | pyroglutamate | false | —（待人工复核） | F-17、F-23 与 F-24 改图后回退，待人工重新复核 |
| 4 | racemization | false | —（待人工复核） | F-18 整图重画后回退，待人工重新复核 |
| 5 | oxidation | false | —（待人工复核） | F-19 改图后回退，待人工重新复核 |
| 6 | arg_sulfonyl_transfer | false | —（待人工复核） | F-21 改图后回退，待人工重新复核 |
| 7 | acyl_migration | false | —（待人工复核） | F-20 改图后回退，待人工重新复核 |

注（第六轮，2026-12-17）：本轮仅由 Qoder（AI 实施）按《六张机理图独立复核-2026-12-17.md》的 F-17~F-21 改图/重画并回退签署标记，未代签、未写新的复核人或日期；`mechanisms` 版本按 0.5 升至 `2026-12-17.3`；F-22（aspartimide 排版微调）为可选项，本轮未改，故 aspartimide 签署保持不变。

注（第七轮，2026-12-18）：本轮仅由 Qoder（AI 实施）按《第七轮复审-2026-12-18.md》的 F-23 改 pyroglutamate 图（左侧侧链补第二个 CH₂，并调整箭头①与 CH₂/O/NH₂ 标签位置），未代签、未写新的复核人或日期；`mechanisms` 版本按 0.5 升至 `2026-12-17.4`；pyroglutamate 仍为 `reviewed: false`（复核人/日期为空），其余 6 张的签署状态与图文均未改动；上表 2 张已复核 / 5 张草稿的分布不变。

注（第八轮，2026-12-18）：本轮仅由 Qoder（AI 实施）按 F-24 改 pyroglutamate 图（加成与消除拆为三段：底物 → 四面体中间体 → 产物，②③ 不再同图并列；画布由 760×440 调整为 1080×470），未代签、未写新的复核人或日期；`mechanisms` 版本按 0.5 升至 `2026-12-17.5`；pyroglutamate 仍为 `reviewed: false`（复核人/日期为空），其余 6 张的签署状态与图文均未改动；上表 2 张已复核 / 5 张草稿的分布不变。

注（第九轮，2026-12-19）：本轮由 Qoder（AI 实施）按《文献内容核对-2026-12-19.md》F-25~F-27 执行——arg_sulfonyl_transfer 图形与 YAML 文本按吲哚 C2（2-位）磺酰化更正（改图），acyl_migration 仅更正 YAML 文献注释（图形未改）；未代签、未写新的复核人或日期；`mechanisms` 版本按 0.5 升至 `2026-12-17.6`；arg_sulfonyl_transfer 与 acyl_migration 仍为 `reviewed: false`（复核人/日期为空），其余 5 张的签署状态与图文均未改动；上表 2 张已复核 / 5 张草稿的分布不变。

注（第十轮，2026-12-19）：本轮由 Qoder（AI 实施）按《第十轮复审-2026-12-19.md》F-28 执行——arg_sulfonyl_transfer.svg 右侧稠合环补 2 个碳顶点扩为苯六元环（C2/N–H/箭头①位置不变），未代签、未写新的复核人或日期；`mechanisms` 版本按 0.5 升至 `2026-12-17.7`；arg_sulfonyl_transfer 仍为 `reviewed: false`（复核人/日期为空），其余 6 张的签署状态与图文均未改动；上表 2 张已复核 / 5 张草稿的分布不变。

注（第十一轮，2026-12-20）：本轮由 Qoder（AI 实施）按《第十一轮复审-2026-12-20.md》F-29 执行——arg_sulfonyl_transfer.svg 保持骨架与苯环共享边不变，仅移 N–H/C2 标注并将箭头①起点改为 (520,230)（吲哚 C2），未代签、未写新的复核人或日期；`mechanisms` 版本按 0.5 升至 `2026-12-17.8`；arg_sulfonyl_transfer 仍为 `reviewed: false`（复核人/日期为空），其余 6 张的签署状态与图文均未改动；上表 2 张已复核 / 5 张草稿的分布不变。

**2026-12-20 状态（第十二轮人工复核签署后）**：

| # | 机理 | 当前 `reviewed` | 复核人/日期 | 说明 |
| --- | --- | --- | --- | --- |
| 1 | aspartimide | true | Ian / 2026-12-17 | 图文未改动，签署保持 |
| 2 | diketopiperazine | true | Ian / 2026-12-13 | 图文未改动，签署保持 |
| 3 | pyroglutamate | false | —（待人工复核） | F-17、F-23、F-24 改图后仍为草稿 |
| 4 | racemization | false | —（待人工复核） | F-18 整图重画后仍为草稿 |
| 5 | oxidation | false | —（待人工复核） | F-19 改图后仍为草稿 |
| 6 | arg_sulfonyl_transfer | true | Ian / 2026-12-20 | 第十二轮人工复核通过（覆盖 F-25/F-28/F-29 修正） |
| 7 | acyl_migration | true | Ian / 2026-12-20 | 第十二轮人工复核通过（覆盖 F-26/F-27 文献注释） |

注（第十二轮，2026-12-20）：经复核人 Ian 确认，arg_sulfonyl_transfer 与 acyl_migration 于 2026-12-20 签署通过；仅改 `reviewed` / `reviewed_by` / `reviewed_on` 与 SVG 副标题/页脚状态，未改图文与 pathway/文献内容，按 0.5 不升 `mechanisms` 版本（仍 `2026-12-17.8`）；清单版本升至 `review-checklist@2026-12-17.12`。

**2026-12-20 状态（三张草稿图人工复核签署后，7/7）**：

| # | 机理 | 当前 `reviewed` | 复核人/日期 | 说明 |
| --- | --- | --- | --- | --- |
| 1 | aspartimide | true | Ian / 2026-12-17 | 签署保持 |
| 2 | diketopiperazine | true | Ian / 2026-12-13 | 签署保持 |
| 3 | pyroglutamate | true | Ian / 2026-12-20 | 人工复核通过（覆盖 F-17/F-23/F-24 修正） |
| 4 | racemization | true | Ian / 2026-12-20 | 人工复核通过（覆盖 F-18/F-30 修正） |
| 5 | oxidation | true | Ian / 2026-12-20 | 人工复核通过（F-19 修正后） |
| 6 | arg_sulfonyl_transfer | true | Ian / 2026-12-20 | 第十二轮签署保持 |
| 7 | acyl_migration | true | Ian / 2026-12-20 | 第十二轮签署保持 |

注（三张草稿图签署，2026-12-20）：经复核人 Ian 确认，pyroglutamate、racemization、oxidation 于 2026-12-20 签署通过；仅改 reviewed/reviewed_by/reviewed_on 与 SVG 副标题/页脚状态，未改图文，按 0.5 不升 mechanisms 版本（仍 2026-12-17.10）；至此 7 张图全部已人工复核。


**2026-12-31 状态（新增三张机理图人工复核签署后，10/10）**：

| # | 机理 | 当前 `reviewed` | 复核人/日期 | 说明 |
| --- | --- | --- | --- | --- |
| 8 | asn_succinimide | true | Ian / 2026-12-31 | 2026-12-31 人工复核通过（含 M-02/M-06 清单补齐） |
| 9 | lys_acylation | true | Ian / 2026-12-31 | 2026-12-31 人工复核通过（M-03 文字重叠重排后） |
| 10 | tyr_acylation | true | Ian / 2026-12-31 | 2026-12-31 人工复核通过（M-01/M-03/M-05 修复后） |

注（三张新增机理图签署，2026-12-31，经复核人 Ian 确认）：asn_succinimide、lys_acylation、tyr_acylation 于 2026-12-31 经 Ian 按 §3.8–3.10 逐项复核通过并签署 reviewed: true / reviewed_by: Ian / reviewed_on: 2026-12-31；仅改 reviewed / reviewed_by / reviewed_on 与 SVG 副标题/页脚状态，未改 pathway / 抑制策略 / 文献 / 图形内容，按 0.5 不升 mechanisms 版本（仍 mechanisms@2026-12-29.1）；至此 10 张图全部已人工复核。清单版本升至 review-checklist@2026-12-31.1。文献内容核对状态未因签署改变（§4 仍按原记录留待后续原文核对）。

### 6.2 复核后回归清单

- [x] `python -m pytest tests/test_diagrams.py -q` 通过（2026-12-13，5 passed）。
- [x] `python -m pytest -q` 全量通过（2026-12-13，256 passed）。
- [x] `python -m pepsynth analyze "DG" --stdout` 中「电子流示意图」标签与 YAML `reviewed` 一致（已人工复核（Ian，2026-12-13））。
- [x] 保存报告后 `out/.../assets/*.svg` 存在，Markdown 图片链接可打开（三份代表性快照已刷新：aib v5 / long45 v5 / stage1 v4）。
- [x] 本批仅改 `reviewed` 与页脚状态，未改图/文，按 0.5 不升 `mechanisms` 版本。
- [x] 更新本清单第 1 节状态表与文首「状态截止」。
- [ ] YAML + SVG + 测试 + 本清单同一 commit 提交；提交前 `git status` 确认无其他改动混入。

### 6.3 清单变更记录

| 日期 | 版本 | 变更 | 作者 |
| --- | --- | --- | --- |
| 2026-12-13 | `review-checklist@2026-12-13` | 初版：7 张机理图逐张复核项、23 条文献核对表、14 条风险闭环表 | Qoder |
| 2026-12-13 | `review-checklist@2026-12-13.1` | 图形版面修订：消除标签/箭头遮挡（DKP ① 标注压副标题、pyroglutamate 重复 O 与 ②③ 堆叠、racemization ② 压羰基、arg 左侧裁切与 O/NH 重叠、acyl 箭头穿 CH₂ 等）；随 `mechanisms@2026-12-13.1` 同步版本 | Qoder |
| 2026-12-13 | `review-checklist@2026-12-13.2` | 复核签署落地：7/7 图通过（Ian，2026-12-13），`reviewed: true`、SVG 页脚改为「已复核」、测试断言改为按图状态维护；`out/` 三份代表性报告刷新（aib v5 / long45 v5 / stage1 v4，mechanisms@2026-12-13.1）；预审疑点保留跟踪 | Qoder |
| 2026-12-17 | `review-checklist@2026-12-17.1` | 第三轮审查修正落地：aspartimide / pyroglutamate / arg_sulfonyl_transfer / oxidation / racemization / acyl_migration 6 张图与 YAML 文本修正（F-1~F-6，同 `sequence_risks.yaml` RSK-SID-01/05 联动），`reviewed` 回退为 false 并清空复核人/日期，页脚改「草稿—待人工复核」，待人工重新复核；diketopiperazine 未改图文、签署沿用，仅同步页脚版本号；逐图专项检查按实际已核项勾选、问题记录填入 F-1~F-6、23 条文献核对结论填入 5 条已核对（其余标未核对）；随 `mechanisms@2026-12-17.1` / `sequence_risks@2026-12-17.1` 同步版本 | Qoder |
| 2026-12-17 | `review-checklist@2026-12-17.2` | 第四轮复审修正落地（F-10~F-14）：aspartimide 开环产物分写（水 → α/β-Asp 肽；哌啶 → α/β-哌啶酰胺）、pyroglutamate 条件分写（Gln/Glu，条件依赖待核实）、oxidation 第 1 条文献注释去「必然」、DiMarchi/Stierandova/Carpino 三条核对结论更正为「未核对（据原清单，待人工复核）」（Kong 2025、Michels 2012 保留已核对）、P3/P5 等专项项重写并取消勾选；报告资产按版本隔离（`assets/v{N}/`）；6 张草稿保持 `reviewed: false`、diketopiperazine 签署沿用，未代签；随 `mechanisms@2026-12-17.2` 同步版本 | Qoder |
| 2026-12-17 | `review-checklist@2026-12-17.3` | 第五轮人工复核签署落地：Ian 逐张复核 6 张草稿图（含第四轮 F-11/F-12/F-13 新表述与 SVG 底注）结论全部通过；`mechanisms.yaml` 写入 `reviewed: true` / `reviewed_by: Ian` / `reviewed_on: 2026-12-17`，6 张 SVG 副标题与页脚改为「已复核（Ian，2026-12-17）」，`tests/test_diagrams.py` 断言改为 7 张全部已复核（DKP 仍 2026-12-13），README 同步；§2 G1~G15 与 6 张图专项项全部勾选；文献核对表按本轮指定保持「未核对」；按 0.5 不升 `mechanisms` 版本（仍 `2026-12-17.2`）；`diketopiperazine` 未重新复核，D1~D6 沿用原样 | Qoder |
| 2026-12-17 | `review-checklist@2026-12-17.4` | 第六轮修复落地（F-17~F-21）：pyroglutamate（肽链连接改酰胺、产物补 α-羰基酰胺、电子流补 O⁻→C 回推）、racemization（整图重画：底物/烯醇补 N 取代基与 OAr、烯醇去 α-H、电子流改正、H⁺ 箭头改指 Cα）、oxidation（S 置于键交点、两步各画反应箭头与 `[O]（2e⁻）`、Cys 补 S–H 键线、note 与底注补硫自由基从略）、acyl_migration（右侧 N 改 NH₂、R′ 写为 `C(=O)NH–R′` 并加 note）、arg_sulfonyl_transfer（胍基碳补 C=N 双键）5 张图改图后按 0.5 回退 `reviewed: false` 并清空复核人/日期、SVG 副标题与页脚改回「草稿—待人工复核」；`mechanisms` 升至 `2026-12-17.3`，7 张 SVG 页脚、tests、README 同步；§2 G1~G15 与 5 张图专项项取消勾选；aspartimide、diketopiperazine 签署不变；文献核对结论未改动；未代签 | Qoder |
| 2026-12-18 | `review-checklist@2026-12-17.5` | 第七轮修复落地（F-23）：pyroglutamate 左侧 N 端 Gln 侧链补第二个 CH₂（`Cα–CH₂–CH₂–C(=O)NH₂`，与右侧产物五元环的两个环 CH₂ 对应；原只画一个 CH₂ 即 Asn 侧链），箭头①（α-N → 侧链羰基 C）与箭头②③④坐标及 CH₂/O/NH₂ 标签位置相应调整；`mechanisms` 升至 `2026-12-17.4`，7 张 SVG 页脚、tests、README 同步；该图保持 `reviewed: false`（复核人/日期为空）与「草稿—待人工复核」；其余 6 张签署状态与图文未改动；§3.3「图内已绘」与 P4 侧链式同步、问题记录新增 F-23；文献核对结论未改动；未代签 | Qoder |
| 2026-12-18 | `review-checklist@2026-12-17.6` | 第八轮修复落地（F-24）：pyroglutamate 加成与消除拆为三段（底物 ①② → 四面体中间体 ③④ → 产物），中间体明确画出该 C 连 `O⁻`、`NH₂`、Nα 与侧链 CH₂，两段间以灰色虚线反应箭头标注「加成」「消除」，图例分两列并删除「两步合并示意」说明；画布由 760×440 调整为 1080×470；`mechanisms` 升至 `2026-12-17.5`，7 张 SVG 页脚、tests、README 同步；该图保持 `reviewed: false`（复核人/日期为空）与「草稿—待人工复核」；其余 6 张签署状态与图文未改动；§3.3「图内已绘」重写、P4 与问题记录补 F-24；文献核对结论未改动；未代签 | Qoder |
| 2026-12-18 | `review-checklist@2026-12-17.7` | 文献与保护基核实记录：23 条文献 DOI 元数据经 Crossref 核对一致（题名/作者/期刊/年份/卷页；内容仅题名/摘要层面，原文未逐句核对）；§3 各文献表与 §4 汇总结论更新；清单新增 §6.10 与《文献与保护基金属核实-2026-12-18.md》；26 个保护基的脱除条件/正交性/来源整理为可签署记录（未 annotate、未改 depiction.yaml、未代签）；13 个金属无通用脱除条件，保持 verified:false；mechanisms 版本不变 | DSH AI 复核 |
| 2026-12-19 | `review-checklist@2026-12-17.8` | 文献内容代审（AI 辅助、摘要级/开放全文）：23 条文献逐条核对 §6.11；§3/§4 核对结论更新；新增 F-25（arg_sulfonyl_transfer 图中「吲哚氮」应为吲哚 C2-磺酰化，Trp(2-Pmc)，Haug 2002 DOI 10.1002/psc.404）、F-26（acyl_migration 的 Fischer 1991 注释不符，建议替换为 Martinez 1979 DOI 10.1111/j.1399-3011.1979.tb01845.x）、F-27（N→O 方向建议补 Carpino 2005 DOI 10.1016/j.tetlet.2004.12.089）；未改 mechanisms/SVG/代码、未代签 reviewed/verified | DSH AI 代审 |
| 2026-12-19 | `review-checklist@2026-12-17.9` | 第九轮修复落地（F-25~F-27）：arg_sulfonyl_transfer 的 Trp 修饰位点由「吲哚氮」更正为吲哚 C2（2-位）磺酰化（Trp(2-Pmc) 型 2-磺酰基吲哚、N–H 保留；Haug 2002 DOI 10.1002/psc.404）——SVG 标题/箭头①/C2 标注/产物与证据行、YAML `caption`/`description`/`pathway`/`diagram.note`/`references` 同步；acyl_migration 的 Fischer 1991 注释按原文结论改写（F-26）并新增 Martinez 1979（DOI 10.1111/j.1399-3011.1979.tb01845.x）与 Carpino 2005（DOI 10.1016/j.tetlet.2004.12.089，F-27 N→O 方向）；`mechanisms` 升至 `2026-12-17.6`，7 张 SVG 页脚、tests、README 同步；两图保持 `reviewed: false`（复核人/日期为空），其余 5 张签署状态与图文未改动；文献表补 #24~#26；未代签 | Qoder |
| 2026-12-19 | `review-checklist@2026-12-17.10` | 第十轮修复落地（F-28）：arg_sulfonyl_transfer.svg 右侧稠合环由四元环补 2 个碳顶点扩为苯六元环（共享边外依次 (645,200)、(684,232)、(676,282)、(629,300)），吲哚 = 吡咯五元环 + 苯六元环稠合；C2 (555,200)、N–H (520,230) 与箭头①位置不变；`mechanisms` 升至 `2026-12-17.7`，7 张 SVG 页脚、tests、README 同步；该图保持 `reviewed: false`（复核人/日期为空）与「草稿—待人工复核」；其余 6 张签署状态与图文未改动；§3.6「图内已绘」与问题记录补 F-28；未代签 | Qoder |
| 2026-12-20 | `review-checklist@2026-12-17.11` | 第十一轮修复落地（F-29）：arg_sulfonyl_transfer.svg 吲哚稠合位置/标注修正——保持骨架与苯环共享边 (598,218)-(590,268) 不变，N–H 标签移至 (532,270)（N1）、C2 标签移至 (520,230)、箭头①起点由 (555,200) 改为 (520,230)（M 520 230 Q 380 92 272 194），五元环 N1(532,270)–C2(520,230)–C3(555,200)–C3a(598,218)–C7a(590,268)–N1、苯环共享 C3a–C7a，构成正确吲哚；标题/产物/证据行不变；`mechanisms` 升至 `2026-12-17.8`，7 张 SVG 页脚、tests、README 同步；该图保持 `reviewed: false`（复核人/日期为空）与「草稿—待人工复核」；其余 6 张签署状态与图文未改动；§3.6「图内已绘」与 S3 更新、问题记录补 F-29；未代签 | Qoder |
| 2026-12-20 | `review-checklist@2026-12-17.13` | 第十三轮修复落地（F-30，据《第十三轮复审-2026-12-20.md》）：racemization.svg 箭头①（M 85 268 Q 130 230 188 192）在约 (133,230) 压过 R¹ 标签（低）——保持箭头①路径不变（B: 直指 α-H），R¹ 标签由 (146,235) 下移至键端左下方 (146,252)；Chrome 760×440 全图与局部放大核对不重叠；`mechanisms` 升至 `2026-12-17.9`，7 张 SVG 页脚、tests、README 同步；pyroglutamate、racemization、oxidation 保持 `reviewed: false`（复核人/日期为空）与「草稿—待人工复核」，其余 4 张签署状态与图文未改动；§1 row4、§2 注、§3.4「图内已绘」与问题记录、本表、§6.14 新增、边界声明更新；未代签 | Qoder |
| 2026-12-20 | `review-checklist@2026-12-17.12` | 第十二轮人工复核签署（Ian，2026-12-20）：arg_sulfonyl_transfer（覆盖 F-25/F-28/F-29 修正）与 acyl_migration（F-26/F-27 文献注释）通过；`mechanisms.yaml` 写入 `reviewed: true` / `reviewed_by: Ian` / `reviewed_on: 2026-12-20`；两张 SVG 副标题与页脚改「已复核（Ian，2026-12-20）」；tests、README、本清单同步；按 0.5 不升 mechanisms 版本（仍 2026-12-17.8）；三份代表报告刷新（aib v18 / long45 v18 / stage1 v17）；其余 3 张（pyroglutamate、racemization、oxidation）仍草稿 | Ian（签署）/ DSH（落地） |
| 2026-12-20 | `review-checklist@2026-12-17.14` | PMID 复核落地（据《PMID复核记录-2026-12-20.md》）：7 条此前标「PMID 未核实」的文献（Packman 1995、Lauer 1995、Pedroso 1986、Orlowska 1987、Kaiser 1996、Yang 2022 OPRD、Carpino 1993）与 Carpino 2005 经 NCBI E-utilities（PubMed）与 Europe PMC REST 检索确认无记录（含放宽检索词）；§3 各文献表与 §4 汇总的 PMID 状态、R7 文献项、无 PMID 清单同步更新为「无 PMID（PubMed/Europe PMC 检索无记录，2026-12-20 复核）」；`mechanisms.yaml` 的 references/verification_note/头注释与 README 同步，`mechanisms` 升至 `2026-12-17.10`，7 张 SVG 页脚、tests、README 同步；仅文献检索状态标注更新，不改任何化学/图形内容与签署状态；未代签 | Qoder |
| 2026-12-20 | `review-checklist@2026-12-17.15` | 三张草稿图人工复核签署（Ian，2026-12-20）：pyroglutamate（覆盖 F-17/F-23/F-24）、racemization（F-18/F-30）、oxidation（F-19）经 Ian 复核通过并签署；`mechanisms.yaml` 写入 `reviewed: true` / `reviewed_by: Ian` / `reviewed_on: 2026-12-20`；三张 SVG 副标题与页脚改「已复核（Ian，2026-12-20）」；tests、README、本清单同步；按 0.5 不升 mechanisms 版本（仍 2026-12-17.10）；至此 7/7 已复核；三份代表报告刷新（aib v21 / long45 v21 / stage1 v20） | Ian（签署）/ DSH（落地） |
| 2026-12-29 | `review-checklist@2026-12-29.1` | 补齐剩余氨基酸机理批次（复审 M-02 修复）：新增 §3.8 asn_succinimide / §3.9 lys_acylation / §3.10 tyr_acylation 逐图复核项（专项项全部 `[ ]` 未勾选、文献核对表、问题记录、签署栏待复核）；§0.1 改 10 张、§1 总览补 8/9/10 三行、§4 文献汇总 26→38 条、G3 与 §0.4 版本号改「首批 7 张 `mechanisms@2026-12-17.10` + 新 3 张 `mechanisms@2026-12-29.1`」、文首状态截止 2026-12-29；未代签 | Qoder |
| 2026-12-30 | `review-checklist@2026-12-30.1` | 复审第 2 回 M-06 修复（勾选范围歧义）：§2 标题下加显式注记——G1–G15 的 `[x]` 仅覆盖首批 7 张已复核图，2026-12-29 新增 3 张草稿图的通用项未复核；§0.2 步骤 3 改为「草稿图在其 §3.x 的「通用项确认（G1–G15）」区逐项勾选，不回写第 2 节 `[x]`」；§3.8 / §3.9 / §3.10 各补一份 G1–G15 勾选区，全部 `[ ]` 未预勾；文首补状态说明；未改任何化学内容与签署状态，三张新图仍 `reviewed: false`，未代签 | Qoder |

| 2026-12-31 | `review-checklist@2026-12-31.1` | 新增三张机理图人工复核签署（Ian，2026-12-31）：asn_succinimide / lys_acylation / tyr_acylation 经逐项复核通过并签署；mechanisms.yaml 写入 reviewed: true / reviewed_by: Ian / reviewed_on: 2026-12-31；三张 SVG 副标题与页脚改「已复核（Ian，2026-12-31）」；§3.8–3.10 通用项 45 项与专项项全部勾选、签署栏/问题记录/§1 总览/§6.1 状态同步；§2 勾选范围注更新；tests/test_diagrams.py、test_mechanisms.py、README 同步；仅改签署标记与页脚状态，按 0.5 不升 mechanisms 版本（仍 2026-12-29.1） | Ian 复核，DSH 实施 |

### 6.4 2026-12-17 修正回归清单

> 对应第三轮审查（`../../../../第三轮审查-机理与证据层-2026-12-17.md`）修正；本清单不代签。

- [x] `python -m pytest tests/test_diagrams.py -q` 通过（2026-12-17，5 passed）。
- [x] `python -m pytest -q` 全量通过（2026-12-17，456 passed）。
- [x] `python -m pepsynth rules`：`sequence_risks@2026-12-17.1 / mechanisms@2026-12-17.1`。
- [x] `python -m pepsynth analyze "DG" --stdout`：「电子流示意图」显示「草稿—待人工复核」；`analyze "QDEVDGPPR"` 中 diketopiperazine 显示「已人工复核（Ian，2026-12-13）」。
- [x] 保存报告后 `assets/*.svg` 复制正常；三份代表性快照已刷新（aib v10 / long45 v10 / stage1 v9，旧版本保留）。
- [x] 版本号一致：7 张 SVG 页脚、`tests/test_diagrams.py`、README、本清单均引用 `mechanisms@2026-12-17.1`。
- [x] 历史报告（`out/reports` 旧版本）、`out/blocks`、`data/public` 历史记录未改动。
- [x] 人工重新复核 6 张草稿图（aspartimide、pyroglutamate、arg_sulfonyl_transfer、oxidation、racemization、acyl_migration）并按 0.4 签署后恢复 `reviewed: true`（2026-12-17 第五轮完成：Ian 逐张复核，6/6 通过，已签署）。
- [ ] 保护基/金属元数据（26 + 13 = 39 条）文献核实与签署（F-8，另见《保护基-金属元数据核实建议表-2026-12-17.md》）。

### 6.5 2026-12-17 第四轮复审修正回归清单

> 对应第四轮复审（`../../../../第四轮复审-2026-12-17.md`）F-10~F-14 修正；本清单不代签。

- [x] `python -m pytest tests/test_diagrams.py -q` 通过（2026-12-17，6 passed：原 5 项 + 新增 `test_store_isolates_assets_by_version`）。
- [x] `python -m pytest -q` 全量通过（2026-12-17，457 passed = 原 456 + 新增 1 项版本隔离测试）。
- [x] `python -m pepsynth rules`：`sequence_risks@2026-12-17.1 / mechanisms@2026-12-17.2 / strategies@2026-12-10.1 / dimensions@2026-12-10.1 / blocks@2026-12-16.1`；`depiction@2026-12-16.4`。
- [x] `python -m pepsynth analyze "DG" --stdout`：aspartimide「电子流示意图」显示「草稿—待人工复核」，机理含新表述「水解开环得 α-Asp 肽与 β-Asp（isoAsp）肽；被哌啶开环则生成相应的 α-/β-哌啶酰胺副产物」与「亲核开环：水 → α/β-Asp 肽；哌啶 → α/β-哌啶酰胺」；`analyze "QDEVDGPPR"` 中 diketopiperazine 显示「已人工复核（Ian，2026-12-13）」。
- [x] 资产按版本隔离：临时目录两次保存同一序列得 `assets/v1/` 与 `assets/v2/` 并存，v1 的 md/json 与资产未被 v2 覆盖，链接分别指向 `assets/v1/...` 与 `assets/v2/...`。
- [x] 三份代表性快照各 +1 版本（aib-demo-fd5e24 v11 / long45-f5448b v11 / stage1-demo-c90f24 v10，旧版本文件与 index 旧版本记录未改动；新版本链接指向 `assets/v11/` / `assets/v10/`）。
- [x] 版本号一致：7 张 SVG 页脚、`tests/test_diagrams.py`、README、本清单均引用 `mechanisms@2026-12-17.2`；6 张草稿 `reviewed: false`、diketopiperazine `reviewed: true`（Ian，2026-12-13）未变。
- [x] 历史报告（`out/reports` 旧版本 md/json、共享 `assets/` 现状）、`out/blocks`、`data/public` 历史记录未改动；本次修复前已被覆盖的更早版本资产未伪造、如实记录于修复报告。
- [x] 人工重新复核 6 张草稿图（aspartimide、pyroglutamate、arg_sulfonyl_transfer、oxidation、racemization、acyl_migration）并按 0.4 签署后恢复 `reviewed: true`（F-11/F-12/F-13 新表述一并复核；2026-12-17 第五轮完成：Ian 逐张复核，6/6 通过，已签署）。
- [ ] 23 条文献核对中 21 条「未核对」留待人工逐篇核验原文（含 F-14 更正为未核对的 DiMarchi 1982、Stierandova 1994、Carpino 1993；Kong 2025、Michels 2012 已核对出版商摘要）；保护基/金属元数据（26 + 13 = 39 条）文献核实与签署（F-8）。

### 6.6 2026-12-17 第五轮签署回归清单

> 对应第五轮人工复核（Ian，2026-12-17）签署落地；签署信息由复核人本人提供，本清单不代签。

- [x] `mechanisms.yaml`：6 条 `diagram` 写入 `reviewed: true` / `reviewed_by: "Ian"` / `reviewed_on: "2026-12-17"`；`diketopiperazine` 保持 `true` / `Ian` / `2026-12-13`；版本保持 `mechanisms@2026-12-17.2`（按 0.5 只改签署标记与页脚状态，不升版本）。
- [x] 6 张 SVG 副标题与页脚的「草稿—待人工复核」改为「已复核（Ian，2026-12-17）」；`diketopiperazine.svg` 未改。
- [x] `tests/test_diagrams.py`：7 张全部已复核断言（DKP 日期 2026-12-13、其余 2026-12-17）；`test_json_contains_nested_diagram` 中 aspartimide 断言改为 `True` / `Ian` / `2026-12-17`；草稿分支仍由手动置草稿的用例覆盖。
- [x] `python -m pytest tests/test_diagrams.py -q` 通过（2026-12-17，6 passed）。
- [x] `python -m pytest -q` 全量通过（2026-12-17，457 passed）。
- [x] `python -m pepsynth rules`：mechanisms 版本仍为 `2026-12-17.2`。
- [x] `python -m pepsynth analyze "DG" --stdout`：aspartimide 显示「已人工复核（Ian，2026-12-17）」；`analyze "QDEVDGPPR"` 中 diketopiperazine 仍显示「已人工复核（Ian，2026-12-13）」。
- [x] 临时目录保存验证：资产按版本隔离（`assets/v1/`），未改动 `out/` 历史报告。
- [x] README（第 5 项、目录树、已知边界）同步为 7 张均已复核。
- [ ] 23 条文献核对中 21 条「未核对」仍留待人工逐篇核验原文（含 F-14 更正的 DiMarchi 1982、Stierandova 1994、Carpino 1993）；保护基/金属元数据（26 + 13 = 39 条）文献核实与签署（F-8）。
- [ ] `diketopiperazine` 专项检查 D1~D6 未在本轮重新核对（图文未改动，2026-12-13 签署沿用）。
- [ ] YAML + SVG + 测试 + README + 本清单同一 commit 提交；提交前 `git status` 确认无其他改动混入（未获授权前不提交、不 push）。

### 6.7 2026-12-17 第六轮修复回归清单

> 对应《六张机理图独立复核-2026-12-17.md》F-17~F-21；由 Qoder（AI 实施）执行，未代签、未写新的复核人或日期。

- [x] `mechanisms.yaml`：版本升为 `2026-12-17.3`，头注释追加第六轮说明段；pyroglutamate、racemization、oxidation、arg_sulfonyl_transfer、acyl_migration 5 条 `diagram` 的 `reviewed` 回退为 `false`、`reviewed_by` / `reviewed_on` 清空；oxidation 与 acyl_migration 的 `diagram.note` 按 F-19 / F-20 改写；aspartimide（`true` / Ian / 2026-12-17）与 diketopiperazine（`true` / Ian / 2026-12-13）未改动。
- [x] 5 张 SVG 按 F-17~F-21 改图/重画，副标题与页脚改回「草稿—待人工复核」；aspartimide.svg、diketopiperazine.svg 仅同步页脚版本号，签署文本不变；7 张页脚均为 `mechanisms@2026-12-17.3`。
- [x] `tests/test_diagrams.py`：版本断言改 `mechanisms@2026-12-17.3`；`reviewed_keys` 断言改回 `{"aspartimide", "diketopiperazine"}`（DKP 日期 2026-12-13、aspartimide 2026-12-17）；`test_json_contains_nested_diagram` 中新增 pyroglutamate 草稿断言（`reviewed is False`、`reviewed_by` / `reviewed_on` 为空串，用 `QDEVDGPPR` 触发）。
- [x] `python -X utf8 -m pytest tests/test_diagrams.py -q` 通过（6 passed）。
- [x] `python -X utf8 -m pytest -q` 全量通过（457 passed；`--collect-only` 实测 457 tests collected）。
- [x] `python -X utf8 -m pepsynth rules`：`sequence_risks@2026-12-17.1 / mechanisms@2026-12-17.3 / strategies@2026-12-10.1 / dimensions@2026-12-10.1 / blocks@2026-12-16.1`；`depiction@2026-12-16.4` 未改。
- [x] `python -X utf8 -m pepsynth analyze "DG" --stdout`：aspartimide 仍显示「已人工复核（Ian，2026-12-17）」；`analyze "QDEVDGPPR"` 中 pyroglutamate、arg_sulfonyl_transfer 显示「草稿—待人工复核」，diketopiperazine 仍为「已人工复核（Ian，2026-12-13）」；`analyze "ACDEFGHIKLMNPQRSTVWY"` 中 oxidation、racemization、arg_sulfonyl_transfer、acyl_migration 均为「草稿—待人工复核」。
- [x] 三份代表性报告各 +1 版本：aib-demo-fd5e24 v12、long45-f5448b v12、stage1-demo-c90f24 v11；旧版本 md/json 与旧资产未改动，新版本资产写入 `assets/v12/`、`assets/v12/`、`assets/v11/`，JSON `rules_version` 均为 `mechanisms@2026-12-17.3`。
- [x] README（第 5 项、目录树、已知边界）与本清单（文首、§0.4、§1、§2、§3.3~§3.7、§4 说明、§6.1、§6.3、§6.7、边界声明）同步为「2 张已复核 / 5 张草稿」；`sequence_risks.yaml`、`depiction.yaml` 未改动。
- [ ] F-22（aspartimide 排版微调：`NH—R` 标签对齐键端、箭头①起点贴近 N 顶点）为可选项，本轮未改，因此 aspartimide 签署保持不变；如后续改图须按 0.5 回退并重新复核。
- [ ] 5 张改图需人工重新复核并按 0.4 签署后恢复 `reviewed: true`（含 §2 G1~G15 与各图专项项重新勾选）。
- [ ] pyroglutamate 侧链只画一个 `CH₂`（Gln 侧链应为 `CH₂CH₂`），属第六轮复核范围外的遗留观察，待人工确认是否补画（2026-12-18 第七轮 F-23 已补第二个 CH₂，见 §6.8；该图仍为草稿，待人工复核）。
- [ ] 23 条文献核对中 21 条「未核对」仍留待人工逐篇核验原文；保护基/金属元数据（26 + 13 = 39 条）文献核实与签署（F-8）。
- [ ] YAML + SVG + 测试 + README + 本清单同一 commit 提交（未获授权前不提交、不 push）。

### 6.8 2026-12-18 第七轮修复回归清单

> 对应《第七轮复审-2026-12-18.md》F-23；由 Qoder（AI 实施）执行，未代签、未写新的复核人或日期。

- [x] `pyroglutamate.svg`：左侧 N 端 Gln 侧链由 `Cα–CH₂–C(=O)NH₂`（即 Asn 侧链）改为 `Cα–CH₂–CH₂–C(=O)NH₂`，与右侧产物五元环的两个环 CH₂ 对应；箭头①（α-N → 侧链羰基 C）与箭头②③④的坐标及 CH₂ / O / NH₂ 标签位置相应调整；副标题与页脚保持「草稿—待人工复核」，页脚版本同步为 `mechanisms@2026-12-17.4`。
- [x] `mechanisms.yaml`：版本升为 `2026-12-17.4`，头注释追加第七轮说明段；pyroglutamate 仍为 `reviewed: false`、`reviewed_by` / `reviewed_on` 为空；其余 6 条的签署状态与图文未改动。
- [x] 其余 6 张 SVG 仅同步页脚版本号为 `mechanisms@2026-12-17.4`；aspartimide / diketopiperazine 的状态文本与签署不变。
- [x] `tests/test_diagrams.py`：版本断言改 `mechanisms@2026-12-17.4`；`reviewed_keys` 仍为 `{"aspartimide", "diketopiperazine"}`，pyroglutamate 草稿断言未改。
- [x] `python -X utf8 -m pytest tests/test_diagrams.py -q` 通过（2026-12-18，6 passed）。
- [x] `python -X utf8 -m pytest -q` 全量通过（2026-12-18，457 passed）。
- [x] `python -X utf8 -m pepsynth rules`：`sequence_risks@2026-12-17.1 / mechanisms@2026-12-17.4 / strategies@2026-12-10.1 / dimensions@2026-12-10.1 / blocks@2026-12-16.1`；`depiction@2026-12-16.4` 未改。
- [x] `python -X utf8 -m pepsynth analyze "QDEVDGPPR" --stdout`：pyroglutamate 显示「草稿—待人工复核」，aspartimide 与 diketopiperazine 仍为「已人工复核（Ian，2026-12-17 / 2026-12-13）」；`rules_version` 含 `mechanisms@2026-12-17.4`。
- [x] 三份代表性报告各 +1 版本：aib-demo-fd5e24 v13、long45-f5448b v13、stage1-demo-c90f24 v12；旧版本 md/json 与旧资产按 SHA-256 逐一比对未变，新版本资产写入 `assets/v13/`、`assets/v13/`、`assets/v12/`，JSON `rules_version` 均为 `mechanisms@2026-12-17.4`。
- [x] 本清单（文首、§0.4、§1、§2、§3.3、§6.1、§6.3、§6.7、§6.8、边界声明）与 README（第 5 项、已知边界）同步为 `mechanisms@2026-12-17.4` / `review-checklist@2026-12-17.5`；`sequence_risks.yaml`、`depiction.yaml` 未改动；文献核对结论未改动（仍为 2 条「已核对」、21 条「未核对」）。
- [ ] pyroglutamate 改图后需人工重新复核并按 0.4 签署后恢复 `reviewed: true`（含 §2 G1~G15 与 P1~P7 重新勾选）。
- [ ] F-22（aspartimide 排版微调）为可选项，本轮未改；F-24（pyroglutamate 箭头②③ 同图并列）已于 2026-12-18 第八轮修复，见 §6.9。
- [ ] 23 条文献核对中 21 条「未核对」仍留待人工逐篇核验原文；保护基/金属元数据（26 + 13 = 39 条）文献核实与签署（F-8）。
- [ ] YAML + SVG + 测试 + README + 本清单同一 commit 提交（未获授权前不提交、不 push）。

### 6.9 2026-12-18 第八轮修复回归清单

> 对应 F-24（pyroglutamate 箭头②③ 同图并列）；由 Qoder（AI 实施）执行，未代签、未写新的复核人或日期。

- [x] `pyroglutamate.svg`：改为三段式——底物「N 端 Gln（底物）」（只画 ① α-N 孤对 → 侧链羰基 C、② `C=O π → O`）→ 四面体中间体（该 C 明确连 `O⁻`、`NH₂`、Nα（标 `N–H`）与侧链 CH₂，只画 ③ `O⁻ → C`、④ `C–N σ → NH₂⁻`）→ 产物「焦谷氨酸内酰胺（N 端封闭）」（五元内酰胺环，环上 Cα 以 `Cα–C(=O)–NH–R（肽链）` 外伸）；两段之间以灰色虚线反应箭头标注「加成」「消除」；图例分两列并删除「加成与消除两步合并示意」说明；画布由 760×440 调整为 1080×470；副标题与页脚保持「草稿—待人工复核」，页脚版本同步为 `mechanisms@2026-12-17.5`。
- [x] 渲染核对：Chrome 无头（1080×470 全图 + 三段局部 3 倍放大）目视确认 ①② 只在底物、③④ 只在中间体，箭头不压键线、标签互不遮挡。
- [x] `mechanisms.yaml`：版本升为 `2026-12-17.5`，头注释追加第八轮说明段；pyroglutamate 仍为 `reviewed: false`、`reviewed_by` / `reviewed_on` 为空；其余 6 条的签署状态与图文未改动。
- [x] 其余 6 张 SVG 仅同步页脚版本号为 `mechanisms@2026-12-17.5`；aspartimide / diketopiperazine 的状态文本与签署不变。
- [x] `tests/test_diagrams.py`：版本断言改 `mechanisms@2026-12-17.5`；`reviewed_keys` 仍为 `{"aspartimide", "diketopiperazine"}`，pyroglutamate 草稿断言未改。
- [x] `python -X utf8 -m pytest tests/test_diagrams.py -q` 通过（2026-12-18，6 passed）。
- [x] `python -X utf8 -m pytest -q` 全量通过（2026-12-18，457 passed）。
- [x] `python -X utf8 -m pepsynth rules`：`sequence_risks@2026-12-17.1 / mechanisms@2026-12-17.5 / strategies@2026-12-10.1 / dimensions@2026-12-10.1 / blocks@2026-12-16.1`；`depiction@2026-12-16.4` 未改。
- [x] `python -X utf8 -m pepsynth analyze "QDEVDGPPR" --stdout`：pyroglutamate 显示「草稿—待人工复核」，aspartimide 与 diketopiperazine 仍为「已人工复核（Ian，2026-12-17 / 2026-12-13）」；`rules_version` 含 `mechanisms@2026-12-17.5`。
- [x] 三份代表性报告各 +1 版本：aib-demo-fd5e24 v14、long45-f5448b v14、stage1-demo-c90f24 v13；旧版本 md/json 与旧资产按 SHA-256 逐一比对未变，新版本资产写入 `assets/v14/`、`assets/v14/`、`assets/v13/`，JSON `rules_version` 均为 `mechanisms@2026-12-17.5`。
- [x] 本清单（文首、§0.4、§1、§2、§3.3、§6.1、§6.3、§6.8、§6.9、边界声明）与 README（第 5 项、已知边界）同步为 `mechanisms@2026-12-17.5` / `review-checklist@2026-12-17.6`；`sequence_risks.yaml`、`depiction.yaml` 未改动；文献核对结论未改动（仍为 2 条「已核对」、21 条「未核对」）。
- [ ] pyroglutamate 改图后需人工重新复核并按 0.4 签署后恢复 `reviewed: true`（含 §2 G1~G15 与 P1~P7 重新勾选）。
- [ ] F-22（aspartimide 排版微调）为可选项，本轮未改；如后续改图须按 0.5 回退该图签署并重新复核。
- [ ] 23 条文献核对中 21 条「未核对」仍留待人工逐篇核验原文；保护基/金属元数据（26 + 13 = 39 条）文献核实与签署（F-8）。
- [ ] YAML + SVG + 测试 + README + 本清单同一 commit 提交（未获授权前不提交、不 push）。

### 6.10 2026-12-18 文献与保护基金属核实记录（AI-assisted）

> 对应《文献与保护基金属核实-2026-12-18.md》；本清单不代签。

- [x] 文献元数据：23 条 DOI 经 Crossref API 全部解析（total-results=23），题名/第一作者/期刊/年份/卷期页码与清单一致；Ye 2005、Palasek 2007 为在线日期差异（卷期年份 2005/2007）。§3 各文献表与 §4 汇总的核对结论已改为「元数据已核对（Crossref，2026-12-18）……」。
- [x] 文献内容：本次仅元数据 + 题名主题；原文未逐句核对（Kong 2025、Michels 2012 已核出版商摘要）；PMID 7 条未核实维持不变。
- [x] 保护基 26 条：已按 Greene's 5th ed.（DOI 10.1002/9781118905074）、Isidro-Llobet 2009（DOI 10.1021/cr800323s）及原始文献（Carpino 1993、Ramage 1991、Veber 1972、Thieriet 1997、Bycroft 1993、Chhabra 1998、Aletras 1995 等）整理脱除条件/正交性/来源，详见《文献与保护基金属核实-2026-12-18.md》第 2 节。
- [x] 保护基签署（2026-12-20）：已按 Ian / 2026-12-20 对 26 条保护基执行 `annotate`，追加写入 `out/manual.yaml`（26 条 protecting_group/verified，含 value/author/date/note）；报告对实际用到的保护基显示「已核实元数据（人工核实签署：Ian，2026-12-20）」；`depiction.yaml` 内置模板仍为默认 verified:false（manual 层覆盖生效）。见《保护基签署落地-2026-12-20.md》及《金属螯合文献核实-2026-12-20.md》。
- [ ] 金属 13 条：无通用脱除/脱金属条件（取决于螯合剂与金属），13 条仍 `verified:false`、`sources:[]`；待按具体螯合物另行核实。
- [x] 未改 mechanisms.yaml / SVG / 测试 / out；`mechanisms` 版本仍 2026-12-17.5；本次未代签 reviewed/verified。

### 6.11 2026-12-19 文献内容代审（AI-assisted，摘要级/开放全文）

> 对应《文献内容核对-2026-12-19.md》。用户说明文献需付费下载，委托 AI 代审内容；本次仅依据 PubMed/Crossref/OpenAlex 摘要、Semantic Scholar TLDR、检索摘要片段与开放获取全文，**未逐句阅读全部付费全文**。本清单不代签。

| # | 文献 | 依据 | 结论 |
|---|---|---|---|
| 1 | Kong 2025 | PubMed 摘要 | 支持（综述：酯型/非酯型 β-羧基保护、主链保护、非碱性 Fmoc 替代；Dmb/Hmb 具体名称未在摘要出现） |
| 2 | Michels 2012 | PubMed 摘要 | 支持（哌啶中加少量有机酸抑制 aspartimide，效果与酸强度几乎无关） |
| 3 | Packman 1995 | 题名 + Semantic Scholar TLDR（摘要被屏蔽） | 支持（Hmb 主链保护阻止 Asp-Gly-Asp-Asn 双重 aspartimide） |
| 4 | Lauer 1995 | 题名 + 检索摘要 | 支持（Asp-X 序列依赖；α-/β-piperidide；Asp-Gly 最易另由 Kong 2025 综述支持） |
| 5 | Yang 2022 ACS Omega | PubMed 摘要 | 支持（DKP 序列依赖；仲氨基酸极易；仲胺介导 Fmoc 脱除诱导；2% DBU/5% 哌嗪/NMP 大幅降低） |
| 6 | Wang 2022 ACS Omega | PubMed 摘要 | 支持（Fmoc 脱保护与偶联后陈化；倒数第二位 Pro；DFT C–H···π；Bsmoc/Oxyma/低温） |
| 7 | Pedroso 1986 | 题名 + Semantic Scholar TLDR | 支持（p-alkoxybenzyl ester 树脂上 DKP 形成速率） |
| 8 | DiMarchi 1982 | PubMed 摘要 | 支持弱酸催化部分（N 端 Gln；DCC 偶联加速；快速对称酸酐减少）；不直接覆盖「碱性（哌啶）」条件 |
| 9 | Orlowska 1987 | Crossref 摘要 | 支持（N 端 Gln→pyroGlu 序列依赖；X=Asn/Leu/Gly 明显；多种试剂影响） |
| 10 | D'Hondt 2014 | PubMed 摘要 | 支持（综述：pyroGlu/DKP/succinimide/β-消除；Fmoc 脱除消旋与侧链氧化） |
| 11 | Kaiser 1996 | 题名 + Semantic Scholar TLDR | 支持（Fmoc-Cys(Trt)-OH 消旋；DIEA 碱催化活化/偶联显著；无碱活化可忽略） |
| 12 | Yang 2022 OPRD | OpenAlex 摘要 | 支持（Fmoc-His(Trt)-OH 显著消旋；His 易消旋；预活化与原位活化的权衡；DOE） |
| 13 | Ye 2005 | PubMed 摘要 | 支持（DEPBT 低消旋；Tyr/Ser/Thr 羟基、His 咪唑无需保护） |
| 14 | Palasek 2007 | PubMed 摘要 | 支持（微波 Fmoc SPPS 消旋与 aspartimide；Cys/His/Asp；降温/collidine/HOBt/哌嗪） |
| 15 | Nandhini 2023 | PubMed 摘要 | 支持（Met 肽 TFA 裂解氧化与 S-烷基化；新裂解液；Cys/Trp 敏感序列；TMSCl 不影响；40 ℃ 5% AcOH 逆转锍盐） |
| 16 | Huang 1999 | PubMed 摘要 | 支持（K/R/B 粗肽 15–55% Met(O)；Reagent H 未检出；NH4I 有效但收率较低） |
| 17 | Yang 2016 | 题名 + Semantic Scholar TLDR | 基本支持（章节主题：氧化/还原副反应；Met/Trp/Cys 逐项覆盖需原文） |
| 18 | Stierandova 1994 | PubMed 摘要 + Haug 2002（DOI 10.1002/psc.404；PMID 12148780） | 部分支持/不符：支持 Pmc 从 Arg 向 Trp 侧链转移（间距依赖、清除剂不能完全阻止）；但 Haug 2002 鉴定产物为 Trp(2-Pmc)=β-[2-(五甲基色满-6-磺酰基)-indol-3-yl]alanine（吲哚 C2-磺酰化、N–H 保留）；图中「吲哚氮」表述不符（F-25） |
| 19 | Beck-Sickinger 1991 | PubMed 摘要 | 支持（Mtr/Pmc 裂解导致 Arg 磺化；与裂解液有关；硫代苯甲醚/硫代甲酚有效；芳基硫酸酯酶脱磺酸） |
| 20 | Carpino 1993 | 题名（摘要被屏蔽） | 支持（题名：Pbf 作为 Arg 侧链保护基的原始引入） |
| 21 | Sohma 2013 | PubMed 摘要 | 支持（O-酰基异肽；中性水相 O→N 快速；水溶性好） |
| 22 | Panda 2014 | PubMed 摘要 | 支持（S-/O-/N-酰基异肽与酰基迁移；O→N、S→N、N→N；摘要未直接涉及 N→O 方向） |
| 23 | Fischer 1991 | PubMed 摘要 | 不支持该条注释：原文为 Thr 侧链保护/未保护对照，结论为所用条件下 Thr 侧链保护非必需；未证明 Ser/Thr O-酰化风险（F-26） |

**新发现（内容层面，待修正）**

- **F-25（高）arg_sulfonyl_transfer「Trp 吲哚氮」与文献不符**：Haug 2002 鉴定 Pmc 转移产物为 Trp(2-Pmc)（吲哚 C2-磺酰化，N–H 保留）；`mechanisms.yaml` caption、`arg_sulfonyl_transfer.svg` 标题/箭头①/产物说明与清单 S3 应改为 C2 磺酰化，建议补 Haug 2002 为文献；Pbf 仍为同类外推。（已于 2026-12-19 第九轮修复落地，见 §6.12）
- **F-26（中）acyl_migration 的 Fischer 1991 注释不符**：原文结论是 Thr 侧链在其条件下保护非必需，不是 O-酰化风险证据；建议替换为 Martinez J et al. 1979, Int. J. Pept. Protein Res. 13(1):22–27（DOI 10.1111/j.1399-3011.1979.tb01845.x；PMID 422321）：Ser/Thr/Tyr 侧链羟基在 active ester 偶联中可被酰化，His 肽中尤其明显，二硝基苯酚/五氯苯酚可抑制。（已于 2026-12-19 第九轮修复落地，见 §6.12）
- **F-27（低-中）acyl_migration 的 N→O（酸/加热）方向缺直接文献**：Sohma 2013/Panda 2014 摘要只支持 O→N（及 S/N 酰基迁移）；建议补 Carpino LA et al. 2005, Tetrahedron Lett. 46(8):1361–1364（DOI 10.1016/j.tetlet.2004.12.089）：Ser/Thr 的 N→O 酰基迁移在 TFA 脱保护条件下可显著发生，导致 depsipeptide 副产物。（已于 2026-12-19 第九轮修复落地，见 §6.12）
- 备注：pyroglutamate「碱性（哌啶）」条件未被现有 3 篇摘要直接确认（DiMarchi 1982 为弱酸催化），保留 P3「条件依赖、待核实」或补文献。

**第九轮落地（2026-12-19）**：F-25/F-26/F-27 的修正已由 Qoder（AI 实施）落地——arg_sulfonyl_transfer 图文按吲哚 C2（2-位）磺酰化更正（含改图）、acyl_migration 更正 Fischer 1991 注释并新增 Martinez 1979 与 Carpino 2005；`mechanisms` 升至 `2026-12-17.6`，清单版本 `review-checklist@2026-12-17.9`；回归见 §6.12。

### 6.12 2026-12-19 第九轮修复回归清单

> 对应 F-25~F-27（据《文献内容核对-2026-12-19.md》）；本清单不代签。

- [x] `python -X utf8 -m pytest tests/test_diagrams.py -q` 通过（2026-12-19，6 passed）。
- [x] `python -X utf8 -m pytest -q` 全量通过（2026-12-19，457 passed）。
- [x] `python -X utf8 -m pepsynth rules` 显示 `mechanisms@2026-12-17.6`。
- [x] `python -X utf8 -m pepsynth analyze "QDEVDGPPR" --stdout`：arg_sulfonyl_transfer 显示新 caption「Arg 磺酰基（Pmc/Pbf）向 Trp 吲哚 C2 转移（Trp(2-Pmc) 型 2-磺酰基吲哚）」且标注「草稿—待人工复核」。
- [x] arg_sulfonyl_transfer.svg：标题/箭头①（吲哚 C2 → SO₂）/C2 标注/N–H 旁观说明/产物与证据行（补 Haug 2002）已按 C2 磺酰化改画，页脚为 `mechanisms@2026-12-17.6 · 草稿—待人工复核`，Chrome 渲染核对通过（全图与局部放大）。
- [x] 其余 6 张 SVG 仅同步页脚版本号 `.5 → .6`，图形未改。
- [x] `mechanisms.yaml`：arg_sulfonyl_transfer 的 caption/description/pathway/note/Stierandova 注释更正并新增 Haug 2002；acyl_migration 的 Fischer 注释按原文结论改写并新增 Martinez 1979、Carpino 2005；verification_note 同步；两条 `reviewed` 保持 false、复核人/日期为空；aspartimide/diketopiperazine 签署未动。
- [x] `tests/test_diagrams.py` 版本断言同步为 `2026-12-17.6`；README（第 5 项与已知边界）同步第九轮说明。
- [x] 本清单：文首版本对/状态截止/定位、§0.4、§1（rows 6/7、建议顺序）、§2 G3、§3.6、§3.7、§4（标题 23→26、补 #24~#26）、§6.1 注、§6.3 变更行、§6.11 三条 bullet 标注落地、本节新增、边界声明追加；清单版本 `review-checklist@2026-12-17.9`。
- [x] 三份代表报告重跑各 +1 版本（aib-demo-fd5e24 v15、long45-f5448b v15、stage1-demo-c90f24 v14），旧版本 md/json 与旧资产 SHA-256 逐字节不变（基线 20 文件比对 0 不符），新资产写入 `assets/v{N}/`；新 JSON `rules_version` 为 `mechanisms@2026-12-17.6`，gating 与 YAML 一致。
- [ ] 《第九轮修复报告-2026-12-19.md》撰写并随轮交付（不入库）。
- [ ] `mechanisms.yaml` + 7 张 SVG + tests/test_diagrams.py + README.md + 本清单同一 commit（不 push）。
- [x] 人工重新复核 arg_sulfonyl_transfer（第九轮 F-25 位点更正 + 第十轮 F-28 吲哚苯环改图 + 第十一轮 F-29 标注修正）与 acyl_migration（F-26/F-27 文献注释），通过前 `reviewed` 保持 false。（2026-12-20 第十二轮已完成：Ian 复核通过并签署，见 §6.13）

### 6.13 2026-12-20 第十二轮人工复核签署回归清单

> 对应第十二轮人工复核签署（Ian，2026-12-20；用户确认签署 arg_sulfonyl_transfer 与 acyl_migration）；仅改签署标记与页脚状态，未改图文与文献内容，按 0.5 不升 `mechanisms` 版本。

- [x] `mechanisms.yaml`：arg_sulfonyl_transfer、acyl_migration 的 `diagram` 写入 `reviewed: true` / `reviewed_by: "Ian"` / `reviewed_on: "2026-12-20"`；其余条目不变（aspartimide true/Ian/2026-12-17；diketopiperazine true/Ian/2026-12-13；pyroglutamate、racemization、oxidation 仍 false）；版本保持 `mechanisms@2026-12-17.8`。
- [x] 两张 SVG 的副标题与页脚改为「已复核（Ian，2026-12-20）」，不再含「草稿—待人工复核」；其余 5 张 SVG 未改。
- [x] `tests/test_diagrams.py`：`reviewed_keys` 为 {aspartimide, diketopiperazine, arg_sulfonyl_transfer, acyl_migration}，日期分别 2026-12-17、2026-12-13、2026-12-20、2026-12-20；草稿断言覆盖 pyroglutamate。
- [x] `python -X utf8 -m pytest tests/test_diagrams.py -q`（6 passed）与 `python -X utf8 -m pytest -q`（457 passed）。
- [x] `python -X utf8 -m pepsynth analyze "QDEVDGPPR" --stdout`：arg_sulfonyl_transfer 与 acyl_migration 显示「已人工复核（Ian，2026-12-20）」。
- [x] 三份代表报告刷新各 +1 版本：aib-demo-fd5e24 v18、long45-f5448b v18、stage1-demo-c90f24 v17；旧版 md/json 与旧资产未改；新资产写入 `assets/v18/`、`assets/v18/`、`assets/v17/`；JSON `rules_version` 为 `mechanisms@2026-12-17.8`。
- [x] README（第 5 项、目录树、已知边界）与本清单（文首、§1、§2、§3.6、§3.7、§6.1、§6.3、§6.12、§6.13、边界声明）同步为 4 张已复核 / 3 张草稿；清单版本 `review-checklist@2026-12-17.12`。
- [ ] 其余 3 张草稿（pyroglutamate、racemization、oxidation）仍待人工复核；26 条保护基 annotate、13 个金属 verified、7 条 PMID 记录更新仍待处理。

### 6.14 2026-12-20 第十三轮修复回归清单

> 对应 F-30（据《第十三轮复审-2026-12-20.md》；pyroglutamate、oxidation 经本轮复核通过但未签署）；本清单不代签。

- [x] racemization.svg：R¹ 标签由 (146,235) 下移至键端左下方 (146,252)，箭头① `M 85 268 Q 130 230 188 192` 保持不变（B: 直指 α-H）；Chrome 760×440 全图与局部放大（viewBox 60 170 240 160、4x）核对：R¹ 不被箭头压过、箭头不压键线与 Cα/其他标签；页脚 `mechanisms@2026-12-17.9 · 草稿—待人工复核`。
- [x] 其余 6 张 SVG 仅同步页脚版本号 `.8 → .9`，图形与签署状态未改。
- [x] `mechanisms.yaml`：版本升为 `2026-12-17.9`，头注释追加第十三轮段；七条 diagram 的 `reviewed` / `reviewed_by` / `reviewed_on` 全部未动（4 张已复核、3 张草稿）。
- [x] `tests/test_diagrams.py`：版本断言同步为 `mechanisms@2026-12-17.9`；reviewed 集合与日期断言未动。
- [x] `python -X utf8 -m pytest tests/test_diagrams.py -q` 通过（2026-12-20，6 passed）。
- [x] `python -X utf8 -m pytest -q` 全量通过（2026-12-20，457 passed）。
- [x] `python -X utf8 -m pepsynth rules` 显示 `mechanisms@2026-12-17.9`。
- [x] `python -X utf8 -m pepsynth analyze "ACDEFGHIK" --stdout`（racemization 触发序列）：racemization 显示「草稿—待人工复核」；`analyze "QDEVDGPPR" --stdout` 中 diketopiperazine「已人工复核（Ian，2026-12-13）」、pyroglutamate「草稿—待人工复核」不变。
- [x] 三份代表报告重跑各 +1 版本：aib-demo-fd5e24 v19（7 文件）、long45-f5448b v19（8 文件）、stage1-demo-c90f24 v18（5 文件）；旧版本 md/json 与旧资产 SHA-256 逐字节不变（v18/v18/v17 基线比对 0 不符），新资产写入 `assets/v19/`、`assets/v19/`、`assets/v18/`；JSON `rules_version` 为 `mechanisms@2026-12-17.9`。
- [x] README（第 5 项与已知边界）与本清单（文首版本对/状态截止/定位、§0.4、§1 row4 与建议顺序、§2 注、§3.4「图内已绘」与问题记录、签署表占位行、§6.3 变更行、本节新增、边界声明）同步；清单版本 `review-checklist@2026-12-17.13`。
- [ ] 《第十四轮修复报告-2026-12-20.md》撰写并随轮交付（不入库）。
- [ ] `mechanisms.yaml` + 7 张 SVG + tests/test_diagrams.py + README.md + 本清单同一 commit（不 push）。
- [ ] 人工确认 F-30 修复并签署 pyroglutamate、racemization、oxidation（第十三轮复审：pyroglutamate、oxidation 已复核通过，racemization 待修复确认）；26 条保护基 annotate、13 个金属 verified、7 条 PMID 记录更新仍待处理。

### 6.15 2026-12-20 PMID 复核落地回归清单

> 对应《PMID复核记录-2026-12-20.md》（7 条文献 PubMed/Europe PMC 检索均无记录；Carpino 2005 同按无 PMID 处理）；仅更新文献检索状态标注，不改任何化学/图形内容与签署状态；本清单不代签。

- [x] `mechanisms.yaml`：8 条 references 的 PMID 标注由「PMID 未核实（…）」更新为「无 PMID（PubMed/Europe PMC 检索无记录，2026-12-20 复核）」（Packman 1995、Lauer 1995、Pedroso 1986、Orlowska 1987、Kaiser 1996、Yang 2022 OPRD、Carpino 1993、Carpino 2005）；6 条 verification_note 同步；头注释全局说明更新并追加本轮段；未编造、未引用任何 PMID；七条 diagram 的 `reviewed` / `reviewed_by` / `reviewed_on` 全部未动（4 张已复核、3 张草稿）。
- [x] 7 张 SVG 仅同步页脚版本号 `.9 → .10`，图形与签署状态未改。
- [x] `tests/test_diagrams.py`：版本断言同步为 `mechanisms@2026-12-17.10`；reviewed 集合与日期断言未动。
- [x] `python -X utf8 -m pytest tests/test_diagrams.py -q` 通过（2026-12-20，6 passed）。
- [x] `python -X utf8 -m pytest -q` 全量通过（2026-12-20，457 passed）。
- [x] `python -X utf8 -m pepsynth rules` 显示 `mechanisms@2026-12-17.10`（其余版本不变）。
- [x] `python -X utf8 -m pepsynth analyze "ACDEFGHIK" --stdout`：racemization 门控输出不变；`analyze "KDEVD" --label DOTA@N --metal Ga@DOTA@N --stdout`：金属 Ga「人工核实签署：Ian，2026-12-20」输出不变（文献元数据更新不影响签署链路）。
- [x] 三份代表报告重跑各 +1 版本：aib-demo-fd5e24 v20（7 文件）、long45-f5448b v20（8 文件）、stage1-demo-c90f24 v19（5 文件）；旧版本 md/json 与旧资产 SHA-256 逐字节不变（v19/v19/v18 基线比对 0 不符），新资产写入 `assets/v20/`、`assets/v20/`、`assets/v19/`；JSON `rules_version` 含 `mechanisms@2026-12-17.10`。
- [x] README（第 5 项与已知边界）与本清单（文首版本对、§3.1/§3.2/§3.3/§3.4/§3.6 文献表、§3.7 Carpino 2005 元数据句、R7 文献项、§4 汇总 8 行与无 PMID 清单、§6.3 变更行、边界声明）同步；清单版本 `review-checklist@2026-12-17.14`。
- [ ] `mechanisms.yaml` + 7 张 SVG + tests/test_diagrams.py + README.md + 本清单同一 commit（不 push）。
- [ ] 人工确认并签署三张草稿图（pyroglutamate、oxidation、racemization）。

### 6.16 2026-12-20 三张草稿图人工复核签署回归清单

> 对应 2026-12-20 人工复核签署：pyroglutamate、racemization、oxidation（复核人 Ian）；仅改签署标记与页脚状态，未改图文与文献内容，按 0.5 不升 `mechanisms` 版本（仍 `2026-12-17.10`）。

- [x] `mechanisms.yaml`：pyroglutamate、racemization、oxidation 的 `diagram` 写入 `reviewed: true` / `reviewed_by: "Ian"` / `reviewed_on: "2026-12-20"`；其余 4 条不变；版本保持 `mechanisms@2026-12-17.10`。
- [x] 三张 SVG 副标题与页脚改「已复核（Ian，2026-12-20）」，不再含「草稿—待人工复核」；其余 4 张未改。
- [x] `tests/test_diagrams.py`：`reviewed_keys` = 全部 7 张；日期映射 aspartimide 2026-12-17、diketopiperazine 2026-12-13、其余 5 张 2026-12-20；pyroglutamate JSON 断言改为 reviewed True / Ian / 2026-12-20。
- [x] `python -X utf8 -m pytest tests/test_diagrams.py -q`（6 passed）与 `python -X utf8 -m pytest -q`（457 passed）。
- [x] `python -X utf8 -m pepsynth rules` → `mechanisms@2026-12-17.10`。
- [x] analyze 抽查：pyroglutamate、racemization、oxidation 均显示「已人工复核（Ian，2026-12-20）」。
- [x] 三份代表报告刷新：aib v21 / long45 v21 / stage1 v20（旧版本 md/json 与旧资产未改；新资产写入 assets/v21、assets/v21、assets/v20）。
- [x] README（第 5 项、目录树、已知边界）与本清单（文首、§1、§3.3~§3.5、§6.1、§6.3、§6.16、边界声明）同步为 7/7 已复核；清单版本 `review-checklist@2026-12-17.15`。
- [x] 无剩余草稿图；26 条保护基与 13 个金属签署、7 条 PMID 记录更新均已完成（见对应落地记录）。


### 6.17 2026-12-31 新增三张机理图人工复核签署回归清单

> 对应 2026-12-31 人工复核签署：asn_succinimide、lys_acylation、tyr_acylation（复核人 Ian）；仅改签署标记与页脚状态，未改图文与文献内容，按 0.5 不升 `mechanisms` 版本（仍 `2026-12-29.1`）。

- [x] `mechanisms.yaml`：asn_succinimide、lys_acylation、tyr_acylation 的 `diagram` 写入 `reviewed: true` / `reviewed_by: "Ian"` / `reviewed_on: "2026-12-31"`；其余 7 条不变；版本保持 `mechanisms@2026-12-29.1`。
- [x] 三张 SVG 副标题与页脚改「已复核（Ian，2026-12-31）」，不再含「草稿—待人工复核」；其余 7 张未改。
- [x] `review_checklist.md`：§3.8–3.10 通用项 45 项与专项项全部勾选、签署栏填 Ian / 2026-12-31 / 通过；§1 总览 8–10 行、§2 勾选范围注、§6.1 签署汇总、§6.3 变更记录、文首状态与版本 `review-checklist@2026-12-31.1` 同步。
- [x] `tests/test_diagrams.py`：`test_new_batch_diagrams_are_signed` 断言 reviewed true / Ian / 2026-12-31、页脚已复核；`tests/test_mechanisms.py` 同步。
- [x] `python -X utf8 -m pytest tests/test_diagrams.py -q` 与 `python -X utf8 -m pytest -q` 均通过（基线 558 passed, 1 skipped）。
- [x] `python -X utf8 -m pepsynth rules` → `mechanisms@2026-12-29.1`（签名不改版本）。
- [x] analyze 抽查：`NG` → asn_succinimide、`K` → lys_acylation、`Y` → tyr_acylation 均显示「已人工复核（Ian，2026-12-31）」，不再显示草稿。
- [x] README（第 5 项、目录树、已知边界）与本清单同步为 10/10 已复核。
- [x] 无剩余草稿图；文献内容核对状态未因本次签署改变（§4 仍按原记录留待后续原文核对）。

---

> 边界声明：本清单不替代领域专家对文献原文的阅读，也不自动修改 SVG 或 YAML。所有「预审疑点」均为静态审阅发现，必须由复核人对照原始文献确认后才能在仓库中落地修改。2026-12-17 的图文修正由 Qoder（AI 实施）按第三轮审查结论执行，未代签；被修改的 6 张图仍为草稿，须经人工复核后按 0.4 恢复 `reviewed: true`。2026-12-17 第四轮复审 F-10~F-14 的修正同样由 Qoder（AI 实施）执行，未代签；6 张草稿与 `diketopiperazine` 签署状态均未改动。2026-12-17 第五轮人工复核的签署信息（复核人 Ian、日期 2026-12-17、6 张逐张结论「通过」、专项项与通用项已核、文献核对表保持「未核对」）由复核人本人提供，Qoder 仅据此落地 YAML / SVG / 测试 / README / 本清单，未代签、未改动图文与规则内容、未升 `mechanisms` 版本。2026-12-17 第六轮修复（F-17~F-21）由 Qoder（AI 实施）按独立复核结论执行，仅改图形、`diagram.note` 与签署标记（回退为 false），未代签、未写新的复核人或日期、未改动文献与规则内容；`mechanisms` 版本按 0.5 升至 `2026-12-17.3`。2026-12-18 第七轮修复（F-23）由 Qoder（AI 实施）按《第七轮复审-2026-12-18.md》执行，仅改 pyroglutamate 图形与版本号，未代签、未写新的复核人或日期、未改动文献与规则内容；`mechanisms` 版本按 0.5 升至 `2026-12-17.4`。2026-12-18 第八轮修复（F-24）由 Qoder（AI 实施）执行，仅改 pyroglutamate 图形与版本号，未代签、未写新的复核人或日期、未改动文献与规则内容；`mechanisms` 版本按 0.5 升至 `2026-12-17.5`。 2026-12-19 第九轮修复（F-25~F-27）由 Qoder（AI 实施）按《文献内容核对-2026-12-19.md》执行：arg_sulfonyl_transfer 图形与 YAML 文本按吲哚 C2（2-位）磺酰化更正、acyl_migration 仅更正 YAML 文献注释并新增 Haug 2002 / Martinez 1979 / Carpino 2005，未代签、未写新的复核人或日期；`mechanisms` 版本按 0.5 升至 `2026-12-17.6`。 2026-12-19 第十轮修复（F-28）由 Qoder（AI 实施）按《第十轮复审-2026-12-19.md》执行：arg_sulfonyl_transfer.svg 右侧稠合环补 2 个碳顶点扩为苯六元环，未代签、未写新的复核人或日期；`mechanisms` 版本按 0.5 升至 `2026-12-17.7`。 2026-12-20 第十一轮修复（F-29）由 Qoder（AI 实施）按《第十一轮复审-2026-12-20.md》执行：arg_sulfonyl_transfer.svg 吲哚标注/箭头修正（骨架与苯环共享边不变），未代签、未写新的复核人或日期；`mechanisms` 版本按 0.5 升至 `2026-12-17.8`。 2026-12-20 第十二轮人工复核（Ian）确认 arg_sulfonyl_transfer（覆盖 F-25/F-28/F-29 修正）与 acyl_migration（F-26/F-27 文献注释）通过并签署 `reviewed: true` / `reviewed_by: Ian` / `reviewed_on: 2026-12-20`；仅改签署标记与页脚状态，未改图文，按 0.5 不升 `mechanisms` 版本（仍 `2026-12-17.8`）。当前另有 3 张草稿（pyroglutamate、racemization、oxidation）待人工复核。 2026-12-20 第十三轮修复（F-30）由 Qoder（AI 实施）按《第十三轮复审-2026-12-20.md》执行：racemization.svg 仅将 R¹ 标签下移至键端左下方 (146,252)（箭头①与化学内容未改），未代签、未写新的复核人或日期；`mechanisms` 版本按 0.5 升至 `2026-12-17.9`。 2026-12-20 PMID 复核落地由 Qoder（AI 实施）按《PMID复核记录-2026-12-20.md》执行：8 条文献的 PMID 标注更新为「无 PMID（PubMed/Europe PMC 检索无记录，2026-12-20 复核）」，未编造/引用 PMID、未改任何化学/图形内容与签署状态；`mechanisms` 版本按 0.5 升至 `2026-12-17.10`。 2026-12-20 三张草稿图人工复核（Ian）：pyroglutamate（覆盖 F-17/F-23/F-24 修正）、racemization（F-18/F-30 修正）、oxidation（F-19 修正）通过并签署 `reviewed: true` / `reviewed_by: Ian` / `reviewed_on: 2026-12-20`；仅改签署标记与页脚状态，未改图文，按 0.5 不升 `mechanisms` 版本（仍 `2026-12-17.10`）；至此 7 张图全部已人工复核。
