"""Self-contained ISA-101 inline SVG wireframe renderer for Omron NA-HMI screens."""

from __future__ import annotations

import html
import re

from .project import HmiControl, HmiScreen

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
        return "Indicator"
    if "numeric" in rk or "display" in rk or "edit" in rk or "input" in rk:
        return "DataDisplay"
    if "group" in rk or "panel" in rk or "container" in rk:
        return "Container"
    if "rect" in rk or "banner" in rk or "shape" in rk:
        return "Rectangle"
    return "Control"


def _fallback_palette(kind: str) -> tuple[str, str]:
    """Return (fill, stroke) ISA-101 fallback colors for a widget kind."""
    if kind == "Button":
        return ("#DBEAFE", "#2563EB")
    if kind == "AlarmViewer":
        return ("#FEE2E2", "#DC2626")
    if kind == "RecipeViewer":
        return ("#E0F2FE", "#0369A1")
    if kind == "Indicator":
        return ("#FEF3C7", "#D97706")
    if kind == "DataDisplay":
        return ("#FFFFFF", "#525D6B")
    if kind == "Container":
        return ("#F7F8FA", "#98A2B3")
    if kind == "Label":
        return ("#F7F8FA", "#CFD5DE")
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


def _pick_ink(fill: str) -> str:
    if len(fill) == 7 and fill.startswith("#"):
        try:
            r = int(fill[1:3], 16)
            g = int(fill[3:5], 16)
            b = int(fill[5:7], 16)
            if (0.299 * r + 0.587 * g + 0.114 * b) < 120:
                return "#FFFFFF"
        except ValueError:
            return "#1E242B"
    return "#1E242B"


def render_hmi_screen_svg(screen: HmiScreen) -> str:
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

    for idx, ctrl in enumerate(screen.controls):
        kind = _widget_kind(ctrl)
        fb_fill, fb_stroke = _fallback_palette(kind)
        fill = ctrl.fill or fb_fill
        stroke = ctrl.stroke or fb_stroke
        x = round(ctrl.left, 1)
        y = round(ctrl.top, 1)
        cw = max(8.0, round(ctrl.width, 1))
        ch = max(8.0, round(ctrl.height, 1))
        tooltip = f'{_esc(ctrl.name or kind)}{(" — " + _esc(ctrl.text)) if ctrl.text else ""}'

        if kind == "Triangle":
            pts = f"{x},{y} {round(x + cw, 1)},{round(y + ch / 2, 1)} {x},{round(y + ch, 1)}"
            parts.append(
                f'<polygon points="{pts}" fill="{_esc(fill)}" stroke="{_esc(stroke)}" stroke-width="1">'
                f"<title>{tooltip}</title></polygon>"
            )
            continue

        if kind == "Ellipse":
            parts.append(
                f'<ellipse cx="{round(x + cw / 2, 1)}" cy="{round(y + ch / 2, 1)}" '
                f'rx="{round(cw / 2, 1)}" ry="{round(ch / 2, 1)}" '
                f'fill="{_esc(fill)}" stroke="{_esc(stroke)}" stroke-width="1">'
                f"<title>{tooltip}</title></ellipse>"
            )
            continue

        if kind == "Line":
            parts.append(
                f'<line x1="{x}" y1="{round(y + ch / 2, 1)}" x2="{round(x + cw, 1)}" y2="{round(y + ch / 2, 1)}" '
                f'stroke="{_esc(stroke)}" stroke-width="1.5"><title>{tooltip}</title></line>'
            )
            continue

        stroke_w = "1.5" if kind in ("Button", "AlarmViewer", "Indicator") else "1"
        dash = ' stroke-dasharray="4 3"' if kind == "Container" else ""

        parts.append(
            f'<rect x="{x}" y="{y}" width="{cw}" height="{ch}" rx="3" '
            f'fill="{_esc(fill)}" stroke="{_esc(stroke)}" stroke-width="{stroke_w}"{dash}>'
            f"<title>{tooltip}</title></rect>"
        )

        # Suppress uncaptioned Rectangle / Container labels so grouping frames stay clean
        if kind in ("Rectangle", "Container") and not ctrl.text:
            continue

        # Clip text safely inside each control box with adaptive sizing & 2-line wrap
        if cw >= 28 and ch >= 16:
            font_size = 9.5 if ch < 30 else 11.0
            clip_id = f"{prefix}-ctrl-{idx}"
            label_main = ctrl.text or ctrl.name or kind
            ink = _pick_ink(fill)
            text_x = round(x + 6, 1)

            parts.append(
                f'<clipPath id="{clip_id}"><rect x="{x}" y="{y}" width="{cw}" height="{ch}"/></clipPath>'
            )
            if ch >= 34:
                lines = _wrap_two_lines(label_main, cw, font_size)
                if len(lines) == 2:
                    line_h = font_size + 3.0
                    y0 = round(y + (ch - line_h) / 2 + font_size * 0.3, 1)
                    parts.append(
                        f'<text x="{text_x}" y="{y0}" clip-path="url(#{clip_id})" '
                        f'font-family="Segoe UI, system-ui, sans-serif" font-size="{font_size:.1f}" '
                        f'font-weight="600" fill="{ink}">'
                        f'<tspan x="{text_x}" dy="0">{_esc(lines[0])}</tspan>'
                        f'<tspan x="{text_x}" dy="{line_h:.1f}">{_esc(lines[1])}</tspan>'
                        "</text>"
                    )
                else:
                    text_y = round(y + min(ch - 5, (ch + font_size * 0.72) / 2), 1)
                    parts.append(
                        f'<text x="{text_x}" y="{text_y}" clip-path="url(#{clip_id})" '
                        f'font-family="Segoe UI, system-ui, sans-serif" font-size="{font_size:.1f}" '
                        f'font-weight="600" fill="{ink}">{_esc(lines[0])}</text>'
                    )
            else:
                clipped_main = _clip_label(label_main, cw, font_size)
                text_y = round(y + min(ch - 4, (ch + font_size * 0.72) / 2), 1)
                parts.append(
                    f'<text x="{text_x}" y="{text_y}" clip-path="url(#{clip_id})" '
                    f'font-family="Segoe UI, system-ui, sans-serif" font-size="{font_size:.1f}" '
                    f'font-weight="600" fill="{ink}">{_esc(clipped_main)}</text>'
                )

            # Small widget kind tag on taller controls when both text and name exist
            if ch >= 52 and cw >= 100 and ctrl.text and kind != "Rectangle":
                tag_txt = _clip_label(kind, cw, 9.0)
                parts.append(
                    f'<text x="{round(x + cw - 6, 1)}" y="{round(y + 11, 1)}" '
                    f'text-anchor="end" clip-path="url(#{clip_id})" '
                    f'font-family="Segoe UI, system-ui, sans-serif" font-size="9.0" '
                    f'fill="{ink}" fill-opacity="0.7">{_esc(tag_txt)}</text>'
                )

    parts.append("</g>")
    parts.append("</svg>")
    return "".join(parts)
