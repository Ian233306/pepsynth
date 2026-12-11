# 砌块实测抽查：Fmoc 保护氨基酸（2026-12-12）

目的：检验 AiZynthFinder 在**肽化学场景**（Fmoc 保护氨基酸砌块）的路线可用性。
样本 3 个目标、共 43 条路线。以下统计均为事实记录；化学合理性判读为人工初筛，未经实验验证。

## 方法

- AiZynthFinder 4.4.1（Python 3.12.16，`.aizynth/`），扩展与过滤模型 USPTO，stock 为 ZINC
  （17,422,831 条 inchi_key），config `D:\aizynth_data\config.yml`，搜索 time_limit 120 s。
- 经适配器调用，报告与原始路线落盘：

```bash
export PEPSYNTH_AIZYNTHCLI='D:\ai项目\多肽合成\.aizynth\Scripts\aizynthcli.exe'
export PEPSYNTH_AIZYNTH_CONFIG='D:\aizynth_data\config.yml'
python -m pepsynth block "O=C(OCC1c2ccccc2-c2ccccc21)NCC(=O)O" --name fmoc-gly
python -m pepsynth block "O=C(OCC1c2ccccc2-c2ccccc21)N[C@@H](C)C(=O)O" --name fmoc-ala
python -m pepsynth block "O=C(OCC1c2ccccc2-c2ccccc21)N[C@@H](CCCCNC(=O)OC(C)(C)C)C(=O)O" --name fmoc-lys-boc
```

- 落盘位置：`out/blocks/<slug>/v2.json|md`、`out/blocks/<slug>/aizynth_raw.json`
  （v1 为首次调用：当时终端未导出环境变量，记为「未接入」；导出后重跑生成 v2，历史保留）。
- 本机耗时：Fmoc-Gly-OH 35 s；Fmoc-Ala-OH 33 s；Fmoc-Lys(Boc)-OH 45 s。

## 结果统计

| 目标 | 路线数 | 反应步数（最少–最多） | 含非 stock 叶节点的路线 | 目标分子直接命中 stock |
| --- | --- | --- | --- | --- |
| Fmoc-Gly-OH | 11 | 2–2 | 0 | 0 |
| Fmoc-Ala-OH | 20 | 2–3 | 0 | 0 |
| Fmoc-Lys(Boc)-OH | 12 | 2–4 | 0 | 0 |

43 条路线的叶节点全部命中 ZINC stock。

## 路线家族（人工归类）

### Fmoc-Gly-OH（11 条）

| 家族 | 条数 | 判读 |
| --- | --- | --- |
| Fmoc-NH2 + α-卤代乙酸酯（苄/甲/叔丁/乙酯）→ N-烷基化 → 水解 | 5 | 原理可行，但氨基甲酸酯 N 烷基化非常规路线，需人工验证 |
| Gly + 光气源 + 芴甲醇（经 NCA 开环） | 2 | 可行 |
| 芴甲醇 + 异氰酸基乙酸酯（tBu/Et）→ 氨基甲酸酯 → 水解 | 2 | 可行 |
| Boc-Gly-OH + Fmoc-Cl（两步） | 2 | **错误**：Boc 与 Fmoc 落在同一 α-N，两步无法成立 |

### Fmoc-Ala-OH（20 条）

| 家族 | 条数 | 判读 |
| --- | --- | --- |
| Ala + 光气源 + 芴甲醇（经 NCA 开环） | 2 | 可行，接近工业上经 NCA/活化酯制备 Fmoc-AA 的思路 |
| Ala 酯（甲/烯丙/乙）+ 光气源 + 芴甲醇 → Fmoc-Ala-OR → 水解 | 6 | 可行（多一步酯水解） |
| Ala + 光气源 + N-羟基琥珀酰亚胺 + 芴甲醇（Fmoc-OSu 型活化酯） | 2 | 可行，Fmoc-OSu + 游离氨基酸是标准做法 |
| Ala + 芳基氯甲酸酯 / 2-吡啶酮 + 芴甲醇（活化碳酸酯型） | 4 | 试剂组合非常规，需人工判断 |
| Boc-Ala（含甲/乙酯）+ Fmoc-Cl（两步） | 6 | **错误**：同 Fmoc-Gly，Boc→Fmoc 同氮直接交换不成立 |

### Fmoc-Lys(Boc)-OH（12 条）

| 家族 | 条数 | 判读 |
| --- | --- | --- |
| Boc-Lys-OH + Fmoc-Cl（Fmoc-Cl 由光气源 + 芴甲醇制） | 2 | **最优**：α-氨基游离、侧链 Boc 保留，贴合实际采购与工艺 |
| Boc-Lys-OH + N-羟基琥珀酰亚胺 + 光气源 + 芴甲醇（Fmoc-OSu 型） | 2 | 可行 |
| 游离 Lys + 侧链 Boc 化（Boc2O / Boc-OSu / Boc 苯基碳酸酯）→ 再 Fmoc 化 | 8 | 可行（从游离 Lys 起步） |

## 主要发现

1. **主导化学与真实工艺一致**：模型未在 stock 中命中 Fmoc-Cl / Fmoc-OSu，于是自行从芴甲醇 + 光气/双光气/三光气现场制备，再与游离 α-氨基（或经 NCA、异氰酸酯、活化酯）成氨基甲酸酯——与 Fmoc-AA 的实际合成逻辑相同。Fmoc-Lys(Boc) 的 12 条路线全部可解释。
2. **发现模板过度泛化错误**：Fmoc-Gly 2 条 + Fmoc-Ala 6 条以「Boc-AA（或 Boc-AA 酯）+ Fmoc-Cl → Fmoc-AA」两步完成 Boc→Fmoc 交换。Boc 与 Fmoc 落在同一个氮上，该两步反应化学上不成立（实际需先脱 Boc，≥3 步）。推测来自 Lys 型样本（Boc 在侧链、Fmoc 上 α-氨基）的原子映射被泛化到 α-N。这正好验证了工具「只做事实统计、不做质量结论」的设计：8/43 条错误必须由人工判读拦截。
3. **stock 命中 ≠ 可采购**：43 条路线叶节点全部命中 stock，但 Fmoc-Cl、Fmoc-OSu 等肽化学常用试剂在本 ZINC stock 配置下未命中；ZINC 是聚合虚拟集合，具体可及性与价格需人工核查（与既有工具边界一致）。
4. **立体化学未被覆盖**：输入 L 构型在 stock 分子 SMILES 中保留（L-Ala、L-Lys 命中），但 AiZynthFinder 模板本身不含立体信息，消旋风险不能由路线结论覆盖。

## 结论

- 肽化学场景下，AiZynthFinder 路线可作为**候选起点**，尤其「Fmoc-Cl/Fmoc-OSu + 游离 α-氨基」式断键与实际工艺一致；对侧链已保护的底物（Boc-Lys-OH）可直接给出实用路线。
- 但本抽查中 8/43 条路线含明显化学错误，人工逐条复核不可省；报告中的「路线状态：已运行」只表示运行成功，不代表质量通过。
- 样本仅 3 个目标、43 条路线，结论限于当前 USPTO 模板 + ZINC stock 配置，不外推到其他砌块类型。
