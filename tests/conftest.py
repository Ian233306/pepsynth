"""测试默认隔离外部工具：逆合成适配器仅在测试显式设置环境变量时运行。

本机已配置 PEPSYNTH_AIZYNTH* 指向真实 AiZynthFinder，若测试继承该环境，
每次 analyze_block 都会触发真实逆合成检索（单次最长 180 s），且依赖
「未接入」状态的分支断言会失败。这里统一在测试内清空。
"""

from __future__ import annotations

import pytest

EXTERNAL_ENV = (
    "PEPSYNTH_AIZYNTHCLI",
    "PEPSYNTH_AIZYNTH_CONFIG",
    "PEPSYNTH_PEPTIVERSE_PYTHON",
    "PEPSYNTH_PEPTIVERSE_ROOT",
    "PEPSYNTH_PEPTIVERSE_TIMEOUT",
    "PEPSYNTH_PEPTIVERSE_WRAPPER",
    "PEPSYNTH_DBAASP_HEMOLYTIC_CSV",
    "PEPSYNTH_DBAASP_PEPTIDES_CSV",
)


@pytest.fixture(autouse=True)
def _isolate_external_tools(monkeypatch):
    for name in EXTERNAL_ENV:
        monkeypatch.delenv(name, raising=False)
