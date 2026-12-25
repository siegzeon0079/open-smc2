"""Offline ISA-101 dual LAD/FBD SVG renderer for LadderRung AST objects."""

from __future__ import annotations

import html

from .ladder_ast import LadderNode, LadderRung

MIN_LAD_WIDTH = 760
_CELL_W = 112
_CELL_H = 68
_PAD_X = 28
_PAD_Y = 20
_COIL_MARGIN = 48

_WIRE_COLOR = "var(--ink-secondary, #525D6B)"
_BORDER_COLOR = "var(--border, #525D6B)"
_BOX_HDR_BG = "var(--bg-surface, #E8EDF3)"
_SURFACE_BG = "var(--bg-elevated, #FFFFFF)"
_INK_COLOR = "var(--ink-primary, #1E242B)"


def _esc(val: str) -> str:
    return html.escape(val or "", quote=True)


def _normalize_en_eno_pins(node: LadderNode) -> tuple[list[str], list[str]]:
    in_labels = [p.arg or "IN" for p in node.inputs]
    out_labels = [p.arg or "OUT" for p in node.outputs]
    if not in_labels or in_labels[0].upper() != "EN":
        in_labels = ["EN"] + [lbl for lbl in in_labels if lbl.upper() != "EN"]
    if not out_labels or out_labels[0].upper() != "ENO":
        out_labels = ["ENO"] + [lbl for lbl in out_labels if lbl.upper() != "ENO"]
    return in_labels, out_labels


def _node_box_extra_h(node: LadderNode) -> int:
    if node.kind in ("fn", "fb"):
        in_labels, out_labels = _normalize_en_eno_pins(node)
        pin_rows = max(len(in_labels), len(out_labels), 1)
        return max(24, pin_rows * 16 + 12)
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


def _coil_modifier(node: LadderNode) -> str:
    if node.set_coil:
        return "S"
    if node.reset_coil:
        return "R"
    if node.negated:
        return "/"
    if node.rising_edge:
        return "P"
    if node.falling_edge:
        return "N"
    return ""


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
        f'<rect x="0" y="0" width="{width}" height="{height}" fill="{_SURFACE_BG}" rx="4"/>',
        (f'<line x1="{left_rail_x}" y1="10" x2="{left_rail_x}" y2="{height - 10}" '
        f'stroke="{_INK_COLOR}" stroke-width="2.5"/>'),
        (f'<line x1="{right_rail_x}" y1="10" x2="{right_rail_x}" y2="{height - 10}" '
        f'stroke="{_INK_COLOR}" stroke-width="2.5"/>'),
    ]

    # Parallel branch rails (VLs)
    for br in rung.branches:
        bx = _PAD_X + br.x1 * _CELL_W
        by1 = _PAD_Y + br.y1 * row_h + row_h // 2
        by2 = _PAD_Y + br.y2 * row_h + row_h // 2
        parts.append(
            f'<line x1="{bx}" y1="{by1}" x2="{bx}" y2="{by2}" '
            f'stroke="{_WIRE_COLOR}" stroke-width="1.6"/>'
        )

    # Default horizontal bus per row that has nodes
    rows_with_nodes = sorted({n.y for n in rung.nodes}) or [0]
    for ry in rows_with_nodes:
        cy = _PAD_Y + ry * row_h + row_h // 2
        parts.append(
            f'<line x1="{left_rail_x}" y1="{cy}" x2="{right_rail_x}" y2="{cy}" '
            f'stroke="{_WIRE_COLOR}" stroke-width="1.5"/>'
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
                f'fill="{_SURFACE_BG}"/>'
            )
            parts.append(
                f'<text x="{cx}" y="{cy + 5}" text-anchor="middle" '
                'font-family="ui-monospace, monospace" font-size="14" font-weight="700" '
                f'fill="{_INK_COLOR}">{_esc(sym)}</text>'
            )
            parts.append(
                f'<text x="{cx}" y="{cy - 17}" text-anchor="middle" '
                'font-family="ui-monospace, monospace" font-size="10.5" '
                f'fill="{_INK_COLOR}">{label}</text>'
            )
        elif node.kind == "coil":
            mod = _coil_modifier(node)
            label = _esc(node.var or "?")
            if node.x == row_max_x.get(node.y, -1):
                cx = max(cx, right_rail_x - _COIL_MARGIN)
            arc_dx = 8
            gap = 15
            parts.append(
                f'<rect x="{cx - gap}" y="{cy - 13}" width="{gap * 2}" height="26" '
                f'fill="{_SURFACE_BG}"/>'
            )
            parts.append(
                f'<path d="M {cx - arc_dx} {cy - 11} A 12 12 0 0 0 {cx - arc_dx} {cy + 11}" '
                f'fill="none" stroke="{_INK_COLOR}" stroke-width="2"/>'
            )
            parts.append(
                f'<path d="M {cx + arc_dx} {cy - 11} A 12 12 0 0 1 {cx + arc_dx} {cy + 11}" '
                f'fill="none" stroke="{_INK_COLOR}" stroke-width="2"/>'
            )
            if mod:
                parts.append(
                    f'<text x="{cx}" y="{cy + 4}" text-anchor="middle" '
                    'font-family="ui-monospace, monospace" font-size="11.5" font-weight="700" '
                    f'fill="{_INK_COLOR}">{_esc(mod)}</text>'
                )
            parts.append(
                f'<text x="{cx}" y="{cy - 17}" text-anchor="middle" '
                'font-family="ui-monospace, monospace" font-size="10.5" '
                f'fill="{_INK_COLOR}">{label}</text>'
            )
        elif node.kind in ("fn", "fb"):
            in_labels, out_labels = _normalize_en_eno_pins(node)
            pin_rows = max(len(in_labels), len(out_labels), 1)
            hdr_h = 20
            pin_step = 15
            box_w = _CELL_W - 14
            box_h = hdr_h + 6 + pin_rows * pin_step
            bx = cx - box_w // 2
            # Align the EN (left) / ENO (right) pin row center (by + hdr_h + 10) with the power bus cy.
            by = cy - (hdr_h + 10)
            title = _esc(node.name or node.kind.upper())
            if node.kind == "fb" and node.var and node.var != node.name:
                parts.append(
                    f'<text x="{cx}" y="{by - 5}" text-anchor="middle" '
                    'font-family="ui-monospace, monospace" font-size="10" font-weight="600" '
                    f'fill="{_INK_COLOR}">{_esc(node.var)}</text>'
                )
            parts.append(
                f'<rect x="{bx}" y="{by}" width="{box_w}" height="{box_h}" rx="2" '
                f'fill="{_SURFACE_BG}" stroke="{_BORDER_COLOR}" stroke-width="1.5"/>'
            )
            parts.append(
                f'<rect x="{bx + 1}" y="{by + 1}" width="{box_w - 2}" height="{hdr_h - 1}" '
                f'fill="{_BOX_HDR_BG}"/>'
            )
            parts.append(
                f'<line x1="{bx}" y1="{by + hdr_h}" x2="{bx + box_w}" y2="{by + hdr_h}" '
                f'stroke="{_BORDER_COLOR}" stroke-width="1"/>'
            )
            parts.append(
                f'<text x="{cx}" y="{by + 14}" text-anchor="middle" '
                'font-family="ui-monospace, monospace" font-size="10.5" font-weight="700" '
                f'fill="{_INK_COLOR}">{title}</text>'
            )
            for idx, pin_lbl in enumerate(in_labels):
                py = by + hdr_h + 13 + idx * pin_step
                parts.append(
                    f'<text x="{bx + 5}" y="{py}" font-family="ui-monospace, monospace" '
                    f'font-size="9.5" fill="{_INK_COLOR}">{_esc(pin_lbl)}</text>'
                )
            for idx, pin_lbl in enumerate(out_labels):
                py = by + hdr_h + 13 + idx * pin_step
                parts.append(
                    f'<text x="{bx + box_w - 5}" y="{py}" text-anchor="end" '
                    f'font-family="ui-monospace, monospace" font-size="9.5" fill="{_INK_COLOR}">{_esc(pin_lbl)}</text>'
                )
        elif node.kind == "ist":
            code_lines = (node.code or "").splitlines()[:6] or ["/* ST */"]
            box_w = _CELL_W - 10
            box_h = 22 + len(code_lines) * 13
            bx = cx - box_w // 2
            by = cy - box_h // 2
            parts.append(
                f'<rect x="{bx}" y="{by}" width="{box_w}" height="{box_h}" rx="2" '
                f'fill="{_SURFACE_BG}" stroke="{_BORDER_COLOR}" stroke-dasharray="3,2" stroke-width="1.4"/>'
            )
            parts.append(
                f'<text x="{bx + 6}" y="{by + 14}" font-family="ui-monospace, monospace" '
                f'font-size="9.5" font-weight="700" fill="{_WIRE_COLOR}">INLINE ST</text>'
            )
            for idx, line in enumerate(code_lines):
                parts.append(
                    f'<text x="{bx + 6}" y="{by + 28 + idx * 13}" font-family="ui-monospace, monospace" '
                    f'font-size="9" fill="{_INK_COLOR}">{_esc(line[:20])}</text>'
                )
        elif node.kind == "var":
            parts.append(
                f'<text x="{cx}" y="{cy + 4}" text-anchor="middle" '
                'font-family="ui-monospace, monospace" font-size="10.5" '
                f'fill="{_INK_COLOR}">{_esc(node.var)}</text>'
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
    coil_box_h = 30
    coil_step = 56
    block_extra = max(
        (
            max(len(_normalize_en_eno_pins(b)[0]), len(_normalize_en_eno_pins(b)[1]), 1) * 15
            for b in blocks
            if b.kind in ("fn", "fb")
        ),
        default=0,
    )
    top_pad = 36
    base_h = top_pad + rows * max(32, coil_step if out_count > 1 else 36) + 24
    height = max(108, base_h, top_pad + 30 + block_extra + 24)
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
                f'fill="{_INK_COLOR}">{lbl}</text>'
            )
            if c.negated:
                parts.append(
                    f'<line x1="{pin_x - 12}" y1="{iy}" x2="{pin_x - 7.5}" y2="{iy}" '
                    f'stroke="{_WIRE_COLOR}" stroke-width="1.5"/>'
                )
                parts.append(
                    f'<circle cx="{pin_x - 4}" cy="{iy}" r="3.5" '
                    f'fill="{_SURFACE_BG}" stroke="{_INK_COLOR}" stroke-width="1.5"/>'
                )
            else:
                parts.append(
                    f'<line x1="{pin_x - 12}" y1="{iy}" x2="{pin_x}" y2="{iy}" '
                    f'stroke="{_WIRE_COLOR}" stroke-width="1.5"/>'
                )
        parts.append(
            f'<rect x="{pin_x}" y="{gate_y}" width="{gate_w}" height="{gate_h}" rx="2" '
            f'fill="{_SURFACE_BG}" stroke="{_BORDER_COLOR}" stroke-width="1.5"/>'
        )
        parts.append(
            f'<text x="{pin_x + gate_w // 2}" y="{mid_y + 5}" text-anchor="middle" '
            'font-family="ui-monospace, monospace" font-size="13" font-weight="700" '
            f'fill="{_INK_COLOR}">{gate_label}</text>'
        )
        cursor_x = pin_x + gate_w
    elif len(contacts) == 1:
        c = contacts[0]
        lbl = _esc(c.var or "?")
        target_x = pin_x + 28
        parts.append(
            f'<text x="{pin_x - 12}" y="{mid_y + 4}" text-anchor="end" '
            'font-family="ui-monospace, monospace" font-size="10.5" '
            f'fill="{_INK_COLOR}">{lbl}</text>'
        )
        if c.negated:
            parts.append(
                f'<line x1="{pin_x - 8}" y1="{mid_y}" x2="{target_x - 7.5}" y2="{mid_y}" '
                f'stroke="{_WIRE_COLOR}" stroke-width="1.5"/>'
            )
            parts.append(
                f'<circle cx="{target_x - 4}" cy="{mid_y}" r="3.5" '
                f'fill="{_SURFACE_BG}" stroke="{_INK_COLOR}" stroke-width="1.5"/>'
            )
        else:
            parts.append(
                f'<line x1="{pin_x - 8}" y1="{mid_y}" x2="{target_x}" y2="{mid_y}" '
                f'stroke="{_WIRE_COLOR}" stroke-width="1.5"/>'
            )
        cursor_x = target_x
    else:
        target_x = pin_x + 28
        parts.append(
            f'<text x="{pin_x - 12}" y="{mid_y + 4}" text-anchor="end" '
            f'font-family="ui-monospace, monospace" font-size="10" fill="{_WIRE_COLOR}">TRUE</text>'
        )
        parts.append(
            f'<line x1="{pin_x - 8}" y1="{mid_y}" x2="{target_x}" y2="{mid_y}" '
            f'stroke="{_WIRE_COLOR}" stroke-width="1.5"/>'
        )
        cursor_x = target_x

    if blocks:
        blk = blocks[0]
        blk_x = cursor_x + (18 if not need_gate else 28)
        parts.append(
            f'<line x1="{cursor_x}" y1="{mid_y}" x2="{blk_x}" y2="{mid_y}" '
            f'stroke="{_WIRE_COLOR}" stroke-width="1.5"/>'
        )
        in_labels, out_labels = _normalize_en_eno_pins(blk)
        pin_rows = max(len(in_labels), len(out_labels), 1)
        hdr_h = 20
        pin_step = 15
        blk_w = 108
        blk_h = hdr_h + 6 + pin_rows * pin_step
        # Align EN (left) / ENO (right) pin row center (blk_y + hdr_h + 10) with mid_y.
        blk_y = mid_y - (hdr_h + 10)
        blk_lbl = _esc(blk.name or blk.kind.upper())
        if blk.kind == "fb" and blk.var and blk.var != blk.name:
            parts.append(
                f'<text x="{blk_x + blk_w // 2}" y="{blk_y - 5}" text-anchor="middle" '
                'font-family="ui-monospace, monospace" font-size="10" font-weight="600" '
                f'fill="{_INK_COLOR}">{_esc(blk.var)}</text>'
            )
        parts.append(
            f'<rect x="{blk_x}" y="{blk_y}" width="{blk_w}" height="{blk_h}" rx="2" '
            f'fill="{_SURFACE_BG}" stroke="{_BORDER_COLOR}" stroke-width="1.5"/>'
        )
        parts.append(
            f'<rect x="{blk_x + 1}" y="{blk_y + 1}" width="{blk_w - 2}" height="{hdr_h - 1}" '
            f'fill="{_BOX_HDR_BG}"/>'
        )
        parts.append(
            f'<line x1="{blk_x}" y1="{blk_y + hdr_h}" x2="{blk_x + blk_w}" y2="{blk_y + hdr_h}" '
            f'stroke="{_BORDER_COLOR}" stroke-width="1"/>'
        )
        parts.append(
            f'<text x="{blk_x + blk_w // 2}" y="{blk_y + 14}" text-anchor="middle" '
            'font-family="ui-monospace, monospace" font-size="10.5" font-weight="700" '
            f'fill="{_INK_COLOR}">{blk_lbl}</text>'
        )
        for idx, pin_lbl in enumerate(in_labels):
            py = blk_y + hdr_h + 13 + idx * pin_step
            parts.append(
                f'<text x="{blk_x + 5}" y="{py}" font-family="ui-monospace, monospace" '
                f'font-size="9.5" fill="{_INK_COLOR}">{_esc(pin_lbl)}</text>'
            )
        for idx, pin_lbl in enumerate(out_labels):
            py = blk_y + hdr_h + 13 + idx * pin_step
            parts.append(
                f'<text x="{blk_x + blk_w - 5}" y="{py}" text-anchor="end" '
                f'font-family="ui-monospace, monospace" font-size="9.5" fill="{_INK_COLOR}">{_esc(pin_lbl)}</text>'
            )
        cursor_x = blk_x + blk_w

    out_x = cursor_x + (0 if (not need_gate and not blocks) else 28)
    if coils:
        for idx, coil in enumerate(coils):
            oy = mid_y if len(coils) == 1 else (top_pad + coil_box_h // 2 + idx * coil_step)
            sym = _fbd_coil_symbol(coil)
            var_lbl = _esc(coil.var or "?")
            bx = out_x
            by = oy - coil_box_h // 2
            if out_x > cursor_x:
                if coil.negated:
                    parts.append(
                        f'<line x1="{cursor_x}" y1="{oy}" x2="{bx - 7.5}" y2="{oy}" '
                        f'stroke="{_WIRE_COLOR}" stroke-width="1.5"/>'
                    )
                    parts.append(
                        f'<circle cx="{bx - 4}" cy="{oy}" r="3.5" '
                        f'fill="{_SURFACE_BG}" stroke="{_INK_COLOR}" stroke-width="1.5"/>'
                    )
                else:
                    parts.append(
                        f'<line x1="{cursor_x}" y1="{oy}" x2="{bx}" y2="{oy}" '
                        f'stroke="{_WIRE_COLOR}" stroke-width="1.5"/>'
                    )
            elif coil.negated:
                parts.append(
                    f'<circle cx="{bx - 4}" cy="{oy}" r="3.5" '
                    f'fill="{_SURFACE_BG}" stroke="{_INK_COLOR}" stroke-width="1.5"/>'
                )
            parts.append(
                f'<text x="{bx + coil_box_w // 2}" y="{by - 6}" text-anchor="middle" '
                'font-family="ui-monospace, monospace" font-size="10.5" font-weight="600" '
                f'fill="{_INK_COLOR}">{var_lbl}</text>'
            )
            parts.append(
                f'<rect x="{bx}" y="{by}" width="{coil_box_w}" height="{coil_box_h}" rx="2" '
                f'fill="{_SURFACE_BG}" stroke="{_BORDER_COLOR}" stroke-width="1.5"/>'
            )
            parts.append(
                f'<text x="{bx + coil_box_w // 2}" y="{oy + 5}" text-anchor="middle" '
                'font-family="ui-monospace, monospace" font-size="13" font-weight="700" '
                f'fill="{_INK_COLOR}">{_esc(sym)}</text>'
            )

    width = max(380, out_x + coil_box_w + 48)
    header = [
        (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}" class="ladder-svg ladder-fbd" role="img" '
        f'aria-label="Rung {rung.number} FBD">'),
        f'<rect x="0" y="0" width="{width}" height="{height}" fill="{_SURFACE_BG}" rx="4"/>',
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
