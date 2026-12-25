"""Clean-room IEC 61131-3 Structured Text (ST) translator for open-smc2."""

from __future__ import annotations

import re
from collections import defaultdict

from .ladder_ast import LadderNode, LadderRung, parse_pou_ladder
from .project import PouInfo

__all__ = [
    "render_pou_st",
    "render_rung_st",
]

_NON_IDENT_RE = re.compile(r"[^A-Za-z0-9_]+")


def _escape_st_comment(text: str) -> str:
    return text.replace("*)", "* )")


def _clean_ident(raw: str) -> str:
    cleaned = _NON_IDENT_RE.sub("_", raw.strip()).strip("_")
    return cleaned or "Inst"


def _render_contact(
    node: LadderNode,
    pre_stmts: list[str],
    seen_edges: dict[tuple[str, str], str],
) -> str:
    var = node.var.strip() or "TRUE"
    if node.rising_edge or node.falling_edge:
        edge_kind = "P" if node.rising_edge else "N"
        fb_type = "R_TRIG" if node.rising_edge else "F_TRIG"
        key = (edge_kind, var)
        if key not in seen_edges:
            inst = f"{fb_type}_{_clean_ident(var)}"
            seen_edges[key] = inst
            pre_stmts.append(f"{inst}(CLK := {var}); (* {edge_kind} edge detection *)")
        expr = f"{seen_edges[key]}.Q"
        return f"NOT {expr}" if node.negated else expr
    return f"NOT {var}" if node.negated else var


def _build_condition_expr(
    contacts: list[LadderNode],
    pre_stmts: list[str],
    seen_edges: dict[tuple[str, str], str],
) -> str:
    """Combine contacts into an IEC 61131-3 boolean expression.

    Contacts sharing the same X column (or stacked vertically across Y rows)
    are grouped as parallel OR branches; columns left-to-right are joined
    with series AND.
    """
    if not contacts:
        return "TRUE"

    by_col: dict[int, list[LadderNode]] = defaultdict(list)
    for node in contacts:
        by_col[node.x].append(node)

    terms: list[str] = []
    for col in sorted(by_col):
        col_nodes = sorted(by_col[col], key=lambda n: n.y)
        if len(col_nodes) == 1:
            terms.append(_render_contact(col_nodes[0], pre_stmts, seen_edges))
        else:
            branch_exprs = [
                _render_contact(n, pre_stmts, seen_edges) for n in col_nodes
            ]
            joined = " OR ".join(branch_exprs)
            terms.append(f"({joined})")

    if len(terms) == 1:
        return terms[0]
    return " AND ".join(terms)


def _format_box_call(node: LadderNode) -> str:
    name = (node.name or node.kind.upper()).strip()
    args: list[str] = []
    for pin in node.inputs:
        if pin.is_power_flow:
            continue
        if pin.arg and pin.var:
            args.append(f"{pin.arg} := {pin.var}")
        elif pin.var:
            args.append(pin.var)
    for pin in node.outputs:
        if pin.is_power_flow:
            continue
        if pin.arg and pin.var:
            args.append(f"{pin.arg} => {pin.var}")
        elif pin.var:
            args.append(pin.var)
    return f"{name}({', '.join(args)});"


def _render_coil(node: LadderNode, cond_expr: str) -> list[str]:
    target = node.var.strip()
    if not target:
        return []
    if node.set_coil:
        return [
            f"IF {cond_expr} THEN",
            f"    {target} := TRUE;",
            "END_IF;",
        ]
    if node.reset_coil:
        return [
            f"IF {cond_expr} THEN",
            f"    {target} := FALSE;",
            "END_IF;",
        ]
    if node.negated:
        return [f"{target} := NOT ({cond_expr});"]
    return [f"{target} := {cond_expr};"]


def render_rung_st(rung: LadderRung) -> str:
    """Translate a parsed :class:`LadderRung` into IEC 61131-3 Structured Text."""
    comment = _escape_st_comment(rung.comment.strip()) if rung.comment else ""
    header = f"(* Rung {rung.number}: {comment} *)" if comment else f"(* Rung {rung.number} *)"
    lines: list[str] = [header]

    contacts = [n for n in rung.nodes if n.kind == "contact" and n.var.strip()]
    boxes = [n for n in rung.nodes if n.kind in ("fn", "fb") and (n.name or "").strip()]
    ists = [n for n in rung.nodes if n.kind == "ist" and (n.code or "").strip()]
    coils = [n for n in rung.nodes if n.kind == "coil" and n.var.strip()]

    if not contacts and not boxes and not ists and not coils:
        lines.append("(* Empty rung *)")
        return "\n".join(lines) + "\n"

    pre_stmts: list[str] = []
    seen_edges: dict[tuple[str, str], str] = {}
    cond_expr = _build_condition_expr(contacts, pre_stmts, seen_edges)
    lines.extend(pre_stmts)

    for box in boxes:
        call_stmt = _format_box_call(box)
        lines.append(f"IF {cond_expr} THEN")
        lines.append(f"    {call_stmt}")
        lines.append("END_IF;")

    for ist in ists:
        body_lines = [ln.rstrip() for ln in ist.code.strip().splitlines()]
        if contacts:
            lines.append(f"IF {cond_expr} THEN")
            for ln in body_lines:
                lines.append(f"    {ln}")
            lines.append("END_IF;")
        else:
            lines.extend(body_lines)

    for coil in coils:
        lines.extend(_render_coil(coil, cond_expr))

    if not boxes and not ists and not coils:
        lines.append(f"(* Condition: {cond_expr} *)")

    return "\n".join(lines) + "\n"


def render_pou_st(pou: PouInfo) -> str:
    """Return IEC 61131-3 Structured Text for a :class:`PouInfo`.

    Native ST POUs return their verbatim ``st_source``. Ladder POUs translate
    all parsed sections and rungs via :func:`render_rung_st`.
    """
    has_ladder = bool(pou.sections or pou.raw_ladder_payload)
    if pou.language == "ST" or (not has_ladder and pou.st_source):
        src = pou.st_source or ""
        if not src:
            return ""
        return src if src.endswith("\n") else src + "\n"

    parsed_sections = [(sec_name, rungs) for sec_name, rungs in parse_pou_ladder(pou) if rungs]
    if not parsed_sections:
        src = pou.st_source or ""
        if src:
            return src if src.endswith("\n") else src + "\n"
        return f"(* POU: {pou.name} ({pou.kind}) — empty body *)\n"

    parts: list[str] = [f"(* POU: {pou.name} ({pou.kind}) *)"]
    multi_sec = len(parsed_sections) > 1
    for sec_name, rungs in parsed_sections:
        if multi_sec:
            parts.append(f"(* Section: {_escape_st_comment(sec_name)} *)")
        for rung in rungs:
            parts.append(render_rung_st(rung).rstrip("\n"))
    return "\n\n".join(parts) + "\n"
