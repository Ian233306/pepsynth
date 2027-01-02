"""本地记录层：报告落盘、版本号、索引与人工填写文件。

需求文档 US-4「重新生成不覆盖历史」与 US-5「保留版本号与旧版引用」在 P0 的落地方式：
每次分析写一个新版本文件，不改旧文件；index.json 记录全部版本与最新版本。
示意图与结构式资产按报告版本隔离写入 reports/<slug>/assets/v{N}/，新版本不覆盖旧版本资产。
"""

from __future__ import annotations

import datetime
import hashlib
import json
import re
import shutil
from pathlib import Path

import yaml

from .models import ManualEntry, Report
from .report import render_json, render_markdown
from .rules.loader import RULES_DIR

MANUAL_FILENAME = "manual.yaml"
INDEX_FILENAME = "index.json"

MANUAL_TARGETS = (
    "dimension", "risk", "mechanism", "profile", "protecting_group", "chelation_metal", "literature",
)
SIGN_TARGETS = ("protecting_group", "chelation_metal")
LITERATURE_SIGN_FIELD = "content_reviewed"

MANUAL_TEMPLATE = """# 人工填写层：实测数据、文献先例、内部工艺参数。
# 工具不会自动生成这些值；本文件由人维护，报告生成时合入并保留填写痕迹。
version: 1

entries:
  # target: dimension | risk | mechanism | profile | protecting_group | chelation_metal
  #   dimension → key 填维度 key（见 rules/dimensions.yaml）
  #   risk      → key 填风险编号（如 RSK-SID-01）
  #   mechanism → key 填机理 key（见 rules/mechanisms.yaml）
  #   profile   → key 填字段名（如 net_charge）
  #   protecting_group / chelation_metal → 保护基/金属元数据人工核实签署：
  #       key 填保护基名（如 Mtt）或金属元素（如 Ga、Cu），field 固定填 verified，
  #       value 写核实结论（脱除条件/正交性），note 写依据/来源（DOI/PMID/CSD/厂商），
  #       author/date 为签署人与日期，全部非空才生效；analyze 时已核实内容写成结论，
  #       未核实仍列入「待验证」（不写成结论）。签署只作用于该次报告，不改写 depiction.yaml。
  #   literature → 文献要点人工核对签署：key 填文献条目 id（见 rules/literature.yaml，如 LIT-ASP-02），
  #       field 固定填 content_reviewed，value 写核对结论（要点/条件与原文一致等），
  #       note 写依据/来源（原文页码/节或 DOI），author/date 为签署人与日期，全部非空才生效；
  #       未签署前报告中该条文献要点标「草稿—待人工核对」，不构成结论。
  # sequence 填裸序列或 ProForma 字符串；填 "*" 表示对所有序列生效。
  # 也可用 `python -m pepsynth annotate ...` 追加条目（自动留痕）。
  - sequence: "*"
    target: dimension
    key: analysis_release
    field: 示例字段
    value: ""
    author: ""
    date: ""
    note: ""
"""


def slugify(sequence: str, name: str = "") -> str:
    base = (name or sequence).strip().lower()
    base = re.sub(r"[^a-z0-9]+", "-", base).strip("-")
    base = base[:40] or "peptide"
    digest = hashlib.sha1(sequence.encode("utf-8")).hexdigest()[:6]
    return f"{base}-{digest}"


def _entry_from_dict(data: dict) -> ManualEntry:
    return ManualEntry(
        target=str(data.get("target", "")),
        key=str(data.get("key", "")),
        field=str(data.get("field", "")),
        value=str(data.get("value", "")),
        author=str(data.get("author", "")),
        date=str(data.get("date", "")),
        note=str(data.get("note", "")),
    )


def load_manual(path: Path, sequence_keys: list[str]) -> list[ManualEntry]:
    """读取 manual.yaml，只返回与当前序列匹配的条目（sequence 为 "*" 的视为全局）。"""
    if not path.exists():
        return []
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    entries: list[ManualEntry] = []
    wanted = set(sequence_keys) | {"*"}
    for raw in data.get("entries") or []:
        if not isinstance(raw, dict):
            continue
        if str(raw.get("sequence", "*")) not in wanted:
            continue
        if not str(raw.get("value", "")).strip():
            continue
        entries.append(_entry_from_dict(raw))
    return entries


def init_manual(path: Path) -> bool:
    if path.exists():
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(MANUAL_TEMPLATE, encoding="utf-8")
    return True


def build_manual_entry(
    *,
    target: str,
    key: str,
    field: str,
    value: str,
    author: str = "",
    date: str = "",
    note: str = "",
    sequence: str = "*",
) -> dict:
    """校验并组装一条 manual.yaml 条目（CLI annotate 与桌面签署共用同一校验与审计格式）。"""
    if target not in MANUAL_TARGETS:
        raise ValueError(f"target 必须是以下之一：{', '.join(MANUAL_TARGETS)}")
    key = key.strip()
    field = field.strip()
    value = value.strip()
    if not key or not field or not value:
        raise ValueError("--key / --field / --value 均不能为空")
    if target in SIGN_TARGETS:
        if field != "verified":
            raise ValueError(
                "protecting_group / chelation_metal 用于保护基/金属元数据人工核实签署，"
                "--field 固定填 verified；--value 写核实结论（脱除条件/正交性），"
                "--note 写依据/来源（DOI/PMID/CSD/厂商）"
            )
        if not author.strip():
            raise ValueError("protecting_group / chelation_metal 人工核实签署必须填写 --author（签署人）")
        if not note.strip():
            raise ValueError(
                "protecting_group / chelation_metal 人工核实签署必须填写 --note（依据/来源，如 DOI/PMID/CSD/厂商）"
            )
    elif target == "literature":
        if field != LITERATURE_SIGN_FIELD:
            raise ValueError(
                "literature 用于文献要点人工核对签署，--field 固定填 content_reviewed；"
                "--value 写核对结论（要点/条件与原文一致等），--note 写依据/来源（原文页码/节或 DOI）"
            )
        if not author.strip():
            raise ValueError("literature 人工核对签署必须填写 --author（签署人）")
        if not note.strip():
            raise ValueError("literature 人工核对签署必须填写 --note（依据/来源，如原文页码/节或 DOI）")
    return {
        "sequence": (sequence or "").strip() or "*",
        "target": target,
        "key": key,
        "field": field,
        "value": value,
        "author": author,
        "date": date or datetime.date.today().isoformat(),
        "note": note,
    }


def append_manual_entry(path: Path, entry: dict) -> None:
    """向 manual.yaml 追加一条记录；保留既有内容与注释，不覆盖历史。"""
    path = Path(path)
    if path.exists():
        text = path.read_text(encoding="utf-8")
        try:
            data = yaml.safe_load(text) or {}
        except yaml.YAMLError as exc:
            raise ValueError(f"{path} 不是合法 YAML，拒绝追加：{exc}") from exc
        if not isinstance(data, dict):
            raise ValueError(f"{path} 顶层不是映射结构，拒绝追加")
    else:
        text = MANUAL_TEMPLATE.split("entries:")[0].rstrip() + "\n"
        data = {}
    if "entries" not in data:
        text = text.rstrip() + "\n\nentries:\n"
    block = yaml.safe_dump([entry], allow_unicode=True, sort_keys=False)
    indented = "\n".join("  " + line for line in block.splitlines())
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.rstrip() + "\n" + indented + "\n", encoding="utf-8")


class BlockStore:
    """砌块规划结果：与报告同规则——新版本落新文件，不覆盖历史。"""

    def __init__(self, root: Path):
        self.root = Path(root)
        self.blocks_dir = self.root / "blocks"
        self.index_path = self.blocks_dir / INDEX_FILENAME

    def _read_index(self) -> dict:
        if not self.index_path.exists():
            return {}
        return json.loads(self.index_path.read_text(encoding="utf-8"))

    def latest_version(self, slug: str) -> int:
        entry = self._read_index().get(slug)
        return int(entry.get("latest", 0)) if entry else 0

    def last_json_path(self, slug: str) -> str | None:
        entry = self._read_index().get(slug)
        if not entry:
            return None
        versions = entry.get("versions") or []
        return versions[-1]["json"] if versions else None

    def save(self, report) -> tuple[Path, Path]:
        target_dir = self.blocks_dir / report.slug
        target_dir.mkdir(parents=True, exist_ok=True)
        stem = f"v{report.version}"
        json_path = target_dir / f"{stem}.json"
        md_path = target_dir / f"{stem}.md"

        from .blocks import render_block_json, render_block_markdown

        json_path.write_text(
            json.dumps(render_block_json(report), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        md_path.write_text(render_block_markdown(report) + "\n", encoding="utf-8")

        index = self._read_index()
        entry = index.setdefault(
            report.slug,
            {"smiles": report.smiles, "versions": [], "latest": 0},
        )
        entry["smiles"] = report.smiles
        entry["versions"].append(
            {
                "version": report.version,
                "generated_at": report.generated_at,
                "rules_version": report.rules_version,
                "supersedes": report.supersedes,
                "json": str(json_path.relative_to(self.blocks_dir)).replace("\\", "/"),
                "md": str(md_path.relative_to(self.blocks_dir)).replace("\\", "/"),
                "score": report.score,
                "level": report.level.value,
            }
        )
        entry["latest"] = report.version
        self.index_path.parent.mkdir(parents=True, exist_ok=True)
        self.index_path.write_text(
            json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        return json_path, md_path


class ReportStore:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.reports_dir = self.root / "reports"
        self.index_path = self.root / INDEX_FILENAME
        self.manual_path = self.root / MANUAL_FILENAME

    def _read_index(self) -> dict:
        if not self.index_path.exists():
            return {}
        return json.loads(self.index_path.read_text(encoding="utf-8"))

    def _write_index(self, index: dict) -> None:
        self.index_path.parent.mkdir(parents=True, exist_ok=True)
        self.index_path.write_text(
            json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )

    def latest_version(self, slug: str) -> int:
        entry = self._read_index().get(slug)
        if not entry:
            return 0
        return int(entry.get("latest", 0))

    def last_report_path(self, slug: str) -> str | None:
        entry = self._read_index().get(slug)
        if not entry:
            return None
        versions = entry.get("versions") or []
        return versions[-1]["json"] if versions else None

    def _copy_diagram_assets(self, report: Report, target_dir: Path) -> dict[str, str]:
        mapping: dict[str, str] = {}
        version = f"v{report.report_version}"
        assets_dir = target_dir / "assets" / version
        for mech in report.mechanisms:
            if not mech.diagram_file:
                continue
            src = RULES_DIR / mech.diagram_file
            dest = assets_dir / f"{mech.key}{src.suffix.lower()}"
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dest)
            mapping[mech.key] = f"assets/{version}/{dest.name}"
        return mapping

    def _write_structure_asset(self, report: Report, target_dir: Path) -> dict[str, str]:
        st = report.structure
        if st.status != "已渲染" or not st.svg:
            return {}
        version = f"v{report.report_version}"
        assets_dir = target_dir / "assets" / version
        dest = assets_dir / "structure.svg"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(st.svg, encoding="utf-8")
        assets = {"structure": f"assets/{version}/structure.svg"}
        if st.conformer and st.conformer.get("status") == "已生成" and st.sdf:
            sdf_dest = assets_dir / "structure_3d.sdf"
            sdf_dest.write_text(st.sdf, encoding="utf-8")
            assets["structure_sdf"] = f"assets/{version}/structure_3d.sdf"
        return assets

    def save(self, report: Report) -> tuple[Path, Path]:
        target_dir = self.reports_dir / report.slug
        target_dir.mkdir(parents=True, exist_ok=True)
        stem = f"v{report.report_version}"
        json_path = target_dir / f"{stem}.json"
        md_path = target_dir / f"{stem}.md"
        assets = self._copy_diagram_assets(report, target_dir)
        assets.update(self._write_structure_asset(report, target_dir))

        json_path.write_text(
            json.dumps(render_json(report, assets), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        md_path.write_text(render_markdown(report, assets) + "\n", encoding="utf-8")

        index = self._read_index()
        entry = index.setdefault(
            report.slug,
            {"sequence": report.profile.proforma, "versions": [], "latest": 0},
        )
        entry["sequence"] = report.profile.proforma
        entry["versions"].append(
            {
                "version": report.report_version,
                "generated_at": report.generated_at,
                "rules_version": report.rules_version,
                "supersedes": report.supersedes,
                "json": str(json_path.relative_to(self.root)).replace("\\", "/"),
                "md": str(md_path.relative_to(self.root)).replace("\\", "/"),
                "counts": report.counts(),
            }
        )
        entry["latest"] = report.report_version
        self._write_index(index)
        return json_path, md_path
