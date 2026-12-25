from __future__ import annotations

import json
import xml.etree.ElementTree as ET

from open_smc2 import (
    LadderNode,
    LadderPin,
    LadderRung,
    LadderSection,
    PouInfo,
    Smc2Project,
    TaskInfo,
    export_plcopen_xml,
    render_pou_st,
    render_rung_st,
)


def test_render_rung_st_series_parallel_negated_and_coils() -> None:
    rung_normal = LadderRung(
        number=0,
        comment="Start motor *) safe",
        nodes=[
            LadderNode(kind="contact", var="StartPB", x=0, y=0),
            LadderNode(kind="contact", var="LatchBit", x=0, y=1),
            LadderNode(kind="contact", var="StopPB", x=1, y=0, negated=True),
            LadderNode(kind="coil", var="MotorOut", x=2, y=0),
        ],
    )
    st = render_rung_st(rung_normal)
    assert "(* Rung 0: Start motor * ) safe *)" in st
    assert "MotorOut := (StartPB OR LatchBit) AND NOT StopPB;" in st

    rung_set = LadderRung(
        number=1,
        nodes=[
            LadderNode(kind="contact", var="Trigger", x=0, y=0),
            LadderNode(kind="coil", var="RunLatch", x=1, y=0, set_coil=True),
        ],
    )
    st_set = render_rung_st(rung_set)
    assert "IF Trigger THEN\n    RunLatch := TRUE;\nEND_IF;" in st_set

    rung_reset = LadderRung(
        number=2,
        nodes=[
            LadderNode(kind="contact", var="Fault", x=0, y=0),
            LadderNode(kind="coil", var="RunLatch", x=1, y=0, reset_coil=True),
        ],
    )
    st_reset = render_rung_st(rung_reset)
    assert "IF Fault THEN\n    RunLatch := FALSE;\nEND_IF;" in st_reset

    rung_neg = LadderRung(
        number=3,
        nodes=[
            LadderNode(kind="contact", var="Active", x=0, y=0),
            LadderNode(kind="coil", var="IdleLamp", x=1, y=0, negated=True),
        ],
    )
    assert "IdleLamp := NOT (Active);" in render_rung_st(rung_neg)


def test_render_rung_st_edges_and_box_calls() -> None:
    rung = LadderRung(
        number=4,
        comment="Edge-triggered timer",
        nodes=[
            LadderNode(kind="contact", var="PulseIn", x=0, y=0, rising_edge=True),
            LadderNode(kind="contact", var="GateOff", x=1, y=0, falling_edge=True),
            LadderNode(
                kind="fb",
                name="TON_Delay",
                x=2,
                y=0,
                inputs=[
                    LadderPin(arg="EN", is_power_flow=True),
                    LadderPin(arg="PT", var="T#5s", direction="in"),
                ],
                outputs=[
                    LadderPin(arg="ENO", is_power_flow=True),
                    LadderPin(arg="Q", var="DoneBit", direction="out"),
                ],
            ),
        ],
    )
    st = render_rung_st(rung)
    assert "R_TRIG_PulseIn(CLK := PulseIn);" in st
    assert "F_TRIG_GateOff(CLK := GateOff);" in st
    assert "IF R_TRIG_PulseIn.Q AND F_TRIG_GateOff.Q THEN" in st
    assert "TON_Delay(PT := T#5s, Q => DoneBit);" in st


def test_render_pou_st_native_and_ladder() -> None:
    st_pou = PouInfo(name="Calc", kind="Function", language="ST", st_source="Calc := A + B;")
    assert render_pou_st(st_pou) == "Calc := A + B;\n"

    sec1 = json.dumps(
        {
            "CLs": [
                {"__type": "LD", "Var": "In1", "X": 0, "Y": 0},
                {"__type": "ST", "Var": "Out1", "X": 1, "Y": 0},
            ],
            "CMT": "First",
        }
    )
    sec2 = json.dumps(
        {
            "CLs": [
                {"__type": "LD", "Var": "In2", "X": 0, "Y": 0},
                {"__type": "ST", "Var": "Out2", "X": 1, "Y": 0},
            ],
            "CMT": "Second",
        }
    )
    lad_pou = PouInfo(
        name="MainLad",
        kind="Program",
        language="LAD",
        ladder_format="ndjson",
        rung_count=2,
        sections=[
            LadderSection(name="SecA", ladder_format="ndjson", rung_count=1, raw_payload=sec1),
            LadderSection(name="SecB", ladder_format="ndjson", rung_count=1, raw_payload=sec2),
        ],
    )
    rendered = render_pou_st(lad_pou)
    assert "(* POU: MainLad (Program) *)" in rendered
    assert "(* Section: SecA *)" in rendered
    assert "(* Section: SecB *)" in rendered
    assert "Out1 := In1;" in rendered
    assert "Out2 := In2;" in rendered

    empty_pou = PouInfo(name="Blank", kind="Program", language="LAD")
    assert "empty body" in render_pou_st(empty_pou)


def test_export_plcopen_xml_uses_st_and_res0_default_task() -> None:
    ndjson = json.dumps(
        {
            "CLs": [
                {"__type": "LD", "Var": "StartBtn", "X": 0, "Y": 0},
                {"__type": "ST", "Var": "MotorOut", "X": 1, "Y": 0},
            ],
            "CMT": "Start motor",
        }
    )
    proj_no_tasks = Smc2Project(
        solution_name="OpenPlcDemo",
        programs=[
            PouInfo(
                name="MainProg",
                kind="Program",
                language="LAD",
                ladder_format="ndjson",
                rung_count=1,
                raw_ladder_payload=ndjson,
                sections=[LadderSection(name="Main", ladder_format="ndjson", rung_count=1, raw_payload=ndjson)],
            )
        ],
    )
    xml_text = export_plcopen_xml(proj_no_tasks)
    root = ET.fromstring(xml_text)
    ns = {"p": "http://www.plcopen.org/xml/tc6_0201", "x": "http://www.w3.org/1999/xhtml"}
    st_body = root.find(".//p:pou[@name='MainProg']/p:body/p:ST/x:p", ns)
    assert st_body is not None and st_body.text is not None
    assert "MotorOut := StartBtn;" in st_body.text
    res = root.find(".//p:resource[@name='Res0']", ns)
    assert res is not None
    task = res.find("p:task[@name='MainTask']", ns)
    assert task is not None
    inst = task.find("p:pouInstance[@name='MainProg']", ns)
    assert inst is not None and inst.attrib["typeName"] == "MainProg"

    proj_with_task = Smc2Project(
        solution_name="ScheduledDemo",
        programs=proj_no_tasks.programs,
        tasks=[TaskInfo(name="FastTask", programs=["MainProg"], details={"Period": "4000"})],
    )
    root2 = ET.fromstring(export_plcopen_xml(proj_with_task))
    fast_task = root2.find(".//p:resource[@name='Res0']/p:task[@name='FastTask']", ns)
    assert fast_task is not None
    assert fast_task.attrib["interval"] == "T#4000us"
