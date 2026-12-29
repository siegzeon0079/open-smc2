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


def test_xml_multi_pin_fb_absorbs_vars_orders_coil_and_renders_pin_stubs() -> None:
    import xml.etree.ElementTree as ET

    xml_payload = """<?xml version="1.0" encoding="utf-8"?>
<LadderDiagram xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <DiagramElement xsi:type="Rung">
    <Id>rung-1</Id>
    <RungNumber>3</RungNumber>
    <Comment>Relative Axis Move</Comment>
    <Elements>
      <DiagramElement xsi:type="Contact">
        <Id>elem-contact</Id>
        <ConnectionPoints>
          <ConnectionPoint>
            <Id>00000000-0000-0000-0000-000000000000</Id>
            <Edges>
              <ConnectionPointEdge>
                <Source><Id>elem-lrail</Id></Source>
                <Target xsi:nil="true" />
              </ConnectionPointEdge>
            </Edges>
            <IsInputConnection>true</IsInputConnection>
          </ConnectionPoint>
          <ConnectionPoint>
            <Id>00000000-0000-0000-0000-000000000000</Id>
            <Edges>
              <ConnectionPointEdge>
                <Source xsi:nil="true" />
                <Target xsi:type="FunctionConnectionPoint">
                  <Id>elem-fb</Id>
                  <IsInputConnection>true</IsInputConnection>
                  <DataType>BOOL</DataType>
                  <IsInOut>false</IsInOut>
                  <Name>Execute</Name>
                  <PowerPin>true</PowerPin>
                </Target>
              </ConnectionPointEdge>
            </Edges>
            <IsInputConnection>false</IsInputConnection>
          </ConnectionPoint>
        </ConnectionPoints>
        <Variable>StartMove</Variable>
      </DiagramElement>
      <DiagramElement xsi:type="Coil">
        <Id>elem-coil</Id>
        <ConnectionPoints>
          <ConnectionPoint>
            <Id>00000000-0000-0000-0000-000000000000</Id>
            <Edges>
              <ConnectionPointEdge>
                <Source xsi:type="FunctionConnectionPoint">
                  <Id>elem-fb</Id>
                  <IsInputConnection>false</IsInputConnection>
                  <DataType>BOOL</DataType>
                  <IsInOut>false</IsInOut>
                  <Name>Done</Name>
                  <PowerPin>true</PowerPin>
                </Source>
                <Target xsi:nil="true" />
              </ConnectionPointEdge>
            </Edges>
            <IsInputConnection>true</IsInputConnection>
          </ConnectionPoint>
          <ConnectionPoint>
            <Id>00000000-0000-0000-0000-000000000000</Id>
            <Edges>
              <ConnectionPointEdge>
                <Source xsi:nil="true" />
                <Target><Id>elem-rrail</Id></Target>
              </ConnectionPointEdge>
            </Edges>
            <IsInputConnection>false</IsInputConnection>
          </ConnectionPoint>
        </ConnectionPoints>
        <Variable>MoveComplete</Variable>
      </DiagramElement>
      <DiagramElement xsi:type="VariableElement">
        <Id>var-axis-in</Id>
        <ConnectionPoints>
          <ConnectionPoint>
            <Id>00000000-0000-0000-0000-000000000000</Id>
            <Edges>
              <ConnectionPointEdge>
                <Source xsi:nil="true" />
                <Target xsi:type="FunctionConnectionPoint">
                  <Id>elem-fb</Id>
                  <IsInputConnection>true</IsInputConnection>
                  <DataType>_sAXIS_REF</DataType>
                  <IsInOut>true</IsInOut>
                  <Name>Axis</Name>
                  <PowerPin>false</PowerPin>
                </Target>
              </ConnectionPointEdge>
            </Edges>
            <IsInputConnection>false</IsInputConnection>
          </ConnectionPoint>
        </ConnectionPoints>
        <Variable>Axis_Main</Variable>
      </DiagramElement>
      <DiagramElement xsi:type="VariableElement">
        <Id>var-dist</Id>
        <ConnectionPoints>
          <ConnectionPoint>
            <Id>00000000-0000-0000-0000-000000000000</Id>
            <Edges>
              <ConnectionPointEdge>
                <Source xsi:nil="true" />
                <Target xsi:type="FunctionConnectionPoint">
                  <Id>elem-fb</Id>
                  <IsInputConnection>true</IsInputConnection>
                  <DataType>LREAL</DataType>
                  <IsInOut>false</IsInOut>
                  <Name>Distance</Name>
                  <PowerPin>false</PowerPin>
                </Target>
              </ConnectionPointEdge>
            </Edges>
            <IsInputConnection>false</IsInputConnection>
          </ConnectionPoint>
        </ConnectionPoints>
        <Variable>LREAL#100000000.0</Variable>
      </DiagramElement>
      <DiagramElement xsi:type="VariableElement">
        <Id>var-vel</Id>
        <ConnectionPoints>
          <ConnectionPoint>
            <Id>00000000-0000-0000-0000-000000000000</Id>
            <Edges>
              <ConnectionPointEdge>
                <Source xsi:nil="true" />
                <Target xsi:type="FunctionConnectionPoint">
                  <Id>elem-fb</Id>
                  <IsInputConnection>true</IsInputConnection>
                  <DataType>LREAL</DataType>
                  <IsInOut>false</IsInOut>
                  <Name>Velocity</Name>
                  <PowerPin>false</PowerPin>
                </Target>
              </ConnectionPointEdge>
            </Edges>
            <IsInputConnection>false</IsInputConnection>
          </ConnectionPoint>
        </ConnectionPoints>
        <Variable>LREAL#500.0</Variable>
      </DiagramElement>
      <DiagramElement xsi:type="VariableElement">
        <Id>var-axis-out</Id>
        <ConnectionPoints>
          <ConnectionPoint>
            <Id>00000000-0000-0000-0000-000000000000</Id>
            <Edges>
              <ConnectionPointEdge>
                <Source xsi:type="FunctionConnectionPoint">
                  <Id>elem-fb</Id>
                  <IsInputConnection>false</IsInputConnection>
                  <DataType>_sAXIS_REF</DataType>
                  <IsInOut>true</IsInOut>
                  <Name>Axis</Name>
                  <PowerPin>false</PowerPin>
                </Source>
                <Target xsi:nil="true" />
              </ConnectionPointEdge>
            </Edges>
            <IsInputConnection>true</IsInputConnection>
          </ConnectionPoint>
        </ConnectionPoints>
        <Variable>Axis_Main</Variable>
      </DiagramElement>
      <DiagramElement xsi:type="VariableElement">
        <Id>var-busy</Id>
        <ConnectionPoints>
          <ConnectionPoint>
            <Id>00000000-0000-0000-0000-000000000000</Id>
            <Edges>
              <ConnectionPointEdge>
                <Source xsi:type="FunctionConnectionPoint">
                  <Id>elem-fb</Id>
                  <IsInputConnection>false</IsInputConnection>
                  <DataType>BOOL</DataType>
                  <IsInOut>false</IsInOut>
                  <Name>Busy</Name>
                  <PowerPin>false</PowerPin>
                </Source>
                <Target xsi:nil="true" />
              </ConnectionPointEdge>
            </Edges>
            <IsInputConnection>true</IsInputConnection>
          </ConnectionPoint>
        </ConnectionPoints>
        <Variable>MoveBusy</Variable>
      </DiagramElement>
      <DiagramElement xsi:type="VariableElement">
        <Id>var-err</Id>
        <ConnectionPoints>
          <ConnectionPoint>
            <Id>00000000-0000-0000-0000-000000000000</Id>
            <Edges>
              <ConnectionPointEdge>
                <Source xsi:type="FunctionConnectionPoint">
                  <Id>elem-fb</Id>
                  <IsInputConnection>false</IsInputConnection>
                  <DataType>BOOL</DataType>
                  <IsInOut>false</IsInOut>
                  <Name>Error</Name>
                  <PowerPin>false</PowerPin>
                </Source>
                <Target xsi:nil="true" />
              </ConnectionPointEdge>
            </Edges>
            <IsInputConnection>true</IsInputConnection>
          </ConnectionPoint>
        </ConnectionPoints>
        <Variable>MoveErr</Variable>
      </DiagramElement>
      <DiagramElement xsi:type="VariableElement">
        <Id>var-errid</Id>
        <ConnectionPoints>
          <ConnectionPoint>
            <Id>00000000-0000-0000-0000-000000000000</Id>
            <Edges>
              <ConnectionPointEdge>
                <Source xsi:type="FunctionConnectionPoint">
                  <Id>elem-fb</Id>
                  <IsInputConnection>false</IsInputConnection>
                  <DataType>WORD</DataType>
                  <IsInOut>false</IsInOut>
                  <Name>ErrorID</Name>
                  <PowerPin>false</PowerPin>
                </Source>
                <Target xsi:nil="true" />
              </ConnectionPointEdge>
            </Edges>
            <IsInputConnection>true</IsInputConnection>
          </ConnectionPoint>
        </ConnectionPoints>
        <Variable>MoveErrID</Variable>
      </DiagramElement>
      <DiagramElement xsi:type="FunctionBlockElement">
        <Id>elem-fb</Id>
        <ConnectionPoints>
          <ConnectionPoint xsi:nil="true"><Id>var-axis-in</Id></ConnectionPoint>
          <ConnectionPoint xsi:nil="true"><Id>elem-contact</Id></ConnectionPoint>
          <ConnectionPoint xsi:nil="true"><Id>var-dist</Id></ConnectionPoint>
          <ConnectionPoint xsi:nil="true"><Id>var-vel</Id></ConnectionPoint>
          <ConnectionPoint xsi:nil="true"><Id>var-axis-out</Id></ConnectionPoint>
          <ConnectionPoint xsi:nil="true"><Id>elem-coil</Id></ConnectionPoint>
          <ConnectionPoint xsi:nil="true"><Id>var-busy</Id></ConnectionPoint>
          <ConnectionPoint xsi:nil="true"><Id>var-err</Id></ConnectionPoint>
          <ConnectionPoint xsi:nil="true"><Id>var-errid</Id></ConnectionPoint>
        </ConnectionPoints>
        <Definition>MC_MoveRelative</Definition>
        <Name>MoveRel_1</Name>
      </DiagramElement>
      <DiagramElement xsi:type="LeftPowerRail">
        <Id>elem-lrail</Id>
      </DiagramElement>
      <DiagramElement xsi:type="RightPowerRail">
        <Id>elem-rrail</Id>
      </DiagramElement>
    </Elements>
  </DiagramElement>
</LadderDiagram>
"""
    rungs = parse_ladder(xml_payload, "xml")
    assert len(rungs) == 1
    rung = rungs[0]

    # All attached VariableElements are absorbed into FB pins and excluded from rung.nodes.
    assert [n.kind for n in rung.nodes] == ["contact", "fb", "coil"]
    contact, fb, coil = rung.nodes
    assert contact.x < fb.x < coil.x
    assert fb.name == "MC_MoveRelative"
    assert fb.var == "MoveRel_1"
    assert [(p.arg, p.var, p.direction) for p in fb.inputs] == [
        ("Axis", "Axis_Main", "inout"),
        ("Execute", "", "in"),
        ("Distance", "LREAL#100000000.0", "in"),
        ("Velocity", "LREAL#500.0", "in"),
    ]
    assert [(p.arg, p.var, p.direction) for p in fb.outputs] == [
        ("Axis", "Axis_Main", "inout"),
        ("Done", "", "out"),
        ("Busy", "MoveBusy", "out"),
        ("Error", "MoveErr", "out"),
        ("ErrorID", "MoveErrID", "out"),
    ]
    assert any(p.arg == "Execute" and p.is_power_flow for p in fb.inputs)
    assert any(p.arg == "Done" and p.is_power_flow for p in fb.outputs)

    for mode in ("lad", "fbd"):
        svg = render_rung_svg(rung, mode=mode)
        root = ET.fromstring(svg)
        vb = [float(v) for v in root.attrib["viewBox"].split()]
        vb_w, vb_h = vb[2], vb[3]

        texts = [el for el in root.iter() if el.tag.endswith("}text") and el.text]
        text_vals = {el.text for el in texts}
        for expected in (
            "MC_MoveRelative",
            "MoveRel_1",
            "Axis",
            "Execute",
            "Distance",
            "Velocity",
            "Done",
            "Busy",
            "Error",
            "ErrorID",
            "Axis_Main",
            "LREAL#100000000.0",
            "LREAL#500.0",
            "MoveBusy",
            "MoveErr",
            "MoveErrID",
            "StartMove",
            "MoveComplete",
        ):
            assert expected in text_vals

        fb_rect = next(
            el for el in root.iter()
            if el.tag.endswith("}rect")
            and float(el.attrib.get("height", "0")) >= 50
            and float(el.attrib.get("width", "0")) < vb_w
            and el.attrib.get("stroke")
        )
        bx = float(fb_rect.attrib["x"])
        by = float(fb_rect.attrib["y"])
        bw = float(fb_rect.attrib["width"])
        bh = float(fb_rect.attrib["height"])
        # Tall FB box fits strictly inside viewBox height with bottom padding.
        assert by + bh + 10 <= vb_h

        # External input var sits strictly left of FB box; external output var sits strictly right.
        dist_el = next(el for el in texts if el.text == "LREAL#100000000.0")
        errid_el = next(el for el in texts if el.text == "MoveErrID")
        assert float(dist_el.attrib["x"]) < bx
        assert float(errid_el.attrib["x"]) > bx + bw

        if mode == "lad":
            # Power bus must not cross through the FB box interior.
            for ln in root.iter():
                if not ln.tag.endswith("}line"):
                    continue
                y1, y2 = float(ln.attrib["y1"]), float(ln.attrib["y2"])
                if y1 != y2 or abs(y1 - (by + 20)) < 0.5:
                    continue
                x1, x2 = sorted((float(ln.attrib["x1"]), float(ln.attrib["x2"])))
                assert not (by < y1 < by + bh and x1 < bx and x2 > bx + bw)


def test_xml_standalone_variable_element_preserved() -> None:
    xml_payload = """<?xml version="1.0" encoding="utf-8"?>
<LadderDiagram xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <DiagramElement xsi:type="Rung">
    <Id>r-standalone</Id>
    <RungNumber>0</RungNumber>
    <Elements>
      <DiagramElement xsi:type="Contact">
        <Id>c-1</Id>
        <Variable>EnableFlag</Variable>
      </DiagramElement>
      <DiagramElement xsi:type="VariableElement">
        <Id>v-standalone</Id>
        <Variable>StandaloneTag</Variable>
      </DiagramElement>
      <DiagramElement xsi:type="Coil">
        <Id>o-1</Id>
        <Variable>OutFlag</Variable>
      </DiagramElement>
    </Elements>
  </DiagramElement>
</LadderDiagram>
"""
    rungs = parse_ladder(xml_payload, "xml")
    assert len(rungs) == 1
    assert [n.kind for n in rungs[0].nodes] == ["contact", "var", "coil"]
    assert rungs[0].nodes[1].var == "StandaloneTag"


def test_power_flow_pins_align_row0_without_synthetic_en_eno() -> None:
    import xml.etree.ElementTree as ET

    from open_smc2.ladder_ast import LadderNode, LadderPin, LadderRung
    from open_smc2.ladder_svg import _normalize_en_eno_pins, _normalize_pin_rows

    mc_power = LadderNode(
        kind="fb",
        x=1,
        y=0,
        name="MC_Power",
        var="ServoPower_1",
        inputs=[
            LadderPin(arg="Axis", var="Axis_1", direction="inout", is_power_flow=False),
            LadderPin(arg="Enable", var="PowerCmd", direction="in", is_power_flow=True),
        ],
        outputs=[
            LadderPin(arg="Axis", var="Axis_1", direction="inout", is_power_flow=False),
            LadderPin(arg="Status", var="PowerOk", direction="out", is_power_flow=True),
            LadderPin(arg="Busy", var="PowerBusy", direction="out", is_power_flow=False),
        ],
    )
    mc_home = LadderNode(
        kind="fb",
        x=1,
        y=0,
        name="MC_Home",
        var="ServoHome_1",
        inputs=[
            LadderPin(arg="Axis", var="Axis_1", direction="inout", is_power_flow=False),
            LadderPin(arg="Execute", var="", direction="in", is_power_flow=True),
            LadderPin(arg="Position", var="LREAL#0.0", direction="in", is_power_flow=False),
        ],
        outputs=[
            LadderPin(arg="Axis", var="Axis_1", direction="inout", is_power_flow=False),
            LadderPin(arg="Done", var="", direction="out", is_power_flow=True),
            LadderPin(arg="Error", var="HomeErr", direction="out", is_power_flow=False),
        ],
    )
    plain_fb = LadderNode(
        kind="fb",
        x=1,
        y=0,
        name="CustomScale",
        var="Scale_1",
        inputs=[LadderPin(arg="InVal", var="Raw", direction="in", is_power_flow=False)],
        outputs=[LadderPin(arg="OutVal", var="Scaled", direction="out", is_power_flow=False)],
    )

    # Normalization places real power-flow pins on row 0 without prepending EN/ENO.
    assert _normalize_en_eno_pins(mc_power) == (["Enable", "Axis"], ["Status", "Axis", "Busy"])
    assert _normalize_en_eno_pins(mc_home) == (["Execute", "Axis", "Position"], ["Done", "Axis", "Error"])
    assert _normalize_en_eno_pins(plain_fb) == (["EN", "InVal"], ["ENO", "OutVal"])

    in_p, out_p = _normalize_pin_rows(mc_power)
    assert in_p[0].arg == "Enable" and out_p[0].arg == "Status"

    for fb_node, in_pf, out_pf, suppressed_vars in (
        (mc_power, "Enable", "Status", ("PowerCmd", "PowerOk")),
        (mc_home, "Execute", "Done", ()),
    ):
        rung = LadderRung(
            number=0,
            comment=f"{fb_node.name} alignment",
            nodes=[
                LadderNode(kind="contact", x=0, y=0, var="StartCond"),
                fb_node,
                LadderNode(kind="coil", x=2, y=0, var="OutCoil"),
            ],
        )
        for mode in ("lad", "fbd"):
            svg = render_rung_svg(rung, mode=mode)
            root = ET.fromstring(svg)
            texts = [el for el in root.iter() if el.tag.endswith("}text") and el.text]
            text_vals = {el.text for el in texts}
            assert "EN" not in text_vals
            assert "ENO" not in text_vals
            assert in_pf in text_vals
            assert out_pf in text_vals
            # Row-0 power-flow pins must not draw external pin.var text on top of the power bus.
            for svar in suppressed_vars:
                assert svar not in text_vals

            vb_w = float(root.attrib["viewBox"].split()[2])
            fb_rect = next(
                el for el in root.iter()
                if el.tag.endswith("}rect")
                and float(el.attrib.get("height", "0")) >= 50
                and float(el.attrib.get("width", "0")) < vb_w
                and el.attrib.get("stroke")
            )
            by = float(fb_rect.attrib["y"])
            expected_row0_y = by + 20 + 13  # _FB_HDR_H + 13
            in_el = next(el for el in texts if el.text == in_pf)
            out_el = next(el for el in texts if el.text == out_pf)
            assert abs(float(in_el.attrib["y"]) - expected_row0_y) < 0.01
            assert abs(float(out_el.attrib["y"]) - expected_row0_y) < 0.01

    # Plain FB without power-flow pins still gets synthetic EN/ENO on row 0.
    plain_rung = LadderRung(
        number=1,
        nodes=[
            LadderNode(kind="contact", x=0, y=0, var="RunFlag"),
            plain_fb,
            LadderNode(kind="coil", x=2, y=0, var="DoneFlag"),
        ],
    )
    plain_svg = render_rung_svg(plain_rung, mode="lad")
    plain_root = ET.fromstring(plain_svg)
    plain_texts = {el.text for el in plain_root.iter() if el.tag.endswith("}text") and el.text}
    assert "EN" in plain_texts
    assert "ENO" in plain_texts


def test_xml_power_flow_flag_inferred_by_name_and_wiring() -> None:
    xml_payload = """<?xml version="1.0" encoding="utf-8"?>
<LadderDiagram xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <DiagramElement xsi:type="Rung">
    <Id>r-pf</Id>
    <RungNumber>0</RungNumber>
    <Elements>
      <DiagramElement xsi:type="Contact">
        <Id>c-in</Id>
        <ConnectionPoints>
          <ConnectionPoint>
            <Id>00000000-0000-0000-0000-000000000000</Id>
            <Edges>
              <ConnectionPointEdge>
                <Source xsi:nil="true" />
                <Target xsi:type="FunctionConnectionPoint">
                  <Id>fb-custom</Id>
                  <IsInputConnection>true</IsInputConnection>
                  <DataType>BOOL</DataType>
                  <Name>Trigger</Name>
                  <PowerPin>false</PowerPin>
                </Target>
              </ConnectionPointEdge>
            </Edges>
          </ConnectionPoint>
        </ConnectionPoints>
        <Variable>StartBtn</Variable>
      </DiagramElement>
      <DiagramElement xsi:type="Coil">
        <Id>o-out</Id>
        <ConnectionPoints>
          <ConnectionPoint>
            <Id>00000000-0000-0000-0000-000000000000</Id>
            <Edges>
              <ConnectionPointEdge>
                <Source xsi:type="FunctionConnectionPoint">
                  <Id>fb-custom</Id>
                  <IsInputConnection>false</IsInputConnection>
                  <DataType>BOOL</DataType>
                  <Name>Status</Name>
                  <PowerPin>false</PowerPin>
                </Source>
                <Target xsi:nil="true" />
              </ConnectionPointEdge>
            </Edges>
          </ConnectionPoint>
        </ConnectionPoints>
        <Variable>OkLamp</Variable>
      </DiagramElement>
      <DiagramElement xsi:type="FunctionBlockElement">
        <Id>fb-custom</Id>
        <Definition>MC_Custom</Definition>
        <Name>Custom_1</Name>
      </DiagramElement>
    </Elements>
  </DiagramElement>
</LadderDiagram>
"""
    rungs = parse_ladder(xml_payload, "xml")
    fb = next(n for n in rungs[0].nodes if n.kind == "fb")
    assert any(p.arg == "Trigger" and p.is_power_flow for p in fb.inputs)
    assert any(p.arg == "Status" and p.is_power_flow for p in fb.outputs)
