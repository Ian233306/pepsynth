"""输入解析层：ProForma 2.1 → 规范化序列档案。

约定：
- 天然残基用单字母大写；非天然残基写作 ``X[别名]``（别名见 residues.NON_NATURAL）
  或直接写 ``X[Formula:...]`` / ``X[+质量]``。
- 末端修饰写作 ``[Acetyl]-`` 与 ``-[Amidated]``。
- 出现歧义残基（B/J/Z）、未定域修饰、labile 修饰时**不静默忽略**，
  一律进入 unsupported 清单并阻断依赖位点的分析。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from peptacular import ProFormaAnnotation
from peptacular.diagnostics import (
    PeptacularError,
    ProFormaFormatError,
    UnknownModificationError,
)

from .models import Residue
from .residues import NonNaturalResidue, lookup_alias

AVG_H2O = 18.01528


class ParseError(ValueError):
    def __init__(self, message: str, position: int | None = None, hint: str = ""):
        super().__init__(message)
        self.message = message
        self.position = position
        self.hint = hint

    def render(self) -> str:
        parts = [self.message]
        if self.position is not None:
            parts.append(f"位置：{self.position}")
        if self.hint:
            parts.append(f"建议：{self.hint}")
        return "\n".join(parts)


@dataclass
class ParsedSequence:
    raw: str
    proforma: str  # 送入 peptacular 的规范串（别名已展开为 Formula）
    display: str  # 保留别名的可读串
    annotation: Any
    stripped: str
    residues: list[Residue]
    nterm_mods: list[str] = field(default_factory=list)
    cterm_mods: list[str] = field(default_factory=list)
    static_mods: list[str] = field(default_factory=list)
    unsupported: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def _match_bracket(s: str, i: int) -> int:
    depth = 0
    for j in range(i, len(s)):
        if s[j] == "[":
            depth += 1
        elif s[j] == "]":
            depth -= 1
            if depth == 0:
                return j
    raise ParseError("方括号未闭合", position=i + 1, hint="检查修饰写法，例如 [Oxidation] 或 [Formula:C4H7NO]")


def rewrite_aliases(raw: str) -> tuple[str, dict[int, str]]:
    """把 ``X[别名]`` 展开为 ``X[Formula:...]``，并记录别名所在的残基序号（0-based）。"""
    out: list[str] = []
    aliases: dict[int, str] = {}
    pos = -1
    last_aa = ""
    i = 0
    while i < len(raw):
        ch = raw[i]
        if ch == "[":
            j = _match_bracket(raw, i)
            content = raw[i + 1 : j]
            entry = lookup_alias(content)
            if entry is not None:
                if last_aa != "X":
                    raise ParseError(
                        f"别名修饰 [{content}] 只能挂在 X 残基上",
                        position=i + 1,
                        hint=f"非天然残基请写作 X[{entry.alias}]；末端修饰请用标准名称（如 [Acetyl]-、-[Amidated]）",
                    )
                aliases[pos] = entry.alias
                out.append(f"[Formula:{entry.formula}]")
            else:
                out.append(raw[i : j + 1])
            i = j + 1
            continue
        if ch.isalpha() and ch.isupper():
            pos += 1
            last_aa = ch
        out.append(ch)
        i += 1
    return "".join(out), aliases


def _tag_to_str(tag: Any) -> str:
    name = getattr(tag, "name", None)
    if name:
        return str(name)
    return str(tag)


def _mods_to_names(mods: Any) -> list[str]:
    names: list[str] = []
    if mods is None:
        return names
    for value, _count in mods.parse_items():
        tags = getattr(value, "tags", None)
        if tags:
            names.extend(_tag_to_str(t) for t in tags)
        else:
            names.append(_tag_to_str(value))
    return names


def _render_display(residues: list[Residue], nterm: list[str], cterm: list[str]) -> str:
    parts: list[str] = []
    if nterm:
        parts.append("".join(f"[{m}]" for m in nterm) + "-")
    parts.append("".join(r.label for r in residues))
    if cterm:
        parts.append("-" + "".join(f"[{m}]" for m in cterm))
    return "".join(parts)


_POSITION_RE = re.compile(r"Position (\d+)")


def _find_internal_hyphen(text: str) -> int | None:
    """找出「两侧都有残基」的连字符。ProForma 只允许在末端修饰处使用 ``-``。"""
    depth = 0
    seen_before = False
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "[":
            depth += 1
        elif ch == "]":
            depth -= 1
        elif depth == 0:
            if ch.isalpha() and ch.isupper():
                seen_before = True
            elif ch == "-" and seen_before:
                rest = text[i + 1 :]
                if any(c.isalpha() and c.isupper() for c in _strip_brackets(rest)):
                    return i
        i += 1
    return None


def _strip_brackets(text: str) -> str:
    out: list[str] = []
    depth = 0
    for ch in text:
        if ch == "[":
            depth += 1
        elif ch == "]":
            depth -= 1
        elif depth == 0:
            out.append(ch)
    return "".join(out)


def parse_sequence(raw: str) -> ParsedSequence:
    text = raw.strip()
    if not text:
        raise ParseError("输入为空", hint="请输入 ProForma 序列，例如 [Acetyl]-DEVD-[Amidated]")
    if text.startswith(">"):
        raise ParseError("不支持 FASTA 格式", hint="请只输入序列本身，不要包含标题行")
    text = "".join(text.split())

    bad = _find_internal_hyphen(text)
    if bad is not None:
        raise ParseError(
            "序列内部出现 '-' 分隔符，ProForma 只在末端修饰处使用 '-'",
            position=bad + 1,
            hint="N 端写作 [Acetyl]-，C 端写作 -[Amidated]；不接受 'Ac-DEVD-NH2' 这类简写",
        )

    proforma, aliases = rewrite_aliases(text)

    try:
        annot = ProFormaAnnotation.parse(proforma)
    except ProFormaFormatError as exc:
        msg = str(exc)
        m = _POSITION_RE.search(msg)
        position = int(m.group(1)) if m else None
        raise ParseError(
            "ProForma 语法错误：" + msg.splitlines()[0],
            position=position,
            hint="非天然残基写作 X[别名] 或 X[Formula:...]；末端修饰写作 [Acetyl]- 与 -[Amidated]",
        ) from exc
    except UnknownModificationError as exc:
        raise ParseError(
            "修饰无法识别：" + str(exc).splitlines()[0],
            hint="可用受控词表名称（如 Oxidation）、UNIMOD/MOD 登录号、化学式 [Formula:...]（可用 python -m pepsynth draw 由结构换算）",
        ) from exc
    except PeptacularError as exc:
        msg = str(exc).splitlines()[0]
        if "Mass not available for amino acid" in msg:
            letter = msg.rsplit(": ", 1)[-1].strip()
            if letter == "X":
                raise ParseError(
                    "存在未提供结构的 X 残基",
                    hint="非天然残基必须给出结构：X[Aib]、X[Formula:C4H7NO] 或 X[+85.0528]，不得按天然残基猜测",
                ) from exc
            raise ParseError(
                f"残基 {letter} 为歧义残基，无法确定结构",
                hint="B=Asx、Z=Glx、J=Xle，请替换为明确的残基",
            ) from exc
        raise ParseError("解析失败：" + msg) from exc

    stripped = annot.sequence
    internal = dict(annot.internal_mods)

    unsupported: list[str] = []
    notes: list[str] = []

    static_names = _mods_to_names(annot.static_mods)
    static_map: dict[int, list[str]] = {}
    if static_names:
        try:
            for idx, mods in annot.map_static_mods_to_indexes().items():
                static_map[idx] = [_tag_to_str(t) for m in mods for t in (getattr(m.value, "tags", None) or (m.value,))]
        except Exception as exc:  # noqa: BLE001 - 静态修饰映射失败必须暴露，不能静默跳过
            unsupported.append(f"静态修饰映射失败（{type(exc).__name__}），相关位点分析不可用")

    ambiguous = tuple(annot.ambiguous_residues or ())
    for letter in ambiguous:
        if letter != "X":
            raise ParseError(
                f"残基 {letter} 为歧义残基，无法确定结构",
                hint="B=Asx、Z=Glx、J=Xle，请替换为明确的残基；不得按天然残基猜测",
            )

    for i, aa in enumerate(stripped):
        if aa == "X" and i not in aliases and not internal.get(i):
            raise ParseError(
                f"位置 {i + 1} 的 X 残基未提供结构",
                position=i + 1,
                hint="非天然残基必须给出结构：X[Aib]、X[Formula:C4H7NO] 或 X[+85.0528]",
            )

    try:
        annot.comp()
    except UnknownModificationError as exc:
        raise ParseError(
            "修饰无法识别：" + str(exc).splitlines()[0],
            hint="可用受控词表名称（如 Oxidation）、UNIMOD/MOD 登录号、化学式 [Formula:...]（可用 python -m pepsynth draw 由结构换算）",
        ) from exc
    except PeptacularError as exc:
        raise ParseError("质量无法计算：" + str(exc).splitlines()[0]) from exc

    if annot.intervals:
        unsupported.append("含区间修饰（interval），位点不确定，P0 不做位点级分析")
    if _mods_to_names(annot.labile_mods):
        unsupported.append("含 labile 修饰，位点与质量不确定")
    if _mods_to_names(annot.unknown_mods):
        unsupported.append("含未知质量修饰（unknown mod）")
    if annot.has_charge:
        notes.append(f"输入指定了电荷态（{annot.charge_state}），报告中的分子量为中性质量")

    residues: list[Residue] = []
    for i, aa in enumerate(stripped):
        mods = _mods_to_names(internal.get(i))
        mods.extend(static_map.get(i, []))
        if i in aliases:
            entry = lookup_alias(aliases[i])
            expanded = f"Formula:{entry.formula}"
            mods = [m for m in mods if m != expanded]
        residues.append(Residue(pos=i + 1, aa=aa, alias=aliases.get(i), mods=mods))

    nterm = _mods_to_names(annot.nterm_mods)
    cterm = _mods_to_names(annot.cterm_mods)

    return ParsedSequence(
        raw=raw,
        proforma=proforma,
        display=_render_display(residues, nterm, cterm),
        annotation=annot,
        stripped=stripped,
        residues=residues,
        nterm_mods=nterm,
        cterm_mods=cterm,
        static_mods=static_names,
        unsupported=unsupported,
        notes=notes,
    )


def composition_masses(annot: Any) -> tuple[float, float, str]:
    """返回 (单同位素中性质量, 平均中性质量, Hill 化学式)。"""
    mono = 0.0
    avg = 0.0
    counts: dict[str, int] = {}
    for element, n in annot.comp().items():
        symbol = getattr(element, "symbol", element)
        symbol = str(getattr(symbol, "value", symbol))
        mono += n * float(element.mass)
        avg += n * float(element.average_mass)
        counts[symbol] = counts.get(symbol, 0) + int(n)
    return mono, avg, render_formula(counts)


def render_formula(counts: dict[str, int]) -> str:
    """Hill 记法：C、H 优先，其余按字母序。"""
    order: list[str] = []
    for sym in ("C", "H"):
        if sym in counts:
            order.append(sym)
    order.extend(sorted(s for s in counts if s not in ("C", "H")))
    return "".join(f"{s}{counts[s] if counts[s] != 1 else ''}" for s in order)


def alias_entries(residues: list[Residue]) -> list[tuple[int, NonNaturalResidue]]:
    out = []
    for r in residues:
        if r.alias:
            entry = lookup_alias(r.alias)
            if entry is not None:
                out.append((r.pos, entry))
    return out
