"""规则库：风险规则、机理、策略模板、困难点维度。

全部以 YAML 存放，规则元数据（来源、适用边界、对策、待验证项）与判定逻辑分离：
判定逻辑在 scan.py / strategy.py / dimensions.py，YAML 只描述「这条规则是什么、
依据是什么、边界在哪」。这样改阈值或补文献不需要动代码。
"""

from .loader import load, rules_version

__all__ = ["load", "rules_version"]
