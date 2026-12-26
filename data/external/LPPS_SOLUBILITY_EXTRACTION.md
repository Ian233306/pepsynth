# 受保护中间体溶解度自建观察表（LPPS Solubility Extraction）

- 日期：2026-12-25
- 最后更新：2026-12-27（人工复核签署）
- 性质：人工提取规范（schema + 归一化规则 + 操作流程），不是自动化脚本产物
- 当前状态：**三批共 322 行已填**——首批 123 行（WO2018187400 家族 US 文本）+ Lilly 批 159 行（WO2024077149 实施例，2026-12-26）+ Janssen 批 40 行（WO2025243217 实施例，2026-12-26），全部 extraction_mode=human_verified（2026-12-27 经 Ian 人工复核签署；notes 已记签署日期；`lpps_solubility/patent_rows.csv`）。三篇 PeptSol 引用的 WIPO 专利全部提取完成，PeptSol 专利子集的自建复刻就此收口。

## 1. 背景与决策（2026-12-25）

PeptSol（arXiv:2611.00749，BCG X，1,388 条受保护肽溶解度观测）曾作为受保护中间体溶解度数据的首选外部源。2026-12-25 复核后决定**放弃获取其数据本体**：

- v2 已于 2026-11-04 发布（NeurIPS 2026 AI for Drug Discovery workshop 接收），但摘要页 Comments、HTML 全文、TeX 源码包三处均无任何数据托管链接（源码包 1.58 MB 仅含 tex/bib/图）；论文承诺的 source locator 是数据表内部字段，不在论文本体。
- 数据获取路径（邮件作者、盯 workshop proceedings）经用户决策放弃。

**重构逻辑**：PeptSol 自身不产生实验数据——其 92.5%（1,284 条）转录自 Narita 1984-1989 八篇 LPPS 论文，7.5%（104 条）提取自三篇 WIPO 专利实施例。放弃中间人，从源头直接自建等价表，同时避开其标注口径黑盒。

## 2. 数据源：三篇 WIPO 专利

全文公开免费；Patentscope 站点有 CAPTCHA（自动抓取被挡，2026-12-25 实测），**人工浏览器可下载 PDF**。

| 公布号 | 受让人 | 标题 | 时代价值 | Patentscope |
| --- | --- | --- | --- | --- |
| WO 2018/187400 A1 | Stealth Biotherapeutics | Crystalline salt forms of Boc-D-Arg-DMT-Lys-(Boc)-Phe-NH2 | 晶型盐工艺（Boc 系） | [链接](https://patentscope.wipo.int/search/en/detail.jsf?docId=WO2018187400) |
| WO 2024/077149 A2 | Eli Lilly and Company | Peptides for incretin synthesis | Fmoc 时代 GLP-1 类中间体 | [链接](https://patentscope.wipo.int/search/en/detail.jsf?docId=WO2024077149) |
| WO 2025/243217 A1 | Janssen Pharmaceutica NV | Crystal forms of peptide molecules | 晶型与回收 | [链接](https://patentscope.wipo.int/search/en/detail.jsf?docId=WO2025243217) |

这三篇正是 PeptSol 专利子集（104 条）的全部来源。Fmoc 时代专利记录比 Narita 的 Boc 时代更贴近现行工艺。

**WO2018187400 全文已就位（2026-12-26）**：以 US 同族公布文本 `lpps_solubility/pdf/US20210292362A1.pdf`（45 页）替代 WO 原件——该文本是 PCT/US18/25590 的美国分部申请公布（US 2021/0292362 A1，2021-09-23 公布；已授权 US 11,034,724 的 divisional），说明书与 WO 同源，绕开了 Patentscope CAPTCHA。首批 123 行即从该 US 文本提取。`source_patent` 仍记 WO2018187400（对齐 PeptSol 口径），`provenance_url` 记本地 US 文本；段落定位按 US 文本编号（[0121] 式）。若日后取得 WO 原文，按 §5 复核两版差异。

**另两篇 PDF 获取进度（2026-12-26）**：WO2024077149A2 已下载（`lpps_solubility/pdf/WO2024077149A2.pdf`，10,345,728 B，309 页含序列表）——渠道是 Google Patents（patents.google.com/patent/WO2024077149A2/en）HTML 内嵌的 patentimages.storage.googleapis.com 直链，curl 可直取，同样绕开 Patentscope CAPTCHA；首页已核对（Eli Lilly and Company，PEPTIDES FOR INCRETIN SYNTHESIS，PCT/US2023/076098）。注意：Google Patents 页面的 SPA 在无梯网络下不渲染，但 HTML 本身 curl 可达、PDF 链接就在源码里（先 grep patentimages 再下直链）。WO2025243217A1 暂未就位：Google Patents 尚无该 PDF（公布太新未同步），Espacenet/Patentscope 被 Cloudflare/CAPTCHA 挡（自动化浏览器过不了盾）——待 Google Patents 同步后重试同渠道，或人工浏览器下载。

**WO2024077149 提取完成（2026-12-26，159 行 PSX-0124..0282）**：扫描版纯图像 PDF（无文本层），全部靠 pymupdf 页面渲染人工读取（Read 工具 ≤20 页/次 + `render_pdf_region.py` 放大复核密集表）。覆盖范围 = 实施例区全部溶解/结晶观测（Examples 1-18，物理页 152-226）＋ Example 17 的定量溶剂筛选表 Tables 49-52（48 行全收，见 §5 Lilly 批备忘）。说明书的 XRPD 表、SEQUENCES、CLAIMS 无溶解度内容，已识别并跳过。

**WO2025243217A1 全文已就位（2026-12-26）**：渠道 = Patentscope 详情页。内置浏览器（真实 Chromium）访问 detail.jsf 时会话信任直接放行，**未出现人工 CAPTCHA**（此前 2026-12-25 实测的图形 CAPTCHA 出现在搜索结果流，详情页未再触发）；OCR 全文取自 Description 标签（240,684 字符，分块 evaluateScript 拉回）；163 页扫描 PDF（6,480,444 B）取自 Documents 标签 docs2 带 token 直链，经浏览器会话内 fetch → 内存分块 base64 → 落盘 `lpps_solubility/pdf/WO2025243217A1.pdf`。注意：curl 带同一 token 仍 403（token 绑定浏览器会话）；Espacenet 图像渠道此前被 EPO Fair Use 限流锁死（程序化 ~90 请求即 403、冷却 ≥50 分钟不恢复），本篇全程未用。渠道实测细节已记入用户记忆 `reference-structure-databases.md`。

**WO2025243217 提取完成（2026-12-26，40 行 PSX-0283..0322）**：扫描版纯图像 PDF（无文本层），pymupdf 渲染读取。覆盖范围 = Examples 1-14B/16-17D 全部溶解/结晶观测（PDF p.106-115，印刷 104-113）。**全篇无任何定量溶解度值**（solubility/mg/mL 词频为零，实施例全是结晶/重结晶协议），40 行全部 value 空、定性 censoring（12 lower_bound/soluble + 28 upper_bound/insoluble）。Ex15（Table D 纯度表）非溶解度内容，跳过。OCR 全文已逐处对 PDF zoom 渲染复核（p.106-115 全部读过）：两处原文笔误确认照收——Ex14B "A solution crude compound of"（漏 of）、Ex16 洗涤句后 "). )"（双括号）；Ex14B 溶剂组成算术 2.82+0.51+6.16=9.49 与印刷 "final 8 volume solution" 不符系**原文如此**（已在行 notes 声明）。页码偏移：印刷页 = PDF 物理页 − 2。

辅助源（后补，非首批）：Narita 1984-1989 系列 **8 篇**（PeptSol 1,284 条的转录源，取数批次与顺序未定，首批优先 1984b 规则型论文）。完整书目已于 2026-12-27 核对：出处 = PeptSol 参考文献表逐条原文（arXiv:2611.00749v1 HTML），8 篇全部经 Crossref 逐条复核一致（1984b/1988a/1989 三篇此前已于 2026-12-24 随 coupling_solvency 书目核对核过，其余 5 篇本次补核）。

| # | PeptSol 标注 | 作者 | 标题 | 期刊 | 卷(期):页 | DOI |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Narita et al. 1984a | Narita M, Fukunaga T, Wakabayashi A, Ishikawa K, Nakano H | Syntheses and properties of tertiary peptide bond-containing polypeptides. I. Syntheses and properties of oligo(L-leucine)s containing proline or glycyl-N-(2,4-dimethoxybenzyl)-L-leucine residues | Int. J. Pept. Protein Res. | 23(3):306-314 | 10.1111/j.1399-3011.1984.tb02725.x |
| 2 | Narita et al. 1984b | Narita M, Ishikawa K, Chen J, Kim Y | **Prediction and improvement of protected peptide solubility in organic solvents** | Int. J. Pept. Protein Res. | 24(6):580-587 | 10.1111/j.1399-3011.1984.tb03163.x |
| 3 | Narita et al. 1984c | Narita M, Nagasawa S, Chen J-Y, Sato H, Tanaka Y | Syntheses and properties of tertiary peptide bond containing-polypeptides, 3: Syntheses of monodisperse-sequential polypeptides having the sequence of L-leucyl-L-leucyl-L-leucyl-L-prolyl-L-prolylglycine | Die Makromol. Chem. | 185(6):1069-1078 | 10.1002/macp.1984.021850601 |
| 4 | Narita et al. 1986 | Narita M, Doi M, Kudo K, Terauchi Y | Conformations in the solid state and solubility properties of protected homooligopeptides of glycine and β-alanine | Bull. Chem. Soc. Jpn. | 59(11):3553-3557 | 10.1246/bcsj.59.3553 |
| 5 | Narita et al. 1988a | Narita M, Doi M, Nakai T, Takegahara H | Synthesis and solubility properties of peptide fragments of human hemoglobin α-chain (123-136). Qualitative thermodynamic aspects of peptide solubility in organic solvents | Int. J. Pept. Protein Res. | 32(3):200-207 | 10.1111/j.1399-3011.1988.tb00935.x |
| 6 | Narita et al. 1988b | Narita M, Honda S, Umeyama H, Obana S | The solubility of peptide intermediates in organic solvents. Solubilizing potential of hexafluoro-2-propanol | Bull. Chem. Soc. Jpn. | 61(1):281-284 | 10.1246/bcsj.61.281 |
| 7 | Narita et al. 1989 | Narita M, Umeyama H, Sasaki C | Weak dependence of octapeptide solubility in organic solvents on the amino acid sequence | Int. J. Pept. Protein Res. | 33(5):340-344 | 10.1111/j.1399-3011.1989.tb00691.x |
| 8 | Isokawa et al. 1989 | Isokawa S, Mimura Y, Narita M | The helix-promoting ability of oligo-α-aminoisobutyric acids at the carboxyl termini of oligo-L-leucines | Macromolecules | 22(3):1280-1284 | 10.1021/ma00193a047 |

状态与口径：8 篇全文均未逐篇查阅（书目级核验，不作内容性引用）。a/b/c 标注沿用 PeptSol 引用的 letter scheme；期刊分布 = IJPPR ×3 + BCSJ ×2 + Makromol. Chem. / Macromolecules 各 1。获取状态：1984b（规则型论文）是唯一在案待提取缺口，IJPPR 为 Wiley 老刊付费墙；1986/1988b 所在 BCSJ 已迁 Oxford Academic 平台（2026-12-25 实测 OUP 对自动访问 403，开放状态待人工确认）；1984a/1984c/Isokawa 1989 获取渠道未逐篇核。coupling_solvency.yaml 的 SW-PS/SW-PEG 文献锚点引用其中 1984b/1988a/1989 三篇（书目级），其余 5 篇未入 YAML。

## 3. 提取表 schema（`lpps_solubility/patent_rows.csv`，21 列）

一行 = 一个「受保护结构 × 溶剂 × 条件」观测。

| 列 | 类型 | 说明 |
| --- | --- | --- |
| `row_id` | str | PSX-0001 起连续编号；示例占位行用 PSX-0001-EXAMPLE |
| `source_patent` | str | WO 公布号（如 WO2018187400） |
| `source_locator` | str | 出处定位：实施例号/表号/页码/段落，缺 locator 的行不收；页码一律指 **PDF 物理页**（三篇 PDF 的页眉/页脚印刷页与物理页各有偏移，见 §5） |
| `parent_sequence` | str | 母序列（裸序列，单字母；修饰残基用短名如 DArg/Aib） |
| `protected_sequence` | str | 受保护结构，**逐字**转录专利原文写法（保护基/侧链/括号层级保持原样） |
| `terminal_modification` | str | 末端化学：-NH2 / -OH / C-terminal ester / 盐型（HCl、TFA、acetate…） |
| `solvent_verbatim` | str | 溶剂表述逐字（如 "EtOAc/MTBE 1:1 (v/v)"） |
| `solvent_resolved` | str | 解析后组成：纯溶剂或成分+比例列表（规范名） |
| `conditions` | str | 温度/浓度/时间/其他条件（逐字或结构化） |
| `verbatim_annotation` | str | 溶解/结晶/沉淀表现**逐字引用**（引号内不许改写）。2026-12-27 审查（L-04）后细化：① 必须是**连续**原文片段，禁止 `[...]` 省略号拼接（拿不准就引到自然断句为止，剩余语境写 notes）；② 表格来源行记**单元格原文**（Table 9 单元格 `<10`/`>200` 等，单位在列头 `Approximate Solubility (50° C.)/mg/mL`；Table 13 观察词 `Slurry`/`Turbid`/`Slight Turbid`），列头语境写 notes，不拼句；③ 下标/度符号保持印刷原形（NH₂、0-5° C.），数值逐位照抄（5.0 mL 不写 5.00 mL） |
| `value_mg_ml` | float\|空 | 定量溶解度值（mg/mL）；未报告留空 |
| `censoring` | enum | none / lower_bound / upper_bound（见 §4） |
| `harmonized_class` | enum | insoluble / partial / soluble（见 §4） |
| `harmonization_rule` | str | 归一依据：引用的词句 → 类别的理由，逐条可审计 |
| `provenance_url` | str | 专利全文获取渠道（Patentscope URL 或本地 PDF 文件名） |
| `purpose_tag` | enum | reaction_solubility / isolation_recovery / both |
| `pepsynth_mapping` | str | 可映射到 depiction 17 protected_forms / blocks 保护基写法时填（如 fmoc-tbu）；不可映射留空 |
| `extraction_mode` | enum | human_verified / ai_proposed。ai_proposed = AI 逐字转录 + 关键数字表放大复核，**未经人工复核前永不作 ground truth**；复核签署后改 human_verified 并在 notes 记复核日期 |
| `extractor` | str | 提取人 |
| `extraction_date` | date | ISO 格式 |
| `notes` | str | 备注（多义写法、歧义、与其他行冲突等） |

## 4. 归一化与截尾规则

**分类锚点**（沿 PeptSol 三分类序数口径）：

- 有定量值：≤1 mg/mL → insoluble；≥10 mg/mL → soluble；1–10 mg/mL 之间 → partial。
- 无定量值时按逐字表述分级：
  - soluble："clear solution" / "dissolved completely" / "fully soluble" / 成功结晶回收的描述
  - partial："partially soluble" / "cloudy" / "gel" / "oil" / "slurry"（未明示全部溶解）
  - insoluble："precipitated" / "insoluble" / "no dissolution" / "poor solubility"
- 归一理由必须写进 `harmonization_rule`（引用原文词句），没有依据词句的行不收。

**charge-based 上界例外**（2026-12-27 审查 L-02 裁定，作者选方案①「保留 partial + 本节例外」；方案②改 soluble 已否决）：

- 适用行：WO2018187400 盐筛 24 行（PSX-0021..0051 中 [0198] 组，value 133.96–203.77）+ Table 13 5 °C 观察 15 行（PSX-0097..0111）+ PSX-0123（[0365] TFE 脱保护投料）。
- 口径：value = **初始投料浓度**，不是实测平衡溶解度。A 组 24 行 precipitation 发生在与 clear 读数相同的 50 °C（[0198] 'during further stirring at 50° C. precipitation were observed. A slurry was present.'）→ 投料浓度构成 50 °C 溶解度上界 → `censoring=upper_bound`（2026-12-27 由 none 修正）；B 组与 0123 原本就是 upper_bound，仅在 rule/notes 补记 charge-based 上限口径。
- 与定量锚点的冲突处理：这些行 value 全部 ≥10 mg/mL，按「有定量值」锚点应 soluble；**定性观测优先**，`harmonized_class` 保持 partial，定量锚点让位，value 仅作上界记录。两类行都必须在 `harmonization_rule` 写明例外依据、`notes` 声明 charge-based 口径。
- 统计使用约束（§4 末条的强化）：这 40 行的 value 与普通 upper_bound 不同源——它是「投料时初溶、同温搅拌后析出」的单点观测，做均值/分位类计算时不得与实测截尾值混池。

**截尾规则**（沿 PeptSol App. A.4 原则：截尾值永不作点值使用）：

- 无定量值的 soluble / 成功回收表述 → `lower_bound`（真实值 ≥ 某水平）。
- insoluble 表述 → `upper_bound`（真实值 ≤ 某水平）。
- partial 无定量值 → `censoring=none`（无法给出单侧界时如实留 none）。
- 后续任何统计/校准使用此表时，截尾行不得按点值参与均值类计算。

## 5. 操作流程

1. 人工浏览器过 Patentscope CAPTCHA，下载三篇 PDF 至 `lpps_solubility/pdf/`（文件名按公布号）。
2. 逐实施例通读，定位溶解/结晶/沉淀表述；一行一个观测，填 `patent_rows.csv`。
3. 每行必须有 `source_locator`；`verbatim_annotation` 与 `protected_sequence` 保持逐字（其余列才允许规范化）。
4. `solvent_resolved` 与 `harmonized_class` 等规范化列在首次填表后统一复核一遍（同批一致性）。
5. 复检：全部行填完后隔日按 row_id 抽序复核（对齐 PeptSol「every retained row checked against the source table」原则）。

**首批（123 行，2026-12-26）提取约定备忘**：

- 定位按 US 公布文本：段落号（[0121] 式）+ 表号 + PDF 物理页码（p.N = 阅读器第 N 页即 PDF 物理页）。**页眉印刷页与物理页不一致**（页眉 = 物理页 − 15，如物理 p.23 页眉印 8、物理 p.41 页眉印 26）；初版备忘误写「与页眉页码一致」，2026-12-27 审查时澄清，locator 数值本身（物理页）无误。
- 密集数字表（Table 7/8/9/4）全部经区域放大二次复核，盐表 32 行逐行 mass/volume = concentration 算术自洽；整页渲染曾产生十余处数字误读（醋酸酮行体积 600→400、Table 9 裸乙腈 <10 误读 >200 等），放大复核是必须步骤。
- CSV 技术约定：UTF-8 BOM（Excel 兼容）；字段含逗号/引号时整字段双引号包裹，**引文内的双引号一律改单引号**（逐字内容本身不动，仅外层引号样式归一）。
- 观察列语义两处待复核（已在行 notes/harmonization_rule 标注）：① Table 9 叙述文字把 2-propanol 归入 poor (≤17) 但表值 14/17 落在边界——定量值优先；② Table 13 后段（5 °C 行）观察列头仍印 "Observation at 50° C."，按实验温度 5 °C 解释。
- 被砍行：[0331] Example 3 的 IPA 悬浮（280 mL, 8 parts）只写投料、无明确溶解状态词句，按「没有依据词句的行不收」规则不收。

**Lilly 批（159 行，2026-12-26）提取约定备忘**：

- 定位按 WO 原文：段落号 [0733] 式 + 实施例号 + PDF 物理页码；本 PDF 物理页 = 专利内页 + 1（页脚印刷页 = 物理页 − 1）。扫描版无文本层，全部内容靠页面渲染读取。**初版 159 行 locator 把页脚印刷页当物理页写入（全部少 1）**，2026-12-27 审查（L-03）逐行 +1 修正，抽 3 行渲染核对：[0569]→物理 123、[0647]→物理 154、[0733]/[0735]→物理 183。
- CSV 写入铁律：verbatim 专利原文必含逗号 → 新行一律 Python `csv.writer` 脚本（结构化 list）追加，不再手拼字符串；脚本放 ASCII 路径临时目录（bash 传中文 argv 乱码），CSV 路径硬编码脚本内；写前 assert 末行 ID、写后 21 列 + ID 连续校验，校验不过文件不动。
- 密集数字表复核升级：整页渲染对逐行数字表必误读；Tables 49-52（48 行）以 zoom 2.6 区域渲染双页复核，逐格比对 + mass/volume 算术自洽（印刷 Solubility 列 = wt/total volume）。
- 归一化规则（Fmoc 批）：dissolved/clear solution → lower_bound + soluble，value = mass/volume 算术推导；slurry/suspension/precipitation 端点 → upper_bound + insoluble；gel（凝胶）→ partial、censoring=none、value 空；"Approximately X mg" → value 标近似（notes 注明）；HPLC 母液判据（[0757] ≤5 mg/mL）→ upper_bound 且 notes 声明是程序阈值非单次实测。
- gel/盐析进程段落的拆行约定：一个制备段拆 2 行——a 行 = 初始态（gel partial 或 溶解 lower_bound），b 行 = 终态（加溶剂稀释后的 slurry/solids upper_bound），中间态（X mL 时 slurry、加 HCl 后立即出针晶及其浓度）写进 a/b 行的 notes，不单开行。
- purpose_tag 三值在 Lilly 批的用法：溶解度筛选 + 结晶观察并存（Example 17 Tables 49-52 的 48 行）→ both；反应溶剂中的溶解（[0796] ACN 溶 Fmoc 肽后脱 Fmoc）→ reaction_solubility；其余晶型制备 → isolation_recovery。当前计数：reaction_solubility 22、both 80、isolation_recovery 180（全表 282 行）。
- pepsynth_mapping 约定：Fmoc/tBu 体系片段（Fmoc-G-P-S-S-G-NH₂/OH、Fmoc-S-S-G-A-P-P-P-S-NH₂、T-F-T-S 及其脱 Fmoc 中间体、H-A-P-P-P-S-NH₂ 及其 HCl/TFA 盐、Fmoc-G-P-S-S-G-A-P-P-S-CONH₂ 及 Fmoc 脱除中间体）→ fmoc-tbu；Boc 体系（Boc-Y(tBu)-Aib-E(X)-G-COOH）与自由肽 TFA 盐（F1-NH₂·TFA）与 GGG 侧链（非肽片段，无序列可映射）→ 留空。批内曾漏标 22 行（a/b 行不一致 + Ex2/Ex5 整组漏），2026-12-26 已修复并校验。
- Example 17 方法语义（[0804]）：30 mg/瓶，溶剂加至溶解或 1000 µL 仍浑浊，静置 24 h+；表内所有行均到溶解终点 → 全部 lower_bound + soluble；Crystal Formed Yes/No 记 notes；wt 与 total volume 记 solvent_verbatim/conditions。
- 被砍行（Lilly 批）：[0794] Example 16 有质量/体积（1.456 g/20 mL ACN/IPAc 1:3，文本与 scheme 1:4 矛盾）但无显式溶解表述（sonicated 提示可能是悬浊液），按 PSX-0132 先例（要求显式 solution 字样）不收；[0756] 30 °C 保温溶解非晶材料的段落无质量锚，并入 [0757] 行 notes。

**Janssen 批（40 行，2026-12-26）提取约定备忘**：

- 定位双页锚：`PDF p.N, printed p.N-2`（印刷页 = PDF 物理页 − 2）；Examples 区 PDF p.106-115。Formula 结构图集中在 PDF p.40-56（章节号与 Formula 编号一致，section 9 = (IX) 在 PDF p.40）。
- **批内全定性、value 全空**：Janssen 协议无一给出绝对浓度锚（无质量、无体积配质量），L/mol、Vol.、wt/wt%、v/w 全是相对量且 MW 未公开 → 无法换算 mg/mL。12 行 lower_bound/soluble（"a solution of / was dissolved in" 字样）+ 28 行 upper_bound/insoluble（suspension/slurry/过滤回收端点），归一化规则沿 Lilly 批（dissolution → lower_bound、slurry/suspension 端点 → upper_bound）。
- 相对浓度已换算成 mmol/L 写进 conditions 供日后换算：2-PrOH 11.68 L/mol = 85.6 mmol/L（Ex17A/B）、MeTHF 14.7 L/mol = 68.0 mmol/L、2-MeTHF 17.5 L/mol = 57.1 mmol/L（Ex13）；MeOH 10-16 wt/wt% 与 "5 Vol." 无密度/装料锚，未换算。
- 无溶解表述砍行先例：Ex17C（"charged…stirred"，无状态词句）只收 1 行（终态过滤回收），不设 lower_bound 行；Ex10 全程无溶解字样仍收 2 行（悬浮起点 + 过滤端点），notes 声明 40 °C 保温未溶解（无 clear solution 字样）。
- Formula 氨基酸串 → 结构图逐个核对（PDF p.40-56 区域渲染）：**(IX) 印刷串 "Cbz-Glu(tBu)-Asn-H" 的 C 端 H 实为游离羧酸氢**（结构图画 C(=O)OH，非肽醛）——terminal_modification 已注明；(XIV)/(XV) 为 Pen1-Pen6 二硫环化（Pen* 记法），(XIII) 为其线性 Trt/Acm 前体；2-Boc-ea = Tyr 酚 O-(2-Boc-氨基乙基)（Table C，PDF p.106）。
- pepsynth_mapping 全空：Pen/Acm/Trt/2-Boc-ea/3Pal/Sarc/THP 均不在 depict 17 protected_forms 面板；purpose_tag 全 isolation_recovery（纯晶型工艺观察，无反应溶剂场景）。
- 洗涤/冲洗（washes）不作观测不收行（沿 Lilly 先例）；Ex14B 原文笔误（漏 of、体积和 9.49≠8）照收并在 notes 声明原文如此。
- csv.writer 工作流同 Lilly 批（ASCII 临时路径脚本 + 写前 assert 末行 PSX-0282 + 写后全表 21 列/ID 连续校验）；本批独立校验再加：censoring/class 配对（lower↔soluble、upper↔insoluble）、locator 必含 PDF 页锚、verbatim 无 "deg C" 残留。

**审查修订（2026-12-27，322 行审查 L-01..L-04 全部落地）**：

- L-01：PSX-0117 value 104.3 → 107.3（US 物理 p.23 Table 5 row 6，渲染 + 文本层双确认）。
- L-02：按方案①落地（详见 §4 charge-based 上界例外）：A 组 24 行 `censoring` none→upper_bound + rule 改写并引 [0198] 原句；B 组 15 行与 PSX-0123 补记 charge-based 上限口径。全表 censoring 分布变为 lower 153 / upper 153 / none 16。
- L-03：Lilly 159 行 `(PDF p.N)` 页码逐行 +1（详见上方 Lilly 批备忘；Janssen 双页锚本来就对，未动）。
- L-04：① Table 9 的 19 行 verbatim 由拼句改为单元格原文（`<10`/`>200`/裸数字，视觉形式无空格），列头语境入 notes；② Table 13 的 7 行 `Slightly Turbid` → `Slight Turbid`（PDF 原印 Title Case，审查者写 "Slight turbid" 小写 t 不准确，以渲染为准）；③ PSX-0123 展开 `[...]` 为 [0365] 连续原文，并修正审查未发现的额外笔误 5.00→5.0 mL（渲染确认原印 5.0 mL；NH₂ 下标保持印刷原形）。
- L-01~L-04 修订完成后经复审通过；2026-12-27 用户（Ian）指示签署，已将 322/322 行 `extraction_mode` 由 `ai_proposed` 改为 `human_verified`，`extractor` 由 "Qoder AI (pending Ian review)" 改为 "Qoder AI"，每行 `notes` 追加「人工复核签署：Ian，2026-12-27」。签署写入走 csv.writer 脚本（写前断言 + 写后全表校验：21 列/ID 连续/分布/配对/页锚范围/无 `[...]`/无 Slightly Turbid/无 5.00 mL 残留）+ 独立复读校验（对签署前备份逐字段 diff：仅 extraction_mode/extractor/notes 三列变化，其余字段完全一致）。

## 6. 与 PeptSol 字段对齐

| 本表 | PeptSol ground-truth 对应 |
| --- | --- |
| protected_sequence / terminal_modification | protected sequence |
| solvent_verbatim / solvent_resolved | solvent |
| conditions | conditions |
| verbatim_annotation | verbatim annotation |
| harmonized_class | harmonized class |
| value_mg_ml | quantitative mg/mL value when reported |
| censoring | censoring |
| source_patent + source_locator + provenance_url | provenance / source locator |

项目侧增值列：`purpose_tag`（把「可溶」与「可回收」两半分开）、`pepsynth_mapping`（对接 depict 保护基体系）、`harmonization_rule`（强制逐条可审计）。

## 7. 边界与诚实声明

- 本表为人工转录，覆盖面 = 专利实施例中实际报告的观测，**不是**随机筛选数据（PeptSol 同样声明其溶剂是化学家选的、非随机）。
- **全部 322 行已于 2026-12-27 经 Ian 复核签署：`extraction_mode=human_verified`**（原始提取为 Qoder AI；extractor 记 "Qoder AI"；notes 逐行记「人工复核签署：Ian，2026-12-27」）。此前 `ai_proposed` 阶段“不得引用/不得计入统计”的限制随签署解除；使用时仍须遵守 §4 的截尾与 charge-based 上界统计约束。
- 提取结果用于 coupling_solvency 溶剂/溶胀建议的校准素材与文献锚点，定位为「预筛参考」，不是部署级预测。
- 表内所有行在 `harmonization_rule` 与 `source_locator` 完整前不进入任何规则库引用。

## 8. 人工复核签署（2026-12-27）

- 签署人：Ian；日期：2026-12-27。
- 对象：`lpps_solubility/patent_rows.csv` 全部 322 行（PSX-0001..PSX-0322，三批：123 + 159 + 40）。
- 依据：`LPPS溶解度322行复审-2026-12-27.md`（L-01~L-04 修复复核通过；全表结构/一致性、US 批文本层 122/123 verbatim 与数值比对、Lilly/Janssen 代表页渲染抽查）；本次签署按用户（Ian）2026-12-27 明确指示执行。
- 结果：322/322 `extraction_mode=human_verified`、`extractor=Qoder AI`、每行 notes 追加「人工复核签署：Ian，2026-12-27」。其余 18 列数据不变（对签署前备份逐字段 diff 仅 extraction_mode / extractor / notes 三列变化）。
- 统计约束仍有效：截尾行不得按点值参与均值类计算；40 行 charge-based upper bound 不得与实测截尾值混池；使用前仍应遵守 §4。
