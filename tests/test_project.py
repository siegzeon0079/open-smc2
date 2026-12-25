from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

from open_smc2 import load_smc2


def _make_zip_bytes(entries: dict[str, bytes | str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, content in entries.items():
            data = content.encode("utf-8") if isinstance(content, str) else content
            zf.writestr(name, data)
    return buf.getvalue()


def _classic_nj301_fixture() -> bytes:
    root = "00000000-0000-0000-0000-000000000001"
    dev_id = "00000000-0000-0000-0000-000000000010"
    prog_id = "00000000-0000-0000-0000-000000000020"
    lad_id = "00000000-0000-0000-0000-000000000021"
    pvars_id = "00000000-0000-0000-0000-000000000022"
    gvars_id = "00000000-0000-0000-0000-000000000030"
    dt_id = "00000000-0000-0000-0000-000000000040"
    servo_id = "00000000-0000-0000-0000-000000000050"
    axis_id = "00000000-0000-0000-0000-000000000060"
    task_id = "00000000-0000-0000-0000-000000000070"
    scene_id = "00000000-0000-0000-0000-000000000080"

    manifest = f"""<?xml version="1.0" encoding="utf-8"?>
<Manifest manifestSchemaVersion="1" modelSchemaVersion="1">
  <Application applicationName="sysmac" applicationVersion="Infinity" />
  <Solution solutionName="ClassicNjDemo" id="{root}" solutionSchemaVersion="2">
    <ApplicationFeatures>
      <ApplicationFeature name="V100Project" />
      <ApplicationFeature name="SetUnit NJ301-1200 Ver. 1.09" />
    </ApplicationFeatures>
  </Solution>
</Manifest>
"""

    oem = f"""<?xml version="1.0" encoding="utf-8"?>
<sysmac schemaVersion="1">
  <Entity type="Solution" subtype="" id="{root}" name="ClassicNjDemo">
    <ChildEntities>
      <Entity type="Device" subtype="NJ301" id="{dev_id}" name="Controller_0" />
      <Entity type="Program" subtype="MultipartLadder" id="{prog_id}" name="MainProg">
        <ChildEntities>
          <Entity type="PouBody" subtype="Ladder" id="{lad_id}" name="MainSection" />
          <Entity type="Variables" subtype="Ladder" id="{pvars_id}" name="Variables" />
        </ChildEntities>
      </Entity>
      <Entity type="Variables" subtype="Global" id="{gvars_id}" name="GlobalVars" />
      <Entity type="DataType" subtype="" id="{dt_id}" name="DataTypes" />
      <Entity type="Servo" subtype="NexECAT" id="{servo_id}" name="Drive_1" />
      <Entity type="AxisSettingEntity" subtype="" id="{axis_id}" name="Axis_X" />
      <Entity type="TaskConfiguration" subtype="" id="{task_id}" name="PrimaryTask" />
      <Entity type="Simulation" subtype="MachineModelConfiguration" id="{scene_id}" name="Scene3D" />
    </ChildEntities>
  </Entity>
</sysmac>
"""

    ladder_xml = """<?xml version="1.0" encoding="utf-8"?>
<LadderDiagram xmlns:i="http://www.w3.org/2001/XMLSchema-instance">
  <DiagramElement i:type="Rung"><Id>1</Id><RungNumber>0</RungNumber></DiagramElement>
  <DiagramElement i:type="Rung"><Id>2</Id><RungNumber>1</RungNumber></DiagramElement>
</LadderDiagram>
"""

    prog_vars_xml = """<?xml version="1.0" encoding="utf-8"?>
<data>
  <VariableGroup Name="VAR">
    <Variable Name="LocalRun" DataTypeName="BOOL" InitialValue="false" Comment="Run flag" />
  </VariableGroup>
</data>
"""

    global_vars_xml = """<?xml version="1.0" encoding="utf-8"?>
<data>
  <VariableGroup Name="VAR_GLOBAL">
    <Variable Name="StartBtn" DataTypeName="BOOL" Address="%I0.0" Retained="false" IsConstant="false" IsControllerVariable="false" Comment="Start input" />
  </VariableGroup>
</data>
"""

    data_types_xml = """<?xml version="1.0" encoding="utf-8"?>
<data>
  <DataType Name="MotorStruct" BaseType="STRUCT" IsControllerDefinedType="false" Comment="User motor">
    <DataType Name="Speed" BaseType="INT" InitialValue="0" IsControllerDefinedType="false" />
  </DataType>
  <DataType Name="_sSYSTEM" BaseType="STRUCT" IsControllerDefinedType="true" />
</data>
"""

    servo_xml = """<?xml version="1.0" encoding="utf-8"?>
<Servo VendorId="131" ProductCode="5" Revision="1" TypeName="R88D-KN01H-ECT" DeviceName="Drive_1" Family="G5" Model="R88D-KN01H-ECT" Firmware="2.10">
  <Address Value="1001" />
</Servo>
"""

    axis_xml = """<?xml version="1.0" encoding="utf-8"?>
<data>
  <NexAxisGeneralSetting AxisType="Servo" />
  <NexAxisDynamics MaxVelocity="1000" />
</data>
"""

    task_xml = """<?xml version="1.0" encoding="utf-8"?>
<data>
  <GeneralSettingsData Period="2000" />
  <Programs>
    <Program Name="MainProg" />
  </Programs>
</data>
"""

    scene_xml = """<?xml version="1.0" encoding="utf-8"?>
<MachineModelPersister.MachinePersistRootModel>
  <AxisNames>
    <string>Axis_X</string>
  </AxisNames>
</MachineModelPersister.MachinePersistRootModel>
"""

    return _make_zip_bytes(
        {
            f"{root}/{root}.manifest": manifest,
            f"{root}/{root}.oem": oem,
            f"{root}/{lad_id}.xml": ladder_xml,
            f"{root}/{pvars_id}.xml": prog_vars_xml,
            f"{root}/{gvars_id}.xml": global_vars_xml,
            f"{root}/{dt_id}.xml": data_types_xml,
            f"{root}/{servo_id}.xml": servo_xml,
            f"{root}/{axis_id}.xml": axis_xml,
            f"{root}/{task_id}.xml": task_xml,
            f"{root}/{scene_id}.xml": scene_xml,
            f"{root}/meshes/base.obj": "o Base\n",
            f"{root}/meshes/base.mtl": "newmtl Mat\n",
            f"{root}/interfaces/sys.cxil2": "INTERFACE\nEND_INTERFACE\n",
            f"{root}/blob_without_ext": b"\x00\x01\x02\xff",
        }
    )


def _modern_nx1p2_fixture() -> bytes:
    root = "10000000-0000-0000-0000-000000000001"
    dev_id = "10000000-0000-0000-0000-000000000010"
    prog_id = "10000000-0000-0000-0000-000000000020"
    lad_id = "10000000-0000-0000-0000-000000000021"
    pvars_id = "10000000-0000-0000-0000-000000000022"
    slwd_other_id = "10000000-0000-0000-0000-000000000023"
    fb_id = "10000000-0000-0000-0000-000000000030"
    fb_body_id = "10000000-0000-0000-0000-000000000031"
    hmi_page_id = "10000000-0000-0000-0000-000000000040"
    iomap_id = "10000000-0000-0000-0000-000000000050"

    manifest = f"""<?xml version="1.0" encoding="utf-8"?>
<Manifest manifestSchemaVersion="1" modelSchemaVersion="1">
  <Solution solutionName="ModernNxDemo" id="{root}" solutionSchemaVersion="2">
    <ApplicationFeatures>
      <ApplicationFeature name="V102Project" />
      <ApplicationFeature name="SetUnit NX1P2-1040DT1 Ver. 1.60" />
    </ApplicationFeatures>
  </Solution>
</Manifest>
"""

    oem = f"""<?xml version="1.0" encoding="utf-8"?>
<sysmac schemaVersion="1">
  <Entity type="Solution" subtype="" id="{root}" name="ModernNxDemo">
    <ChildEntities>
      <Entity type="Device" subtype="NX1P2" id="{dev_id}" name="PLC_Main" />
      <Entity type="Program" subtype="MultipartLadder" id="{prog_id}" name="CycleProg">
        <ChildEntities>
          <Entity type="PouBody" subtype="Ladder" id="{lad_id}" name="CycleSection" />
          <Entity type="Variables" subtype="Ladder" id="{pvars_id}" name="Variables" />
        </ChildEntities>
      </Entity>
      <Entity type="FunctionBlock" subtype="StructuredText" id="{fb_id}" name="ScaleValue">
        <ChildEntities>
          <Entity type="PouBody" subtype="StructuredText" id="{fb_body_id}" name="Body" />
        </ChildEntities>
      </Entity>
      <Entity type="HmiPage" subtype="GraphicalPage" id="{hmi_page_id}" name="MainScreen" />
      <Entity type="IOMap" subtype="" id="{iomap_id}" name="IOMap" />
    </ChildEntities>
  </Entity>
</sysmac>
"""

    ndjson_ladder = "\n".join(
        [
            json.dumps({"CLs": [{"__type": "LD", "Var": "Run"}, {"__type": "ST", "Var": "Out1", "X": 1}]}),
            json.dumps({"CLs": [{"__type": "LD", "Var": "Reset"}, {"__type": "ST", "Var": "Out1", "RS": True, "X": 1}]}),
            json.dumps({"CLs": [{"__type": "LD", "Var": "Alarm"}, {"__type": "ST", "Var": "Lamp", "X": 1}]}),
        ]
    )

    slwd_vars = "\n".join(
        [
            "[SLWD version=1.0]",
            "_EN=Variables",
            "+GN=VAR_INPUT\tGA=InputOutput\tGVT=EdgeInputOutputGroup",
            "++D=BOOL\tN=Enable\tOrd=0\tRO=1\tG=VAR_INPUT\tCom=Enable command",
            "++D=INT\tN=Setpoint\tOrd=1\tG=VAR_INPUT\tIV=42",
        ]
    )

    slwd_non_vars = "\n".join(
        [
            "[SLWD version=1.0]",
            "_EN=It",
            "+GN=IGNORED",
            "++D=INT\tN=ShouldSkip\tG=IGNORED",
        ]
    )

    st_fb_xml = """<?xml version="1.0" encoding="utf-8"?>
<StructuredTextModel>
  <Text>Output := Input * 2;</Text>
</StructuredTextModel>
"""

    hmi_page_json = json.dumps(
        {
            "PageIndex": 0,
            "Width": 800,
            "Height": 480,
            "ChildControls": [],
            "PageElementIdentifier": "page-main",
        }
    )

    return _make_zip_bytes(
        {
            f"{root}/{root}.manifest": manifest,
            f"{root}/{root}.oem": oem,
            f"{root}/{lad_id}.xml": ndjson_ladder,
            f"{root}/{pvars_id}.xml": slwd_vars,
            f"{root}/{slwd_other_id}.xml": slwd_non_vars,
            f"{root}/{fb_body_id}.xml": st_fb_xml,
            f"{root}/{hmi_page_id}.xml": hmi_page_json,
            f"{root}/{iomap_id}.xml": b"",
            f"{root}/hmi/page.xaml": "<Canvas />",
            f"{root}/hmi/logo.png": b"\x89PNG",
        }
    )


def test_load_classic_nj301_bytes_and_path(tmp_path: Path) -> None:
    raw = _classic_nj301_fixture()
    archive_path = tmp_path / "classic_nj301.smc2"
    archive_path.write_bytes(raw)

    for source in (raw, archive_path):
        proj = load_smc2(source)
        assert proj.warnings == []
        assert proj.solution_name == "ClassicNjDemo"
        assert proj.controller_model == "NJ301-1200"
        assert proj.firmware_version == "1.09"
        assert "V100Project" in proj.features
        assert proj.entities_count == 11
        assert len(proj.devices) == 1
        assert proj.devices[0].subtype == "NJ301"

        assert len(proj.programs) == 1
        prog = proj.programs[0]
        assert prog.name == "MainProg"
        assert prog.language == "LAD"
        assert prog.ladder_format == "xml"
        assert prog.rung_count == 2
        assert "<LadderDiagram" in prog.raw_ladder_payload
        assert [v.name for v in prog.variables] == ["LocalRun"]

        assert [v.name for v in proj.global_variables] == ["StartBtn"]
        assert proj.global_variables[0].source_format == "xml"

        assert len(proj.data_types) == 2
        user_dts = [dt for dt in proj.data_types if not dt.is_controller_defined]
        assert len(user_dts) == 1
        assert user_dts[0].name == "MotorStruct"
        assert len(user_dts[0].members) == 1

        assert len(proj.servos) == 1
        assert proj.servos[0].model == "R88D-KN01H-ECT"
        assert proj.servos[0].address == "1001"

        assert len(proj.axes) == 1
        assert "NexAxisGeneralSetting" in proj.axes[0].sections

        assert len(proj.tasks) == 1
        assert proj.tasks[0].programs == ["MainProg"]

        assert proj.scene_3d.present is True
        assert proj.scene_3d.obj_count == 1
        assert proj.scene_3d.mtl_count == 1
        assert proj.scene_3d.axis_names == ["Axis_X"]

        payload = json.dumps(proj.to_dict())
        roundtrip = json.loads(payload)
        assert roundtrip["solution_name"] == "ClassicNjDemo"


def test_load_modern_nx1p2_bytes_and_path(tmp_path: Path) -> None:
    raw = _modern_nx1p2_fixture()
    archive_path = tmp_path / "modern_nx1p2.smc2"
    archive_path.write_bytes(raw)

    for source in (raw, archive_path):
        proj = load_smc2(source)
        assert proj.warnings == []
        assert proj.solution_name == "ModernNxDemo"
        assert proj.controller_model == "NX1P2-1040DT1"
        assert proj.firmware_version == "1.60"

        assert len(proj.programs) == 1
        prog = proj.programs[0]
        assert prog.name == "CycleProg"
        assert prog.language == "LAD"
        assert prog.ladder_format == "ndjson"
        assert prog.rung_count == 3
        assert '"CLs"' in prog.raw_ladder_payload
        assert [v.name for v in prog.variables] == ["Enable", "Setpoint"]
        assert all(v.source_format == "slwd" for v in prog.variables)
        assert all(v.name != "ShouldSkip" for v in proj.global_variables)

        assert len(proj.function_blocks) == 1
        fb = proj.function_blocks[0]
        assert fb.name == "ScaleValue"
        assert fb.language == "ST"
        assert "Output := Input * 2;" in fb.st_source

        assert proj.hmi.present is True
        assert "MainScreen" in proj.hmi.graphical_pages
        assert proj.hmi.xaml_count == 1
        assert proj.hmi.asset_count == 1

        payload = json.dumps(proj.to_dict())
        roundtrip = json.loads(payload)
        assert roundtrip["controller_model"] == "NX1P2-1040DT1"
