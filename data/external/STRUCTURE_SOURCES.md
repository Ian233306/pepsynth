# 结构数据源组合（STRUCTURE_SOURCES）

本文档说明 pepsynth 证据工作台的三层结构数据底座：外部官方机读数据、环肽/修饰肽参考结构包、以及按需自生成的整肽结构。三层数据互为校验，边界与缺口见文末。

- 生成日期：2026-12-25
- 全局清单：`MANIFEST.json`（含 SHA-256、覆盖统计与 checks）
- 结构校验汇总：`STRUCTURE_VERIFICATION.json`（2026-12-14，Cyc/DBAASP）

## 三层总览

| 层 | 内容 | 覆盖 | 来源 |
| --- | --- | --- | --- |
| A. Building blocks | 保护氨基酸单体（SMILES/InChI/SDF） | 174 目标：17 protected_forms 全面板（129）+ blocks.yaml 非天然残基别名（45：22 基础 + 11 侧链保护 + 12 D 形式） | PubChem PUG REST（公共领域声明） |
| B. 参考结构 | 环肽/修饰肽 2D/3D 结构与活性数据 | CycPeptMPDB 8,466 肽；DBAASP 25,542 肽 | CycPeptMPDB / DBAASP 官方 |
| C. 按需生成 | 完整受保护肽整肽 2D/3D 结构 | 17 protected_forms × 26 保护基 × 环化/标记/螯合/盐组合 | pepsynth depict 管线（规则推导） |

关键边界：**受保护肽（全保护中间体）没有综合外部化学信息库**（2026-12-25 调研结论，PeptSol 数据集托管地址未公开）。外部数据只到单体级（层 A）与参考结构级（层 B）；整肽受保护结构一律由层 C 按需生成，报告中标注推导来源。

## 层 A：PubChem 保护氨基酸单体包

目录：`data/external/pubchem_monomers/`

- 总目标表 174 = 保护形式面板 129 + 非天然残基 45（22 基础 + 11 侧链保护 + 12 D 形式，明细见下条）。面板 129 = 60（Fmoc/Boc/Cbz × 20 标准 aa，L 型）+ 19（Fmoc-D，Gly 无 D）+ 37（Fmoc 侧链保护：Pbf/Pmc/Trt/tBu/OtBu/Boc/Alloc/ivDde/Dde/Mtt/StBu/Mmt/Mob/Bom/Mts/Mtr/Acm + Asp/Glu-OAll/OBzl、S/T/Y 变体等）+ 13（Boc 侧链：S/T-Bzl、Cys-Acm/Mob、D/E-OBzl、K-2-ClZ/Z、R-Tos/NO2、H-DNP、Y-2-BrZ、W-For）。
- 非天然残基 45 = 22 个 Fmoc 基础单体（blocks.yaml smiles_aliases 全面板，Nal 按 1-/2-异构体拆分：Aib/Abu/Nva/Nle/Tle/Sar/beta-Ala/Orn/Dab/Dap/Cha/1-Nal/2-Nal/Bpa/Pip/Tic/Hyp/5-Ava/Ahx/S5/R8/3-I-Tyr）+ 11 个侧链保护（Orn/Dab/Dap 的 Boc/Alloc/Dde/Mtt、Hyp-tBu）+ 12 个 D 形式（Abu/Nva/Nle/Tle/Cha/Pip/Tic/1-Nal/2-Nal 基础 + Orn/Dab/Dap(Boc)）。
- 覆盖范围对照 `pepsynth/rules/depiction.yaml` 的 17 个 protected_forms、`pepsynth/rules/blocks.yaml` 的保护基替代项与非天然残基别名面板，实现「面板上的 L 型残基/保护基对 + 未保护 Fmoc-D + 已列 45 非天然形式都有官方机读单体记录；D-侧链保护等缺口不在目标表」。
- 状态：173 verified + 1 not_found（Fmoc-Tyr(2-ClZ)，PubChem 无此条目，5 个命名别名全部 404）。
- 每条记录：CID、SMILES（立体 + 非立体）、InChI/InChIKey、分子式（PubChem 报告值 vs 「游离 aa + 保护基净增量」预期值双向比对）、已定义手性中心数、别名检索轨迹、source_url。
- 验证链（`download_summary.json` 与 checks 可复核）：RDKit 解析 3D SDF 后重算分子式与 PubChem 记录一致（173/173）；31 对 D/L 的 InChIKey 立体层全部不同；手性中心计数符合预期；非天然残基逐条与 blocks.yaml 游离 SMILES 做子结构骨架核对（防构造异构体误配）；0 formula_mismatch / 0 parse_failed / 0 stereo 异常。

文件：

| 文件 | 说明 |
| --- | --- |
| `monomers.csv` | 174 行 × 26 列主表（状态、分子式比对、SMILES、InChIKey、别名、SDF 类型） |
| `raw/pubchem_monomers.jsonl` | 原始抓取记录（含 props/synonyms 全文，断点续传底账） |
| `provenance.json` | 逐目标检索轨迹（每个别名的命中/404、最终 CID） |
| `sdf_3d/` | 173 个 3D SDF（按 CID 命名，ETKDG 可直接用于比对/绘制） |
| `SHA256SUMS.txt` | 177 条哈希清单 |
| `PubChem_ProtectedAminoAcids.zip` | 自包含打包包（513,739 B，178 成员，含清单，SHA-256 见 `download_summary.json`） |
| `README.md` / `download_summary.json` / `download.log` | 范围说明、运行摘要、抓取日志 |

查询单个单体（例：Fmoc-Lys(Alloc)）：

```bash
grep '^Fmoc-Lys(Alloc),' data/external/pubchem_monomers/monomers.csv
```

重新生成（断点续传，可加 `PUBCHEM_KEYS=` 限定子集）：

```bash
python data/external/scripts/download_pubchem_monomers.py
```

## 层 B：环肽/修饰肽参考结构包

### CycPeptMPDB

`data/external/cycpeptmpdb/`，打包包 `CycPeptMPDB_3D_SMILES.zip`（32,146,910 B，22,361 成员）。

- 3D MOL：vacuum / chloroform / water 三个变体各 7,451（1,015 肽官方无任何 3D MOL，诚实缺口已记录 `structures_missing.csv`）。
- 2D：SMILES 与 HELM 各 8,466 行（Peptide_All 全集）。
- 数据表：Peptide_All（8,466 肽）、4 个渗透 assay 表（Caco2/MDCK/PAMPA/RRCK）、Monomer 385 条 + 21 个 monomer analog 映射文件（天然类似物对照）。
- 来源与许可：CycPeptMPDB 官方下载页；条目可按 Peptide ID 回溯。

### DBAASP

`data/external/dbaasp/`，打包包 `DBAASP_3D_SMILES.zip`（162,352,613 B，9,681 成员）。

- detail 全量 25,542 条（0 错）；肽级 SMILES 50,068 条（25,272 肽，RDKit 0 bad）。
- 实验结构：593 PDB + 6 mmCIF（599/599 ID 全覆盖）；MD 代表结构 9,069/9,070（peptide 806 S3 404）。
- 分表：hemolytic_cytotoxic 23,692 行 / 14,221 唯一肽（约 2,260 行 Not active 负例）、target_activity 197,338 行（24,919 唯一肽）、antibiofilm 2,606 行、FASTA 24,871 条。
- 名称/URL 冲突处理见 `structures/pdb_id_resolution.json`（77NRF→7NRF 笔误修正等）。

校验：`python data/external/scripts/verify_structures.py` 输出 `STRUCTURE_VERIFICATION.json`（MOL 坐标非零检查、SMILES RDKit 解析、PDB/MD 与索引一致）。

## 层 C：pepsynth depict 管线（按需生成）

规则库：`pepsynth/rules/depiction.yaml`（26 保护基净增量 + 17 protected_forms）+ `blocks.yaml`（砌块/保护建议）。

- 能力：线性 / 头尾成环 / 二硫键 / 内酰胺 / 订书肽 / 二芳基醚 / 三唑·硫醚环化；21 标记 + PEGn·mPEGn·2arm/3armPEGn；17 保护形式（fmoc-tbu、fmoc-tbu-pmc、fmoc-tbu-acm、boc-bzl 及 13 个形式变体）；26 保护基 `--protect`；螯合剂 5 + 金属/核素 13；轴向水；反离子 9；12 盐 `--protonate`；树脂结合态 3 连接子；`--overlay` 自定义模板；3D SDF + 构象系综；证据元数据 + `annotate` 签署；残基单字母标注与裸序列逐位对应。
- 每张结构带 provenance（规则版本、保护基推导、SMILES 检核），未知性质显示「未知—待验证」。

常用命令：

```bash
# 全保护整肽 2D + 3D（含证据元数据的完整报告）
python -m pepsynth.cli analyze "KLLLFHD" --protected fmoc-tbu --depict --out out/

# 只画整肽结构式（SVG，ProForma 序列）
python -m pepsynth.cli depict "KLLLFHD" --protected fmoc-tbu --svg out/struct.svg

# 三维构象系综
python -m pepsynth.cli depict "KLLLFHD" --protected fmoc-tbu --sdf out/struct.sdf --conformer-ensemble 5
```

## 组合工作流

1. **规则/单体合法性校验**（层 A ↔ 层 C）：depict 管线的保护基净增量表与 PubChem 官方记录分子式逐条比对——新增保护基时先在单体包里查官方记录核对原子计数。
2. **环肽/修饰肽参考结构对照**（层 B ↔ 层 C）：CycPeptMPDB 的 SMILES/3D MOL 可作为环化参数（`--cyclization head-to-tail` 等）生成的对照参照；DBAASP 修饰肽 SMILES 对照非天然残基处理。
3. **整肽结构产出**（层 C）：合成方案报告中受保护中间体的结构图一律由 depict 按需生成，外部数据仅作残基级与参考级支撑。
4. **全局可复现**：`python data/external/scripts/build_manifest.py` 汇总三层的覆盖统计、SHA-256 与 checks（pubchem_monomers 4 项、cyc 7 项、dbaasp 7 项）。

## 已知缺口

- **Hemolytik 不可用**：官方站点已关闭（2026-12-15 归档，`availability=unavailable`，不再追补）；溶血数据以 DBAASP hemolytic_cytotoxic 单源兜底（结论须标「单源、待交叉验证」）。
- **Fmoc-Tyr(2-ClZ) not_found**：PubChem 无此单体条目（层 A 唯一缺口）；层 C 的 fmoc-tbu 形式不受影响（该组合属于 boc-bzl 面板），可用 Fmoc-Tyr(2-BrZ) 或层 C 生成兜底。
- **非天然残基已收录（2026-12-25）**：blocks.yaml 别名面板全部进入层 A（含 Orn/Dab/Dap 及其侧链保护与 D 形式）；后续如扩充别名面板（新增残基或保护形式），扩表重跑即可。PubChem 名称检索忽略位置数字（"6-amino" 模糊命中 "2-amino"），Ahx 类异构体敏感目标已用精确别名 + 骨架子结构核对双防护。
- **PeptSol 本体获取已放弃（2026-12-25 决策），改为源头自建**：v2 已于 2026-11-04 发布（NeurIPS 2026 AI4DD workshop 接收）但仍无数据链接，arXiv e-print 源码包已核实无数据文件；其数据 92.5% 转录自 Narita 1984-1989 八篇、7.5% 提取自三篇 WIPO 专利。自建路径：三篇专利实施例提取（全文公开；Fmoc 时代记录，比 Narita 的 Boc 时代更贴近现行工艺）+ Narita 1984b 规则提取，schema 与操作规范见 `LPPS_SOLUBILITY_EXTRACTION.md`。**三篇专利提取全部完成（2026-12-26，共 322 行；2026-12-27 经 Ian 人工复核签署为 human_verified）**——WO2018187400 用 US 同族文本（`lpps_solubility/pdf/US20210292362A1.pdf`）提取 123 行；WO2024077149（Lilly，309 页扫描版）从 Google Patents patentimages 直链下载后提取 159 行（Examples 1-18 溶解/结晶观测 + Example 17 Tables 49-52 定量溶剂筛选 48 行）；WO2025243217（Janssen，163 页扫描版）经 Patentscope 详情页（内置浏览器会话信任放行，未遇人工 CAPTCHA）获取 OCR 全文 + docs2 带 token 直链浏览器会话 fetch 落盘（`lpps_solubility/pdf/WO2025243217A1.pdf`），提取 40 行（Examples 1-14B/16-17D 结晶观测，全篇无定量溶解度值，全定性 censoring）。剩余缺口 = Narita 1984b 规则提取（Wiley 老刊付费墙）。**现行溶解度锚点（coupling_solvency.yaml 文献转录）不受影响。**
- **层 A 仅单体级**：PubChem 无受保护肽整肽收录，整肽结构一律层 C 推导生成（报告中显式标注来源与待核验项）。
- CycPeptMPDB 1,015 肽官方无 3D MOL；DBAASP MD 代表结构 9,069/9,070（1 条官方 404）。
