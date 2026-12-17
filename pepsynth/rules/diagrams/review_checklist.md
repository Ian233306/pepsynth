# 机理电子流示意图 · 人工复核清单

> 清单版本：`review-checklist@2026-12-17.5`
> 对应规则库：`mechanisms@2026-12-17.4`（7 条机理 / 7 张 SVG）
> 状态截止：2026-12-18——第三轮审查（2026-12-17）修正 6 条机理图文后，6 张图已回退为草稿（`reviewed: false`，待人工重新复核）；`diketopiperazine` 图文未改动，维持 2026-12-13 人工复核（Ian，2026-12-13，`reviewed: true`，仅同步 SVG 页脚版本号）。2026-12-13 的签署历史保留在本文档各图「签署」表与 §6.1，并注明回退留痕。同日第四轮复审（F-10~F-14）后状态不变：6 张草稿仍为 `reviewed: false`，`diketopiperazine` 沿用 2026-12-13 签署；机理库升至 `mechanisms@2026-12-17.2`（aspartimide 开环产物、pyroglutamate 条件分写、oxidation 文献注释修正），报告资产改按版本隔离写入 `assets/v{N}/`。同日第五轮人工复核（2026-12-17）：Ian 逐张复核 6 张草稿图（含第四轮 F-11/F-12/F-13 新表述与对应 SVG 底注），结论全部通过，已按 0.4 签署 `reviewed: true` / `reviewed_by: Ian` / `reviewed_on: 2026-12-17`，SVG 副标题与页脚改为「已复核（Ian，2026-12-17）」；仅改签署标记与页脚状态，未改图文，按 0.5 不升 `mechanisms` 版本（仍为 `mechanisms@2026-12-17.2`）。本轮勾选的是图文与清单项的人工确认；各图「文献核对」表与 §4 汇总按本轮指定仍标「未核对」，原文逐篇核验留待后续。同日第六轮独立复核（《六张机理图独立复核-2026-12-17.md》F-17~F-21）：pyroglutamate、racemization、oxidation、acyl_migration、arg_sulfonyl_transfer 五张图存在结构与电子流问题并已修正；按 0.5 升 `mechanisms` 版本至 `2026-12-17.3`，这 5 张 `reviewed` 回退为 false、复核人/日期清空、SVG 副标题与页脚改回「草稿—待人工复核」，待人工重新复核；aspartimide（图文未改）与 diketopiperazine 的签署保持不变。本轮未改动任何文献核对结论。2026-12-18 第七轮复审（《第七轮复审-2026-12-18.md》F-23）：pyroglutamate 左侧 N 端 Gln 侧链只画了一个 CH₂（画成 Asn 侧链，与右侧产物五元环的两个环 CH₂ 不一致），已在 Cα 与侧链羰基之间补第二个 CH₂（侧链改为 `CH₂–CH₂–C(=O)NH₂`）并调整箭头①与 CH₂/O/NH₂ 标签位置；按 0.5 升 `mechanisms` 版本至 `2026-12-17.4`，该图仍为 `reviewed: false`、复核人/日期为空、SVG 副标题与页脚保持「草稿—待人工复核」，待人工重新复核；其余 6 张的签署状态与图文均未改动。本轮未改动任何文献核对结论。
> 定位：本清单是复核工作底稿，不是结论。未复核图在报告中标注「草稿—待人工复核」；已复核图标注「已人工复核（复核人，日期）」。2026-12-17 第五轮人工复核后 7 张图曾均为已复核（6 张由 Ian 于 2026-12-17 签署，`diketopiperazine` 沿用 Ian / 2026-12-13 签署）；同日第六轮改图后当前为 2 张已复核（aspartimide Ian / 2026-12-17、diketopiperazine Ian / 2026-12-13）、5 张草稿（pyroglutamate、racemization、oxidation、arg_sulfonyl_transfer、acyl_migration，因 F-17~F-21 修正回退，待人工重新复核；其中 pyroglutamate 于 2026-12-18 第七轮 F-23 再次改图，仍为草稿）；签署信息由复核人本人提供，本清单不代签。

## 0. 使用说明

### 0.1 复核对象

| 对象 | 位置 | 作用 |
| --- | --- | --- |
| 机理文本 / 文献 | [`../mechanisms.yaml`](../mechanisms.yaml) | pathway、抑制策略、参考文献、`diagram.reviewed` 门控 |
| 静态示意图 | `./*.svg`（7 张） | 人工预置电子流；运行时只复制，不生成、不修改箭头 |
| 风险规则 | [`../sequence_risks.yaml`](../sequence_risks.yaml) | `related_risks` 的反向引用（`mechanism_keys`） |
| 工业维度 | [`../dimensions.yaml`](../dimensions.yaml) | `related_dimensions` 的合法性 |
| 报告渲染 | [`../../report.py`](../../report.py) | 草稿/已复核标签、图片链接、资产复制 |
| 测试 | [`../../../tests/test_diagrams.py`](../../../tests/test_diagrams.py) | SVG 解析、页脚、报告标签、资产复制 |

### 0.2 单张复核步骤

1. 在浏览器打开 SVG（100% 与 50% 缩放各看一遍），对照本清单「图内已绘」核对物种。
2. 阅读 `mechanisms.yaml` 中该条的 `description` / `pathway` / `suppression` / `references`。
3. 逐项勾选第 2 节通用项与第 3 节该图专项项。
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
3. 同步测试：`tests/test_diagrams.py` 按图维护状态——`reviewed: true` 的图必须含「已复核（复核人，日期）」且不含草稿字样，`reviewed: false` 的图保留「草稿—待人工复核」；版本断言为 `mechanisms@2026-12-17.4`。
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
| 3 | `pyroglutamate` | 焦谷氨酸 | [pyroglutamate.svg](./pyroglutamate.svg) | N 端 Gln / N 端 Glu | RSK-SID-05/06 | false | —（待人工复核） | 第六轮改图回退（F-17：肽链连接误画为酯键、产物缺 α-羰基酰胺、电子流缺 O⁻→C 回推）；第七轮 F-23 补第二个 CH₂ 后仍为草稿，待人工重新复核 |
| 4 | `racemization` | 偶联活化与消旋 | [racemization.svg](./racemization.svg) | His / Cys / 活化中间体 / 高温或强碱 | RSK-RAC-01/02 | false | —（待人工复核） | 第六轮改图回退（F-18：底物/烯醇缺 N 取代基、烯醇保留 α-H、缺 OAr、H⁺ 箭头指向羰基碳、电子流标注错误），待人工重新复核 |
| 5 | `oxidation` | 氧化与二聚 | [oxidation.svg](./oxidation.svg) | Met / Trp / Cys | RSK-OXI-01/02/03 | false | —（待人工复核） | 第六轮改图回退（F-19：S 不在键交点、缺第一步反应箭头与第二次 [O]、Cys 缺 S–H 键线、硫自由基未注明从略），待人工重新复核 |
| 6 | `arg_sulfonyl_transfer` | Arg 磺酰基转移 | [arg_sulfonyl_transfer.svg](./arg_sulfonyl_transfer.svg) | Arg(Pbf) / Arg(Pmc) | RSK-ARG-01 | false | —（待人工复核） | 第六轮改图回退（F-21：胍基碳缺 C=N 双键、价键不完整），待人工重新复核 |
| 7 | `acyl_migration` | N→O 酰基迁移与 O-酰化 | [acyl_migration.svg](./acyl_migration.svg) | Ser / Thr | RSK-SID-07 | false | —（待人工复核） | 第六轮改图回退（F-20：右侧脱酰后 N 应为 NH₂、R′ 省略 α-羰基），待人工重新复核 |

**建议重新复核顺序**（按第三轮审查问题的严重度，不代表化学重要性）：aspartimide（F-1）→ pyroglutamate（F-2）→ arg_sulfonyl_transfer（F-3）→ oxidation（F-4）→ racemization（F-5）→ acyl_migration（F-6）。前两项涉及关键机理方向，优先处理；`diketopiperazine` 2026-12-13 签署沿用，无需重签。**2026-12-17 第五轮已按该顺序由 Ian 逐张复核，6 张全部通过并签署。** **2026-12-17 第六轮独立复核发现 pyroglutamate、racemization、oxidation、acyl_migration、arg_sulfonyl_transfer 五张图需改图/重画（F-17~F-21），已修正并回退为草稿；重新复核顺序建议：racemization（F-18，整图重画）→ pyroglutamate（F-17）→ oxidation（F-19）→ acyl_migration（F-20）→ arg_sulfonyl_transfer（F-21）。**

## 2. 通用检查项（每张图都要过）

- [ ] **G1 文件可解析**：SVG 能被 XML 解析器读取，浏览器打开无报错；`diagram.file` 为规则库内相对路径，不含 `..`，扩展名为 `.svg`/`.png`（loader 已有校验）。
- [ ] **G2 标题与图注一致**：图内大标题、side 标签与 YAML `caption` 不冲突；Markdown 报告中的 alt 文本与 caption 一致。
- [ ] **G3 页脚状态**：页脚含 `mechanisms@2026-12-17.4` 与当前状态（草稿或已复核 + 复核人/日期），且与 YAML `reviewed` 一致。
- [ ] **G4 箭头方向**：所有电子流箭头从供体（孤对电子、π 键、σ 键）指向受体（空轨道、π*、σ*），不得反向或指向原子而非键；箭头不得跨越无关原子造成歧义。
- [ ] **G5 电荷与守恒**：形式电荷、质子数、质量守恒；离去基团与接受基团的电荷匹配；氧化还原半反应配平。
- [ ] **G6 完整性**：关键中间体、副产物、离去基团齐全；故意从略的部分必须在报告可见的文本层（`caption` 或 YAML `note`）注明，不能只写在图片页脚。
- [ ] **G7 图文一致**：图内物种、步骤顺序、条件与 `pathway` 文本逐步对应；描述与图冲突时以文献为准统一，不能只改一处。
- [ ] **G8 图策一致**：图中所画关键步骤必须有对应的 `suppression` 策略；抑制策略也不得声称图中未画的步骤。
- [ ] **G9 文献支撑**：至少抽查 1 篇原始文献；关键箭头（成键/断键方向、中间体）必须由原始研究或权威综述支撑，不能只靠 DOI 存在。
- [ ] **G10 立体化学**：手性中心、双键几何、环张力等如与结论相关必须标注；消旋图必须明确「任一面质子化」及构型比例取决于条件。
- [ ] **G11 可读性**：A4 打印、灰度、50% 缩放后文字仍可读；无重叠、裁切、超界；字号不小于 11。
- [ ] **G12 术语一致**：残基缩写、保护基（Pbf/Pmc/Boc/Trt/tBu）、linker（2-CTC/Sieber/Rink）、树脂与端基命名与全库一致。
- [ ] **G13 报告端显示**：Markdown 中图片链接、caption、`diagram.note` 正常；保存报告后 `assets/v{N}/*.svg`（按报告版本隔离）复制成功；JSON `diagram` 字段完整（`file`/`source`/`reviewed`/`caption`）。
- [ ] **G14 关联闭环**：`related_risks` 与 `sequence_risks.yaml` 的 `mechanism_keys` 双向一致；`related_dimensions` 均存在于 `dimensions.yaml`；每条机理至少被一条规则引用。
- [ ] **G15 静态边界**：确认图为人工预置资产；复核过程不得引入「运行时自动生成/修改箭头」的机制。

注（2026-12-17 第五轮人工复核）：本节 6 张图（aspartimide、pyroglutamate、racemization、oxidation、arg_sulfonyl_transfer、acyl_migration）的专项检查项已由 Ian 逐条确认并全部勾选；`diketopiperazine` 不在本轮复核范围，D1~D6 勾选状态沿用 2026-12-13 原样。勾选口径为「图文与清单项的人工确认」，不等于文献原文逐篇核验——各图「文献核对」表与 §4 汇总按本轮指定仍标「未核对」（含 F-14 更正的 DiMarchi 1982、Stierandova 1994、Carpino 1993）。

注（2026-12-17 第六轮修复，未代签）：pyroglutamate、racemization、oxidation、acyl_migration、arg_sulfonyl_transfer 五张图已改图/重画（F-17~F-21），按 0.5「任何已签字的图再次改图，必须把 `reviewed` 重置为 `false` 并重新复核」，本节 G1~G15 与这 5 张图的专项项一律取消勾选，待人工重新复核后再逐项勾选；aspartimide 与 diketopiperazine 图文未改动，其第五轮 / 2026-12-13 的确认结论保留在各自章节，但本节为全图通用项，按保守口径同样取消勾选。2026-12-18 第七轮（F-23）再次改 pyroglutamate 图，本节 G1~G15 与该图专项项仍保持取消勾选，待人工重新复核。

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
| 1 | Kong MJW et al. (2025) ChemBioChem | 10.1002/cbic.202500490 | 40857621 | 综述：酯型/非酯型 Asp 保护、Dmb/Hmb、Fmoc 替代基团 | 已核对（第三轮审查 §6，2026-12-17）：支撑「Asp 后一位主链酰胺氮去质子化后进攻 β-羧基羰基」；待人工复核 |
| 2 | Michels T et al. (2012) Org. Lett. | 10.1021/ol3007925 | 23025410 | 哌啶脱保护液中加有机酸抑制 aspartimide | 已核对（第三轮审查 §6，2026-12-17）：支撑「amidate 进攻 OtBu 保护侧链羧基羰基」；待人工复核 |
| 3 | Packman LC et al. (1995) Tetrahedron Lett. | 10.1016/0040-4039(95)01522-1 | 未核实（该刊该卷未被 PubMed 收录） | Hmb 抑制双重 aspartimide | 未核对（本轮未逐篇核验原文） |
| 4 | Lauer JL et al. (1995) Lett. Pept. Sci. | 10.1007/bf00117955 | 未核实（同上） | -Asp-Xaa- 序列依赖性（Asp-Gly/Asp-Ser 等） | 未核对（本轮未逐篇核验原文） |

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
| 1 | Yang Y et al. (2022) ACS Omega | 10.1021/acsomega.2c00214 | 35449974 | 2% DBU/5% 哌嗪/NMP 降低 DKP；仲胺介导的 Fmoc 脱除 |  |
| 2 | Wang J et al. (2022) ACS Omega | 10.1021/acsomega.2c05915 | 36570276 | Tirzepatide DKP 机理；倒数第二位 Pro；DFT 过渡态与抑制 |  |
| 3 | Pedroso E et al. (1986) Tetrahedron Lett. | 10.1016/s0040-4039(00)84089-7 | 未核实（该刊该卷未被 PubMed 收录） | 二肽树脂/苄酯型 linker 成环的经典情形 |  |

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
| reviewed | false（第六轮改图回退、第七轮 F-23 再次改图；复核人/日期清空，待人工重新复核） |

![焦谷氨酸：N 端 Gln 侧链酰胺被 α-氨基进攻并脱 NH3 成环](./pyroglutamate.svg)

**图内已绘**（2026-12-17 第六轮 F-17、2026-12-18 第七轮 F-23 修正后）：N 端 Gln 的 `H₂N–Cα`、侧链 `CH₂–CH₂–C(=O)NH₂`（第七轮 F-23 补第二个 CH₂；原只画一个 CH₂ 即 Asn 侧链，与右侧五元环的两个环 CH₂ 不一致）、C 端以酰胺键 `C(=O)–NH–R（肽链）` 连接（原图误画为酯键 `C(=O)–O–R`，已把 O 标签改为 `NH`）；箭头① α-N 孤对 → 侧链羰基 C（加成）；箭头② `C=O π → O`（得四面体中间体）；箭头③ `O⁻ → C`（回推，复原 C=O）；箭头④ `C–N σ → NH₂⁻`（再质子化为 NH₃ 离去）；右侧焦谷氨酸五元内酰胺环，环上 Cα 以 `Cα–C(=O)–NH–R（肽链）` 外伸（原图 Cα 直接连 R、缺 α-羰基，已补）；质量变化标注 Gln −17 Da / Glu −18 Da；底注「N 端 Gln：碱性（哌啶脱保护）或弱酸/加热可环化；N 端 Glu：主要经酸性/加热（如 TFA 裂解）脱水环化，速率较慢（条件依赖、待核实）；环化后 N 端不再可偶联。」（2026-12-17 修订，已删除「中性至碱性」「DKP 中间体」表述；第四轮复审 F-12 按 Gln/Glu 分写条件并注明条件依赖、待核实）。

**pathway 原文**：

> α-氨基 → 分子内进攻侧链 γ-羰基 → 四面体中间体 → 脱 NH₃（Gln）或 H₂O（Glu）→ 焦谷氨酸（5-氧代脯氨酸）五元内酰胺；N 端封闭后不再可偶联。

**专项检查**（第六轮改图、第七轮 F-23 再次改图后取消勾选，待人工重新复核）：

- [ ] **P1 进攻方向（关键）**：已按第三轮审查（F-2）统一：YAML `description`/`pathway` 与 RSK-SID-05 已改为「α-氨基进攻侧链 γ-酰胺羰基」；SVG 与 caption 原方向正确，未改。
- [ ] **P2 质量变化**：Gln 起始 −17 Da（脱 NH₃）；Glu 起始 −18 Da（脱 H₂O）；图中标注与 `description` 一致（2026-12-17 核对）。
- [ ] **P3 条件一致性**：原勾选基于「碱性（哌啶脱保护）或弱酸/加热均可促进」的合并表述与 DiMarchi 1982「（已核对）」。2026-12-17 第四轮复审（F-12）改为分写：N 端 Gln 在碱性（哌啶脱保护）或弱酸/加热下可环化；N 端 Glu 主要经酸性/加热（如 TFA 裂解）脱水环化，速率较慢（条件依赖、待核实）。DiMarchi 1982 的核对标注更正为「未核对（据原清单，待人工复核）」（F-14），删除「（已核对）」。2026-12-17 第五轮人工复核确认分写表述无误（文献核对表仍标「未核对」）。
- [ ] **P4 环结构**：5-oxoproline 五元内酰胺；核对 N–H、C=O、Cα 与后续肽链的连接——第六轮 F-17 修正后两侧均按 `Cα–C(=O)–NH–R（肽链）` 绘制（原左侧为酯键 O–R、右侧缺 α-羰基），需人工重新核对；第七轮 F-23 修正后左侧侧链按 `Cα–CH₂–CH₂–C(=O)NH₂` 绘制（与右侧五元环的两个环 CH₂ 对应，原只画一个 CH₂ 即 Asn 侧链），需人工重新核对；N 端封闭后不再可偶联。
- [ ] **P5 Gln vs Glu**：`description` 已分别写明 Gln（脱 NH₃，−17 Da）与 Glu（脱 H₂O，−18 Da），pathway 分别标注 NH₃/H₂O；2026-12-17 第四轮复审（F-12）将环化条件按 Gln/Glu 分写（Gln：碱性（哌啶脱保护）或弱酸/加热；Glu：主要经酸性/加热，如 TFA 裂解，脱水环化，速率较慢）并注明「条件依赖、待核实」；Glu 较慢的说明保留在关联风险 RSK-SID-06。2026-12-17 第五轮人工复核确认。
- [ ] **P6「经 DKP 中间体」表述**：已从 SVG 底注删除（无依据的说法不保留）。
- [ ] **P7 抑制策略**：避免长时间酸性暴露/加热、纯化后尽快冻干、必要时直接用焦谷氨酸起始；与图条件对应。`suppression` 沿用原文未改；是否补充碱性（哌啶）暴露的抑制项：2026-12-17 第五轮人工复核确认按现表述通过，本轮不改 `suppression`。

**预审疑点（清单整理时发现，未改图，需复核人确认）**：

- P1：图与 caption 正确，`description`/`pathway`/RSK-SID-05 反向；这是文本层不一致，不是图错。若确认，按文献统一改文本即可，图可保留。
- P3：条件描述三方不一致（SVG 中性至碱性 / pathway 弱酸或加热 / DiMarchi 1982 弱酸）；请复核人按原始文献给出 Gln 与 Glu 的分别条件。
- 2026-12-17 处置：第三轮审查（F-2）确认 P1、P3 成立，已统一改文本与 SVG 底注并删除「DKP 中间体」表述；修正后 `reviewed` 回退为 false（2026-12-17 第三轮）；同日第五轮人工复核通过，已签署 `reviewed: true`（Ian，2026-12-17）；2026-12-17 第六轮独立复核（F-17）发现肽链连接与电子流问题，已改图并再次回退为草稿；2026-12-18 第七轮独立复核（F-23）发现侧链少一个 CH₂，已补画并保持草稿。

**文献核对**：

| # | 文献 | DOI | PMID 状态 | 本图用它支撑 | 核对结果（复核人填） |
| --- | --- | --- | --- | --- | --- |
| 1 | DiMarchi RD et al. (1982) Int. J. Peptide Protein Res. | 10.1111/j.1399-3011.1982.tb03027.x | 7118385 | SPPS 中 Gln 弱酸催化环化为焦谷氨酸的直接证据 | 未核对（据原清单，待人工复核） |
| 2 | Orlowska A et al. (1987) Int. J. Peptide Protein Res. | 10.1111/j.1399-3011.1987.tb03322.x | 未核实（该刊该卷未被 PubMed 收录） | N 端 Gln 焦谷氨酰化的序列依赖性 | 未核对（本轮未逐篇核验原文） |
| 3 | D'Hondt M et al. (2014) J. Pharm. Biomed. Anal. | 10.1016/j.jpba.2014.06.012 | 25044089 | 综述：pyroglutamate/DKP/aspartimide 等典型多肽杂质 | 未核对（本轮未逐篇核验原文） |

**问题记录**：

| 编号 | 位置（图/文本/文献） | 问题描述 | 处理 | 状态 |
| --- | --- | --- | --- | --- |
| F-2 | YAML `description`/`pathway`；`sequence_risks.yaml` RSK-SID-05；SVG 底注 | 文本方向反向（写「侧链进攻 α-氨基」），且条件三方不一致、「经 DKP 中间体」无依据 | 2026-12-17 已改为「α-氨基进攻侧链 γ-羰基」；条件统一为「碱性（哌啶）或弱酸/加热」；删除 DKP 中间体表述；`reviewed` 回退为 false | 已人工复核（Ian，2026-12-17）通过 |
| F-12 | YAML `description`；SVG 底注；P3/P5 | 把 Gln/Glu 合并写成「碱性（哌啶）或弱酸/加热」可环化，未区分 Glu 主要经酸性/加热脱水环化且较慢 | 2026-12-17 第四轮复审：条件分写（Gln：碱性（哌啶脱保护）或弱酸/加热；Glu：主要经酸性/加热（如 TFA 裂解）脱水环化，速率较慢）并注明「条件依赖、待核实」；`reviewed` 保持 false | 已人工复核（Ian，2026-12-17）通过 |
| F-17 | SVG 左侧肽链连接、右侧产物外伸键、电子流箭头 | 肽链连接误画为酯键 `C(=O)–O–R`（应为酰胺 `C(=O)–NH–R`）；右侧产物 Cα 直接连 R、缺 α-羰基酰胺；电子流缺 `O⁻ → C` 回推箭头，离去基团未说明 NH₂⁻ 再质子化 | 2026-12-17 第六轮：左侧 O 标签改 `NH`、右侧补 `C(=O)–NH–R`、电子流改为 ①加成 ②C=O π→O ③O⁻→C 回推 ④C–N σ→NH₂⁻（再质子化为 NH₃）；`reviewed` 回退为 false | 待人工复核 |
| F-14 | §3.3/§3.6/§4 文献核对表 | DiMarchi 1982、Stierandova 1994、Carpino 1993 标「已核对（第三轮审查 §6）」，但第三轮实际未核对这些原文 | 2026-12-17 第四轮复审改为「未核对（据原清单，待人工复核）」；P3 句中「（已核对）」已删除；Kong 2025、Michels 2012 保留「已核对」（第三轮已核出版商摘要） | 待人工复核（文献原文未逐篇核验，按本轮指定保持「未核对」） |
| F-23 | SVG 左侧 N 端 Gln 侧链（`pepsynth/rules/diagrams/pyroglutamate.svg`） | 侧链只画了一个 CH₂（`Cα–CH₂–C(=O)NH₂`，即 Asn 侧链）；Gln 侧链应为 `Cα–CH₂–CH₂–C(=O)NH₂`，与右侧产物五元环的两个环 CH₂ 不一致（按左图成环只得四元环） | 2026-12-18 第七轮：在 Cα 与侧链羰基之间补第二个 CH₂，并相应调整箭头①（α-N → 侧链羰基 C）与箭头②③④的坐标及 CH₂/O/NH₂ 标签位置；`reviewed` 保持 false、复核人/日期为空 | 待人工复核 |

**签署**：

| 复核人 | 日期 | 结论（通过/修改后通过/退回） | 主要修改意见 |
| --- | --- | --- | --- |
| Ian | 2026-12-13 | 通过 | 预审疑点保留跟踪；后续改图/改文须重置 reviewed 并升版本（历史记录，2026-12-17 因 F-2 修正已回退） |
| Ian | 2026-12-17 | 通过 | 第五轮人工复核：图、pathway、抑制策略与专项检查项逐条确认无误（含第四轮复审新表述与 SVG 底注）；签署 `reviewed: true` / `reviewed_by: Ian` / `reviewed_on: 2026-12-17`；文献核对表按本轮指定仍标「未核对」（历史记录；2026-12-17 因第六轮 F-17 改图已回退为草稿，待重新复核） |
| — | —（待人工复核） | — | 第六轮 F-17 与第七轮 F-23 修正后尚未复核；重新复核通过前不得把 `reviewed` 置 true |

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
| reviewed | false（第六轮改图回退；复核人/日期清空，待人工重新复核） |

![消旋：碱夺取 α-H，经平面烯醇式中间体再质子化](./racemization.svg)

**图内已绘**（2026-12-17 第六轮 F-18 整图重画后）：左侧 N 保护活化酯 `R¹–Cα(H)(NH–R²)–C(=O)–OAr`（原图缺 N 取代基、Cα 无手性，已补 `NH–R²`）；碱 `B:` 夺取 α-H（箭头①）；箭头② `C–H σ → Cα=C π`（原标注误写 `C–H σ → C=O π`，已改正并指向 Cα–C 键）；箭头③ `C=O π → O`（新增）；中间平面烯醇式 `R¹–Cα(NH–R²)=C(O⁻)(OAr)`（原图烯醇仍保留 α-H、缺 OAr、O⁻ 未成键，已改正）；右侧 H⁺ 从 Cα 两面进攻（原箭头终点落在羰基碳，已改指 Cα）→ L-肽/D-肽；底注新增「R¹ = 氨基酸侧链；R² = N 端保护基或肽链；Ar = 活化酯的芳基氧离去基团。」；底注「活化/偶联步骤（尤其 His、Cys 等残基与过量碱、长时间反应）最易消旋；片段缩合亦引入；5(4H)-噁唑酮路径从略。」（2026-12-17 删去 Ser；第六轮补入取代基说明）。YAML `diagram.note` 声明「本图只画经烯醇式的消旋路径，片段缩合中常见的 5(4H)-噁唑酮路径从略」。

**pathway 原文**：

> 羧基活化 → 活化中间体 → 碱夺取 α-H → 烯醇式（平面）中间体 → 再质子化 → L/D 混合物；His 咪唑与 Cys 巯基可催化该路径。

**专项检查**（第六轮整图重画后取消勾选，待人工重新复核）：

- [ ] **R1 电子流**：B: 孤对 → α-H（σ*）；`C–H σ → Cα=C π`（第六轮 F-18 改正，原标注误为 `C–H σ → C=O π`）；另画 `C=O π → O`；烯醇式为 `R¹–Cα(NH–R²)=C(O⁻)(OAr)`；再质子化从 Cα 两面进入（第六轮已把 H⁺ 箭头终点由羰基碳改为 Cα）。需人工重新核对箭头方向与碱的中性/阴离子形式。
- [ ] **R2 活化形式**：图中 OAr 代表活化酯（底物已补 `NH–R²`，烯醇式亦保留 OAr 成键）；注明具体体系（HOBt/Oxyma 酯、对称酸酐、酰卤等）会改变烯醇式稳定性与消旋程度。
- [ ] **R3 平面性**：烯醇式 Cα 为 sp² 且不再保留 α-H（第六轮 F-18 已去掉烯醇 Cα 上的 H）；图中「平面化」标注是否明确；L/D 产物未画楔线可接受，但需文字说明「比例取决于碱、溶剂、温度」。
- [ ] **R4 噁唑酮路径**：已在 YAML `diagram.note` 声明「本图只画经烯醇式的消旋路径，片段缩合中常见的 5(4H)-噁唑酮路径从略」（报告文本层可见）。
- [ ] **R5 催化残基一致性**：已从 SVG 底注删除 Ser（无依据的残基）；底注改为「His、Cys 等残基」，与 YAML `triggers`（His/Cys）一致。
- [ ] **R6 抑制策略**：DIC/Oxyma、HATU/HOAt、DEPBT、控碱/控温、His 保护策略；与图对应，不得声称图中未画的步骤。
- [ ] **R7 文献**：Kaiser 1996 与 Yang 2022 OPRD 的 PMID 未核实；Ye 2005、Palasek 2007 已核实；抽查时优先用已核实条目支撑关键箭头。

**预审疑点（清单整理时发现，未改图，需复核人确认）**：

- R5：Ser 出现在图注但不在 triggers/关联风险中，属于覆盖范围不一致。
- R4：噁唑酮路径未画且未声明从略，建议补注，属于完整性改进项。
- 2026-12-17 处置：第三轮审查（F-5）确认 R4、R5 成立，已删除 Ser 并在 YAML `diagram.note` 声明噁唑酮路径从略；修正后 `reviewed` 回退为 false（2026-12-17 第三轮）；同日第五轮人工复核通过，已签署 `reviewed: true`（Ian，2026-12-17）；2026-12-17 第六轮独立复核（F-18）判定本图需退回重画，已重画并再次回退为草稿。

**文献核对**：

| # | 文献 | DOI | PMID 状态 | 本图用它支撑 | 核对结果（复核人填） |
| --- | --- | --- | --- | --- | --- |
| 1 | Kaiser T et al. (1996) Tetrahedron Lett. | 10.1016/0040-4039(95)02406-9 | 未核实（该刊该卷未被 PubMed 收录） | Fmoc-Cys(Trt)-OH 步进合成中的消旋研究 | 未核对（本轮未逐篇核验原文） |
| 2 | Yang Y et al. (2022) Org. Process Res. Dev. | 10.1021/acs.oprd.2c00144 | 未核实（未检索到对应 PubMed 记录） | His 消旋与 Nα-DIC 封端；活化策略 | 未核对（本轮未逐篇核验原文） |
| 3 | Ye YH et al. (2005) Biopolymers | 10.1002/bip.20201 | 15627282 | DEPBT 低消旋偶联试剂 | 未核对（本轮未逐篇核验原文） |
| 4 | Palasek SA et al. (2007) J. Peptide Sci. | 10.1002/psc.804 | 17121420 | 微波 Fmoc SPPS 中消旋与 aspartimide | 未核对（本轮未逐篇核验原文） |

**问题记录**：

| 编号 | 位置（图/文本/文献） | 问题描述 | 处理 | 状态 |
| --- | --- | --- | --- | --- |
| F-18 | SVG 底物、烯醇中间体、电子流箭头与 H⁺ 箭头 | 底物与烯醇均缺 N 取代基（Cα 无手性、不能消旋）；烯醇仍保留 α-H、缺 OAr、O⁻ 未与原子成键；电子流误标 `C–H σ → C=O π`；H⁺ 箭头终点落在羰基碳而非 Cα | 2026-12-17 第六轮整图重画：底物改 `R¹–Cα(H)(NH–R²)–C(=O)–OAr`，烯醇改 `R¹–Cα(NH–R²)=C(O⁻)(OAr)`，电子流改 ①B: 夺 α-H ②C–H σ → Cα=C π ③C=O π → O，H⁺ 两支箭头改指 Cα 两面；`reviewed` 回退为 false | 待人工复核 |
| F-5 | SVG 底注；YAML `diagram.note` | 底注写「His、Cys、Ser 等残基」但 triggers 仅 His/Cys，Ser 无依据；图只画烯醇式路径，未声明片段缩合常见的噁唑酮路径从略 | 2026-12-17 已删去 Ser；`diagram.note` 增加「本图只画经烯醇式的消旋路径，片段缩合中常见的 5(4H)-噁唑酮路径从略」；`reviewed` 回退为 false | 已人工复核（Ian，2026-12-17）通过 |

**签署**：

| 复核人 | 日期 | 结论（通过/修改后通过/退回） | 主要修改意见 |
| --- | --- | --- | --- |
| Ian | 2026-12-13 | 通过 | 预审疑点保留跟踪；后续改图/改文须重置 reviewed 并升版本（历史记录，2026-12-17 因 F-5 修正已回退） |
| Ian | 2026-12-17 | 通过 | 第五轮人工复核：图、pathway、抑制策略与专项检查项逐条确认无误（含第四轮复审新表述与 SVG 底注）；签署 `reviewed: true` / `reviewed_by: Ian` / `reviewed_on: 2026-12-17`；文献核对表按本轮指定仍标「未核对」（历史记录；2026-12-17 因第六轮 F-18 改图已回退为草稿，待重新复核） |
| — | —（待人工复核） | — | 第六轮 F-18 修正后尚未复核；重新复核通过前不得把 `reviewed` 置 true |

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
| reviewed | false（第六轮改图回退；复核人/日期清空，待人工重新复核） |

![氧化：Met 硫醚→亚砜/砜；Cys 巯基→二硫键二聚](./oxidation.svg)

**图内已绘**（2026-12-17 第六轮 F-19 修正后）：a. Met 三个结构 `R–S–R′`（硫醚）→ `R–S(=O)–R′`（亚砜，+16 Da）→ `R–S(=O)(=O)–R′`（砜，+32 Da），S 位于键交点、键线在原子标签处断开（原图 S 标签偏离键交点、R 标签贴近交点、左端为无标签悬空键）；两步各画反应箭头并各标 `[O]（2e⁻）`（原图缺第一步箭头、第二次氧化未标 [O]）；b. Cys `2 R–SH → R–S–S–R + 2H⁺ + 2e⁻`，两分子均补 S–H 键线（原图 H 为游离文字、无 S–H 连线），二硫键（−2H）；底注注明「硫自由基中间体、Trp 吲哚环氧化产物（羟基吲哚/开环）与 S-烷基化从略」（2026-12-17 补入 S-烷基化；第六轮补入硫自由基中间体从略）。YAML `diagram.note` 同步声明「图中仅画 Met 氧化（亚砜/砜）与 Cys 二硫键，硫自由基中间体、Trp 吲哚环氧化产物（羟基吲哚/开环）与 S-烷基化从略」（报告文本层可见）。

**description 关键句（2026-12-17 修正）**：Fmoc/tBu 策略的 TFA 裂解可促进 Met 氧化与 S-烷基化（可通过清除剂或无氧化性裂解液配方抑制，并非必然）。

**pathway 原文**：

> Met：硫醚 → 亚砜（+16）→ 砜（+32）；Cys：巯基 → 硫自由基 → 二硫键二聚体；Trp：吲哚环氧化生成羟基吲哚或开环产物。

**专项检查**（第六轮改图后取消勾选，待人工重新复核）：

- [ ] **O1 Met 逐级氧化**：S → S=O（+16）→ SO₂（+32）；第六轮 F-19 已重画三个结构（S 在键交点、键线在标签处断开）并为两步各画反应箭头与 `[O]（2e⁻）`；需人工重新核对 O 数、质量差与标注；亚砜若画 S=O，建议注明电荷分离式 S⁺–O⁻ 或说明表示法，避免被误读为高价硫。
- [ ] **O2 Cys 半反应**：`2 R–SH → R–S–S–R + 2H⁺ + 2e⁻`；第六轮 F-19 已补两分子的 S–H 键线、把电子流箭头改为由两条 S–H 键指向「2H⁺ + 2e⁻」，并在 `diagram.note` 与 SVG 底注写明「硫自由基中间体从略」；需人工重新核对配平与两个 H 的去向。
- [ ] **O3 Trp 从略可见性**：已把「硫自由基中间体、Trp 吲哚环氧化产物（羟基吲哚/开环）与 S-烷基化从略」写进 YAML `diagram.note`（报告文本层可见），并同步 SVG 底注；第六轮改图后需人工重新确认可见性。
- [ ] **O4 S-烷基化一致性**：`description` 已由「必然伴随」改为「TFA 裂解可促进 Met 氧化与 S-烷基化（可通过清除剂或无氧化性裂解液配方抑制，并非必然）」；`diagram.note` 注明 S-烷基化从略（未补画 pathway/图）。
- [ ] **O5 条件/阶段**：偶联、裂解、纯化、储存；抗氧化剂 DTT/硫代硫酸钠；与 suppression 一致。
- [ ] **O6 标题与覆盖**：标题「氧化与二聚」含 Trp，图只画 Met/Cys；确认「部分覆盖 + 明示从略」可接受，且报告文字不暗示 Trp 已画。
- [ ] **O7 文献**：Nandhini 2023、Huang 1999 支撑 Met(O)/S-烷基化；Yang 2016 为专著章节，无 PMID；抽查时优先用期刊原始研究。

**预审疑点（清单整理时发现，未改图，需复核人确认）**：

- O3：Trp 从略只写在 SVG 页脚，报告文本层不可见；这是可见性问题，建议改 YAML `note`/`caption`。
- O4：description 的 S-烷基化在 pathway/图中没有对应，属于图文范围不一致。
- 2026-12-17 处置：第三轮审查（F-4）确认 O3、O4 成立，已去掉「必然」绝对化表述并把从略范围写入 YAML `diagram.note`；修正后 `reviewed` 回退为 false（2026-12-17 第三轮）；同日第五轮人工复核通过，已签署 `reviewed: true`（Ian，2026-12-17）；2026-12-17 第六轮独立复核（F-19）发现结构与步骤不完整，已改图并再次回退为草稿。

**文献核对**：

| # | 文献 | DOI | PMID 状态 | 本图用它支撑 | 核对结果（复核人填） |
| --- | --- | --- | --- | --- | --- |
| 1 | Nandhini KP et al. (2023) ACS Omega | 10.1021/acsomega.3c01058 | 37151509 | TFA 裂解可伴随 Met(O) 与 S-烷基化（依裂解液/清除剂条件而异）；新裂解液 | 未核对（本轮未逐篇核验原文） |
| 2 | Huang H et al. (1999) J. Peptide Res. | 10.1034/j.1399-3011.1999.00059.x | 10424350 | K/R/B 裂解液粗肽 15%–55% Met(O)；Reagent H | 未核对（本轮未逐篇核验原文） |
| 3 | Yang Y (2016) Side Reactions in Peptide Synthesis (Elsevier) | 10.1016/b978-0-12-801009-9.00009-4 | 不适用（专著章节） | Met/Trp/Cys 氧化还原副反应系统综述 | 未核对（本轮未逐篇核验原文） |

**问题记录**：

| 编号 | 位置（图/文本/文献） | 问题描述 | 处理 | 状态 |
| --- | --- | --- | --- | --- |
| F-4 | YAML `description`/`diagram.note`；SVG 页脚 | `description` 称 TFA 酸解「必然」伴随 Met 氧化与 S-烷基化（绝对化）；Trp 氧化产物从略只在 SVG 页脚写，报告文本层不可见；S-烷基化在 pathway/图无对应 | 2026-12-17 已改为「TFA 裂解可促进……可通过清除剂或无氧化性裂解液配方抑制，并非必然」；`diagram.note` 写明 Trp 氧化产物与 S-烷基化从略；SVG 页脚同步；`reviewed` 回退为 false | 已人工复核（Ian，2026-12-17）通过 |
| F-19 | SVG Met 三个结构、反应箭头、[O] 标注与 Cys S–H 键；YAML `diagram.note` | S 标签不在键交点、R 标签贴近交点、左端为无标签悬空键；thioether → 亚砜缺反应箭头、第二次氧化未标 [O]；Cys 的 H 为游离文字、无 S–H 键线；pathway 写「硫自由基」但 note 未注明从略 | 2026-12-17 第六轮：重画三个结构并补两步反应箭头与两次 `[O]（2e⁻）`、补 S–H 键线、`diagram.note` 与底注补「硫自由基中间体从略」；`reviewed` 回退为 false | 待人工复核 |
| F-13 | YAML `oxidation` references 第 1 条注释 | 注释仍写「TFA 酸解必然伴随 Met(O) 与 S-烷基化」，与 `description`「可促进……并非必然」矛盾 | 2026-12-17 第四轮复审改为「TFA 裂解可伴随 Met(O) 与 S-烷基化（依裂解液/清除剂条件而异）；新裂解液对含 Cys 与 Trp 的敏感序列同样适用」；`reviewed` 保持 false | 已人工复核（Ian，2026-12-17）通过 |

**签署**：

| 复核人 | 日期 | 结论（通过/修改后通过/退回） | 主要修改意见 |
| --- | --- | --- | --- |
| Ian | 2026-12-13 | 通过 | 预审疑点保留跟踪；后续改图/改文须重置 reviewed 并升版本（历史记录，2026-12-17 因 F-4 修正已回退） |
| Ian | 2026-12-17 | 通过 | 第五轮人工复核：图、pathway、抑制策略与专项检查项逐条确认无误（含第四轮复审新表述与 SVG 底注）；签署 `reviewed: true` / `reviewed_by: Ian` / `reviewed_on: 2026-12-17`；文献核对表按本轮指定仍标「未核对」（历史记录；2026-12-17 因第六轮 F-19 改图已回退为草稿，待重新复核） |
| — | —（待人工复核） | — | 第六轮 F-19 修正后尚未复核；重新复核通过前不得把 `reviewed` 置 true |

---

### 3.6 arg_sulfonyl_transfer — Arg 磺酰基转移

| 项 | 值 |
| --- | --- |
| key | `arg_sulfonyl_transfer` |
| SVG | [arg_sulfonyl_transfer.svg](./arg_sulfonyl_transfer.svg) |
| caption | Arg 磺酰基（Pmc/Pbf）向 Trp 吲哚氮转移 |
| 触发基序 | Arg(Pbf)、Arg(Pmc) |
| 关联风险 | RSK-ARG-01（低） |
| 关联维度 | `side_reactions`、`cleavage_purification` |
| reviewed | false（第六轮改图回退；复核人/日期清空，待人工重新复核） |

![Arg 磺酰基（Pmc/Pbf）向 Trp 吲哚氮转移](./arg_sulfonyl_transfer.svg)

**图内已绘**（2026-12-17 第六轮 F-21 修正后）：左侧 Arg(Pbf/Pmc) 胍基片段 `肽链—NH–C(=NH)–NH–SO₂–Pbf/Pmc`（第六轮已为胍基中心 C 补一根 C=N 双键、使碳价键完整，并把 C 标签移近顶点）；右侧 Trp 吲哚环（含吡咯 N–H）；箭头① 吲哚 N → SO₂；箭头② S–N(Arg) 断裂；灰虚线「分子间转移（TFA 脱保护条件）」；产物说明「保护基从 Arg 清除并转移到 Trp（Trp 吲哚氮磺酰化），Arg 胍基复原」；后果「保护基被清除但转移到 Trp，Trp 生成磺酰化副产物，清除困难」；证据行「Pmc→Trp 为直接文献证据（Stierandova 1994）；Pbf 为同类保护基外推」（2026-12-17 修订）。

**pathway 原文**：

> Arg 侧链磺酰基保护基 → 在酸/碱处理条件下发生分子内或分子间转移 → 磺酰化副产物（Trp 修饰或 Arg 磺酰化）。

**专项检查**（第六轮改图后取消勾选，待人工重新复核）：

- [ ] **S1 物种与价态**：Arg(Pbf) 胍基 N–SO₂–Pbf；Trp 吲哚 N–H；产物 Trp(N–SO₂Pbf) + Arg 胍基复原。第六轮 F-21 已为胍基中心 C 补一根 C=N 双键（碳价键由 3 补足为 4）；需人工重新核对 S 四配位、两个 S=O、N–S 断裂/形成与胍基价态。
- [ ] **S2 证据匹配（关键）**：标题/图注/caption 已改为「Arg 磺酰基（Pmc/Pbf）向 Trp 吲哚氮转移」；图内新增证据行「Pmc→Trp 为直接文献证据（Stierandova 1994）；Pbf 为同类保护基外推」；YAML `diagram.note` 同步明示。
- [ ] **S3 转移位点**：Trp 吲哚 N（N1）还是 C3？核对 Stierandova 原文与图中「吲哚 N 进攻 SO₂」的标注是否一致。（2026-12-17 第五轮人工复核确认图中标注为吲哚 N；Stierandova 原文逐篇核验按本轮指定仍标「未核对」。）
- [ ] **S4 后果文字**：已删除「Pbf 未按预期从 Arg 脱除」的自相矛盾表述；改为「保护基被清除但转移到 Trp，Trp 生成磺酰化副产物，清除困难」；产物说明改为「保护基从 Arg 清除并转移到 Trp（Trp 吲哚氮磺酰化），Arg 胍基复原」。
- [ ] **S5 分子内 vs 分子间**：已在 YAML `diagram.note` 声明「本图只画分子间转移路径，分子内转移路径从略」（报告文本层可见）。
- [ ] **S6 条件**：TFA 脱保护/碱处理；与 suppression 一致。
- [ ] **S7 triggers 一致性**：caption 已含 Pmc/Pbf，与 triggers（Arg(Pbf)/Arg(Pmc)）一致。

**预审疑点（清单整理时发现，未改图，需复核人确认）**：

- S2：Pbf 的标题与 Pmc 的证据不匹配；YAML `suppression` 已承认「文献证据集中于 Pmc 向 Trp 的转移」，但图/标题未体现。
- S4：「未按预期从 Arg 脱除」与「产物：Arg 胍基复原」自相矛盾，属于文字错误。
- 2026-12-17 处置：第三轮审查（F-3）确认 S2、S4 成立，已修改标题/图内说明并补证据行与 `diagram.note`；修正后 `reviewed` 回退为 false（2026-12-17 第三轮）；同日第五轮人工复核通过，已签署 `reviewed: true`（Ian，2026-12-17）；2026-12-17 第六轮独立复核（F-21）发现胍基碳价键不完整，已改图并再次回退为草稿。

**文献核对**：

| # | 文献 | DOI | PMID 状态 | 本图用它支撑 | 核对结果（复核人填） |
| --- | --- | --- | --- | --- | --- |
| 1 | Stierandova A et al. (1994) Int. J. Peptide Protein Res. | 10.1111/j.1399-3011.1994.tb00373.x | 8138350 | Pmc 保护基在 TFA 脱保护时向 Trp 转移的直接证据 | 未核对（据原清单，待人工复核） |
| 2 | Beck-Sickinger AG et al. (1991) Int. J. Peptide Protein Res. | 10.1111/j.1399-3011.1991.tb01405.x | 1938103 | Arg 残基被磺酰化修饰的原始报道 | 未核对（本轮未逐篇核验原文） |
| 3 | Carpino LA et al. (1993) Tetrahedron Lett. | 10.1016/s0040-4039(00)61487-9 | 未核实（该刊该卷未被 PubMed 收录） | Pbf 保护基的原始引入文献 | 未核对（据原清单，待人工复核） |

**问题记录**：

| 编号 | 位置（图/文本/文献） | 问题描述 | 处理 | 状态 |
| --- | --- | --- | --- | --- |
| F-21 | SVG 左侧胍基片段 | 胍基中心 C 只连三根 C–N 单键、缺 C=N 双键（碳价键不完整）；C 标签偏离顶点 | 2026-12-17 第六轮：补一根 C=N 双键（顶部 N 标签保持 `NH`），C 标签移近顶点；`reviewed` 回退为 false | 待人工复核 |
| F-3 | SVG 标题/图注/产物说明/后果说明；YAML `caption`/`diagram.note` | 证据物种与图文矛盾：图/标题用 Pbf，而直接文献证据是 Pmc→Trp（Stierandova 1994）；图内「Pbf 未按预期从 Arg 脱除」与「Arg 胍基复原」自相矛盾 | 2026-12-17 标题/caption 改为「Arg 磺酰基（Pmc/Pbf）向 Trp 吲哚氮转移」；补证据行（Pmc 直接证据、Pbf 外推）；后果改为「保护基被清除但转移到 Trp」；`diagram.note` 声明分子内路径从略；`reviewed` 回退为 false | 已人工复核（Ian，2026-12-17）通过 |

**签署**：

| 复核人 | 日期 | 结论（通过/修改后通过/退回） | 主要修改意见 |
| --- | --- | --- | --- |
| Ian | 2026-12-13 | 通过 | 预审疑点保留跟踪；后续改图/改文须重置 reviewed 并升版本（历史记录，2026-12-17 因 F-3 修正已回退） |
| Ian | 2026-12-17 | 通过 | 第五轮人工复核：图、pathway、抑制策略与专项检查项逐条确认无误（含第四轮复审新表述与 SVG 底注）；签署 `reviewed: true` / `reviewed_by: Ian` / `reviewed_on: 2026-12-17`；文献核对表按本轮指定仍标「未核对」（历史记录；2026-12-17 因第六轮 F-21 改图已回退为草稿，待重新复核） |
| — | —（待人工复核） | — | 第六轮 F-21 修正后尚未复核；重新复核通过前不得把 `reviewed` 置 true |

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
| reviewed | false（第六轮改图回退；复核人/日期清空，待人工重新复核） |

![N→O / O→N 酰基迁移（Ser/Thr 侧链羟基）](./acyl_migration.svg)

**图内已绘**（2026-12-17 第六轮 F-20 修正后）：左侧 N-酰基天然肽键 `R–C(=O)–NH–Cα(CH₂OH)–C(=O)NH–R′（肽链）`；箭头 N→O（O 孤对 → 羰基 C；C–N σ → N）；平衡符号；右侧 O-酰基异肽 `NH₂–Cα(CH₂–O–C(=O)–R)–C(=O)NH–R′（肽链）`（脱酰后 N 由 `NH` 改为 `NH₂`）；箭头 O→N（N 孤对 → 羰基 C；C–O σ → O）；条件标注「N→O（酸/加热，慢）」「O→N（中性水相，快）」。YAML `diagram.note` 注明「图中 R′（肽链）为简写，含 α-羰基，完整写作 –C(=O)–NH–R′」。

**pathway 原文**：

> 侧链羟基被活化酰基进攻 → O-酰化产物（O-酰基异肽）；或 Ser/Thr 自身主链酰胺氮上的酰基（N→O，非前一位残基的酰胺 N）在酸条件下迁移至侧链氧 → N→O 迁移产物。

**description 关键句（2026-12-17 修正）**：反向的 N→O 迁移指 Ser/Thr 自身主链酰胺氮上的酰基（非前一位残基的酰胺 N）迁移至侧链氧。

**专项检查**（第六轮改图后取消勾选，待人工重新复核）：

- [ ] **M1 双向与条件**：O→N 中性水相快；N→O 酸/加热慢；核对 ⇌ 与条件文字是否与 Sohma 2013 一致。
- [ ] **M2 结构**：左 N-酰基天然肽键；右 O-酰基异肽；第六轮 F-20 已把右侧脱酰后的 N 由 `NH` 改为 `NH₂`（N 价键补足），两侧 R′（肽链）标签改为 `C(=O)NH–R′` 并在 `diagram.note` 注明含 α-羰基；需人工重新核对 R/R′ 位置与 Ser/Thr 侧链 `CH₂–O` 连接。
- [ ] **M3 电子流**：N→O（O 孤对→羰基 C；C–N σ→N）；O→N（N 孤对→羰基 C；C–O σ→O）；核对箭头方向与电荷。
- [ ] **M4 立体化学**：Cα 构型保持；图中未画楔线，文字是否说明「酰基迁移不改变 Cα 构型」。
- [ ] **M5 表述准确性**：pathway 已改为「Ser/Thr 自身主链酰胺氮上的酰基（N→O，非前一位残基的酰胺 N）在酸条件下迁移至侧链氧」；`description` 同步。
- [ ] **M6 应用 vs 风险**：O-酰基异肽可用于增溶/定向合成（Sohma），图注是应用说明，不是风险结论；确认不误导。
- [ ] **M7 风险等级**：RSK-SID-07 为低；常规 Fmoc-SPPS 中羟基由 tBu 保护，实际风险取决于保护策略与操作条件；与 description 一致。
- [ ] **M8 文献**：Sohma 2013、Panda 2014、Fischer 1991；确认「中性水相 O→N 快」与「酸/加热 N→O」均有原文支撑。（2026-12-17 第五轮人工复核确认图文表述；原文逐篇核验仍标「未核对」。）

**预审疑点（清单整理时发现，未改图，需复核人确认）**：

- M5：「主链酰胺氮」的措辞可能被理解为前一位残基的酰胺 N；请核对原文并改写为「Ser/Thr 自身主链酰胺 N 上的酰基」或更明确的表述。
- 2026-12-17 处置：第三轮审查（F-6）确认 M5 成立，已改写 pathway 与 description 措辞（图本身未改）；修正后 `reviewed` 回退为 false（2026-12-17 第三轮）；同日第五轮人工复核通过，已签署 `reviewed: true`（Ian，2026-12-17）；2026-12-17 第六轮独立复核（F-20）发现右侧氨基价键不完整，已改图并再次回退为草稿。

**文献核对**：

| # | 文献 | DOI | PMID 状态 | 本图用它支撑 | 核对结果（复核人填） |
| --- | --- | --- | --- | --- | --- |
| 1 | Sohma Y et al. (2013) The Chemical Record | 10.1002/tcr.201200023 | 23512813 | O-酰基异肽在 Ser/Thr 羟基形成；中性水相 O→N 快速回归 | 未核对（本轮未逐篇核验原文） |
| 2 | Panda SS et al. (2014) Acc. Chem. Res. | 10.1021/ar400242q | 24617996 | S-/O-/N-酰基异肽的酰基迁移化学综述 | 未核对（本轮未逐篇核验原文） |
| 3 | Fischer PM et al. (1991) Int. J. Peptide Protein Res. | 10.1111/j.1399-3011.1991.tb01531.x | 1802865 | Thr 侧链羟基未保护时的 O-酰化副反应 | 未核对（本轮未逐篇核验原文） |

**问题记录**：

| 编号 | 位置（图/文本/文献） | 问题描述 | 处理 | 状态 |
| --- | --- | --- | --- | --- |
| F-20 | SVG 右侧 O-酰基异肽 N 标签；两侧 R′（肽链）标签 | N→O 酰基转移后酰胺 N 失去酰基成为伯胺，应为 NH₂，图中标 `NH`（N 只有 2 个键、价键不完整）；两侧 Cα 直接连 `R′（肽链）`、省略 α-羰基，与 pyroglutamate 修正前表述不一致 | 2026-12-17 第六轮：右侧 `NH` → `NH₂`；两侧 R′ 标签改为 `C(=O)NH–R′（肽链）` 并在 `diagram.note` 注明含 α-羰基；`reviewed` 回退为 false | 待人工复核 |
| F-6 | YAML `pathway`/`description` | 「主链酰胺氮上的酰基」措辞易被读成前一位残基的酰胺 N；图本身画的是 Ser/Thr 自身主链 N-酰基 → 侧链 O | 2026-12-17 已改为「Ser/Thr 自身主链酰胺氮上的酰基（N→O，非前一位残基的酰胺 N）」；`description` 同步；`reviewed` 回退为 false | 已人工复核（Ian，2026-12-17）通过 |

**签署**：

| 复核人 | 日期 | 结论（通过/修改后通过/退回） | 主要修改意见 |
| --- | --- | --- | --- |
| Ian | 2026-12-13 | 通过 | 预审疑点保留跟踪；后续改图/改文须重置 reviewed 并升版本（历史记录，2026-12-17 因 F-6 修正已回退） |
| Ian | 2026-12-17 | 通过 | 第五轮人工复核：图、pathway、抑制策略与专项检查项逐条确认无误（含第四轮复审新表述与 SVG 底注）；签署 `reviewed: true` / `reviewed_by: Ian` / `reviewed_on: 2026-12-17`；文献核对表按本轮指定仍标「未核对」（历史记录；2026-12-17 因第六轮 F-20 改图已回退为草稿，待重新复核） |
| — | —（待人工复核） | — | 第六轮 F-20 修正后尚未复核；重新复核通过前不得把 `reviewed` 置 true |

---

## 4. 文献核对汇总（23 条）

> 说明：YAML 的 `references_verified: true` 表示标题/作者/年份/期刊/DOI 已于 2026-12-10 经 Crossref 核对；不等同于「文献内容已逐句核对」。复核人应至少抽查关键条目，确认文献结论确实支撑图中对应步骤。

| # | 机理 | 文献（第一作者/年份/期刊） | DOI | PMID 状态 | 核对结论（支撑哪句话/是否一致） |
| --- | --- | --- | --- | --- | --- |
| 1 | aspartimide | Kong MJW 2025, ChemBioChem | 10.1002/cbic.202500490 | 40857621 | 已核对（第三轮审查 §6，2026-12-17）：支撑「Asp 后一位主链酰胺氮去质子化后进攻 β-羧基羰基」；待人工复核 |
| 2 | aspartimide | Michels T 2012, Org. Lett. | 10.1021/ol3007925 | 23025410 | 已核对（第三轮审查 §6，2026-12-17）：支撑「amidate 进攻 OtBu 保护侧链羧基羰基」；抑制数据未逐项核验；待人工复核 |
| 3 | aspartimide | Packman LC 1995, Tetrahedron Lett. | 10.1016/0040-4039(95)01522-1 | 未核实（该刊该卷未被 PubMed 收录） | 未核对（本轮未逐篇核验原文） |
| 4 | aspartimide | Lauer JL 1995, Lett. Pept. Sci. | 10.1007/bf00117955 | 未核实（同上） | 未核对（本轮未逐篇核验原文） |
| 5 | diketopiperazine | Yang Y 2022, ACS Omega | 10.1021/acsomega.2c00214 | 35449974 | 未核对（本轮未逐篇核验原文） |
| 6 | diketopiperazine | Wang J 2022, ACS Omega | 10.1021/acsomega.2c05915 | 36570276 | 未核对（本轮未逐篇核验原文） |
| 7 | diketopiperazine | Pedroso E 1986, Tetrahedron Lett. | 10.1016/s0040-4039(00)84089-7 | 未核实 | 未核对（本轮未逐篇核验原文） |
| 8 | pyroglutamate | DiMarchi RD 1982, Int. J. Peptide Protein Res. | 10.1111/j.1399-3011.1982.tb03027.x | 7118385 | 未核对（据原清单，待人工复核） |
| 9 | pyroglutamate | Orlowska A 1987, Int. J. Peptide Protein Res. | 10.1111/j.1399-3011.1987.tb03322.x | 未核实 | 未核对（本轮未逐篇核验原文） |
| 10 | pyroglutamate | D'Hondt M 2014, J. Pharm. Biomed. Anal. | 10.1016/j.jpba.2014.06.012 | 25044089 | 未核对（本轮未逐篇核验原文） |
| 11 | racemization | Kaiser T 1996, Tetrahedron Lett. | 10.1016/0040-4039(95)02406-9 | 未核实 | 未核对（本轮未逐篇核验原文） |
| 12 | racemization | Yang Y 2022, Org. Process Res. Dev. | 10.1021/acs.oprd.2c00144 | 未核实（未检索到） | 未核对（本轮未逐篇核验原文） |
| 13 | racemization | Ye YH 2005, Biopolymers | 10.1002/bip.20201 | 15627282 | 未核对（本轮未逐篇核验原文） |
| 14 | racemization | Palasek SA 2007, J. Peptide Sci. | 10.1002/psc.804 | 17121420 | 未核对（本轮未逐篇核验原文） |
| 15 | oxidation | Nandhini KP 2023, ACS Omega | 10.1021/acsomega.3c01058 | 37151509 | 未核对（本轮未逐篇核验原文） |
| 16 | oxidation | Huang H 1999, J. Peptide Res. | 10.1034/j.1399-3011.1999.00059.x | 10424350 | 未核对（本轮未逐篇核验原文） |
| 17 | oxidation | Yang Y 2016, Elsevier 专著章节 | 10.1016/b978-0-12-801009-9.00009-4 | 不适用（专著章节） | 未核对（本轮未逐篇核验原文） |
| 18 | arg_sulfonyl_transfer | Stierandova A 1994, Int. J. Peptide Protein Res. | 10.1111/j.1399-3011.1994.tb00373.x | 8138350 | 未核对（据原清单，待人工复核） |
| 19 | arg_sulfonyl_transfer | Beck-Sickinger AG 1991, Int. J. Peptide Protein Res. | 10.1111/j.1399-3011.1991.tb01405.x | 1938103 | 未核对（本轮未逐篇核验原文） |
| 20 | arg_sulfonyl_transfer | Carpino LA 1993, Tetrahedron Lett. | 10.1016/s0040-4039(00)61487-9 | 未核实 | 未核对（据原清单，待人工复核） |
| 21 | acyl_migration | Sohma Y 2013, The Chemical Record | 10.1002/tcr.201200023 | 23512813 | 未核对（本轮未逐篇核验原文） |
| 22 | acyl_migration | Panda SS 2014, Acc. Chem. Res. | 10.1021/ar400242q | 24617996 | 未核对（本轮未逐篇核验原文） |
| 23 | acyl_migration | Fischer PM 1991, Int. J. Peptide Protein Res. | 10.1111/j.1399-3011.1991.tb01531.x | 1802865 | 未核对（本轮未逐篇核验原文） |

> 上表「已核对」2 条（#1、#2：Kong 2025、Michels 2012，第三轮审查 §6 已核出版商摘要），仅覆盖与该次修正直接相关的结论句；其余 21 条标「未核对」，留待人工逐篇核验原文。2026-12-17 第四轮复审（F-14）：#8 DiMarchi 1982、#18 Stierandova 1994、#20 Carpino 1993 原标「已核对」更正为「未核对（据原清单，待人工复核）」（第三轮 §6 未核对这些原文）；P3 句中「（已核对）」已删除。2026-12-17 第五轮人工复核：图文与清单项已人工确认，但按本轮指定，文献核对结论保持不变（21 条「未核对」），原文逐篇核验留待后续。2026-12-17 第六轮修复仅改图形与 `diagram.note`，未改动任何文献核对结论（仍为 2 条「已核对」、21 条「未核对」）。

**PMID 未核实清单（7 条，复核时不得当作已确认 PMID 使用）**：Packman 1995、Lauer 1995、Pedroso 1986、Orlowska 1987、Kaiser 1996、Yang 2022（OPRD）、Carpino 1993；另 Yang 2016 为专著章节，PMID 不适用；其余 15 条 PMID 已核实。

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
| 3 | pyroglutamate | false | —（待人工复核） | F-17 与 F-23 改图后回退，待人工重新复核 |
| 4 | racemization | false | —（待人工复核） | F-18 整图重画后回退，待人工重新复核 |
| 5 | oxidation | false | —（待人工复核） | F-19 改图后回退，待人工重新复核 |
| 6 | arg_sulfonyl_transfer | false | —（待人工复核） | F-21 改图后回退，待人工重新复核 |
| 7 | acyl_migration | false | —（待人工复核） | F-20 改图后回退，待人工重新复核 |

注（第六轮，2026-12-17）：本轮仅由 Qoder（AI 实施）按《六张机理图独立复核-2026-12-17.md》的 F-17~F-21 改图/重画并回退签署标记，未代签、未写新的复核人或日期；`mechanisms` 版本按 0.5 升至 `2026-12-17.3`；F-22（aspartimide 排版微调）为可选项，本轮未改，故 aspartimide 签署保持不变。

注（第七轮，2026-12-18）：本轮仅由 Qoder（AI 实施）按《第七轮复审-2026-12-18.md》的 F-23 改 pyroglutamate 图（左侧侧链补第二个 CH₂，并调整箭头①与 CH₂/O/NH₂ 标签位置），未代签、未写新的复核人或日期；`mechanisms` 版本按 0.5 升至 `2026-12-17.4`；pyroglutamate 仍为 `reviewed: false`（复核人/日期为空），其余 6 张的签署状态与图文均未改动；上表 2 张已复核 / 5 张草稿的分布不变。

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
- [ ] F-22（aspartimide 排版微调）与 F-24（pyroglutamate 箭头②③ 同图并列，可拆为两步）为可选项，本轮未改。
- [ ] 23 条文献核对中 21 条「未核对」仍留待人工逐篇核验原文；保护基/金属元数据（26 + 13 = 39 条）文献核实与签署（F-8）。
- [ ] YAML + SVG + 测试 + README + 本清单同一 commit 提交（未获授权前不提交、不 push）。

---

> 边界声明：本清单不替代领域专家对文献原文的阅读，也不自动修改 SVG 或 YAML。所有「预审疑点」均为静态审阅发现，必须由复核人对照原始文献确认后才能在仓库中落地修改。2026-12-17 的图文修正由 Qoder（AI 实施）按第三轮审查结论执行，未代签；被修改的 6 张图仍为草稿，须经人工复核后按 0.4 恢复 `reviewed: true`。2026-12-17 第四轮复审 F-10~F-14 的修正同样由 Qoder（AI 实施）执行，未代签；6 张草稿与 `diketopiperazine` 签署状态均未改动。2026-12-17 第五轮人工复核的签署信息（复核人 Ian、日期 2026-12-17、6 张逐张结论「通过」、专项项与通用项已核、文献核对表保持「未核对」）由复核人本人提供，Qoder 仅据此落地 YAML / SVG / 测试 / README / 本清单，未代签、未改动图文与规则内容、未升 `mechanisms` 版本。2026-12-17 第六轮修复（F-17~F-21）由 Qoder（AI 实施）按独立复核结论执行，仅改图形、`diagram.note` 与签署标记（回退为 false），未代签、未写新的复核人或日期、未改动文献与规则内容；`mechanisms` 版本按 0.5 升至 `2026-12-17.3`。2026-12-18 第七轮修复（F-23）由 Qoder（AI 实施）按《第七轮复审-2026-12-18.md》执行，仅改 pyroglutamate 图形与版本号，未代签、未写新的复核人或日期、未改动文献与规则内容；`mechanisms` 版本按 0.5 升至 `2026-12-17.4`。
