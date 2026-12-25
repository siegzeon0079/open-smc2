from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from open_smc2 import (
    AxisInfo,
    DataTypeInfo,
    DeviceInfo,
    HmiInventory,
    PouInfo,
    Scene3DInfo,
    ServoInfo,
    Smc2Project,
    TaskInfo,
    VariableInfo,
    cli,
    render_html_dossier,
)
from test_project import _classic_nj301_fixture, _modern_nx1p2_fixture


def _sample_nj301_project() -> Smc2Project:
    return Smc2Project(
        solution_name="ClassicNj_Test",
        controller_model="NJ301-1200",
        firmware_version="1.09",
        devices=[DeviceInfo(name="Controller_0", entity_id="d1", device_type="Device", subtype="NJ301")],
        programs=[
            PouInfo(
                name="MainProg",
                entity_id="p1",
                kind="Program",
                language="LAD",
                ladder_format="xml",
                rung_count=2,
                variables=[VariableInfo(name="LocalFlag", data_type="BOOL", group="VAR")],
            )
        ],
        function_blocks=[
            PouInfo(
                name="CheckBounds",
                entity_id="fb1",
                kind="FunctionBlock",
                language="ST",
                st_source="Ok := (Val < 100) AND (Val > 0);",
            )
        ],
        global_variables=[
            VariableInfo(name="StartBtn", data_type="BOOL", group="VAR_GLOBAL", address="%I0.0"),
            VariableInfo(name="_SysFlag", data_type="BOOL", group="VAR_GLOBAL", is_controller_var=True),
        ],
        data_types=[
            DataTypeInfo(name="MotorStruct", base_type="STRUCT", is_controller_defined=False),
            DataTypeInfo(name="_sSYS", base_type="STRUCT", is_controller_defined=True),
        ],
        axes=[AxisInfo(name="Axis_X", entity_id="a1", sections=["NexAxisGeneralSetting"])],
        servos=[ServoInfo(device_name="Drive_1", model="R88D-KN01H-ECT", address="1001")],
        tasks=[TaskInfo(name="PrimaryTask", entity_id="t1", programs=["MainProg"])],
        scene_3d=Scene3DInfo(present=True, obj_count=1, mtl_count=1, axis_names=["Axis_X"]),
        warnings=["Sample non-fatal warning"],
    )


def test_render_html_dossier_sections_and_escaping() -> None:
    html_out = render_html_dossier(_sample_nj301_project(), lang="en")
    assert "<!DOCTYPE html>" in html_out
    assert "ClassicNj_Test" in html_out
    assert "NJ301-1200" in html_out
    assert "MainProg" in html_out
    assert "CheckBounds" in html_out
    assert "Ok := (Val &lt; 100) AND (Val &gt; 0);" in html_out
    assert "MotorStruct" in html_out
    assert "R88D-KN01H-ECT" in html_out
    assert "PrimaryTask" in html_out
    assert "3D Scene Inventory" in html_out
    assert "Launch 3D Viewer" in html_out
    assert "Sample non-fatal warning" in html_out


def test_render_html_dossier_on_nx1p2_fixture(tmp_path: Path) -> None:
    from open_smc2 import load_smc2

    proj = load_smc2(_modern_nx1p2_fixture())
    html_out = render_html_dossier(proj, lang="en")
    assert "ModernNxDemo" in html_out
    assert "CycleProg" in html_out
    assert "ScaleValue" in html_out
    assert "NA-HMI Inventory" in html_out
    assert "MainScreen" in html_out


def test_cli_inspect_exports_html_and_json(tmp_path: Path, capsys) -> None:
    smc2_path = tmp_path / "classic.smc2"
    smc2_path.write_bytes(_classic_nj301_fixture())
    html_out = tmp_path / "out.html"
    json_out = tmp_path / "out.json"

    code = cli.main(["inspect", str(smc2_path), "--html", str(html_out), "--json", str(json_out)])
    captured = capsys.readouterr()

    assert code == 0
    assert "ClassicNjDemo" in captured.out
    assert "NJ301-1200" in captured.out
    assert html_out.exists()
    assert len(html_out.read_text(encoding="utf-8")) > 500
    parsed = json.loads(json_out.read_text(encoding="utf-8"))
    assert parsed["solution_name"] == "ClassicNjDemo"


def test_build_pages_script_smoke(tmp_path: Path) -> None:
    script = Path(__file__).resolve().parent.parent / "scripts" / "build_pages.py"
    out_dir = tmp_path / "_site"
    res = subprocess.run(
        [sys.executable, str(script), "--out", str(out_dir)],
        capture_output=True,
        text=True,
        check=True,
    )
    assert res.returncode == 0
    assert (out_dir / "index.html").is_file()
    assert (out_dir / "demo.html").is_file()
    assert (out_dir / "open_smc2_pkg.zip").is_file()
    assert "ServoStation_Demo" in (out_dir / "demo.html").read_text(encoding="utf-8")
