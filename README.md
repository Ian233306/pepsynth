# pepsynth · 多肽合成方案分析工具

输入一个多肽（序列 + 修饰），输出**合成策略候选**、**特征副反应机理**与**工业生产角度的困难点清单**。

> 定位：**证据工作台**，不是自动合成顾问。
> 工具生成候选、计算可计算项、暴露数据缺口；机理判断与工业判断由人做。
> 每条结论都带来源标识；安全与放行字段不填推测值。

## 获取与许可

- GitHub 仓库：<https://github.com/Ian233306/pepsynth>
- Windows 桌面发行包：[Releases](https://github.com/Ian233306/pepsynth/releases)（`pepsynth-<版本>-windows.zip`，解压双击 `pepsynth.exe`，需系统已有 WebView2 Runtime）
- 许可：[MIT](LICENSE)

```bash
git clone https://github.com/Ian233306/pepsynth.git
cd pepsynth
pip install -e .          # 基础 CLI（更多可选依赖见下节）
```

## 安装

> 需要 Python ≥3.12（依赖 `peptacular>=5.0`，其 5.x 要求 Python ≥3.12）。

```bash
pip install -e .          # 依赖：peptacular>=5.0、PyYAML>=6.0
pip install -e ".[dev]"   # 另装 pytest
pip install -e ".[draw]"  # 另装 RDKit：交互结构绘图（Ketcher）、整肽二维结构式（depict）与 block 命令都需要它（或 .[blocks]）
pip install -e ".[desktop]"  # 另装 pywebview + RDKit：桌面窗口（python -m pepsynth desktop，含 /draw/ 换算），见「桌面版（Windows）」章节
```

## 快速开始

```bash
python -m pepsynth analyze "DEVD"
python -m pepsynth analyze "[Acetyl]-X[Aib]DGMCWKRHD-[Amidated]" --name aib-demo
python -m pepsynth analyze "MKTAYIAKQRQISFVKSHFSRQLEERLGLIEVQAPILSRVGDGTQ" --target-mass-mg 200 --resin-loading 0.5 --excess 3
python -m pepsynth analyze "X[Aib]DGF" --cyclization head-to-tail   # none / head-to-tail / sidechain / disulfide
python -m pepsynth analyze "[Biotin]-DEVD-[Amidated]" --label biotin
python -m pepsynth parse "DEVD"          # 只看序列档案（JSON）
python -m pepsynth rules                 # 规则库版本与条目数
python -m pepsynth manual-init           # 在 out/ 下生成人工填写模板
python -m pepsynth annotate --target mechanism --key aspartimide \
    --field 补充抑制策略 --value "待验证：降低哌啶浓度" --author Ian
python -m pepsynth annotate --target protecting_group --key Mtt --field verified \
    --value "1% TFA/DCM 可选择性脱除，与 Fmoc/tBu 正交" --author Ian --note "DOI 10.xxxx/xxxxx"  # 保护基/金属元数据核实签署
python -m pepsynth annotate --target chelation_metal --key Ga --field verified \
    --value "50% TFA 可脱金属" --author Ian --note "CSD xxxxxx"
python -m pepsynth block Aib             # 非天然氨基酸砌块规划（SMILES 或别名）
python -m pepsynth depict "[Acetyl]-DEVD-[Amidated]" --svg out/devd.svg --png out/devd.png  # 整肽二维结构式
python -m pepsynth draw                  # 启动本地 Ketcher 绘图页（http://127.0.0.1:8765）
python -m pepsynth draw --convert "CC(C)(N)C(=O)O" --kind residue    # 结构 → ProForma 片段
python -m pepsynth draw --check "GS[Formula:HO3P]G"                  # 校验含 Formula 的序列
python -m pepsynth analyze "DEVD" --predictions preds.json   # 合入外部模型输出
python -m pepsynth analyze "ACDEFGHIK" --peptiverse          # 直接运行本地 PeptiVerse（需配置环境变量）
```

每次分析写一个新版本，不覆盖历史：

```
out/
  index.json                     # 每个 slug 的全部版本与最新版本
  manual.yaml                    # 人工填写层（实测数据、文献先例、内部工艺参数）
  reports/<slug>/v1.md / v1.json
  reports/<slug>/v2.md / v2.json # supersedes 指向 v1
  reports/<slug>/assets/v1/      # 第 1 版机理示意图、structure.svg（及可选 structure_3d.sdf）
  reports/<slug>/assets/v2/      # 第 2 版资产另存，不覆盖 v1（按报告版本隔离，快照自包含）
```

Markdown 带 YAML frontmatter（序列、修饰、日期、规则库版本、策略数、待验证项数），可直接放进 Obsidian 库检索。

## 输入格式

采用 **ProForma 2.1**。

| 写法 | 含义 |
| --- | --- |
| `DEVD` | 天然残基，单字母大写 |
| `[Acetyl]-DEVD-[Amidated]` | N 端 / C 端修饰 |
| `M[Oxidation]G` | 残基侧链修饰 |
| `X[Aib]G`、`X[D-Ala]K` | 非天然残基，用内置别名表 |
| `X[Formula:C4H7NO]`、`S[Formula:HO3P]` | 非天然残基 / 修饰残基：用结构换算出的元素组成（`draw` 命令生成） |

**不接受的写法**（会报错并给位置与建议，不静默丢弃）：

- `Ac-DEVD-NH2` 这类简写——ProForma 只在末端修饰处用 `-`
- 歧义残基 `B` / `Z` / `J`
- 未给结构的 `X`（不按天然残基猜测）
- 不在受控词表里的修饰名（`Glutaryl`、`Nicotinyl` 等 UNIMOD 没有），请改用结构换算得到的 `[Formula:...]`（`python -m pepsynth draw` 或 `draw --convert`）。荧光素/生物素等标记不在序列修饰里写（如 `K[5-FAM]` 会被拒绝为未收录修饰），请用整肽渲染的 `--label NAME@SITE` 显式选项（内置 `Biotin`、`5-FAM`、`6-FAM`、`FITC`、`Cy5`、`DOTA`、`NOTA`、`Cy3`、`Cy7`、`Azide`、`Alkyne`、`Maleimide`、`DBCO`、`AMCA`、`Mca`、`Abz`、`5-TAMRA`、`6-TAMRA`、`EDTA`、`NTA`、`TETA`，以及须写明离散聚合度的 `PEGn` / `mPEGn`（n=1–24）与支化 `2armPEGn` / `3armPEGn`（每条臂 n=1–24））
- `[+质量]`、`[+15.9949]` 这类质量差写法（ProForma 解析器 peptacular 无法由质量差反推元素组成，会报 `Cannot calculate composition with delta mass changes`）；请改用 `[Formula:...]`

内置别名表（`pepsynth/residues.py`）覆盖 Aib、Abu、Nva、Nle、Tle、Sar、β-Ala、Orn、Dab、Dap、Cha、Nal、Bpa、Pip、Tic、Hyp、5-Ava、Ahx、S5、R8（订书肽烯基残基）、3-I-Tyr（二芳基醚前体），以及全部手性天然残基的 `D-{单字母}` / `D-{三字母}` 写法。每条都带残基式、期望质量、类别与 SPPS 注意事项，测试会逐条校验「式算出的质量 = 独立给出的期望质量」。

## 非天然残基与环化：算什么、不算什么

工具对「侧链未知」的处理分两级，报告里都会写明：

| 情形 | 净电荷 / 标度 | 报告里怎么写 |
| --- | --- | --- |
| D-构型（`X[D-Arg]` 等） | **代入**对应 L-构型残基 | 备注：`位置 2 的 D-Arg 为 D-构型，侧链与 R 完全相同，电荷与标度按 R 计算` |
| 其余非天然残基（Aib、Sar、Orn、Cha…） | **排除**，不猜 | 进「净电荷未计入项」与「未知—待验证」，并注明指标按几个残基计算 |
| `X[Formula:...]` / `{AA}[Formula:...]` | **排除**，不猜 | 同上 |

D-构型可以代入的理由：侧链与 L-构型完全相同，Kyte-Doolittle、Chou-Fasman 等侧链标度与侧链 pKa 对 D/L 不敏感。甘氨酸无手性中心，`D-G` / `D-Gly` 写法直接报错。

环化上下文（`--cyclization`）**不改变**任何计算值，只加一条披露备注：

- `head-to-tail`：分子量与净电荷按线性前体计算；成环脱去一分子水，分子量减少 18.0106 Da，N/C 端不再带电。
- `sidechain`：涉及哪些残基由用户提供，工具不推断，成环后的质量与电荷变化需人工确认。
- `disulfide`：分子量按还原态（游离巯基）计算；每形成一个二硫键减少 2.0157 Da，工具不推断二硫键数量与配对方式。
- `staple` / `diaryl-ether`：仅作结构式上下文；成环质量变化（订书肽 RCM 关环 −C2H4、二芳基醚偶联 −HI）只在二维结构式按显式 `--staple` / `--diaryl-ether` 配对绘制时计入，不改变档案/风险等计算值。
- `triazole` / `thioether`：仅作结构式上下文；叠氮-炔烃点击环加成（CuAAC 型 1,4-二取代 1,2,3-三唑）与 Cys 巯基-马来酰亚胺 Michael 加成（硫醚）均原子守恒、无小分子脱去，只在二维结构式按显式 `--triazole` / `--thioether` 配对绘制时计入，不改变档案/风险等计算值。

以上上下文**不改变**档案/风险/策略/性质的计算值；整肽二维结构式（及可选三维 SDF）会在**显式给出位点/配对/保护形式**时把结构变化叠加进图形：`--cyclization head-to-tail` 直接成环，`--disulfide i-j`、`--lactam i-j` / `N-j` / `i-C`、`--staple i-j`（S5/R8 烃基订书肽）、`--diaryl-ether i-j`（3-I-Tyr + Tyr）、`--triazole SITE1-SITE2`（叠氮+炔烃→三唑）、`--thioether SITE1-SITE2`（Cys+马来酰亚胺→硫醚）、`--label NAME@SITE`（21 个静态标记 + `PEGn`/`mPEGn`）、`--protected <策略>`（4 基础 + 13 变体，可配 `--protect TARGET=GROUP` 覆盖）、`--metal ELEMENT[@TARGET]`（仅绑定已连接的 DOTA/NOTA/TETA/EDTA/NTA）、`--salt NAME:COUNT`（12 种酸加成盐，与 `--metal` 互斥）、`--conformer-3d` / `--conformer-ensemble N`，以及只读检查 `--protect-list`（列出保护基位点候选，不绘制、不落盘）（详见「整肽二维结构式渲染」）。


## 输出内容

1. **序列档案**：长度、分子量（单同位素/平均）、化学式、pH 依赖净电荷、GRAVY、疏水占比、β-折叠倾向、等电点、不稳定指数。含非天然残基时相关指标**显式排除并标注**，不填充。另附 **1.1 二维结构式（线性前体 / 结构变化 / 保护形式）**：SVG 图、模板来源、一致性校验、规范 SMILES，保护基/金属的证据元数据（已人工核实并签署的脱除条件/正交性写成「已核实结论」，未核实的列「待验证」）、残基单字母标注（与裸序列逐位对应）；使用 `--overlay` 时标注模板 overlay 与「用户自定义模板（未经内置核验）」及其来源；以及可选的三维构象元数据与 SDF 链接（见下文「整肽二维结构式渲染」）。
2. **序列风险清单**（28 条规则）：聚集热点、Asp-Gly/Asp-小侧链、Asn 琥珀酰亚胺化/脱酰胺、DKP、焦谷氨酸、Ser/Thr O-酰化与酰基迁移、Lys ε-酰化/支化、Tyr O-酰化/烷基化/O-磺化、氧化、消旋、位阻簇、Arg 磺酰基转移、非天然残基类别、环化/标记上下文。
3. **合成策略候选**（2–5 条）：Fmoc/Boc-SPPS、树脂与 linker、保护基策略、片段化与偶联计划；长度 ≥40 残基时强制包含片段缩合或 NCL 方案。候选之后附两节未经核验的参考建议（`rules/coupling_solvency.yaml`，全部条目 verified=false，进入人工签署前须按待验证项核对）：**缩合试剂建议**（按已触发风险场景推导——常规基准 DIC/Oxyma；消旋风险位点（His/Cys/D-构型）HATU/HOAt 或 DEPBT；位阻簇/α,α-二取代 HATU+双偶联；N-甲基/环状仲胺强活化+高当量；倒二 Pro DKP 场景给 2-CTC/Sieber linker 与温和脱保护体系）与**树脂溶胀与溶剂体系**（按候选策略的树脂材质匹配：聚苯乙烯基质 DMF/NMP/DCM 溶胀、PEG 基质 DMF/NMP 兼容含水溶剂；溶胀状态以所用树脂牌号实测为准）。
4. **工业困难点清单（11 维）**：序列可合成性、聚集与溶解性、保护基与正交性、偶联与消旋、特征副反应、树脂/linker/溶剂、片段化与连接、修饰与偶联、裂解与纯化、放大/成本/合规、分析与放行。每维给「风险等级 + 自动项 + 人工项 + 来源 + 待验证项」。
5. **特征机理**（10 类）：aspartimide、DKP、焦谷氨酸、消旋、氧化、Arg 磺酰基转移、N→O 酰基迁移、Asn 琥珀酰亚胺化/脱酰胺、Lys ε-氨基酰化/支化、Tyr 酚氧 O-酰化/裂解烷基化/O-磺化。2026-12-29 补齐剩余氨基酸：新增 Asn/Lys/Tyr 三类特征侧链副反应机理（各配关联风险与 Crossref 逐条核验文献，3 张新 SVG 于 2026-12-31 经 Ian 复核通过并签署（`reviewed: true` / `reviewed_by: Ian` / `reviewed_on: 2026-12-31`），机理库升 `mechanisms@2026-12-29.1`），并新增**全 20 残基特征机理覆盖表**（`residue_mechanism_coverage`，报告第 5 节与证据库页渲染）：Gly/Ala/Val/Leu/Ile/Phe 侧链惰性，显式标「无特征侧链副反应，仅一般偶联/消旋/疏水」，不编造特征机理；Tyr 磺化经核验（2026-12-29）：酚环 C-磺化需 SO3/H2SO4/ClSO3H，**非 TFA/TFMSA/MsOH/HF 裂解副反应，无专门原始文献**；裂解语境下相关的是酚 **O-磺化**（Tyr–O–SO3H 硫酸酯，+80 Da），源于 Arg 磺酰基保护基裂解释放 SO3 类亲电体，框架来源 Yang Yi 2016《Side Reactions in Peptide Synthesis》书章（DOI:10.1016/B978-0-12-801009-9.00003-3，Crossref 核验），原始磺化锚点 Beck-Sickinger 1991（Arg）/Stierandová 1994（Trp）均非 Tyr 专门；本条把磺化框定为 O-磺化，不主张酚环 C-磺化裂解机理。每条含文本机理、路径、抑制策略与**静态预置的电子流示意图**（`pepsynth/rules/diagrams/*.svg`）：示意图为人工预置资产，运行时不生成、不修改箭头；`reviewed` 门控：未复核图报告显式标注「草稿—待人工复核」，已复核图报告标注「已人工复核（复核人，日期）」；首批 7 张曾于 2026-12-13 人工复核；第三轮审查（2026-12-17）修正 6 条机理图文（aspartimide、pyroglutamate、arg_sulfonyl_transfer、oxidation、racemization、acyl_migration）后按规则回退为草稿（`reviewed: false`，待人工重新复核）；第四轮复审（2026-12-17）修正 aspartimide 开环产物（水 → α/β-Asp 肽；哌啶 → α/β-哌啶酰胺）、pyroglutamate 环化条件（Gln/Glu 分写，条件依赖待核实）与 oxidation 文献注释，机理库升至 `mechanisms@2026-12-17.2`。第五轮人工复核（2026-12-17）由 Ian 逐张复核这 6 张（含第四轮新表述与对应 SVG 底注），结论全部通过并签署 `reviewed: true` / `reviewed_by: Ian` / `reviewed_on: 2026-12-17`（仅改签署标记与页脚状态，未改图文，机理库版本不升）；未改动图文的 diketopiperazine 沿用 2026-12-13 签署。第六轮独立复核（2026-12-17）发现 pyroglutamate、racemization、oxidation、acyl_migration、arg_sulfonyl_transfer 五张图存在结构与电子流问题并已修正（肽链连接改画为酰胺并补产物 α-羰基酰胺、消旋底物/烯醇补 N 取代基与 OAr 并改正电子流与 H⁺ 进攻位点、氧化补反应箭头与两次 `[O]` 及 S–H 键并注明硫自由基从略、异肽脱酰后标 NH₂、胍基碳补 C=N 双键）；按 0.5 升机理库至 `mechanisms@2026-12-17.3`，这 5 张回退为草稿（`reviewed: false`，复核人/日期清空，待人工重新复核），aspartimide 与 diketopiperazine 的签署保持不变。第七轮复审（2026-12-18）发现 pyroglutamate 左侧 N 端 Gln 侧链只画了一个 CH₂（画成 Asn 侧链，与右侧产物五元环的两个环 CH₂ 不一致），已补第二个 CH₂（侧链改为 `CH₂–CH₂–C(=O)NH₂`）并调整箭头①与相关标签；按 0.5 升机理库至 `mechanisms@2026-12-17.4`，该图仍为草稿（`reviewed: false`，复核人/日期为空，待人工重新复核），其余 6 张的签署状态与图文均未改动。第八轮修复（2026-12-18）按 F-24 把 pyroglutamate 的加成与消除拆成三段（底物 ①② → 四面体中间体 ③④ → 产物），不再在同一结构上并列 ②③ 两条方向相反的箭头；按 0.5 升机理库至 `mechanisms@2026-12-17.5`，该图仍为草稿（`reviewed: false`，复核人/日期为空，待人工重新复核），其余 6 张的签署状态与图文均未改动。第九轮修复（2026-12-19）按文献内容代审（F-25~F-27）更正 arg_sulfonyl_transfer 的 Trp 修饰位点为吲哚 C2（2-位）磺酰化（Trp(2-Pmc) 型 2-磺酰基吲哚、N–H 保留，新增 Haug 2002 文献），并更正 acyl_migration 的 Fischer 1991 注释（改为 Thr 侧链未保护可行性研究，新增 Martinez 1979 与 Carpino 2005）；按 0.5 升机理库至 `mechanisms@2026-12-17.6`，这两条仍为草稿（`reviewed: false`，复核人/日期为空，待人工重新复核），其余 5 张的签署状态与图文均未改动。第十轮复审（2026-12-19）发现 arg_sulfonyl_transfer 的吲哚环苯环画成四元环（缺两个顶点），已补 2 个碳顶点扩为苯六元环（吲哚 = 吡咯五元环 + 苯六元环稠合），C2、N–H 与箭头①位置不变；按 0.5 升机理库至 `mechanisms@2026-12-17.7`，该图仍为草稿（`reviewed: false`，复核人/日期为空，待人工重新复核），其余 6 张的签署状态与图文均未改动。第十一轮复审（2026-12-20）发现 arg_sulfonyl_transfer 的吲哚稠合位置/标注错误（苯环共享边位于原标注 C2 的紧邻、N 未直连共享碳，骨架不是吲哚），已保持骨架与苯环共享边不变、仅改标注/箭头（N–H 标签移至 N1 顶点 (532,270)、C2 标注移至 (520,230)、箭头①起点改为 (520,230)），五元环为 N1–C2–C3–C3a–C7a 正确吲哚顺序；按 0.5 升机理库至 `mechanisms@2026-12-17.8`，该图仍为草稿（`reviewed: false`，复核人/日期为空，待人工重新复核），其余 6 张的签署状态与图文均未改动。2026-12-20 第十二轮人工复核（Ian）确认 arg_sulfonyl_transfer（覆盖 F-25/F-28/F-29 修正）与 acyl_migration（F-26/F-27 文献注释）通过并签署 reviewed: true / reviewed_by: Ian / reviewed_on: 2026-12-20（仅改签署标记与页脚状态，机理库版本仍 mechanisms@2026-12-17.8）；2026-12-20 三张草稿图人工复核签署（Ian）：pyroglutamate（覆盖 F-17/F-23/F-24 修正）、racemization（F-18/F-30 修正）、oxidation（F-19 修正）通过并签署 reviewed: true / reviewed_by: Ian / reviewed_on: 2026-12-20（仅改签署标记与页脚状态，机理库版本仍 mechanisms@2026-12-17.10）；当前 7 张图全部已复核（aspartimide、diketopiperazine、arg_sulfonyl_transfer、acyl_migration、pyroglutamate、racemization、oxidation）；改图后须重置标记并重新复核。第十三轮复审（2026-12-20）确认 pyroglutamate、oxidation 复核通过，racemization 发现 F-30（低，箭头①压过 R¹ 标签），已保持箭头①路径不变（B: 直指 α-H）、将 R¹ 标签下移至键端左下方 (146,252) 消除重叠；按 0.5 升机理库至 `mechanisms@2026-12-17.9`，三张草稿（pyroglutamate、racemization、oxidation）仍为草稿（`reviewed: false`，复核人/日期为空，待人工签署），其余 4 张的签署状态与图文均未改动。PMID 复核落地（2026-12-20，据《PMID复核记录-2026-12-20.md》）：7 条此前标「PMID 未核实」的文献（Packman 1995、Lauer 1995、Pedroso 1986、Orlowska 1987、Kaiser 1996、Yang 2022 OPRD、Carpino 1993）与 Carpino 2005 经 PubMed/Europe PMC 检索确认无记录，mechanisms.yaml 的 references/verification_note/头注释、review_checklist 文献表与本 README 的 PMID 标注统一更新为「无 PMID（PubMed/Europe PMC 检索无记录，2026-12-20 复核）」（不编造、不引用 PMID；仅文献检索状态标注更新，不改任何化学/图形内容与签署状态），按 0.5 升机理库至 `mechanisms@2026-12-17.10`。存储时示意图与结构式按报告版本复制到 `assets/v{N}/`（新版本不覆盖旧版本资产），保证快照自包含。未收录的机理显式标「未收录」并进入人工标注队列。机理与规则/维度双向关联（`related_risks` / `related_dimensions`），加载时校验引用闭合；每条机理保证至少被一条规则引用（有测试锁定）。另附**文献要点**（`rules/literature.yaml`，`literature@2027-01-02.1`，35 条去重文献覆盖机理库 38 处已核验引用）：在触发的风险与机理条目下按 `applies_to` 展示自写要点、结构化条件（`conditions`，仅填文献明确给出的）与适用范围（`scope`）；初始 `content_reviewed: false` 标「草稿—待人工核对」，不构成结论；经 `annotate --target literature --field content_reviewed` 或 `/evidence/` 签署后标「已人工核对（签署人，日期）」。`anchors` 指向 `docs/literature/yang2016_side_reactions_toc.yaml` 作交叉核对（节/PDF 页），不是原文献出处。
6. **性质预测（适用域）**：本地透明启发式（溶解度倾向、不稳定指数）+ 外部模型输出合并（`--predictions`，如 PeptiVerse）+ DBAASP 溶血/细胞毒性实验记录查询（本地表，按裸序列精确匹配）；毒性/膜通透性未接入模型时、DBAASP 无记录时一律「未知—待验证」，不生成猜测值。
7. **人工填写记录**：来自 `manual.yaml`，合入报告并保留填写人、日期与痕迹；用 `annotate` 子命令追加，支持 `dimension / risk / mechanism / profile` 四类目标，以及 `protecting_group / chelation_metal` 两类保护基/金属元数据核实签署（`--field verified --author --note` 必填；已核实内容在 1.1 节写成结论，未核实仍列入「待验证」），以及 `literature` 文献要点人工核对签署（`--field content_reviewed --author --note` 必填；签署后报告中该条要点由「草稿—待人工核对」翻为「已人工核对（签署人，日期）」）。桌面版 `/evidence/` 证据库页的条目上可用同一格式的表单签署（`POST /api/annotate`，与 `annotate` 共用同一校验与审计格式，只向工作区 `manual.yaml` 追加）。

## 来源标识

报告里的每条结论都带来源，无来源的结论数为 0。

| 类型 | 含义 |
| --- | --- |
| `calc` 计算 | 确定性计算（分子量、电荷、窗口均值） |
| `rule` 规则 | 本工具自建规则（`pepsynth/rules/*.yaml`） |
| `external_heuristic` 外部启发式 | Peptalyzer、Pangu 等公开但未经验证的启发式 |
| `database` 数据库 | DBAASP 官方导出表的溶血/细胞毒性原始实验记录转录（只读、不推算、不判定） |
| `model` 模型 | 预测模型（PeptiVerse 类外部模型经 `--predictions` 合入；未接入时显式标注） |
| `literature` 文献 | 已核对 DOI 的文献 |
| `manual` 人工填写 | 来自 `manual.yaml` |

规则库版本号随规则内容变化（`python -m pepsynth rules` 可查），会写进每份报告的 frontmatter。

## 目录结构

```
pepsynth/
  parsing.py      ProForma 解析、别名展开、错误定位
  residues.py     残基式、已知质量、非天然别名表、修饰电荷词表
  physchem.py     理化参数（自算，不调用 peptacular 的 prop.*）
  scan.py         序列—风险检测器
  strategy.py     策略候选筛选与排序
  dimensions.py   11 维工业困难点
  difficulty.py   Pangu 公开权重的难度分级
  pipeline.py     流程编排
  report.py       Markdown + JSON 渲染
  store.py        版本化落盘、索引、人工填写层、砌块结果存储
  properties.py   性质预测层（本地启发式 + DBAASP 实验记录 + 外部模型输出合并）
  hemolysis_db.py DBAASP 溶血/细胞毒性表查询（只读、裸序列精确匹配、不改写原始记录）
  property_models.py  PeptiVerse 适配器（独立环境子进程调用，可选）
  blocks.py       非天然氨基酸砌块规划（RDKit 识别 + 保护基策略 + 评分 + AiZynthFinder 适配）
  depict.py       整肽二维结构式渲染（模板拼接 / 结构变化装配 + RDKit 布局/绘制 + 公式与质量自校验 + 拒绝策略 + 三维构象 SDF）
  overlay.py      用户自定义模板 overlay（本地 YAML 读取/预校验/合并；只增不改，一律标注未经内置核验）
  ketcher.py      交互结构绘图：结构 ↔ ProForma [Formula:...] 换算、序列校验
  ketcher_server.py  Ketcher 本地 HTTP 服务（/api/convert、/api/check、/api/meta、静态白名单）
  desktop.py      桌面窗口入口（pywebview，Windows 走 Edge WebView2）
  desktop_server.py  桌面版本地服务（token 鉴权、只读报告 API、绘图页 /api/generate-report）
  workspace.py    桌面版工作区初始化与 index.json 读取
  coupling.py     缩合试剂与树脂溶胀建议推导（rules/coupling_solvency.yaml）
  evidence.py     来源标识与证据元数据（七类来源）
  models.py       数据模型 schema（Markdown 与 JSON 导出的共同结构）
  cli.py          命令行
  web/ketcher/    Ketcher 前端离线产物（index.html、ui.js、app.js、app.css、第三方声明与许可）
  rules/          sequence_risks / mechanisms / literature / strategies / dimensions / blocks / depiction / coupling_solvency（YAML）
  rules/diagrams/ 机理电子流示意图（静态预置 SVG；10 张：首批 7 张全部已人工复核——aspartimide Ian / 2026-12-17、diketopiperazine 沿用 Ian / 2026-12-13、arg_sulfonyl_transfer 与 acyl_migration Ian / 2026-12-20、pyroglutamate 与 racemization 与 oxidation Ian / 2026-12-20；2026-12-29 新增 asn_succinimide / lys_acylation / tyr_acylation 3 张于 2026-12-31 经 Ian 复核通过并签署 reviewed: true / Ian / 2026-12-31，至此 10 张全部已人工复核）
tests/            568 个用例（参数化展开后；368 个测试函数）
tools/            公开数据回测与结构校验脚本
  ketcher_ui/     Ketcher 前端构建源码（React 外壳 + esbuild），运行时不需要 Node
data/public/      公开数据清单与回测结果
data/external/    外部数据资源（来源/SHA-256/覆盖统计/缺口见 MANIFEST.json；三层组合见 STRUCTURE_SOURCES.md）
  pubchem_monomers/   PubChem 保护氨基酸与非天然残基单体包（174 目标，173 verified + 1 not_found）
  cycpeptmpdb/        CycPeptMPDB：8,466 环肽 SMILES/HELM + 7,451×3 官方 3D MOL
  dbaasp/             DBAASP：肽/活性/溶血表 + 593 PDB + 9,069 MD 代表构象
  npmmpd/             NPMMPD：大环肽渗透性数据（6,585 行 / 4,776 唯一肽）
  hemolytik/          Hemolytik 残存快照（官方站点已关闭，记为不可用）
  lpps_solubility/    受保护中间体溶解度自建表（322 行，三篇 WIPO 专利，human_verified，Ian 2026-12-27 签署）
docs/literature/  参考书结构化目录（Yang 2016《Side Reactions in Peptide Synthesis》14 章 / 127 节 / 附录 / DOI / PDF 页 / 中文译名；书目事实索引，不含原文）
```

## 公开数据回测

没有内部合成数据时，用两份公开数据验证工具：

```bash
python tools/fetch_uniprot_peptides.py        # 下载 UniProt reviewed 长度 2–60 的序列（约 1.8 万条）
python tools/backtest_public.py               # 规模回测 + 分子量交叉校验 + 规则覆盖统计
python tools/verify_public_structures.py      # 公开药物肽的结构级校验（PubChem）
```

- `backtest_public.py`：跑完整流程，统计解析失败率与崩溃率；把自算的平均分子量与 UniProt 独立标注的整数质量比对；统计 28 条规则的触发频率，找从未触发的规则。
- `verify_public_structures.py`：读 `data/public/peptide_drugs.yaml`，用 PubChem 的分子式反算单同位素质量，逐元素比对组成，覆盖带 C 端酰胺、二硫键、D-构型、非天然残基的路径。

结果写入 `data/public/backtest_report.md` 与 `data/public/structures_report.md`。

## 外部数据资源（data/external）

只读参考数据，不进入任何计算结论；逐目录的来源、SHA-256、覆盖统计、校验 checks 与缺口记录见 `data/external/MANIFEST.json`，三层组合说明见 `data/external/STRUCTURE_SOURCES.md`。关键边界：**受保护肽（全保护中间体）没有综合外部化学信息库**——外部数据只到单体级与参考结构级，整肽受保护结构一律由 depict 管线按需生成并在报告中标注来源。

| 目录 | 内容 | 状态 |
| --- | --- | --- |
| `pubchem_monomers/` | PubChem 单体包（公共领域声明，逐条含 CID 与 source_url）：174 目标 = 129 保护单体面板（Fmoc/Boc/Cbz × 20 L + 19 Fmoc-D + Fmoc/Boc 侧链保护面板）+ 45 非天然残基（`blocks.yaml` 别名全面板：22 基础 + 11 侧链保护 + 12 D 形式）；每条含 SMILES/InChIKey、分子式双向比对与别名检索轨迹 | 173 verified + 1 not_found（Fmoc-Tyr(2-ClZ)，PubChem 无此条目）；173 个 3D SDF；31 对 D/L 的 InChIKey 立体层全部不同 |
| `cycpeptmpdb/` | CycPeptMPDB：SMILES/HELM 各 8,466 肽、官方 3D MOL（真空/氯仿/水）三变体各 7,451、单体表 385 条 + 21 个 analog 映射、渗透 assay 4 表 | 完成；1,015 肽官方无任何 3D MOL（缺口记录在 `structures_missing.csv`） |
| `dbaasp/` | DBAASP：detail 全量 25,542 条、肽级 SMILES 50,068 条（RDKit 0 bad）、实验结构 593 PDB + 6 mmCIF、MD 代表构象 9,069 条；溶血/细胞毒性表 23,692 行 / 14,221 肽、靶标活性 197,338 行、antibiofilm 2,606 行、FASTA 24,871 条 | 完成；溶血表已接入性质模块（见「DBAASP 溶血/细胞毒性实验记录」） |
| `npmmpd/` | NPMMPD 大环肽渗透性数据：6,585 行 / 4,776 唯一肽（PAMPA 3,985 / Caco-2 1,808 / MDCK 679 / RRCK 7 / Others 106）+ 29 个端点视图 | 完成；仅作参考对照，未接入性质模块 |
| `hemolytik/` | Hemolytik 本地残存快照（总表 2,970 行、六张分表、HemoPI FASTA、134 条详情） | 官方站点已关闭（2026-12-15 记为不可用数据源），不再追补；溶血数据以 DBAASP 单源兜底（结论须标「单源、待交叉验证」） |
| `lpps_solubility/` | 受保护中间体溶解度自建观察表 `patent_rows.csv`：322 行 × 21 列，逐字转录三篇 WIPO 专利实施例（WO2018187400 123 行 / WO2024077149 159 行 / WO2025243217 40 行）；schema、归一化与截尾规则见 `LPPS_SOLUBILITY_EXTRACTION.md` | 提取与审查修复完成（2026-12-27，L-01–L-04：定量值、页码语义、verbatim 原文、charge-based 上界口径）；censoring 分布 lower 153 / upper 153 / none 16；全部 322 行已于 2026-12-27 经 Ian 复核签署为 `human_verified`，`extractor=Qoder AI`，notes 已记签署日期 |

补充说明：

- 溶解度自建背景：PeptSol 数据集托管地址未公开（2026-12-25 决策放弃获取；其内容 92.5% 转录自 Narita 1984–1989 八篇、7.5% 来自三篇专利），改为源头自建；剩余缺口 = Narita 1984b（Wiley 付费墙）。`coupling_solvency.yaml` 现行文献锚点独立于此表。
- 溶解度表当前未接入 `analyze`（不进报告），供人工查证与后续规则扩展。
- 许可边界：PubChem 公共领域；DBAASP 条款明确允许使用与再分发（需署名）；CycPeptMPDB / NPMMPD / Hemolytik 未找到明确许可文本，公开再分发前需向数据方确认。
- 3D 结构仅做格式与坐标非零检查（SMILES RDKit 解析 0 bad），未做几何优化或构象一致性复核；未知性质仍显示「未知—待验证」。

## 非天然氨基酸砌块规划（P1）

```bash
pip install -e ".[blocks]"          # 安装 RDKit
python -m pepsynth block Aib        # 别名；也接受 SMILES
python -m pepsynth block "NCCCC(N)C(=O)O" --name orn
```

流程（NNAA-Synth 式中可离线确定的部分）：

1. **结构识别**（RDKit，确定性）：主链类型（N–Cα–C(=O)O 邻接）、N-甲基化、α,α-二取代、非 α-氨基酸、手性中心（已标/未标）、侧链官能团（SMARTS + 芳香环系判定）。
2. **保护基策略**：Fmoc/tBu-SPPS 兼容映射（如侧链氨基→Boc/Alloc、胍基→Pbf、巯基→Trt、羟基→tBu），带备选与注意事项。
3. **SPPS 兼容性评分**：按 `rules/blocks.yaml` 的权重逐项计分（权重与分档阈值为本工具自定），每条扣分项附说明。
4. **逆合成路线**：AiZynthFinder 适配器。**未接入时显式标注「未接入—待验证」，不生成猜测路线**。

AiZynthFinder 独立环境（要求 Python <3.13，装在项目内可随时删除）：

```bash
conda create --prefix ./.aizynth -y -c conda-forge python=3.12
./.aizynth/python.exe -m pip install aizynthfinder
./.aizynth/Scripts/download_public_data.exe ./.aizynth_data   # Zenodo/figshare 公共权重与 stock，约 500 MB
# download_public_data 会写出 config.yml，然后：
export PEPSYNTH_AIZYNTHCLI=...</path/to>/aizynthcli
export PEPSYNTH_AIZYNTH_CONFIG=...</path/to>/config.yml
```

本机备注（Windows + Defender 环境实测，2026-12-10）：

- pip 安装大包时可能因实时扫描瞬时锁文件报 `WinError 32`，重试或拆成单包安装即可（已装部分会保留，逐次推进）。
- pandas 先于 onnxruntime 加载时 `onnxruntime_pybind11_state.dll` 初始化失败（与两包版本无关，静态 TLS/DLL 冲突）。已在 `./.aizynth/Lib/site-packages/sitecustomize.py` 中预加载 onnxruntime 规避；该环境整体在 `.gitignore` 内，不入库。
- **ONNX Runtime 在 Windows 上打不开含中文的路径**（`system error number 1/13`，已实测）。权重与 stock 需放在纯 ASCII 路径，本机用 `D:\aizynth_data\`（2026-12-11 已下载齐：uspto_model 91.5MB + filter 16.8MB + templates 3.3MB + zinc_stock 633MB，合计约 774MB；config.yml 同目录）。Cha 实测约 35 s 返回 6 条路线，路线结构与得分原样存到 `out/blocks/<slug>/aizynth_raw.json`，报告只做事实统计（路线数、反应步数、stock 命中数），不做质量结论。
- Zenodo 老式 `record` 链接会 301 到 `records`；API 端点 `https://zenodo.org/api/records/<id>/files/<name>/content` 可直连。国内直连 Zenodo 约 10–20 KB/s，需断点续传；figshare 拒绝 HEAD/Range 请求，普通 GET 正常。

未设置上述环境变量时，报告只写「未接入」与原因；工具不会虚构路线或评分。

## 交互结构绘图（Ketcher，P1）

把画出来的修饰残基 / 非天然残基结构，换算成可计算的 ProForma 片段（`X[Formula:...]` 或 `{AA}[Formula:...]`），生成的片段可直接拼进序列交给 `analyze`。

### 启动与使用

```bash
pip install -e ".[draw]"            # 需要 RDKit（与 block 命令共用）
python -m pepsynth draw             # 启动本地服务 http://127.0.0.1:8765 并打开浏览器
python -m pepsynth draw --no-browser --port 8790   # 不自动开浏览器 / 换端口（默认只监听 127.0.0.1）

# 不开页面也能换算（批量、脚本、CI）：
python -m pepsynth draw --convert "CC(C)(N)C(=O)O" --kind residue
python -m pepsynth draw --convert "N[C@@H](COP(=O)(O)O)C(=O)O" --kind modification --base S
python -m pepsynth draw --convert path/to/compound.mol --kind residue --format molfile --json
python -m pepsynth draw --check "GS[Formula:HO3P]G"          # 校验含 Formula 的序列，加 --json 输出机器可读
```

页面左侧是内嵌的 Ketcher 3.21.0 小分子编辑器（离线、无外网请求），右侧面板：

1. **绘图模式**：`非天然/特殊残基`（整分子画成一个残基，写 `X[Formula:...]`）或 `修饰残基`（画修饰后的完整氨基酸，并选 20 种天然氨基酸之一作碱基，写 `{碱基}[Formula:...]`）。
2. **示例**：Aib、β-Ala、Sar、Nle；磷酸化 Ser、乙酰化 Lys、N-甲基 Gly、Met 亚砜。点击即载入画布。
3. **转换**：`window.ketcher.getMolfile()` 取当前画布 → `POST /api/convert` → 显示 ProForma 片段、所绘分子式/单同位素质量/平均质量、手性中心、残基式或碱基+差值式、解析校验、规范 SMILES、提示与警告；可一键复制或「带入序列校验」。
4. **序列校验**：`POST /api/check`，把片段拼进序列（如 `GX[Formula:C4H7NO]`、`GS[Formula:HO3P]G`）后给出长度、分子式、单同位素/平均质量、逐残基解析结果及末端修饰。
5. **生成二维结构式与报告（仅桌面版，CLI `draw` 模式不显示）**：`POST /api/generate-report`，把输入序列跑完整 `analyze` 管线（含 manual.yaml 合入与规则库/机理图），结果按同一 slug 追加新版本报告写入工作区（不覆盖已有版本；生成管线已加锁串行化，多个请求并发提交同一序列时按到达顺序分配 v1…vN，不会出现重复版本号或互相覆盖），绘图页内嵌展示整肽二维结构式（SVG）与质量/分子式/风险项摘要；生成的报告回到主页报告列表即可查看。生成成功后会把带残基单字母标注的 molblock 载入左侧 Ketcher 画板（每个残基的 Cα 锚点以 alias 方式显示单字母、替换该碳原子的元素符号显示；只改显示不改分子结构，与 SVG 的 atomNote 逐位一致，全有或全无）。默认按线性前体、pH 7.0 生成。整肽载入画板后画板处于「整肽生成结果」状态：「转换为 ProForma 片段」与「填入下方序列」被禁用（整肽不是单个残基，不能按单残基换算）并显示提示，可用「清空/重新开始绘图」清空画板恢复残基绘制；「校验序列」与「生成二维结构式与报告」不受影响。UI 生成的报告 slug 由规范化序列派生（`slugify(序列)`），不并入 CLI `--name` 指定的自定义 slug——同名序列的 UI 生成与 CLI 生成会落到同一 slug 下续接版本号。
6. **环化方式（0.2.7 起，桌面版一键生成可选）**：「生成二维结构式与报告」旁可选环化——无（线性）/ 首尾酰胺环 / 侧链内酰胺 / 二硫键 / 烃基订书肽 / 二芳基醚 / 三唑环化 / 硫醚环化；配对环化需填配对位点（如二硫 `1-3`、内酰胺 `1-5`、订书肽 `4-8`），三唑/硫醚另需反应标记（如 `Azide@N, Alkyne@K1`，硫醚用 `Maleimide@位置`）。选项与 CLI 对应参数（`--cyclization`、`--disulfides` 等）等价，映射成 AnalysisContext 后进同一 `analyze` 管线；非法环化方式或明显不合法的请求（类型/数量/长度）返回 400，配对位点的化学合法性由 depict 层校验，坏配对不中断生成——报告照常落盘，结构式记「未渲染」并附原因，与 CLI 行为一致。
7. **扩展结构/工艺选项（0.2.11，桌面版）**：绘图页与 `/new/` 新建分析页共用 `POST /api/generate-report` 的 `options`，除环化/配对/标记外还可给报告名 `name`、保护形式 `protected`、保护基覆盖 `protections`、金属 `metals`、盐 `salts`、反离子 `counterions`、质子化 `protonations`、树脂 `resin`、轴向水 `axial_water`、pH 与规模三输入（目标产量/树脂载量/过量倍数），映射成 AnalysisContext 后与 CLI 传参等价；类型/数量/长度不合法返回 400，化学互斥（如保护形式与位点标记/金属/盐冲突、盐与金属组合、树脂结合态配盐/金属）由 depict 层判为「未渲染 + 原因」。绘图页的「标记」字段独立于环化方式（任何环化方式都可填）：金属螯合需先在标记里填螯合剂标记（如 `DOTA@N`）再在金属里填 `Lu@DOTA`，只给金属不给标记会得到「未渲染：找不到可连接的螯合剂标记」。保护基覆盖、反离子、质子化、树脂、pH 与规模输入的完整表单在 `/new/`。

`draw --convert` 的输入可以是 SMILES、molfile（V2000/V3000，`--format auto` 自动判别；Ketcher 导出的 molfile 首行空标题行、无首行空行的版本均可）、或 `.mol` / `.sdf` 文件路径（`-` 读标准输入）。

### 换算规则（确定性的元素组成换算，RDKit 计算）

| 模式 | 做法 | 输出片段 |
| --- | --- | --- |
| 残基 `--kind residue` | 所绘分子 + 羧基 + 氮原子 → 减去一分子 H₂O 得残基式 | `X[Formula:{残基式}]`，如 Aib：`CC(C)(N)C(=O)O` → `X[Formula:C4H7NO]` |
| 修饰残基 `--kind modification --base S` | 所绘分子减去所选碱基的游离氨基酸式，得差值式；支持负计数（如 `H-2O-1`） | `S[Formula:HO3P]`（磷酸化 Ser，Δm = +79.9663 Da） |

每一步输出前都做闭环校验：把生成的片段送回内置 `parse_sequence` + `composition_masses`，算出的单同位素质量必须与 RDKit `ExactMolWt` 相差 ≤ 0.005 Da，否则拒绝输出；`--check` 用同一解析器。

**会拒绝的输入**（`draw --convert` 退出码 2，HTTP 400，附中文原因）：空输入、无法解析的 SMILES/molfile、不相连的片段（盐/多组分，如 `CC(=O)[O-].[Na+]`）、净电荷不为 0、通配原子 `*`、同位素标记、自由基、空画布；残基模式缺羧基或氮原子；修饰模式缺完整氨基酸骨架（必须含羧基与氮）、未指定碱基或碱基不是 20 种天然氨基酸之一、所绘结构与碱基游离氨基酸完全相同（差值为 0）。

**只提示、不替人下结论**（证据工作台原则）：

- 两性离子（如 `[NH3+]CC(=O)[O-]`）允许换算，但给出「按两性离子绘制」警告。
- ProForma 的 `[Formula:...]` 只记录元素组成，不保留立体化学、也不区分同分异构体。有手性中心未指定构型、或为 D-型等特定构型时会警告（D-型请改用内置别名如 `D-Ala`，或人工确认）；残基式与内置非天然别名（Aib/Abu 等）或天然残基式相同时只列候选并注明「可能是同分异构体」，不宣称同一。
- 中间用 `-` 连接残基会被 ProForma 解析器拒绝（`-` 只用于末端修饰），UI 的自动校验与 README 示例都直接拼接（`GX[Formula:C4H7NO]`）；`[+质量]` 写法不受支持，统一输出 `[Formula:...]`。

### HTTP 接口（仅本机）

| 方法/路径 | 说明 |
| --- | --- |
| `GET /`、`GET /static/<name>` | 页面与静态资源（白名单仅 `index.html`、`ui.js`、`app.js`、`app.css`，拒绝路径穿越） |
| `GET /api/meta` | Ketcher 版本、资源状态、20 种天然氨基酸（单字母/三字母/中文名） |
| `POST /api/convert` | `{"struct": "...", "format": "auto|smiles|molfile", "kind": "residue|modification", "base": "S"}` → 换算结果 JSON |
| `POST /api/check` | `{"sequence": "..."}` → 序列校验 JSON |

请求体上限 2 MB，仅接受 JSON 对象，错误统一返回 `{"ok": false, "error": "..."}`。

### 离线资产与构建

- 前端产物在 `pepsynth/web/ketcher/`：`app.js`（约 29 MB，`ketcher-react` + `ketcher-standalone` 打包，Indigo WASM 与 Web Worker 以 base64 内嵌，单个 JS 即自足）、`app.css`（约 190 KB，CSS 内已内联字体/图标 data URI）；页面外壳 `index.html` 与交互逻辑 `ui.js` 直接维护、不经打包。运行时不访问外网、不需要 Node。
- 构建源码在 `tools/ketcher_ui/`（React 18 外壳 + esbuild，见该目录 `README.md`）；只有升级 Ketcher 或改外壳时才需要 Node >= 24.20 重新构建。
- 许可与第三方声明：`pepsynth/web/ketcher/THIRD_PARTY_NOTICES.md`、`LICENSE-APACHE-2.0.txt`、`LICENSE-REACT-MIT.txt`（Ketcher 3.21.0 为 Apache-2.0，React 18.3.1 为 MIT）。

### 边界

- Ketcher 只作小分子绘图使用（已关闭 macromolecules 编辑器）；换算在 Python 端用 RDKit 做，不依赖 Indigo 的化学推断。
- `[Formula:...]` 是元素组成级对象：能算分子式、分子量并进入 `analyze` 的风险/策略/维度流程；不能区分同分异构体与立体构型，也不能表达保护基、盐形式或标记位点。需要结构级判断（如非天然残基的电荷/侧链反应性）仍按「未知—待验证」处理。
- 修饰模式要求所绘结构是「碱基 + 修饰」的完整游离氨基酸；若画的是片段（如只有侧链）或保护的氨基酸，会因缺羧基/氮被拒绝或得到不正确的差值式，使用时按整分子绘制并核对差值式与 Δm。
- 浏览器端交互（点击示例、转换、校验、错误路径）已在本地页面用 DOM/API 验证；内置自动化浏览器当前不可见，未取得页面截图，人工视觉复核（样式、Ketcher 画布渲染细节）留给打开页面的用户。

## 桌面版（Windows）

阶段一范围：原生窗口 + 工作区 + 报告列表（只读查看；绘图页可按当前序列一键生成新版本报告）、`/new/` 新建分析页（全结构/工艺选项）、`/evidence/` 证据库页（浏览规则库条目 + 条目级人工签署，只向工作区 `manual.yaml` 追加）。长肽二维结构式仍无蛇形/多行换行（见「整肽二维结构式渲染」的已知限制）；化学规则、机制图与 reviewed 状态不受影响，`pepsynth draw` 与全部 CLI 保持原样。

### 安装与启动

```bash
pip install -e ".[desktop]"    # 另装 pywebview 与 RDKit（Windows 走 Edge WebView2 后端，系统需已装 WebView2 Runtime，Win10/11 一般自带）；RDKit 供 /draw/ 结构换算（/api/convert）使用
python -m pepsynth desktop                    # 默认工作区 %USERPROFILE%\Documents\pepsynth-workspace
python -m pepsynth desktop --workspace out    # 复用现有 out/ 目录（与 CLI --out 等价）
python -m pepsynth desktop --port 8902        # 固定端口（默认 0 由系统分配）
```

启动后打开 1400×900 原生窗口（最小 1100×700，标题「pepsynth · 多肽合成证据工作台」）：主页显示工具版本、规则库版本、工作区路径与报告列表，点开报告即渲染 Markdown（机理图等资产按版本取自工作区）；「打开工作区文件夹」调用系统资源管理器；「交互结构绘图」进入 /draw/（与 `pepsynth draw` 同一 Ketcher 页面；桌面模式下多一个「生成二维结构式与报告」按钮）。关闭窗口即停止本地服务并退出。缺 pywebview 时给出中文安装提示，不静默失败。

- 工作区 = CLI `--out` 的根目录。首次启动只初始化空目录结构（`reports/`、`blocks/`、`manual.yaml`），不伪造报告；指向已有工作区时直接读取其 `index.json`。
- 安装目录只读：规则 YAML 与前端静态资源随包分发，可写数据只进工作区。
- Windows 下用命名互斥量做单实例保护，重复启动弹「已在运行」提示。

### 安全边界

- 内置服务仅监听 127.0.0.1（不开放 0.0.0.0）；每次启动生成随机 token，窗口地址自带该 token，首次访问后换发 HttpOnly + SameSite=Strict Cookie，后续请求凭 Cookie 通过。
- 页面、静态资源与所有 `/api/*` 都校验 token：缺失或错误返回 401 JSON；Host 不是 127.0.0.1/localhost 返回 403；只允许 GET/POST；请求体上限 2 MB。
- 报告 API 只读：slug 仅允许 `[a-z0-9-]`，版本号仅正整数，路径穿越（`..`）与白名单外资产类型（仅 svg/png/jpg/jpeg）一律拒绝；除「打开工作区文件夹」这一本地动作外，写接口只有两个：绘图页/新建分析页的 `POST /api/generate-report`（按输入序列跑完整 `analyze` 管线并追加新版本报告，不覆盖已有版本）与证据库页的 `POST /api/annotate`（人工签署，只向工作区 `manual.yaml` 追加一条，不改规则库、不改写既有报告）。
- 访问 token 会打印在启动日志，请勿将窗口地址或日志外传。

### 新建分析页与证据库页（0.2.11）

- `/new/`（新建分析）：选项清单来自 `GET /api/options`（环化 8、保护形式 18、保护基 26、螯合剂 5、金属 13、盐 12、反离子 9、树脂 4、标记 21、非天然别名 59 等，全部取自规则库，不含推测值），提交走 `POST /api/generate-report`，页面内显示二维结构式与摘要，报告按同一 slug 追加新版本落盘。
- `/evidence/`（证据库）：`GET /api/evidence` 返回 10 个分节 161 条规则库条目（证据边界、文献/来源、核验状态、待验证项），可按关键字筛选或只看未核验/有待验证项；带签署目标的分节（序列风险、机制、维度、保护基、螯合金属、文献要点，共 123 条）条目上有「人工签署」表单（字段/内容/签署人/日期/依据/限定序列），提交走 `POST /api/annotate`，成功后刷新页面并把签署显示在条目下的「人工签署」列表；策略、缩合试剂、溶胀溶剂、残基覆盖四节没有签署目标，只读浏览。
- 人工签署与命令行 `annotate` 共用同一校验与审计格式（`store.build_manual_entry`）：`protecting_group` / `chelation_metal` 强制 `field=verified` 且签署人与依据非空，其余目标（`risk` / `mechanism` / `dimension`）字段自填；只向工作区 `manual.yaml` 追加一条（并发签署串行化），不改规则库、不改写既有报告，签署在下次生成报告时合入并保留痕迹；校验失败返回 400 且不写文件。
- 规则库自身的 `verified` 状态不因签署而改写：证据库页的核验徽标仍按规则库原值展示，签署只出现在条目的「人工签署」列表与报告第 6/7 节。

### 从源码构建发行包（PyInstaller）

```powershell
powershell -ExecutionPolicy Bypass -File tools\desktop\build_windows.ps1
```

产物为 onedir 目录 `dist\pepsynth\pepsynth.exe`（`_internal/` 内含 rdkit、规则 YAML、前端静态资源与 DBAASP 数据表）与 `dist\pepsynth-0.2.13-windows.zip`；windowed 无控制台，仅接受 `--workspace` / `--port` 两个参数。脚本内版本号需与 pyproject.toml 同步更新。窗口启动失败（如缺 WebView2 Runtime）时弹中文提示并附微软 WebView2 下载指引；/draw/ 页顶部有「← 返回报告主页」链接。

### 已知限制

- 仅 Windows 优先支持（Edge WebView2 后端）；其他平台未做窗口适配。
- 干净 Windows（无 Python）环境尚未实测；首次双击运行需确认 WebView2 Runtime 存在。
- 未做代码签名、安装器与自动更新，发行包 zip 解压即用。
- 桌面版不含 PeptiVerse / AIZynth 等可选后端（外部模型条目仍需 CLI 生成）；新建分析页与证据库页已接入（0.2.11），人工签署只向工作区 `manual.yaml` 追加，不改规则库、不改写既有报告。

## 整肽二维结构式渲染

把 ProForma 序列直接画成整肽二维结构式（SVG / PNG），可显式叠加头尾成环、二硫键、侧链内酰胺与侧链-主链内酰胺、烃基订书肽、二芳基醚、标记/偶联物（含离散聚合度 PEG）、保护形式与保护基覆盖、金属螯合物与盐形式，并在图中为每个残基标注单字母简写（与裸序列自左向右逐位对应，别名/非天然残基统一记作 X）；也可用本地 YAML overlay（`--overlay FILE`）追加自定义模板（只增不改，报告标注「用户自定义模板，未经内置核验」）；自动并入 `analyze` 报告。

```bash
pip install -e ".[draw]"          # 需要 RDKit（与 draw / block 命令共用）
python -m pepsynth depict "[Acetyl]-DEVD-[Amidated]"                          # SVG 打印到 stdout
python -m pepsynth depict "[Acetyl]-DEVD-[Amidated]" --svg out/devd.svg --png out/devd.png
python -m pepsynth depict "MKTAYIAKQRQISFVKSHFSRQLEERLGLIEVQAPILSRVGDGTQ" --width 1600 --svg out/long.svg
python -m pepsynth depict "M[Oxidation]GS[Phospho]G" --json                   # 元数据 JSON（不含 SVG 正文）
python -m pepsynth depict --file seq.txt --svg out/seq.svg                    # 从文件读序列（跳过 FASTA 标题行）
python -m pepsynth depict "DEVD" --cyclization head-to-tail --svg out/ring.svg   # 头尾成环
python -m pepsynth depict "CGCKEK" --disulfide 1-3 --lactam 4-5 --label Biotin@K6 --json
python -m pepsynth depict "KE" --lactam N-2 --json                             # N 端 α-氨基–E 侧链羧基内酰胺
python -m pepsynth depict "KE" --lactam 1-C --json                             # K 侧链伯胺–C 端 α-羧基内酰胺
python -m pepsynth depict "DEVDK" --protected fmoc-tbu --svg out/protected.svg   # Fmoc/tBu 保护前体
python -m pepsynth depict "R" --protected fmoc-tbu-pmc --json                  # 变体：Arg→Pmc
python -m pepsynth depict "K" --protected fmoc-tbu-mtt --json                  # 变体：Lys→Mtt
python -m pepsynth depict "KK" --protected fmoc-tbu --protect K1=Alloc --json  # 单残基覆盖保护基（须给基础形式）
python -m pepsynth depict "KSK" --protected fmoc-tbu --protect-list           # 只读检查：各位点基础保护基 + 可用 --protect 保护基
python -m pepsynth depict "KSK" --protected fmoc-tbu --protect-list --json    # 同上，JSON 输出（不渲染、不落盘）
python -m pepsynth depict "DEVDKCG" --protected boc-bzl --svg out/boc.svg      # Boc/Bzl 保护前体
python -m pepsynth depict "DEVD" --label FITC@N --svg out/fitc.svg            # FITC：异硫氰酸酯→硫脲键
python -m pepsynth depict "DEVDK" --label 5-FAM@N --label 6-FAM@K5 --json     # 5-FAM/6-FAM：羧基→酰胺键
python -m pepsynth depict "DEVD" --label Cy5@N --svg out/cy5.svg              # Cy5（sulfo-Cy5 内盐）：羧基→酰胺键
python -m pepsynth depict "DEVD" --label Azide@N --label DBCO@K5 --json       # 点击化学标记（Azide / DBCO）
python -m pepsynth depict "K" --label PEG4@N --json                           # 离散 PEG4（n 必填，1–24）
python -m pepsynth depict "DEVDK" --label DOTA@K5 --json                      # DOTA：四羧基对称，1 个成酰胺
python -m pepsynth depict "DEVD" --label NOTA@N --json                        # NOTA：三羧基对称，1 个成酰胺
python -m pepsynth depict "K" --label DOTA@K1 --metal Ga@K1 --json            # DOTA 螯合 Ga（配位连接 + 净电荷校验）
python -m pepsynth depict "K" --label NOTA@N --metal Cu@N --json              # NOTA 螯合 Cu（形式电荷 +2 − 2 = 0）
python -m pepsynth depict "K" --salt tfa:2 --json                              # 盐形式（显式化学计量，中性加合物）
python -m pepsynth depict "X[S5]GX[R8]" --cyclization staple --staple 1-3 --json   # 烃基订书肽（RCM 关环 −C2H4）
python -m pepsynth depict "X[3-I-Tyr]Y" --cyclization diaryl-ether --diaryl-ether 1-2 --json  # 二芳基醚（−HI）
python -m pepsynth depict "KA" --label Azide@N --label Alkyne@K1 --cyclization triazole --triazole N-1 --json  # 三唑环化（原子守恒）
python -m pepsynth depict "KC" --label Maleimide@K1 --cyclization thioether --thioether 1-2 --json            # 硫醚环化（原子守恒）
python -m pepsynth depict "K" --label EDTA@K1 --metal Ga@K1 --json             # EDTA 螯合 Ga（2N+3O 给体）
python -m pepsynth depict "CK" --protected fmoc-tbu-stbu --json                # 变体：Cys→StBu
python -m pepsynth depict "K" --salt citrate:1 --label 5-TAMRA@K1 --json       # 柠檬酸盐 + TAMRA 荧光标记
python -m pepsynth depict "GA" --sdf out/ga.sdf --svg out/ga.svg             # 另外生成三维构象 SDF（单一构象）
python -m pepsynth depict "GA" --conformer-ensemble 8 --sdf out/ga_ens.sdf  # 构象系综（多构象 SDF，RMSD 去重）
python -m pepsynth analyze "KECC" --lactam 1-2 --disulfide 3-4 --label Biotin@N --conformer-3d
python -m pepsynth depict "K" --label MyDye@N --overlay my_templates.yaml --json           # 自定义模板 overlay（只增不改；标注未经内置核验）
python -m pepsynth depict "KSK" --protected fmoc-tbu --protect-list --overlay my_templates.yaml  # overlay 定义的可用保护基/形式
python -m pepsynth analyze "K" --label MyDye@N --overlay my_templates.yaml --out out       # 报告 1.1 节标注 overlay、自定义模板与来源
python -m pepsynth depict "K" --label DOTA@K1 --metal 68Ga@DOTA@K1 --json       # 同位素金属 68Ga（仅精确质量按核素质量）
python -m pepsynth depict "K" --label NOTA@N --metal Ga@NOTA@N --axial-water 2 --counterion cl:1 --json  # 轴向水 + 反离子（平衡 +1 净电荷）
python -m pepsynth depict "GK" --salt tfa:1 --protonate N --json               # 显式质子化（一元酸提供质子）
python -m pepsynth depict "K" --label 2armPEG2@N --json                        # 二臂支化 PEG（每条臂 n=2）
python -m pepsynth depict "GK" --resin wang --json                             # 树脂结合态（wang 连接子，* 为聚合物载体连接点）
```

### 结构来源：内置模板拼接

- 模板库 `pepsynth/rules/depiction.yaml`（`depiction@2026-12-16.4`，版本独立于报告 `rules_version`，在 `rules` 命令与报告「渲染方式」中单列），每块以主链氨基 N 开头、羰基 C(=O) 结尾；N 端前缀接在前、C 端后缀接在后（默认游离酸 `O`），直接拼接即得酰胺键。结构变化（成环/二硫键/内酰胺/标记）通过 RDKit 分子片段连接对象（占位原子 + 残基/角色标记）装配后再成键，保护形式使用独立的保护单元模板；另含 `label_families`（PEGn/mPEGn 通式）、`branched_label_families`（2armPEGn/3armPEGn 支化 PEG 通式：`arms` 臂数、`core_template` 核心羧基模板、`arm_prefix`/`arm_repeat`/`arm_suffix` 臂模板、n=1–24 每条臂重复单元数）、`protecting_groups`（保护基库，供 `variant_of` 与 `--protect` 使用）、`chelators`（螯合剂给体表：叔胺 N 给体数、去质子化羧基数）、`chelation_metals`（金属螯合价态表）、`salts`（酸加成盐表）、`counterions`（金属螯合物抗衡离子表：电荷/分子式/来源）、`resins`（树脂结合态连接子表：连接子 SMILES 含载体连接点 `*`、分子式、反应基团、裂解说明与来源）、`reactions`（环化反应模板：成键原子与脱去小分子）。
- 覆盖范围：**20** 种天然 L-残基、**19** 种 D-构型模板（Gly 无手性中心，无 D 模板）、**21** 个别名残基模板（Aib、Abu、Nva、Nle、Tle、Sar、β-Ala、Orn、Dab、Dap、Cha、Nal、Bpa、Pip、Tic、Hyp、5-Ava、Ahx，以及 **S5**（α-C 为 S）、**R8**（α-C 为 R）和 **3-I-Tyr**（L-型 α-C 为 S））、**11** 条侧链修饰模板（`M[Oxidation]`、`M[Dioxidation]`、`C[Carbamidomethyl]`、`S/T/Y[Phospho]`、`K[Acetyl]`、`K[Methyl]`、`K[Dimethyl]`、`N[Deamidated]`、`Q[Deamidated]`）、**9** 种 N 端修饰（Acetyl、Formyl、Methyl、Carbamyl、Succinyl、Benzoyl、Myristoyl、Palmitoyl、Biotin）、**3** 种 C 端修饰（Amidated、Methyl、Ethyl）。D-构型别名（`X[D-Ala]` 等）走对应 D 模板，α-碳构型翻转。
- 附加模板：
  - 标记/偶联物 `labels`（21 个静态模板）：`Biotin` 游离酸（生物素羧基经酰胺键连接，脱 H2O，与 N 端 `[Biotin]` 前缀同一构型）；`5-FAM`、`6-FAM`（5-/6-羧基荧光素，PubChem CID 123755 / 76806，羧基经酰胺键连接，脱 H2O）；`FITC`（荧光素 5-异硫氰酸酯，PubChem CID 18730，经 R-N=C=S 与伯胺加成成硫脲键，不脱去小分子）；`Cy5`（sulfo-Cy5 游离酸，PubChem CID 17758493，C33H40N2O8S2，内盐 N⁺/O⁻，经己酸端羧基酰胺化）；`DOTA`（PubChem CID 121841，C16H28N4O8，4 个对称等价羧基，经其一酰胺化，其余 3 个游离）；`NOTA`（PubChem CID 124326，C12H21N3O6，3 个对称等价羧基，经其一酰胺化，其余 2 个游离）；`Cy3`（sulfo-Cy3 游离酸，CID 126969904，C31H38N2O8S2，内盐）、`Cy7`（sulfo-Cy7 游离酸，CID 92134856，C35H42N2O8S2，内盐）、`Azide`（3-叠氮丙酸，CID 155604，C3H5N3O2，保留末端叠氮）、`Alkyne`（4-戊炔酸，CID 22464，C5H6O2，保留末端炔基）、`Maleimide`（6-马来酰亚胺己酸，CID 573683，C10H13NO4，保留马来酰亚胺环）、`DBCO`（DBCO acid，CID 91757805，C19H15NO3，保留二苯并环辛炔）；新增 `AMCA`（7-氨基-4-甲基香豆素-3-乙酸，CID 129367，C12H11NO4，233.0688）、`Mca`（7-甲氧基香豆素-4-基乙酸，CID 342221，C12H10O5，234.0528）、`Abz`（邻氨基苯甲酸，CID 227，C7H7NO2，137.0477）、`5-TAMRA` / `6-TAMRA`（5-/6-羧基四甲基罗丹明，CID 2762602 / 2762604，C25H22N2O5，430.1529，位置异构；按开环两性离子的闭环内酯式绘制，未展开互变异构）、`EDTA`（PubChem CID 6049，C10H16N2O8，292.0907，4 个对称等价羧基）、`NTA`（PubChem CID 8758，C6H9NO6，191.0430，3 个对称等价羧基）、`TETA`（PubChem CID 450233，C18H32N4O8，432.2220，4 个对称等价羧基）。均为羧基型，经羧基与伯胺酰胺化连接（脱 H2O）；5-FAM/6-FAM/5-TAMRA/6-TAMRA/FITC 按规范 SMILES 的闭环内酯式录入，未展开开环/内酯互变异构；DOTA/NOTA/EDTA/NTA/TETA 经羧基等价性校验（任去一个羧基 OH 所得酰基片段规范 SMILES 一致）才允许连接，非等价多羧基模板拒绝；各说明中注明 PubChem CID 与未展开的结构边界，五个螯合剂标签（DOTA/NOTA/TETA/EDTA/NTA）标注不体现金属离子配位/螯合，需显式 `--metal` 绑定，盐形式另用 `--salt`（两者不组合）。
  - 离散 PEG 通式 `label_families`：`PEGn` = HOOC-CH2-(O-CH2-CH2)n-O-CH2-COOH（二羧甲基 PEG 二酸；n=1–24 必填；n=1–4 与 PubChem CID 90039/83793/9881778/9839663 一致；两个对称等价羧基，经其一酰胺化，另一端保留游离羧基）；`mPEGn` = CH3O-(CH2-CH2-O)n-CH2-COOH（n=1–24 必填；n=1、2、4 与 PubChem CID 27642/85241/85242 一致；单一羧基酰胺化，甲氧基端封闭）。裸 `PEG`/`mPEG`、未写聚合度、`n=0` 或 `n>24`、含 NHS 或其他连接臂/端基变体一律拒绝；n 为通式重复单元数，不等同于厂商 PEGn 命名。支化通式 `branched_label_families`：`2armPEGn`（二臂，核心 `O=C(O)COC(arm)(arm)`）与 `3armPEGn`（三臂，核心 `O=C(O)COCC(arm)(arm)(arm)`），每条臂为 `arm_prefix`（CO）+ `arm_repeat`（CCO）× n + `arm_suffix`（C）即 `-(CH2CH2O)n-CH2-COOH` 型，n=1–24（每条臂重复单元数）须显式写出、大小写不敏感；核心羧基经其一与伯胺酰胺化（脱 H2O），其余臂端保留游离羧基；未写 n、n 超范围、`4armPEGn` 等未内置臂数拒绝并列出 `2armPEG1–2armPEG24`、`3armPEG1–3armPEG24` 候选；overlay 的 `labels` 不得与 `2armPEGn`/`3armPEGn` 命名冲突（只增不改）。
  - 保护形式 `protected_forms`（**4** 种基础策略 + **13** 种 `variant_of` 变体，共 **17** 种；每种展开后均含 N 端前缀、20 L / 19 D / 21 别名保护单元（S5、R8、3-I-Tyr 无保护基映射，保持游离单元）与各基团净增量分子式）：基础 `fmoc-tbu`（N 端 Fmoc；Asp/Glu→OtBu、Ser/Thr/Tyr→tBu、Lys/Orn/Dab/Dap→Boc、Cys→Trt、Arg→Pbf、Asn/Gln/His→Trt、Trp→Boc）；`fmoc-tbu-pmc`（仅 Arg→Pmc，C14H18O3S）；`fmoc-tbu-acm`（仅 Cys→Acm，C3H5NO）；`boc-bzl`（N 端 Boc；Asp/Glu→OBzl、Ser/Thr→Bzl、Tyr→2-BrZ、Cys→Acm、Lys/Orn/Dab/Dap→2-ClZ、Arg→Tos、His→DNP（Nτ）、Trp→For，Asn/Gln 不保护）。变体：`fmoc-tbu-mtt` / `-alloc` / `-ivdde` / `-dde`（Lys/Orn/Dab/Dap 分别→Mtt / Alloc / ivDde / Dde）、`fmoc-tbu-mob`（Cys→Mob）、`fmoc-tbu-stbu`（Cys→StBu，叔丁硫基，C4H8S）、`fmoc-tbu-mmt`（Cys→Mmt，4-甲氧基三苯甲基，C20H16O）、`fmoc-tbu-bom`（His→Bom）、`fmoc-tbu-mts` / `-mtr`（Arg→Mts / Mtr）、`boc-bzl-nitro`（Arg→NO2，硝基胍）、`boc-bzl-z`（Lys→Z；Orn/Dab/Dap 仍为 2-ClZ）、`boc-bzl-mob`（Cys→Mob）。
  - 保护基库 `protecting_groups`（26 个）：Acm、Alloc、Boc、Bom、Bzl、2-BrZ、2-ClZ、Dde、DNP、For、ivDde、Mmt（4-甲氧基三苯甲基）、Mob、Mtr、Mts、Mtt、NO2（硝基胍，净式 `H-1NO2`）、OBzl、OtBu、Pbf、Pmc、StBu（叔丁硫基）、tBu、Tos、Trt、Z；`--protect TARGET=GROUP` 可按残基类型（K/C/H/R、D-K/D-Lys、Orn/Dab/Dap 等）或位点（`K3`/`3`）覆盖单个保护基，必须同时给出 `--protected` 基础形式，未指定残基维持基础策略；不适用于该残基的基团、未知组、带修饰残基、重复位点等拒绝；覆盖组合独立做分子式/质量/电荷闭环校验，正交性与脱除条件未经验证（报告列入「待验证」）。
  - 证据元数据（`protecting_groups` 与 `chelation_metals` 每项通用）：`removal_conditions`（脱除条件；金属为脱除/脱金属条件）、`orthogonality`（正交性）、`sources`（来源列表，每项 `{type: doi|pmid|csd|vendor|other, id, note}`，类型对应 DOI/PMID/CSD/厂商/其它）、`verified`、`verified_by`、`verified_on`。**分流规则**：只有 `verified: true` 且 `verified_by`、`verified_on`、`sources` 均非空且 `removal_conditions` / `orthogonality` 至少一项非空时才在报告里写成「已核实元数据（作为结论）」，并附来源（`Evidence` 文献/数据库/人工填写，CSD 标晶体结构条目、厂商标非独立文献）；否则一律列入 1.1 节「待验证」，预填的候选描述明确标注「内置候选描述不作为结论」。内置模板默认全部 `verified: false`、`sources: []`（预填的 `removal_conditions`/`orthogonality` 仅从原 `note` 摘出）；保护形式里的 N 端 Fmoc（不在 `protecting_groups` 表内）也会列出并标「不在保护基元数据表内」。用到的保护基/金属记录写入 `depict --json` 与报告 JSON 的 `metadata` / `to_verify`，待验证项计入 `to_verify_count`。
  - 人工核实签署：`annotate --target protecting_group --key <保护基名，如 Mtt> --field verified --value "<核实结论：脱除条件/正交性>" --author <签署人> --note "<依据/来源 DOI/PMID/CSD/厂商>"`（金属用 `--target chelation_metal --key Ga`，key 大小写不敏感；`--date` 默认今天）；`--field` 非 `verified`、缺 `--author` 或缺 `--note` 直接拒绝（退出码 1）。`analyze` 时匹配当前结构实际用到的保护基/金属才生效：对应记录改为已核实、写成结论并带「人工填写：签署人 · 日期」，从 `to_verify` 移出，同时进入第 7 节人工填写记录；未匹配的条目不生效。签署只作用于该次报告，不改写 `depiction.yaml`；也可直接修订 `depiction.yaml` 填写 `sources`/`verified_by`/`verified_on` 并置 `verified: true`。
  - 金属螯合 `chelation_metals`（13 个，明确价态，每项为 `{charge, removal_conditions, orthogonality, sources, verified, verified_by, verified_on}`）：Ga/In/Lu/Y/Gd/Sm/Eu/Tb/Ho/Yb/Ac/Sc 为 +3，Cu 为 +2；`chelators` 表（5 个螯合剂）定义 N/O 给体数与去质子化羧基数：DOTA 4 个叔胺 N + 3 个去质子化羧基、NOTA 3N + 2O、TETA 4N + 3O、EDTA 2N + 3O、NTA 1N + 2O；`--metal ELEMENT[@TARGET]` 只绑定到已通过 `--label DOTA/NOTA/TETA/EDTA/NTA@SITE` 连接的标记（每个螯合剂标记只结合 1 个金属；未连接标记时不配位），净电荷 = 金属价态 − 去质子化羧基数（Ga-DOTA/TETA/EDTA 为 0、Cu-EDTA 为 −1、Ga-NOTA/NTA 为 +1），用 RDKit 配位键（dative）连接并校验分子式/质量/形式电荷；未显式声明时不指定配位几何、轴向水、第二配位层、抗衡离子或同位素：默认精确质量按最常见同位素；同位素写法 `ELEMENT@ISO`（如 `68Ga@K1`、`177Lu@DOTA@N`，质量数为正整数 `<质量数><元素符号>`）按核素质量修正**仅精确质量**（分子式不体现同位素，说明给出核素质量、最常见同位素及其差值；未收录核素如 `300Ga` 报「未收录核素」，写法错误如 `0Ga`/`Ga68`、未内置金属如 `89Zr` 拒绝）；`--axial-water N`（0–4 整数，须配合 `--metal`）在每个金属中心显式加入 N 个水配体（`O→M` 配位键，净增 N×H2O，说明注明「水分子数目由使用者给出，非内置结论」，不推断实际配位数/配位几何/水分子取向/质子交换或第二配位层）；`--counterion NAME:COUNT`（`cl`/`br`/`tfa`/`acetate`/`formate`/`mesylate`/`tosylate` 电荷 −1，`na`/`k` 电荷 +1）用于平衡金属螯合物净形式电荷（金属价态 − 去质子化数），Σ(离子电荷×计量) 必须等于 −净电荷，净电荷为 0 或计数不匹配均拒绝，反离子作为独立离子组分并列绘制并计入分子式/精确质量（说明不指定离子对、溶剂化、质子化位点或实际溶液物种）；`--protonate SITE` 与 `--salt` 一元酸配合可显式质子化 N 端或未修饰 Lys/Orn/Dab/Dap 侧链伯胺（见盐形式条）；仍不指定配位几何与第二配位层，实际螯合物种/配位结构未验证（元数据默认未核实 → 1.1 节「待验证」）；未知元素、无螯合剂标记、目标不唯一或不匹配、重复结合同一标记、`--axial-water` 无 `--metal` 或超范围、`--counterion` 无 `--metal`/未知/重复/电荷不匹配均拒绝；**金属螯合物不生成三维构象**（见「三维构象」）。
  - 盐形式 `salts`（12 个酸加成盐）：`tfa`（三氟乙酸，C2HF3O2，CID 6422）、`acetate`（乙酸，C2H4O2，CID 176）、`formate`（甲酸，CH2O2，CID 284）、`hcl`（盐酸，HCl，CID 313）、`mesylate`（甲磺酸 MsOH，CH4O3S，CID 6395）、`tosylate`（对甲苯磺酸 TsOH，C7H8O3S，CID 6101）、`phosphate`（磷酸，H3O4P，CID 1004）、`sulfate`（硫酸，H2O4S，CID 1118）、`citrate`（柠檬酸，C6H8O7，CID 311）、`succinate`（琥珀酸，C4H6O4，CID 1110）、`maleate`（马来酸，C4H4O4，CID 444266）、`oxalate`（草酸，C2H2O4，CID 971）；`--salt NAME:COUNT`（COUNT 1–20 必填，不按碱性位点猜测化学计量）按中性计量加合物（肽·COUNT 酸）并列绘制，校验组成/质量；不指定质子转移/质子化位点或离子对（磷酸/硫酸/柠檬酸/琥珀酸/马来酸/草酸为多元酸，质子化程度未指定），实际盐组成/反离子归属依赖 pH、纯化与冻干条件；显式质子化 `--protonate SITE`（`N` 或 `[前缀]位置`，如 `K2`/`2`；仅 N 端 α-氨基或未修饰 Lys/Orn/Dab/Dap 侧链伯胺）须配合一元酸 `--salt`：每个酸分子的可去质子化位点数由 `_acid_sites` 统计（tfa/acetate/formate/hcl/mesylate/tosylate 各 1，phosphate 0，sulfate/succinate/maleate/oxalate 2，citrate 3），按 `--salt` 声明顺序把酸分子的质子分配给各位点（位点 +H、酸 −H，净分子式/精确质量与中性加合物相同，图中为 `[NH3+]` 与去质子化酸根 `[O-]`）；盐非一元酸（如 phosphate/oxalate）、位点数超过可用酸分子数、位点已修饰/已被标记或成键占用/非伯胺/重复均拒绝，未用于质子化的盐仍按中性加合物绘制并说明；未知盐或反离子、碱金属/碱土金属盐（Na/K/Ca/Mg；金属螯合物抗衡离子另用 `--counterion`）、无化学计量、超范围均拒绝；`--salt` 与 `--metal` 互斥（金属螯合物带形式电荷，其抗衡离子见 `--counterion`）。
  - 环化反应模板 `reactions`（2 个，定义成键原子与脱去小分子）：`triazole`（叠氮-炔烃点击环加成，CuAAC 型 1,4-二取代 1,2,3-三唑：Azide 末端 N 与 Alkyne 端基碳、Azide 根部 N 与 Alkyne 内侧碳各成一根单键，炔烃三键→双键，不脱去小分子，原子守恒 ±0；不表示 1,5-异构体、催化条件或立体化学）；`thioether`（Cys 侧链巯基 S 对马来酰亚胺环双键的 Michael 加成：S 与一个烯碳成 C–S 单键、C=C→C–C、H 转移至另一烯碳，不脱去小分子，±0；产物琥珀酰亚胺手性碳构型未指定，不表示水解/开环或反应条件）。`--triazole SITE1-SITE2` 要求一侧 `--label Azide@SITE`、另一侧 `--label Alkyne@SITE`；`--thioether SITE1-SITE2` 要求一侧 `--label Maleimide@SITE`、另一侧未修饰 Cys（含 D-Cys）；SITE 为 N 或残基位置（顺序任意），两位点不同、每个标记/Cys 只反应一次、与保护形式/二硫键冲突均拒绝。
- 渲染前自校验：无结构变化时，拼接得到的分子经 RDKit 计算，分子式必须与序列解析的化学式**逐字符一致**、单同位素质量差 ≤ 0.005 Da；有结构变化/保护形式时，绘制结构的分子式、单同位素质量与形式电荷必须等于「线性前体档案 + 变化量 / 保护基净增量」的期望值（例如头尾成环 −H2O、每个二硫键 −H2、每个侧链内酰胺或侧链-主链内酰胺 −H2O、每个订书肽 RCM 关环 −C2H4、每个二芳基醚 −HI、每个羧基型标记 +（游离酸 − H2O）、异硫氰酸酯型标记 +（模板分子式，加成不脱去小分子）、保护形式 + 保护基净增量（`--protect` 覆盖时按替换后的基团净增量）、金属螯合 +金属元素 − 去质子化 H（DOTA/TETA/EDTA −3、NOTA/NTA −2，形式电荷 = 金属价态 − 去质子化数）、三唑环化 / 硫醚环化 ±0（原子守恒）、每个盐 + COUNT × 酸分子式、同位素金属 +同位素质量差（仅精确质量修正，分子式仍按最常见同位素写法）、每个轴向水 +H2O、每个反离子 +COUNT × 反离子分子式、显式质子化 +每位点 H 且所用一元酸 −对应质子数（净组成/质量与中性加合物相同）、树脂结合态 +连接子分子式 − H2O（连接于 C 端游离羧基，SMILES 含 1 个载体连接点 `*`）），不一致则拒绝渲染（「结构模板拼接结果与内置解析不一致」）。
- 模板本身有测试锁定：20 个天然残基模板与 RDKit `MolFromSequence` 规范 SMILES 一致；L/D α-碳 CIP 及 Ile/Thr 侧链手性中心逐一核对；21 个别名模板与 `rules/blocks.yaml` 及残基表（式 + 质量）逐条一致，S5/R8/3-I-Tyr 的 α-碳 CIP 分别断言为 S/R/S；Biotin 前缀手性为 (3aS,4S,6aR)、十四酰/十六酰碳数逐项断言；5-FAM/6-FAM/FITC 的规范 SMILES 分子式、单同位素质量（C21H12O7 376.0583；C21H11NO5S 389.0358）与单一反应基团（羧基 / 异硫氰酸酯）逐条断言；Cy5/DOTA/NOTA 的规范 SMILES 分子式、单同位素质量（C33H40N2O8S2 656.2226；C16H28N4O8 404.1907；C12H21N3O6 303.1430）、Cy5 内盐电荷（N⁺/O⁻ 各 1、净电荷 0）与 DOTA/NOTA 多羧基对称等价性逐条断言，非等价多羧基/无羧基模板拒绝；新增 Cy3/Cy7/Azide/Alkyne/Maleimide/DBCO 的分子式、单同位素质量、PubChem CID 说明与内盐/电荷分离形式逐条断言；PEGn/mPEGn 的 n=1–4 通式游离酸分子式、来源 CID 与 `n=1–24` 范围及拒绝路径逐条断言；17 种保护形式（4 基础 + 13 `variant_of` 展开）共 1020 个保护单元（17 × 60）逐条校验「保护单元 = 游离单元 + 保护基净增量」并核对 L/D 手性，`variant_of` 变体只替换对应侧链保护基、其余单元与基团映射与基础形式一致；26 个保护基的净增量分子式与保护单元差式逐条核对（含硝基胍 `H-1NO2`）；13 个螯合金属价态、12 个盐的 SMILES 分子式与声明分子式一致；方向3 新增模板同样逐条锁定：AMCA/Mca/Abz/5-TAMRA/6-TAMRA/EDTA/NTA/TETA 的规范 SMILES 分子式、单同位素质量、PubChem CID 说明与单羧基/对称等价羧基断言，5 个螯合剂给体表（N/O 给体数与去质子化数），StBu/Mmt 保护基净增量与 `fmoc-tbu-stbu`/`fmoc-tbu-mmt` 变体（含 D-Cys）闭环校验，8 个新盐的中性加合物式/质量，以及三唑/硫醚环化正例（含双三唑、N 端马来酰亚胺、位点/标记顺序无关、D-Cys）与 20 余条拒绝路径、缓存隔离、analyze 报告与 CLI 输出；若干已知保护氨基酸分子式（与 PubChem 参考条目核对：Fmoc-Gly-OH C17H15NO4、Fmoc-Lys(Boc)-OH C26H32N2O6、Fmoc-Arg(Pbf)-OH C34H40N4O7S、Fmoc-His(Trt)-OH C40H33N3O4、Fmoc-Arg(Pmc)-OH C35H42N4O7S、Fmoc-Cys(Acm)-OH C21H22N2O5S、Boc-Gly-OH C7H13NO4、Boc-Lys(2-ClZ)-OH C19H27ClN2O6、Boc-Arg(Tos)-OH C18H28N4O6S、Boc-His(DNP)-OH C17H19N5O8、Boc-Cys(Acm)-OH C11H20N2O5S、Boc-Tyr(2-BrZ)-OH C22H24BrNO7、Boc-Asp(OBzl)-OH C16H21NO6、Boc-Ser(Bzl)-OH C15H21NO5、Boc-Trp(For)-OH C17H20N2O5）与链级分子式/质量断言。
- 画布尺寸默认按二维坐标自动（每 Å 32 px、四周留白 48 px，下限 560×280，上限 8000×8000）；只给 `--width` 或 `--height` 时按坐标长宽比推算另一边；非正数或超限报「像素」错误。
- 渲染结果缓存（按序列 + 结构选项 + 画布尺寸 + 是否三维 + 构象系综数量 + overlay 路径与文件内容 SHA-256 指纹，最多 32 条），调用方拿到的是副本，改返回值不会污染缓存；overlay 文件内容变更或换用不同 overlay 时不会复用旧结果。

### 用户自定义模板 overlay（`--overlay FILE`，只增不改）

内置模板未收录的染料/盐/保护基/保护形式/螯合剂/金属，可用一份本地 YAML 追加（`depict` 与 `analyze` 均支持 `--overlay FILE`，`--protect-list` 同样适用），无需改代码。overlay **只增不改**：与任一内置模板同名即报错拒绝，不会覆盖内置条目；所有自定义模板一律标注「用户自定义模板，未经内置核验」，SMILES / 名称 / 来源由用户提供并自行承担核实责任。

```yaml
version: "0.1"             # 可省（缺省报告显示「未注明」）
name: 内部染料与保护基       # 可省（缺省取文件名）
description: 可选说明
labels:                    # 标记/偶联物：NAME -> {smiles, reactive?, name?, note?, source}
  MyDye:
    smiles: CC(=O)O
    reactive: carboxyl     # carboxyl（默认：单一或对称等价游离羧基）或 isothiocyanate（单一 R-N=C=S）
    source: 内部记录 T-1    # 必填：PubChem CID / DOI / PMID / CSD / 厂商目录 / 内部记录等
salts:                     # 盐形式：键名小写字母开头；{smiles, formula, name, source, note?}
  lactate:
    smiles: CC(O)C(=O)O
    formula: C3H6O3
    name: 乳酸（LacOH）
    source: 内部记录 S-1
protecting_groups:         # 保护基（净增量）：{name, formula, units, source, note?, removal_conditions?, orthogonality?}
  BocX:
    name: BocX（测试）
    formula: C5H8O2
    units: {K: "CC(C)(C)OC(=O)", D-K: "CC(C)(C)OC(=O)"}   # 选择器 → 中性保护单元 SMILES；天然氨基酸须 L/D 成对
    source: 内部记录 G-1
protected_forms:           # 保护形式：仅 variant_of + overrides（在已有基础形式上替换侧链保护基）
  fmoc-tbu-bocx:
    variant_of: fmoc-tbu
    overrides: {K: BocX}
    source: 内部记录 F-1
chelators:                 # 螯合剂给体表（须有同名 labels 标记）：{n_donors, o_donors, donors_text?, source, note?}
  MyDOTA: {n_donors: 4, o_donors: 3, source: 内部记录 C-1}
chelation_metals:          # 金属价态：元素符号 -> {charge, source, note?, removal_conditions?, orthogonality?}
  Zr: {charge: 4, source: 内部记录 M-1}
```

- 加载即预校验（不通过报 `DepictionError`，CLI 退出码 2，不写文件）：顶层/条目未知字段、YAML 解析失败或重复键、缺 `source` 或来源为空、`verified`/`verified_by`/`verified_on`/`sources` 字段（overlay 一律未核实，不允许自行声明已核实）、SMILES 无法解析或形式电荷非零、羧基型标记无游离羧基或含多个非等价羧基、异硫氰酸酯型标记不是单一 R-N=C=S、盐 `formula` 与 SMILES 分子式不一致、保护基选择器非法或天然氨基酸 L/D 不成对、`protected_forms.variant_of` 缺失/指向自身/循环/基础形式不存在、`overrides` 引用的保护基未定义或不适用于该残基、螯合剂无同名 `labels`、元素符号非法或属非金属元素（H、He、B、C、N、O、F、Ne、Si、P、S、Cl、Ar、As、Se、Br、Kr、Te、I、Xe、At、Rn 一律拒绝）、金属电荷不在 1–8，以及与任一内置模板同名（「overlay 不得覆盖内置模板（只增不改，请换用新名称）」）。`source` 以 `doi:`/`pmid:`/`csd:` 开头时记为对应类型，否则记为 `other`。
- 支持范围：`labels` 仅羧基型/异硫氰酸酯型；`protecting_groups` 的 `units` 选择器只接受天然氨基酸单字母（须 L/D 成对）、`D-X` 或 `Orn`/`Dab`/`Dap`；`protected_forms` 只支持「基础形式 + 侧链保护基覆盖」，不能新建 N 端/C 端保护或改变主链；`chelators` 的 N/O 给体数与去质子化羧基数、`chelation_metals` 的形式电荷均为使用者自述，仅做结构与算术校验。
- 仍走闭环校验：自定义模板的拼接结果必须与「线性前体档案 + 结构变化 / 保护基净增量」的期望分子式、单同位素质量（容差 0.005 Da）与形式电荷一致，不一致即拒绝并列出本次使用的自定义模板（如保护基公式填错时拒绝渲染，提示「本次使用用户自定义模板（未经内置核验）：…」）；自定义螯合剂按声明的 N/O 给体数校验标记 SMILES 中的实际叔胺 N 与游离羧基 O，数量不符即拒绝（提示核对 `overlay chelators.<名>` 的 `n_donors`/`o_donors`）。
- 证据口径：自定义保护基/保护形式/金属的 `verified` 恒为 false、`unverified_reason` 为「用户自定义模板，未经内置核验」，保护形式说明自动追加「覆盖组合的正交性与脱除条件为使用者自述，需按文献/实验另行验证」；「待验证」行标注「用户自述描述不作为结论」，不进入「已核实元数据（作为结论）」；内置模板的候选描述仍标「内置候选描述不作为结论」。
- 报告与输出标注：`depict --json` 与报告 JSON 的 `structure` 块新增 `overlay`（`{file, name, version}`；未传 `--overlay` 时为 null）与 `custom_templates`（实际用到的 `[{kind, key, source}]`）；Markdown 1.1 节「渲染方式」追加「含 overlay 自定义模板（未经内置核验）」，并列出「模板 overlay：`file`（名称 name，版本 version）」与「用户自定义模板（未经内置核验）」逐条来源（标记/偶联物、盐形式、保护基、保护形式、螯合剂、金属）；仅加载未使用时写明「本次未使用 overlay 中的自定义模板；结构式仅由内置模板绘制」。`depict` 文本摘要显示模板 overlay 与自定义模板清单；`--protect-list` 接受 `--overlay`，并在 JSON 中增加 `overlay / custom_groups / custom_protected_forms`、文本列出自定义保护基与保护形式。
- 缓存隔离：渲染缓存键含 overlay 路径与文件内容 SHA-256 指纹；同一路径文件内容修改、或不同 overlay 定义同名模板时不会复用旧结果；带 overlay 的结果不会命中不带 overlay 的缓存，反之亦然。
- 边界：overlay 模板由用户提供 SMILES/名称/来源，未按内置模板标准逐条核对文献（结构正确性、来源真实性、脱除条件/正交性、金属配位化学均由使用者负责）；overlay 只能追加上述 6 类模板，不能新增残基/别名/侧链修饰/端基修饰/环化反应模板，也不能改写内置模板或 `depiction.yaml`；overlay 文件本身不复制进报告快照（报告与 JSON 只记录文件路径、名称、版本与实际用到的自定义模板及来源）；用无效 overlay 运行 `analyze` 时报告仍生成，但 1.1 节记为「二维结构式：未渲染」并写明 overlay 错误。

### 结构变化与选项（显式给出才绘制，不猜测）

`analyze` 与 `depict` 共用同一组选项（`analyze` 侧还写进 `AnalysisContext`）：未给出位点/配对时只记「说明」并画线性前体，给出但不合法/冲突时拒绝渲染（列出位置与原因），不推断任何成环、标记或保护基位置。

| 选项 | 值 | 行为 |
| --- | --- | --- |
| `--cyclization head-to-tail` | — | N 端 α-氨基与 C 端羧基成酰胺键（脱 H2O，−H2O）。要求 ≥2 个残基、游离 N 端与游离 C 端（非修饰、非保护形式）；与 `--label NAME@N`、`--lactam N-j`/`i-C` 及 `--protect` 冲突。SMILES 环数 +1 |
| `--cyclization sidechain` | — | 仅当同时给出 `--lactam` 配对时绘制；否则只记说明（提示用 `--lactam i-j`/`N-j`/`i-C` 指定位点对，二维结构式未体现该成环） |
| `--cyclization disulfide` | — | 仅当同时给出 `--disulfide i-j` 时绘制；否则只记说明（提示用 `--disulfide i-j` 指定配对，二维结构式未体现该二硫键） |
| `--cyclization staple` | — | 仅当同时给出 `--staple i-j` 时绘制；否则只记说明（提示用 `--staple i-j` 指定两个 S5/R8 残基，二维结构式未体现该成环） |
| `--cyclization diaryl-ether` | — | 仅当同时给出 `--diaryl-ether i-j` 时绘制；否则只记说明（提示用 `--diaryl-ether i-j` 指定 3-I-Tyr 与 Tyr，二维结构式未体现该成环） |
| `--cyclization triazole` | — | 仅当同时给出 `--triazole SITE1-SITE2` 时绘制；否则只记说明（提示用 `--triazole PAIR` 指定两个已连接 Azide/Alkyne 标记的位点，二维结构式未体现该成环） |
| `--cyclization thioether` | — | 仅当同时给出 `--thioether SITE1-SITE2` 时绘制；否则只记说明（提示用 `--thioether PAIR` 指定 Maleimide 标记位点与未修饰 Cys 位置，二维结构式未体现该成环） |
| `--disulfide i-j` | 1-based 位置对，可重复 | 两个未修饰 Cys（含 D-Cys）侧链 S–S 键（−H2）；非 Cys、修饰 Cys、同一配对重复、一个 Cys 参与多对均拒绝 |
| `--lactam PAIR` | 可重复；`i-j` 侧链-侧链 / `N-j` N 端 α-氨基–侧链羧基 / `i-C` 侧链伯胺–C 端 α-羧基（如 `1-5`、`N-2`、`2-N`、`1-C`、`C-1`） | `i-j`：一侧为侧链伯胺残基（Lys、D-Lys、Orn、Dab、Dap），另一侧为侧链羧基残基（Asp、Glu、D-Asp、D-Glu），未修饰；`N-j`：`j` 须为未修饰 Asp/Glu 侧链羧基，N 端须游离 α-氨基且未参与头尾成环/其他 N-j 配对；`i-C`：`i` 须为未修饰 Lys/Orn/Dab/Dap，C 端须游离 α-羧基且未参与头尾成环/其他 i-C 配对；侧链成酰胺键（−H2O）；`N-C` 提示改用 `--cyclization head-to-tail`；每个侧链官能团/主链端基只成键一次；与保护形式冲突 |
| `--staple i-j` | 1-based 位置对，可重复 | 两个未修饰 `S5` / `R8` 残基（序列写作 `X[S5]`、`X[R8]`，烯基非天然残基）经 RCM 关环形成 C=C（−C2H4）；非 S5/R8、同一位置、重复参与、保护形式均拒绝；不指定 E/Z 立体化学、不判断 i,i+4/i,i+7 间距 |
| `--diaryl-ether i-j` | 1-based 位置对，可重复，可写任意顺序 | 一侧未修饰 `3-I-Tyr`（序列写作 `X[3-I-Tyr]`，邻碘酚）、另一侧未修饰 `Tyr`（`Y`，含 D-Y），脱去 HI 形成 C–O 键（Ullmann 型偶联）；其他残基/修饰残基/重复参与/保护形式均拒绝；不推断区域异构、副反应或反应条件 |
| `--triazole SITE1-SITE2` | 可重复；`SITE` 为 `N` 或残基位置，可写任意顺序（如 `N-2`、`3-5`、`5-N`） | 叠氮-炔烃点击环加成（`reactions.triazole`）：一侧须 `--label Azide@SITE`、另一侧须 `--label Alkyne@SITE`，Azide 末端 N–Alkyne 端基 C、Azide 根部 N–Alkyne 内侧 C 各成单键，炔烃三键→双键（原子守恒 ±0，不脱去小分子）；两位点相同、越界、位点无标记、标记非 Azide/Alkyne、同类标记、每个 Azide/Alkyne 标记只反应一次、保护形式冲突均拒绝；不表示 1,5-异构体、催化条件或立体化学；不带 `--cyclization triazole` 也可由本选项直接成环 |
| `--thioether SITE1-SITE2` | 可重复；`SITE` 为 `N` 或残基位置，可写任意顺序（如 `2-5`、`N-6`、`6-N`） | Cys 巯基-马来酰亚胺 Michael 加成（`reactions.thioether`）：一侧须 `--label Maleimide@SITE`，另一侧须未修饰 Cys（含 D-Cys），Cys 侧链 S 与马来酰亚胺一个烯碳成 C–S 单键、C=C→C–C、H 转移至另一烯碳（原子守恒 ±0，不脱去小分子）；两位点相同、越界、N 端无 Maleimide、位点非 Cys 且无 Maleimide、标记非 Maleimide、两位点均为 Cys 或均为 Maleimide、Cys 已用于二硫键、每个 Cys 残基或 Maleimide 标记只成键一次、保护形式冲突均拒绝；不表示水解/开环、手性碳构型或反应条件；不带 `--cyclization thioether` 也可由本选项直接成环 |
| `--label NAME@SITE` | 可重复；`SITE` 为 `N` 或残基位置（可带前缀，如 `K5` / `5` / `D-K1`） | 内置 21 个静态标记：羧基型（`Biotin`、`5-FAM`、`6-FAM`、`Cy5`、`Cy3`、`Cy7`、`DOTA`、`NOTA`、`EDTA`、`NTA`、`TETA`、`AMCA`、`Mca`、`Abz`、`5-TAMRA`、`6-TAMRA`）游离酸模板经羧基与 N 端 α-氨基或 Lys/Orn/Dab/Dap 侧链伯胺缩合成酰胺（+（游离酸 − H2O））；DOTA/NOTA/EDTA/NTA/TETA 的多个羧基须对称等价（酰基片段规范 SMILES 一致）才允许任选其一连接，非等价多羧基模板拒绝；异硫氰酸酯型（`FITC`）经 R-N=C=S 与伯胺加成成硫脲（+ 模板分子式，不脱去小分子）；点击化学/偶联型（`Azide`、`Alkyne`、`Maleimide`、`DBCO`）经羧基缩合成酰胺（同羧基型）；离散 PEG 家族 `PEGn` / `mPEGn`（n=1–24）按 `label_families` 通式展开为离散结构，支化 PEG `2armPEGn` / `3armPEGn`（每条臂 n=1–24，大小写不敏感）按 `branched_label_families` 展开为 2/3 条羧基臂（`PEG`/`mPEG` 未写聚合度、`2armPEG` 未写 n、n 超范围、`4armPEGn` 等未内置臂数或未知标记一律拒绝，不猜测聚合度/连接臂/支化结构）。N 端/侧链位点冲突、前缀不符、修饰残基均拒绝；已用于内酰胺或保护形式占据的位点不能标记；`--label NAME`（未写 `@SITE`）只记「未指定连接位点，未体现」；可用 `--overlay` 追加未内置标记（只增不改、标注未经内置核验，见「用户自定义模板 overlay」） |
| `--protected KEY` | `none`（默认）；17 种形式：`fmoc-tbu`、`fmoc-tbu-pmc`、`fmoc-tbu-acm`、`fmoc-tbu-mtt`、`fmoc-tbu-alloc`、`fmoc-tbu-ivdde`、`fmoc-tbu-dde`、`fmoc-tbu-mob`、`fmoc-tbu-stbu`、`fmoc-tbu-mmt`、`fmoc-tbu-bom`、`fmoc-tbu-mts`、`fmoc-tbu-mtr`、`boc-bzl`、`boc-bzl-nitro`、`boc-bzl-z`、`boc-bzl-mob` | 绘制 SPPS 保护前体（N 端保护 + 侧链保护）；N 端修饰、头尾成环、二硫键、订书肽、二芳基醚、侧链内酰胺、位点标记、金属螯合、盐形式、侧链修饰残基、三唑环化、硫醚环化均与保护形式冲突并拒绝；允许 C 端修饰；可与 `--resin` 组合（树脂结合态为共价连接子修饰）；未知保护形式拒绝；可用 `--overlay` 追加自定义保护形式（`variant_of` + `overrides`，见「用户自定义模板 overlay」） |
| `--protect TARGET=GROUP` | 可重复；`TARGET` 为残基类型（`K`/`C`/`H`/`R`/`Orn`/`D-K`/`D-Lys` 等）或位点（`K3`/`3`），`GROUP` 为已内置 26 个保护基之一（或 `--overlay` 定义的 `protecting_groups` 自定义保护基） | 在 `--protected` 基础形式上逐位点覆盖保护基（如 `--protect K=Mtt`、`--protect K3=Alloc`）；无 `--protected` 基础形式、保护形式未内置、格式/目标/组未知、位点越界、前缀不符、残基带额外修饰、保护基不适用于该位点/残基类型、位点重复均拒绝；未指定的残基维持基础形式；正交性与脱除条件未验证（报告注明） |
| `--protect-list` | 只读开关（可配 `--protected`；`depict --protect-list --json` 输出 JSON；`analyze` 侧无 `--json`，只打印文本） | 只列出序列各位点的基础保护基与可用 `--protect` 保护基及写法示例（按残基类型 / 按位点），不渲染、不落盘、不应用任何覆盖；`--protected` 未内置时同样拒绝（退出码 2）；`analyze --protect-list` 不创建输出目录；可配 `--overlay` 一并列出 overlay 定义的自定义保护基/保护形式 |
| `--metal ELEMENT[@TARGET]` | 可重复；`ELEMENT` 为内置 13 种金属之一（Ga、In、Lu、Y、Gd、Sm、Eu、Tb、Ho、Yb、Ac、Sc、Cu），可带核素前缀写成 `<质量数><元素符号>`（如 `68Ga@K1`、`177Lu@DOTA@N`、`64Cu@N`），或 `--overlay` 定义的 `chelation_metals` 自定义金属（`charge` 为自述）；`TARGET` 可为 `DOTA@K1` / `EDTA@K1` / `K1` / `1` / `DOTA` / `NOTA@N` 等 | 仅绑定到已通过 `--label DOTA/NOTA/TETA/EDTA/NTA` 连接的标记；按 3 价（Cu 为 2 价）金属与配体给体形成配位键（叔胺 `N→M` 与去质子化羧基 `O→M`），并脱去 `chelators` 表规定的游离羧基质子（DOTA 4N+3O、NOTA 3N+2O、TETA 4N+3O、EDTA 2N+3O、NTA 1N+2O），形式电荷 = 金属价态 − 去质子化羧基数（如 Ga-DOTA 为 0、Cu-DOTA 为 −1、Ga-NOTA 为 +1、Ga-EDTA 为 0、Ga-NTA 为 +1、Cu-EDTA 为 −1）；同位素写法用 `SetIsotope` 按核素质量修正**仅精确质量**（分子式不体现同位素；未收录核素如 `300Ga`、写法错误如 `0Ga`/`Ga68`、未内置金属如 `89Zr` 拒绝）；可配合 `--axial-water N`（每个金属中心显式 N 个水配体）与 `--counterion NAME:COUNT`（按净形式电荷配平，见下两行）；无螯合剂标记、未知金属、无匹配标记、多候选未指定目标、标记已结合其他金属、与 `--salt` 组合、保护形式均拒绝；默认不指定配位几何、轴向水、第二配位层、抗衡离子或同位素；金属脱除条件/正交性元数据默认未核实（列入「待验证」）；**金属螯合物不生成三维构象**（`--conformer-3d`/`--sdf` 返回未生成并说明原因） |
| `--salt NAME:COUNT` | 可重复；`NAME` 为 `tfa`、`acetate`、`formate`、`hcl`、`mesylate`、`tosylate`、`phosphate`、`sulfate`、`citrate`、`succinate`、`maleate`、`oxalate`，`COUNT` 为 1–20 的整数（`NAME` 亦可为 `--overlay` 定义的 `salts`） | 按中性化学计量加合物（肽·COUNT 酸）绘制，SMILES 多组分并列；配合 `--protonate` 时按一元酸显式给出质子转移（见 `--protonate` 行）；未写计量、计量超范围/非正整数、未内置盐/反离子（含碱金属/碱土金属盐 Na/K/Ca/Mg）、保护形式、与 `--metal` 组合均拒绝；未配合 `--protonate` 时不指定质子转移/质子化位点或离子对（多元酸质子化程度未指定），实际盐组成依赖 pH、纯化与冻干条件 |
| `--axial-water N` | 0–4 整数（默认 0）；每个金属螯合中心显式加入的水分子配体数 | 须配合 `--metal`；对每个金属中心经 `O→M` 配位键加入 N 个水（水 O 显式带 2 H，每个中心净增 N×H2O，计入分子式/精确质量与沿金属说明），说明写明「水分子数目由使用者给出，非内置结论」，不推断实际配位数/配位几何/水分子取向/质子交换或第二配位层；无 `--metal`、超范围（<0 或 >4）、非整数、与 `--salt` 组合拒绝 |
| `--counterion NAME:COUNT` | 可重复；`NAME` 为 `cl`、`br`、`tfa`、`acetate`、`formate`、`mesylate`、`tosylate`（电荷 −1）或 `na`、`k`（电荷 +1）；`COUNT` 为 1–20 的整数（`--overlay` 不扩展反离子表） | 仅用于平衡 `--metal` 金属螯合物的净形式电荷（= Σ(金属价态 − 去质子化数)）：要求 Σ(离子电荷×计量) = −净电荷，净电荷为 0 或计量不匹配拒绝并清空；反离子作为独立离子组分与金属螯合物并列绘制（`CombineMols`），分子式/精确质量计入，总形式电荷 0；说明注明不指定离子对、溶剂化、质子化位点或实际溶液物种；无 `--metal`、未知反离子、重复指定同一反离子、缺计量/计量 0 或超范围、大小写重复、与 `--salt` 组合拒绝 |
| `--protonate SITE` | 可重复；`SITE` 为 `N`（N 端 α-氨基）或 `[前缀]位置`（如 `K2`/`2`，仅未修饰 Lys/Orn/Dab/Dap 侧链伯胺） | 显式质子化位点，须配合能提供质子的 `--salt`：按 `_acid_sites` 统计每个酸分子的可去质子化位点数（tfa/acetate/formate/hcl/mesylate/tosylate 各 1、sulfate/succinate/maleate/oxalate 2、citrate 3；phosphate 0 拒绝），按 `--salt` 声明顺序把酸分子的质子分配给各位点（位点 +H、酸 −H，总组成/精确质量与中性加合物相同；图中为 `[NH3+]` 与去质子化酸根 `[O-]`），delta 每位点 `+H（显式质子化 …）`、每盐注明其中几个酸分子提供质子；位点数超过可用酸分子数、盐非一元酸/可去质子化位点不足、位点已修饰或被标记/内酰胺/头尾成环占用、非伯胺、前缀不符、越界、重复均拒绝；无 `--salt` 或未找到有效盐记录拒绝 |
| `--resin NAME` | `wang`、`2-ctc`、`rink-amide`、`sieber`（大小写不敏感）；空或 `none` 表示无 | 绘制 C 端羧基与树脂连接子成键的结合态结构：SMILES 含 1 个载体连接点 `*`（`wang`/`2-ctc` 为羟基型连接子，净增连接子分子式 − H2O；`rink-amide` 为胺型连接子，肽 C 端羧基与连接子芳甲胺成酰胺键并脱去 H2O，同样净增连接子分子式 − H2O；`sieber` 为氧杂蒽型酸敏酰胺连接子，C9 氨基成酰胺、稀 TFA（约 1%）裂解得 C 端酰胺且侧链保护基保留；裂解后 C 端分别为游离羧酸 / 酰胺 / 酰胺）；四者均要求 C 端游离羧酸；允许与保护形式、PEG/标记/二硫键等共价修饰组合；与 C 端修饰、头尾成环、`i-C` 内酰胺、`--salt`/`--metal`/`--counterion`/`--protonate`、`--axial-water` 冲突拒绝；未内置树脂拒绝；**树脂结合态不生成三维构象**；说明注明只表示连接子结构，载体聚合物链/交联度/粒径/载量不绘制，不代表载量/连接效率/残余连接子或裂解条件 |
| `--overlay FILE` | 本地 YAML 路径（`depict` / `analyze` / `--protect-list`） | 只增不改地追加 `labels` / `salts` / `protecting_groups` / `protected_forms` / `chelators` / `chelation_metals` 自定义模板；每条必填 `source`，一律标注「用户自定义模板，未经内置核验」并仍走分子式/质量/形式电荷闭环校验；与内置同名、缺来源、非法 SMILES/电荷/字段、坏引用/循环、无同名标记的 chelator、非金属等一律拒绝（退出码 2）；详见「用户自定义模板 overlay」 |
| `--conformer-3d` / `depict --sdf FILE` | — | 生成单一三维构象（SDF）；`analyze --conformer-3d` 把元数据写进 JSON/Markdown 并落盘 SDF；见下「三维构象」 |
| `--conformer-ensemble N` | 1–20 整数（默认 1） | 三维构象系综：N>1 时自动隐含 `--conformer-3d`；ETKDGv3 嵌入 N 个构象 → MMFF94（回退 UFF）逐个优化 → 按重原子对齐 RMSD（不含对称等价原子重排）≥ 0.5 Å 贪心去重；SDF 每条保留构象一条记录（标题含序号与能量）。超范围拒绝（退出码 2）；属有限采样，见下「三维构象」 |

组合示例：`--cyclization head-to-tail --disulfide 1-3 --lactam 4-5 --label Biotin@K6`（要求对应位点确实匹配）一次装配全部结构变化并各自做闭环校验；其它组合如 `--label DOTA@K4 --metal Ga@DOTA@K4`、`--salt tfa:2`、`--staple 2-6`、`--diaryl-ether 2-7`、`--cyclization disulfide --lactam N-2 --label NOTA@K4 --metal Ga@NOTA@K4`（要求对应位点确实匹配且互不冲突）均按显式给出装配；方向5 组合如 `--label NOTA@K4 --metal 68Ga@NOTA@K4 --axial-water 2 --counterion cl:1`、`--salt tfa:1 --protonate N`、`--protected fmoc-tbu --resin wang`、`--label 2armPEG1@N --resin wang` 亦按显式给出装配；任一选项不合法、冲突或互斥（如 `--protect` 无基础保护形式、`--salt` 与 `--metal` 同用、未脱保护的订书肽/二芳基醚/金属/盐、树脂结合态与盐/金属/反离子/质子化/轴向水同用）都会整体拒绝，并一次性列出所有未解析项。

### 保护形式（SPPS 保护前体：4 种基础策略 + 13 种变体 + `--protect` 覆盖）

- `fmoc-tbu`：N 端 Fmoc 前缀 `O=C(OCC1c2ccccc2-c2ccccc21)`；侧链保护按残基：Asp/Glu→OtBu、Ser/Thr/Tyr→tBu、Lys/Orn/Dab/Dap→Boc、Cys→Trt、Arg→Pbf、Asn/Gln/His→Trt、Trp→Boc；其余残基（Gly/Ala/Val/Leu/Ile/Met/Phe/Pro 及 Aib/Abu/Nva/Nle/Tle/Sar/β-Ala/Cha/Nal/Bpa/Pip/Tic/Hyp/5-Ava/Ahx）不保护。
- `fmoc-tbu-pmc`：相对 `fmoc-tbu` 仅 Arg→Pmc（2,2,5,7,8-五甲基色满-6-磺酰基，色满环 5,7,8-三甲基 + 2,2-二甲基，磺酰基在 6 位；净增量 C14H18O3S，比 Pbf 多一个环碳），其余保护单元与 `fmoc-tbu` 相同；说明中提示 Pmc 在 TFA 条件下可向 Trp 等位点转移磺酰基（见机理库 `arg_sulfonyl_transfer` 条目），具体风险需结合序列与清除剂评估。
- `fmoc-tbu-acm`：相对 `fmoc-tbu` 仅 Cys→Acm（乙酰氨甲基，-S-CH2-NH-C(=O)CH3，净增量 C3H5NO；对 TFA 稳定，可经碘氧化或银盐/汞盐等条件正交脱除，常用于定向二硫键），其余保护单元（含 Arg→Pbf、His→Trt）与 `fmoc-tbu` 相同；本形式中所有 Cys 均按 Acm 保护，不绘制 Cys(Trt) 与 Cys(Acm) 混用。
- `boc-bzl`：N 端 Boc 前缀 `O=C(OC(C)(C)C)`；侧链保护：Asp/Glu→OBzl、Ser/Thr→Bzl、Tyr→2-BrZ、Cys→Acm、Lys/Orn/Dab/Dap→2-ClZ、Arg→Tos、His→DNP（Nτ）、Trp→For；Asn/Gln 侧链不保护；其余残基（Gly/Ala/Val/Leu/Ile/Met/Phe/Pro 及 Aib/Abu/Nva/Nle/Tle/Sar/β-Ala/Cha/Nal/Bpa/Pip/Tic/Hyp/5-Ava/Ahx）不保护。说明中提示：卤代苄基型保护（2-BrZ / 2-ClZ）用于抑制酸解时苄基碳正离子对富电子侧链的烷基化；Cys(Acm) 对 TFA/HF 稳定、His(DNP) 对 TFA/HF 稳定；两者均需另行正交脱除。
- `fmoc-tbu` 的 10 个变体（其余保护单元均同 `fmoc-tbu`）：`fmoc-tbu-mtt`（Lys/Orn/Dab/Dap→Mtt，4-甲基三苯甲基）、`fmoc-tbu-alloc`（Lys/Orn/Dab/Dap→Alloc，烯丙氧羰基）、`fmoc-tbu-ivdde`（Lys/Orn/Dab/Dap→ivDde）、`fmoc-tbu-dde`（Lys/Orn/Dab/Dap→Dde）、`fmoc-tbu-mob`（Cys→Mob，4-甲氧基苄基）、`fmoc-tbu-stbu`（Cys→StBu，叔丁硫基，与巯基形成二硫键；PubChem CID 16213190 / 121758，净增量 C4H8S）、`fmoc-tbu-mmt`（Cys→Mmt，4-甲氧基三苯甲基，弱酸可脱除；PubChem CID 10995693，净增量 C20H16O）、`fmoc-tbu-bom`（His→Bom，苄氧甲基）、`fmoc-tbu-mts`（Arg→Mts，均三甲苯磺酰基）、`fmoc-tbu-mtr`（Arg→Mtr，4-甲氧基-2,3,6-三甲基苯磺酰基）。
- `boc-bzl` 的 3 个变体（其余保护单元均同 `boc-bzl`）：`boc-bzl-nitro`（Arg→NO2，硝基胍，净增量 H-1NO2，按 N⁺/O⁻ 电荷分离式绘制）、`boc-bzl-z`（Lys→Z，苄氧羰基；Orn/Dab/Dap 仍为 2-ClZ）、`boc-bzl-mob`（Cys→Mob）。
- 共 26 个内置保护基单元（`2-BrZ、2-ClZ、Acm、Alloc、Boc、Bom、Bzl、DNP、Dde、For、Mmt、Mob、Mtr、Mts、Mtt、NO2、OBzl、OtBu、Pbf、Pmc、StBu、Tos、Trt、Z、ivDde、tBu`），每个保护基的净增量分子式都参与闭环校验并注明来源/脱除条件提示。`--protect TARGET=GROUP` 在 `--protected` 基础形式上按残基类型（如 `K=Mtt`，覆盖全部同类型残基）或单位点（如 `K3=Alloc`）逐项覆盖；覆盖后的结构形式名称与净增量写入报告。未给出 `--protected` 基础形式、`--protected none` 下覆盖、格式错误、目标/保护基未内置、位点越界、前缀与残基不符、残基带额外修饰、保护基不适用于该位点残基类型（如 `OtBu` 用于 K、`Mtt` 用于 C）、同位点重复指定均拒绝；未指定残基维持基础形式。说明中注明覆盖所用保护基只是结构模板，正交性与脱除条件未验证。
- 所有形式的说明里明确：仅表示保护前体结构（非最终产物）；脱保护后的产物结构用 `--protected none`；His 侧链按 Nτ-Trt / Nτ-DNP / Nτ-Bom 画法，未体现 Nπ 区域异构体；Pmc/Pbf/Mts/Mtr 按现有胍基/色满画法约定。
- 报告渲染方式注明结构形式为保护形式（含变体名与覆盖明细）；一致性校验把「第 1 节线性前体档案 + N 端保护基 + 各残基保护基净增量（含覆盖）」与成图分子式/质量比对。

### 三维构象（SDF）

- 仅在 `depict --sdf FILE` 或 `--conformer-3d`、`--conformer-ensemble N`（N>1）、`analyze --conformer-3d`、`analyze --conformer-ensemble N` 时生成；由 RDKit `ETKDGv3`（固定随机种子 `0xF00D`，开启大环扭转偏好，失败时回退随机坐标再嵌入）加氢嵌入，再用 MMFF94 优化（力场不可用时回退 UFF，并如实记录方法），输出 V2000 SDF；元数据含 `status / method / seed / energy_kcal_mol / atoms / note / blocked`（系综另含 `ensemble`）。
- **金属螯合物禁用三维构象**（`blocked: true`）：分子含允许非金属元素集合（H/B/C/N/O/F/Si/P/S/Cl/Se/Br/I）以外的原子（如 Ga、Cu）时，直接返回「未生成」并写明原因——RDKit ETKDG/MMFF94/UFF 对金属配位键（dative）的嵌入与优化不代表真实配位几何（配位数、键长、轴向水/第二配位层均未建模），需三维结构请参考实验晶体结构（如 CSD）或专门的量子化学/配位力场计算；`depict --sdf` 在此时拒绝写文件（退出码 2），`--conformer-3d --json` 返回 0 且 `conformer.status=未生成`、`blocked=true`；报告 1.1 节写「三维构象：未生成。金属螯合物不生成三维构象…」，不落盘 `structure_3d.sdf`。
- **树脂结合态禁用三维构象**（`blocked: true`）：分子含载体连接点 `*`（原子序数 0，先于金属检测阻断）时直接返回「未生成」并写明原因——载体聚合物链/交联结构未建模，RDKit ETKDG/MMFF94/UFF 无法对载体连接点嵌入或优化，需三维结构请参考实验结构或专门的聚合物/界面建模；`depict --resin ... --sdf` 同样拒绝写文件（退出码 2），`--conformer-3d --json` 返回 0 且 `blocked=true`，系综请求保留 `kept=0`；报告写「三维构象：未生成。树脂结合态不生成三维构象…」，不落盘 `structure_3d.sdf`。
- 构象系综（`--conformer-ensemble N`，1 < N ≤ 20）：`EmbedMultipleConfs` 嵌入 N 个构象（实际嵌入数可能少于请求数，如实记录），逐个力场优化后按能量升序、以重原子对齐 RMSD ≥ 0.5 Å 贪心去重（`GetConformerRMS`，不含对称等价原子重排）；SDF 每条保留构象一条记录（标题 `<序列> conf k/K E=… kcal/mol`），`energy_kcal_mol` 记保留构象的最低能量；`ensemble` 字段：`requested / embedded / kept / rmsd_threshold_angstrom / energies_kcal_mol / energy_max_kcal_mol`。注中明确：请求/嵌入/去重保留数、能量区间、未收敛数（若有），以及「有限采样，未做穷举搜索或 Boltzmann 加权，不代表真实溶液构象分布」。
- 明确定位：默认**单一低能构象**，不代表构象系综、不保证全局最小、不代表真实溶液构象；系综模式也只是有限采样 + RMSD 去重，未做构象聚类、Boltzmann 加权或自由能计算。跨版本 RDKit 结果可能不同（种子固定只保证同环境可复现）。
- 嵌入或优化失败时状态为「未生成」并写明原因（不抛异常、不影响二维渲染；系综全部嵌入失败时 `embedded`/`kept` 为 0）；`depict --sdf` 在未生成时拒绝写文件（退出码 2），不伪造结构。

### 不猜测结构：会拒绝的输入

只要序列里有一处没有内置模板或无法唯一确定结构，就整体拒绝（`DepictionError`，CLI 退出码 2，不写文件），并逐项列出位置与原因：

| 输入情形 | 示例 | 原因摘要 |
| --- | --- | --- |
| `[Formula:...]` 残基 / 修饰（无论 `X[...]` 还是天然残基） | `GX[Formula:C4H7NO]`、`S[Formula:HO3P]G` | 仅有元素组成，不含连接方式与立体化学，不猜结构 |
| 未内置的侧链修饰 / 多个侧链修饰 | `M[Trioxidation]G`、`M[Oxidation][Methyl]G` | 未内置侧链修饰 / 多个修饰 |
| 别名或非天然残基再叠修饰 | `X[Aib][Oxidation]G` | 别名模板带额外修饰 |
| 未内置或多个 N/C 端修饰 | `[Dimethyl]-G`、`[Trimethyl]-G`、`[trifluoro]-G`、`[Acetyl][Methyl]-G` | 未内置 N 端修饰 / N 端有多个修饰 |
| 多个未解析位置 | `GX[Formula:C4H7NO]M[Trioxidation]` | 一次性列出位置 2、3 |
| 结构选项不合法/冲突（二硫键/内酰胺/标记/保护形式） | `--disulfide 1-2`（位置 2 非 Cys）、`[Acetyl]-GA --cyclization head-to-tail`、`KE --lactam 1-2 --protected fmoc-tbu`、`--protected boc`、`--conformer-ensemble 0` / `21` | 逐项给出冲突/未内置原因（系综数量须为 1–20 的整数）；未写 `@SITE` 的 `--label` 只记说明不拒绝 |
| 标记/偶联物定义不唯一或未内置 | `--label PEG@N`、`--label mPEG@N`、`--label PEG0@N`、`--label PEG25@N`、`--label UnknownDye@N` | 裸 `PEG`/`mPEG` 未写明离散聚合度（须用 `PEGn`/`mPEGn`，n=1–24）；n 超范围或未内置标记只拒绝，不猜测聚合度/连接臂/结构 |
| 侧链-主链内酰胺两端不匹配 | `KE --lactam N-1`、`KE --lactam 2-C`、`KE --lactam N-C`、`KE --lactam N-N`、`KE --cyclization head-to-tail --lactam 1-C`、`KE --lactam N-2 --label Biotin@N` | `N-j` 要求 j 为未修饰 Asp/Glu、`i-C` 要求 i 为未修饰 Lys/Orn/Dab/Dap；`N-C` 提示改用头尾成环；主链端基/侧链官能团只成键一次，已用于成键的端基不能连标记 |
| 订书肽/二芳基醚不匹配 | `GGA --staple 1-3`、`X[S5]X[S5] --staple 1-1`、`X[S5]X[R8] --staple 1-2 --protected fmoc-tbu`、`YY --diaryl-ether 1-2`、`X[3-I-Tyr]Y --diaryl-ether 1-2 --protected fmoc-tbu` | 订书肽仅未修饰 `S5`/`R8`（写作 `X[S5]`/`X[R8]`）、二芳基醚仅未修饰 `3-I-Tyr` 与 `Tyr`（`X[3-I-Tyr]`/`Y`）、均须脱保护；不猜测其他烯烃成环或区域异构 |
| 金属螯合/盐形式不合法 | `K --metal Ga`（无 DOTA/NOTA/TETA/EDTA/NTA 标记）、`K --label DOTA@K1 --metal Al`、`KK --label EDTA@K1 --metal Ga@K2`（目标不匹配）、`K --label NTA@K1 --metal Ga@NTA@K1 --metal Cu@NTA@K1`（重复结合）、`K --label DOTA@N --label EDTA@K1 --metal Ga`（多候选未指定目标）、`K --label DOTA@K1 --metal Ga --salt tfa:1`、`K --salt tfa`、`K --salt lactate:1`、`K --salt nacl:1` | 金属只绑定已连接的 DOTA/NOTA/TETA/EDTA/NTA，仅内置 Ga/In/Lu/Y/Gd/Sm/Eu/Tb/Ho/Yb/Ac/Sc（3 价）与 Cu（2 价）；盐须显式计量 1–20，仅 tfa/acetate/formate/hcl/mesylate/tosylate/phosphate/sulfate/citrate/succinate/maleate/oxalate（碱金属/碱土金属盐未内置），且不与金属组合 |
| 三唑/硫醚环化不匹配 | `KA --triazole N-2`（位点 2 无标记）、`KK --label Azide@N --label Biotin@K1 --triazole N-1`（标记非 Azide/Alkyne）、`KK --label Azide@N --label Azide@K1 --triazole N-1`（同类标记）、`KA --label Maleimide@K1 --thioether 1-2`（2 非 Cys）、`CC --thioether 1-2`（无 Maleimide 标记）、`KC --thioether N-2`（N 端无 Maleimide）、`KCC --label Maleimide@K1 --disulfide 2-3 --thioether 1-2`（Cys 已用于二硫键）、保护形式 + 环化标记 | `--triazole` 仅接受 Azide+Alkyne 标记位点（顺序任意、每个标记只反应一次）；`--thioether` 仅接受 Maleimide 标记位点 + 未修饰 Cys（含 D-Cys，顺序任意、Cys 与标记各只成键一次，Cys 不可已用于二硫键）；均须脱保护，不猜测配对 |
| `--protect` 覆盖不合法 | `K --protect K=Mtt`（无基础保护形式）、`K --protected fmoc-tbu --protect K=Foo`、`KC --protected fmoc-tbu --protect C=Mtt`、`K --protected fmoc-tbu --protect K3=Alloc`、`K --protected fmoc-tbu --protect R=Mts`（前缀不符） | 覆盖保护基必须指定基础 `--protected`；保护基未内置、不适用于该残基类型、位点越界/前缀不符/残基带额外修饰/同位点重复均拒绝，不猜测保护基位置 |
| 方向5 选项不合法（支化 PEG / 核素金属 / 轴向水 / 反离子 / 显式质子化 / 树脂） | `--label 2armPEG0@N`、`--label 2armPEG25@N`、`--label 4armPEG1@N`、`--label 2armPEG@N`、`--metal 0Ga@K1` / `Ga68@K1` / `300Ga@K1` / `89Zr@K1`、`--metal Ga@DOTA@K1 --axial-water 5`、`--axial-water 1`（无 `--metal`）、`--metal Ga@DOTA@N --counterion cl:1`（净电荷 0）、`--metal In@NOTA@N --counterion cl:2`（电荷不匹配）、`--counterion cl:1`（无 `--metal`）、`--salt tfa:1 --protonate N`（`GK` 合法；`--protonate` 无盐、`--salt phosphate:1 --protonate N`、位点数超可用酸分子数、位点非伯胺/越界/重复均拒绝）、`--resin foo`、`GK-[Amidated] --resin wang`（C 端非游离羧酸）、`--resin wang --cyclization head-to-tail`、`--resin wang --salt tfa:1`、`--resin wang --metal Ga@DOTA@N`、`--resin wang --axial-water 1` | 支化 PEG 只内置 `2armPEGn`/`3armPEGn`，每条臂 n=1–24 且须写出；核素写法为 `<质量数><元素符号>`（正整数），核素质量须 RDKit 收录，未内置金属拒绝；`--axial-water` 仅 0–4 整数且须配合 `--metal`；`--counterion` 须配合 `--metal`、仅内置 `cl`/`br`/`tfa`/`acetate`/`formate`/`mesylate`/`tosylate`/`na`/`k`、计量 1–20 且 Σ(电荷×计量) 严格等于 −净形式电荷；`--protonate` 仅 N 端 α-氨基或未修饰 Lys/Orn/Dab/Dap 侧链伯胺，且须配合能提供质子的一元酸 `--salt`（phosphate 不可提供质子，多元酸可去质子化位点按 1 个质子/位点计数）；`--resin` 仅 `wang`/`2-ctc`/`rink-amide`/`sieber`、要求 C 端游离羧酸，与头尾成环、`i-C` 内酰胺、salts/metals/counterions/protonations/axial-water 冲突；均不猜测结构 |

拒绝时的报错还会附候选清单（只读提示，不改变任何拒绝或绘制规则）：`--protect` 报「序列中 `<GROUP>` 适用位点：…（请写 `--protect K=Mtt` 或 `--protect K1=Mtt`）」「第 N 位 `<残基>` 可用保护基：…」「是否指 Mtt（保护基名区分大小写）」「本序列可覆盖位点：…」及可选保护形式；PEG 报 `PEG1–PEG24` / `mPEG1–mPEG24` 离散写法，支化 PEG 报 `2armPEG1–2armPEG24`、`3armPEG1–3armPEG24` 写法；`--label` 报可用连接位点（`@N`、`@K1` 等，已占用/带修饰位点除外）；`--metal` 报已内置金属及形式电荷、核素写法示例（如 `Ga@DOTA@K1` 或 `68Ga@DOTA@K1`）、可连接标记与示例写法；`--salt` 报内置盐写法示例（如 `tfa:1、acetate:1、formate:1、hcl:1、mesylate:1、tosylate:1、citrate:1` 等 12 种）；`--triazole`/`--thioether` 报可用标记位点与示例配对；`--protonate` 配合非一元酸时报该盐的可去质子化位点数；`--counterion` 报内置反离子清单与示例；`--resin` 报内置树脂候选（`wang`、`2-ctc`、`rink-amide`、`sieber`）。`depict --protect-list` / `analyze --protect-list` 可先只读查看保护基位点候选，不写任何文件。

RDKit 未安装时状态为「未渲染（RDKit 未安装…）」，报告正常生成，不伪造图。

### 只提示、不替人下结论

- 模板里未指定构型的手性中心会在报告中列出警告：`位置 N <标签>：<残基/侧链/端基模板>含 k 个未指定手性中心，图中未指定构型，不代表特定立体异构体`。例如 `Abu`、`Nva`、`Nle`、`Tle`、`Orn`、`Dab`、`Dap`、`Cha`、`Nal`、`Bpa`、`Pip`、`Tic`、`Hyp`（2 个）以及 `M[Oxidation]`（亚砜硫 1 个，另注明 R/S 混合物）；`Aib`、`Sar`、`β-Ala`、`5-Ava`、`Ahx` 无手性中心，不告警。保护形式下这些别名残基仍逐位置告警。
- `N[Deamidated]` 注明按 α-肽键连接的 L-Asp 绘制、未体现 isoAsp 等异构产物；`Q[Deamidated]` 注明按 L-Glu 绘制、未体现 γ-谷氨酰等异构产物；`[Biotin]` 标注与 `Biotin@SITE` 注明按 (+)-生物素 (3aS,4S,6aR) 绘制、经生物素羧基形成酰胺键；`5-FAM`/`6-FAM`/`FITC` 标注 PubChem CID、闭环内酯式与未展开开环/内酯互变异构，`FITC` 另注明经异硫氰酸酯与伯胺加成形成硫脲键（不脱去小分子）；`Cy5` 标注 PubChem CID 17758493、sulfo-Cy5 内盐（N⁺/O⁻）、不含 NHS 离去基/Cl⁻ 抗衡离子或厂商连接臂差异；`Cy3`/`Cy7` 同样标注 PubChem CID（126969904 / 92134856）、sulfo-Cy 内盐与未收录变体；`AMCA`（CID 129367）、`Mca`（CID 342221）、`Abz`（CID 227）、`5-TAMRA`/`6-TAMRA`（CID 2762602 / 2762604，按闭环内酯式绘制并注明未展开开环两性离子/内酯互变异构、位置异构）标注 PubChem CID、分子式与单同位素质量；`Azide`（3-叠氮丙酸）、`Alkyne`（4-戊炔酸）、`Maleimide`（6-马来酰亚胺己酸）、`DBCO`（DBCO acid）标注 PubChem CID 与所保留连接基团（叠氮/端炔/马来酰亚胺/环辛炔），注明不含 NHS 酯或其他连接臂变体、未表示点击/巯基加成/水解产物；`PEGn`/`mPEGn` 注明通式、n 的含义（通式重复单元数，不等同于厂商 PEGn 命名）、参考 PubChem CID 与「支化/多臂/其他连接臂或端基 PEG 拒绝绘制（支化 `2armPEGn`/`3armPEGn` 按 `branched_label_families` 另有通式，其余臂数/支化结构仍拒绝）」；`2armPEGn`/`3armPEGn` 注明支化通式、每条臂 n 的含义、核心羧基经其一酰胺化、其余臂端保留游离羧基；`DOTA`/`NOTA`/`EDTA`/`NTA`/`TETA` 标注 PubChem CID、羧基对称等价与其余游离羧基数，并注明不体现金属离子配位/螯合（如 ⁶⁸Ga、¹⁷⁷Lu、Gd）与盐形式，需显式 `--metal` 才绑定金属、未给出时只画游离配体；`S5`/`R8` 注明模板仅表示其游离氨基酸结构，不指定 E/Z 立体化学、不判断间距是否适配；`3-I-Tyr` 注明邻碘酚经 Ullmann 型偶联脱去 HI 形成 C–O 键，不推断其他区域异构/副反应或反应条件；三唑环化注明 CuAAC 型 1,4-二取代 1,2,3-三唑、成键原子、原子守恒无小分子脱去、只表示 1,4-产物且不表示 1,5-异构体/催化条件/立体化学；硫醚环化注明 Cys 巯基对马来酰亚胺双键的 Michael 加成、成键原子、H 转移至另一烯碳、原子守恒无小分子脱去、产物手性碳构型未指定且不表示水解/开环或反应条件；保护基变体与 `--protect` 覆盖注明保护基画法约定与「脱除条件需验证」（StBu/Mmt 元数据默认未核实 → 列入「待验证」）；金属螯合注明给体数/去质子化数；未显式声明时不指定配位几何、轴向水、抗衡离子或同位素；同位素金属说明给出核素质量、最常见同位素及其差值（仅精确质量修正）；轴向水说明「水分子数目由使用者给出，非内置结论」、共几个金属中心/几个 H2O、不推断实际配位数/配位几何/水分子取向/质子交换或第二配位层；反离子说明给出的总形式电荷与 Σ(反离子电荷×计量)、不指定离子对/溶剂化/质子化位点或实际溶液物种；盐形式未配合 `--protonate` 时注明按中性计量加合物绘制、不指定质子转移位点/离子对及实际盐组成依赖条件（多元酸质子化程度未指定），配合 `--protonate` 时注明每位点质子化与哪些酸分子提供质子（未用于质子化的盐仍按中性加合物说明）；树脂结合态说明连接子名称/描述、净增分子式、`*` 为聚合物载体连接点（载体聚合物链/交联度/粒径/载量不绘制）、裂解后 C 端形式、仅表示连接子结构、模板来源与不表示载量/连接效率/残余连接子或裂解条件。
- 每个结构变化都在「说明」里写明位置与键型（例如「二硫键：第 1 位 C — 第 3 位 C（S–S 键，脱去 2 H）」）；报告「渲染方式」写明结构形式（`线性前体` 时仍写「仅线性前体结构」）。

### 报告与落盘

- `analyze` 自动生成二维结构式：Markdown 第 1 节末尾为 `### 1.1 二维结构式（<结构形式>）`（线性前体 / 头尾成环 / 线性前体 + 二硫键 + 侧链内酰胺 + 侧链-主链内酰胺 + 订书肽 + 二芳基醚 + 三唑环化 + 硫醚环化 + 标记/偶联物 + 金属螯合 + 轴向水 + 反离子 / Fmoc/tBu、Fmoc/tBu-Pmc、Fmoc/tBu-Cys(Acm)、Boc/Bzl 等 17 种保护形式（变体与 `--protect` 覆盖写入形式名）/ 盐形式 / 显式质子化 / 树脂结合态 等；图、渲染方式、一致性校验、规范 SMILES、非零时增加 `- 形式电荷：{+d/-d}`、说明、警告、已核实元数据（人工文献核实并签署，作为结论）/ 待验证（保护基/金属元数据的脱除条件与正交性未经人工核实，附核实签署方式提示）；有结构变化时一致性校验注明「第 1 节线性前体档案 + 结构变化（…）」，并声明第 1 节序列档案为输入线性序列的组成）；使用 `--overlay` 时「渲染方式」追加「含 overlay 自定义模板（未经内置核验）」，并单列「模板 overlay：`file`（名称 name，版本 version）」与「用户自定义模板（未经内置核验）」及来源（未用到其中模板时写明「本次未使用 overlay 中的自定义模板；结构式仅由内置模板绘制」）；无法渲染时写「二维结构式：未渲染」+ 位置/原因清单，不生成图。`--conformer-3d` 时追加「三维构象：已生成（方法、原子数、能量、种子）」、SDF 链接与「单一低能构象」注；`--conformer-ensemble N`（N>1）时方法注明「构象系综」、能量记为「最低能量」，并在注中写明请求/嵌入/保留数、能量区间与「有限采样，未做穷举搜索或 Boltzmann 加权」。
- 落盘时写 `reports/<slug>/assets/v{N}/structure.svg`（N 为报告版本号；及可选 `assets/v{N}/structure_3d.sdf`），Markdown 用相对路径引用（按版本隔离，不覆盖旧版本资产）；JSON 顶层 `structure` 块字段：`status / proforma / length / hill_formula / mono_mass / avg_mass / smiles / formal_charge / template_version / source / reason / unresolved / warnings / notes / form / formula_delta / conformer / file / sdf_file / metadata / to_verify / overlay / custom_templates`，其中 `overlay` 为 `{file, name, version}` 或 null、`custom_templates` 为实际用到的 `[{kind, key, source}]`，不含 SVG 与 SDF 正文。`--stdout` 模式不写文件，Markdown 注明「已生成但未落盘」。
- `depict --json` 输出同样的元数据（`form / formula_delta / formal_charge / conformer / metadata / to_verify / overlay / custom_templates / width / height / svg_file / png_file / sdf_file`，不含 SVG/SDF 正文）；`depict --sdf` 未同时给 `--svg/--png/--json` 时打印文本摘要（含 SDF 路径与三维构象状态）；文本摘要同样输出「已核实元数据（作为结论）」与「待验证」两段，并在使用 overlay 时显示「模板overlay：…」与「自定义模板（未经内置核验）：…」；`--protect-list --json` 增加 `overlay / custom_groups / custom_protected_forms`，文本列出 overlay 及自定义保护基/保护形式。
- 模板核对顺带修复了 `rules/blocks.yaml` 中 Cha 的 SMILES（原写法实为环己基甘氨酸，比 Cha 少一个 CH₂，与残基表 C9H15NO 不符），blocks 规则版本升至 `2026-12-15.1`，并新增回归测试锁定别名游离酸质量与残基表一致。

### 边界

- 结构变化只在**显式给出**且模板支持时才绘制：
  - 环化/成键：头尾成环；两个未修饰 Cys（含 D-Cys）的二硫键；侧链-侧链内酰胺（Lys/Orn/Dab/Dap × Asp/Glu，含 D 型）；侧链-主链内酰胺（N 端 α-氨基或 C 端 α-羧基 × 侧链羧基/侧链伯胺，即 `--lactam N-j` / `i-C`）；`S5`/`R8` 烃基订书肽（RCM 关环，−C2H4）；`3-I-Tyr` + `Tyr` 二芳基醚（Ullmann 型 C–O 偶联，−HI）；叠氮-炔烃点击环加成（`reactions.triazole`，CuAAC 型 1,4-二取代 1,2,3-三唑，±0）；Cys 巯基-马来酰亚胺 Michael 加成（`reactions.thioether`，硫醚，±0）。
  - 标记/偶联物：21 个静态标记 `Biotin`、`5-FAM`、`6-FAM`、`FITC`、`Cy5`、`Cy3`、`Cy7`、`DOTA`、`NOTA`、`EDTA`、`NTA`、`TETA`、`AMCA`、`Mca`、`Abz`、`5-TAMRA`、`6-TAMRA`、`Azide`、`Alkyne`、`Maleimide`、`DBCO`（羧基型经酰胺键，五个螯合剂经对称等价羧基，FITC 经硫脲键），以及按离散聚合度 n=1–24 展开的 `PEGn` / `mPEGn`、按每条臂 n=1–24 展开的支化 `2armPEGn` / `3armPEGn`（未写 n、n 超范围、未内置臂数或未内置标记拒绝，不猜测聚合度/连接臂）。
  - 保护形式：17 种（4 种基础策略 + 13 种变体：`fmoc-tbu-mtt/alloc/ivdde/dde/mob/stbu/mmt/bom/mts/mtr`、`boc-bzl-nitro/z/mob`），26 个保护基单元；支持 `--protect TARGET=GROUP` 在基础形式上按残基类型/位点覆盖（未指定基础形式、保护基不适用或未内置、位点越界等拒绝）。
  - 金属与盐：`--metal` 仅绑定已连接的 DOTA/NOTA/TETA/EDTA/NTA 标记（13 种内置金属，Ga/In/Lu/Y/Gd/Sm/Eu/Tb/Ho/Yb/Ac/Sc 为 3 价、Cu 为 2 价），可用 `<质量数><元素符号>` 核素写法（如 `68Ga`、`177Lu`、`64Cu`，仅精确质量按核素质量），按 `chelators` 表的给体数（DOTA 4N+3O、NOTA 3N+2O、TETA 4N+3O、EDTA 2N+3O、NTA 1N+2O）脱去游离羧基质子形成配位键并给出形式电荷（脱除条件/正交性/来源未核实，仅列「待验证」；不生成三维构象）；`--axial-water N`（0–4）在每个金属中心显式加入 N 个水配体（净增 N×H2O，不推断配位数/几何/取向）；`--counterion NAME:COUNT` 用 9 种内置反离子（`cl`/`br`/`tfa`/`acetate`/`formate`/`mesylate`/`tosylate` 为 −1，`na`/`k` 为 +1）按净形式电荷严格配平，作为独立离子组分并列绘制；`--salt` 支持 12 种酸加成盐（`tfa`、`acetate`、`formate`、`hcl`、`mesylate`、`tosylate`、`phosphate`、`sulfate`、`citrate`、`succinate`、`maleate`、`oxalate`）且必须显式化学计量 1–20，按中性计量加合物与肽并列绘制；配 `--protonate SITE` 时按一元酸可提供质子数把质子显式转移分配给 N 端或未修饰 Lys/Orn/Dab/Dap 侧链伯胺（`[NH3+]` + 去质子化酸根，净组成与中性加合物相同）。
  - 树脂结合态：`--resin wang|2-ctc|rink-amide|sieber` 在 C 端游离羧基上绘制连接子结构（净增连接子分子式 − H2O，SMILES 含 1 个载体连接点 `*`；`wang`/`2-ctc` 裂解得 C 端游离羧酸，`rink-amide` 裂解得 C 端酰胺，`sieber` 为氧杂蒽型酸敏酰胺树脂、稀 TFA（约 1%）裂解得 C 端酰胺且侧链保护基保留），允许与保护形式/PEG/标记/二硫键等共价修饰组合，与 C 端修饰、头尾成环、`i-C` 内酰胺、盐/金属/反离子/质子化/轴向水冲突；不生成三维构象；只表示连接子结构，不绘制载体聚合物链/交联度/粒径/载量。
  - 仍**不绘制/不猜测**：`depiction.yaml` 未收录的修饰、染料、螯合剂（如 DTPA、DFO 等未收录）、保护基或偶联物；未内置的支化/多臂/其他连接臂或端基/未写聚合度的 PEG（支化仅内置 `2armPEGn`/`3armPEGn`，其余如 `4armPEGn`、支链/星形结构拒绝）；未收录或同一肽中混合的保护策略、未指定目标/位点的保护基；其它环化方式（如光点击 1,5-三唑、Staudinger 结扎、Diels-Alder/反电子需求环加成、其他烯烃成环、其他侧链-主链内酰胺组合以外的成环）；金属螯合物的配位几何与第二配位层始终不指定，轴向水/反离子/核素仅在显式给出时绘制（未给出即不指定，且金属与盐不组合）；盐形式未配合 `--protonate` 时不指定质子转移/质子化位点、离子对或实际组成（碱金属/碱土金属盐未内置，金属螯合物抗衡离子另用 `--counterion`）；树脂结合态仅绘制内置四种连接子（`wang`/`2-ctc`/`rink-amide`/`sieber`），不绘制载体聚合物链/交联度/粒径/载量或其他树脂。这些情况一律拒绝或只记说明，不猜测结构。
- 自定义模板 overlay（`--overlay FILE`）：只增不改地追加 `labels` / `salts` / `protecting_groups` / `protected_forms` / `chelators` / `chelation_metals` 六类模板，每条必填 `source`，一律标注「用户自定义模板，未经内置核验」且 `verified` 恒为 false，不进入「已核实元数据」；仍执行与内置模板相同的分子式/单同位素质量/形式电荷闭环校验（不一致即拒绝并列出所用自定义模板）。overlay 不支持新增残基/别名/侧链修饰/端基修饰/环化反应模板，不支持新建基础保护形式，不能覆盖内置模板或写入 `depiction.yaml`；自定义模板的 SMILES/名称/来源真实性、保护基脱除条件与正交性、金属配位化学均由使用者负责；自定义螯合剂的 N/O 给体数与金属电荷为自述值，仅做结构与算术校验。
- 三维构象仅作展示：默认单一 ETKDGv3 + MMFF94/UFF 低能构象；`--conformer-ensemble N` 为有限采样的多构象并按重原子对齐 RMSD（0.5 Å，不含对称等价原子重排）去重，未做穷举搜索、构象聚类、Boltzmann 加权或自由能计算，不代表真实溶液构象分布；保护形式的三维构象同样按规则生成但力场参数不保证对非标准保护基最优（能量字段仅记录所选力场计算值）；**金属螯合物与树脂结合态不生成三维构象**（RDKit dative 键嵌入不代表真实配位几何；树脂载体连接点 `*` 无参数，需三维结构请参考实验晶体结构或专门计算/聚合物建模）。
- 保护基/金属的脱除条件与正交性属证据元数据：内置模板默认全部未核实，报告只把 `verified: true` 且签署人/日期/来源齐全的条目写成结论，其余列「待验证」；本工具不代为核实，也不把「内置候选描述」当结论；人工需完成一轮文献核实后通过 `annotate --target protecting_group|chelation_metal --field verified ...` 签署（或修订 `depiction.yaml` 并填写 sources/verified_by/verified_on）。
- `[Formula:...]` 序列仍不能整肽绘制（元素组成不足以还原结构）；`depiction.yaml` 未收录的修饰（含 overlay 也不支持的残基/侧链修饰/端基修饰/环化反应）一律拒绝而非近似绘制。结构与新选项不参与分子量/电荷等第 1–4 节计算。
- 布局为 RDKit CoordGen 自动结果，长肽（45 残基级）与多环结构可读但不会自动折成蛇形/多行排布，也未提供手工调整（0.2.13 仍未实现；页面只做等比缩放与横向滚动）。

## 性质预测接入（P1）

`analyze --predictions preds.json` 合入外部模型输出（如 PeptiVerse，Nat Commun 2026，DOI `10.1038/s41467-026-74167-w`，ESM-2/ChemBERTa + 轻量预测器；预印本 DOI `10.64898/2025.12.31.697180` 保留在模型原始输出 `preprint_doi` 字段）。最小契约：

```json
{
  "model": "PeptiVerse (Nat Commun 2026)",
  "generated_at": "2026-12-10",
  "predictions": {
    "solubility": {"value": 0.83, "unit": "probability", "note": "可选"},
    "permeability": {"value": "低"},
    "toxicity": {"value": 0.12, "unit": "probability"}
  }
}
```

合入规则：

- 外部条目以 `model` 来源标注，边界写明「未经本工具验证；适用域以模型文档为准」；
- 与本地启发式同键时，外部模型输出覆盖本地条目；
- 未提供外部输出的模型依赖项（毒性、膜通透性等）一律「未知—待验证」，不生成猜测值；
- 本工具不代替模型推理（`--predictions` 契约保持不变）。

### 本地 PeptiVerse 直连（`--peptiverse`，可选）

`analyze --peptiverse` 通过 `tools/peptiverse_predict.py` 在独立 Python 环境（本机用 `./.peptiverse`，不入库）加载 PeptiVerse 官方 best/basic 权重并推理。只使用官方清单中「无 cuML 依赖」的 6 个模型（Windows 无 cuML SVM/ENET）：

| 性质 | 官方模型 | 类型 | 阈值 |
| --- | --- | --- | --- |
| 溶血性 hemolysis | XGB wt | 分类 | 0.2801 |
| 抗污损 nf | Transformer wt | 分类 | 0.712 |
| 溶解度 solubility | CNN wt | 分类 | 0.377 |
| 膜通透性 permeability | XGB wt | 分类 | 0.4301 |
| 半衰期 halflife | Transformer wt_log | 回归 | — |
| 毒性 toxicity | CNN chemberta（SMILES） | 分类 | 0.49 |

溶血性与膜通透性的官方 best WT 是 cuML SVM（Windows 不可用），本适配器改用 basic 清单的 XGB 并采用 basic 阈值（0.2801 / 0.4301）；其余四项与 best 清单一致。半衰期使用 `transformer_wt_log`（inference.py 依赖模型名含 `log` 做 `expm1` 反变换）。该降级不只写在本节：报告里的模型名带「溶血/膜通透性为 basic XGB 降级」，溶血性与膜通透性两项的 `note` 与 `applicability` 也逐条写明「官方 best 为 cuML SVM（Windows 不可用）→ 本机降级 basic XGB，阈值 0.2801 / 0.4301」（0.2.11 起），其余四项不标注。

配置（环境变量）：

| 变量 | 说明 |
| --- | --- |
| `PEPSYNTH_PEPTIVERSE_PYTHON` | 独立环境 python 路径（如 `<repo>/.peptiverse/python.exe`） |
| `PEPSYNTH_PEPTIVERSE_ROOT` | PeptiVerse 仓库/权重目录（含 `inference.py` 与 `training_classifiers/`；建议纯 ASCII 路径如 `D:/peptiverse`） |
| `PEPSYNTH_PEPTIVERSE_TIMEOUT` | 超时秒数，默认 1800；首次运行需下载 ESM-2 650M ≈2.5GB，网络慢时建议调大 |
| `PEPSYNTH_PEPTIVERSE_WRAPPER` | 包装脚本路径，默认仓库内 `tools/peptiverse_predict.py` |

首次准备（仓库子集约 30MB；ESM-2/ChemBERTa 权重在首次推理时另下载）：

```bash
.peptiverse/python.exe -c "from huggingface_hub import snapshot_download as d; d('ChatterjeeLab/PeptiVerse', local_dir='D:/peptiverse', allow_patterns=['inference.py','tokenizer/**','training_classifiers/hemolysis/xgb_wt/**','training_classifiers/nf/transformer_wt/**','training_classifiers/solubility/cnn_wt/**','training_classifiers/permeability_penetrance/xgb_wt/**','training_classifiers/half_life/transformer_wt_log/**','training_classifiers/toxicity/cnn_chemberta/**'])"
```

行为与边界：

- 仅接受未修饰的标准 20 种 L-氨基酸序列；含修饰/非天然残基/D-构型/特殊端基时状态为「不适用」，不下发模型；
- 结构上下文同样要在适用域内（0.2.11 起）：模型只吃裸序列，环化、保护形式、保护基覆盖、标记、二硫键/内酰胺/订书肽/二芳基醚/三唑/硫醚配对、金属、盐、反离子、质子化、树脂结合态、轴向水这些只存在于 `AnalysisContext` 的结构变化不会体现在输入序列里，因此任一非默认（`cyclization≠none`、`protected≠none`、`resin≠""`、`axial_water≠0` 或上述列表任一非空）即状态「不适用」并列出偏离项，不下发模型；
- 加 `--peptiverse-fallback`（需与 `--peptiverse` 同用）显式降级：非标准序列按母核近似成标准序列，上下文偏离项按「结构上下文已忽略」处理后再推理，输出逐项标注「降级参考—超出模型适用域」、模型名同样带「降级参考」；无法保守映射的一律拒绝；
- 毒性模型输入是 RDKit 从裸序列生成的 SMILES（未计二硫键与修饰），报告中写明；
- 分类输出为概率而非定量值（溶解度概率 ≠ mg/mL，半衰期为 log 反变换相对值）；
- 原始输出存 `out/properties/<slug>/<时间戳>.json` 可追溯；失败只报告状态（未接入/不适用/运行失败），不生成替代数值；
- 报告中的模型条目一律标注「未经本工具验证」，不构成安全或放行结论；
- 首次运行自动从 HuggingFace 下载 ESM-2 650M 与 ChemBERTa-77M；直连不可达时可用 `HF_ENDPOINT=https://hf-mirror.com`，模型缓存默认在用户目录，可用 `HF_HOME` 指向空间充足的分区（如 `D:/hf_cache`）。大文件下载中断时 huggingface_hub 保留 `.incomplete` 并支持续传；网络不稳也可用 `curl -C -` 按 Range 续传后补全缓存。下载完成后可设 `HF_HUB_OFFLINE=1` 离线运行。


### DBAASP 溶血/细胞毒性实验记录（本地表，默认启用）

`data/external/dbaasp/dbaasp_hemolytic_cytotoxic.csv`（DBAASP 官方导出 `peptides-hemolytic-and-cytotoxic-activities.csv`，2026-12 快照：23,692 行 / 14,221 个 Peptide ID）接入性质模块，报告中单列「溶血性（DBAASP 实验记录）」（`hemolysis_dbaasp`），与 `--predictions` / `--peptiverse` 的 `hemolysis` 模型条目并存、互不覆盖。

- 匹配规则：只按未修饰的标准 20 种 L-氨基酸序列**大小写敏感精确匹配** DBAASP `Peptide Sequence` 列；DBAASP 表中含 D-构型小写字母、括号、数字、X 的序列（快照中 6,212 行）不进入索引，也不做模糊匹配；有 `dbaasp_peptides.csv` 时跳过非 Monomer 或序列不一致的条目（快照中 1 行：Multimer「K」）。快照中 17,479 行 / 9,162 条序列进入索引。输入带修饰/非天然残基/端基修饰时状态为「不适用」，不套用裸序列记录。
- 命中（状态「外部数据库」，来源类型 `database`）：只转录原始实验条目——记录条数（红细胞 / 其他细胞分开计数）、Peptide ID、最多 3 条示例（红细胞优先 `50% Hemolysis` 与 `Not active` 条目）及条目名称与 N/C 端修饰（取自 `dbaasp_peptides.csv`，如 `C端酰胺化 AMD`）。**不推算 HC50、不把不同细胞/单位/条件的记录归一化、不给「溶血/不溶血」结论**；完整记录按 Peptide ID 查 DBAASP 原表或本地 CSV。
- 未命中（状态「无记录」）：`未知—待验证（DBAASP 溶血表无该序列记录）`，进入「未接入/待补数据」缺口，不推断为阴性。
- 表文件缺失或不可读（状态「未接入」）：`未知—待验证`，不生成替代数值。
- 边界：DBAASP 序列列不编码环化/二硫键，命中条目的端基与名称取自 `dbaasp_peptides.csv`；输入指定环化（`--cyclization`）时命中条目未必为同一分子，报告中显式标注；仅 DBAASP 单源，未与 Hemolytik 交叉验证（Hemolytik 官方站点 2026-12-15 已不可达，已记为不可用数据源，本地仅有部分快照，见 `data/external/MANIFEST.json`）。

配置（环境变量）：

| 变量 | 说明 |
| --- | --- |
| `PEPSYNTH_DBAASP_HEMOLYTIC_CSV` | 覆盖溶血/细胞毒性表路径（默认 `data/external/dbaasp/dbaasp_hemolytic_cytotoxic.csv`） |
| `PEPSYNTH_DBAASP_PEPTIDES_CSV` | 覆盖条目元数据表路径（默认同目录 `dbaasp_peptides.csv`；缺失时只显示 Peptide ID） |


## 为什么不直接用 peptacular 的性质计算

实测 `peptacular.property.prop.calc_property(..., missing_aa_handling="error")` 遇到非天然残基 `X` **不会报错**，而是用标度均值静默填充。这会让含非天然残基的序列得到一个看起来正常、实则被猜测的数值，违反「不得猜测」原则。因此 `physchem.py` 只取 peptacular 的标度字典，运算自己做；`X` 的处理见上文「非天然残基与环化」一节（D-构型代入、其余排除并标注）。`tests/test_physchem.py` 里有一条用例锁定 peptacular 的这个依赖行为——若它修复了，用例会失败，提醒重新评估。

## 测试

```bash
python -m pytest -q
```

## 已知边界

- 文档中提到的《…复审/修复/签署记录…》为开发过程本地工作底稿，未随公开仓库发布；公开仓库仅保留名称用于追溯。
- 文献要点库（`rules/literature.yaml`，`literature@2027-01-02.1`，35 条）：要点为自写中文摘要 + 结构化条件/范围，**初始全部 `content_reviewed: false`**（由现有规则库 pathway/references 注释回填），报告中标「草稿—待人工核对」，不构成结论；须经 `annotate --target literature --field content_reviewed` 或 `/evidence/` 人工签署后才显示「已人工核对（签署人，日期）」。不摘录原文段落/图表；`anchors` 仅指向 `docs/literature/yang2016_side_reactions_toc.yaml` 作交叉核对。
- 机理库覆盖 10 类特征副反应（2026-12-29 补齐 Asn/Lys/Tyr），并以「全 20 残基特征机理覆盖表」如实登记每个天然氨基酸的特征机理或「无特征侧链副反应」（惰性残基不编造机理）。电子流示意图为**静态预置 SVG**（见上文第 5 项）：绘制依据是 pathway 文本与所列文献，运行时不生成箭头、不提供箭头编辑器；未复核图报告显示「草稿—待人工复核」，复核后在 `mechanisms.yaml` 翻转标记并记录复核人与日期（首批 7 张已于 2026-12-13 复核；第三轮审查 2026-12-17 修正 6 条机理图文后回退为草稿 `reviewed: false`、待人工重新复核，第四轮复审 2026-12-17 修正 aspartimide 开环产物、pyroglutamate 环化条件（Gln/Glu 分写）与 oxidation 文献注释，机理库升至 `mechanisms@2026-12-17.2`；第五轮人工复核 2026-12-17 由 Ian 逐张复核这 6 张并全部通过，签署 `reviewed: true` / `Ian` / `2026-12-17`（仅改签署标记与页脚状态，未改图文，版本不升），diketopiperazine 沿用 2026-12-13 签署；第六轮独立复核 2026-12-17 发现 pyroglutamate、racemization、oxidation、acyl_migration、arg_sulfonyl_transfer 五张图的结构/电子流问题并已修正，机理库升至 `mechanisms@2026-12-17.3`，这 5 张按规则回退为草稿 `reviewed: false`（复核人/日期清空，待人工重新复核），aspartimide 与 diketopiperazine 签署保持不变；第七轮复审 2026-12-18 修正 pyroglutamate 左侧侧链 CH₂ 数（补第二个 CH₂，与右侧五元环一致）并升机理库至 `mechanisms@2026-12-17.4`，该图仍为草稿 `reviewed: false`（复核人/日期为空），其余 6 张签署状态不变；第八轮修复 2026-12-18 按 F-24 把 pyroglutamate 的加成与消除拆为三段（底物 → 四面体中间体 → 产物，②③ 不再同图并列）并升机理库至 `mechanisms@2026-12-17.5`，该图仍为草稿 `reviewed: false`（复核人/日期为空），其余 6 张签署状态不变；第九轮修复 2026-12-19 按 F-25 把 arg_sulfonyl_transfer 的 Trp 修饰位点更正为吲哚 C2（2-位）磺酰化（Trp(2-Pmc) 型 2-磺酰基吲哚、N–H 保留，新增 Haug 2002 文献），按 F-26/F-27 更正 acyl_migration 的 Fischer 1991 注释并新增 Martinez 1979、Carpino 2005，升机理库至 `mechanisms@2026-12-17.6`，这两条仍为草稿 `reviewed: false`（复核人/日期为空），其余 5 张签署状态不变；第十轮复审 2026-12-19 发现 arg_sulfonyl_transfer 吲哚苯环画成四元环，已补 2 个碳顶点扩为苯六元环（吡咯五元环 + 苯六元环稠合）并升机理库至 `mechanisms@2026-12-17.7`，该图仍为草稿 `reviewed: false`（复核人/日期为空），其余 6 张签署状态不变；第十一轮复审 2026-12-20 发现该图吲哚稠合位置/标注错误（苯环共享边位于原标注 C2 紧邻、N 未直连共享碳），已保持骨架与苯环共享边不变、改标注/箭头（N–H→N1 (532,270)、C2→(520,230)、箭头①起点→(520,230)，五元环为 N1–C2–C3–C3a–C7a 正确顺序）并升机理库至 `mechanisms@2026-12-17.8`，该图仍为草稿 `reviewed: false`（复核人/日期为空），其余 6 张签署状态不变；改图须重置标记重新复核。逐张复核项、文献核对表与签署表见 `pepsynth/rules/diagrams/review_checklist.md`，其中文献核对表按本轮指定仍保持「未核对」）；未配置示意图的机理显示「未提供—待人工提供」。这是对需求中「电子流箭头 + 文本解释 + 来源文献」与「不得自动生成看似合理的箭头」两处冲突要求的折中执行。文献已逐条核对 DOI；此前标「PMID 未核实」的 7 条文献与 Carpino 2005 经 PubMed/Europe PMC 检索确认无记录（2026-12-20 复核），统一标注为「无 PMID（PubMed/Europe PMC 检索无记录，2026-12-20 复核）」，不得编造或引用 PMID。 2026-12-20 第十二轮人工复核（Ian）确认 arg_sulfonyl_transfer（覆盖 F-25/F-28/F-29 修正）与 acyl_migration（F-26/F-27 文献注释）通过并签署 reviewed: true / reviewed_by: Ian / reviewed_on: 2026-12-20（仅改签署标记与页脚状态，机理库版本仍 mechanisms@2026-12-17.8）；当前 4 张已复核（aspartimide、diketopiperazine、arg_sulfonyl_transfer、acyl_migration）、3 张草稿（pyroglutamate、racemization、oxidation）。第十三轮复审（2026-12-20）确认 pyroglutamate、oxidation 复核通过，racemization 发现 F-30（箭头①压过 R¹ 标签），已保持箭头①路径不变、将 R¹ 标签下移至键端左下方 (146,252) 并按 0.5 升机理库至 `mechanisms@2026-12-17.9`，三张草稿仍 `reviewed: false`（复核人/日期为空，待人工签署），其余 4 张的签署状态与图文均未改动。 2026-12-20 PMID 复核落地：上述 7 条文献与 Carpino 2005 经 PubMed/Europe PMC 检索确认无记录，mechanisms.yaml / 本 README / review_checklist 的 PMID 标注统一更新为「无 PMID（PubMed/Europe PMC 检索无记录，2026-12-20 复核）」，机理库升至 `mechanisms@2026-12-17.10`（仅文献标注更新，图文与签署状态不变）。 2026-12-20 三张草稿图人工复核签署（Ian）：pyroglutamate、racemization（含 F-30 修复确认）、oxidation 通过并签署 reviewed: true / reviewed_by: Ian / reviewed_on: 2026-12-20（仅改签署标记与页脚状态，机理库版本仍 mechanisms@2026-12-17.10）；2026-12-31 新增三图人工复核签署（Ian）：asn_succinimide、lys_acylation、tyr_acylation 经复核通过并签署 reviewed: true / reviewed_by: Ian / reviewed_on: 2026-12-31（仅改签署标记与页脚状态，机理库版本仍 mechanisms@2026-12-29.1）；至此 10 张图全部已人工复核。
- 砌块规划的保护基映射与评分为启发式；逆合成路线需外部 AiZynthFinder 环境（Python <3.13 + Zenodo 权重），未接入时显式标注；商业可及性始终留给人工。
- 交互结构绘图（Ketcher）只会输出元素组成级 `[Formula:...]`：不保留立体化学与同分异构体信息（有歧义时只警告、列候选），不接受净电荷非零/多组分/同位素/自由基/通配原子结构；`[+质量]` 写法不受 ProForma 解析器支持。绘图前端产物约 30 MB 随仓库分发，页面交互的视觉细节未经截图复核。
- 整肽二维结构式（`depict`）依赖 `rules/depiction.yaml` 的固定模板集合（20 L / 19 D / 21 别名（含 `S5`、`R8`、`3-I-Tyr`）/ 11 侧链修饰 / 9 N 端 / 3 C 端 / 21 标记 Biotin、5-FAM、6-FAM、FITC、Cy5、Cy3、Cy7、DOTA、NOTA、Azide、Alkyne、Maleimide、DBCO、AMCA、Mca、Abz、5-TAMRA、6-TAMRA、EDTA、NTA、TETA + 离散家族 `PEGn`/`mPEGn`（n=1–24）+ 支化家族 `2armPEGn`/`3armPEGn`（每条臂 n=1–24）/ 17 保护形式（4 基础 + 13 变体，26 个保护基单元，各含 20 L / 19 D / 21 别名保护单元）/ 5 个螯合剂（DOTA、NOTA、TETA、EDTA、NTA）/ 13 种螯合金属（可带核素写法）/ 9 种反离子（`cl`、`br`、`tfa`、`acetate`、`formate`、`mesylate`、`tosylate`、`na`、`k`）/ 4 种树脂连接子（`wang`、`2-ctc`、`rink-amide`、`sieber`）/ 2 个环化反应模板（`triazole`、`thioether`）/ 12 种盐），未收录的修饰、标记、保护基或多修饰组合直接拒绝（`[Formula:...]` 残基同样不可绘制），不做近似绘制（`--overlay FILE` 可只增不改地追加 6 类自定义模板，必填来源、一律标注「用户自定义模板，未经内置核验」、仍走闭环校验，SMILES/来源真实性由用户负责）；未指定手性中心只告警不补全。结构变化（头尾成环、二硫键、侧链-侧链/侧链-主链内酰胺、`S5`/`R8` 订书肽、`3-I-Tyr`+`Tyr` 二芳基醚、三唑环化、硫醚环化、标记/偶联物与 PEGn/mPEGn/2armPEGn/3armPEGn、保护形式与 `--protect` 覆盖、金属螯合、同位素金属、轴向水、反离子、盐形式、显式质子化、树脂结合态）只在显式给出且模板支持时绘制，否则只记说明；不绘制其它环化方式、未收录标记/保护基/盐/树脂、未内置的支化或多臂 PEG（仅 `2armPEGn`/`3armPEGn`），金属不指定配位几何与第二配位层（轴向水/反离子/同位素仅在显式给出时绘制），盐未配合 `--protonate` 时不指定质子化位点/离子对；三维构象为单一 ETKDGv3 + MMFF94/UFF 低能构象，或 `--conformer-ensemble N`（≤20）的有限采样多构象按对齐 RMSD 0.5 Å 去重（仅作展示，非穷举搜索、未做 Boltzmann 加权，不代表真实溶液构象分布）；自动布局对长肽不做蛇形换行。结构与选项不影响第 1–4 节任何计算值。
- 性质预测中，毒性/膜通透性等模型依赖项在未接入外部模型时一律「未知—待验证」；本地启发式阈值自定，相关性未验证。DBAASP 溶血/细胞毒性记录为实验条目转录（单源、未归一化、不推算 HC50、不判定溶血高低），未命中或表缺失同样标「未知—待验证」。
- 净电荷用标准 pKa，未计非天然残基侧链与词表外的修饰——这些都会进 `净电荷未计入项`。
- 环化/二硫键/内酰胺（含侧链-主链）/订书肽/二芳基醚/三唑环化/硫醚环化/标记（含 PEGn/mPEGn/2armPEGn/3armPEGn）/保护形式与 `--protect` 覆盖/金属螯合/同位素金属/轴向水/反离子/盐形式/显式质子化/树脂结合态/overlay 自定义模板选项不参与任何计算（第 1 节线性前体档案、第 2–4 节仍按输入线性序列计算），只在二维结构式（及可选 SDF）中按显式选项绘制变化并做组成/质量/形式电荷闭环校验；成环或螯合后的分子量、电荷与二硫键配对一律留给人。
- 投料量估算只在同时提供目标产量、树脂载量、过量倍数时才计算，否则拒绝估算。
- 难度分级的权重来自厂商公开页面，分档阈值是本工具自定的，报告中如实标注。
