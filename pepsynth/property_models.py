"""PeptiVerse 外部性质模型适配器（可选组件，独立环境运行）。

边界与约定：
- 只调用本仓库的 ``tools/peptiverse_predict.py``，由它在独立 Python 环境
  （``.peptiverse``）中加载官方权重并推理；本包不直接依赖 torch/transformers。
- 环境变量：
    PEPSYNTH_PEPTIVERSE_PYTHON   独立环境 python 路径（必填）
    PEPSYNTH_PEPTIVERSE_ROOT     PeptiVerse 仓库/权重目录（必填）
    PEPSYNTH_PEPTIVERSE_TIMEOUT  超时秒数（默认 1800；首次运行需下载 ESM-2）
    PEPSYNTH_PEPTIVERSE_WRAPPER  包装脚本路径（默认仓库内 tools/peptiverse_predict.py）
- 输入仅限未修饰的标准 20 种 L-氨基酸序列；其余序列默认显式「不适用」，不喂给模型。
- 适用域同时看 AnalysisContext：环化/保护形式/保护基覆盖/标记/金属/盐/反离子/质子化/
  树脂结合态/轴向水任一非默认即「不适用」（这些结构变化不在输入序列里）。
- 显式开启降级（``--peptiverse-fallback``）时，含修饰/非天然/D-构型的序列按母核近似成
  标准序列、上下文偏离项按「结构上下文已忽略」处理后再推理，输出全程标注
  「降级参考—超出模型适用域」；无法保守映射的一律拒绝。
- 溶血性与膜通透性的官方 best 为 cuML SVM（Windows 不可用），本适配器用 basic 清单的 XGB
  与 basic 阈值（0.2801 / 0.4301），该降级写进模型名与逐项 note/applicability。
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

_MODEL_LABEL = "PeptiVerse（ChatterjeeLab；ESM-2 650M / ChemBERTa-77M；溶血/膜通透性为 basic XGB 降级）"
_COMMON_APPLICABILITY = (
    "PeptiVerse 官方模型输出，未经本工具验证；适用域以模型文档为准"
)
_PROB_BOUNDARY = "分类输出为概率，阈值取自官方模型清单"
_BASIC_XGB_BOUNDARY = (
    "官方 best 为 cuML SVM（Windows 不可用）→ 本机降级 basic XGB，阈值 {thr}"
)
_CANONICAL = re.compile(r"^[ACDEFGHIKLMNPQRSTVWY]+$")
_CANONICAL_LETTERS = frozenset("ACDEFGHIKLMNPQRSTVWY")

# 结构上下文里会让「线性未修饰标准肽」这一适用域失效的字段（AnalysisContext 字段名）。
_CONTEXT_LIST_FIELDS = (
    "labels", "disulfides", "lactams", "staples", "diaryl_ethers",
    "protections", "metals", "salts", "triazoles", "thioethers",
    "counterions", "protonations",
)
_CONTEXT_TEXT_FIELDS = (("cyclization", "none"), ("protected", "none"), ("resin", ""))


def config() -> tuple[str, Path] | None:
    python = os.environ.get(ENV_PYTHON, "").strip()
    root = os.environ.get(ENV_ROOT, "").strip()
    if not python or not root:
        return None
    return python, Path(root)


def is_canonical(sequence: str) -> bool:
    return bool(_CANONICAL.fullmatch(sequence.strip()))


def context_deviations(ctx) -> list[str]:
    """列出 AnalysisContext 中偏离「线性、未修饰、无盐、无金属的标准肽」的结构项。

    模型只吃裸序列，环化/保护基/盐/金属/标记/树脂结合态等只存在于上下文的结构变化
    不会体现在输入序列里，必须在这里拦住；返回空列表表示上下文未偏离适用域。
    """
    if ctx is None:
        return []
    notes: list[str] = []
    for name, blank in _CONTEXT_TEXT_FIELDS:
        value = str(getattr(ctx, name, blank) or "").strip()
        if value != blank:
            notes.append(f"{name}={value}")
    for name in _CONTEXT_LIST_FIELDS:
        items = [str(v).strip() for v in (getattr(ctx, name, ()) or ()) if str(v).strip()]
        if items:
            notes.append(f"{name}={'、'.join(items)}")
    try:
        axial_water = int(getattr(ctx, "axial_water", 0) or 0)
    except (TypeError, ValueError):
        axial_water = -1
    if axial_water != 0:
        notes.append(f"axial_water={axial_water}")
    return notes


def degraded_canonical_sequence(sequence: str) -> tuple[str | None, list[str]]:
    """把含修饰/非天然/D-构型的序列近似成标准 20 种 L-氨基酸序列（降级参考用）。

    映射规则保守，宁可拒绝也不猜：
    - 侧链修饰：剥除，保留母核残基；
    - 非天然残基别名：借用 ``residues.NON_NATURAL`` 登记的 ``base_aa`` 母核；
    - D-构型：按对应 L-残基近似；
    - N/C 端修饰与静态修饰：剥除；
    - 只有元素组成的 X 残基、非标准残基、位点不确定项（区间/labile/未知修饰）：拒绝。

    返回 (近似序列, 逐处近似说明)；拒绝时返回 (None, 原因列表)。
    """
    from .parsing import ParseError, parse_sequence
    from .residues import lookup_alias

    try:
        parsed = parse_sequence(sequence)
    except ParseError as exc:
        return None, [f"序列无法解析：{exc.message}"]
    if parsed.unsupported:
        return None, ["含位点不确定项：" + "；".join(parsed.unsupported)]

    notes: list[str] = []
    out: list[str] = []
    for r in parsed.residues:
        if r.alias:
            entry = lookup_alias(r.alias)
            if entry is None:
                return None, [f"位置 {r.pos} 的非天然残基 {r.alias} 未登记母核映射"]
            if entry.category == "D-构型":
                notes.append(f"位置 {r.pos}：{r.alias}（D-构型）按 L-{entry.base_aa} 近似")
            else:
                notes.append(f"位置 {r.pos}：{r.alias}（{entry.category}）按母核 {entry.base_aa} 近似")
            if r.mods:
                notes.append(f"位置 {r.pos}：剥除附加修饰 {'、'.join(r.mods)}")
            out.append(entry.base_aa)
            continue
        if r.aa == "X":
            return None, [f"位置 {r.pos} 的 X 残基只有元素组成（无别名），无法映射母核"]
        if r.aa not in _CANONICAL_LETTERS:
            return None, [f"位置 {r.pos} 的残基 {r.aa} 不是标准 20 种氨基酸"]
        if r.mods:
            notes.append(f"位置 {r.pos}：{r.aa} 剥除修饰 {'、'.join(r.mods)}")
        out.append(r.aa)

    if parsed.nterm_mods:
        notes.append("N 端剥除：" + "、".join(parsed.nterm_mods))
    if parsed.cterm_mods:
        notes.append("C 端剥除：" + "、".join(parsed.cterm_mods))
    if parsed.static_mods:
        notes.append("静态修饰剥除：" + "、".join(parsed.static_mods))
    if not out:
        return None, ["序列没有可映射的残基"]
    return "".join(out), notes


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
        boundary = _BASIC_XGB_BOUNDARY.format(thr="0.4301")
        predictions["permeability"] = {
            "value": _fmt_prob(float(item["score"])),
            "note": _prob_note(item.get("threshold"), item.get("label"), "易穿透", "不易穿透")
            + "；穿透性分类概率，非 PAMPA/Caco-2 定量值"
            + f"；{boundary}",
            "applicability": _applicability("序列模型（ESM-2 650M）", classifier=True)
            + f"；{boundary}",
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
        boundary = _BASIC_XGB_BOUNDARY.format(thr="0.2801")
        predictions["hemolysis"] = {
            "value": _fmt_prob(float(item["score"])),
            "note": _prob_note(item.get("threshold"), item.get("label"), "溶血风险高", "溶血风险低")
            + "；概率是风险指示，不是 HC50 浓度"
            + f"；{boundary}",
            "applicability": _applicability("序列模型（ESM-2 650M）", classifier=True)
            + f"；{boundary}",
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
    allow_degraded: bool = False,
    ctx=None,
) -> tuple[dict | None, str]:
    """运行外部模型，返回 (predictions, 状态说明)。

    predictions 为 None 表示未获得任何模型输出；状态说明始终给出原因，
    供报告「性质预测」一节展示，不伪造数值。

    ``ctx`` 为 AnalysisContext：环化/保护形式/保护基覆盖/标记/金属/盐/反离子/质子化/
    树脂结合态/轴向水任一非默认即超出模型适用域（这些结构变化不在输入序列里）。

    ``allow_degraded=True`` 时，非标准序列按 ``degraded_canonical_sequence`` 近似成
    标准序列、上下文偏离项按「结构上下文已忽略」处理后再推理，输出逐项标注
    「降级参考—超出模型适用域」。
    """
    cfg = config()
    if cfg is None:
        return None, (
            "未接入（未配置 PEPSYNTH_PEPTIVERSE_PYTHON / "
            "PEPSYNTH_PEPTIVERSE_ROOT）"
        )
    python, root = cfg
    original = sequence.strip()
    seq = original
    degraded_notes: list[str] = []
    ctx_notes = context_deviations(ctx)
    if ctx_notes and not allow_degraded:
        return None, (
            "不适用（结构上下文超出模型适用域："
            + "；".join(ctx_notes)
            + "；模型只接受线性、未修饰的标准 20 种 L-氨基酸序列；"
            "加 --peptiverse-fallback 可忽略结构上下文后给降级参考值）"
        )
    if not is_canonical(seq):
        if not allow_degraded:
            return None, (
                "不适用（仅支持未修饰的标准 20 种 L-氨基酸序列；"
                "含修饰/非天然残基/D-构型/特殊端基时不下发模型；"
                "加 --peptiverse-fallback 可按母核近似后给降级参考值）"
            )
        approx, reasons = degraded_canonical_sequence(seq)
        if approx is None:
            return None, "不适用（无法降级近似：" + "；".join(reasons) + "）"
        seq = approx
        degraded_notes.extend(reasons)
    degraded_notes.extend(ctx_notes)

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

    if degraded_notes:
        parts: list[str] = []
        if seq != original:
            parts.append(f"原输入 {original} 已按母核近似为 {seq}")
        if ctx_notes:
            parts.append("结构上下文已忽略（" + "；".join(ctx_notes) + "）")
        detail = "；".join(parts)
        tag = f"降级参考（超出模型适用域；{detail}）"
        for item in predictions["predictions"].values():
            item["note"] = f"{tag}；{item['note']}"
            item["applicability"] = f"{tag}；{item['applicability']}"
        predictions["model"] = f"{_MODEL_LABEL}｜降级参考"
        predictions["degraded"] = True
        predictions["degraded_sequence"] = seq
        predictions["degradation_notes"] = degraded_notes
        shown = "；".join(degraded_notes[:5])
        more = f"；另有 {len(degraded_notes) - 5} 处" if len(degraded_notes) > 5 else ""
        status += (
            f"；降级参考—超出模型适用域，仅供数量级参考：{detail}"
            f"（{len(degraded_notes)} 处：{shown}{more}）"
        )
    return predictions, status
