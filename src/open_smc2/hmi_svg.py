"""Self-contained ISA-101 inline SVG wireframe renderer for Omron NA-HMI screens."""

from __future__ import annotations

import html
import re

from .project import HmiControl, HmiScreen, is_uuid

_ID_SAFE_RE = re.compile(r"[^a-zA-Z0-9_-]+")


def _esc(value: str) -> str:
    return html.escape(value, quote=True)


def _screen_id_prefix(screen: HmiScreen) -> str:
    slug = _ID_SAFE_RE.sub("-", (screen.name or "screen").strip()).strip("-").lower() or "screen"
    idx = str(screen.page_index) if screen.page_index is not None else "p"
    return f"hmi-{slug}-{idx}"


def _widget_kind(ctrl: HmiControl) -> str:
    rk = (ctrl.resource_key or ctrl.name or "").lower()
    if "triangle" in rk or "arrow" in rk:
        return "Triangle"
    if "ellipse" in rk or "circle" in rk:
        return "Ellipse"
    if "line" in rk:
        return "Line"
    if "momentarybutton" in rk or "momentary" in rk:
        return "MomentaryButton"
    if "button" in rk or rk.startswith("btn"):
        return "Button"
    if "label" in rk or "text" in rk:
        return "Label"
    if "alarm" in rk:
        return "AlarmViewer"
    if "recipe" in rk:
        return "RecipeViewer"
    if "datalog" in rk or "trend" in rk:
        return "Trend"
    if "lamp" in rk or "indicator" in rk or "status" in rk:
        return "Lamp"
    if "dataedit" in rk or "edit" in rk or "input" in rk:
        return "DataEdit"
    if "numeric" in rk or "display" in rk:
        return "DataDisplay"
    if "group" in rk or "panel" in rk or "container" in rk:
        return "Container"
    if "rect" in rk or "banner" in rk or "shape" in rk:
        return "Rectangle"
    return "Control"


def _fallback_palette(kind: str) -> tuple[str, str]:
    """Return (fill, stroke) ISA-101 fallback colors for a widget kind."""
    if kind in ("Button", "MomentaryButton"):
        return ("#DBEAFE", "#2563EB")
    if kind == "AlarmViewer":
        return ("#FEE2E2", "#DC2626")
    if kind == "RecipeViewer":
        return ("#E0F2FE", "#0369A1")
    if kind == "Lamp":
        return ("#FEF3C7", "#D97706")
    if kind == "DataEdit":
        return ("#FFFFFF", "#2563EB")
    if kind == "DataDisplay":
        return ("#FFFFFF", "#525D6B")
    if kind == "Container":
        return ("#F7F8FA", "#98A2B3")
    if kind == "Label":
        return ("none", "none")
    if kind == "Rectangle":
        return ("#ECEEF2", "#98A2B3")
    return ("#FFFFFF", "#98A2B3")


def _clip_label(text: str, width: float, font_size: float = 13.0) -> str:
    if not text:
        return ""
    max_chars = max(3, int((width - 10) / max(6.0, font_size * 0.56)))
    if len(text) <= max_chars:
        return text
    return text[: max(1, max_chars - 1)] + "…"


def _wrap_two_lines(text: str, width: float, font_size: float) -> list[str]:
    if not text:
        return []
    max_chars = max(4, int((width - 12) / max(5.2, font_size * 0.56)))
    if len(text) <= max_chars:
        return [text]
    words = text.split()
    if len(words) <= 1:
        return [text[: max(1, max_chars - 1)] + "…"]
    line1 = ""
    rest_idx = 0
    for idx, word in enumerate(words):
        cand = f"{line1} {word}".strip()
        if len(cand) <= max_chars:
            line1 = cand
            rest_idx = idx + 1
        else:
            break
    if not line1:
        line1 = words[0][: max(1, max_chars - 1)] + "…"
        rest_idx = 1
    rem = " ".join(words[rest_idx:])
    if not rem:
        return [line1]
    if len(rem) > max_chars:
        rem = rem[: max(1, max_chars - 1)] + "…"
    return [line1, rem]


def _pick_ink(fill: str, bg: str = "#F7F8FA") -> str:
    color = bg if fill in ("", "none", "transparent") else fill
    if len(color) == 7 and color.startswith("#"):
        try:
            r = int(color[1:3], 16)
            g = int(color[3:5], 16)
            b = int(color[5:7], 16)
            if (0.299 * r + 0.587 * g + 0.114 * b) < 120:
                return "#FFFFFF"
        except ValueError:
            return "#1E242B"
    return "#1E242B"


def _is_orthogonal_rotation(angle: float) -> bool:
    return bool(angle) and abs((angle % 180.0) - 90.0) < 1.0


def _build_tooltip(ctrl: HmiControl, kind: str) -> str:
    parts: list[str] = [ctrl.name or kind]
    ctrl_type = ctrl.resource_key or kind
    if ctrl_type and ctrl_type != parts[0]:
        parts.append(f"Type: {ctrl_type}")
    if ctrl.text:
        parts.append(f"Text: {ctrl.text}")
    bind_parts = [
        p
        for p in (
            ctrl.variable_name if ctrl.variable_name else "",
            ctrl.expression if ctrl.expression and ctrl.expression != ctrl.variable_name else "",
        )
        if p
    ]
    if bind_parts:
        parts.append(f"Bind: {' / '.join(bind_parts)}")
    if ctrl.rotation_angle:
        parts.append(f"Rotation: {ctrl.rotation_angle:g}°")
    if ctrl.events:
        ev_names = ", ".join(ev.resource_key.split(".")[-1] for ev in ctrl.events if ev.resource_key)
        summary = f"Events: {len(ctrl.events)}"
        if ev_names:
            summary += f" ({ev_names})"
        parts.append(summary)
    if ctrl.animations:
        an_names = ", ".join(an.resource_key.split(".")[-1] for an in ctrl.animations if an.resource_key)
        summary = f"Animations: {len(ctrl.animations)}"
        if an_names:
            summary += f" ({an_names})"
        parts.append(summary)
    return _esc(" | ".join(parts))


def _resolve_display_label(ctrl: HmiControl, kind: str) -> tuple[str, bool]:
    """Return (label_text, is_muted_fallback), suppressing raw UUID captions."""
    raw_text = (ctrl.text or "").strip()
    if raw_text and not is_uuid(raw_text):
        return (raw_text, False)
    if kind in ("Rectangle", "Container"):
        return ("", False)
    if kind == "Label":
        # Never show raw UUIDs or auto-generated fallback names for unlabeled labels
        if ctrl.name and not is_uuid(ctrl.name) and not raw_text:
            return (ctrl.name, True)
        if raw_text and is_uuid(raw_text):
            return (ctrl.name if ctrl.name and not is_uuid(ctrl.name) else "Label", True)
        return ("", False)
    if ctrl.variable_name and not is_uuid(ctrl.variable_name):
        return (ctrl.variable_name, True)
    if ctrl.expression and not is_uuid(ctrl.expression):
        return (ctrl.expression, True)
    if ctrl.name and not is_uuid(ctrl.name):
        return (ctrl.name, True)
    return (kind, True)


def render_hmi_screen_svg(screen: HmiScreen, *, max_controls: int = 1500) -> str:
    """Render an HmiScreen as a clean, valid-XML ISA-101 inline SVG wireframe."""
    w = max(160, round(screen.width))
    h = max(120, round(screen.height))
    bg = screen.background if screen.background else "#F7F8FA"
    prefix = _screen_id_prefix(screen)

    parts: list[str] = [
        (
            f'<svg class="hmi-svg" xmlns="http://www.w3.org/2000/svg" '
            f'viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" '
            f'aria-label="{_esc(screen.name or "HMI Screen")}">'
        ),
        (
            f'<defs><clipPath id="{prefix}-clip">'
            f'<rect x="0" y="0" width="{w}" height="{h}"/>'
            "</clipPath></defs>"
        ),
        # Screen canvas
        f'<rect x="0" y="0" width="{w}" height="{h}" fill="{_esc(bg)}" stroke="#38414D" stroke-width="2"/>',
        f'<g clip-path="url(#{prefix}-clip)">',
    ]

    for idx, ctrl in enumerate(screen.controls[: max(0, max_controls)]):
        kind = _widget_kind(ctrl)
        fb_fill, fb_stroke = _fallback_palette(kind)
        fill = ctrl.fill if ctrl.fill else fb_fill
        stroke = ctrl.stroke if ctrl.stroke else fb_stroke

        x = round(ctrl.left, 1)
        y = round(ctrl.top, 1)
        raw_w = round(ctrl.width, 1)
        raw_h = round(ctrl.height, 1)

        if kind in ("Rectangle", "Line"):
            cw = max(1.0, raw_w)
            ch = max(1.0, raw_h)
        else:
            cw = max(8.0, raw_w)
            ch = max(8.0, raw_h)

        cx = round(x + cw / 2.0, 1)
        cy = round(y + ch / 2.0, 1)
        angle = ctrl.rotation_angle or 0.0
        ortho = _is_orthogonal_rotation(angle)

        if ortho:
            bx = round(cx - ch / 2.0, 1)
            by = round(cy - cw / 2.0, 1)
            bw = ch
            bh = cw
        else:
            bx, by, bw, bh = x, y, cw, ch

        # Skip controls wholly outside the [0, w] x [0, h] viewport
        if bx + bw <= 0 or by + bh <= 0 or bx >= w or by >= h:
            continue

        tooltip = _build_tooltip(ctrl, kind)

        if kind == "Triangle":
            pts = f"{bx},{by} {round(bx + bw, 1)},{round(by + bh / 2, 1)} {bx},{round(by + bh, 1)}"
            parts.append(
                f'<polygon points="{pts}" fill="{_esc(fill)}" stroke="{_esc(stroke)}" stroke-width="1">'
                f"<title>{tooltip}</title></polygon>"
            )
            continue

        if kind == "Ellipse":
            parts.append(
                f'<ellipse cx="{cx}" cy="{cy}" '
                f'rx="{round(bw / 2, 1)}" ry="{round(bh / 2, 1)}" '
                f'fill="{_esc(fill)}" stroke="{_esc(stroke)}" stroke-width="1">'
                f"<title>{tooltip}</title></ellipse>"
            )
            continue

        if kind == "Line":
            line_stroke = stroke if stroke not in ("", "none") else "#525D6B"
            if bw >= bh:
                ly = round(by + bh / 2.0, 1)
                parts.append(
                    f'<line x1="{bx}" y1="{ly}" x2="{round(bx + bw, 1)}" y2="{ly}" '
                    f'stroke="{_esc(line_stroke)}" stroke-width="{1 if bh <= 2.0 else 1.5}">'
                    f"<title>{tooltip}</title></line>"
                )
            else:
                lx = round(bx + bw / 2.0, 1)
                parts.append(
                    f'<line x1="{lx}" y1="{by}" x2="{lx}" y2="{round(by + bh, 1)}" '
                    f'stroke="{_esc(line_stroke)}" stroke-width="{1 if bw <= 2.0 else 1.5}">'
                    f"<title>{tooltip}</title></line>"
                )
            continue

        # Hairline rectangles (<= 2px on either axis): preserve exact thin dimensions, borderless solid fill
        if kind == "Rectangle" and (bw <= 2.0 or bh <= 2.0):
            hair_fill = fill if fill not in ("", "none") else (stroke if stroke not in ("", "none") else "#98A2B3")
            parts.append(
                f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" '
                f'fill="{_esc(hair_fill)}" stroke="none">'
                f"<title>{tooltip}</title></rect>"
            )
            continue

        if kind == "Lamp" and bw <= 48 and bh <= 48 and abs(bw - bh) <= 8:
            parts.append(
                f'<ellipse cx="{cx}" cy="{cy}" '
                f'rx="{round(bw / 2, 1)}" ry="{round(bh / 2, 1)}" '
                f'fill="{_esc(fill)}" stroke="{_esc(stroke)}" stroke-width="1.5">'
                f"<title>{tooltip}</title></ellipse>"
            )
            continue

        rx = "0" if kind == "Rectangle" else ("2" if kind in ("DataEdit", "DataDisplay", "Label") else "3")
        if stroke == "none":
            stroke_attr = ' stroke="none"'
        else:
            stroke_w = "1.5" if kind in ("Button", "MomentaryButton", "AlarmViewer", "Lamp", "DataEdit") else "1"
            dash = ' stroke-dasharray="4 3"' if kind == "Container" else ""
            stroke_attr = f' stroke="{_esc(stroke)}" stroke-width="{stroke_w}"{dash}'

        parts.append(
            f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="{rx}" '
            f'fill="{_esc(fill)}"{stroke_attr}>'
            f"<title>{tooltip}</title></rect>"
        )

        # Resolve visible caption (never raw UUIDs)
        label_main, is_muted = _resolve_display_label(ctrl, kind)
        if not label_main:
            continue

        ink = _pick_ink(fill, bg)
        opacity_attr = ' fill-opacity="0.62"' if is_muted else ""

        if ortho:
            # Render centered rotated text using unrotated width as text span
            font_size = 9.5 if ch < 30 else 11.0
            clipped_main = _clip_label(label_main, cw, font_size)
            clip_id = f"{prefix}-ctrl-{idx}"
            parts.append(
                f'<clipPath id="{clip_id}"><rect x="{bx}" y="{by}" width="{bw}" height="{bh}"/></clipPath>'
            )
            parts.append(
                f'<text x="{cx}" y="{cy}" text-anchor="middle" dominant-baseline="central" '
                f'transform="rotate({angle:g} {cx} {cy})" clip-path="url(#{clip_id})" '
                f'font-family="Segoe UI, system-ui, sans-serif" font-size="{font_size:.1f}" '
                f'font-weight="600" fill="{ink}"{opacity_attr}>{_esc(clipped_main)}</text>'
            )
            continue

        # Clip text safely inside each control box with adaptive sizing & 2-line wrap
        if bw >= 28 and bh >= 16:
            font_size = 9.5 if bh < 30 else 11.0
            clip_id = f"{prefix}-ctrl-{idx}"
            text_x = round(bx + 6, 1)

            parts.append(
                f'<clipPath id="{clip_id}"><rect x="{bx}" y="{by}" width="{bw}" height="{bh}"/></clipPath>'
            )
            if bh >= 34:
                lines = _wrap_two_lines(label_main, bw, font_size)
                if len(lines) == 2:
                    line_h = font_size + 3.0
                    y0 = round(by + (bh - line_h) / 2 + font_size * 0.3, 1)
                    parts.append(
                        f'<text x="{text_x}" y="{y0}" clip-path="url(#{clip_id})" '
                        f'font-family="Segoe UI, system-ui, sans-serif" font-size="{font_size:.1f}" '
                        f'font-weight="600" fill="{ink}"{opacity_attr}>'
                        f'<tspan x="{text_x}" dy="0">{_esc(lines[0])}</tspan>'
                        f'<tspan x="{text_x}" dy="{line_h:.1f}">{_esc(lines[1])}</tspan>'
                        "</text>"
                    )
                else:
                    text_y = round(by + min(bh - 5, (bh + font_size * 0.72) / 2), 1)
                    parts.append(
                        f'<text x="{text_x}" y="{text_y}" clip-path="url(#{clip_id})" '
                        f'font-family="Segoe UI, system-ui, sans-serif" font-size="{font_size:.1f}" '
                        f'font-weight="600" fill="{ink}"{opacity_attr}>{_esc(lines[0])}</text>'
                    )
            else:
                clipped_main = _clip_label(label_main, bw, font_size)
                text_y = round(by + min(bh - 4, (bh + font_size * 0.72) / 2), 1)
                parts.append(
                    f'<text x="{text_x}" y="{text_y}" clip-path="url(#{clip_id})" '
                    f'font-family="Segoe UI, system-ui, sans-serif" font-size="{font_size:.1f}" '
                    f'font-weight="600" fill="{ink}"{opacity_attr}>{_esc(clipped_main)}</text>'
                )

            # Small widget kind tag on taller controls when both text and name exist
            if bh >= 52 and bw >= 100 and ctrl.text and not is_uuid(ctrl.text) and kind not in ("Rectangle", "Label"):
                tag_txt = _clip_label(kind, bw, 9.0)
                parts.append(
                    f'<text x="{round(bx + bw - 6, 1)}" y="{round(by + 11, 1)}" '
                    f'text-anchor="end" clip-path="url(#{clip_id})" '
                    f'font-family="Segoe UI, system-ui, sans-serif" font-size="9.0" '
                    f'fill="{ink}" fill-opacity="0.7">{_esc(tag_txt)}</text>'
                )

    parts.append("</g>")
    parts.append("</svg>")
    return "".join(parts)
