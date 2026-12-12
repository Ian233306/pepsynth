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
python -m pepsynth annotate --target mechanism --key aspartimide \
    --field 补充抑制策略 --value "待验证：降低哌啶浓度" --author Ian
python -m pepsynth block Aib             # 非天然氨基酸砌块规划（SMILES 或别名）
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
2. **序列风险清单**（25 条规则）：聚集热点、Asp-Gly/Asp-小侧链、DKP、焦谷氨酸、Ser/Thr O-酰化与酰基迁移、氧化、消旋、位阻簇、Arg 磺酰基转移、非天然残基类别、环化/标记上下文。
3. **合成策略候选**（2–5 条）：Fmoc/Boc-SPPS、树脂与 linker、保护基策略、片段化与偶联计划；长度 ≥40 残基时强制包含片段缩合或 NCL 方案。
4. **工业困难点清单（11 维）**：序列可合成性、聚集与溶解性、保护基与正交性、偶联与消旋、特征副反应、树脂/linker/溶剂、片段化与连接、修饰与偶联、裂解与纯化、放大/成本/合规、分析与放行。每维给「风险等级 + 自动项 + 人工项 + 来源 + 待验证项」。
5. **特征机理**（7 类）：aspartimide、DKP、焦谷氨酸、消旋、氧化、Arg 磺酰基转移、N→O 酰基迁移。每条含文本机理、路径、抑制策略与**静态预置的电子流示意图**（`pepsynth/rules/diagrams/*.svg`）：示意图为人工预置资产，运行时不生成、不修改箭头；默认 `reviewed: false`，报告显式标注「草稿—待人工复核」，人工复核后翻转标记。存储时示意图随报告版本复制到 `assets/`，保证快照自包含。未收录的机理显式标「未收录」并进入人工标注队列。机理与规则/维度双向关联（`related_risks` / `related_dimensions`），加载时校验引用闭合；每条机理保证至少被一条规则引用（有测试锁定）。
6. **性质预测（适用域）**：本地透明启发式（溶解度倾向、不稳定指数）+ 外部模型输出合并（`--predictions`，如 PeptiVerse）；毒性/膜通透性未接入模型时一律「未知—待验证」，不生成猜测值。
7. **人工填写记录**：来自 `manual.yaml`，合入报告并保留填写人、日期与痕迹；用 `annotate` 子命令追加，支持 `dimension / risk / mechanism / profile` 四类目标。

## 来源标识

报告里的每条结论都带来源，无来源的结论数为 0。

| 类型 | 含义 |
| --- | --- |
| `calc` 计算 | 确定性计算（分子量、电荷、窗口均值） |
| `rule` 规则 | 本工具自建规则（`pepsynth/rules/*.yaml`） |
| `external_heuristic` 外部启发式 | Peptalyzer、Pangu 等公开但未经验证的启发式 |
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
  properties.py   性质预测层（本地启发式 + 外部模型输出合并）
  property_models.py  PeptiVerse 适配器（独立环境子进程调用，可选）
  blocks.py       非天然氨基酸砌块规划（RDKit 识别 + 保护基策略 + 评分 + AiZynthFinder 适配）
  cli.py          命令行
  rules/          sequence_risks / mechanisms / strategies / dimensions / blocks（YAML）
  rules/diagrams/ 机理电子流示意图（静态预置 SVG，草稿—待人工复核）
tests/            256 个用例（参数化展开后；121 个测试函数）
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

- `backtest_public.py`：跑完整流程，统计解析失败率与崩溃率；把自算的平均分子量与 UniProt 独立标注的整数质量比对；统计 25 条规则的触发频率，找从未触发的规则。
- `verify_public_structures.py`：读 `data/public/peptide_drugs.yaml`，用 PubChem 的分子式反算单同位素质量，逐元素比对组成，覆盖带 C 端酰胺、二硫键、D-构型、非天然残基的路径。

结果写入 `data/public/backtest_report.md` 与 `data/public/structures_report.md`。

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

## 性质预测接入（P1）

`analyze --predictions preds.json` 合入外部模型输出（如 PeptiVerse，Nat Commun 2026，ESM-2/ChemBERTa + 轻量预测器）。最小契约：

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

溶血性与膜通透性的官方 best WT 是 cuML SVM（Windows 不可用），本适配器改用 basic 清单的 XGB 并采用 basic 阈值（0.2801 / 0.4301）；其余四项与 best 清单一致。半衰期使用 `transformer_wt_log`（inference.py 依赖模型名含 `log` 做 `expm1` 反变换）。

配置（环境变量）：

| 变量 | 说明 |
| --- | --- |
| `PEPSYNTH_PEPTIVERSE_PYTHON` | 独立环境 python 路径（如 `D:/ai项目/多肽合成/.peptiverse/python.exe`） |
| `PEPSYNTH_PEPTIVERSE_ROOT` | PeptiVerse 仓库/权重目录（含 `inference.py` 与 `training_classifiers/`；建议纯 ASCII 路径如 `D:/peptiverse`） |
| `PEPSYNTH_PEPTIVERSE_TIMEOUT` | 超时秒数，默认 1800；首次运行需下载 ESM-2 650M ≈2.5GB，网络慢时建议调大 |
| `PEPSYNTH_PEPTIVERSE_WRAPPER` | 包装脚本路径，默认仓库内 `tools/peptiverse_predict.py` |

首次准备（仓库子集约 30MB；ESM-2/ChemBERTa 权重在首次推理时另下载）：

```bash
.peptiverse/python.exe -c "from huggingface_hub import snapshot_download as d; d('ChatterjeeLab/PeptiVerse', local_dir='D:/peptiverse', allow_patterns=['inference.py','tokenizer/**','training_classifiers/hemolysis/xgb_wt/**','training_classifiers/nf/transformer_wt/**','training_classifiers/solubility/cnn_wt/**','training_classifiers/permeability_penetrance/xgb_wt/**','training_classifiers/half_life/transformer_wt_log/**','training_classifiers/toxicity/cnn_chemberta/**'])"
```

行为与边界：

- 仅接受未修饰的标准 20 种 L-氨基酸序列；含修饰/非天然残基/D-构型/特殊端基时状态为「不适用」，不下发模型；
- 毒性模型输入是 RDKit 从裸序列生成的 SMILES（未计二硫键与修饰），报告中写明；
- 分类输出为概率而非定量值（溶解度概率 ≠ mg/mL，半衰期为 log 反变换相对值）；
- 原始输出存 `out/properties/<slug>/<时间戳>.json` 可追溯；失败只报告状态（未接入/不适用/运行失败），不生成替代数值；
- 报告中的模型条目一律标注「未经本工具验证」，不构成安全或放行结论；
- 首次运行自动从 HuggingFace 下载 ESM-2 650M 与 ChemBERTa-77M；直连不可达时可用 `HF_ENDPOINT=https://hf-mirror.com`，模型缓存默认在用户目录，可用 `HF_HOME` 指向空间充足的分区（如 `D:/hf_cache`）。大文件下载中断时 huggingface_hub 保留 `.incomplete` 并支持续传；网络不稳也可用 `curl -C -` 按 Range 续传后补全缓存。下载完成后可设 `HF_HUB_OFFLINE=1` 离线运行。


## 为什么不直接用 peptacular 的性质计算

实测 `peptacular.property.prop.calc_property(..., missing_aa_handling="error")` 遇到非天然残基 `X` **不会报错**，而是用标度均值静默填充。这会让含非天然残基的序列得到一个看起来正常、实则被猜测的数值，违反「不得猜测」原则。因此 `physchem.py` 只取 peptacular 的标度字典，运算自己做；`X` 的处理见上文「非天然残基与环化」一节（D-构型代入、其余排除并标注）。`tests/test_physchem.py` 里有一条用例锁定 peptacular 的这个依赖行为——若它修复了，用例会失败，提醒重新评估。

## 测试

```bash
python -m pytest -q
```

## 已知边界

- 机理库只覆盖 7 类。电子流示意图为**静态预置 SVG**（见上文第 5 项）：绘制依据是 pathway 文本与所列文献，运行时不生成箭头、不提供箭头编辑器；默认 `reviewed: false`，报告显示「草稿—待人工复核」，需人工逐张复核后在 `mechanisms.yaml` 翻转标记并记录复核人与日期；未配置示意图的机理显示「未提供—待人工提供」。这是对需求中「电子流箭头 + 文本解释 + 来源文献」与「不得自动生成看似合理的箭头」两处冲突要求的折中执行。文献已逐条核对 DOI，但标注「PMID 未核实」的条目其 PubMed 记录未确认。
- 砌块规划的保护基映射与评分为启发式；逆合成路线需外部 AiZynthFinder 环境（Python <3.13 + Zenodo 权重），未接入时显式标注；商业可及性始终留给人工。
- 性质预测中，毒性/膜通透性等模型依赖项在未接入外部模型时一律「未知—待验证」；本地启发式阈值自定，相关性未验证。
- 净电荷用标准 pKa，未计非天然残基侧链与词表外的修饰——这些都会进 `净电荷未计入项`。
- 环化上下文不参与任何计算，成环后的分子量、电荷、二硫键配对一律留给人。
- 投料量估算只在同时提供目标产量、树脂载量、过量倍数时才计算，否则拒绝估算。
- 难度分级的权重来自厂商公开页面，分档阈值是本工具自定的，报告中如实标注。
