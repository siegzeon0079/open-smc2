"""Synthetic unit tests for conditional bilingual inferred SFC SVG renderer."""

from __future__ import annotations

import re

from open_smc2.html_dossier import render_html_dossier
from open_smc2.project import PouInfo, Smc2Project
from open_smc2.sfc_svg import extract_sfc_model, render_pou_sfc_svg, render_sfc_svg


def _extract_viewbox_width(svg: str) -> int:
    match = re.search(r'viewBox="0 0 (\d+) (\d+)"', svg)
    assert match is not None, "Missing viewBox attribute"
    return int(match.group(1))


def test_st_case_state_machine_extraction_and_render() -> None:
    st_src = """
    (* Sample state machine *)
    CASE iState OF
        0:
            bValve := FALSE;
            IF bStart THEN
                iState := 10;
            END_IF;
        10:
            bValve := TRUE;
            IF bSensorDone THEN
                iState := 20;
            END_IF;
        20:
            bValve := FALSE;
            bDoneLamp := TRUE;
            iState := 0;
    END_CASE;
    """
    pou = PouInfo(name="AutoCycle", kind="Program", language="ST", st_source=st_src)
    model = extract_sfc_model(pou, lang="en")
    assert model is not None
    assert model.initial_step == "S0"
    assert [s.id for s in model.steps] == ["S0", "S1", "S2", "S3"]
    assert [s.label for s in model.steps[1:]] == ["0", "10", "20"]
    assert any(tr.condition == "bStart" for tr in model.transitions)
    assert any(tr.condition == "bSensorDone" for tr in model.transitions)
    assert any(act.target == "bValve" for act in model.actions)

    svg_en = render_sfc_svg(model, lang="en")
    assert svg_en.startswith("<svg")
    assert "SFC (Inferred)" in svg_en
    assert "Derived sequential inference (CASE/latches/timers); not native Sysmac SFC" in svg_en
    assert "S0 · Initial step" in svg_en
    assert "loop / complete" in svg_en
    assert "SFC (Inferred) / SFC (Inferido)" not in svg_en
    assert 'data-en="SFC (Inferred)"' in svg_en
    assert 'data-es="SFC (Inferido)"' in svg_en
    assert 'data-en="S0 · Initial step"' in svg_en
    assert 'data-es="S0 · Paso inicial"' in svg_en
    assert 'data-en="loop / complete"' in svg_en
    assert 'data-es="bucle / completo"' in svg_en

    svg_es = render_sfc_svg(model, lang="es")
    assert "SFC (Inferido)" in svg_es
    assert (
        "Inferencia secuencial derivada (CASE/enclavamientos/temporizadores); "
        "no es SFC nativo de Sysmac"
    ) in svg_es
    assert "S0 · Paso inicial" in svg_es
    assert "bucle / completo" in svg_es
    assert "SFC (Inferred) / SFC (Inferido)" not in svg_es


def test_ladder_set_reset_latch_chain_extraction() -> None:
    xml_payload = """<?xml version="1.0" encoding="utf-8"?>
<LadderDiagram xmlns:i="http://www.w3.org/2001/XMLSchema-instance">
  <DiagramElement i:type="Rung">
    <Id>r1</Id>
    <RungNumber>0</RungNumber>
    <Comment>Step 1 latch</Comment>
    <Elements>
      <DiagramElement i:type="Contact">
        <Id>c1</Id>
        <Variable>bStart</Variable>
      </DiagramElement>
      <DiagramElement i:type="Coil">
        <Id>o1</Id>
        <Variable>bStep1</Variable>
        <Set>true</Set>
      </DiagramElement>
    </Elements>
  </DiagramElement>
  <DiagramElement i:type="Rung">
    <Id>r2</Id>
    <RungNumber>1</RungNumber>
    <Comment>Step 2 latch</Comment>
    <Elements>
      <DiagramElement i:type="Contact">
        <Id>c2</Id>
        <Variable>bStep1</Variable>
      </DiagramElement>
      <DiagramElement i:type="Coil">
        <Id>o2</Id>
        <Variable>bStep2</Variable>
        <Set>true</Set>
      </DiagramElement>
      <DiagramElement i:type="Coil">
        <Id>o3</Id>
        <Variable>bStep1</Variable>
        <Reset>true</Reset>
      </DiagramElement>
    </Elements>
  </DiagramElement>
  <DiagramElement i:type="Rung">
    <Id>r3</Id>
    <RungNumber>2</RungNumber>
    <Comment>Reset step 2</Comment>
    <Elements>
      <DiagramElement i:type="Contact">
        <Id>c3</Id>
        <Variable>bStop</Variable>
      </DiagramElement>
      <DiagramElement i:type="Coil">
        <Id>o4</Id>
        <Variable>bStep2</Variable>
        <Reset>true</Reset>
      </DiagramElement>
    </Elements>
  </DiagramElement>
</LadderDiagram>
"""
    pou = PouInfo(
        name="LatchSeq",
        kind="Program",
        language="LAD",
        ladder_format="xml",
        rung_count=3,
        raw_ladder_payload=xml_payload,
    )
    model = extract_sfc_model(pou, lang="en")
    assert model is not None
    assert [s.label for s in model.steps[1:]] == ["bStep1", "bStep2"]
    assert any(tr.condition == "bStart" for tr in model.transitions)
    assert any(act.kind == "S" and act.target == "bStep1" for act in model.actions)
    assert any(act.kind == "S" and act.target == "bStep2" for act in model.actions)


def test_ladder_chained_timers_extraction() -> None:
    ndjson_payload = (
        '{"CLs":[{"__type":"LD","Var":"bEnable","X":0,"Y":0},'
        '{"__type":"FB","Name":"TON","X":1,"Y":0,"Out":[{"Arg":"Q","Var":"T_Stage1.Q"}]}]}\n'
        '{"CLs":[{"__type":"LD","Var":"T_Stage1.Q","X":0,"Y":0},'
        '{"__type":"FB","Name":"TON","X":1,"Y":0,"Out":[{"Arg":"Q","Var":"T_Stage2.Q"}]},'
        '{"__type":"ST","Var":"bDone","X":2,"Y":0}]}'
    )
    pou = PouInfo(
        name="TimerSeq",
        kind="Program",
        language="LAD",
        ladder_format="ndjson",
        rung_count=2,
        raw_ladder_payload=ndjson_payload,
    )
    model = extract_sfc_model(pou, lang="en")
    assert model is not None
    assert [s.label for s in model.steps[1:]] == ["T_Stage1", "T_Stage2"]


def test_non_sequential_pous_return_none() -> None:
    simple_st = PouInfo(
        name="SimpleMath",
        kind="Program",
        language="ST",
        st_source="yValue := xInput * 2 + 1;",
    )
    assert extract_sfc_model(simple_st) is None
    assert render_pou_sfc_svg(simple_st) is None

    simple_lad = """<?xml version="1.0" encoding="utf-8"?>
<LadderDiagram xmlns:i="http://www.w3.org/2001/XMLSchema-instance">
  <DiagramElement i:type="Rung">
    <Id>r1</Id>
    <RungNumber>0</RungNumber>
    <Elements>
      <DiagramElement i:type="Contact">
        <Id>c1</Id>
        <Variable>bStart</Variable>
      </DiagramElement>
      <DiagramElement i:type="Coil">
        <Id>o1</Id>
        <Variable>bMotor</Variable>
      </DiagramElement>
    </Elements>
  </DiagramElement>
</LadderDiagram>
"""
    lad_pou = PouInfo(
        name="SimpleMotor",
        kind="Program",
        language="LAD",
        ladder_format="xml",
        rung_count=1,
        raw_ladder_payload=simple_lad,
    )
    assert extract_sfc_model(lad_pou) is None

    # Unconnected timers must also return None
    unconnected_timers = (
        '{"CLs":[{"__type":"LD","Var":"bIn1","X":0,"Y":0},'
        '{"__type":"FB","Name":"TON","X":1,"Y":0,"Out":[{"Arg":"Q","Var":"T1.Q"}]}]}\n'
        '{"CLs":[{"__type":"LD","Var":"bIn2","X":0,"Y":0},'
        '{"__type":"FB","Name":"TON","X":1,"Y":0,"Out":[{"Arg":"Q","Var":"T2.Q"}]}]}'
    )
    unconn_pou = PouInfo(
        name="IndependentTimers",
        kind="Program",
        language="LAD",
        ladder_format="ndjson",
        rung_count=2,
        raw_ladder_payload=unconnected_timers,
    )
    assert extract_sfc_model(unconn_pou) is None


def test_s0_inner_border_padding_and_long_label_viewbox_expansion() -> None:
    short_st = """
    CASE iStep OF
        0: iStep := 1;
        1: iStep := 0;
    END_CASE;
    """
    short_pou = PouInfo(name="ShortSeq", kind="Program", language="ST", st_source=short_st)
    short_model = extract_sfc_model(short_pou, lang="en")
    assert short_model is not None
    short_svg = render_sfc_svg(short_model, lang="en")

    # Verify outer step rect is even width and inner double border has >= 14px horizontal padding
    outer_match = re.search(r'<rect x="(\d+)" y="(\d+)" width="(\d+)" height="58"', short_svg)
    inner_match = re.search(r'<rect x="(\d+)" y="(\d+)" width="(\d+)" height="48"', short_svg)
    assert outer_match is not None
    assert inner_match is not None
    step_w = int(outer_match.group(3))
    inner_w = int(inner_match.group(3))
    assert step_w % 2 == 0
    assert inner_w == step_w - 10
    # S0 · Initial step / S0 · Paso inicial (17 chars * 9 = 153px) -> >= 14px padding on each side
    longest_s0_chars = max(len("S0 · Initial step"), len("S0 · Paso inicial"))
    assert step_w >= longest_s0_chars * 9 + 36
    assert (inner_w - longest_s0_chars * 9) / 2 >= 14

    short_vb_w = _extract_viewbox_width(short_svg)

    long_st = """
    CASE eMachineState OF
        State_WaitingForOperatorConfirmation:
            bVeryLongConveyorOutputReadyFlag := TRUE;
            eMachineState := State_ExecutingHighSpeedTransferSequence;
        State_ExecutingHighSpeedTransferSequence:
            bVeryLongConveyorOutputReadyFlag := FALSE;
            eMachineState := State_WaitingForOperatorConfirmation;
    END_CASE;
    """
    long_pou = PouInfo(name="LongSeq", kind="Program", language="ST", st_source=long_st)
    long_model = extract_sfc_model(long_pou, lang="en")
    assert long_model is not None
    long_svg = render_sfc_svg(long_model, lang="en")
    long_vb_w = _extract_viewbox_width(long_svg)
    assert long_vb_w > short_vb_w
    assert long_vb_w > 760


def test_html_dossier_conditionally_wires_sfc_toggle_and_lang_handler() -> None:
    seq_pou = PouInfo(
        name="SeqPou",
        kind="Program",
        language="ST",
        st_source="CASE s OF\n 0: s := 1;\n 1: s := 0;\nEND_CASE;",
    )
    plain_pou = PouInfo(
        name="PlainPou",
        kind="Program",
        language="ST",
        st_source="a := b;",
    )
    proj = Smc2Project(solution_name="SfcTest", programs=[seq_pou, plain_pou])

    html_en = render_html_dossier(proj, lang="en")
    assert 'data-lad-mode="sfc"' in html_en
    assert "sfc-svg" in html_en
    assert "setDossierLang" in html_en
    assert "applyDossierLang" in html_en
    assert html_en.count('data-lad-mode="sfc"') == 1
