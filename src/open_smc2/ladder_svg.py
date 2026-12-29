"""Offline ISA-101 dual LAD/FBD SVG renderer for LadderRung AST objects."""

from __future__ import annotations

import html

from .ladder_ast import LadderNode, LadderPin, LadderRung

MIN_LAD_WIDTH = 960
_CELL_W = 112
_CELL_H = 56
_PAD_X = 28
_PAD_Y = 14
_COIL_MARGIN = 48
_PIN_CHAR_W = 7.5
_LABEL_CHAR_W = 7.2
_PIN_VAR_CHAR_W = 6.8
_PIN_STUB_LEN = 12
_PIN_VAR_GAP = 4
_FB_CENTER_GAP = 24
_FB_HDR_H = 20
_FB_PIN_STEP = 15
_SVG_HEADER_H = 44
_SVG_MARGIN_X = 20

_CANVAS_BG = "var(--bg-elevated, #FFFFFF)"
_WIRE_COLOR = "var(--svg-wire, #525D6B)"
_RAIL_COLOR = "var(--svg-rail, #1E242B)"
_BORDER_COLOR = "var(--svg-box-stroke, #525D6B)"
_BOX_HDR_BG = "var(--svg-box-hdr, #E2E8F0)"
_SURFACE_BG = "var(--svg-box, #FFFFFF)"
_INK_COLOR = "var(--svg-sym, #1E242B)"
_ACCENT_COLOR = "var(--svg-sym-accent, #2563EB)"
_HDR_BG = "var(--svg-hdr-bg, #E8EDF3)"
_HDR_LINE = "var(--svg-hdr-line, #CBD5E1)"
_HDR_TITLE = "var(--svg-hdr-title, #1E242B)"
_BADGE_BG = "var(--accent-active, #2563EB)"


def _esc(val: str) -> str:
    return html.escape(val or "", quote=True)


def _svg_banner_parts(width: int, rung: LadderRung, mode_badge: str) -> list[str]:
    title = f"Rung {rung.number} — {rung.comment}" if rung.comment else f"Rung {rung.number}"
    badge_w = max(40, int(len(mode_badge) * 7.5 + 16))
    badge_x = max(_SVG_MARGIN_X, width - _SVG_MARGIN_X - badge_w)
    return [
        '<g class="svg-hdr">',
        f'<rect x="0" y="0" width="{width}" height="{_SVG_HEADER_H}" fill="{_HDR_BG}"/>',
        f'<line x1="0" y1="{_SVG_HEADER_H}" x2="{width}" y2="{_SVG_HEADER_H}" stroke="{_HDR_LINE}" stroke-width="1"/>',
        (
            f'<text x="{_SVG_MARGIN_X}" y="27" '
            'font-family="ui-monospace, &quot;Cascadia Code&quot;, &quot;JetBrains Mono&quot;, Consolas, monospace" '
            f'font-size="13" font-weight="700" fill="{_HDR_TITLE}">{_esc(title)}</text>'
        ),
        f'<rect x="{badge_x}" y="12" width="{badge_w}" height="20" rx="3" fill="{_BADGE_BG}"/>',
        (
            f'<text x="{badge_x + badge_w / 2:.1f}" y="26" text-anchor="middle" '
            'font-family="ui-monospace, &quot;Cascadia Code&quot;, &quot;JetBrains Mono&quot;, Consolas, monospace" '
            'font-size="10" font-weight="700" fill="#FFFFFF">'
            f"{_esc(mode_badge)}</text>"
        ),
        '</g>',
    ]


def _normalize_pin_rows(node: LadderNode) -> tuple[list[LadderPin], list[LadderPin]]:
    """Return (in_pins, out_pins) with EN first on inputs and ENO first on outputs."""
    en_pin = next((p for p in node.inputs if (p.arg or "").upper() == "EN"), None)
    other_in = [p for p in node.inputs if p is not en_pin and (p.arg or "").upper() != "EN"]
    in_pins = [en_pin or LadderPin(arg="EN", direction="in", is_power_flow=True), *other_in]

    eno_pin = next((p for p in node.outputs if (p.arg or "").upper() == "ENO"), None)
    other_out = [p for p in node.outputs if p is not eno_pin and (p.arg or "").upper() != "ENO"]
    out_pins = [eno_pin or LadderPin(arg="ENO", direction="out", is_power_flow=True), *other_out]
    return in_pins, out_pins


def _normalize_en_eno_pins(node: LadderNode) -> tuple[list[str], list[str]]:
    in_pins, out_pins = _normalize_pin_rows(node)
    return [p.arg or "IN" for p in in_pins], [p.arg or "OUT" for p in out_pins]


def _measure_fb_ext_widths(node: LadderNode) -> tuple[int, int]:
    """Return (left_ext, right_ext) pixel widths needed for external pin.var stubs & labels."""
    in_pins, out_pins = _normalize_pin_rows(node)
    in_vars = [
        p.var for idx, p in enumerate(in_pins)
        if idx > 0 and (p.arg or "").upper() != "EN" and p.var
    ]
    out_vars = [
        p.var for idx, p in enumerate(out_pins)
        if idx > 0 and (p.arg or "").upper() != "ENO" and p.var
    ]
    left_ext = round(max((len(v) for v in in_vars), default=0) * _PIN_VAR_CHAR_W + _PIN_STUB_LEN + _PIN_VAR_GAP + 8) if in_vars else 0
    right_ext = round(max((len(v) for v in out_vars), default=0) * _PIN_VAR_CHAR_W + _PIN_STUB_LEN + _PIN_VAR_GAP + 8) if out_vars else 0
    return left_ext, right_ext


def _fb_box_metrics(node: LadderNode) -> tuple[int, int, int, int]:
    """Return (box_w, box_h, left_ext, right_ext) for an FB/FN node."""
    in_pins, out_pins = _normalize_pin_rows(node)
    pin_rows = max(len(in_pins), len(out_pins), 1)
    box_w = _measure_fb_box_w(node)
    box_h = _FB_HDR_H + 6 + pin_rows * _FB_PIN_STEP
    left_ext, right_ext = _measure_fb_ext_widths(node)
    return box_w, box_h, left_ext, right_ext


def _append_fb_pin_rows(
    parts: list[str],
    bx: int,
    by: int,
    box_w: int,
    in_pins: list[LadderPin],
    out_pins: list[LadderPin],
) -> None:
    """Append inside-box pin labels and external argument stubs + pin.var labels."""
    for idx, pin in enumerate(in_pins):
        pin_lbl = pin.arg or "IN"
        py = by + _FB_HDR_H + 13 + idx * _FB_PIN_STEP
        pin_cy = by + _FB_HDR_H + 10 + idx * _FB_PIN_STEP
        parts.append(
            f'<text x="{bx + 5}" y="{py}" '
            'font-family="ui-monospace, &quot;Cascadia Code&quot;, &quot;JetBrains Mono&quot;, Consolas, monospace" '
            f'font-size="10.5" font-weight="500" fill="{_INK_COLOR}">{_esc(pin_lbl)}</text>'
        )
        if idx > 0 and pin_lbl.upper() != "EN" and pin.var:
            parts.append(
                f'<line x1="{bx - _PIN_STUB_LEN}" y1="{pin_cy}" x2="{bx}" y2="{pin_cy}" '
                f'stroke="{_WIRE_COLOR}" stroke-width="1.4"/>'
            )
            parts.append(
                f'<text x="{bx - _PIN_STUB_LEN - _PIN_VAR_GAP}" y="{py}" text-anchor="end" '
                'font-family="ui-monospace, &quot;Cascadia Code&quot;, &quot;JetBrains Mono&quot;, Consolas, monospace" '
                f'font-size="10" fill="{_INK_COLOR}">{_esc(pin.var)}</text>'
            )
    for idx, pin in enumerate(out_pins):
        pin_lbl = pin.arg or "OUT"
        py = by + _FB_HDR_H + 13 + idx * _FB_PIN_STEP
        pin_cy = by + _FB_HDR_H + 10 + idx * _FB_PIN_STEP
        parts.append(
            f'<text x="{bx + box_w - 5}" y="{py}" text-anchor="end" '
            'font-family="ui-monospace, &quot;Cascadia Code&quot;, &quot;JetBrains Mono&quot;, Consolas, monospace" '
            f'font-size="10.5" font-weight="500" fill="{_INK_COLOR}">{_esc(pin_lbl)}</text>'
        )
        if idx > 0 and pin_lbl.upper() != "ENO" and pin.var:
            parts.append(
                f'<line x1="{bx + box_w}" y1="{pin_cy}" x2="{bx + box_w + _PIN_STUB_LEN}" y2="{pin_cy}" '
                f'stroke="{_WIRE_COLOR}" stroke-width="1.4"/>'
            )
            parts.append(
                f'<text x="{bx + box_w + _PIN_STUB_LEN + _PIN_VAR_GAP}" y="{py}" text-anchor="start" '
                'font-family="ui-monospace, &quot;Cascadia Code&quot;, &quot;JetBrains Mono&quot;, Consolas, monospace" '
                f'font-size="10" fill="{_INK_COLOR}">{_esc(pin.var)}</text>'
            )


def _node_box_extra_h(node: LadderNode) -> int:
    if node.kind in ("fn", "fb"):
        in_labels, out_labels = _normalize_en_eno_pins(node)
        pin_rows = max(len(in_labels), len(out_labels), 1)
        return max(24, pin_rows * 16 + 12)
    if node.kind == "ist":
        line_count = max(1, len((node.code or "").splitlines()))
        return max(0, min(line_count, 6) * 14 - 16)
    return 0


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


def _measure_fb_box_w(node: LadderNode) -> int:
    """Compute a dynamic box width so title, instance name, and left/right pins never collide."""
    in_labels, out_labels = _normalize_en_eno_pins(node)
    title_str = node.name or node.kind.upper()
    title_w = len(title_str) * _PIN_CHAR_W + 20
    inst_str = node.var if (node.kind == "fb" and node.var and node.var != node.name) else ""
    inst_w = len(inst_str) * _PIN_CHAR_W + 16 if inst_str else 0.0
    max_in_w = max((len(lbl) for lbl in in_labels), default=0) * _PIN_CHAR_W
    max_out_w = max((len(lbl) for lbl in out_labels), default=0) * _PIN_CHAR_W
    # Account for 5px left/right pin text padding plus minimum center clearance.
    pins_w = max_in_w + max_out_w + _FB_CENTER_GAP + 12
    return max(_CELL_W - 14, round(max(title_w, inst_w, pins_w)))


def _render_lad_svg(rung: LadderRung) -> str:
    max_x = max((n.x for n in rung.nodes), default=0)
    max_y = max((n.y for n in rung.nodes), default=0)
    for br in rung.branches:
        max_x = max(max_x, br.x1, br.x2)
        max_y = max(max_y, br.y1, br.y2)

    cols = max_x + 1
    rows = max_y + 1
    col_widths = [_CELL_W] * cols
    row_max_x: dict[int, int] = {}
    for n in rung.nodes:
        if n.kind != "wire":
            row_max_x[n.y] = max(row_max_x.get(n.y, -1), n.x)
        if n.x < 0 or n.x >= cols:
            continue
        if n.kind in ("fn", "fb"):
            box_w, _, left_ext, right_ext = _fb_box_metrics(n)
            needed = left_ext + box_w + right_ext + 18
        elif n.kind in ("contact", "coil"):
            needed = round(len(n.var or "?") * _LABEL_CHAR_W + 24)
        elif n.kind == "var":
            needed = round(len(n.var or "") * 6.8 + 16)
        else:
            needed = _CELL_W
        col_widths[n.x] = max(col_widths[n.x], needed)

    col_x_starts: list[int] = []
    acc_x = _PAD_X
    for cw in col_widths:
        col_x_starts.append(acc_x)
        acc_x += cw

    max_coil_half_px = 0.0
    for n in rung.nodes:
        if n.kind == "coil" and n.x == row_max_x.get(n.y, -1):
            half_px = len(n.var or "?") * _LABEL_CHAR_W / 2.0
            max_coil_half_px = max(max_coil_half_px, half_px)
    coil_margin = max(_COIL_MARGIN, round(max_coil_half_px + 16))

    above_cy = 36
    below_cy = 28
    for n in rung.nodes:
        if n.kind in ("fn", "fb"):
            _, box_h, _, _ = _fb_box_metrics(n)
            above_cy = max(above_cy, 48)
            below_cy = max(below_cy, box_h - (_FB_HDR_H + 10) + 16)
        elif n.kind == "ist":
            line_count = max(1, min(len((n.code or "").splitlines()), 6))
            ist_h = 22 + line_count * 13
            above_cy = max(above_cy, ist_h // 2 + 12)
            below_cy = max(below_cy, ist_h // 2 + 12)
    row_h = above_cy + below_cy
    extra_right = max(0, coil_margin - _COIL_MARGIN)
    width = max(MIN_LAD_WIDTH, _PAD_X * 2 + sum(col_widths) + extra_right)
    body_y0 = _SVG_HEADER_H
    body_h = max(84, _PAD_Y * 2 + rows * row_h)
    height = body_y0 + body_h

    left_rail_x = _PAD_X - 8
    right_rail_x = width - _PAD_X + 8
    svg_class = "ladder-svg ladder-lad wide-svg" if width > 1600 else "ladder-svg ladder-lad"
    parts: list[str] = [
        (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}" class="{svg_class}" role="img" '
        f'aria-label="Rung {rung.number} LAD">'),
        f'<rect x="0" y="0" width="{width}" height="{height}" fill="{_CANVAS_BG}" rx="2"/>',
        *_svg_banner_parts(width, rung, "LAD"),
        (f'<line x1="{left_rail_x}" y1="{body_y0 + 12}" x2="{left_rail_x}" y2="{height - 12}" '
        f'stroke="{_RAIL_COLOR}" stroke-width="2.5"/>'),
        (f'<line x1="{right_rail_x}" y1="{body_y0 + 12}" x2="{right_rail_x}" y2="{height - 12}" '
        f'stroke="{_RAIL_COLOR}" stroke-width="2.5"/>'),
    ]

    # Parallel branch rails (VLs)
    for br in rung.branches:
        bx = col_x_starts[br.x1] if 0 <= br.x1 < cols else _PAD_X + br.x1 * _CELL_W
        by1 = body_y0 + _PAD_Y + br.y1 * row_h + above_cy
        by2 = body_y0 + _PAD_Y + br.y2 * row_h + above_cy
        parts.append(
            f'<line x1="{bx}" y1="{by1}" x2="{bx}" y2="{by2}" '
            f'stroke="{_WIRE_COLOR}" stroke-width="1.6"/>'
        )

    # Precompute FB/FN/IST horizontal box spans per row so the power bus breaks behind boxes.
    row_box_spans: dict[int, list[tuple[int, int]]] = {}
    fb_bx_by_idx: dict[int, int] = {}
    for node_idx, node in enumerate(rung.nodes):
        if node.kind in ("fn", "fb"):
            box_w, _, left_ext, right_ext = _fb_box_metrics(node)
            total_w = left_ext + box_w + right_ext
            if 0 <= node.x < cols:
                foot_x = col_x_starts[node.x] + (col_widths[node.x] - total_w) // 2
            else:
                foot_x = _PAD_X + node.x * _CELL_W + (_CELL_W - total_w) // 2
            bx = foot_x + left_ext
            fb_bx_by_idx[node_idx] = bx
            row_box_spans.setdefault(node.y, []).append((bx, bx + box_w))
        elif node.kind == "ist":
            box_w = _CELL_W - 10
            if 0 <= node.x < cols:
                cx = col_x_starts[node.x] + col_widths[node.x] // 2
            else:
                cx = _PAD_X + node.x * _CELL_W + _CELL_W // 2
            bx = cx - box_w // 2
            row_box_spans.setdefault(node.y, []).append((bx, bx + box_w))

    # Horizontal power bus per row that has nodes, broken around FB/FN/IST box interiors.
    rows_with_nodes = sorted({n.y for n in rung.nodes}) or [0]
    for ry in rows_with_nodes:
        cy = body_y0 + _PAD_Y + ry * row_h + above_cy
        spans = sorted(row_box_spans.get(ry, ()))
        seg_x = left_rail_x
        for b_start, b_end in spans:
            if b_start > seg_x:
                parts.append(
                    f'<line x1="{seg_x}" y1="{cy}" x2="{b_start}" y2="{cy}" '
                    f'stroke="{_WIRE_COLOR}" stroke-width="1.6"/>'
                )
            seg_x = max(seg_x, b_end)
        if right_rail_x > seg_x:
            parts.append(
                f'<line x1="{seg_x}" y1="{cy}" x2="{right_rail_x}" y2="{cy}" '
                f'stroke="{_WIRE_COLOR}" stroke-width="1.6"/>'
            )

    for node_idx, node in enumerate(rung.nodes):
        if 0 <= node.x < cols:
            cx = col_x_starts[node.x] + col_widths[node.x] // 2
        else:
            cx = _PAD_X + node.x * _CELL_W + _CELL_W // 2
        cy = body_y0 + _PAD_Y + node.y * row_h + above_cy

        if node.kind == "wire":
            continue

        if node.kind == "contact":
            label = _esc(node.var or "?")
            is_edge = node.rising_edge or node.falling_edge
            gap = 11 if is_edge else 9
            bar_half_h = 12
            parts.append(
                f'<rect x="{cx - gap}" y="{cy - bar_half_h}" width="{gap * 2}" height="{bar_half_h * 2}" '
                f'fill="{_CANVAS_BG}"/>'
            )
            parts.append(
                f'<line x1="{cx - gap}" y1="{cy - bar_half_h}" x2="{cx - gap}" y2="{cy + bar_half_h}" '
                f'stroke="{_INK_COLOR}" stroke-width="2"/>'
            )
            parts.append(
                f'<line x1="{cx + gap}" y1="{cy - bar_half_h}" x2="{cx + gap}" y2="{cy + bar_half_h}" '
                f'stroke="{_INK_COLOR}" stroke-width="2"/>'
            )
            if node.negated:
                parts.append(
                    f'<line x1="{cx - 6}" y1="{cy + 9}" x2="{cx + 6}" y2="{cy - 9}" '
                    f'stroke="{_INK_COLOR}" stroke-width="2"/>'
                )
            elif is_edge:
                edge_tag = "P" if node.rising_edge else "N"
                parts.append(
                    f'<text x="{cx}" y="{cy + 4}" text-anchor="middle" '
                    'font-family="ui-monospace, &quot;Cascadia Code&quot;, &quot;JetBrains Mono&quot;, Consolas, monospace" '
                    f'font-size="12" font-weight="700" fill="{_ACCENT_COLOR}">{edge_tag}</text>'
                )
            parts.append(
                f'<text x="{cx}" y="{cy - 16}" text-anchor="middle" '
                'font-family="ui-monospace, &quot;Cascadia Code&quot;, &quot;JetBrains Mono&quot;, Consolas, monospace" '
                f'font-size="11.5" font-weight="600" fill="{_INK_COLOR}">{label}</text>'
            )
        elif node.kind == "coil":
            mod = _coil_modifier(node)
            label = _esc(node.var or "?")
            if node.x == row_max_x.get(node.y, -1):
                cx = max(cx, right_rail_x - coil_margin)
            arc_dx = 8
            gap = 15
            parts.append(
                f'<rect x="{cx - gap}" y="{cy - 13}" width="{gap * 2}" height="26" '
                f'fill="{_CANVAS_BG}"/>'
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
                    'font-family="ui-monospace, &quot;Cascadia Code&quot;, &quot;JetBrains Mono&quot;, Consolas, monospace" '
                    f'font-size="12" font-weight="700" fill="{_ACCENT_COLOR}">{_esc(mod)}</text>'
                )
            parts.append(
                f'<text x="{cx}" y="{cy - 16}" text-anchor="middle" '
                'font-family="ui-monospace, &quot;Cascadia Code&quot;, &quot;JetBrains Mono&quot;, Consolas, monospace" '
                f'font-size="11.5" font-weight="600" fill="{_INK_COLOR}">{label}</text>'
            )
        elif node.kind in ("fn", "fb"):
            in_pins, out_pins = _normalize_pin_rows(node)
            box_w, box_h, _, _ = _fb_box_metrics(node)
            bx = fb_bx_by_idx[node_idx]
            fb_cx = bx + box_w // 2
            # Align the EN (left) / ENO (right) pin row center (by + _FB_HDR_H + 10) with the power bus cy.
            by = cy - (_FB_HDR_H + 10)
            title = _esc(node.name or node.kind.upper())
            if node.kind == "fb" and node.var and node.var != node.name:
                parts.append(
                    f'<text x="{fb_cx}" y="{by - 5}" text-anchor="middle" '
                    'font-family="ui-monospace, &quot;Cascadia Code&quot;, &quot;JetBrains Mono&quot;, Consolas, monospace" '
                    f'font-size="10.5" font-weight="600" fill="{_INK_COLOR}">{_esc(node.var)}</text>'
                )
            parts.append(
                f'<rect x="{bx}" y="{by}" width="{box_w}" height="{box_h}" rx="0" '
                f'fill="{_SURFACE_BG}" stroke="{_BORDER_COLOR}" stroke-width="1.5"/>'
            )
            parts.append(
                f'<rect x="{bx + 1}" y="{by + 1}" width="{box_w - 2}" height="{_FB_HDR_H - 1}" '
                f'fill="{_BOX_HDR_BG}"/>'
            )
            parts.append(
                f'<line x1="{bx}" y1="{by + _FB_HDR_H}" x2="{bx + box_w}" y2="{by + _FB_HDR_H}" '
                f'stroke="{_BORDER_COLOR}" stroke-width="1"/>'
            )
            parts.append(
                f'<text x="{fb_cx}" y="{by + 14}" text-anchor="middle" '
                'font-family="ui-monospace, &quot;Cascadia Code&quot;, &quot;JetBrains Mono&quot;, Consolas, monospace" '
                f'font-size="11.5" font-weight="700" fill="{_INK_COLOR}">{title}</text>'
            )
            _append_fb_pin_rows(parts, bx, by, box_w, in_pins, out_pins)
        elif node.kind == "ist":
            code_lines = (node.code or "").splitlines()[:6] or ["/* ST */"]
            box_w = _CELL_W - 10
            box_h = 22 + len(code_lines) * 13
            bx = cx - box_w // 2
            by = cy - box_h // 2
            parts.append(
                f'<rect x="{bx}" y="{by}" width="{box_w}" height="{box_h}" rx="0" '
                f'fill="{_SURFACE_BG}" stroke="{_BORDER_COLOR}" stroke-dasharray="3,2" stroke-width="1.5"/>'
            )
            parts.append(
                f'<text x="{bx + 6}" y="{by + 14}" '
                'font-family="ui-monospace, &quot;Cascadia Code&quot;, &quot;JetBrains Mono&quot;, Consolas, monospace" '
                f'font-size="9.5" font-weight="700" fill="{_WIRE_COLOR}">INLINE ST</text>'
            )
            for idx, line in enumerate(code_lines):
                parts.append(
                    f'<text x="{bx + 6}" y="{by + 28 + idx * 13}" '
                    'font-family="ui-monospace, &quot;Cascadia Code&quot;, &quot;JetBrains Mono&quot;, Consolas, monospace" '
                    f'font-size="9" fill="{_INK_COLOR}">{_esc(line[:20])}</text>'
                )
        elif node.kind == "var":
            parts.append(
                f'<text x="{cx}" y="{cy + 4}" text-anchor="middle" '
                'font-family="ui-monospace, &quot;Cascadia Code&quot;, &quot;JetBrains Mono&quot;, Consolas, monospace" '
                f'font-size="10.5" fill="{_INK_COLOR}">{_esc(node.var)}</text>'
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
    coil_step = max(56, coil_box_h + 26)
    blk_left_ext = 0
    blk_right_ext = 0
    blk_below_mid = 0
    if blocks:
        blk0 = blocks[0]
        if blk0.kind in ("fn", "fb"):
            _, blk0_h, blk_left_ext, blk_right_ext = _fb_box_metrics(blk0)
            blk_below_mid = blk0_h - (_FB_HDR_H + 10) + 18
    top_pad = 36
    base_h = top_pad + rows * max(32, coil_step if out_count > 1 else 36) + 24
    body_y0 = _SVG_HEADER_H
    # Keep mid_y high enough that tall FB boxes fit cleanly below mid_y without clipping.
    min_above_mid = max(54, (in_count * 26) // 2 + 16 if need_gate else 54)
    min_below_mid = max(36, blk_below_mid, (in_count * 26) // 2 + 16 if need_gate else 36)
    body_h = max(108, base_h, min_above_mid + min_below_mid)
    height = body_y0 + body_h
    mid_y = body_y0 + min_above_mid if blk_below_mid > (body_h - top_pad - 20) // 2 else body_y0 + top_pad + (body_h - top_pad - 20) // 2

    max_in_lbl_px = max((len(c.var or "?") * _LABEL_CHAR_W for c in contacts), default=40.0)
    pin_x = max(128, round(max_in_lbl_px + 28))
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
                'font-family="ui-monospace, &quot;Cascadia Code&quot;, &quot;JetBrains Mono&quot;, Consolas, monospace" '
                f'font-size="11" font-weight="600" fill="{_INK_COLOR}">{lbl}</text>'
            )
            if c.negated:
                parts.append(
                    f'<line x1="{pin_x - 12}" y1="{iy}" x2="{pin_x - 7.5}" y2="{iy}" '
                    f'stroke="{_WIRE_COLOR}" stroke-width="1.6"/>'
                )
                parts.append(
                    f'<circle cx="{pin_x - 4}" cy="{iy}" r="3.5" '
                    f'fill="{_CANVAS_BG}" stroke="{_INK_COLOR}" stroke-width="1.6"/>'
                )
            else:
                parts.append(
                    f'<line x1="{pin_x - 12}" y1="{iy}" x2="{pin_x}" y2="{iy}" '
                    f'stroke="{_WIRE_COLOR}" stroke-width="1.6"/>'
                )
        parts.append(
            f'<rect x="{pin_x}" y="{gate_y}" width="{gate_w}" height="{gate_h}" rx="0" '
            f'fill="{_SURFACE_BG}" stroke="{_BORDER_COLOR}" stroke-width="1.5"/>'
        )
        parts.append(
            f'<text x="{pin_x + gate_w // 2}" y="{mid_y + 5}" text-anchor="middle" '
            'font-family="ui-monospace, &quot;Cascadia Code&quot;, &quot;JetBrains Mono&quot;, Consolas, monospace" '
            f'font-size="13" font-weight="700" fill="{_INK_COLOR}">{gate_label}</text>'
        )
        cursor_x = pin_x + gate_w
    elif len(contacts) == 1:
        c = contacts[0]
        lbl = _esc(c.var or "?")
        target_x = pin_x + 28
        parts.append(
            f'<text x="{pin_x - 12}" y="{mid_y + 4}" text-anchor="end" '
            'font-family="ui-monospace, &quot;Cascadia Code&quot;, &quot;JetBrains Mono&quot;, Consolas, monospace" '
            f'font-size="11" font-weight="600" fill="{_INK_COLOR}">{lbl}</text>'
        )
        if c.negated:
            parts.append(
                f'<line x1="{pin_x - 8}" y1="{mid_y}" x2="{target_x - 7.5}" y2="{mid_y}" '
                f'stroke="{_WIRE_COLOR}" stroke-width="1.6"/>'
            )
            parts.append(
                f'<circle cx="{target_x - 4}" cy="{mid_y}" r="3.5" '
                f'fill="{_CANVAS_BG}" stroke="{_INK_COLOR}" stroke-width="1.6"/>'
            )
        else:
            parts.append(
                f'<line x1="{pin_x - 8}" y1="{mid_y}" x2="{target_x}" y2="{mid_y}" '
                f'stroke="{_WIRE_COLOR}" stroke-width="1.6"/>'
            )
        cursor_x = target_x
    else:
        target_x = pin_x + 28
        parts.append(
            f'<text x="{pin_x - 12}" y="{mid_y + 4}" text-anchor="end" '
            'font-family="ui-monospace, &quot;Cascadia Code&quot;, &quot;JetBrains Mono&quot;, Consolas, monospace" '
            f'font-size="10" fill="{_WIRE_COLOR}">TRUE</text>'
        )
        parts.append(
            f'<line x1="{pin_x - 8}" y1="{mid_y}" x2="{target_x}" y2="{mid_y}" '
            f'stroke="{_WIRE_COLOR}" stroke-width="1.6"/>'
        )
        cursor_x = target_x

    if blocks:
        blk = blocks[0]
        blk_x = cursor_x + max(18 if not need_gate else 28, blk_left_ext + 12)
        parts.append(
            f'<line x1="{cursor_x}" y1="{mid_y}" x2="{blk_x}" y2="{mid_y}" '
            f'stroke="{_WIRE_COLOR}" stroke-width="1.6"/>'
        )
        in_pins, out_pins = _normalize_pin_rows(blk)
        box_w, blk_h, _, _ = _fb_box_metrics(blk)
        blk_w = max(108, box_w)
        # Align EN (left) / ENO (right) pin row center (blk_y + _FB_HDR_H + 10) with mid_y.
        blk_y = mid_y - (_FB_HDR_H + 10)
        blk_lbl = _esc(blk.name or blk.kind.upper())
        if blk.kind == "fb" and blk.var and blk.var != blk.name:
            parts.append(
                f'<text x="{blk_x + blk_w // 2}" y="{blk_y - 5}" text-anchor="middle" '
                'font-family="ui-monospace, &quot;Cascadia Code&quot;, &quot;JetBrains Mono&quot;, Consolas, monospace" '
                f'font-size="10.5" font-weight="600" fill="{_INK_COLOR}">{_esc(blk.var)}</text>'
            )
        parts.append(
            f'<rect x="{blk_x}" y="{blk_y}" width="{blk_w}" height="{blk_h}" rx="0" '
            f'fill="{_SURFACE_BG}" stroke="{_BORDER_COLOR}" stroke-width="1.5"/>'
        )
        parts.append(
            f'<rect x="{blk_x + 1}" y="{blk_y + 1}" width="{blk_w - 2}" height="{_FB_HDR_H - 1}" '
            f'fill="{_BOX_HDR_BG}"/>'
        )
        parts.append(
            f'<line x1="{blk_x}" y1="{blk_y + _FB_HDR_H}" x2="{blk_x + blk_w}" y2="{blk_y + _FB_HDR_H}" '
            f'stroke="{_BORDER_COLOR}" stroke-width="1"/>'
        )
        parts.append(
            f'<text x="{blk_x + blk_w // 2}" y="{blk_y + 14}" text-anchor="middle" '
            'font-family="ui-monospace, &quot;Cascadia Code&quot;, &quot;JetBrains Mono&quot;, Consolas, monospace" '
            f'font-size="11.5" font-weight="700" fill="{_INK_COLOR}">{blk_lbl}</text>'
        )
        _append_fb_pin_rows(parts, blk_x, blk_y, blk_w, in_pins, out_pins)
        cursor_x = blk_x + blk_w

    max_coil_half_px = max((len(c.var or "?") * _LABEL_CHAR_W / 2.0 for c in coils), default=0.0)
    out_gap = (
        max(
            28,
            round(blk_right_ext + max_coil_half_px - coil_box_w / 2.0 + 16),
            blk_right_ext + 14,
        )
        if (need_gate or blocks)
        else 0
    )
    out_x = cursor_x + out_gap
    if coils:
        for idx, coil in enumerate(coils):
            oy = mid_y if len(coils) == 1 else (body_y0 + top_pad + coil_box_h // 2 + idx * coil_step)
            sym = _fbd_coil_symbol(coil)
            var_lbl = _esc(coil.var or "?")
            bx = out_x
            by = oy - coil_box_h // 2
            if out_x > cursor_x:
                if coil.negated:
                    parts.append(
                        f'<line x1="{cursor_x}" y1="{oy}" x2="{bx - 7.5}" y2="{oy}" '
                        f'stroke="{_WIRE_COLOR}" stroke-width="1.6"/>'
                    )
                    parts.append(
                        f'<circle cx="{bx - 4}" cy="{oy}" r="3.5" '
                        f'fill="{_CANVAS_BG}" stroke="{_INK_COLOR}" stroke-width="1.6"/>'
                    )
                else:
                    parts.append(
                        f'<line x1="{cursor_x}" y1="{oy}" x2="{bx}" y2="{oy}" '
                        f'stroke="{_WIRE_COLOR}" stroke-width="1.6"/>'
                    )
            elif coil.negated:
                parts.append(
                    f'<circle cx="{bx - 4}" cy="{oy}" r="3.5" '
                    f'fill="{_CANVAS_BG}" stroke="{_INK_COLOR}" stroke-width="1.6"/>'
                )
            parts.append(
                f'<text x="{bx + coil_box_w // 2}" y="{by - 6}" text-anchor="middle" '
                'font-family="ui-monospace, &quot;Cascadia Code&quot;, &quot;JetBrains Mono&quot;, Consolas, monospace" '
                f'font-size="11" font-weight="600" fill="{_INK_COLOR}">{var_lbl}</text>'
            )
            parts.append(
                f'<rect x="{bx}" y="{by}" width="{coil_box_w}" height="{coil_box_h}" rx="0" '
                f'fill="{_SURFACE_BG}" stroke="{_BORDER_COLOR}" stroke-width="1.5"/>'
            )
            parts.append(
                f'<text x="{bx + coil_box_w // 2}" y="{oy + 5}" text-anchor="middle" '
                'font-family="ui-monospace, &quot;Cascadia Code&quot;, &quot;JetBrains Mono&quot;, Consolas, monospace" '
                f'font-size="13" font-weight="700" fill="{_INK_COLOR}">{_esc(sym)}</text>'
            )

    right_pad = max(48, round(max_coil_half_px + 16))
    width = max(MIN_LAD_WIDTH, out_x + coil_box_w + right_pad)
    header = [
        (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}" class="ladder-svg ladder-fbd" role="img" '
        f'aria-label="Rung {rung.number} FBD">'),
        f'<rect x="0" y="0" width="{width}" height="{height}" fill="{_CANVAS_BG}" rx="2"/>',
        *_svg_banner_parts(width, rung, "FBD"),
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
