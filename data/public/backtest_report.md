# 公开数据回测报告

- 工具版本：`0.1.0`
- 规则库版本：`sequence_risks@2026-12-10.3 / mechanisms@2026-12-10.3 / strategies@2026-12-10.1 / dimensions@2026-12-10.1 / blocks@2026-12-10.1`
- 数据源：UniProt reviewed，长度 2–60（`tools/fetch_uniprot_peptides.py`）
- 输入行数：18246（去重后 13893 条序列）
- 耗时：21.1 s（1.15 ms/条）

## 1. 鲁棒性

- 分析成功：17596
- 解析失败：650
- 流程崩溃：0

解析失败原因：

- X 残基未提供结构（工具按设计拒绝猜测）：625
- 歧义残基 B/Z/J（工具按设计拒绝猜测）：25

## 2. 分子量交叉校验（本工具 vs UniProt 标注）

- 比对条数：17596
- 容差：±1.0 Da（UniProt 质量为四舍五入整数）
- 最大偏差：0.572 Da
- 平均偏差：0.2529 Da
- 超容差条数：0

## 3. 序列分布

| 长度区间 | 条数 |
| --- | --- |
| 11–20 | 2362 |
| 21–30 | 1903 |
| 2–10 | 1187 |
| 31–40 | 3853 |
| 41–60 | 8291 |

- N 端形式：{'free': 17596}
- C 端形式：{'acid': 17596}
- 有「净电荷未计入项」的序列：0
- 每条序列待验证项数：最小 30 / 中位 41.0 / 最大 55

## 4. 风险规则触发频率

| 规则 | 触发数 | 占比 |
| --- | --- | --- |
| RSK-AGG-01 | 14630 | 83.1% |
| RSK-AGG-02 | 8583 | 48.8% |
| RSK-AGG-03 | 3521 | 20.0% |
| RSK-AGG-04 | 4455 | 25.3% |
| RSK-SID-01 | 1352 | 7.7% |
| RSK-SID-02 | 3962 | 22.5% |
| RSK-SID-03 | 1786 | 10.2% |
| RSK-SID-04 | 1081 | 6.1% |
| RSK-SID-05 | 447 | 2.5% |
| RSK-SID-06 | 298 | 1.7% |
| RSK-SID-07 | 16464 | 93.6% |
| RSK-OXI-01 | 12914 | 73.4% |
| RSK-OXI-02 | 5325 | 30.3% |
| RSK-OXI-03 | 6756 | 38.4% |
| RSK-CYS-01 | 5294 | 30.1% |
| RSK-RAC-01 | 8664 | 49.2% |
| RSK-RAC-02 | 6756 | 38.4% |
| RSK-COU-01 | 4503 | 25.6% |
| RSK-ARG-01 | 13908 | 79.0% |
| RSK-NNA-01 | 0 | 0.0% |
| RSK-NNA-02 | 0 | 0.0% |
| RSK-NNA-03 | 0 | 0.0% |
| RSK-NNA-04 | 0 | 0.0% |
| RSK-CTX-01 | 0 | 0.0% |
| RSK-CTX-02 | 0 | 0.0% |

- 从未触发：['RSK-NNA-01', 'RSK-NNA-02', 'RSK-NNA-03', 'RSK-NNA-04', 'RSK-CTX-01', 'RSK-CTX-02']
- 其中**不依赖上下文却从未触发**（需要查）：无

## 5. 策略分布

| 策略 | 出现数 |
| --- | --- |
| STR-FMOC-RINK | 0 |
| STR-FMOC-WANG | 9305 |
| STR-FMOC-2CTC | 17596 |
| STR-FMOC-SIEBER | 0 |
| STR-BOC-MBHA | 0 |
| STR-FRAG-COND | 12392 |
| STR-NCL | 5623 |
| STR-CYCLIZATION | 0 |
| STR-LABEL | 0 |

## 6. 维度等级分布

| 维度 | 高 | 中 | 低 | 未知 |
| --- | --- | --- | --- | --- |
| synthesizability | 1898 | 8905 | 6793 | 0 |
| aggregation | 8583 | 7889 | 1124 | 0 |
| protection | 0 | 0 | 0 | 17596 |
| coupling | 0 | 13569 | 4027 | 0 |
| side_reactions | 1352 | 14818 | 1420 | 6 |
| resin_solvent | 0 | 0 | 0 | 17596 |
| fragmentation | 8583 | 0 | 9013 | 0 |
| modification | 0 | 0 | 17596 | 0 |
| cleavage_purification | 0 | 16684 | 0 | 912 |
| scale_cost_compliance | 0 | 0 | 0 | 17596 |
| analysis_release | 0 | 0 | 0 | 17596 |

## 7. 机理引用

- 已收录机理被引用次数：{'oxidation': 15365, 'arg_sulfonyl_transfer': 13908, 'aspartimide': 6141, 'acyl_migration': 16464, 'racemization': 11428, 'diketopiperazine': 1081, 'pyroglutamate': 745}
- 未收录机理（进入人工队列）：无
- 库中从未被引用的机理：无
