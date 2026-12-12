"""PeptiVerse 外部性质模型适配器（可选组件，独立环境运行）。

边界与约定：
- 只调用本仓库的 ``tools/peptiverse_predict.py``，由它在独立 Python 环境
  （``.peptiverse``）中加载官方权重并推理；本包不直接依赖 torch/transformers。
- 环境变量：
    PEPSYNTH_PEPTIVERSE_PYTHON   独立环境 python 路径（必填）
    PEPSYNTH_PEPTIVERSE_ROOT     PeptiVerse 仓库/权重目录（必填）
    PEPSYNTH_PEPTIVERSE_TIMEOUT  超时秒数（默认 1800；首次运行需下载 ESM-2）
    PEPSYNTH_PEPTIVERSE_WRAPPER  包装脚本路径（默认仓库内 tools/peptiverse_predict.py）
- 输入仅限未修饰的标准 20 种 L-氨基酸序列；其余序列显式「不适用」，不喂给模型。
- 模型输出原样保留并标注来源；失败时只报告状态，不生成替代数值。
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path

ENV_PYTHON = "PEPSYNTH_PEPTIVERSE_PYTHON"
ENV_ROOT = "PEPSYNTH_PEPTIVERSE_ROOT"
ENV_TIMEOUT = "PEPSYNTH_PEPTIVERSE_TIMEOUT"
ENV_WRAPPER = "PEPSYNTH_PEPTIVERSE_WRAPPER"

DEFAULT_WRAPPER = Path(__file__).resolve().parent.parent / "tools" / "peptiverse_predict.py"

_MODEL_LABEL = "PeptiVerse（ChatterjeeLab；ESM-2 650M / ChemBERTa-77M）"
_COMMON_APPLICABILITY = (
    "PeptiVerse 官方模型输出，未经本工具验证；适用域以模型文档为准"
)
_PROB_BOUNDARY = "分类输出为概率，阈值取自官方模型清单"
_CANONICAL = re.compile(r"^[ACDEFGHIKLMNPQRSTVWY]+$")


def config() -> tuple[str, Path] | None:
    python = os.environ.get(ENV_PYTHON, "").strip()
    root = os.environ.get(ENV_ROOT, "").strip()
    if not python or not root:
        return None
    return python, Path(root)


def is_canonical(sequence: str) -> bool:
    return bool(_CANONICAL.fullmatch(sequence.strip()))


def _tail(text: str, limit: int = 600) -> str:
    text = (text or "").strip().replace("\n", " ")
    return text[-limit:]


def _fmt_prob(score: float) -> str:
    return f"{score:.3f}"


def _applicability(extra: str = "", classifier: bool = False) -> str:
    base = _COMMON_APPLICABILITY
    if classifier:
        base += f"；{_PROB_BOUNDARY}"
    if extra:
        base += f"；{extra}"
    return base


def _prob_note(thr, label, positive: str, negative: str) -> str:
    if label is None:
        return f"概率输出；阈值 {thr}"
    verdict = positive if int(label) == 1 else negative
    return f"阈值 {thr}，判定：{verdict}"


def to_predictions(data: dict) -> dict:
    """把包装脚本的原始输出转换为 ``--predictions`` 合并契约。"""
    results = data.get("results") or {}
    predictions: dict[str, dict] = {}

    def take(prop: str) -> dict | None:
        item = results.get(prop)
        return item if isinstance(item, dict) and "score" in item else None

    item = take("solubility")
    if item:
        predictions["solubility"] = {
            "value": _fmt_prob(float(item["score"])),
            "note": _prob_note(item.get("threshold"), item.get("label"), "可溶", "低溶解倾向")
            + "；水溶性分类概率，不是定量溶解度",
            "applicability": _applicability("序列模型（ESM-2 650M）", classifier=True),
        }

    item = take("permeability_penetrance")
    if item:
        predictions["permeability"] = {
            "value": _fmt_prob(float(item["score"])),
            "note": _prob_note(item.get("threshold"), item.get("label"), "易穿透", "不易穿透")
            + "；穿透性分类概率，非 PAMPA/Caco-2 定量值",
            "applicability": _applicability("序列模型（ESM-2 650M）", classifier=True),
        }

    item = take("toxicity")
    if item:
        predictions["toxicity"] = {
            "value": _fmt_prob(float(item["score"])),
            "note": _prob_note(item.get("threshold"), item.get("label"), "毒性风险高", "毒性风险低")
            + "；SMILES 由 RDKit 从裸序列生成（未计二硫键与修饰）",
            "applicability": _applicability("SMILES 模型（ChemBERTa-77M）；SMILES 为 RDKit 生成", classifier=True),
        }

    item = take("hemolysis")
    if item:
        predictions["hemolysis"] = {
            "value": _fmt_prob(float(item["score"])),
            "note": _prob_note(item.get("threshold"), item.get("label"), "溶血风险高", "溶血风险低")
            + "；概率是风险指示，不是 HC50 浓度",
            "applicability": _applicability("序列模型（ESM-2 650M）", classifier=True),
        }

    item = take("halflife")
    if item:
        predictions["half_life"] = {
            "value": f"{float(item['score']):.2f}",
            "unit": "h",
            "note": "log 模型反变换后的预测半衰期（相对值）",
            "applicability": _applicability("序列模型（ESM-2 650M）；预测值为相对稳定性指示"),
        }

    item = take("nf")
    if item:
        predictions["non_fouling"] = {
            "value": _fmt_prob(float(item["score"])),
            "note": _prob_note(item.get("threshold"), item.get("label"), "抗污损倾向", "易污损倾向"),
            "applicability": _applicability("序列模型（ESM-2 650M）", classifier=True),
        }

    return {
        "model": _MODEL_LABEL,
        "generated_at": str(data.get("generated_at", "")).strip(),
        "predictions": predictions,
    }


def run_peptiverse(
    sequence: str,
    raw_path: Path | None = None,
) -> tuple[dict | None, str]:
    """运行外部模型，返回 (predictions, 状态说明)。

    predictions 为 None 表示未获得任何模型输出；状态说明始终给出原因，
    供报告「性质预测」一节展示，不伪造数值。
    """
    cfg = config()
    if cfg is None:
        return None, (
            "未接入（未配置 PEPSYNTH_PEPTIVERSE_PYTHON / "
            "PEPSYNTH_PEPTIVERSE_ROOT）"
        )
    python, root = cfg
    seq = sequence.strip()
    if not is_canonical(seq):
        return None, (
            "不适用（仅支持未修饰的标准 20 种 L-氨基酸序列；"
            "含修饰/非天然残基/D-构型/特殊端基时不下发模型）"
        )

    wrapper = Path(os.environ.get(ENV_WRAPPER, "") or DEFAULT_WRAPPER)
    if not wrapper.is_file():
        return None, f"运行失败（包装脚本不存在：{wrapper}）"
    try:
        timeout = float(os.environ.get(ENV_TIMEOUT, "1800") or 1800)
    except ValueError:
        timeout = 1800.0

    tmp: tempfile.TemporaryDirectory | None = None
    if raw_path is None:
        tmp = tempfile.TemporaryDirectory()
        out_file = Path(tmp.name) / "peptiverse.json"
    else:
        out_file = Path(raw_path)
        out_file.parent.mkdir(parents=True, exist_ok=True)

    env = dict(os.environ)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env.pop("PEPSYNTH_PEPTIVERSE_WRAPPER", None)

    started = datetime.now()
    try:
        proc = subprocess.run(
            [python, str(wrapper), "--root", str(root), "--sequence", seq,
             "--out", str(out_file)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            env=env,
        )
    except subprocess.TimeoutExpired:
        return None, f"运行失败（超时 {timeout:.0f}s；首次运行需下载模型权重）"
    except OSError as exc:
        return None, f"运行失败（无法启动外部环境：{exc}）"

    if proc.returncode != 0:
        return None, f"运行失败（退出码 {proc.returncode}：{_tail(proc.stderr)}）"

    try:
        data = json.loads(out_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return None, f"运行失败（无法读取模型输出：{exc}）"

    if data.get("fatal"):
        return None, f"运行失败（{data['fatal']}）"

    predictions = to_predictions(data)
    if not predictions["predictions"]:
        return None, "运行失败（模型未返回任何性质结果）"

    elapsed = (datetime.now() - started).total_seconds()
    status = f"已运行（{elapsed:.0f}s）"
    extra: list[str] = []
    for key, reason in (data.get("skipped") or {}).items():
        extra.append(f"{key} 跳过：{reason}")
    for key, reason in (data.get("errors") or {}).items():
        extra.append(f"{key} 失败：{reason}")
    if extra:
        status += "；" + "；".join(extra)
    return predictions, status
