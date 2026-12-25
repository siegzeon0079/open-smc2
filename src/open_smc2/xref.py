"""Cross-reference (XRef) analyzer for Ladder and Structured Text POUs."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Any

from .ladder_ast import parse_pou_ladder
from .project import PouInfo, Smc2Project

_IDENT_RE = re.compile(r"\b[A-Za-z_][A-Za-z0-9_]*\b")
_ST_COMMENT_BLOCK_RE = re.compile(r"\(\*.*?\*\)", re.DOTALL)
_ST_COMMENT_LINE_RE = re.compile(r"//[^\n]*")
_ST_STRING_RE = re.compile(r"'(?:''|[^'])*'|\"(?:\"\"|[^\"])*\"")

_ST_KEYWORDS = frozenset(
    {
        "IF",
        "THEN",
        "ELSIF",
        "ELSE",
        "END_IF",
        "CASE",
        "OF",
        "END_CASE",
        "FOR",
        "TO",
        "BY",
        "DO",
        "END_FOR",
        "WHILE",
        "END_WHILE",
        "REPEAT",
        "UNTIL",
        "END_REPEAT",
        "EXIT",
        "RETURN",
        "AND",
        "OR",
        "XOR",
        "NOT",
        "MOD",
        "TRUE",
        "FALSE",
        "VAR",
        "VAR_INPUT",
        "VAR_OUTPUT",
        "VAR_IN_OUT",
        "VAR_GLOBAL",
        "VAR_EXTERNAL",
        "END_VAR",
        "TYPE",
        "END_TYPE",
        "STRUCT",
        "END_STRUCT",
        "ARRAY",
        "BOOL",
        "BYTE",
        "WORD",
        "DWORD",
        "LWORD",
        "SINT",
        "INT",
        "DINT",
        "LINT",
        "USINT",
        "UINT",
        "UDINT",
        "ULINT",
        "REAL",
        "LREAL",
        "TIME",
        "STRING",
    }
)


@dataclass
class XRefUse:
    pou_name: str
    section_name: str
    rung_or_line: str
    access: str  # "R", "W", "RW", "CALL"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class XRefEntry:
    symbol: str
    data_type: str = ""
    scope: str = ""
    reads: int = 0
    writes: int = 0
    calls: int = 0
    uses: list[XRefUse] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _strip_st_noise(source: str) -> str:
    """Replace comments and string literals with spaces while preserving line breaks."""

    def _keep_newlines(match: re.Match[str]) -> str:
        text = match.group(0)
        return "\n" * text.count("\n")

    cleaned = _ST_STRING_RE.sub(" ", source)
    cleaned = _ST_COMMENT_BLOCK_RE.sub(_keep_newlines, cleaned)
    cleaned = _ST_COMMENT_LINE_RE.sub("", cleaned)
    return cleaned


def _record(
    entries: dict[str, XRefEntry],
    symbol: str,
    pou_name: str,
    section_name: str,
    rung_or_line: str,
    access: str,
    var_index: dict[str, tuple[str, str]],
) -> None:
    sym = (symbol or "").strip()
    if not sym:
        return
    if sym not in entries:
        dtype, scope = var_index.get(sym.lower(), ("", ""))
        entries[sym] = XRefEntry(symbol=sym, data_type=dtype, scope=scope)
    entry = entries[sym]
    entry.uses.append(
        XRefUse(
            pou_name=pou_name,
            section_name=section_name,
            rung_or_line=rung_or_line,
            access=access,
        )
    )
    if access == "R":
        entry.reads += 1
    elif access == "W":
        entry.writes += 1
    elif access == "RW":
        entry.reads += 1
        entry.writes += 1
    elif access == "CALL":
        entry.calls += 1


def _scan_st_snippet(
    source: str,
    pou_name: str,
    section_name: str,
    location_prefix: str,
    declared_vars: set[str],
    entries: dict[str, XRefEntry],
    var_index: dict[str, tuple[str, str]],
) -> None:
    cleaned = _strip_st_noise(source)
    for line_no, raw_line in enumerate(cleaned.splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue
        loc = f"{location_prefix}{line_no}" if location_prefix else f"L{line_no}"
        if ":=" in line:
            lhs, rhs = line.split(":=", 1)
            lhs_idents = [m.group(0) for m in _IDENT_RE.finditer(lhs)]
            if lhs_idents:
                target = lhs_idents[-1]
                if target.upper() not in _ST_KEYWORDS:
                    _record(entries, target, pou_name, section_name, loc, "W", var_index)
            rhs_part = rhs
        else:
            rhs_part = line

        for match in _IDENT_RE.finditer(rhs_part):
            tok = match.group(0)
            if tok.upper() in _ST_KEYWORDS:
                continue
            if declared_vars and tok.lower() not in declared_vars and tok.upper() == tok and len(tok) <= 2:
                continue
            _record(entries, tok, pou_name, section_name, loc, "R", var_index)


def _build_var_index(project: Smc2Project) -> dict[str, tuple[str, str]]:
    index: dict[str, tuple[str, str]] = {}
    for var in project.global_variables:
        if var.name:
            index[var.name.lower()] = (var.data_type, "GLOBAL")
    for pou in list(project.programs) + list(project.function_blocks) + list(project.functions):
        for var in pou.variables:
            if var.name and var.name.lower() not in index:
                index[var.name.lower()] = (var.data_type, pou.name)
    return index


def _pou_declared_set(project: Smc2Project, pou: PouInfo) -> set[str]:
    names = {v.name.lower() for v in project.global_variables if v.name}
    names.update(v.name.lower() for v in pou.variables if v.name)
    return names


def build_xref(project: Smc2Project) -> list[XRefEntry]:
    """Build a sorted Cross-Reference matrix across all Ladder and ST POUs."""
    var_index = _build_var_index(project)
    entries: dict[str, XRefEntry] = {}

    all_pous = list(project.programs) + list(project.function_blocks) + list(project.functions)
    for pou in all_pous:
        declared = _pou_declared_set(project, pou)

        if pou.language == "LAD" and (pou.sections or pou.raw_ladder_payload):
            for sec_name, rungs in parse_pou_ladder(pou):
                for rung in rungs:
                    loc = f"R{rung.number}"
                    for node in rung.nodes:
                        if node.kind == "contact" and node.var:
                            _record(entries, node.var, pou.name, sec_name, loc, "R", var_index)
                        elif node.kind == "coil" and node.var:
                            _record(entries, node.var, pou.name, sec_name, loc, "W", var_index)
                        elif node.kind in ("fn", "fb"):
                            if node.name:
                                _record(entries, node.name, pou.name, sec_name, loc, "CALL", var_index)
                            for pin in node.inputs:
                                if not pin.is_power_flow and pin.var:
                                    _record(entries, pin.var, pou.name, sec_name, loc, "R", var_index)
                            for pin in node.outputs:
                                if not pin.is_power_flow and pin.var:
                                    _record(entries, pin.var, pou.name, sec_name, loc, "W", var_index)
                        elif node.kind == "ist" and node.code:
                            _scan_st_snippet(
                                node.code,
                                pou.name,
                                sec_name,
                                f"R{rung.number}:L",
                                declared,
                                entries,
                                var_index,
                            )

        if pou.st_source:
            _scan_st_snippet(
                pou.st_source,
                pou.name,
                pou.name,
                "L",
                declared,
                entries,
                var_index,
            )

    return [entries[k] for k in sorted(entries, key=lambda s: s.lower())]
