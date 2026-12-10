# 公开药物肽结构校验

数据源：PubChem（`MolecularFormula` / `ExactMass` / `HeavyAtomCount`）。

比对基准是 **PubChem 的分子式**，用 IUPAC 精确原子质量反算单同位素质量；
含二硫键的条目按「还原态 − 2.01565 Da × 键数」折算后再比，容差 ±0.01 Da。

| 名称 | 结论 | 本工具式（折算后） | PubChem 式 | 元素一致 | 折算精确质量 | 基准精确质量 | 偏差 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 催产素 oxytocin | 一致 | C43H66N12O12S2 | C43H66N12O12S2 | 是 | 1006.43646 | 1006.43646 | +0.00000 |
| 精氨酸血管升压素 arginine vasopressin | 一致 | C46H65N15O12S2 | C46H65N15O12S2 | 是 | 1083.43786 | 1083.43785 | +0.00000 |
| 生长抑素 somatostatin-14 | 一致 | C76H104N18O19S2 | C76H104N18O19S2 | 是 | 1636.71666 | 1636.71666 | +0.00000 |
| 利那洛肽 linaclotide | 一致 | C59H79N15O21S6 | C59H79N15O21S6 | 是 | 1525.38992 | 1525.38992 | +0.00000 |
| 鲑鱼降钙素 salmon calcitonin | 一致 | C145H240N44O48S2 | C145H240N44O48S2 | 是 | 3429.71331 | 3429.71331 | +0.00000 |
| 艾塞那肽 exenatide | 一致 | C184H282N50O60S | C184H282N50O60S | 是 | 4184.02731 | 4184.02731 | +0.00000 |
| 比伐卢定 bivalirudin | 一致 | C98H138N24O33 | C98H138N24O33 | 是 | 2178.98581 | 2178.98581 | -0.00000 |
| 胰高血糖素 glucagon | 一致 | C153H225N43O49S | C153H225N43O49S | 是 | 3480.6157 | 3480.6157 | -0.00000 |
| 替可克肽 tetracosactide (ACTH 1-24) | 一致 | C136H210N40O31S | C136H210N40O31S | 是 | 2931.58064 | 2931.58064 | -0.00000 |
| 胸腺五肽 thymopentin | 一致 | C30H49N9O9 | C30H49N9O9 | 是 | 679.36532 | 679.36532 | +0.00000 |
| 谷胱甘肽 glutathione | 一致 | C10H17N3O6S | C10H17N3O6S | 是 | 307.08381 | 307.08381 | +0.00000 |

## 参考数据自身的一致性（PubChem 分子式 vs PubChem ExactMass）

| 名称 | PubChem ExactMass | 由分子式反算 | 差值 | 自洽 |
| --- | --- | --- | --- | --- |
| 催产素 oxytocin | 1006.43645793 | 1006.43646 | -0.00000 | 是 |
| 精氨酸血管升压素 arginine vasopressin | 1083.43785492 | 1083.43785 | -0.00000 | 是 |
| 生长抑素 somatostatin-14 | 1636.71665551 | 1636.71666 | -0.00000 | 是 |
| 利那洛肽 linaclotide | 1525.3899216 | 1525.38992 | -0.00000 | 是 |
| 鲑鱼降钙素 salmon calcitonin | 3430.7166627 | 3429.71331 | +1.00335 | **否** |
| 艾塞那肽 exenatide | 4185.0306624 | 4184.02731 | +1.00335 | **否** |
| 比伐卢定 bivalirudin | 2179.9891678 | 2178.98581 | +1.00335 | **否** |
| 胰高血糖素 glucagon | 3481.6190567 | 3480.6157 | +1.00335 | **否** |
| 替可克肽 tetracosactide (ACTH 1-24) | 2932.5839961 | 2931.58064 | +1.00335 | **否** |
| 胸腺五肽 thymopentin | 679.36532417 | 679.36532 | -0.00000 | 是 |
| 谷胱甘肽 glutathione | 307.08380644 | 307.08381 | -0.00000 | 是 |

以下记录的 PubChem `ExactMass` 与其自身分子式不一致，差值恰为 +1.0033548 Da
（一个 ¹³C−¹²C 质量差），而分子式、HeavyAtomCount、平均分子量三者自洽，
且 SMILES 中无同位素标记、`IsotopeAtomCount` 为 0。
**这属于参考数据质量问题，不是本工具的计算错误**，故改用分子式作基准。

- 鲑鱼降钙素 salmon calcitonin（CID 见 `pubchem_cache.json`）
- 艾塞那肽 exenatide（CID 见 `pubchem_cache.json`）
- 比伐卢定 bivalirudin（CID 见 `pubchem_cache.json`）
- 胰高血糖素 glucagon（CID 见 `pubchem_cache.json`）
- 替可克肽 tetracosactide (ACTH 1-24)（CID 见 `pubchem_cache.json`）

## 电荷与端基（PubChem 无法校验，仅列出）

| 名称 | 长度 | C 端形式 | 净电荷(pH 7) | 未计入项 |
| --- | --- | --- | --- | --- |
| 催产素 oxytocin | 9 | amide | 0.91 | 0 |
| 精氨酸血管升压素 arginine vasopressin | 9 | amide | 1.91 | 0 |
| 生长抑素 somatostatin-14 | 14 | acid | 1.91 | 0 |
| 利那洛肽 linaclotide | 14 | acid | -1.27 | 0 |
| 鲑鱼降钙素 salmon calcitonin | 32 | amide | 3.0 | 0 |
| 艾塞那肽 exenatide | 39 | amide | -1.91 | 0 |
| 比伐卢定 bivalirudin | 20 | acid | -4.0 | 0 |
| 胰高血糖素 glucagon | 29 | acid | 0.08 | 0 |
| 替可克肽 tetracosactide (ACTH 1-24) | 24 | acid | 6.08 | 0 |
| 胸腺五肽 thymopentin | 5 | acid | 0.99 | 0 |
| 谷胱甘肽 glutathione | 3 | acid | -1.04 | 2 |

## 已知局限

- **谷胱甘肽 glutathione**：γ-谷氨酰键连接。工具按 α-连接处理，原子组成相同故质量一致， 但 γ-Glu 的游离 α-羧基侧链电荷未定义，会进「净电荷未计入项」。
