from __future__ import annotations

import csv
import io
import json
import warnings
import zipfile
from pathlib import Path

from test_project import _modern_nx1p2_fixture

from open_smc2 import (
    AxisInfo,
    DataTypeInfo,
    HmiControl,
    HmiInventory,
    HmiScreen,
    LadderSection,
    PouInfo,
    ServoInfo,
    Smc2Project,
    TaskInfo,
    VariableInfo,
    analyze_tia_migration,
    build_tia_migration_zip_bytes,
    cli,
    render_tia_migration_markdown,
)
from open_smc2.tia_migration import (
    map_sysmac_type_to_tia,
    render_tia_pou_scl,
    render_tia_tag_table_csv,
    render_tia_udt_scl,
)


def _sample_tia_project() -> Smc2Project:
    ndjson = json.dumps(
        {
            "CLs": [
                {"__type": "LD", "Var": "StartPB", "X": 0, "Y": 0},
                {"__type": "FB", "Name": "MC_MoveAbsolute", "X": 1, "Y": 0},
                {"__type": "ST", "Var": "DoneOut", "X": 2, "Y": 0},
            ],
            "CMT": "Command move",
        }
    )
    return Smc2Project(
        solution_name="TiaDemo",
        controller_model="NX102-9000",
        programs=[
            PouInfo(
                name="MainProg",
                kind="Program",
                language="LAD",
                ladder_format="ndjson",
                rung_count=1,
                raw_ladder_payload=ndjson,
                sections=[LadderSection(name="Main", ladder_format="ndjson", rung_count=1, raw_payload=ndjson)],
                variables=[VariableInfo(name="MoveDone", data_type="BOOL", group="VAR")],
            )
        ],
        function_blocks=[
            PouInfo(
                name="TimeHelper",
                kind="FunctionBlock",
                language="ST",
                st_source="OutTs := InTs;\n",
                variables=[
                    VariableInfo(name="InTs", data_type="DATE_AND_TIME", group="VAR_INPUT"),
                    VariableInfo(name="OutTs", data_type="DATE_AND_TIME", group="VAR_OUTPUT"),
                ],
            )
        ],
        global_variables=[
            VariableInfo(name="StartPB", data_type="BOOL", group="VAR_GLOBAL", address="%I0.0", comment="Start"),
            VariableInfo(name="DoneOut", data_type="BOOL", group="VAR_GLOBAL", address="%Q0.0"),
            VariableInfo(name="ShiftTod", data_type="TIME_OF_DAY", group="VAR_GLOBAL"),
            VariableInfo(name="_SysFlag", data_type="BOOL", group="VAR_GLOBAL", is_controller_var=True),
        ],
        data_types=[
            DataTypeInfo(
                name="RecipeStruct",
                base_type="STRUCT",
                is_controller_defined=False,
                comment="Recipe parameters",
                members=[
                    DataTypeInfo(name="CreatedAt", base_type="DATE_AND_TIME"),
                    DataTypeInfo(name="Speed", base_type="LREAL", initial_value="100.0"),
                ],
            )
        ],
        axes=[AxisInfo(name="Axis_1", entity_id="a1")],
        servos=[ServoInfo(device_name="Servo_1", model="R88D-1SN01H-ECT")],
        tasks=[TaskInfo(name="PrimaryTask", programs=["MainProg"], details={"Period": "4000"})],
        hmi=HmiInventory(
            present=True,
            graphical_pages=["MainScreen"],
            alarms_count=2,
            screens=[HmiScreen(name="MainScreen", width=800, height=600, controls=[HmiControl(name="B1", text="OK")])],
        ),
    )


def test_sysmac_to_tia_type_mapping() -> None:
    assert map_sysmac_type_to_tia("DATE_AND_TIME") == "DTL"
    assert map_sysmac_type_to_tia("TIME_OF_DAY") == "TOD"
    assert map_sysmac_type_to_tia("LREAL") == "LReal"
    assert map_sysmac_type_to_tia("BOOL") == "Bool"
    assert map_sysmac_type_to_tia("STRING[32]") == "String[32]"
    assert map_sysmac_type_to_tia("RecipeStruct") == "RecipeStruct"


def test_analyze_and_render_tia_artifacts() -> None:
    proj = _sample_tia_project()
    analysis = analyze_tia_migration(proj)
    assert analysis["counts"]["pous"] == 2
    assert analysis["counts"]["udts"] == 1
    assert analysis["counts"]["global_tags"] == 3
    assert analysis["counts"]["mc_calls"] == 1
    assert "MC_MoveAbsolute" in analysis["mc_calls"]
    assert analysis["counts"]["actions"] >= 3

    categories = {item["category"] for item in analysis["checklist"]}
    assert {"Motion", "Hardware", "I/O Tags", "HMI", "Tasks"} <= categories

    udt_scl = render_tia_udt_scl(proj)
    assert 'TYPE "RecipeStruct"' in udt_scl
    assert '"CreatedAt" : DTL;' in udt_scl
    assert '"Speed" : LReal := 100.0;' in udt_scl

    ob_scl = render_tia_pou_scl(proj.programs[0], proj)
    assert 'ORGANIZATION_BLOCK "MainProg"' in ob_scl
    assert "{ S7_Optimized_Access := 'TRUE' }" in ob_scl
    assert "DoneOut := StartPB;" in ob_scl

    fb_scl = render_tia_pou_scl(proj.function_blocks[0], proj)
    assert 'FUNCTION_BLOCK "TimeHelper"' in fb_scl
    assert '"InTs" : DTL;' in fb_scl

    rows = list(csv.reader(io.StringIO(render_tia_tag_table_csv(proj))))
    assert rows[0] == ["Name", "Path", "Data Type", "Logical Address", "Comment", "Hmi Visible", "Hmi Accessible"]
    tag_names = [r[0] for r in rows[1:]]
    assert tag_names == ["StartPB", "DoneOut", "ShiftTod"]

    guide = render_tia_migration_markdown(proj)
    assert "# TIA Portal Migration Guide — TiaDemo" in guide
    assert "TO_PositioningAxis" in guide
    assert "WinCC Unified" in guide


def test_build_tia_migration_zip_and_cli(tmp_path: Path) -> None:
    proj = _sample_tia_project()
    raw_zip = build_tia_migration_zip_bytes(proj)
    with zipfile.ZipFile(io.BytesIO(raw_zip), "r") as zf:
        names = set(zf.namelist())
        assert "MIGRATION_GUIDE.md" in names
        assert "tags/PLC_Tags.csv" in names
        assert "udts/RecipeStruct.udt" in names
        assert "scl/MainProg.scl" in names
        assert "scl/TimeHelper.scl" in names
        assert "plcopen.xml" in names

    smc2_path = tmp_path / "modern.smc2"
    smc2_path.write_bytes(_modern_nx1p2_fixture())
    out_zip = tmp_path / "tia_out.zip"
    assert cli.main(["migrate-tia", str(smc2_path), "-o", str(out_zip)]) == 0
    assert out_zip.is_file()
    with zipfile.ZipFile(out_zip, "r") as zf:
        assert "MIGRATION_GUIDE.md" in zf.namelist()
        assert "tags/PLC_Tags.csv" in zf.namelist()
        assert "plcopen.xml" in zf.namelist()


def test_build_tia_migration_zip_deduplicates_duplicate_udt_and_pou_names() -> None:
    proj = Smc2Project(
        solution_name="DupZipDemo",
        controller_model="NX102-9000",
        data_types=[
            DataTypeInfo(name="Data Types", base_type="INT", is_controller_defined=False),
            DataTypeInfo(name="Data Types", base_type="DINT", is_controller_defined=False),
            DataTypeInfo(name="data types", base_type="REAL", is_controller_defined=False),
        ],
        programs=[
            PouInfo(name="MainProg", kind="Program", language="ST", st_source=";\n"),
            PouInfo(name="mainprog", kind="Program", language="ST", st_source=";\n"),
        ],
    )
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        raw_zip = build_tia_migration_zip_bytes(proj)

    user_warnings = [w for w in caught if issubclass(w.category, UserWarning)]
    assert not user_warnings, f"Unexpected UserWarning(s): {[str(w.message) for w in user_warnings]}"

    with zipfile.ZipFile(io.BytesIO(raw_zip), "r") as zf:
        names = zf.namelist()
        assert len(names) == len({n.lower() for n in names})
        assert "udts/Data_Types.udt" in names
        assert "udts/Data_Types_2.udt" in names
        assert "udts/data_types_3.udt" in names
        assert "scl/MainProg.scl" in names
        assert "scl/mainprog_2.scl" in names
