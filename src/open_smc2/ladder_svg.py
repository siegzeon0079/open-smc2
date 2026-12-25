"""Offline ISA-101 dual LAD/FBD SVG renderer for LadderRung AST objects."""

from __future__ import annotations

import html

from .ladder_ast import LadderNode, LadderRung

MIN_LAD_WIDTH = 760
_CELL_W = 112
_CELL_H = 68
_PAD_X = 28
_PAD_Y = 18
_COIL_MARGIN = 48


def _esc(val: str) -> str:
    return html.escape(val or "", quote=True)


def _node_box_extra_h(node: LadderNode) -> int:
    if node.kind in ("fn", "fb"):
        pin_rows = max(len(node.inputs), len(node.outputs), 1)
        return max(0, pin_rows * 16 - 24)
    if node.kind == "ist":
        line_count = max(1, len((node.code or "").splitlines()))
        return max(0, min(line_count, 6) * 14 - 16)
    return 0


def _contact_symbol(node: LadderNode) -> str:
    if node.negated:
        return "|/|"
    if node.rising_edge:
        return "|P|"
    if node.falling_edge:
        return "|N|"
    return "| |"


def _coil_symbol(node: LadderNode) -> str:
    if node.set_coil:
        return "(S)"
    if node.reset_coil:
        return "(R)"
    if node.negated:
        return "(/)"
    if node.rising_edge:
        return "(P)"
    if node.falling_edge:
        return "(N)"
    return "( )"


def _render_lad_svg(rung: LadderRung) -> str:
    max_x = max((n.x for n in rung.nodes), default=0)
    max_y = max((n.y for n in rung.nodes), default=0)
    for br in rung.branches:
        max_x = max(max_x, br.x1, br.x2)
        max_y = max(max_y, br.y1, br.y2)

    cols = max_x + 1
    rows = max_y + 1
    extra_h = max((_node_box_extra_h(n) for n in rung.nodes), default=0)
    row_h = _CELL_H + extra_h
    width = max(MIN_LAD_WIDTH, _PAD_X * 2 + cols * _CELL_W)
    height = max(84, _PAD_Y * 2 + rows * row_h)

    left_rail_x = _PAD_X - 8
    right_rail_x = width - _PAD_X + 8
    row_max_x: dict[int, int] = {}
    for n in rung.nodes:
        if n.kind != "wire":
            row_max_x[n.y] = max(row_max_x.get(n.y, -1), n.x)
    parts: list[str] = [
        (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}" class="ladder-svg ladder-lad" role="img" '
        f'aria-label="Rung {rung.number} LAD">'),
        f'<rect x="0" y="0" width="{width}" height="{height}" fill="var(--surface, #ffffff)" rx="4"/>',
        (f'<line x1="{left_rail_x}" y1="10" x2="{left_rail_x}" y2="{height - 10}" '
        'stroke="var(--ink, #1f242c)" stroke-width="2.5"/>'),
        (f'<line x1="{right_rail_x}" y1="10" x2="{right_rail_x}" y2="{height - 10}" '
        'stroke="var(--ink, #1f242c)" stroke-width="2.5"/>'),
    ]

    # Parallel branch rails (VLs)
    for br in rung.branches:
        bx = _PAD_X + br.x1 * _CELL_W
        by1 = _PAD_Y + br.y1 * row_h + row_h // 2
        by2 = _PAD_Y + br.y2 * row_h + row_h // 2
        parts.append(
            f'<line x1="{bx}" y1="{by1}" x2="{bx}" y2="{by2}" '
            'stroke="var(--accent, #2c5282)" stroke-width="1.6"/>'
        )

    # Default horizontal bus per row that has nodes
    rows_with_nodes = sorted({n.y for n in rung.nodes}) or [0]
    for ry in rows_with_nodes:
        cy = _PAD_Y + ry * row_h + row_h // 2
        parts.append(
            f'<line x1="{left_rail_x}" y1="{cy}" x2="{right_rail_x}" y2="{cy}" '
            'stroke="var(--muted, #5a6472)" stroke-width="1.4"/>'
        )

    for node in rung.nodes:
        cx = _PAD_X + node.x * _CELL_W + _CELL_W // 2
        cy = _PAD_Y + node.y * row_h + row_h // 2

        if node.kind == "wire":
            continue

        if node.kind == "contact":
            sym = _contact_symbol(node)
            label = _esc(node.var or "?")
            parts.append(
                f'<rect x="{cx - 24}" y="{cy - 13}" width="48" height="26" '
                'fill="var(--surface, #ffffff)"/>'
            )
            parts.append(
                f'<text x="{cx}" y="{cy + 5}" text-anchor="middle" '
                'font-family="ui-monospace, monospace" font-size="14" font-weight="700" '
                f'fill="var(--ink, #1f242c)">{_esc(sym)}</text>'
            )
            parts.append(
                f'<text x="{cx}" y="{cy - 17}" text-anchor="middle" '
                'font-family="ui-monospace, monospace" font-size="10.5" '
                f'fill="var(--ink, #1f242c)">{label}</text>'
            )
        elif node.kind == "coil":
            sym = _coil_symbol(node)
            label = _esc(node.var or "?")
            if node.x == row_max_x.get(node.y, -1):
                cx = max(cx, right_rail_x - _COIL_MARGIN)
            parts.append(
                f'<rect x="{cx - 24}" y="{cy - 13}" width="48" height="26" '
                'fill="var(--surface, #ffffff)"/>'
            )
            parts.append(
                f'<text x="{cx}" y="{cy + 5}" text-anchor="middle" '
                'font-family="ui-monospace, monospace" font-size="14" font-weight="700" '
                f'fill="var(--accent, #2c5282)">{_esc(sym)}</text>'
            )
            parts.append(
                f'<text x="{cx}" y="{cy - 17}" text-anchor="middle" '
                'font-family="ui-monospace, monospace" font-size="10.5" '
                f'fill="var(--ink, #1f242c)">{label}</text>'
            )
        elif node.kind in ("fn", "fb"):
            pin_rows = max(len(node.inputs), len(node.outputs), 1)
            box_w = _CELL_W - 14
            box_h = 28 + pin_rows * 15
            bx = cx - box_w // 2
            by = cy - box_h // 2
            title = _esc(node.name or node.kind.upper())
            parts.append(
                f'<rect x="{bx}" y="{by}" width="{box_w}" height="{box_h}" rx="3" '
                'fill="var(--surface, #ffffff)" stroke="var(--accent, #2c5282)" stroke-width="1.6"/>'
            )
            parts.append(
                f'<line x1="{bx}" y1="{by + 20}" x2="{bx + box_w}" y2="{by + 20}" '
                'stroke="var(--accent, #2c5282)" stroke-width="1"/>'
            )
            parts.append(
                f'<text x="{cx}" y="{by + 14}" text-anchor="middle" '
                'font-family="ui-monospace, monospace" font-size="10.5" font-weight="700" '
                f'fill="var(--accent, #2c5282)">{title}</text>'
            )
            for idx, pin in enumerate(node.inputs):
                py = by + 33 + idx * 15
                pin_lbl = _esc(pin.arg or "IN")
                parts.append(
                    f'<text x="{bx + 5}" y="{py}" font-family="ui-monospace, monospace" '
                    f'font-size="9.5" fill="var(--ink, #1f242c)">{pin_lbl}</text>'
                )
            for idx, pin in enumerate(node.outputs):
                py = by + 33 + idx * 15
                pin_lbl = _esc(pin.arg or "OUT")
                parts.append(
                    f'<text x="{bx + box_w - 5}" y="{py}" text-anchor="end" '
                    f'font-family="ui-monospace, monospace" font-size="9.5" fill="var(--ink, #1f242c)">{pin_lbl}</text>'
                )
        elif node.kind == "ist":
            code_lines = (node.code or "").splitlines()[:6] or ["/* ST */"]
            box_w = _CELL_W - 10
            box_h = 22 + len(code_lines) * 13
            bx = cx - box_w // 2
            by = cy - box_h // 2
            parts.append(
                f'<rect x="{bx}" y="{by}" width="{box_w}" height="{box_h}" rx="3" '
                'fill="var(--surface, #ffffff)" stroke="var(--muted, #5a6472)" stroke-dasharray="3,2" stroke-width="1.4"/>'
            )
            parts.append(
                f'<text x="{bx + 6}" y="{by + 14}" font-family="ui-monospace, monospace" '
                'font-size="9.5" font-weight="700" fill="var(--muted, #5a6472)">INLINE ST</text>'
            )
            for idx, line in enumerate(code_lines):
                parts.append(
                    f'<text x="{bx + 6}" y="{by + 28 + idx * 13}" font-family="ui-monospace, monospace" '
                    f'font-size="9" fill="var(--ink, #1f242c)">{_esc(line[:20])}</text>'
                )
        elif node.kind == "var":
            parts.append(
                f'<text x="{cx}" y="{cy + 4}" text-anchor="middle" '
                'font-family="ui-monospace, monospace" font-size="10.5" '
                f'fill="var(--ink, #1f242c)">{_esc(node.var)}</text>'
            )

    parts.append("</svg>")
    return "".join(parts)


def _fbd_coil_symbol(node: LadderNode) -> str:
    if node.set_coil:
        return "S"
    if node.reset_coil:
        return "R"
    if node.negated:
        return "/="
    if node.rising_edge:
        return "P"
    if node.falling_edge:
        return "N"
    return "="


def _render_fbd_svg(rung: LadderRung) -> str:
    contacts = [n for n in rung.nodes if n.kind == "contact"]
    blocks = [n for n in rung.nodes if n.kind in ("fn", "fb", "ist")]
    coils = [n for n in rung.nodes if n.kind == "coil"]

    has_or = bool(rung.branches) and len({n.y for n in contacts}) > 1
    gate_label = "≥1" if has_or else "&amp;"
    need_gate = len(contacts) > 1

    in_count = max(len(contacts), 1)
    mid_count = max(len(blocks), 1)
    out_count = max(len(coils), 1)
    rows = max(in_count, mid_count, out_count)

    coil_box_w = 54
    coil_box_h = 34
    coil_hdr_h = 12
    coil_step = 56
    top_pad = 30
    height = max(96, top_pad + rows * max(32, coil_step if out_count > 1 else 36) + 20)
    mid_y = top_pad + (height - top_pad - 20) // 2

    pin_x = 128
    cursor_x = pin_x
    parts: list[str] = []

    if need_gate:
        gate_w = 46
        gate_h = max(36, in_count * 26)
        gate_y = mid_y - gate_h // 2
        for idx, c in enumerate(contacts):
            iy = gate_y + 13 + idx * ((gate_h - 26) // max(in_count - 1, 1)) if in_count > 1 else mid_y
            lbl = _esc(c.var or "?")
            parts.append(
                f'<text x="{pin_x - 16}" y="{iy + 4}" text-anchor="end" '
                'font-family="ui-monospace, monospace" font-size="10.5" '
                f'fill="var(--ink, #1f242c)">{lbl}</text>'
            )
            if c.negated:
                parts.append(
                    f'<line x1="{pin_x - 12}" y1="{iy}" x2="{pin_x - 7.5}" y2="{iy}" '
                    'stroke="var(--muted, #5a6472)" stroke-width="1.4"/>'
                )
                parts.append(
                    f'<circle cx="{pin_x - 4}" cy="{iy}" r="3.5" '
                    'fill="var(--surface, #ffffff)" stroke="var(--ink, #1f242c)" stroke-width="1.4"/>'
                )
            else:
                parts.append(
                    f'<line x1="{pin_x - 12}" y1="{iy}" x2="{pin_x}" y2="{iy}" '
                    'stroke="var(--muted, #5a6472)" stroke-width="1.4"/>'
                )
        parts.append(
            f'<rect x="{pin_x}" y="{gate_y}" width="{gate_w}" height="{gate_h}" rx="3" '
            'fill="var(--surface, #ffffff)" stroke="var(--ink, #1f242c)" stroke-width="1.5"/>'
        )
        parts.append(
            f'<text x="{pin_x + gate_w // 2}" y="{mid_y + 5}" text-anchor="middle" '
            'font-family="ui-monospace, monospace" font-size="13" font-weight="700" '
            f'fill="var(--ink, #1f242c)">{gate_label}</text>'
        )
        cursor_x = pin_x + gate_w
    elif len(contacts) == 1:
        c = contacts[0]
        lbl = _esc(c.var or "?")
        target_x = pin_x + 28
        parts.append(
            f'<text x="{pin_x - 12}" y="{mid_y + 4}" text-anchor="end" '
            'font-family="ui-monospace, monospace" font-size="10.5" '
            f'fill="var(--ink, #1f242c)">{lbl}</text>'
        )
        if c.negated:
            parts.append(
                f'<line x1="{pin_x - 8}" y1="{mid_y}" x2="{target_x - 7.5}" y2="{mid_y}" '
                'stroke="var(--muted, #5a6472)" stroke-width="1.4"/>'
            )
            parts.append(
                f'<circle cx="{target_x - 4}" cy="{mid_y}" r="3.5" '
                'fill="var(--surface, #ffffff)" stroke="var(--ink, #1f242c)" stroke-width="1.4"/>'
            )
        else:
            parts.append(
                f'<line x1="{pin_x - 8}" y1="{mid_y}" x2="{target_x}" y2="{mid_y}" '
                'stroke="var(--muted, #5a6472)" stroke-width="1.4"/>'
            )
        cursor_x = target_x
    else:
        target_x = pin_x + 28
        parts.append(
            f'<text x="{pin_x - 12}" y="{mid_y + 4}" text-anchor="end" '
            'font-family="ui-monospace, monospace" font-size="10" fill="var(--muted, #5a6472)">TRUE</text>'
        )
        parts.append(
            f'<line x1="{pin_x - 8}" y1="{mid_y}" x2="{target_x}" y2="{mid_y}" '
            'stroke="var(--muted, #5a6472)" stroke-width="1.4"/>'
        )
        cursor_x = target_x

    if blocks:
        blk = blocks[0]
        blk_x = cursor_x + (18 if not need_gate else 28)
        if not need_gate:
            parts.append(
                f'<line x1="{cursor_x}" y1="{mid_y}" x2="{blk_x}" y2="{mid_y}" '
                'stroke="var(--muted, #5a6472)" stroke-width="1.4"/>'
            )
        else:
            parts.append(
                f'<line x1="{cursor_x}" y1="{mid_y}" x2="{blk_x}" y2="{mid_y}" '
                'stroke="var(--muted, #5a6472)" stroke-width="1.4"/>'
            )
        blk_w = 104
        blk_h = max(36, 26 + max(len(blk.inputs), len(blk.outputs), 1) * 12)
        blk_y = mid_y - blk_h // 2
        blk_lbl = _esc(blk.name or blk.kind.upper())
        parts.append(
            f'<rect x="{blk_x}" y="{blk_y}" width="{blk_w}" height="{blk_h}" rx="3" '
            'fill="var(--surface, #ffffff)" stroke="var(--accent, #2c5282)" stroke-width="1.6"/>'
        )
        parts.append(
            f'<text x="{blk_x + blk_w // 2}" y="{mid_y + 4}" text-anchor="middle" '
            'font-family="ui-monospace, monospace" font-size="10.5" font-weight="700" '
            f'fill="var(--accent, #2c5282)">{blk_lbl}</text>'
        )
        cursor_x = blk_x + blk_w

    out_x = cursor_x + (0 if (not need_gate and not blocks) else 28)
    if coils:
        for idx, coil in enumerate(coils):
            oy = mid_y if len(coils) == 1 else (top_pad + coil_box_h // 2 + idx * coil_step)
            sym = _fbd_coil_symbol(coil)
            var_lbl = _esc(coil.var or "?")
            if out_x > cursor_x:
                parts.append(
                    f'<line x1="{cursor_x}" y1="{oy}" x2="{out_x}" y2="{oy}" '
                    'stroke="var(--accent, #2c5282)" stroke-width="1.4"/>'
                )
            bx = out_x
            by = oy - coil_box_h // 2
            parts.append(
                f'<text x="{bx + coil_box_w // 2}" y="{by - 6}" text-anchor="middle" '
                'font-family="ui-monospace, monospace" font-size="10.5" font-weight="600" '
                f'fill="var(--ink, #1f242c)">{var_lbl}</text>'
            )
            parts.append(
                f'<rect x="{bx}" y="{by}" width="{coil_box_w}" height="{coil_box_h}" rx="2" '
                'fill="var(--surface, #ffffff)" stroke="var(--accent, #2c5282)" stroke-width="1.5"/>'
            )
            parts.append(
                f'<rect x="{bx + 1}" y="{by + 1}" width="{coil_box_w - 2}" height="{coil_hdr_h}" '
                'fill="var(--accent-bg, #dbeafe)"/>'
            )
            parts.append(
                f'<line x1="{bx}" y1="{by + coil_hdr_h}" x2="{bx + coil_box_w}" y2="{by + coil_hdr_h}" '
                'stroke="var(--accent, #2c5282)" stroke-width="1"/>'
            )
            parts.append(
                f'<text x="{bx + coil_box_w // 2}" y="{by + coil_hdr_h + 15}" text-anchor="middle" '
                'font-family="ui-monospace, monospace" font-size="13" font-weight="700" '
                f'fill="var(--accent, #2c5282)">{_esc(sym)}</text>'
            )

    width = max(380, out_x + coil_box_w + 48)
    header = [
        (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}" class="ladder-svg ladder-fbd" role="img" '
        f'aria-label="Rung {rung.number} FBD">'),
        f'<rect x="0" y="0" width="{width}" height="{height}" fill="var(--surface, #ffffff)" rx="4"/>',
    ]
    return "".join(header + parts + ["</svg>"])


def render_rung_svg(rung: LadderRung, mode: str = "lad") -> str:
    """Render a single LadderRung AST as an offline ISA-101 SVG ('lad' or 'fbd')."""
    if (mode or "lad").strip().lower() == "fbd":
        return _render_fbd_svg(rung)
    return _render_lad_svg(rung)


def render_section_svgs(rungs: list[LadderRung], mode: str = "lad") -> list[str]:
    """Render a list of LadderRung AST objects to SVGs in 'lad' or 'fbd' mode."""
    return [render_rung_svg(r, mode=mode) for r in rungs]
