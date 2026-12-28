from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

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


def test_os65_rotation_explicit_size_filtering_and_loc(tmp_path: Path) -> None:
    from open_smc2.project import UUID_RE, is_uuid

    attr_guid = "11111111-2222-3333-4444-555555555555"
    child_guid = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
    assert is_uuid(attr_guid) is True
    assert is_uuid("not-a-guid") is False
    assert UUID_RE.match(attr_guid.upper())

    oem_xml = """<?xml version="1.0" encoding="utf-8"?>
<sysmac schemaVersion="1">
  <Entity type="Solution" subtype="" id="00000000-0000-0000-0000-000000000001" name="Os65Synth">
    <ChildEntities>
      <Entity type="HmiPage" subtype="GraphicalPage" id="10000000-0000-0000-0000-000000000001" name="PopupPage" />
      <Entity type="HmiPage" subtype="GraphicalPage" id="20000000-0000-0000-0000-000000000002" name="Global Events" />
      <Entity type="AlarmGroup" subtype="SubAlarmGroup" id="30000000-0000-0000-0000-000000000003" name="Group0" />
    </ChildEntities>
  </Entity>
</sysmac>
"""
    loc_xml = f"""<?xml version="1.0" encoding="utf-8"?>
<LocalisationResourcesModel>
  <Items>
    <Item Key="{attr_guid.upper()}" Value="Attr Label" />
    <Entry>
      <Key>{child_guid}</Key>
      <Value>Child Label</Value>
    </Entry>
  </Items>
</LocalisationResourcesModel>
"""
    popup_page = {
        "Name": "PopupPage",
        "PageIndex": 0,
        "Width": None,
        "Height": None,
        "ChildControls": [
            {
                "Name": "AutoLabel",
                "ResourceKey": "Omron.StandardControls.Label",
                "Left": None,
                "Top": None,
                "Width": None,
                "Height": None,
                "Text": attr_guid,
            },
            {
                "Name": "GraphContainer",
                "ResourceKey": "Omron.StandardControls.Container",
                "Left": 130,
                "Top": 30,
                "Width": 400,
                "Height": 300,
                "IagControls": [
                    {
                        "Name": "YAxisLabel",
                        "ResourceKey": "Omron.StandardControls.DataDisplay",
                        "Left": -285,
                        "Top": 305,
                        "Width": 600,
                        "Height": 30,
                        "RotationAngle": -90,
                        "Text": child_guid.upper(),
                    }
                ],
            },
        ],
    }
    empty_global_events = {
        "Name": "Global Events",
        "PageIndex": 1,
        "Width": None,
        "Height": None,
        "ChildControls": [],
    }
    alarm_group = {
        "Name": "Group0",
        "PageElementIdentifier": "ag-0",
        "Alarms": [],
    }

    archive = tmp_path / "os65_synth.smc2"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("proj/root.oem", oem_xml)
        zf.writestr("proj/loc.xml", loc_xml)
        zf.writestr("proj/10000000-0000-0000-0000-000000000001.xml", json.dumps(popup_page))
        zf.writestr("proj/20000000-0000-0000-0000-000000000002.xml", json.dumps(empty_global_events))
        zf.writestr("proj/30000000-0000-0000-0000-000000000003.xml", json.dumps(alarm_group))

    proj = load_smc2(archive)
    assert [s.name for s in proj.hmi.screens] == ["PopupPage"]

    screen = proj.hmi.screens[0]
    assert 400 <= screen.width < 1280
    assert 300 <= screen.height < 800

    by_name = {c.name: c for c in screen.controls}
    auto_lbl = by_name["AutoLabel"]
    assert auto_lbl.left == 0.0
    assert auto_lbl.top == 0.0
    assert auto_lbl.has_explicit_width is False
    assert auto_lbl.has_explicit_height is False
    assert auto_lbl.text == "Attr Label"

    y_lbl = by_name["YAxisLabel"]
    assert y_lbl.rotation_angle == -90.0
    assert y_lbl.has_explicit_width is True
    assert y_lbl.has_explicit_height is True
    assert y_lbl.text == "Child Label"
    assert y_lbl.to_dict()["rotation_angle"] == -90.0


def test_os72_nahmi_alarms_recipes_datasets_and_dossier(tmp_path: Path) -> None:
    from open_smc2.html_dossier import render_html_dossier

    oem_xml = """<?xml version="1.0" encoding="utf-8"?>
<sysmac schemaVersion="1">
  <Entity type="Solution" subtype="" id="00000000-0000-0000-0000-000000000001" name="Os72Synth">
    <ChildEntities>
      <Entity type="HmiPage" subtype="GraphicalPage" id="10000000-0000-0000-0000-000000000010" name="Overview" />
      <Entity type="AlarmGroup" subtype="SubAlarmGroup" id="20000000-0000-0000-0000-000000000020" name="LineAlarms" />
      <Entity type="HmiRecipeTemplate" subtype="" id="30000000-0000-0000-0000-000000000030" name="BottleRecipe" />
      <Entity type="HmiRecipeInstances" subtype="" id="40000000-0000-0000-0000-000000000040" name="BottlePresets" />
      <Entity type="HmiDataSet" subtype="" id="50000000-0000-0000-0000-000000000050" name="TempLog" />
    </ChildEntities>
  </Entity>
</sysmac>
"""
    overview_json = json.dumps(
        {
            "Name": "Overview",
            "PageIndex": 0,
            "Width": 800,
            "Height": 480,
            "ChildControls": [
                {
                    "Name": "StatusLbl",
                    "ResourceKey": "Omron.StandardControls.Label",
                    "Left": 10,
                    "Top": 10,
                    "Width": 120,
                    "Height": 24,
                    "Text": "OK",
                }
            ],
        }
    )
    alarm_json = json.dumps(
        {
            "Name": "LineAlarms",
            "PageElementIdentifier": "ag-1",
            "Alarms": [
                {
                    "Name": "ALM_01",
                    "EventCode": "101",
                    "Expression": "FaultBit",
                    "Message": "Motor Overload",
                }
            ],
        }
    )
    recipe_tpl_xml = """<?xml version="1.0" encoding="utf-8"?>
<RecipeTemplateModel>
  <ingredients>
    <IngredientTemplateModel>
      <Name>FillTime</Name>
      <DataTypeName>REAL</DataTypeName>
      <DefaultValue>1.5</DefaultValue>
      <Variable>gFillTime</Variable>
    </IngredientTemplateModel>
  </ingredients>
</RecipeTemplateModel>
"""
    recipe_inst_xml = """<?xml version="1.0" encoding="utf-8"?>
<RecipeInstancesModel>
  <recipeInstances>
    <RecipeInstanceModel>
      <Name>Size500ml</Name>
      <SequenceNumber>1</SequenceNumber>
    </RecipeInstanceModel>
  </recipeInstances>
</RecipeInstancesModel>
"""
    dataset_xml = """<?xml version="1.0" encoding="utf-8"?>
<DataSetModel>
  <StorageType>SDCard</StorageType>
  <TimingType>Cyclic</TimingType>
  <UpdateRate>1000</UpdateRate>
  <MaxNumberOfRecords>10000</MaxNumberOfRecords>
  <dataLoggingItems>
    <DataLoggingItemModel>
      <VariableName>Zone1Temp</VariableName>
    </DataLoggingItemModel>
  </dataLoggingItems>
</DataSetModel>
"""

    archive = tmp_path / "os72_full.smc2"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("proj/root.oem", oem_xml)
        zf.writestr("proj/10000000-0000-0000-0000-000000000010.xml", overview_json)
        zf.writestr("proj/20000000-0000-0000-0000-000000000020.xml", alarm_json)
        zf.writestr("proj/30000000-0000-0000-0000-000000000030.xml", recipe_tpl_xml)
        zf.writestr("proj/40000000-0000-0000-0000-000000000040.xml", recipe_inst_xml)
        zf.writestr("proj/50000000-0000-0000-0000-000000000050.xml", dataset_xml)

    proj = load_smc2(archive)
    assert len(proj.hmi.alarm_groups) == 1
    assert proj.hmi.alarm_groups[0]["name"] == "LineAlarms"
    assert proj.hmi.alarm_groups[0]["count"] == 1
    assert proj.hmi.alarm_groups[0]["items"][0]["message"] == "Motor Overload"

    assert len(proj.hmi.recipes) == 2
    rec_by_type = {r["entity_type"]: r for r in proj.hmi.recipes}
    assert rec_by_type["HmiRecipeTemplate"]["name"] == "BottleRecipe"
    assert rec_by_type["HmiRecipeTemplate"]["count"] == 1
    assert rec_by_type["HmiRecipeInstances"]["name"] == "BottlePresets"
    assert rec_by_type["HmiRecipeInstances"]["items"][0]["name"] == "Size500ml"

    assert len(proj.hmi.data_sets) == 1
    ds = proj.hmi.data_sets[0]
    assert ds["name"] == "TempLog"
    assert ds["storage_type"] == "SDCard"
    assert ds["variables"] == ["Zone1Temp"]

    # Roundtrip backwards-compatibility check
    d = proj.to_dict()
    assert len(d["hmi"]["alarm_groups"]) == 1
    assert len(d["hmi"]["recipes"]) == 2
    assert len(d["hmi"]["data_sets"]) == 1

    # HTML dossier (EN & ES) renders new collapsible cards when populated
    html_en = render_html_dossier(proj, lang="en")
    assert 'id="hmi-alarms-summary"' in html_en
    assert 'id="hmi-recipes-summary"' in html_en
    assert 'id="hmi-datasets-summary"' in html_en
    assert "Motor Overload" in html_en
    assert "BottleRecipe" in html_en
    assert "Zone1Temp" in html_en

    html_es = render_html_dossier(proj, lang="es")
    assert "Alarmas (1)" in html_es
    assert "Recetas (2)" in html_es
    assert "Registro de Datos (1)" in html_es

    # Screen-only HMI archive omits the new cards cleanly
    empty_archive = tmp_path / "os72_screen_only.smc2"
    with zipfile.ZipFile(empty_archive, "w") as zf:
        zf.writestr(
            "proj/root.oem",
            """<?xml version="1.0" encoding="utf-8"?>
<sysmac schemaVersion="1">
  <Entity type="Solution" subtype="" id="00000000-0000-0000-0000-000000000001" name="ScreenOnly">
    <ChildEntities>
      <Entity type="HmiPage" subtype="GraphicalPage" id="10000000-0000-0000-0000-000000000010" name="Overview" />
    </ChildEntities>
  </Entity>
</sysmac>
""",
        )
        zf.writestr("proj/10000000-0000-0000-0000-000000000010.xml", overview_json)

    proj_empty = load_smc2(empty_archive)
    assert proj_empty.hmi.alarm_groups == []
    assert proj_empty.hmi.recipes == []
    assert proj_empty.hmi.data_sets == []
    html_empty = render_html_dossier(proj_empty, lang="en")
    assert 'id="hmi-alarms-summary"' not in html_empty
    assert 'id="hmi-recipes-summary"' not in html_empty
    assert 'id="hmi-datasets-summary"' not in html_empty


def test_os74_hmi_svg_hairlines_labels_rotation_uuid_and_dossier() -> None:
    import xml.etree.ElementTree as ET

    from open_smc2 import (
        HmiControl,
        HmiInventory,
        HmiScreen,
        Smc2Project,
        render_hmi_screen_svg,
    )
    from open_smc2.html_dossier import render_html_dossier

    raw_uuid = "99999999-8888-7777-6666-555555555555"
    screen = HmiScreen(
        name="SvgPreviewPage",
        page_index=0,
        width=800,
        height=600,
        background="#F0F2F5",
        controls=[
            # Transparent label with no border when fill/stroke omitted
            HmiControl(
                name="HeaderLbl",
                resource_key="Omron.StandardControls.Label",
                left=20,
                top=16,
                width=220,
                height=32,
                text="Line <A> & \"B\"",
            ),
            # Unresolved UUID label: suppressed from visible <text>, retained in <title>
            HmiControl(
                name="UuidLbl",
                resource_key="Omron.StandardControls.Label",
                left=20,
                top=60,
                width=240,
                height=28,
                text=raw_uuid,
                variable_name="StatusTag",
            ),
            # 1px hairline horizontal rectangle: preserved height=1.0, borderless solid fill
            HmiControl(
                name="GridLineH",
                resource_key="Omron.ShapeControls.Rectangle",
                left=20,
                top=100,
                width=300,
                height=1,
                fill="#CBD5E1",
            ),
            # Orthogonal rotation (-90): center-preserving swapped bounds + rotated <text>
            HmiControl(
                name="YAxisTitle",
                resource_key="Omron.StandardControls.DataDisplay",
                left=100,
                top=280,
                width=200,
                height=30,
                rotation_angle=-90,
                text="Pressure (bar)",
                expression="TankPressure",
            ),
            # Wholly outside viewport: skipped
            HmiControl(
                name="OffscreenBtn",
                resource_key="Omron.ButtonControls.MomentaryButton",
                left=900,
                top=700,
                width=120,
                height=40,
                text="Hidden",
            ),
            # Distinct MomentaryButton with events/animations in tooltip
            HmiControl(
                name="StartBtn",
                resource_key="Omron.ButtonControls.MomentaryButton",
                left=360,
                top=200,
                width=140,
                height=44,
                text="Start",
                variable_name="StartCmd",
                events=[HmiEvent(name="Click0", resource_key="Omron.StandardEvents.Click")],
                animations=[HmiAnimation(resource_key="Omron.Animations.ColorAnimation")],
            ),
        ],
    )

    svg = render_hmi_screen_svg(screen)
    root = ET.fromstring(svg)
    ns = {"svg": "http://www.w3.org/2000/svg"}

    assert 'viewBox="0 0 800 600"' in svg
    assert "clipPath" in svg

    # 1. Transparent label (fill="none" stroke="none") + HTML escaping
    header_rect = next(
        el for el in root.findall(".//svg:rect", ns) if el.find("svg:title", ns) is not None and "HeaderLbl" in (el.find("svg:title", ns).text or "")
    )
    assert header_rect.attrib["fill"] == "none"
    assert header_rect.attrib["stroke"] == "none"
    assert 'Line &lt;A&gt; &amp; &quot;B&quot;' in svg

    # 2. Unresolved UUID suppressed in <text>, preserved in <title>
    all_text_nodes = ["".join(t.itertext()) for t in root.findall(".//svg:text", ns)]
    all_titles = [t.text or "" for t in root.findall(".//svg:title", ns)]
    assert not any(raw_uuid in txt for txt in all_text_nodes)
    assert any(raw_uuid in title for title in all_titles)

    # 3. 1px hairline rectangle preserved (height="1.0", stroke="none")
    hair_rect = next(
        el for el in root.findall(".//svg:rect", ns) if el.find("svg:title", ns) is not None and "GridLineH" in (el.find("svg:title", ns).text or "")
    )
    assert hair_rect.attrib["height"] == "1.0"
    assert hair_rect.attrib["stroke"] == "none"
    assert hair_rect.attrib["fill"] == "#CBD5E1"

    # 4. Orthogonal -90 rotation: center (200, 295) -> swapped box (185, 195, 30, 200)
    y_rect = next(
        el for el in root.findall(".//svg:rect", ns) if el.find("svg:title", ns) is not None and "YAxisTitle" in (el.find("svg:title", ns).text or "")
    )
    assert float(y_rect.attrib["x"]) == 185.0
    assert float(y_rect.attrib["y"]) == 195.0
    assert float(y_rect.attrib["width"]) == 30.0
    assert float(y_rect.attrib["height"]) == 200.0
    y_text = next(t for t in root.findall(".//svg:text", ns) if "Pressure" in "".join(t.itertext()))
    assert 'rotate(-90 200.0 295.0)' in y_text.attrib.get("transform", "")

    # 5. Offscreen control skipped
    assert "OffscreenBtn" not in svg
    assert "Hidden" not in svg

    # 6. Rich tooltip metadata on StartBtn
    btn_title = next(title for title in all_titles if "StartBtn" in title)
    assert "StartCmd" in btn_title
    assert "Click" in btn_title
    assert "ColorAnimation" in btn_title

    # 7. Inline SVG present in render_html_dossier() (EN & ES) when controls non-empty
    proj = Smc2Project(
        solution_name="Os74Synth",
        hmi=HmiInventory(present=True, screens=[screen]),
    )
    html_en = render_html_dossier(proj, lang="en")
    html_es = render_html_dossier(proj, lang="es")
    assert '<div class="hmi-svg-wrap">' in html_en
    assert '<div class="hmi-svg-wrap">' in html_es
    assert html_en.index('<div class="hmi-svg-wrap">') < html_en.index("Controls &amp; Captions")
    assert html_es.index('<div class="hmi-svg-wrap">') < html_es.index("Controles y leyendas")

    # 8. Empty controls screen omits .hmi-svg-wrap
    empty_proj = Smc2Project(
        solution_name="Os74Empty",
        hmi=HmiInventory(present=True, screens=[HmiScreen(name="EmptyScr", width=640, height=480, controls=[])]),
    )
    assert '<div class="hmi-svg-wrap">' not in render_html_dossier(empty_proj, lang="en")
