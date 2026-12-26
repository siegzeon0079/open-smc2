from __future__ import annotations

import io
import json
import zipfile

from open_smc2 import (
    load_smc2,
    parse_ladder,
    parse_pou_ladder,
    render_html_dossier,
    render_rung_svg,
    render_section_svgs,
)


def _make_zip_bytes(entries: dict[str, bytes | str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, content in entries.items():
            data = content.encode("utf-8") if isinstance(content, str) else content
            zf.writestr(name, data)
    return buf.getvalue()


def test_parse_classic_xml_ladder_and_render_svgs() -> None:
    xml_payload = """<?xml version="1.0" encoding="utf-8"?>
<LadderDiagram xmlns:i="http://www.w3.org/2001/XMLSchema-instance">
  <DiagramElement i:type="Rung">
    <Id>r1</Id>
    <RungNumber>0</RungNumber>
    <Comment>Start &amp; latch</Comment>
    <Elements>
      <DiagramElement i:type="Contact">
        <Id>c1</Id>
        <Variable>StartBtn</Variable>
        <NormallyClosed>false</NormallyClosed>
        <PositiveTransitionSensing>false</PositiveTransitionSensing>
        <NegativeTransitionSensing>false</NegativeTransitionSensing>
      </DiagramElement>
      <DiagramElement i:type="FunctionBlockElement">
        <Id>fb1</Id>
        <Name>TON_Delay</Name>
        <Definition>TON</Definition>
      </DiagramElement>
      <DiagramElement i:type="Coil">
        <Id>o1</Id>
        <Variable>MotorRun</Variable>
        <Negated>false</Negated>
        <Set>true</Set>
        <Reset>false</Reset>
      </DiagramElement>
    </Elements>
  </DiagramElement>
</LadderDiagram>
"""
    rungs = parse_ladder(xml_payload, "xml")
    assert len(rungs) == 1
    rung = rungs[0]
    assert rung.number == 0
    assert rung.comment == "Start & latch"
    assert [n.kind for n in rung.nodes] == ["contact", "fb", "coil"]
    assert rung.nodes[2].set_coil is True

    lad_svg = render_rung_svg(rung, mode="lad")
    fbd_svg = render_rung_svg(rung, mode="fbd")
    assert lad_svg.startswith("<svg")
    assert "StartBtn" in lad_svg
    assert "TON_Delay" in lad_svg
    assert "<path " in lad_svg
    assert ">S<" in lad_svg
    assert "--svg-sym-accent" in lad_svg
    assert "--svg-box-stroke" in lad_svg
    assert ">LAD<" in lad_svg
    assert "EN" in lad_svg
    assert "ENO" in lad_svg
    assert fbd_svg.startswith("<svg")
    assert "TON_Delay" in fbd_svg
    assert ">FBD<" in fbd_svg
    assert "EN" in fbd_svg
    assert "ENO" in fbd_svg


def test_parse_ndjson_ladder_all_node_types_and_escaping() -> None:
    ndjson_payload = "\n".join(
        [
            json.dumps(
                {
                    "CLs": [
                        {"__type": "LD", "Var": "A<1>", "X": 0, "Y": 0, "Not": True},
                        {"__type": "HL", "X": 1, "Y": 0},
                        {
                            "__type": "F",
                            "Name": "ADD",
                            "X": 2,
                            "Y": 0,
                            "In": [{"__type": "PF", "Arg": "EN"}, {"__type": "PRM", "Arg": "In1", "Var": "X"}],
                            "Out": [{"__type": "PF", "Arg": "ENO"}],
                        },
                        {
                            "__type": "FB",
                            "Name": "Timer_0",
                            "X": 3,
                            "Y": 0,
                            "In": [{"__type": "PF", "Arg": "EN"}],
                            "Out": [{"__type": "PF", "Arg": "ENO"}],
                        },
                        {"__type": "IST", "Code": "Y := X & Z;", "X": 4, "Y": 0},
                        {"__type": "ST", "Var": "OutFlag", "X": 5, "Y": 0, "RS": True},
                    ],
                    "VLs": [{"X": 1, "Y1": 0, "Y2": 1}],
                    "CMT": "All types & <escape>",
                }
            ),
            "{bad json line skipped safely",
        ]
    )

    rungs = parse_ladder(ndjson_payload, "ndjson")
    assert len(rungs) == 1
    rung = rungs[0]
    assert rung.comment == "All types & <escape>"
    assert len(rung.branches) == 1
    assert [n.kind for n in rung.nodes] == ["contact", "wire", "fn", "fb", "ist", "coil"]

    lad_svgs = render_section_svgs(rungs, mode="lad")
    fbd_svgs = render_section_svgs(rungs, mode="fbd")
    assert len(lad_svgs) == 1 and lad_svgs[0].startswith("<svg")
    assert len(fbd_svgs) == 1 and fbd_svgs[0].startswith("<svg")
    assert "A&lt;1&gt;" in lad_svgs[0]
    assert "Y := X &amp; Z;" in lad_svgs[0]
    assert "<path " in lad_svgs[0]
    assert ">R<" in lad_svgs[0]
    assert "A&lt;1&gt;" in fbd_svgs[0]


def test_multisection_program_and_html_dossier_svgs() -> None:
    root = "20000000-0000-0000-0000-000000000001"
    prog_id = "20000000-0000-0000-0000-000000000010"
    sec1_id = "20000000-0000-0000-0000-000000000011"
    sec2_id = "20000000-0000-0000-0000-000000000012"

    manifest = f"""<?xml version="1.0" encoding="utf-8"?>
<Manifest manifestSchemaVersion="1" modelSchemaVersion="1">
  <Solution solutionName="MultiSecDemo" id="{root}" solutionSchemaVersion="2">
    <ApplicationFeatures>
      <ApplicationFeature name="SetUnit NX1P2-1040DT1 Ver. 1.60" />
    </ApplicationFeatures>
  </Solution>
</Manifest>
"""
    oem = f"""<?xml version="1.0" encoding="utf-8"?>
<sysmac schemaVersion="1">
  <Entity type="Solution" subtype="" id="{root}" name="MultiSecDemo">
    <ChildEntities>
      <Entity type="Program" subtype="MultipartLadder" id="{prog_id}" name="MultiProg">
        <ChildEntities>
          <Entity type="PouBody" subtype="Ladder" id="{sec1_id}" name="Section_Init" />
          <Entity type="PouBody" subtype="Ladder" id="{sec2_id}" name="Section_Run" />
        </ChildEntities>
      </Entity>
    </ChildEntities>
  </Entity>
</sysmac>
"""
    sec1 = json.dumps({"CLs": [{"__type": "LD", "Var": "InitReq"}, {"__type": "ST", "Var": "InitDone", "X": 1}], "CMT": "Init"})
    sec2 = json.dumps({"CLs": [{"__type": "LD", "Var": "InitDone"}, {"__type": "ST", "Var": "RunCmd", "X": 1}], "CMT": "Run"})

    raw = _make_zip_bytes(
        {
            f"{root}/{root}.manifest": manifest,
            f"{root}/{root}.oem": oem,
            f"{root}/{sec1_id}.xml": sec1,
            f"{root}/{sec2_id}.xml": sec2,
        }
    )

    proj = load_smc2(raw)
    assert len(proj.programs) == 1
    prog = proj.programs[0]
    assert prog.rung_count == 2
    assert [s.name for s in prog.sections] == ["Section_Init", "Section_Run"]

    parsed_secs = parse_pou_ladder(prog)
    assert [name for name, _ in parsed_secs] == ["Section_Init", "Section_Run"]

    html_out = render_html_dossier(proj, lang="en")
    assert "Section_Init" in html_out
    assert "Section_Run" in html_out
    assert 'data-view="lad"' in html_out
    assert 'data-view="fbd"' in html_out
    assert "ladder-svg ladder-lad" in html_out
    assert "ladder-svg ladder-fbd" in html_out


def test_long_fb_pins_and_coil_label_dynamic_widths() -> None:
    import xml.etree.ElementTree as ET

    from open_smc2.ladder_ast import LadderNode, LadderPin, LadderRung

    long_fb_rung = LadderRung(
        number=1,
        comment="Long pin clearance test",
        nodes=[
            LadderNode(kind="contact", x=0, y=0, var="StartCycleRequest"),
            LadderNode(
                kind="fb",
                x=1,
                y=0,
                name="EtherNetIpClient",
                var="ClientInst_Main",
                inputs=[
                    LadderPin(arg="EN"),
                    LadderPin(arg="TargetIpAddress"),
                    LadderPin(arg="NodeTimeoutMs"),
                ],
                outputs=[
                    LadderPin(arg="ENO"),
                    LadderPin(arg="RequestCycleComplete"),
                    LadderPin(arg="ResponseErrorCode"),
                ],
            ),
            LadderNode(kind="coil", x=2, y=0, var="Conveyor_Infeed_Latch_Complete_1"),
        ],
    )

    for mode in ("lad", "fbd"):
        svg = render_rung_svg(long_fb_rung, mode=mode)
        root = ET.fromstring(svg)
        vb_w = float(root.attrib["viewBox"].split()[2])
        assert vb_w >= 960

        # FB box widens beyond the old default (98px / 108px)
        fb_rect = next(
            el for el in root.iter()
            if el.tag.endswith("}rect") and float(el.attrib.get("height", "0")) >= 50
        )
        fb_w = float(fb_rect.attrib["width"])
        assert fb_w > 280

        # Left input pin and right output pin have clear horizontal clearance
        texts = [el for el in root.iter() if el.tag.endswith("}text") and el.text]
        in_el = next(el for el in texts if el.text == "TargetIpAddress")
        out_el = next(el for el in texts if el.text == "RequestCycleComplete")
        in_right = float(in_el.attrib["x"]) + len(in_el.text) * 7.5
        out_left = float(out_el.attrib["x"]) - len(out_el.text) * 7.5
        assert out_left - in_right >= 16

        # Long 32-character coil label stays strictly inside [0, viewBox width]
        coil_el = next(el for el in texts if el.text == "Conveyor_Infeed_Latch_Complete_1")
        coil_cx = float(coil_el.attrib["x"])
        coil_half = len(coil_el.text) * 7.2 / 2.0
        assert coil_cx - coil_half >= 0
        assert coil_cx + coil_half <= vb_w


def test_fbd_stacked_long_coils_clear_fb_box_and_each_other() -> None:
    import xml.etree.ElementTree as ET

    from open_smc2.ladder_ast import LadderNode, LadderPin, LadderRung

    rung = LadderRung(
        number=2,
        comment="Stacked long FBD coils",
        nodes=[
            LadderNode(kind="contact", x=0, y=0, var="CycleStartCmd"),
            LadderNode(
                kind="fb",
                x=1,
                y=0,
                name="MC_MoveAbsolute",
                var="AxisMove_Inst",
                inputs=[LadderPin(arg="EN"), LadderPin(arg="Execute")],
                outputs=[LadderPin(arg="ENO"), LadderPin(arg="Done")],
            ),
            LadderNode(kind="coil", x=2, y=0, var="Conveyor_Outfeed_Lift_Enable_Cmd_A"),
            LadderNode(kind="coil", x=2, y=1, var="Conveyor_Outfeed_Lift_Enable_Cmd_B"),
        ],
    )
    svg = render_rung_svg(rung, mode="fbd")
    root = ET.fromstring(svg)
    texts = [el for el in root.iter() if el.tag.endswith("}text") and el.text]

    vb_w = float(root.attrib["viewBox"].split()[2])
    fb_rect = next(
        el for el in root.iter()
        if el.tag.endswith("}rect")
        and float(el.attrib.get("height", "0")) >= 50
        and float(el.attrib.get("width", "0")) < vb_w
    )
    fb_right = float(fb_rect.attrib["x"]) + float(fb_rect.attrib["width"])

    coil_a_txt = next(el for el in texts if el.text == "Conveyor_Outfeed_Lift_Enable_Cmd_A")
    coil_b_txt = next(el for el in texts if el.text == "Conveyor_Outfeed_Lift_Enable_Cmd_B")
    coil_half = len(coil_a_txt.text) * 7.2 / 2.0
    coil_a_left = float(coil_a_txt.attrib["x"]) - coil_half
    assert coil_a_left > fb_right

    coil_rects = [
        el for el in root.iter()
        if el.tag.endswith("}rect") and float(el.attrib.get("width", "0")) == 54.0
    ]
    assert len(coil_rects) == 2
    ys = sorted(float(r.attrib["y"]) for r in coil_rects)
    assert ys[1] - ys[0] >= 30.0 + 26.0
    assert float(coil_b_txt.attrib["y"]) > ys[0] + 30.0
