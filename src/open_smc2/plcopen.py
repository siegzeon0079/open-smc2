"""PLCopen TC6 XML 2.01 exporter for Smc2Project."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from datetime import datetime, timezone

from .ladder_ast import parse_pou_ladder
from .project import DataTypeInfo, PouInfo, Smc2Project, VariableInfo

PLCOPEN_NS = "http://www.plcopen.org/xml/tc6_0201"
XHTML_NS = "http://www.w3.org/1999/xhtml"

_GROUP_TO_SECTION = {
    "VAR_INPUT": "inputVars",
    "VAR_OUTPUT": "outputVars",
    "VAR_IN_OUT": "inOutVars",
    "VAR_EXTERNAL": "externalVars",
    "VAR_TEMP": "tempVars",
    "VAR": "localVars",
}

_POU_KIND_MAP = {
    "Program": "program",
    "FunctionBlock": "functionBlock",
    "Function": "function",
}


def _el(parent: ET.Element, tag: str, attrib: dict[str, str] | None = None, text: str | None = None) -> ET.Element:
    elem = ET.SubElement(parent, tag, attrib or {})
    if text is not None:
        elem.text = text
    return elem


def _add_type_ref(parent: ET.Element, type_name: str) -> None:
    tname = (type_name or "BOOL").strip()
    type_el = _el(parent, "type")
    upper = tname.upper()
    if upper in {
        "BOOL",
        "BYTE",
        "WORD",
        "DWORD",
        "LWORD",
        "SINT",
        "INT",
        "DINT",
        "LINT",
        "USINT",
        "UINT",
        "UDINT",
        "ULINT",
        "REAL",
        "LREAL",
        "TIME",
        "DATE",
        "DT",
        "TOD",
        "STRING",
        "WSTRING",
    }:
        _el(type_el, upper)
    else:
        _el(type_el, "derived", {"name": tname})


def _add_variable(parent: ET.Element, var: VariableInfo) -> None:
    attrib: dict[str, str] = {"name": var.name}
    if var.address:
        attrib["address"] = var.address
    var_el = _el(parent, "variable", attrib)
    _add_type_ref(var_el, var.data_type)
    if var.initial_value:
        iv_el = _el(var_el, "initialValue")
        _el(iv_el, "simpleValue", {"value": var.initial_value})
    if var.comment:
        doc_el = _el(var_el, "documentation")
        xhtml = _el(doc_el, f"{{{XHTML_NS}}}p")
        xhtml.text = var.comment


def _add_datatype(parent: ET.Element, dt: DataTypeInfo) -> None:
    dt_el = _el(parent, "dataType", {"name": dt.name})
    base_el = _el(dt_el, "baseType")
    if dt.members:
        struct_el = _el(base_el, "struct")
        for member in dt.members:
            if not member.name:
                continue
            m_el = _el(struct_el, "variable", {"name": member.name})
            _add_type_ref(m_el, member.base_type or "INT")
            if member.initial_value:
                iv_el = _el(m_el, "initialValue")
                _el(iv_el, "simpleValue", {"value": member.initial_value})
    else:
        upper = (dt.base_type or "INT").upper()
        if upper in {"BOOL", "BYTE", "WORD", "DWORD", "LWORD", "SINT", "INT", "DINT", "LINT", "USINT", "UINT", "UDINT", "ULINT", "REAL", "LREAL", "TIME", "STRING"}:
            _el(base_el, upper)
        else:
            _el(base_el, "derived", {"name": dt.base_type or "INT"})
    if dt.comment:
        doc_el = _el(dt_el, "documentation")
        xhtml = _el(doc_el, f"{{{XHTML_NS}}}p")
        xhtml.text = dt.comment


def _add_pou(parent: ET.Element, pou: PouInfo) -> None:
    pou_type = _POU_KIND_MAP.get(pou.kind, "program")
    pou_el = _el(parent, "pou", {"name": pou.name, "pouType": pou_type})

    iface_el = _el(pou_el, "interface")
    grouped: dict[str, list[VariableInfo]] = {}
    for var in pou.variables:
        sec_tag = _GROUP_TO_SECTION.get(var.group.upper(), "localVars")
        grouped.setdefault(sec_tag, []).append(var)

    for sec_tag in ("inputVars", "outputVars", "inOutVars", "externalVars", "localVars", "tempVars"):
        sec_vars = grouped.get(sec_tag)
        if not sec_vars:
            continue
        sec_el = _el(iface_el, sec_tag)
        for var in sec_vars:
            _add_variable(sec_el, var)

    body_el = _el(pou_el, "body")
    if pou.language == "ST" and pou.st_source:
        st_el = _el(body_el, "ST")
        xhtml = _el(st_el, f"{{{XHTML_NS}}}p")
        xhtml.text = pou.st_source
    elif pou.language == "LAD" and (pou.sections or pou.raw_ladder_payload):
        ld_el = _el(body_el, "LD")
        local_id = 1
        _el(ld_el, "leftPowerRail", {"localId": str(local_id)})
        local_id += 1
        for sec_name, rungs in parse_pou_ladder(pou):
            for rung in rungs:
                summary_parts: list[str] = [f"Section {sec_name}, Rung {rung.number}"]
                if rung.comment:
                    summary_parts.append(rung.comment)
                comment_el = _el(ld_el, "comment", {"localId": str(local_id), "height": "20", "width": "400"})
                local_id += 1
                _el(comment_el, "position", {"x": "0", "y": str(rung.number * 40)})
                content_el = _el(comment_el, "content")
                xhtml = _el(content_el, f"{{{XHTML_NS}}}p")
                xhtml.text = " — ".join(summary_parts)

                for node in rung.nodes:
                    if node.kind == "contact":
                        c_attrib = {"localId": str(local_id), "negated": "true" if node.negated else "false"}
                        local_id += 1
                        c_el = _el(ld_el, "contact", c_attrib)
                        _el(c_el, "position", {"x": str(node.x * 80), "y": str(rung.number * 40)})
                        _el(c_el, "variable", text=node.var)
                    elif node.kind == "coil":
                        o_attrib = {"localId": str(local_id), "negated": "true" if node.negated else "false"}
                        if node.set_coil:
                            o_attrib["storage"] = "set"
                        elif node.reset_coil:
                            o_attrib["storage"] = "reset"
                        local_id += 1
                        o_el = _el(ld_el, "coil", o_attrib)
                        _el(o_el, "position", {"x": str(node.x * 80), "y": str(rung.number * 40)})
                        _el(o_el, "variable", text=node.var)
                    elif node.kind in ("fn", "fb"):
                        b_el = _el(ld_el, "block", {"localId": str(local_id), "typeName": node.name or node.kind.upper()})
                        local_id += 1
                        _el(b_el, "position", {"x": str(node.x * 80), "y": str(rung.number * 40)})
        _el(ld_el, "rightPowerRail", {"localId": str(local_id)})
    else:
        st_el = _el(body_el, "ST")
        xhtml = _el(st_el, f"{{{XHTML_NS}}}p")
        xhtml.text = pou.st_source or ""


def export_plcopen_xml(project: Smc2Project) -> str:
    """Export an Smc2Project to valid PLCopen TC6 XML 2.01."""
    ET.register_namespace("", PLCOPEN_NS)
    ET.register_namespace("xhtml", XHTML_NS)

    root = ET.Element(f"{{{PLCOPEN_NS}}}project")
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")

    _el(
        root,
        "fileHeader",
        {
            "companyName": "open-smc2",
            "productName": "open-smc2",
            "productVersion": "0.1.0",
            "creationDateTime": now_iso,
        },
    )
    _el(
        root,
        "contentHeader",
        {
            "name": project.solution_name or "Untitled",
            "modificationDateTime": now_iso,
        },
    )

    types_el = _el(root, "types")
    dtypes_el = _el(types_el, "dataTypes")
    for dt in project.data_types:
        if not dt.is_controller_defined and dt.name:
            _add_datatype(dtypes_el, dt)

    pous_el = _el(types_el, "pous")
    for pou in list(project.programs) + list(project.function_blocks) + list(project.functions):
        _add_pou(pous_el, pou)

    instances_el = _el(root, "instances")
    configs_el = _el(instances_el, "configurations")
    config_name = project.controller_model or "Controller_0"
    cfg_el = _el(configs_el, "configuration", {"name": config_name})
    res_el = _el(cfg_el, "resource", {"name": "MainResource"})

    for task in project.tasks:
        interval = task.details.get("Period", "")
        t_attrib = {"name": task.name}
        if interval:
            t_attrib["interval"] = f"T#{interval}us"
        task_el = _el(res_el, "task", t_attrib)
        for pname in task.programs:
            _el(task_el, "pouInstance", {"name": pname, "typeName": pname})

    user_globals = [v for v in project.global_variables if not v.is_controller_var]
    if user_globals:
        gv_el = _el(res_el, "globalVars")
        for var in user_globals:
            _add_variable(gv_el, var)

    xml_bytes = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    return xml_bytes.decode("utf-8")
