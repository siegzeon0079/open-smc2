"""Self-contained ISA-101 inline SVG wireframe renderer for Omron NA-HMI screens."""

from __future__ import annotations

import html

from .project import HmiControl, HmiScreen


def _esc(value: str) -> str:
    return html.escape(value, quote=True)


def _widget_kind(ctrl: HmiControl) -> str:
    rk = (ctrl.resource_key or ctrl.name or "").lower()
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


def render_hmi_screen_svg(screen: HmiScreen) -> str:
    """Render an HmiScreen as a clean, valid-XML ISA-101 inline SVG wireframe."""
    w = max(160, round(screen.width))
    h = max(120, round(screen.height))
    title_h = 34
    total_h = h + title_h
    bg = screen.background if screen.background else "#F7F8FA"
    title_text = f"{screen.name or 'Screen'}  ({w} x {h} · {len(screen.controls)} controls)"

    parts: list[str] = [
        (
            f'<svg class="hmi-svg" xmlns="http://www.w3.org/2000/svg" '
            f'viewBox="0 0 {w} {total_h}" width="{w}" height="{total_h}" role="img" '
            f'aria-label="{_esc(screen.name or "HMI Screen")}">'
        ),
        (
            f'<defs><clipPath id="hmi-screen-clip-{screen.page_index}">'
            f'<rect x="0" y="{title_h}" width="{w}" height="{h}"/>'
            "</clipPath></defs>"
        ),
        # Title bar
        f'<rect x="0" y="0" width="{w}" height="{title_h}" fill="#252B33"/>',
        (
            f'<text x="12" y="22" font-family="Segoe UI, system-ui, sans-serif" '
            f'font-size="14" font-weight="600" fill="#E2E6EC">{_esc(title_text)}</text>'
        ),
        # Screen canvas
        f'<rect x="0" y="{title_h}" width="{w}" height="{h}" fill="{_esc(bg)}" stroke="#38414D" stroke-width="2"/>',
        f'<g clip-path="url(#hmi-screen-clip-{screen.page_index})">',
    ]

    for idx, ctrl in enumerate(screen.controls):
        kind = _widget_kind(ctrl)
        fb_fill, fb_stroke = _fallback_palette(kind)
        fill = ctrl.fill or fb_fill
        stroke = ctrl.stroke or fb_stroke
        x = round(ctrl.left, 1)
        y = round(ctrl.top + title_h, 1)
        cw = max(8.0, round(ctrl.width, 1))
        ch = max(8.0, round(ctrl.height, 1))
        stroke_w = "1.5" if kind in ("Button", "AlarmViewer", "Indicator") else "1"
        dash = ' stroke-dasharray="4 3"' if kind == "Container" else ""

        parts.append(
            f'<rect x="{x}" y="{y}" width="{cw}" height="{ch}" rx="3" '
            f'fill="{_esc(fill)}" stroke="{_esc(stroke)}" stroke-width="{stroke_w}"{dash}>'
            f'<title>{_esc(ctrl.name or kind)}{(" — " + _esc(ctrl.text)) if ctrl.text else ""}</title>'
            "</rect>"
        )

        # Clip text safely inside each control box
        if cw >= 28 and ch >= 16:
            font_size = 13.0 if ch >= 32 else 10.5
            clip_id = f"hmi-ctrl-{screen.page_index}-{idx}"
            label_main = ctrl.text or ctrl.name or kind
            clipped_main = _clip_label(label_main, cw, font_size)
            text_x = round(x + 6, 1)
            text_y = round(y + min(ch - 5, (ch + font_size * 0.72) / 2), 1)
            # Pick dark or light ink roughly based on fill brightness
            ink = "#1E242B"
            if len(fill) == 7 and fill.startswith("#"):
                try:
                    r = int(fill[1:3], 16)
                    g = int(fill[3:5], 16)
                    b = int(fill[5:7], 16)
                    if (0.299 * r + 0.587 * g + 0.114 * b) < 120:
                        ink = "#FFFFFF"
                except ValueError:
                    ink = "#1E242B"

            parts.append(
                f'<clipPath id="{clip_id}"><rect x="{x}" y="{y}" width="{cw}" height="{ch}"/></clipPath>'
            )
            parts.append(
                f'<text x="{text_x}" y="{text_y}" clip-path="url(#{clip_id})" '
                f'font-family="Segoe UI, system-ui, sans-serif" font-size="{font_size:.1f}" '
                f'font-weight="600" fill="{ink}">{_esc(clipped_main)}</text>'
            )

            # Small widget kind tag on taller controls when both text and name exist
            if ch >= 46 and cw >= 90 and ctrl.text and kind != "Rectangle":
                tag_txt = _clip_label(kind, cw, 9.5)
                parts.append(
                    f'<text x="{round(x + cw - 6, 1)}" y="{round(y + 12, 1)}" '
                    f'text-anchor="end" clip-path="url(#{clip_id})" '
                    f'font-family="Segoe UI, system-ui, sans-serif" font-size="9.5" '
                    f'fill="{ink}" fill-opacity="0.7">{_esc(tag_txt)}</text>'
                )

    parts.append("</g>")
    parts.append("</svg>")
    return "".join(parts)
