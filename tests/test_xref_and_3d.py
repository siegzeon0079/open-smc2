from __future__ import annotations

import io
import json
import zipfile

from open_smc2 import (
    LadderSection,
    PouInfo,
    Scene3DInfo,
    Smc2Project,
    VariableInfo,
    build_xref,
    load_smc2,
    render_html_dossier,
)


def _make_zip_bytes(entries: dict[str, bytes | str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, content in entries.items():
            data = content.encode("utf-8") if isinstance(content, str) else content
            zf.writestr(name, data)
    return buf.getvalue()


def test_build_xref_ladder_and_st() -> None:
    ndjson = json.dumps(
        {
            "CLs": [
                {"__type": "LD", "Var": "StartBtn", "X": 0, "Y": 0},
                {
                    "__type": "FB",
                    "Name": "Timer_0",
                    "X": 1,
                    "Y": 0,
                    "In": [{"__type": "PF", "Arg": "EN"}, {"__type": "PRM", "Arg": "PT", "Var": "DelayTime"}],
                    "Out": [{"__type": "PRM", "Arg": "Q", "Var": "TimerDone"}],
                },
                {"__type": "ST", "Var": "MotorRun", "X": 2, "Y": 0},
            ],
            "VLs": [],
            "CMT": "Start timer",
        }
    )
    proj = Smc2Project(
        solution_name="XRefDemo",
        global_variables=[
            VariableInfo(name="StartBtn", data_type="BOOL", group="VAR_GLOBAL"),
            VariableInfo(name="MotorRun", data_type="BOOL", group="VAR_GLOBAL"),
        ],
        programs=[
            PouInfo(
                name="MainProg",
                kind="Program",
                language="LAD",
                ladder_format="ndjson",
                rung_count=1,
                raw_ladder_payload=ndjson,
                sections=[
                    LadderSection(
                        name="MainSec",
                        entity_id="s1",
                        ladder_format="ndjson",
                        rung_count=1,
                        raw_payload=ndjson,
                    )
                ],
            )
        ],
        function_blocks=[
            PouInfo(
                name="CalcFB",
                kind="FunctionBlock",
                language="ST",
                st_source=(
                    "(* Ignore FakeVar := 1; *)\n"
                    "// Ignore OtherVar := 2;\n"
                    "OutVal := InVal + 10;\n"
                ),
                variables=[
                    VariableInfo(name="InVal", data_type="INT", group="VAR_INPUT"),
                    VariableInfo(name="OutVal", data_type="INT", group="VAR_OUTPUT"),
                ],
            )
        ],
    )

    xref = {e.symbol: e for e in build_xref(proj)}
    assert xref["StartBtn"].reads == 1 and xref["StartBtn"].scope == "GLOBAL"
    assert xref["MotorRun"].writes == 1 and xref["MotorRun"].data_type == "BOOL"
    assert xref["Timer_0"].calls == 1
    assert xref["DelayTime"].reads == 1
    assert xref["TimerDone"].writes == 1
    assert xref["OutVal"].writes == 1 and xref["OutVal"].scope == "CalcFB"
    assert xref["InVal"].reads == 1
    assert "FakeVar" not in xref
    assert "OtherVar" not in xref

    # JSON serializable
    assert json.loads(json.dumps(xref["MotorRun"].to_dict()))["writes"] == 1


def test_scene_3d_present_tightened() -> None:
    root = "30000000-0000-0000-0000-000000000001"
    empty_scene_xml = """<?xml version="1.0" encoding="utf-8"?>
<MachineModelPersister.MachinePersistRootModel>
  <AxisNames></AxisNames>
</MachineModelPersister.MachinePersistRootModel>
"""
    raw_empty = _make_zip_bytes(
        {
            f"{root}/{root}.xml": empty_scene_xml,
            f"{root}/mat.mtl": "newmtl Mat\n",
        }
    )
    proj_empty = load_smc2(raw_empty)
    assert proj_empty.scene_3d.present is False

    raw_obj = _make_zip_bytes({f"{root}/part.obj": "o Part\n"})
    assert load_smc2(raw_obj).scene_3d.present is True

    axis_scene_xml = """<?xml version="1.0" encoding="utf-8"?>
<MachineModelPersister.MachinePersistRootModel>
  <AxisNames><string>Axis000</string></AxisNames>
</MachineModelPersister.MachinePersistRootModel>
"""
    raw_axis = _make_zip_bytes({f"{root}/{root}.xml": axis_scene_xml})
    assert load_smc2(raw_axis).scene_3d.present is True


def test_html_dossier_xref_and_lazy_3d_viewer() -> None:
    proj = Smc2Project(
        solution_name="BridgeDemo",
        programs=[
            PouInfo(
                name="MainProg",
                kind="Program",
                language="ST",
                st_source="MotorOut := StartIn;",
            )
        ],
        scene_3d=Scene3DInfo(present=True, obj_count=1, axis_names=["Axis000"]),
    )
    html_out = render_html_dossier(proj, lang="en")
    assert "Cross-Reference (XRef)" in html_out
    assert "MotorOut" in html_out
    assert "StartIn" in html_out
    assert "Launch 3D Viewer" in html_out
    assert 'data-focus-axis="Axis000"' in html_out
    assert "<iframe src=" not in html_out
