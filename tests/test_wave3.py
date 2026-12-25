from __future__ import annotations

import csv
import io
import json
import xml.etree.ElementTree as ET
from pathlib import Path

from test_project import _classic_nj301_fixture, _modern_nx1p2_fixture

from open_smc2 import (
    AxisInfo,
    DataTypeInfo,
    DeviceInfo,
    LadderSection,
    PouInfo,
    ServoInfo,
    Smc2Project,
    TaskInfo,
    VariableInfo,
    cli,
    diff_projects,
    export_hardware_csv,
    export_plcopen_xml,
    export_variables_csv,
    export_xref_csv,
    render_diff_html,
    render_diff_markdown,
)


def _sample_project() -> Smc2Project:
    ndjson = json.dumps(
        {
            "CLs": [
                {"__type": "LD", "Var": "StartBtn", "X": 0, "Y": 0},
                {"__type": "ST", "Var": "MotorRun", "X": 1, "Y": 0},
            ],
            "CMT": "Start motor",
        }
    )
    return Smc2Project(
        solution_name="Wave3Demo",
        controller_model="NX1P2-1040DT1",
        firmware_version="1.60",
        devices=[DeviceInfo(name="PLC_0", entity_id="d1", device_type="Device", subtype="NX1P2")],
        programs=[
            PouInfo(
                name="MainProg",
                kind="Program",
                language="LAD",
                ladder_format="ndjson",
                rung_count=1,
                raw_ladder_payload=ndjson,
                sections=[LadderSection(name="MainSec", entity_id="s1", ladder_format="ndjson", rung_count=1, raw_payload=ndjson)],
                variables=[VariableInfo(name="LocalFlag", data_type="BOOL", group="VAR")],
            )
        ],
        function_blocks=[
            PouInfo(
                name="ScaleFB",
                kind="FunctionBlock",
                language="ST",
                st_source="OutVal := InVal * 2;",
                variables=[
                    VariableInfo(name="InVal", data_type="INT", group="VAR_INPUT"),
                    VariableInfo(name="OutVal", data_type="INT", group="VAR_OUTPUT"),
                ],
            )
        ],
        global_variables=[
            VariableInfo(name="StartBtn", data_type="BOOL", group="VAR_GLOBAL", address="%I0.0"),
            VariableInfo(name="MotorRun", data_type="BOOL", group="VAR_GLOBAL", address="%Q0.0"),
            VariableInfo(name="_SysVar", data_type="BOOL", group="VAR_GLOBAL", is_controller_var=True),
        ],
        data_types=[
            DataTypeInfo(
                name="MotorCfg",
                base_type="STRUCT",
                is_controller_defined=False,
                members=[DataTypeInfo(name="Speed", base_type="INT")],
            )
        ],
        axes=[AxisInfo(name="Axis0", entity_id="a1", sections=["NexAxisGeneralSetting"])],
        servos=[ServoInfo(device_name="Drive_1", model="R88D-1SN01H-ECT", address="1001", firmware="2.00")],
        tasks=[TaskInfo(name="MainTask", entity_id="t1", programs=["MainProg"], details={"Period": "2000"})],
    )


def test_export_plcopen_xml_parseable() -> None:
    xml_text = export_plcopen_xml(_sample_project())
    root = ET.fromstring(xml_text)
    assert root.tag.endswith("project")
    assert "MainProg" in xml_text
    assert "ScaleFB" in xml_text
    assert "MotorCfg" in xml_text
    assert "StartBtn" in xml_text
    assert "MainTask" in xml_text


def test_diff_projects_and_renders() -> None:
    before = _sample_project()
    after = _sample_project()
    after.solution_name = "Wave3Demo_v2"
    after.firmware_version = "1.61"
    after.programs[0].rung_count = 3
    after.function_blocks.append(PouInfo(name="NewFB", kind="FunctionBlock", language="ST", st_source="X := 1;"))
    after.global_variables.append(VariableInfo(name="StopBtn", data_type="BOOL", group="VAR_GLOBAL"))
    after.servos[0].firmware = "2.10"

    diff = diff_projects(before, after)
    assert any(c.name == "firmware_version" and c.status == "modified" for c in diff.metadata_changes)
    assert any(c.name == "MainProg" and c.status == "modified" for c in diff.pous)
    assert any(c.name == "NewFB" and c.status == "added" for c in diff.pous)
    assert any(c.name == "StopBtn" and c.status == "added" for c in diff.global_variables)
    assert any(c.name == "Drive_1" and c.status == "modified" for c in diff.servos)

    md = render_diff_markdown(diff)
    html_out = render_diff_html(diff)
    assert "Wave3Demo_v2" in md
    assert "NewFB" in md
    assert "<!DOCTYPE html>" in html_out
    assert "Drive_1" in html_out
    assert json.loads(json.dumps(diff.to_dict()))["after_name"] == "Wave3Demo_v2"


def test_csv_exporters() -> None:
    proj = _sample_project()

    var_rows = list(csv.reader(io.StringIO(export_variables_csv(proj))))
    assert var_rows[0][0] == "Scope"
    # 2 user globals + 1 LocalFlag + 2 ScaleFB vars = 5 rows (+ header)
    assert len(var_rows) == 6

    xref_rows = list(csv.reader(io.StringIO(export_xref_csv(proj))))
    assert xref_rows[0][0] == "Symbol"
    assert len(xref_rows) > 1

    hw_rows = list(csv.reader(io.StringIO(export_hardware_csv(proj))))
    assert hw_rows[0][0] == "Category"
    # 1 Device + 1 Servo + 1 Axis + 1 Task = 4 rows (+ header)
    assert len(hw_rows) == 5


def test_cli_wave3_inspect_and_diff(tmp_path: Path) -> None:
    before_path = tmp_path / "before.smc2"
    after_path = tmp_path / "after.smc2"
    before_path.write_bytes(_classic_nj301_fixture())
    after_path.write_bytes(_modern_nx1p2_fixture())

    viewer_html = tmp_path / "viewer.html"
    viewer_html.write_text("<html><body>Offline3D</body></html>", encoding="utf-8")

    html_out = tmp_path / "dossier.html"
    plc_out = tmp_path / "project.xml"
    csv_dir = tmp_path / "csvs"

    code = cli.main(
        [
            "inspect",
            str(before_path),
            "--html",
            str(html_out),
            "--plcopen",
            str(plc_out),
            "--csv-dir",
            str(csv_dir),
            "--embed-3d",
            str(viewer_html),
        ]
    )
    assert code == 0
    assert html_out.is_file()
    dossier_text = html_out.read_text(encoding="utf-8")
    assert 'id="viewer3d-srcdoc"' in dossier_text
    assert 'id="viewer3d-b64"' in dossier_text
    ET.fromstring(plc_out.read_text(encoding="utf-8"))
    assert (csv_dir / "variables.csv").is_file()
    assert (csv_dir / "xref.csv").is_file()
    assert (csv_dir / "hardware.csv").is_file()

    md_out = tmp_path / "diff.md"
    diff_html = tmp_path / "diff.html"
    diff_json = tmp_path / "diff.json"
    code_diff = cli.main(
        [
            "diff",
            str(before_path),
            str(after_path),
            "--md",
            str(md_out),
            "--html",
            str(diff_html),
            "--json",
            str(diff_json),
        ]
    )
    assert code_diff == 0
    assert md_out.is_file() and "ClassicNjDemo" in md_out.read_text(encoding="utf-8")
    assert diff_html.is_file()
    assert json.loads(diff_json.read_text(encoding="utf-8"))["after_name"] == "ModernNxDemo"
