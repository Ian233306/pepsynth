# pepsynth 项目审查报告

> 审查对象：`D:\ai项目\多肽合成`（pepsynth 0.1.0，多肽合成方案分析工具）
> 审查基准：`合成方案分析工具-需求定义.md`（v2·多肽优先）、`多肽合成方案分析工具-需求汇总表.xlsx`
> 审查日期：2026-12-11
> 审查方式：全量源码静态审阅（19 个模块 + 5 份规则 YAML + 10 个测试文件）+ 产物核验（报告样例、回测数据、pytest 缓存、git 状态）
> 说明：本轮**未能重新执行 pytest**（当前主 Python 缺 `pytest` 与 `PyYAML`，且依赖安装命令受环境安全策略拦截），故测试结论依据 pytest 缓存与代码静态核查，详见第 5 节。

---

## 1. 审查结论（结论先行）

**总体判断：项目实现质量显著高于其 0.1.0 版本号所暗示的成熟度，需求符合度高，核心设计约束落实到位；存在 2 项必须处理的管理性问题（版本同步、git 未提交）与 3 项需你决策的需求层问题，无发现会导致错误合成决策的逻辑缺陷。**

- **需求符合度**：三项诉求（合成路径 / 反应机理 / 工业困难点）全部落地；P0 五项功能完整；P1 四项已实现、一项未实现；"每条结论带来源""安全字段禁填推测值""不猜测"三条核心约束在代码层面有机制保证，而非仅写在文档里。
- **代码质量**：规则与代码分离、交叉引用闭合校验、依赖静默填充陷阱的主动规避，均体现出对"证据工作台"定位的准确理解。
- **主要缺口**：不在代码，而在**工程管理与需求澄清**——git 只有 1 个初始提交且 24 个文件处于未提交状态；历史报告基于旧规则库版本；"电子流箭头"需求自相矛盾尚未由你定夺。

评级：**功能完整度 A- ／ 工程健壮性 B+ ／ 可交付状态 C+（被未提交与未决需求拖累）**。

---

## 2. 需求符合度核对

### 2.1 三项核心诉求

| 诉求 | 需求定义 v2 要求 | 实现情况 | 判定 |
|---|---|---|---|
| 合成路径 | 2–5 条策略候选；Fmoc/Boc-SPPS、树脂/linker、保护基、>40 残基强制片段化；砌块走 NNAA-Synth 式流程 | `strategy.py` + `rules/strategies.yaml`（11 模板 + 兜底），≥40 残基强制注入片段化方案；`blocks.py` 实现 RDKit 结构识别→保护基映射→兼容性评分→AiZynthFinder 适配器 | ✅ 符合 |
| 反应机理 | 7 类特征副反应；文本解释 + 电子流箭头 + 文献；未收录显式标注 | `rules/mechanisms.yaml` 7 类，含 description / pathway / suppression / DOI；未收录走 `MechanismRef(status=未收录)` 且不给内容 | ⚠️ 部分符合（无电子流箭头，见问题 P-3） |
| 工业困难点 | 8 维，每维"风险等级 + 依据 + 待验证项"，缺数据标未知 | `dimensions.py` 实现 **11 维**（8 维基础上增补聚集与溶解性、修饰与偶联、分析与放行）；`analysis_release` 维度明确"不提供自动数值" | ✅ 超出要求 |

### 2.2 功能清单（需求汇总表"功能实现"表）

| 优先级 | 功能 | 实现 | 证据 |
|---|---|---|---|
| P0-1 | 输入与解析 | ✅ | `parsing.py` ProForma 2.1，别名展开、错误定位（含位置与建议） |
| P0-2 | 序列风险扫描 | ✅ | `scan.py` 11 类 detector + 25 条规则 |
| P0-3 | 合成策略候选 | ✅ | `strategy.py` 适用性判定 + 排序 + 长肽片段化注入 |
| P0-4 | 工业困难点清单 | ✅ | `dimensions.py` 11 维全覆盖 |
| P0-5 | 双格式导出 | ✅ | `report.py` Markdown（YAML frontmatter）+ JSON 共用 `Report` 对象 |
| P1-6 | 机理库与人工标注 | ✅ | `mechanisms.yaml` + `annotate` 子命令，四类 target |
| P1-7 | 砌块路线规划 | ✅ | `blocks.py` + 独立 AiZynthFinder 环境（README 载明实测 35 s / 6 条路线） |
| P1-8 | 性质预测接入 | ✅ | `properties.py` 本地启发式 + `--predictions` 外部模型合并 |
| P1-9 | 交互结构绘图（Ketcher） | ❌ 未实现 | 砌块输入为 SMILES/别名 + RDKit，无图形编辑器 |
| P1-10 | 内部数据接入 | ⚠️ 部分 | 以 `manual.yaml` 人工填写 + 外部 JSON 代替；非 ELN/HPLC/MS 自动接入 |

P2 四项（自动可行性结论、弯箭头编辑器、合成仪对接、团队协作）按需求**明确不做**，代码与文档一致。

### 2.3 核心约束的机制化落实（本项目最强项）

1. **来源标识**：`evidence.py` 定义 6 类来源（`calc`／`rule`／`external_heuristic`／`model`／`literature`／`manual`），比需求文档的 4 类多出 `calc` 与 `external_heuristic`——这是正确设计，避免把确定性计算与外部未验证启发式混同为"规则"。
2. **不猜测**：
   - `physchem.py` 发现 peptacular 的 `prop.calc_property(..., missing_aa_handling="error")` 遇非天然残基 X **不报错而用标度均值静默填充**，故只取其标度字典、运算自写，X 一律排除并标注。`tests/test_physchem.py` 有专门用例锁定该依赖行为。
   - D-构型非天然残基代入对应 L 型标度（侧链相同，有化学理由），其余非天然残基排除并计入 `charge_not_counted`。
   - 环化上下文不改变任何计算值，仅追加披露备注；二硫键数量与配对不推断。
   - 投料量估算仅在目标产量、树脂载量、过量倍数三项齐全时计算，否则拒绝并列出缺失项。
3. **版本不覆盖**：`store.py` 每次分析写新版本文件，`index.json` 记录 `supersedes` 链；US-4「重新生成不覆盖历史」与 US-5「保留版本号与旧版引用」均落地。
4. **规则-代码一致性**：`scan.py::validate_rules()` 要求每条 YAML 规则都有对应 detector、无孤立 detector；`rules/loader.py::validate_cross_links()` 校验机理↔规则↔维度交叉引用闭合；"每条机理至少被一条规则引用"有测试锁定。这防止了规则库悄悄失效——多数自建规则工具做不到这一点。

---

## 3. 代码质量评估

| 维度 | 评价 | 依据 |
|---|---|---|
| 模块划分 | 优 | 19 个模块职责单一，解析／理化／扫描／策略／维度／编排／渲染／存储／砌块／性质各自独立 |
| 数据模型 | 优 | `models.py` 完整覆盖序列、修饰、风险、策略、维度、证据、人工填写、报告；`to_jsonable` 统一序列化，MD 与 JSON 字段一致 |
| 错误处理 | 优 | `ParseError` 带位置与建议；FASTA、歧义残基 B/Z/J、无结构 X、内部连字符均明确拒绝而非静默处理 |
| 规则工程 | 优 | YAML 元数据与 Python detector 分离，版本号随内容变化并写入 frontmatter |
| 文献溯源 | 良 | 7 类机理逐条 DOI 经 Crossref 核对，标注 `references_verified` 与"PMID 未核实"条目；诚实但需你知悉核实边界 |
| 可维护性 | 良 | `rules_version()` 便于追溯；`annotate` 保留填写人、日期、痕迹 |
| 边界坦诚度 | 优 | README「已知边界」逐条列出未验证启发式、阈值自定、模型未接入等，不含夸大表述 |

**未发现会导致错误合成决策的逻辑缺陷。** 理化计算经 1.8 万条公开序列交叉校验，分子量最大偏差 0.572 Da、超容差 0 条（`data/public/backtest_report.md`），是可靠的量化证据。

---

## 4. 产物核验

- **报告样例**：`out/reports/long45-f5448b/v2.md`（45 残基长肽）结构完整——序列档案、6 项风险、2 条策略、11 维困难点、机理、性质、人工填写、汇总；每条风险含触发依据、来源、边界、待验证项，符合"证据工作台"定位。
- **公开回测**：18,246 输入行 / 13,893 去重序列；成功 17,596、解析失败 650（按设计拒绝 X 与 B/Z/J）、流程崩溃 **0**；分子量交叉校验 0 条超容差。
- **结构校验**：`data/public/structures_report.md`、`peptide_drugs.yaml` 覆盖 C 端酰胺、二硫键、D-构型、非天然残基路径（本次未逐条展开审阅）。
- **砌块产物**：`out/blocks/` 下有 Aib 等多版本结果，`aizynth_raw.json` 保留引擎原始输出，报告只做事实统计不做质量结论——符合"不自动下结论"。

---

## 5. 运行验证状态（受限，需你补做）

| 检查项 | 结果 |
|---|---|
| `python -m pytest -q` | ❌ 未执行成功：当前主 Python 报 `No module named pytest` |
| 依赖检查 | 主 Python 缺 `yaml`（PyYAML）；`rdkit` 可用；`peptacular` 状态未复验 |
| 依赖安装 | 受环境安全策略拦截，本轮未安装（未改变你的环境） |
| pytest 缓存证据 | `.pytest_cache/v/cache/nodeids` 含 **245 个用例节点**（与 README「244 个用例」基本一致） |
| 历史失败记录 | `.pytest_cache/v/cache/lastfailed` 记录 `test_zero_charge_is_not_rendered_as_negative_zero` 失败 |

**对历史失败项的核查结论：已修复，属残留缓存。** 该测试在当前 `tests/` 中已不存在；`physchem.py:151` 的 `return (0.0 if abs(total) < 1e-9 else total), not_counted` 正是消除 −0.00 的修复代码。建议清理 `.pytest_cache` 后重跑确认。

**建议你补做的验证**（在项目根目录执行）：
```bash
pip install -e ".[dev]"     # 装 pytest + PyYAML
python -m pytest -q
python -m pepsynth analyze "DEVD" --stdout | head -40
```

---

## 6. 问题清单（按优先级）

### P-0 · 必须处理

1. **git 工作区处于未提交状态**
   - 证据：仅 1 个提交 `caa6e5f 初始化 pepsynth`；`git status --short` 显示 15 个文件 modified（含 README、cli、models、pipeline、report、scan、store、多个 YAML）、9 个新文件 untracked（含 `blocks.py`、`properties.py`、`blocks.yaml`、`test_blocks.py`、`test_mechanisms.py`、`test_properties.py` 等核心模块与测试）。
   - 风险：P1 功能（砌块、性质、机理）几乎全未入库。一旦误操作或同步失败，将丢失当前全部增量，且无法追溯迭代历史。
   - 建议：尽快提交一个完整快照（先确认 `aizynthfinder.log` 等日志是否应忽略）。

2. **历史报告与当前规则库版本不同步**
   - 证据：`out/reports/long45-f5448b/v2.md` 的 frontmatter 为 `rules_version: ...@2026-12-10.2`，而当前规则库为 `...2026-12-10.3`；`sequence_risks.yaml` 与 `mechanisms.yaml` 均为 modified 状态。
   - 风险：`out/` 中的结论基于旧规则，若被当作最终判断引用，会与工具当前行为不一致。
   - 建议：重大规则变更后重跑代表性案例，或给历史报告加"基于旧规则版本"的显著标记。

### P-1 · 需要你决策

3. **"电子流箭头"需求自相矛盾（需求层，非代码缺陷）**
   - 需求定义 v2 第 1.2 节要求"电子流箭头 + 文本解释 + 来源文献"；同一文档另处要求"不得自动生成箭头"；README 第 218 行已指出矛盾并按保守口径执行（纯文本 + 人工标注入口）。
   - 需你定夺：接受当前纯文本机理，还是补充"人工绘制 / 预置静态箭头图"能力。

4. **P1-9 交互绘图（Ketcher）与 P1-10 内部数据接入未实现**
   - 当前以 SMILES/别名 + RDKit 输入、以 `manual.yaml` 人工填写代替。
   - 需你确认：这两项是否确为必要；若必要，是否维持"个人工具、本地 Python"定位。

5. **AiZynthFinder 环境变量的持久化**
   - README 载明需设置 `PEPSYNTH_AIZYNTHCLI` 与 `PEPSYNTH_AIZYNTH_CONFIG` 指向 `D:\aizynth_data\`。当前主 Python 未验证这些变量是否已配置；未配置时报告只会写"未接入"。
   - 建议你确认环境变量已持久化，否则砌块规划永远停在"未接入"。

### P-2 · 提示与优化

6. **pytest 缓存残留**：`.pytest_cache/v/cache/lastfailed` 含已修复测试的失败记录，建议清理避免误读。
7. **`out/` 与 `data/` 的产物边界**：报告与回测产物在工作区内持续累积，建议在 `.gitignore` 中明确哪些产物入库、哪些仅本地留存。
8. **README 用例数**：README 称 244 个用例，实测测试函数 109 个、参数化后缓存节点 245 个。二者口径不同，建议在 README 注明"244 为参数化展开后的用例数"。
9. **砌块评分权重为本工具自定**：`blocks.yaml` 的权重与分档阈值是启发式，报告已如实标注，但不得据其等级直接下采购或放行结论。

---

## 7. 整改建议（按行动顺序）

1. **立即**：提交一个完整 git 快照，消除 24 个文件的未提交风险。
2. **本轮内**：安装 `pytest`/`PyYAML` 后重跑全量测试，清理 pytest 缓存，确认 245 用例全绿。
3. **短期**：重跑 1–2 个代表性案例（长肽 + 含非天然残基）刷新 `out/` 报告，使其与 `2026-12-10.3` 规则库一致。
4. **决策后**：就上述 P-1 三项给出明确选择，再决定是否进入 P1-9/P1-10 开发或维持现状。
5. **持续**：每次修改规则 YAML 后执行 `python -m pepsynth rules` 记录版本，并把版本号写入对应的验证记录。

---

## 8. 审查边界

- 本轮为**静态审查 + 产物核验**，未重新执行 pytest、未逐条重跑分析；结论中的"已实现"指代码存在且逻辑自洽，不等于本轮实测通过。
- 机理文献的 DOI 核实来自仓库自身的 `verification_note`（标注 Crossref 2026-12-10 核对），本轮**未独立复核 DOI 真伪**。
- `data/public/structures_report.md` 仅作存在性核验，未逐条审阅结构校验结果。
- 上述边界不构成对工具可用性的否定；它们界定了本次审查的证据强度。

---

## 9. 整改复核（2026-12-12）

> 复核对象：本报告第 6 节 P-1 第 5 条、P-0 第 2 条、P-2 第 6/8 条四项整改；复核日期 2026-12-12。
> 复核方式：注册表读取 + 环境变量状态实测 + 产物核对 + 全量 pytest 重跑。

### 9.1 四项整改逐项结论

| 项 | 整改要求 | 复核结果 | 判定 |
|---|---|---|---|
| P-1 第 5 条 | 持久化 `PEPSYNTH_AIZYNTHCLI` / `PEPSYNTH_AIZYNTH_CONFIG` | 已写入用户级环境变量并经注册表 `HKCU\Environment` 读回确认：`CLI=D:\ai项目\多肽合成\.aizynth\Scripts\aizynthcli.exe`、`CONFIG=D:\aizynth_data\config.yml`；两路径均真实存在。实测 `_route_status`：无变量时"未接入"，注入变量后"已运行"（子进程成功调用引擎）。**注意**：新开终端可继承；已在运行中的终端需重开或在新会话中生效。 | ✅ 完成 |
| P-0 第 2 条 | 重跑 1–2 个代表性案例刷新报告版本 | `out/reports/long45-f5448b/v3.md`（45 残基长肽）与 `aib-demo-fd5e24/v3.md`（含 Aib 非天然残基）frontmatter 均为 `sequence_risks@2026-12-10.3 / mechanisms@2026-12-10.3 / blocks@2026-12-11.1`，`date` 为 2026-12-12T00:12，v1/v2 旧版保留未覆写（`supersedes` 链完整）。风险数由 v2 的 6 项变为 v3 的 7 项，证明为真实重算而非复制。两类代表性场景（长肽／非天然残基）均已覆盖。 | ✅ 完成 |
| P-2 第 6 条 | 清理 pytest `lastfailed` 残留 | `.pytest_cache/v/cache/` 现仅存 `nodeids`，`lastfailed` 文件已不存在。 | ✅ 完成 |
| P-2 第 8 条 | README 注明用例数口径 | `README.md:128` 已改为 `tests/  244 个用例（参数化展开后；109 个测试函数）`，与实测一致（静态函数 109 个，参数化后 244 条）。 | ✅ 完成 |

### 9.2 附带澄清（对第 5 节的修正）

第 5 节曾记录"依赖安装受环境安全策略拦截，未能实测 pytest"。本轮复核中，`pip install pyyaml / pytest / numpy` 均执行成功（numpy 首次因下载速率约 28.5 kB/s 耗时约 8 分钟，非策略拦截）；Pillow 仍缺失但未被测试触及。因此该判断予以修正：**依赖可安装，测试已实测，原"建议补做验证"项现已完成**。

### 9.3 全量测试实测结果

```
环境：Python 3.13.14 + pytest 9.2.0 + PyYAML 6.0.4 + numpy 2.5.5 + rdkit 2026.09.3 + peptacular 5.2.0
命令：cd D:\ai项目\多肽合成 && python -m pytest -q
结果：244 passed in 1.89s
```

首次运行在缺 numpy 时为 `236 passed / 8 failed`，8 项全部集中于 `tests/test_blocks.py`，根因为 `ModuleNotFoundError: No module named 'numpy'`（rdkit 前置依赖缺失），非代码缺陷；补齐 numpy 后全绿。此结果同时反证第 5 节"245 用例节点"缓存口径——实际执行 244 条，README 口径正确。

### 9.4 复核后仍待处理

1. **P-0 第 1 条（git 未提交）**：已由 `a840287 补齐 P1 三项` 提交解决；当前工作区仅 `README.md` 一处未提交（即第 8 条口径改动），建议一并提交收尾。
2. **P-1 第 1/2/3 条需求决策**（电子流箭头、Ketcher 绘图与内部数据接入、环境变量以外的需求层问题）仍待用户定夺，本轮未涉及。
3. **环境变量作用域**：注册表已持久化，但复核进程自身未继承（进程级为空）；这是 Windows 环境变量的正常行为——请在新开终端验证 `python -m pepsynth block Aib`，不应再出现"未接入"。
4. **Pillow 缺失**：rdkit 2026.09.3 声明依赖 Pillow，当前未安装；测试未触及，但若后续启用砌块结构图渲染功能需补装。

---

## 10. 第二轮全面审查（2026-12-13）

> 审查对象：`D:\ai项目\多肽合成`，自 12-11 初审后新增的 4 个提交（`1fbc616` → `d843c5b`）。
> 审查基准不变：需求定义 v2（多肽优先）+ 需求汇总表 + 本报告第 1–9 节。
> 审查方式：全量源码审阅（新增 2 模块 + 2 测试文件 + 7 张 SVG）+ 全量 pytest 实测 + CLI 端到端验证 + 产物/版本核对。

### 10.1 结论（结论先行）

**本轮新增的三项功能均正确回应了初审遗留的 P-1 决策项，代码质量维持既有水准，全量测试 256 项全绿；需求层的主要矛盾（电子流箭头）已获妥善折中。剩余问题降级为工程提示（报告版本再次脱节、环境变量作用域、文献 DOI 表述待核实），无阻断性缺陷。**

评级更新：**功能完整度 A ／ 工程健壮性 B+ ／ 可交付状态 B+**（较初审 C+ 提升，主因 git 已整洁、测试实测通过、P-1 决策项落地）。

### 10.2 新增功能与需求决策闭环

| 初审遗留项 | 本轮实现 | 判定 |
|---|---|---|
| P-1 第 1 条：电子流箭头需求矛盾 | `464d013` 提供 7 张静态预置 SVG（草稿），`reviewed` 门控 + 报告资产复制；运行时不生成箭头，未复核显式标注「草稿—待人工复核」；`loader.py` 对 diagram 做路径穿越防护与格式白名单；`test_diagrams.py` 覆盖 5 项断言 | ✅ 妥善折中，矛盾解除 |
| P-1 第 8 条：性质预测深化 | `d843c5b` 新增 `property_models.py`（独立环境子进程调用 PeptiVerse）+ `tools/peptiverse_predict.py`（最小无 cuML 模型集 6 个）；适用域白名单（仅标准 20 种 L-氨基酸）、失败只报状态不伪造数值、来源与适用域全程留痕 | ✅ 实现且边界严谨 |
| P-1 第 2 条：Ketcher 交互绘图 | 仍未实现 | ⚠️ 维持未决（见 10.5） |
| P-0 第 2 条：报告版本同步 | 本轮机理版本升至 `mechanisms@2026-12-12.1`，但 `out/` 三份报告仍为 `@2026-12-10.3` | ⚠️ 再次脱节（见 10.4） |

新增实测证据（提交 `85d74d7`）：Fmoc-Gly/Ala/Lys(Boc) 共 43 条 AiZynthFinder 真实路线，原始输出 `aizynth_raw.json` 全量保留，报告只做事实统计不做质量结论——延续"不自动下结论"原则。

### 10.3 运行验证（本轮实测）

```
环境：Python 3.13.14 + pytest 9.2.0 + PyYAML 6.0.4 + numpy 2.5.5 + rdkit 2026.09.3 + peptacular 5.2.0
命令：python -m pytest -q  →  256 passed in 3.50s   （较上轮 244 增加 12 项，全绿）
端到端：python -m pepsynth analyze DG --peptiverse --stdout
  - 未配置环境变量时：性质预测写「未接入（未配置 PEPSYNTH_PEPTIVERSE_PYTHON/ROOT）」，毒性/膜通透性仍「未知—待验证」，无伪造值。
  - 机理节显示「电子流示意图：静态预置，草稿—待人工复核；非自动生成」+ SVG 链接 + 注「运行时不生成箭头」。
适配器实测（property_models.run_peptiverse）：
  - config() 正确读取用户级环境变量；is_canonical 对修饰序列返回 False。
  - 标准序列在超时时返回「运行失败（超时 2s）」，修饰序列返回「不适用（不下发模型）」，均无伪造数值。
```

### 10.4 本轮发现的问题

**P-1 · 建议处理**

1. **历史报告再次与规则库版本脱节**：`out/` 下 `aib-demo-fd5e24/v3`、`long45-f5448b/v3`、`stage1-demo-c90f24/v2` 的 `rules_version` 均为 `mechanisms@2026-12-10.3`，当前已升至 `@2026-12-12.1`。经 `git show 464d013` 核实，本次升级仅新增 diagram 字段，未改 pathway／抑制策略／文献，**故风险与结论内容不受影响**，但报告缺少示意图一节且 frontmatter 版本显示旧值。建议重跑 1–2 个代表性案例刷新版本（旧版自动保留）。

2. **PeptiVerse 环境变量作用域**：注册表已持久化 `PEPSYNTH_PEPTIVERSE_PYTHON=D:\ai项目\多肽合成\.peptiverse\python.exe`、`PEPSYNTH_PEPTIVERSE_ROOT=D:\peptiverse`，路径均存在；但当前运行中的终端未继承（与 AiZynthFinder 同类现象）。需新开终端验证 `python -m pepsynth analyze ACDEFGHIK --peptiverse`；首次运行需下载 ESM-2 650M ≈2.5 GB，超时默认值 1800 s。

3. **PeptiVerse 文献 DOI 表述待核实**：`property_models.py:53` 与 `tools/peptiverse_predict.py:53` 写入 `paper_doi = 10.64898/2025.12.31.697180`（预印本平台前缀），而 README:188/192 称「Nat Commun 2026」。两处表述不一致，本轮未独立核验 DOI 真伪。建议确认到底是预印本还是正式发表，并统一表述——这关系到"每条结论带来源"的可信度。

**P-2 · 提示**

4. **Ketcher 交互绘图（P1-9）**仍未实现；若用户确认不需要，应在需求文档与 README 中正式关闭该项，避免长期挂账。
5. **Pillow 缺失**依旧（rdkit 声明依赖，测试未触及）。
6. **机理示意图全部 `reviewed: false`**：7 张图均标注草稿，需人工逐张复核后在 `mechanisms.yaml` 翻转标记并记录复核人与日期；在此之前报告应只作学习参考，不作机理定论引用。

### 10.5 复核后仍待处理

1. **需用户操作**：新开终端验证两个外部模型/引擎（AiZynthFinder `block Aib`、PeptiVerse `analyze ACDEFGHIK --peptiverse`）；重跑 1–2 个代表性案例刷新 `out/` 报告至 `mechanisms@2026-12-12.1`；逐张复核 7 张机理图。
2. **需用户核实**：PeptiVerse 的 DOI 与发表状态，统一 README 与代码中的表述。
3. **需用户决策**：Ketcher 交互绘图是否关闭；至此初审 P-1 三项决策已有两项落地（电子流箭头、性质预测），仅余 Ketcher 一项。
4. **工程卫生**：git 工作区当前干净（无未提交改动），建议保持每次改动即提交；规则 YAML 变更后执行 `python -m pepsynth rules` 记录版本并同步重跑产物。
