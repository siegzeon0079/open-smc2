from __future__ import annotations

import io
import json
import zipfile

from open_smc2 import HmiAction, HmiAnimation, HmiEvent, load_smc2
from open_smc2.project import _color_to_hex


def _make_zip_bytes(entries: dict[str, bytes | str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, content in entries.items():
            data = content.encode("utf-8") if isinstance(content, str) else content
            zf.writestr(name, data)
    return buf.getvalue()


def test_color_to_hex_legacy_and_wpf_argb() -> None:
    assert _color_to_hex({"c": 0x112233}) == "#112233"
    assert _color_to_hex({"c": -1}) == "#FFFFFF"
    assert _color_to_hex({"A": 255, "R": 16, "G": 128, "B": 240, "ColorContext": None}) == "#1080F0"
    assert _color_to_hex({"A": 255, "R": 300, "G": -5, "B": 12}) == "#FF000C"
    assert _color_to_hex("#abc") == "#ABC"
    assert _color_to_hex(None) == ""


def test_nahmi_bindings_events_animations_iag_and_vb_sources() -> None:
    root = "40000000-0000-0000-0000-000000000001"
    hmi_dev = "40000000-0000-0000-0000-000000000010"
    page_id = "40000000-0000-0000-0000-000000000020"
    vb_id = "40000000-0000-0000-0000-000000000021"

    manifest = f"""<?xml version="1.0" encoding="utf-8"?>
<Manifest manifestSchemaVersion="1" modelSchemaVersion="1">
  <Solution solutionName="SyntheticHmiDemo" id="{root}" solutionSchemaVersion="2">
    <ApplicationFeatures>
      <ApplicationFeature name="V102Project" />
      <ApplicationFeature name="NA5-12W101Version:1.17" />
    </ApplicationFeatures>
  </Solution>
</Manifest>
"""

    oem = f"""<?xml version="1.0" encoding="utf-8"?>
<sysmac schemaVersion="1">
  <Entity type="Solution" subtype="" id="{root}" name="SyntheticHmiDemo">
    <ChildEntities>
      <Entity type="Device" subtype="NA" id="{hmi_dev}" name="HMI_0" />
      <Entity type="HmiPage" subtype="GraphicalPage" id="{page_id}" name="MainPage" />
      <Entity type="HmiPage" subtype="VisualBasicPage" id="{vb_id}" name="MainPage" />
    </ChildEntities>
  </Entity>
</sysmac>
"""

    page_json = json.dumps(
        {
            "PageElementIdentifier": page_id,
            "ResourceKey": "Omron.HmiPages.Page",
            "Name": "MainPage",
            "PageIndex": 0,
            "PageType": "Popup",
            "BackgroundPage": "HeaderBg",
            "Width": 1280,
            "Height": 800,
            "Background": {"A": 255, "R": 240, "G": 242, "B": 245, "ColorContext": None},
            "Events": [
                {
                    "Name": "PageDisplayed0",
                    "ResourceKey": "Omron.StandardEvents.PageDisplayed",
                    "Expression": "",
                    "Actions": [
                        {
                            "Name": "CallSubroutine0",
                            "ResourceKey": "Omron.StandardActions.CallSubroutine",
                            "SubroutineName": "InitScreen",
                        }
                    ],
                }
            ],
            "ChildControls": [
                {
                    "Name": "StartBtn",
                    "ResourceKey": "Omron.ButtonControls.MomentaryButton",
                    "Left": 20,
                    "Top": 40,
                    "Width": 140,
                    "Height": 48,
                    "Text": "Start",
                    "TextOn": "Running",
                    "VisibilityLevel": "Operator",
                    "AccessLevel": "Engineer",
                    "Expression": "MotorCmd",
                    "Variable": {"Id": "var-1", "Name": "StartTag"},
                    "Fill": {"c": 0x1D4ED8},
                    "Stroke": {"A": 255, "R": 15, "G": 23, "B": 42},
                    "Events": [
                        {
                            "Name": "Click0",
                            "ResourceKey": "Omron.StandardEvents.Click",
                            "Expression": "CanStart",
                            "Actions": [
                                {
                                    "Name": "ShowPage0",
                                    "ResourceKey": "Omron.StandardActions.ShowPage",
                                    "PageName": "DiagPage",
                                },
                                {
                                    "Name": "ResetVariable0",
                                    "ResourceKey": "Omron.StandardActions.ResetVariable",
                                    "VariableName": {"Id": "var-2", "Name": "FaultLatch"},
                                },
                            ],
                        }
                    ],
                    "Animations": [
                        {
                            "ResourceKey": "Omron.Animations.ColorAnimation",
                            "Expression": "MotorRunning",
                            "HorizontalExpression": "PosX",
                            "VerticalExpression": "PosY",
                            "DirectionOfFill": "BottomToTop",
                            "OnColor": {"A": 255, "R": 34, "G": 197, "B": 94},
                        }
                    ],
                },
                {
                    "Name": "IagPanel",
                    "ResourceKey": "Omron.StandardControls.Container",
                    "Left": 100,
                    "Top": 200,
                    "Width": 300,
                    "Height": 120,
                    "IagControls": [
                        {
                            "Name": "InnerLamp",
                            "ResourceKey": "Omron.LampControls.BitLamp",
                            "Left": 10,
                            "Top": 15,
                            "Width": 40,
                            "Height": 40,
                            "Expression": "LampState",
                            "Fill": {"A": 255, "R": 22, "G": 163, "B": 74},
                            "Events": [
                                {
                                    "Name": "Release0",
                                    "ResourceKey": "Omron.StandardEvents.Release",
                                    "Actions": [
                                        {
                                            "Name": "CallSubroutine1",
                                            "ResourceKey": "Omron.StandardActions.CallSubroutine",
                                            "SubroutineName": "HandleRelease",
                                        }
                                    ],
                                }
                            ],
                        }
                    ],
                },
            ],
        }
    )

    vb_xml = """<?xml version="1.0" encoding="utf-8"?>
<CodeEditorModel>
  <CodingLanguageName>VBNET</CodingLanguageName>
  <HiddenHeader>Partial Class MainPage</HiddenHeader>
  <Text>Sub InitScreen()
    Dim ok As Boolean = True
End Sub</Text>
  <HiddenFooter>End Class</HiddenFooter>
</CodeEditorModel>
"""

    raw = _make_zip_bytes(
        {
            f"{root}/{root}.manifest": manifest,
            f"{root}/{root}.oem": oem,
            f"{root}/{page_id}.xml": page_json,
            f"{root}/{vb_id}.xml": vb_xml,
        }
    )

    proj = load_smc2(raw)
    assert proj.warnings == []
    assert proj.hmi.present is True
    assert len(proj.hmi.screens) == 1

    screen = proj.hmi.screens[0]
    assert screen.name == "MainPage"
    assert screen.page_type == "Popup"
    assert screen.background_page == "HeaderBg"
    assert screen.background == "#F0F2F5"
    assert len(screen.events) == 1
    assert screen.events[0].resource_key == "Omron.StandardEvents.PageDisplayed"
    assert screen.events[0].actions[0].subroutine_name == "InitScreen"

    by_name = {c.name: c for c in screen.controls}
    assert set(by_name) == {"StartBtn", "IagPanel", "InnerLamp"}

    btn = by_name["StartBtn"]
    assert btn.fill == "#1D4ED8"
    assert btn.stroke == "#0F172A"
    assert btn.expression == "MotorCmd"
    assert btn.variable_name == "StartTag"
    assert btn.text_on == "Running"
    assert btn.visibility_level == "Operator"
    assert btn.access_level == "Engineer"

    assert len(btn.events) == 1
    ev = btn.events[0]
    assert isinstance(ev, HmiEvent)
    assert ev.resource_key == "Omron.StandardEvents.Click"
    assert ev.expression == "CanStart"
    assert len(ev.actions) == 2
    assert isinstance(ev.actions[0], HmiAction)
    assert ev.actions[0].resource_key == "Omron.StandardActions.ShowPage"
    assert ev.actions[0].page_name == "DiagPage"
    assert ev.actions[1].resource_key == "Omron.StandardActions.ResetVariable"
    assert ev.actions[1].variable_name == "FaultLatch"

    assert len(btn.animations) == 1
    anim = btn.animations[0]
    assert isinstance(anim, HmiAnimation)
    assert anim.expression == "MotorRunning"
    assert anim.horizontal_expression == "PosX"
    assert anim.vertical_expression == "PosY"
    assert anim.direction == "BottomToTop"
    assert anim.on_color == "#22C55E"

    inner = by_name["InnerLamp"]
    assert inner.left == 110.0
    assert inner.top == 215.0
    assert inner.expression == "LampState"
    assert inner.fill == "#16A34A"
    assert inner.events[0].actions[0].subroutine_name == "HandleRelease"

    assert "MainPage" in proj.hmi.vb_sources
    assert "Sub InitScreen()" in proj.hmi.vb_sources["MainPage"]

    roundtrip = json.loads(json.dumps(proj.to_dict()))
    assert roundtrip["hmi"]["vb_sources"]["MainPage"] == proj.hmi.vb_sources["MainPage"]
    assert roundtrip["hmi"]["screens"][0]["page_type"] == "Popup"
