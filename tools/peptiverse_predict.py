#!/usr/bin/env python3
"""PeptiVerse 推理包装：在独立 .peptiverse 环境运行，输出单一 JSON 文件。

用法（由 pepsynth 适配器调用）：
  .peptiverse/python.exe tools/peptiverse_predict.py \
      --root D:/peptiverse --sequence AC DEF... --out result.json

设计边界：
- 只使用 PeptiVerse 官方 best/basic 模型清单中的序列模型与 toxicity(SMILES) 模型；
- 输入必须是未修饰的标准 20 种 L-氨基酸序列（由适配器预检）；
- SMILES 由 RDKit 从序列生成，仅用于 toxicity 模型，边界写入输出 JSON；
- 模型加载/推理异常写入 fatal 字段，不伪造数值。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import types
from datetime import datetime, timezone
from pathlib import Path

CANONICAL = re.compile(r"^[ACDEFGHIKLMNPQRSTVWY]+$")
WT_PROPERTIES = ["hemolysis", "nf", "solubility", "permeability_penetrance", "halflife"]


def _write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True, help="PeptiVerse 仓库/权重目录")
    ap.add_argument("--sequence", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument(
        "--manifest",
        default=str(Path(__file__).resolve().with_name("peptiverse_manifest.csv")),
    )
    args = ap.parse_args()

    out_path = Path(args.out)
    root = Path(args.root).resolve()
    seq = args.sequence.strip()

    result: dict = {
        "model": "PeptiVerse（ChatterjeeLab，HF best/basic；本适配器用无 cuML 的最小模型集）",
        "model_source": "https://huggingface.co/ChatterjeeLab/PeptiVerse",
        "paper_doi": "10.1038/s41467-026-74167-w",
        "preprint_doi": "10.64898/2025.12.31.697180",
        "generated_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "device": "cpu",
        "esm_model": "facebook/esm2_t33_650M_UR50D",
        "sequence": seq,
        "smiles": None,
        "results": {},
        "skipped": {},
        "errors": {},
    }

    if not CANONICAL.fullmatch(seq):
        result["fatal"] = "序列不是未修饰的标准 20 种 L-氨基酸（含修饰/非天然残基/D-构型/特殊端基），不在模型适用域"
        _write(out_path, result)
        return 0

    try:
        from rdkit import Chem

        mol = Chem.MolFromSequence(seq)
        if mol is None:
            result["skipped"]["toxicity"] = "RDKit 无法从序列生成 SMILES"
        else:
            result["smiles"] = Chem.MolToSmiles(mol)
    except Exception as exc:  # noqa: BLE001 - 记录后跳过，不中断其他性质
        result["skipped"]["toxicity"] = f"RDKit 生成 SMILES 失败：{exc}"

    sys.path.insert(0, str(root))
    # inference.py 顶层只用到 seed_everything；避免安装整套 lightning
    fake = types.ModuleType("lightning")
    pl = types.ModuleType("lightning.pytorch")
    pl.seed_everything = lambda *a, **k: None
    fake.pytorch = pl
    sys.modules.setdefault("lightning", fake)
    sys.modules.setdefault("lightning.pytorch", pl)
    # SMILESEmbedder 的 tokenizer 仅在 peptideclm 路径使用；本适配器不用，避免依赖 SmilesPE
    tok_pkg = types.ModuleType("tokenizer")
    tok_pkg.__path__ = []
    tok_mod = types.ModuleType("tokenizer.my_tokenizers")

    class _DisabledSperatedTokenizer:
        def __init__(self, *a, **k) -> None:
            raise RuntimeError("PeptideCLM tokenizer 未启用")

    tok_mod.SMILES_SPE_Tokenizer = _DisabledSperatedTokenizer
    sys.modules.setdefault("tokenizer", tok_pkg)
    sys.modules.setdefault("tokenizer.my_tokenizers", tok_mod)

    try:
        import inference as pv
    except Exception as exc:  # noqa: BLE001
        result["fatal"] = f"无法导入 PeptiVerse inference.py：{exc}"
        _write(out_path, result)
        return 0

    class _DisabledSMILESEmbedder:
        def __init__(self, *a, **k) -> None:
            pass

        def pooled(self, *a, **k):
            raise RuntimeError("PeptideCLM 嵌入未启用")

        def unpooled(self, *a, **k):
            raise RuntimeError("PeptideCLM 嵌入未启用")

    pv.SMILESEmbedder = _DisabledSMILESEmbedder

    started = time.time()
    try:
        predictor = pv.PeptiVersePredictor(
            manifest_path=args.manifest,
            classifier_weight_root=root,
            device="cpu",
        )
    except Exception as exc:  # noqa: BLE001
        result["fatal"] = f"模型加载失败：{exc}"
        result["runtime_seconds"] = round(time.time() - started, 1)
        _write(out_path, result)
        return 0

    for prop in WT_PROPERTIES:
        try:
            item = predictor.predict_property(prop, "wt", seq)
            item["mode"] = "wt"
            item["emb"] = "ESM-2 650M"
            result["results"][prop] = item
        except Exception as exc:  # noqa: BLE001
            result["errors"][prop] = str(exc)

    if result["smiles"]:
        try:
            item = predictor.predict_property("toxicity", "smiles", result["smiles"])
            item["mode"] = "smiles"
            item["emb"] = "ChemBERTa-77M"
            result["results"]["toxicity"] = item
        except Exception as exc:  # noqa: BLE001
            result["errors"]["toxicity"] = str(exc)
    else:
        result["skipped"].setdefault("toxicity", "无可用 SMILES")

    result["runtime_seconds"] = round(time.time() - started, 1)
    _write(out_path, result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
