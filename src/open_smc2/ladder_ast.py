"""Dual-format (classic XML & modern NDJSON) Ladder AST parser for open-smc2."""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass, field
from typing import Any

from .limits import parse_xml_safe
from .project import PouInfo

_BOOL_TRUE = frozenset({"1", "true", "yes"})
_ZERO_GUID = "00000000-0000-0000-0000-000000000000"
_POWER_FLOW_PIN_NAMES = frozenset({"EN", "ENO", "ENABLE", "EXECUTE", "STATUS", "DONE"})
_POWER_FLOW_ELEM_TYPES = frozenset({"Contact", "Coil", "LeftPowerRail", "RightPowerRail", "PowerRail"})


def _local_tag(tag: str) -> str:
    if tag.startswith("{"):
        idx = tag.find("}")
        if idx != -1:
            return tag[idx + 1 :]
    return tag


def _elem_type_attr(elem: ET.Element) -> str:
    for key, val in elem.attrib.items():
        if key == "type" or key.endswith(("}type", ":type")):
            return val
    return ""


def _is_xsi_nil(elem: ET.Element) -> bool:
    for key, val in elem.attrib.items():
        if (key == "nil" or key.endswith(("}nil", ":nil"))) and val.lower() == "true":
            return True
    return False


def _direct_child(elem: ET.Element, tag_name: str) -> ET.Element | None:
    for child in elem:
        if _local_tag(child.tag) == tag_name:
            return child
    return None


def _child_text(elem: ET.Element, tag_name: str, default: str = "") -> str:
    for child in elem:
        if _local_tag(child.tag) == tag_name:
            return (child.text or "").strip()
    return default


def _child_bool(elem: ET.Element, tag_name: str) -> bool:
    return _child_text(elem, tag_name).lower() in _BOOL_TRUE


def _valid_guid(val: str) -> bool:
    return bool(val) and val != _ZERO_GUID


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


def _make_xml_pin(cp_el: ET.Element, default_is_input: bool) -> tuple[LadderPin, bool]:
    """Construct a LadderPin and its input-side boolean from a FunctionConnectionPoint element."""
    arg = _child_text(cp_el, "Name")
    ptype = _child_text(cp_el, "DataType")
    is_in_str = _child_text(cp_el, "IsInputConnection").lower()
    is_input = (is_in_str in _BOOL_TRUE) if is_in_str else default_is_input
    is_inout = _child_bool(cp_el, "IsInOut")
    direction = "inout" if is_inout else ("in" if is_input else "out")
    is_power = _child_bool(cp_el, "PowerPin") or arg.upper() in _POWER_FLOW_PIN_NAMES
    pin = LadderPin(
        arg=arg,
        var="",
        direction=direction,
        pin_type=ptype,
        is_power_flow=is_power,
    )
    return pin, is_input


def _add_edge(adj: dict[str, list[str]], src: str, dst: str) -> None:
    if not src or not dst or src == dst:
        return
    targets = adj.setdefault(src, [])
    if dst not in targets:
        targets.append(dst)


def _extract_xml_graph_and_pins(
    raw_elems: list[tuple[str, str, ET.Element]],
    nodes_by_id: dict[str, LadderNode],
) -> tuple[dict[str, list[str]], set[str]]:
    """Extract directed edges and bind FB/FN pins + attached VariableElements in one pass."""
    elem_type_by_id: dict[str, str] = {eid: itype for eid, itype, _ in raw_elems if eid}
    fb_fn_ids = {eid for eid, itype in elem_type_by_id.items() if itype in ("FunctionBlockElement", "FunctionElement")}

    # Map non-zero ConnectionPoint IDs to owning DiagramElement ID (fallback for flat-ID XML).
    point_to_elem: dict[str, str] = {}
    # Record declared ConnectionPoint neighbor order on each FB/FN to preserve pin order.
    fb_neighbor_order: dict[str, dict[str, int]] = {}
    for eid, itype, el in raw_elems:
        if not eid:
            continue
        cps = _direct_child(el, "ConnectionPoints")
        if cps is None:
            continue
        order_map: dict[str, int] = {}
        for cp_idx, cp in enumerate(cps):
            if _local_tag(cp.tag) != "ConnectionPoint":
                continue
            cp_id = _child_text(cp, "Id")
            if _is_xsi_nil(cp):
                if eid in fb_fn_ids and _valid_guid(cp_id) and cp_id not in order_map:
                    order_map[cp_id] = cp_idx
            else:
                if _valid_guid(cp_id):
                    point_to_elem[cp_id] = eid
                if eid in fb_fn_ids:
                    edges_el = _direct_child(cp, "Edges")
                    if edges_el is not None:
                        for edge in edges_el:
                            if _local_tag(edge.tag) != "ConnectionPointEdge" or _is_xsi_nil(edge):
                                continue
                            for side_tag in ("Source", "Target"):
                                se = _direct_child(edge, side_tag)
                                if se is not None and not _is_xsi_nil(se):
                                    oid = _child_text(se, "Id")
                                    if _valid_guid(oid) and oid not in order_map:
                                        order_map[oid] = cp_idx
        if order_map:
            fb_neighbor_order[eid] = order_map

    adj: dict[str, list[str]] = {}
    absorbed_var_ids: set[str] = set()
    # fb_id -> list of (other_elem_id, discovery_idx, is_input, LadderPin)
    fb_pin_records: dict[str, list[tuple[str, int, bool, LadderPin]]] = {}
    discovery_counter = 0

    def _record_fb_pin(fb_id: str, other_id: str, cp_el: ET.Element, default_is_input: bool) -> None:
        nonlocal discovery_counter
        if fb_id not in fb_fn_ids:
            return
        pin, is_input = _make_xml_pin(cp_el, default_is_input)
        if not pin.arg:
            return
        other_type = elem_type_by_id.get(other_id, "")
        if other_id and other_type == "VariableElement":
            var_node = nodes_by_id.get(other_id)
            if var_node is not None:
                pin.var = var_node.var
                absorbed_var_ids.add(other_id)
        elif other_type in _POWER_FLOW_ELEM_TYPES:
            pin.is_power_flow = True
        fb_pin_records.setdefault(fb_id, []).append((other_id, discovery_counter, is_input, pin))
        discovery_counter += 1

    for eid, itype, el in raw_elems:
        if not eid:
            continue
        cps = _direct_child(el, "ConnectionPoints")
        if cps is None:
            continue
        for cp in cps:
            if _local_tag(cp.tag) != "ConnectionPoint" or _is_xsi_nil(cp):
                continue
            cp_is_fcp = _elem_type_attr(cp) == "FunctionConnectionPoint"
            edges_el = _direct_child(cp, "Edges")
            had_edge = False
            if edges_el is not None:
                for edge in edges_el:
                    if _local_tag(edge.tag) != "ConnectionPointEdge" or _is_xsi_nil(edge):
                        continue
                    src_el = _direct_child(edge, "Source")
                    tgt_el = _direct_child(edge, "Target")
                    src_id = _child_text(src_el, "Id") if (src_el is not None and not _is_xsi_nil(src_el)) else ""
                    tgt_id = _child_text(tgt_el, "Id") if (tgt_el is not None and not _is_xsi_nil(tgt_el)) else ""

                    if _valid_guid(src_id):
                        had_edge = True
                        _add_edge(adj, src_id, eid)
                        if src_id in fb_fn_ids and src_el is not None and (
                            _elem_type_attr(src_el) == "FunctionConnectionPoint" or _child_text(src_el, "Name")
                        ):
                            _record_fb_pin(src_id, eid, src_el, default_is_input=False)
                        if cp_is_fcp and eid in fb_fn_ids:
                            _record_fb_pin(eid, src_id, cp, default_is_input=True)

                    if _valid_guid(tgt_id):
                        had_edge = True
                        _add_edge(adj, eid, tgt_id)
                        if tgt_id in fb_fn_ids and tgt_el is not None and (
                            _elem_type_attr(tgt_el) == "FunctionConnectionPoint" or _child_text(tgt_el, "Name")
                        ):
                            _record_fb_pin(tgt_id, eid, tgt_el, default_is_input=True)
                        if cp_is_fcp and eid in fb_fn_ids:
                            _record_fb_pin(eid, tgt_id, cp, default_is_input=False)

                    # Fallback for simple synthetic XML where <Source> / <Target> hold text IDs directly.
                    if not _valid_guid(src_id) and not _valid_guid(tgt_id):
                        src_txt = (src_el.text or "").strip() if (src_el is not None and not _is_xsi_nil(src_el)) else ""
                        tgt_txt = (tgt_el.text or "").strip() if (tgt_el is not None and not _is_xsi_nil(tgt_el)) else ""
                        if src_txt and tgt_txt:
                            had_edge = True
                            s_resolved = point_to_elem.get(src_txt, src_txt)
                            t_resolved = point_to_elem.get(tgt_txt, tgt_txt)
                            _add_edge(adj, s_resolved, t_resolved)

            if cp_is_fcp and eid in fb_fn_ids and not had_edge:
                _record_fb_pin(eid, "", cp, default_is_input=True)

    # Populate each FB/FN node's inputs and outputs in declared pin order, deduplicating.
    for fb_id, records in fb_pin_records.items():
        node = nodes_by_id.get(fb_id)
        if node is None:
            continue
        order_map = fb_neighbor_order.get(fb_id, {})
        records.sort(key=lambda r: (order_map.get(r[0], 10**9), r[1]))
        seen_in: dict[tuple[str, str], LadderPin] = {}
        seen_out: dict[tuple[str, str], LadderPin] = {}
        for _, _, is_input, pin in records:
            key = (pin.arg, pin.var)
            if is_input:
                if key not in seen_in:
                    seen_in[key] = pin
                    node.inputs.append(pin)
                elif pin.is_power_flow:
                    seen_in[key].is_power_flow = True
            else:
                if key not in seen_out:
                    seen_out[key] = pin
                    node.outputs.append(pin)
                elif pin.is_power_flow:
                    seen_out[key].is_power_flow = True

    return adj, absorbed_var_ids


def _order_by_edges(nodes: list[LadderNode], adj: dict[str, list[str]]) -> list[LadderNode]:
    """Topologically order nodes using connection edges (collapsing through junctions), falling back to original order."""
    if not adj or len(nodes) <= 1:
        return nodes
    by_id = {n.node_id: n for n in nodes if n.node_id}
    if not by_id:
        return nodes

    # Collapse paths through intermediate non-rendered elements (e.g. Connection junctions).
    eff_adj: dict[str, list[str]] = {}
    for src in by_id:
        reachable: list[str] = []
        seen_mid: set[str] = {src}
        stack = list(adj.get(src, ()))
        while stack:
            cur = stack.pop(0)
            if cur in seen_mid:
                continue
            seen_mid.add(cur)
            if cur in by_id:
                reachable.append(cur)
            else:
                stack.extend(adj.get(cur, ()))
        if reachable:
            eff_adj[src] = reachable

    indeg: dict[str, int] = {nid: 0 for nid in by_id}
    for src, targets in eff_adj.items():
        for dst in targets:
            if dst in indeg:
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
        for nxt in eff_adj.get(cur, ()):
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
        root = parse_xml_safe(stripped)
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
        nodes_by_id: dict[str, LadderNode] = {}
        raw_elems: list[tuple[str, str, ET.Element]] = []
        elements_container = _direct_child(rung_el, "Elements")
        search_iter = elements_container if elements_container is not None else rung_el.iter()
        for el in search_iter:
            if el is rung_el or _local_tag(el.tag) != "DiagramElement":
                continue
            itype = _elem_type_attr(el)
            eid = _child_text(el, "Id")
            raw_elems.append((eid, itype, el))
            node: LadderNode | None = None
            if itype == "Contact":
                node = LadderNode(
                    kind="contact",
                    var=_child_text(el, "Variable"),
                    negated=_child_bool(el, "NormallyClosed"),
                    rising_edge=_child_bool(el, "PositiveTransitionSensing"),
                    falling_edge=_child_bool(el, "NegativeTransitionSensing"),
                    node_id=eid,
                )
            elif itype == "Coil":
                node = LadderNode(
                    kind="coil",
                    var=_child_text(el, "Variable"),
                    negated=_child_bool(el, "Negated"),
                    set_coil=_child_bool(el, "Set"),
                    reset_coil=_child_bool(el, "Reset"),
                    rising_edge=_child_bool(el, "PositiveTransitionSensing"),
                    falling_edge=_child_bool(el, "NegativeTransitionSensing"),
                    node_id=eid,
                )
            elif itype == "FunctionBlockElement":
                defn = _child_text(el, "Definition")
                inst = _child_text(el, "Name")
                fb_name = defn or inst
                fb_var = inst if (defn and inst and inst != defn) else ""
                node = LadderNode(
                    kind="fb",
                    name=fb_name,
                    var=fb_var,
                    node_id=eid,
                )
            elif itype == "FunctionElement":
                defn = _child_text(el, "Definition")
                fn_name = _child_text(el, "Name") or defn
                node = LadderNode(
                    kind="fn",
                    name=fn_name,
                    node_id=eid,
                )
            elif itype == "VariableElement":
                node = LadderNode(
                    kind="var",
                    var=_child_text(el, "Variable"),
                    node_id=eid,
                )
            if node is not None:
                nodes.append(node)
                if eid:
                    nodes_by_id[eid] = node

        adj, absorbed_var_ids = _extract_xml_graph_and_pins(raw_elems, nodes_by_id)
        visible_nodes = [n for n in nodes if not (n.kind == "var" and n.node_id in absorbed_var_ids)]
        ordered = _order_by_edges(visible_nodes, adj)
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
