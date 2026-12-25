"""Dual-format (classic XML & modern NDJSON) Ladder AST parser for open-smc2."""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass, field
from typing import Any

from .project import PouInfo

_BOOL_TRUE = frozenset({"1", "true", "yes"})


def _local_tag(tag: str) -> str:
    if tag.startswith("{"):
        idx = tag.find("}")
        if idx != -1:
            return tag[idx + 1 :]
    return tag


def _elem_type_attr(elem: ET.Element) -> str:
    for key, val in elem.attrib.items():
        if key == "type" or key.endswith("}type") or key.endswith(":type"):
            return val
    return ""


def _child_text(elem: ET.Element, tag_name: str, default: str = "") -> str:
    for child in elem:
        if _local_tag(child.tag) == tag_name:
            return (child.text or "").strip()
    return default


def _child_bool(elem: ET.Element, tag_name: str) -> bool:
    return _child_text(elem, tag_name).lower() in _BOOL_TRUE


@dataclass
class LadderPin:
    arg: str = ""
    var: str = ""
    direction: str = "in"
    pin_type: str = ""
    is_power_flow: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class LadderNode:
    kind: str  # "contact", "coil", "fb", "fn", "var", "ist", "wire"
    var: str = ""
    name: str = ""
    x: int = 0
    y: int = 0
    negated: bool = False
    set_coil: bool = False
    reset_coil: bool = False
    rising_edge: bool = False
    falling_edge: bool = False
    code: str = ""
    inputs: list[LadderPin] = field(default_factory=list)
    outputs: list[LadderPin] = field(default_factory=list)
    node_id: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class LadderBranch:
    x1: int = 0
    y1: int = 0
    x2: int = 0
    y2: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class LadderRung:
    number: int = 0
    comment: str = ""
    nodes: list[LadderNode] = field(default_factory=list)
    branches: list[LadderBranch] = field(default_factory=list)
    source_format: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _extract_edges(rung_elem: ET.Element) -> dict[str, list[str]]:
    """Build adjacency map of element ID -> downstream element IDs from ConnectionPointEdge."""
    point_to_elem: dict[str, str] = {}
    for elem in rung_elem.iter():
        if _local_tag(elem.tag) == "DiagramElement":
            eid = _child_text(elem, "Id")
            if not eid:
                continue
            for child in elem.iter():
                if _local_tag(child.tag) == "ConnectionPoint":
                    cp_id = _child_text(child, "Id")
                    if cp_id:
                        point_to_elem[cp_id] = eid

    adj: dict[str, list[str]] = {}
    for elem in rung_elem.iter():
        if _local_tag(elem.tag) == "ConnectionPointEdge":
            src = _child_text(elem, "Source")
            dst = _child_text(elem, "Target")
            src_e = point_to_elem.get(src, "")
            dst_e = point_to_elem.get(dst, "")
            if src_e and dst_e and src_e != dst_e:
                adj.setdefault(src_e, []).append(dst_e)
    return adj


def _order_by_edges(nodes: list[LadderNode], adj: dict[str, list[str]]) -> list[LadderNode]:
    """Topologically order nodes using connection edges, falling back to original order."""
    if not adj or len(nodes) <= 1:
        return nodes
    by_id = {n.node_id: n for n in nodes if n.node_id}
    if not by_id:
        return nodes

    indeg: dict[str, int] = {nid: 0 for nid in by_id}
    for src, targets in adj.items():
        if src not in by_id:
            continue
        for dst in targets:
            if dst in by_id:
                indeg[dst] += 1

    queue = [n.node_id for n in nodes if n.node_id in by_id and indeg[n.node_id] == 0]
    ordered_ids: list[str] = []
    visited: set[str] = set()
    while queue:
        cur = queue.pop(0)
        if cur in visited:
            continue
        visited.add(cur)
        ordered_ids.append(cur)
        for nxt in adj.get(cur, ()):
            if nxt in indeg:
                indeg[nxt] -= 1
                if indeg[nxt] == 0 and nxt not in visited:
                    queue.append(nxt)

    for n in nodes:
        if n.node_id and n.node_id not in visited:
            ordered_ids.append(n.node_id)

    result = [by_id[nid] for nid in ordered_ids if nid in by_id]
    # Append any nodes without IDs in original order.
    result.extend(n for n in nodes if not n.node_id)
    return result


def _parse_xml_ladder(raw_payload: str) -> list[LadderRung]:
    stripped = raw_payload.lstrip()
    if not stripped:
        return []
    try:
        root = ET.fromstring(stripped)
    except ET.ParseError:
        return []

    rungs: list[LadderRung] = []
    rung_elems = [
        el
        for el in root.iter()
        if _local_tag(el.tag) == "DiagramElement" and _elem_type_attr(el) == "Rung"
    ]
    for idx, rung_el in enumerate(rung_elems):
        num_str = _child_text(rung_el, "RungNumber")
        try:
            rung_num = int(num_str) if num_str != "" else idx
        except ValueError:
            rung_num = idx
        comment = _child_text(rung_el, "Comment")

        nodes: list[LadderNode] = []
        elements_container = None
        for child in rung_el:
            if _local_tag(child.tag) == "Elements":
                elements_container = child
                break
        search_iter = elements_container.iter() if elements_container is not None else rung_el.iter()
        for el in search_iter:
            if el is rung_el or _local_tag(el.tag) != "DiagramElement":
                continue
            itype = _elem_type_attr(el)
            eid = _child_text(el, "Id")
            if itype == "Contact":
                nodes.append(
                    LadderNode(
                        kind="contact",
                        var=_child_text(el, "Variable"),
                        negated=_child_bool(el, "NormallyClosed"),
                        rising_edge=_child_bool(el, "PositiveTransitionSensing"),
                        falling_edge=_child_bool(el, "NegativeTransitionSensing"),
                        node_id=eid,
                    )
                )
            elif itype == "Coil":
                nodes.append(
                    LadderNode(
                        kind="coil",
                        var=_child_text(el, "Variable"),
                        negated=_child_bool(el, "Negated"),
                        set_coil=_child_bool(el, "Set"),
                        reset_coil=_child_bool(el, "Reset"),
                        rising_edge=_child_bool(el, "PositiveTransitionSensing"),
                        falling_edge=_child_bool(el, "NegativeTransitionSensing"),
                        node_id=eid,
                    )
                )
            elif itype == "FunctionBlockElement":
                nodes.append(
                    LadderNode(
                        kind="fb",
                        name=_child_text(el, "Name") or _child_text(el, "Definition"),
                        node_id=eid,
                    )
                )
            elif itype == "FunctionElement":
                nodes.append(
                    LadderNode(
                        kind="fn",
                        name=_child_text(el, "Name"),
                        node_id=eid,
                    )
                )
            elif itype == "VariableElement":
                nodes.append(
                    LadderNode(
                        kind="var",
                        var=_child_text(el, "Variable"),
                        node_id=eid,
                    )
                )

        adj = _extract_edges(rung_el)
        ordered = _order_by_edges(nodes, adj)
        for col, node in enumerate(ordered):
            node.x = col
            node.y = 0

        rungs.append(
            LadderRung(
                number=rung_num,
                comment=comment,
                nodes=ordered,
                source_format="xml",
            )
        )
    return rungs


def _parse_ndjson_pins(items: Any, direction: str) -> list[LadderPin]:
    pins: list[LadderPin] = []
    if not isinstance(items, list):
        return pins
    for item in items:
        if not isinstance(item, dict):
            continue
        t = str(item.get("__type", ""))
        arg = str(item.get("Arg", ""))
        var = str(item.get("Var", ""))
        ptype = str(item.get("Type", ""))
        pins.append(
            LadderPin(
                arg=arg,
                var=var,
                direction=direction,
                pin_type=ptype,
                is_power_flow=(t == "PF"),
            )
        )
    return pins


def _parse_int(val: Any, default: int = 0) -> int:
    try:
        return int(val)
    except (TypeError, ValueError):
        return default


def _parse_ndjson_branches(vls: Any) -> list[LadderBranch]:
    branches: list[LadderBranch] = []
    if not isinstance(vls, list):
        return branches
    for item in vls:
        if isinstance(item, dict):
            x = _parse_int(item.get("X", item.get("x", 0)))
            y1 = _parse_int(item.get("Y", item.get("Y1", item.get("y1", 0))))
            y2 = _parse_int(item.get("Y2", item.get("y2", y1 + 1)))
            x2 = _parse_int(item.get("X2", item.get("x2", x)))
            branches.append(LadderBranch(x1=x, y1=y1, x2=x2, y2=y2))
        elif isinstance(item, (list, tuple)) and len(item) >= 3:
            x = _parse_int(item[0])
            y1 = _parse_int(item[1])
            y2 = _parse_int(item[2])
            branches.append(LadderBranch(x1=x, y1=y1, x2=x, y2=y2))
    return branches


def _parse_ndjson_ladder(raw_payload: str) -> list[LadderRung]:
    rungs: list[LadderRung] = []
    rung_idx = 0
    for line in raw_payload.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        try:
            obj = json.loads(stripped)
        except json.JSONDecodeError:
            continue
        if not isinstance(obj, dict):
            continue

        cells = obj.get("CLs")
        if not isinstance(cells, list):
            cells = []

        nodes: list[LadderNode] = []
        for pos, cell in enumerate(cells):
            if not isinstance(cell, dict):
                continue
            ctype = str(cell.get("__type", ""))
            cx = _parse_int(cell.get("X"), pos)
            cy = _parse_int(cell.get("Y"), 0)

            if ctype == "LD":
                nodes.append(
                    LadderNode(
                        kind="contact",
                        var=str(cell.get("Var", "")),
                        x=cx,
                        y=cy,
                        negated=bool(cell.get("Not", False)),
                        rising_edge=bool(cell.get("P", cell.get("Up", False))),
                        falling_edge=bool(cell.get("N", cell.get("Down", False))),
                    )
                )
            elif ctype == "ST":
                nodes.append(
                    LadderNode(
                        kind="coil",
                        var=str(cell.get("Var", "")),
                        x=cx,
                        y=cy,
                        negated=bool(cell.get("Not", False)),
                        set_coil=bool(cell.get("S", False)),
                        reset_coil=bool(cell.get("RS", False)),
                        rising_edge=bool(cell.get("P", cell.get("Up", False))),
                        falling_edge=bool(cell.get("N", cell.get("Down", False))),
                    )
                )
            elif ctype == "F":
                nodes.append(
                    LadderNode(
                        kind="fn",
                        name=str(cell.get("Name", "")),
                        x=cx,
                        y=cy,
                        inputs=_parse_ndjson_pins(cell.get("In"), "in"),
                        outputs=_parse_ndjson_pins(cell.get("Out"), "out"),
                    )
                )
            elif ctype == "FB":
                nodes.append(
                    LadderNode(
                        kind="fb",
                        name=str(cell.get("Name", "")),
                        x=cx,
                        y=cy,
                        inputs=_parse_ndjson_pins(cell.get("In"), "in"),
                        outputs=_parse_ndjson_pins(cell.get("Out"), "out"),
                    )
                )
            elif ctype == "IST":
                code = str(cell.get("Code", cell.get("Text", cell.get("ST", ""))))
                nodes.append(
                    LadderNode(
                        kind="ist",
                        name="IST",
                        code=code,
                        x=cx,
                        y=cy,
                    )
                )
            elif ctype == "HL":
                nodes.append(LadderNode(kind="wire", x=cx, y=cy))

        branches = _parse_ndjson_branches(obj.get("VLs"))
        comment = str(obj.get("CMT", "") or "")
        rungs.append(
            LadderRung(
                number=rung_idx,
                comment=comment,
                nodes=nodes,
                branches=branches,
                source_format="ndjson",
            )
        )
        rung_idx += 1

    return rungs


def parse_ladder(raw_payload: str, ladder_format: str) -> list[LadderRung]:
    """Parse a raw Ladder payload (XML or NDJSON) into a list of LadderRung AST objects."""
    if not raw_payload:
        return []
    fmt = (ladder_format or "").strip().lower()
    if fmt == "xml":
        return _parse_xml_ladder(raw_payload)
    if fmt == "ndjson":
        return _parse_ndjson_ladder(raw_payload)
    stripped = raw_payload.lstrip()
    if stripped.startswith("<"):
        return _parse_xml_ladder(raw_payload)
    if stripped.startswith("{"):
        return _parse_ndjson_ladder(raw_payload)
    return []


def parse_pou_ladder(pou: PouInfo) -> list[tuple[str, list[LadderRung]]]:
    """Parse all Ladder sections of a PouInfo into (section_name, rungs) pairs."""
    if pou.sections:
        return [
            (sec.name or pou.name, parse_ladder(sec.raw_payload, sec.ladder_format))
            for sec in pou.sections
        ]
    if pou.raw_ladder_payload:
        return [(pou.name, parse_ladder(pou.raw_ladder_payload, pou.ladder_format))]
    return []
