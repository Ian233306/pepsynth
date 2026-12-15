# pepsynth · 多肽合成方案分析工具

输入一个多肽（序列 + 修饰），输出**合成策略候选**、**特征副反应机理**与**工业生产角度的困难点清单**。

> 定位：**证据工作台**，不是自动合成顾问。
> 工具生成候选、计算可计算项、暴露数据缺口；机理判断与工业判断由人做。
> 每条结论都带来源标识；安全与放行字段不填推测值。

## 安装

```bash
pip install -e .          # 依赖：peptacular>=5.0、PyYAML>=6.0
pip install -e ".[dev]"   # 另装 pytest
pip install -e ".[draw]"  # 另装 RDKit：交互结构绘图（Ketcher）、整肽二维结构式（depict）与 block 命令都需要它（或 .[blocks]）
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
  reports/<slug>/assets/         # 机理示意图与 structure.svg（随报告版本快照自包含）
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
- 不在受控词表里的修饰名（`Glutaryl`、`Nicotinyl` 等 UNIMOD 没有），请改用结构换算得到的 `[Formula:...]`（`python -m pepsynth draw` 或 `draw --convert`）。荧光素/生物素等标记不在序列修饰里写（如 `K[5-FAM]` 会被拒绝为未收录修饰），请用整肽渲染的 `--label NAME@SITE` 显式选项（内置 `Biotin`、`5-FAM`、`6-FAM`、`FITC`）
- `[+质量]`、`[+15.9949]` 这类质量差写法（ProForma 解析器 peptacular 无法由质量差反推元素组成，会报 `Cannot calculate composition with delta mass changes`）；请改用 `[Formula:...]`

内置别名表（`pepsynth/residues.py`）覆盖 Aib、Abu、Nva、Nle、Tle、Sar、β-Ala、Orn、Dab、Dap、Cha、Nal、Bpa、Pip、Tic、Hyp、5-Ava、Ahx，以及全部手性天然残基的 `D-{单字母}` / `D-{三字母}` 写法。每条都带残基式、期望质量、类别与 SPPS 注意事项，测试会逐条校验「式算出的质量 = 独立给出的期望质量」。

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

以上上下文**不改变**档案/风险/策略/性质的计算值；整肽二维结构式（及可选三维 SDF）会在**显式给出位点/配对/保护形式**时把结构变化叠加进图形：`--cyclization head-to-tail` 直接成环，`--disulfide i-j`、`--lactam i-j`、`--label NAME@SITE`、`--protected <策略>`（`fmoc-tbu`、`fmoc-tbu-pmc`、`fmoc-tbu-acm`、`boc-bzl`）、`--conformer-3d` / `--conformer-ensemble N`（详见「整肽二维结构式渲染」）。


## 输出内容

1. **序列档案**：长度、分子量（单同位素/平均）、化学式、pH 依赖净电荷、GRAVY、疏水占比、β-折叠倾向、等电点、不稳定指数。含非天然残基时相关指标**显式排除并标注**，不填充。另附 **1.1 二维结构式（线性前体 / 结构变化 / 保护形式）**：SVG 图、模板来源、一致性校验、规范 SMILES，以及可选的三维构象元数据与 SDF 链接（见下文「整肽二维结构式渲染」）。
2. **序列风险清单**（25 条规则）：聚集热点、Asp-Gly/Asp-小侧链、DKP、焦谷氨酸、Ser/Thr O-酰化与酰基迁移、氧化、消旋、位阻簇、Arg 磺酰基转移、非天然残基类别、环化/标记上下文。
3. **合成策略候选**（2–5 条）：Fmoc/Boc-SPPS、树脂与 linker、保护基策略、片段化与偶联计划；长度 ≥40 残基时强制包含片段缩合或 NCL 方案。
4. **工业困难点清单（11 维）**：序列可合成性、聚集与溶解性、保护基与正交性、偶联与消旋、特征副反应、树脂/linker/溶剂、片段化与连接、修饰与偶联、裂解与纯化、放大/成本/合规、分析与放行。每维给「风险等级 + 自动项 + 人工项 + 来源 + 待验证项」。
5. **特征机理**（7 类）：aspartimide、DKP、焦谷氨酸、消旋、氧化、Arg 磺酰基转移、N→O 酰基迁移。每条含文本机理、路径、抑制策略与**静态预置的电子流示意图**（`pepsynth/rules/diagrams/*.svg`）：示意图为人工预置资产，运行时不生成、不修改箭头；`reviewed` 门控：未复核图报告显式标注「草稿—待人工复核」，首批 7 张已于 2026-12-13 人工复核，报告标注「已人工复核（Ian，2026-12-13）」；改图后须重置标记并重新复核。存储时示意图随报告版本复制到 `assets/`，保证快照自包含。未收录的机理显式标「未收录」并进入人工标注队列。机理与规则/维度双向关联（`related_risks` / `related_dimensions`），加载时校验引用闭合；每条机理保证至少被一条规则引用（有测试锁定）。
6. **性质预测（适用域）**：本地透明启发式（溶解度倾向、不稳定指数）+ 外部模型输出合并（`--predictions`，如 PeptiVerse）+ DBAASP 溶血/细胞毒性实验记录查询（本地表，按裸序列精确匹配）；毒性/膜通透性未接入模型时、DBAASP 无记录时一律「未知—待验证」，不生成猜测值。
7. **人工填写记录**：来自 `manual.yaml`，合入报告并保留填写人、日期与痕迹；用 `annotate` 子命令追加，支持 `dimension / risk / mechanism / profile` 四类目标。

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
  ketcher.py      交互结构绘图：结构 ↔ ProForma [Formula:...] 换算、序列校验
  ketcher_server.py  Ketcher 本地 HTTP 服务（/api/convert、/api/check、/api/meta、静态白名单）
  cli.py          命令行
  web/ketcher/    Ketcher 前端离线产物（index.html、ui.js、app.js、app.css、第三方声明与许可）
  rules/          sequence_risks / mechanisms / strategies / dimensions / blocks / depiction（YAML）
  rules/diagrams/ 机理电子流示意图（静态预置 SVG，已人工复核 2026-12-13）
tests/            403 个用例（参数化展开后；217 个测试函数）
tools/            公开数据回测与结构校验脚本
  ketcher_ui/     Ketcher 前端构建源码（React 外壳 + esbuild），运行时不需要 Node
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

## 整肽二维结构式渲染

把 ProForma 序列直接画成整肽二维结构式（SVG / PNG），可显式叠加头尾成环、二硫键、侧链内酰胺、标记/偶联物、保护形式，并按需生成三维构象（SDF，单一构象或 `--conformer-ensemble` 构象系综）；自动并入 `analyze` 报告。

```bash
pip install -e ".[draw]"          # 需要 RDKit（与 draw / block 命令共用）
python -m pepsynth depict "[Acetyl]-DEVD-[Amidated]"                          # SVG 打印到 stdout
python -m pepsynth depict "[Acetyl]-DEVD-[Amidated]" --svg out/devd.svg --png out/devd.png
python -m pepsynth depict "MKTAYIAKQRQISFVKSHFSRQLEERLGLIEVQAPILSRVGDGTQ" --width 1600 --svg out/long.svg
python -m pepsynth depict "M[Oxidation]GS[Phospho]G" --json                   # 元数据 JSON（不含 SVG 正文）
python -m pepsynth depict --file seq.txt --svg out/seq.svg                    # 从文件读序列（跳过 FASTA 标题行）
python -m pepsynth depict "DEVD" --cyclization head-to-tail --svg out/ring.svg   # 头尾成环
python -m pepsynth depict "CGCKEK" --disulfide 1-3 --lactam 4-5 --label Biotin@K6 --json
python -m pepsynth depict "DEVDK" --protected fmoc-tbu --svg out/protected.svg   # Fmoc/tBu 保护前体
python -m pepsynth depict "R" --protected fmoc-tbu-pmc --json                  # 变体：Arg→Pmc
python -m pepsynth depict "DEVDKCG" --protected boc-bzl --svg out/boc.svg      # Boc/Bzl 保护前体
python -m pepsynth depict "DEVD" --label FITC@N --svg out/fitc.svg            # FITC：异硫氰酸酯→硫脲键
python -m pepsynth depict "DEVDK" --label 5-FAM@N --label 6-FAM@K5 --json     # 5-FAM/6-FAM：羧基→酰胺键
python -m pepsynth depict "GA" --sdf out/ga.sdf --svg out/ga.svg             # 另外生成三维构象 SDF（单一构象）
python -m pepsynth depict "GA" --conformer-ensemble 8 --sdf out/ga_ens.sdf  # 构象系综（多构象 SDF，RMSD 去重）
python -m pepsynth analyze "KECC" --lactam 1-2 --disulfide 3-4 --label Biotin@N --conformer-3d
```

### 结构来源：内置模板拼接

- 模板库 `pepsynth/rules/depiction.yaml`（`depiction@2026-12-15.4`，版本独立于报告 `rules_version`，在 `rules` 命令与报告「渲染方式」中单列），每块以主链氨基 N 开头、羰基 C(=O) 结尾；N 端前缀接在前、C 端后缀接在后（默认游离酸 `O`），直接拼接即得酰胺键。结构变化（成环/二硫键/内酰胺/标记）通过 RDKit 分子片段连接对象（占位原子 + 残基/角色标记）装配后再成键，保护形式使用独立的保护单元模板。
- 覆盖范围：**20** 种天然 L-残基、**19** 种 D-构型模板（Gly 无手性中心，无 D 模板）、**18** 个别名残基模板（Aib、Abu、Nva、Nle、Tle、Sar、β-Ala、Orn、Dab、Dap、Cha、Nal、Bpa、Pip、Tic、Hyp、5-Ava、Ahx）、**11** 条侧链修饰模板（`M[Oxidation]`、`M[Dioxidation]`、`C[Carbamidomethyl]`、`S/T/Y[Phospho]`、`K[Acetyl]`、`K[Methyl]`、`K[Dimethyl]`、`N[Deamidated]`、`Q[Deamidated]`）、**9** 种 N 端修饰（Acetyl、Formyl、Methyl、Carbamyl、Succinyl、Benzoyl、Myristoyl、Palmitoyl、Biotin）、**3** 种 C 端修饰（Amidated、Methyl、Ethyl）。D-构型别名（`X[D-Ala]` 等）走对应 D 模板，α-碳构型翻转。
- 附加模板：标记/偶联物 `labels`（4 个）：`Biotin` 游离酸（生物素羧基经酰胺键连接，脱 H2O，与 N 端 `[Biotin]` 前缀同一构型）；`5-FAM`、`6-FAM`（5-/6-羧基荧光素，PubChem CID 123755 / 76806，羧基经酰胺键连接，脱 H2O）；`FITC`（荧光素 5-异硫氰酸酯，PubChem CID 18730，经 R-N=C=S 与伯胺加成成硫脲键，不脱去小分子）。四者均按规范 SMILES 的闭环内酯式录入，未展开开环/内酯互变异构。保护形式 `protected_forms`（4 种完整策略，各含 N 端前缀、20 L / 19 D / 18 别名的保护单元与各基团净增量分子式）：`fmoc-tbu`（N 端 Fmoc；Asp/Glu→OtBu、Ser/Thr/Tyr→tBu、Lys/Orn/Dab/Dap→Boc、Cys→Trt、Arg→Pbf、Asn/Gln/His→Trt、Trp→Boc）；`fmoc-tbu-pmc`（相对 fmoc-tbu 仅 Arg→Pmc，2,2,5,7,8-五甲基色满-6-磺酰基，净增量 C14H18O3S）；`fmoc-tbu-acm`（相对 fmoc-tbu 仅 Cys→Acm，乙酰氨甲基，净增量 C3H5NO）；`boc-bzl`（N 端 Boc；Asp/Glu→OBzl、Ser/Thr→Bzl、Tyr→2-BrZ、Cys→Acm、Lys/Orn/Dab/Dap→2-ClZ、Arg→Tos、His→DNP（Nτ）、Trp→For，Asn/Gln 不保护）。
- 渲染前自校验：无结构变化时，拼接得到的分子经 RDKit 计算，分子式必须与序列解析的化学式**逐字符一致**、单同位素质量差 ≤ 0.005 Da；有结构变化/保护形式时，绘制结构的分子式与单同位素质量必须等于「线性前体档案 + 变化量 / 保护基净增量」的期望值（例如头尾成环 −H2O、每个二硫键 −H2、每个内酰胺 −H2O、每个羧基型标记 +（游离酸 − H2O）、异硫氰酸酯型标记 +（模板分子式，加成不脱去小分子）、保护形式 + Fmoc + 各残基保护基净增量），不一致则拒绝渲染（「结构模板拼接结果与内置解析不一致」）。
- 模板本身有测试锁定：20 个天然残基模板与 RDKit `MolFromSequence` 规范 SMILES 一致；L/D α-碳 CIP 及 Ile/Thr 侧链手性中心逐一核对；18 个别名模板与 `rules/blocks.yaml` 及残基表（式 + 质量）逐条一致；Biotin 前缀手性为 (3aS,4S,6aR)、十四酰/十六酰碳数逐项断言；5-FAM/6-FAM/FITC 的规范 SMILES 分子式、单同位素质量（C21H12O7 376.0583；C21H11NO5S 389.0358）与单一反应基团（羧基 / 异硫氰酸酯）逐条断言；4 种保护形式共 228 个保护单元（4 × 57）逐条校验「保护单元 = 游离单元 + 保护基净增量」并核对 L/D 手性，取代变体（`fmoc-tbu-pmc` / `fmoc-tbu-acm`）只替换单个侧链保护基、其余单元与基团映射与 `fmoc-tbu` 一致；若干已知保护氨基酸分子式（与 PubChem 参考条目核对：Fmoc-Gly-OH C17H15NO4、Fmoc-Lys(Boc)-OH C26H32N2O6、Fmoc-Arg(Pbf)-OH C34H40N4O7S、Fmoc-His(Trt)-OH C40H33N3O4、Fmoc-Arg(Pmc)-OH C35H42N4O7S、Fmoc-Cys(Acm)-OH C21H22N2O5S、Boc-Gly-OH C7H13NO4、Boc-Lys(2-ClZ)-OH C19H27ClN2O6、Boc-Arg(Tos)-OH C18H28N4O6S、Boc-His(DNP)-OH C17H19N5O8、Boc-Cys(Acm)-OH C11H20N2O5S、Boc-Tyr(2-BrZ)-OH C22H24BrNO7、Boc-Asp(OBzl)-OH C16H21NO6、Boc-Ser(Bzl)-OH C15H21NO5、Boc-Trp(For)-OH C17H20N2O5）与链级分子式/质量断言。
- 画布尺寸默认按二维坐标自动（每 Å 32 px、四周留白 48 px，下限 560×280，上限 8000×8000）；只给 `--width` 或 `--height` 时按坐标长宽比推算另一边；非正数或超限报「像素」错误。
- 渲染结果缓存（按序列 + 结构选项 + 画布尺寸 + 是否三维 + 构象系综数量，最多 32 条），调用方拿到的是副本，改返回值不会污染缓存。

### 结构变化与选项（显式给出才绘制，不猜测）

`analyze` 与 `depict` 共用同一组选项（`analyze` 侧还写进 `AnalysisContext`）：未给出位点/配对时只记「说明」并画线性前体，给出但不合法/冲突时拒绝渲染（列出位置与原因），不推断任何成环、标记或保护基位置。

| 选项 | 值 | 行为 |
| --- | --- | --- |
| `--cyclization head-to-tail` | — | N 端 α-氨基与 C 端羧基成酰胺键（脱 H2O，−H2O）。要求 ≥2 个残基、游离 N 端与游离 C 端（非修饰、非保护形式）；与 `--label NAME@N` 冲突。SMILES 环数 +1 |
| `--cyclization sidechain` | — | 仅当同时给出 `--lactam i-j` 时绘制；否则只记说明（提示用 `--lactam i-j` 指定位点对，二维结构式未体现该成环） |
| `--cyclization disulfide` | — | 仅当同时给出 `--disulfide i-j` 时绘制；否则只记说明（提示用 `--disulfide i-j` 指定配对，二维结构式未体现该二硫键） |
| `--disulfide i-j` | 1-based 位置对，可重复 | 两个未修饰 Cys（含 D-Cys）侧链 S–S 键（−H2）；非 Cys、修饰 Cys、同一配对重复、一个 Cys 参与多对均拒绝 |
| `--lactam i-j` | 1-based 位置对，可重复，可写任意顺序 | 一侧为侧链伯胺残基（Lys、D-Lys、Orn、Dab、Dap），另一侧为侧链羧基残基（Asp、Glu、D-Asp、D-Glu），未修饰；侧链成酰胺键（−H2O）；每个侧链官能团只成键一次 |
| `--label NAME@SITE` | 可重复；`SITE` 为 `N` 或残基位置（可带前缀，如 `K5` / `5` / `D-K1`） | 内置 4 个标记：羧基型（`Biotin`、`5-FAM`、`6-FAM`）游离酸模板经羧基与 N 端 α-氨基或 Lys/Orn/Dab/Dap 侧链伯胺缩合成酰胺（+（游离酸 − H2O））；异硫氰酸酯型（`FITC`）经 R-N=C=S 与伯胺加成成硫脲（+ 模板分子式，不脱去小分子）。N 端/侧链位点冲突、前缀不符、修饰残基、未知标记均拒绝；`--label NAME`（未写 `@SITE`）只记「未指定连接位点，未体现」 |
| `--protected KEY` | `none`（默认）；`fmoc-tbu`、`fmoc-tbu-pmc`、`fmoc-tbu-acm`、`boc-bzl` | 绘制 SPPS 保护前体（N 端保护 + 侧链保护）；N 端修饰、头尾成环、二硫键、侧链内酰胺、位点标记、侧链修饰残基均与保护形式冲突并拒绝；允许 C 端修饰；未知保护形式拒绝 |
| `--conformer-3d` / `depict --sdf FILE` | — | 生成单一三维构象（SDF）；`analyze --conformer-3d` 把元数据写进 JSON/Markdown 并落盘 SDF；见下「三维构象」 |
| `--conformer-ensemble N` | 1–20 整数（默认 1） | 三维构象系综：N>1 时自动隐含 `--conformer-3d`；ETKDGv3 嵌入 N 个构象 → MMFF94（回退 UFF）逐个优化 → 按重原子对齐 RMSD（不含对称等价原子重排）≥ 0.5 Å 贪心去重；SDF 每条保留构象一条记录（标题含序号与能量）。超范围拒绝（退出码 2）；属有限采样，见下「三维构象」 |

组合示例：`--cyclization head-to-tail --disulfide 1-3 --lactam 4-5 --label Biotin@K6`（要求对应位点确实匹配）一次装配全部结构变化并各自做闭环校验；任一选项不合法都会整体拒绝，并一次性列出所有未解析项。

### 保护形式（SPPS 保护前体，4 种策略）

- `fmoc-tbu`：N 端 Fmoc 前缀 `O=C(OCC1c2ccccc2-c2ccccc21)`；侧链保护按残基：Asp/Glu→OtBu、Ser/Thr/Tyr→tBu、Lys/Orn/Dab/Dap→Boc、Cys→Trt、Arg→Pbf、Asn/Gln/His→Trt、Trp→Boc；其余残基（Gly/Ala/Val/Leu/Ile/Met/Phe/Pro 及 Aib/Abu/Nva/Nle/Tle/Sar/β-Ala/Cha/Nal/Bpa/Pip/Tic/Hyp/5-Ava/Ahx）不保护。
- `fmoc-tbu-pmc`：相对 `fmoc-tbu` 仅 Arg→Pmc（2,2,5,7,8-五甲基色满-6-磺酰基，色满环 5,7,8-三甲基 + 2,2-二甲基，磺酰基在 6 位；净增量 C14H18O3S，比 Pbf 多一个环碳），其余保护单元与 `fmoc-tbu` 相同；说明中提示 Pmc 在 TFA 条件下可向 Trp 等位点转移磺酰基（见机理库 `arg_sulfonyl_transfer` 条目），具体风险需结合序列与清除剂评估。
- `fmoc-tbu-acm`：相对 `fmoc-tbu` 仅 Cys→Acm（乙酰氨甲基，-S-CH2-NH-C(=O)CH3，净增量 C3H5NO；对 TFA 稳定，可经碘氧化或银盐/汞盐等条件正交脱除，常用于定向二硫键），其余保护单元（含 Arg→Pbf、His→Trt）与 `fmoc-tbu` 相同；本形式中所有 Cys 均按 Acm 保护，不绘制 Cys(Trt) 与 Cys(Acm) 混用。
- `boc-bzl`：N 端 Boc 前缀 `O=C(OC(C)(C)C)`；侧链保护：Asp/Glu→OBzl、Ser/Thr→Bzl、Tyr→2-BrZ、Cys→Acm、Lys/Orn/Dab/Dap→2-ClZ、Arg→Tos、His→DNP（Nτ）、Trp→For；Asn/Gln 侧链不保护；其余残基（Gly/Ala/Val/Leu/Ile/Met/Phe/Pro 及 Aib/Abu/Nva/Nle/Tle/Sar/β-Ala/Cha/Nal/Bpa/Pip/Tic/Hyp/5-Ava/Ahx）不保护。说明中提示：卤代苄基型保护（2-BrZ / 2-ClZ）用于抑制酸解时苄基碳正离子对富电子侧链的烷基化；Cys(Acm) 对 TFA/HF 稳定、His(DNP) 对 TFA/HF 稳定；两者均需另行正交脱除；未内置 Z/Bzl/Cys(Mob)/His(Bom)/Arg(Mts/硝基) 等变体。
- 所有策略的说明里明确：仅表示保护前体结构（非最终产物）；脱保护后的产物结构用 `--protected none`；His 侧链按 Nτ-Trt（或 Nτ-DNP）画法，未体现 Nπ 区域异构体；Pmc/Pbf 均按色满-6-磺酰基连接。
- 报告渲染方式注明结构形式为保护形式；一致性校验把「第 1 节线性前体档案 + N 端保护基 + 各残基保护基净增量」与成图分子式/质量比对。

### 三维构象（SDF）

- 仅在 `depict --sdf FILE` 或 `--conformer-3d`、`--conformer-ensemble N`（N>1）、`analyze --conformer-3d`、`analyze --conformer-ensemble N` 时生成；由 RDKit `ETKDGv3`（固定随机种子 `0xF00D`，开启大环扭转偏好，失败时回退随机坐标再嵌入）加氢嵌入，再用 MMFF94 优化（力场不可用时回退 UFF，并如实记录方法），输出 V2000 SDF；元数据含 `status / method / seed / energy_kcal_mol / atoms / note`（系综另含 `ensemble`）。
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
| 结构选项不合法/冲突 | `--disulfide 1-2`（位置 2 非 Cys）、`[Acetyl]-GA --cyclization head-to-tail`、`KE --lactam 1-2 --protected fmoc-tbu`、`--label Cy5@N`、`--protected boc`、`--conformer-ensemble 0` / `21` | 逐项给出冲突/未内置原因（系综数量须为 1–20 的整数）；未写 `@SITE` 的 `--label` 只记说明不拒绝 |

RDKit 未安装时状态为「未渲染（RDKit 未安装…）」，报告正常生成，不伪造图。

### 只提示、不替人下结论

- 模板里未指定构型的手性中心会在报告中列出警告：`位置 N <标签>：<残基/侧链/端基模板>含 k 个未指定手性中心，图中未指定构型，不代表特定立体异构体`。例如 `Abu`、`Nva`、`Nle`、`Tle`、`Orn`、`Dab`、`Dap`、`Cha`、`Nal`、`Bpa`、`Pip`、`Tic`、`Hyp`（2 个）以及 `M[Oxidation]`（亚砜硫 1 个，另注明 R/S 混合物）；`Aib`、`Sar`、`β-Ala`、`5-Ava`、`Ahx` 无手性中心，不告警。保护形式下这些别名残基仍逐位置告警。
- `N[Deamidated]` 注明按 α-肽键连接的 L-Asp 绘制、未体现 isoAsp 等异构产物；`Q[Deamidated]` 注明按 L-Glu 绘制、未体现 γ-谷氨酰等异构产物；`[Biotin]` 标注与 `Biotin@SITE` 注明按 (+)-生物素 (3aS,4S,6aR) 绘制、经生物素羧基形成酰胺键；`5-FAM`/`6-FAM`/`FITC` 标注 PubChem CID、闭环内酯式与未展开开环/内酯互变异构，`FITC` 另注明经异硫氰酸酯与伯胺加成形成硫脲键（不脱去小分子）。
- 每个结构变化都在「说明」里写明位置与键型（例如「二硫键：第 1 位 C — 第 3 位 C（S–S 键，脱去 2 H）」）；报告「渲染方式」写明结构形式（`线性前体` 时仍写「仅线性前体结构」）。

### 报告与落盘

- `analyze` 自动生成二维结构式：Markdown 第 1 节末尾为 `### 1.1 二维结构式（<结构形式>）`（线性前体 / 头尾成环 / 线性前体 + 二硫键 + 侧链内酰胺 + 标记/偶联物 / Fmoc/tBu、Fmoc/tBu-Pmc、Fmoc/tBu-Cys(Acm)、Boc/Bzl 保护形式 等：图、渲染方式、一致性校验、规范 SMILES、说明、警告；有结构变化时一致性校验注明「第 1 节线性前体档案 + 结构变化（…）」，并声明第 1 节序列档案为输入线性序列的组成）；无法渲染时写「二维结构式：未渲染」+ 位置/原因清单，不生成图。`--conformer-3d` 时追加「三维构象：已生成（方法、原子数、能量、种子）」、SDF 链接与「单一低能构象」注；`--conformer-ensemble N`（N>1）时方法注明「构象系综」、能量记为「最低能量」，并在注中写明请求/嵌入/保留数、能量区间与「有限采样，未做穷举搜索或 Boltzmann 加权」。
- 落盘时写 `reports/<slug>/assets/structure.svg`（及可选 `assets/structure_3d.sdf`），Markdown 用相对路径引用；JSON 顶层 `structure` 块字段：`status / proforma / length / hill_formula / mono_mass / avg_mass / smiles / template_version / source / reason / unresolved / warnings / notes / form / formula_delta / conformer / file / sdf_file`，不含 SVG 与 SDF 正文。`--stdout` 模式不写文件，Markdown 注明「已生成但未落盘」。
- `depict --json` 输出同样的元数据（`form / formula_delta / conformer / width / height / svg_file / png_file / sdf_file`，不含 SVG/SDF 正文）；`depict --sdf` 未同时给 `--svg/--png/--json` 时打印文本摘要（含 SDF 路径与三维构象状态）。
- 模板核对顺带修复了 `rules/blocks.yaml` 中 Cha 的 SMILES（原写法实为环己基甘氨酸，比 Cha 少一个 CH₂，与残基表 C9H15NO 不符），blocks 规则版本升至 `2026-12-15.1`，并新增回归测试锁定别名游离酸质量与残基表一致。

### 边界

- 结构变化只在**显式给出**且模板支持时才绘制：头尾成环；两个未修饰 Cys（含 D-Cys）的二硫键；Lys/Orn/Dab/Dap 与 Asp/Glu（含 D 型）之间的侧链内酰胺；标记/偶联物 `Biotin`、`5-FAM`、`6-FAM`（羧基经酰胺键）与 `FITC`（异硫氰酸酯经硫脲键）连到 N 端或侧链伯胺；`fmoc-tbu`、`fmoc-tbu-pmc`、`fmoc-tbu-acm`、`boc-bzl` 四种保护前体。其它环化方式（如订书肽/烃基桥、二芳基醚、其它侧链-主链内酰胺）、其它标记/偶联物（Cy5、DOTA、PEG 等）、其它保护基/策略组合（未收录的 Alloc/ivDde/Mtt、Cys(Mob)、His(Bom)、Arg(Mts/硝基)、Z/Bzl 变体、同一肽中混合不同策略或保护基等）、树脂结合态与盐形式均**不绘制**（拒绝或只记说明），不猜测结构。
- 三维构象仅作展示：默认单一 ETKDGv3 + MMFF94/UFF 低能构象；`--conformer-ensemble N` 为有限采样的多构象并按重原子对齐 RMSD（0.5 Å，不含对称等价原子重排）去重，未做穷举搜索、构象聚类、Boltzmann 加权或自由能计算，不代表真实溶液构象分布；保护形式的三维构象同样按规则生成但力场参数不保证对非标准保护基最优（能量字段仅记录所选力场计算值）。
- `[Formula:...]` 序列仍不能整肽绘制（元素组成不足以还原结构）；`depiction.yaml` 未收录的修饰一律拒绝而非近似绘制。结构与新选项不参与分子量/电荷等第 1–4 节计算。
- 布局为 RDKit CoordGen 自动结果，长肽（45 残基级）与多环结构可读但不会自动折成蛇形/多行排布，也未提供手工调整。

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

- 机理库只覆盖 7 类。电子流示意图为**静态预置 SVG**（见上文第 5 项）：绘制依据是 pathway 文本与所列文献，运行时不生成箭头、不提供箭头编辑器；未复核图报告显示「草稿—待人工复核」，复核后在 `mechanisms.yaml` 翻转标记并记录复核人与日期（当前 7 张已于 2026-12-13 复核；改图须重置标记重新复核。逐张复核项、文献核对表与签署表见 `pepsynth/rules/diagrams/review_checklist.md`）；未配置示意图的机理显示「未提供—待人工提供」。这是对需求中「电子流箭头 + 文本解释 + 来源文献」与「不得自动生成看似合理的箭头」两处冲突要求的折中执行。文献已逐条核对 DOI，但标注「PMID 未核实」的条目其 PubMed 记录未确认。
- 砌块规划的保护基映射与评分为启发式；逆合成路线需外部 AiZynthFinder 环境（Python <3.13 + Zenodo 权重），未接入时显式标注；商业可及性始终留给人工。
- 交互结构绘图（Ketcher）只会输出元素组成级 `[Formula:...]`：不保留立体化学与同分异构体信息（有歧义时只警告、列候选），不接受净电荷非零/多组分/同位素/自由基/通配原子结构；`[+质量]` 写法不受 ProForma 解析器支持。绘图前端产物约 30 MB 随仓库分发，页面交互的视觉细节未经截图复核。
- 整肽二维结构式（`depict`）依赖 `rules/depiction.yaml` 的固定模板集合（20 L / 19 D / 18 别名 / 11 侧链修饰 / 9 N 端 / 3 C 端 / 4 标记 Biotin、5-FAM、6-FAM、FITC / 4 保护形式 fmoc-tbu、fmoc-tbu-pmc、fmoc-tbu-acm、boc-bzl，各含 20 L / 19 D / 18 别名保护单元），未收录的修饰、标记或多修饰组合直接拒绝（`[Formula:...]` 残基同样不可绘制），不做近似绘制；未指定手性中心只告警不补全。结构变化（头尾成环、二硫键、侧链内酰胺、标记/偶联物、保护形式）只在显式给出且模板支持时绘制，否则只记说明；不绘制其它环化/标记/保护基、树脂与盐形式；三维构象为单一 ETKDGv3 + MMFF94/UFF 低能构象，或 `--conformer-ensemble N`（≤20）的有限采样多构象按对齐 RMSD 0.5 Å 去重（仅作展示，非穷举搜索、未做 Boltzmann 加权，不代表真实溶液构象分布）；自动布局对长肽不做蛇形换行。结构与选项不影响第 1–4 节任何计算值。
- 性质预测中，毒性/膜通透性等模型依赖项在未接入外部模型时一律「未知—待验证」；本地启发式阈值自定，相关性未验证。DBAASP 溶血/细胞毒性记录为实验条目转录（单源、未归一化、不推算 HC50、不判定溶血高低），未命中或表缺失同样标「未知—待验证」。
- 净电荷用标准 pKa，未计非天然残基侧链与词表外的修饰——这些都会进 `净电荷未计入项`。
- 环化/二硫键/内酰胺/标记/保护形式选项不参与任何计算（第 1 节线性前体档案、第 2–4 节仍按输入线性序列计算），只在二维结构式（及可选 SDF）中按显式选项绘制变化；成环后的分子量、电荷与二硫键配对一律留给人。
- 投料量估算只在同时提供目标产量、树脂载量、过量倍数时才计算，否则拒绝估算。
- 难度分级的权重来自厂商公开页面，分档阈值是本工具自定的，报告中如实标注。
