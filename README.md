# pepsynth · 多肽合成方案分析工具

输入一个多肽（序列 + 修饰），输出**合成策略候选**、**特征副反应机理**与**工业生产角度的困难点清单**。

> 定位：**证据工作台**，不是自动合成顾问。
> 工具生成候选、计算可计算项、暴露数据缺口；机理判断与工业判断由人做。
> 每条结论都带来源标识；安全与放行字段不填推测值。

## 安装

```bash
pip install -e .          # 依赖：peptacular>=5.0、PyYAML>=6.0
pip install -e ".[dev]"   # 另装 pytest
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
```

每次分析写一个新版本，不覆盖历史：

```
out/
  index.json                     # 每个 slug 的全部版本与最新版本
  manual.yaml                    # 人工填写层（实测数据、文献先例、内部工艺参数）
  reports/<slug>/v1.md / v1.json
  reports/<slug>/v2.md / v2.json # supersedes 指向 v1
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
| `X[Formula:C4H7NO]`、`X[+85.0528]` | 非天然残基，直接给结构或质量差 |

**不接受的写法**（会报错并给位置与建议，不静默丢弃）：

- `Ac-DEVD-NH2` 这类简写——ProForma 只在末端修饰处用 `-`
- 歧义残基 `B` / `Z` / `J`
- 未给结构的 `X`（不按天然残基猜测）
- 不在受控词表里的修饰名（`5-FAM`、`Glutaryl`、`Nicotinyl` 等 UNIMOD 没有），请改用 `[Formula:...]` 或 `[+质量]`

内置别名表（`pepsynth/residues.py`）覆盖 Aib、Abu、Nva、Nle、Tle、Sar、β-Ala、Orn、Dab、Dap、Cha、Nal、Bpa、Pip、Tic、Hyp、5-Ava、Ahx，以及全部手性天然残基的 `D-{单字母}` / `D-{三字母}` 写法。每条都带残基式、期望质量、类别与 SPPS 注意事项，测试会逐条校验「式算出的质量 = 独立给出的期望质量」。

## 非天然残基与环化：算什么、不算什么

工具对「侧链未知」的处理分两级，报告里都会写明：

| 情形 | 净电荷 / 标度 | 报告里怎么写 |
| --- | --- | --- |
| D-构型（`X[D-Arg]` 等） | **代入**对应 L-构型残基 | 备注：`位置 2 的 D-Arg 为 D-构型，侧链与 R 完全相同，电荷与标度按 R 计算` |
| 其余非天然残基（Aib、Sar、Orn、Cha…） | **排除**，不猜 | 进「净电荷未计入项」与「未知—待验证」，并注明指标按几个残基计算 |
| `X[Formula:...]` / `X[+质量]` | **排除**，不猜 | 同上 |

D-构型可以代入的理由：侧链与 L-构型完全相同，Kyte-Doolittle、Chou-Fasman 等侧链标度与侧链 pKa 对 D/L 不敏感。甘氨酸无手性中心，`D-G` / `D-Gly` 写法直接报错。

环化上下文（`--cyclization`）**不改变**任何计算值，只加一条披露备注：

- `head-to-tail`：分子量与净电荷按线性前体计算；成环脱去一分子水，分子量减少 18.0106 Da，N/C 端不再带电。
- `sidechain`：涉及哪些残基由用户提供，工具不推断，成环后的质量与电荷变化需人工确认。
- `disulfide`：分子量按还原态（游离巯基）计算；每形成一个二硫键减少 2.0157 Da，工具不推断二硫键数量与配对方式。


## 输出内容

1. **序列档案**：长度、分子量（单同位素/平均）、化学式、pH 依赖净电荷、GRAVY、疏水占比、β-折叠倾向、等电点、不稳定指数。含非天然残基时相关指标**显式排除并标注**，不填充。
2. **序列风险清单**（24 条规则）：聚集热点、Asp-Gly/Asp-小侧链、DKP、焦谷氨酸、氧化、消旋、位阻簇、Arg 磺酰基转移、非天然残基类别、环化/标记上下文。
3. **合成策略候选**（2–5 条）：Fmoc/Boc-SPPS、树脂与 linker、保护基策略、片段化与偶联计划；长度 ≥40 残基时强制包含片段缩合或 NCL 方案。
4. **工业困难点清单（11 维）**：序列可合成性、聚集与溶解性、保护基与正交性、偶联与消旋、特征副反应、树脂/linker/溶剂、片段化与连接、修饰与偶联、裂解与纯化、放大/成本/合规、分析与放行。每维给「风险等级 + 自动项 + 人工项 + 来源 + 待验证项」。
5. **特征机理**（7 类）：aspartimide、DKP、焦谷氨酸、消旋、氧化、Arg 磺酰基转移、N→O 酰基迁移。**只有文本机理、路径与抑制策略，不生成电子流箭头**；未收录的机理显式标「未收录」并进入人工标注队列。
6. **人工填写记录**：来自 `manual.yaml`，合入报告并保留填写人、日期与痕迹。

## 来源标识

报告里的每条结论都带来源，无来源的结论数为 0。

| 类型 | 含义 |
| --- | --- |
| `calc` 计算 | 确定性计算（分子量、电荷、窗口均值） |
| `rule` 规则 | 本工具自建规则（`pepsynth/rules/*.yaml`） |
| `external_heuristic` 外部启发式 | Peptalyzer、Pangu 等公开但未经验证的启发式 |
| `model` 模型 | 预测模型（当前未接入） |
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
  store.py        版本化落盘、索引、人工填写层
  cli.py          命令行
  rules/          sequence_risks / mechanisms / strategies / dimensions（YAML）
tests/            217 个用例
tools/            公开数据回测与结构校验脚本
data/public/      公开数据清单与回测结果
```

## 公开数据回测

没有内部合成数据时，用两份公开数据验证工具：

```bash
python tools/fetch_uniprot_peptides.py        # 下载 UniProt reviewed 长度 2–60 的序列（约 1.8 万条）
python tools/backtest_public.py               # 规模回测 + 分子量交叉校验 + 规则覆盖统计
python tools/verify_public_structures.py      # 公开药物肽的结构级校验（PubChem）
```

- `backtest_public.py`：跑完整流程，统计解析失败率与崩溃率；把自算的平均分子量与 UniProt 独立标注的整数质量比对；统计 24 条规则的触发频率，找从未触发的规则。
- `verify_public_structures.py`：读 `data/public/peptide_drugs.yaml`，用 PubChem 的分子式反算单同位素质量，逐元素比对组成，覆盖带 C 端酰胺、二硫键、D-构型、非天然残基的路径。

结果写入 `data/public/backtest_report.md` 与 `data/public/structures_report.md`。

## 为什么不直接用 peptacular 的性质计算

实测 `peptacular.property.prop.calc_property(..., missing_aa_handling="error")` 遇到非天然残基 `X` **不会报错**，而是用标度均值静默填充。这会让含非天然残基的序列得到一个看起来正常、实则被猜测的数值，违反「不得猜测」原则。因此 `physchem.py` 只取 peptacular 的标度字典，运算自己做；`X` 的处理见上文「非天然残基与环化」一节（D-构型代入、其余排除并标注）。`tests/test_physchem.py` 里有一条用例锁定 peptacular 的这个依赖行为——若它修复了，用例会失败，提醒重新评估。

## 测试

```bash
python -m pytest -q
```

## 已知边界

- 机理库只覆盖 7 类，且**不含电子流箭头**；文献已逐条核对 DOI，但标注「PMID 未核实」的条目其 PubMed 记录未确认。
- 净电荷用标准 pKa，未计非天然残基侧链与词表外的修饰——这些都会进 `净电荷未计入项`。
- 环化上下文不参与任何计算，成环后的分子量、电荷、二硫键配对一律留给人。
- 投料量估算只在同时提供目标产量、树脂载量、过量倍数时才计算，否则拒绝估算。
- 难度分级的权重来自厂商公开页面，分档阈值是本工具自定的，报告中如实标注。
