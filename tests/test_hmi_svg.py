from __future__ import annotations

import io
import json
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from open_smc2 import HmiControl, HmiScreen, load_smc2, render_hmi_screen_svg


def _build_hmi_smc2_bytes() -> bytes:
    """Build a synthetic .smc2 ZIP with hmi_json ChildControls, colors, nested group, and localization XML."""
    start_guid = "11111111-2222-3333-4444-555555555555"
    title_guid = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"

    loc_xml = f"""<?xml version="1.0" encoding="utf-8"?>
<LocalisationResourcesModel>
  <Resources>
    <Resource Id="{start_guid}">
      <Value>Start Conveyor</Value>
    </Resource>
    <Resource Id="{title_guid}">
      <Text>Line 1 Status</Text>
    </Resource>
  </Resources>
</LocalisationResourcesModel>
"""

    hmi_json = json.dumps(
        {
            "Name": "OperatorPage",
            "PageIndex": 1,
            "Width": 1024,
            "Height": 768,
            "Background": {"c": -526345},  # 0xF7F7F7
            "ChildControls": [
                {
                    "Name": "HeaderGroup",
                    "ResourceKey": "Group",
                    "Left": 20,
                    "Top": 30,
                    "Width": 900,
                    "Height": 120,
                    "ChildControls": [
                        {
                            "Name": "TitleLabel",
                            "ResourceKey": "Label",
                            "Left": 16,
                            "Top": 24,
                            "Width": 320,
                            "Height": 48,
                            "Text": title_guid,
                            "Fill": {"c": 0x1E242B},
                            "Stroke": {"c": 0x38414D},
                        }
                    ],
                },
                {
                    "Name": "BtnStart",
                    "ResourceKey": "Button",
                    "Left": 60,
                    "Top": 200,
                    "Width": 180,
                    "Height": 64,
                    "Text": start_guid,
                    "Fill": {"c": 0xDBEAFE},
                    "Stroke": {"c": 0x2563EB},
                },
                {
                    "Name": "LiteralBanner",
                    "ResourceKey": "Label",
                    "Left": 280,
                    "Top": 200,
                    "Width": 240,
                    "Height": 64,
                    "Text": "Ready & Safe",
                },
            ],
        }
    )

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("Solution.manifest", "<Solution solutionName=\"HmiWireframeDemo\" />")
        zf.writestr("hmi_page.xml", hmi_json)
        zf.writestr("localisation.xml", loc_xml)
    return buf.getvalue()


def test_load_smc2_extracts_hmi_screen_offsets_colors_and_localization() -> None:
    proj = load_smc2(_build_hmi_smc2_bytes())
    assert proj.hmi.present is True
    assert len(proj.hmi.screens) == 1

    screen = proj.hmi.screens[0]
    assert screen.name == "OperatorPage"
    assert screen.page_index == 1
    assert screen.width == 1024
    assert screen.height == 768
    assert isinstance(screen.width, int)
    assert isinstance(screen.height, int)
    assert len(screen.controls) == 4

    by_name = {c.name: c for c in screen.controls}
    title = by_name["TitleLabel"]
    # Nested offset: group (20, 30) + child (16, 24)
    assert title.left == 36.0
    assert title.top == 54.0
    assert title.text == "Line 1 Status"
    assert title.fill == "#1E242B"
    assert title.stroke == "#38414D"

    btn = by_name["BtnStart"]
    assert btn.text == "Start Conveyor"
    assert btn.fill == "#DBEAFE"
    assert btn.stroke == "#2563EB"

    lit = by_name["LiteralBanner"]
    assert lit.text == "Ready & Safe"


def test_render_hmi_screen_svg_is_valid_xml_with_resolved_captions() -> None:
    screen = HmiScreen(
        name="TestScreen",
        page_index=2,
        width=800,
        height=480,
        background="#F7F8FA",
        controls=[
            HmiControl(
                name="BtnOk",
                resource_key="Button",
                left=40,
                top=60,
                width=180,
                height=52,
                text="Confirm <Run> & Go",
            ),
            HmiControl(
                name="AlarmBox",
                resource_key="AlarmViewer",
                left=40,
                top=140,
                width=700,
                height=160,
                text="Active Alarms: 0",
            ),
        ],
    )
    svg = render_hmi_screen_svg(screen)
    assert '<svg class="hmi-svg"' in svg
    assert 'viewBox="0 0 800 480"' in svg
    assert "Confirm &lt;Run&gt; &amp; Go" in svg
    assert "Active Alarms: 0" in svg
    # Must be well-formed XML
    root = ET.fromstring(svg)
    assert root.tag.endswith("svg")

    no_idx = HmiScreen(
        name="PopupScreen",
        page_index=None,
        width=640,
        height=360,
        controls=[
            HmiControl(
                name="BtnClose",
                resource_key="Button",
                left=20,
                top=20,
                width=120,
                height=36,
                text="Close",
            )
        ],
    )
    no_idx_svg = render_hmi_screen_svg(no_idx)
    assert 'viewBox="0 0 640 360"' in no_idx_svg
    assert ET.fromstring(no_idx_svg).tag.endswith("svg")


def test_built_mixed_demos_contain_hmi_svg_wireframe(tmp_path: Path) -> None:
    script = Path(__file__).resolve().parent.parent / "scripts" / "build_pages.py"
    out_dir = tmp_path / "_site"
    subprocess.run(
        [sys.executable, str(script), "--out", str(out_dir)],
        capture_output=True,
        text=True,
        check=True,
    )
    en_html = (out_dir / "demos" / "mixed_3d.html").read_text(encoding="utf-8")
    es_html = (out_dir / "demos" / "mixed_3d_es.html").read_text(encoding="utf-8")

    assert '<svg class="hmi-svg"' in en_html
    assert "Start Cycle" in en_html
    assert '<svg class="hmi-svg"' in es_html
    assert "Bocetos de pantalla" in es_html


def test_hmi_svg_shapes_suppression_and_two_line_wrap() -> None:
    screen = HmiScreen(
        name="PolishScreen",
        page_index=3,
        width=640,
        height=360,
        controls=[
            HmiControl(name="ArrowRight", resource_key="Triangle", left=10, top=10, width=40, height=30),
            HmiControl(name="StatusDot", resource_key="Ellipse", left=60, top=10, width=28, height=28),
            HmiControl(name="Divider", resource_key="Line", left=10, top=50, width=200, height=8),
            HmiControl(name="Rectangle0", resource_key="Rectangle", left=10, top=70, width=300, height=120),
            HmiControl(
                name="BtnImport",
                resource_key="Button",
                left=20,
                top=80,
                width=120,
                height=56,
                text="Show connected devices",
            ),
        ],
    )
    svg = render_hmi_screen_svg(screen)
    root = ET.fromstring(svg)
    assert root.tag.endswith("svg")
    assert "<polygon" in svg
    assert "<ellipse" in svg
    assert "<line" in svg
    assert "<tspan" in svg
    text_vals = ["".join(el.itertext()) for el in root.findall(".//{http://www.w3.org/2000/svg}text")]
    assert not any("Rectangle0" in val for val in text_vals)
    assert not any("ArrowRight" in val for val in text_vals)
    assert not any(val.startswith("Tria") for val in text_vals)
