"""Clean-room, stdlib-only, defensive loader for Omron Sysmac Studio (.smc2) archives."""

from __future__ import annotations

import io
import json
import re
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, BinaryIO

from .limits import (
    MAX_ZIP_TOTAL_BYTES,
    check_zip_limits,
    parse_xml_safe,
    read_zip_member_bounded,
)

_SETUNIT_RE = re.compile(r"SetUnit\s+(\S+)\s+Ver\.\s*(\S+)")
_UUID_RE = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)
UUID_RE = _UUID_RE
_NON_VISUAL_NAME_RE = re.compile(r"^(global\s*events|group\d*)$", re.IGNORECASE)
_HMI_JSON_KEYS = ("PageIndex", "ChildControls", "IagControls", "PageElementIdentifier", "serialData")


def is_uuid(text: str) -> bool:
    """Return True if ``text`` is a canonical 8-4-4-4-12 UUID/GUID string."""
    return bool(text and _UUID_RE.match(text.strip()))


def _is_visual_screen(screen: HmiScreen) -> bool:
    """Return True if ``screen`` represents a renderable graphical NA-HMI page."""
    if not screen.controls:
        if not screen.page_type:
            return False
        if _NON_VISUAL_NAME_RE.match((screen.name or "").strip()):
            return False
    return True
_IMAGE_EXTS = (".png", ".gif", ".jpg")
_SAFETY_BLOB_EXTS = (".bin", ".meta", ".model")
_ZIP_MAGIC = b"PK\x03\x04"
_CIP_SAFETY_TYPES = frozenset(
    {"EipSafetyConnectionSettings", "CipSafetyDevice", "CipSafetyTarget"}
)
_FSOE_SLAVE_TYPES = frozenset({"SafetySlave", "MotionSafetyMonitoring"})
_BOOL_TRUE = frozenset({"1", "true", "yes"})


def _local_tag(tag: str) -> str:
    """Strip an XML namespace URI from an ElementTree tag name."""
    if tag.startswith("{"):
        idx = tag.find("}")
        if idx != -1:
            return tag[idx + 1 :]
    return tag


def _parse_bool(value: str | None) -> bool:
    if not value:
        return False
    return value.strip().lower() in _BOOL_TRUE


def _elem_type_attr(elem: ET.Element) -> str:
    """Return an XML Schema instance type attribute (e.g. i:type or xsi:type)."""
    for key, val in elem.attrib.items():
        if key == "type" or key.endswith(("}type", ":type")):
            return val
    return ""


def _decode_text(raw: bytes) -> str:
    """Decode UTF-8 (stripping BOM if present)."""
    return raw.decode("utf-8-sig")


def _member_stem(name: str) -> str:
    """Return lowercase basename stem for matching ZIP members to .oem entity IDs."""
    return Path(name).stem.lower()


@dataclass
class DeviceInfo:
    name: str = ""
    entity_id: str = ""
    device_type: str = ""
    subtype: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class VariableInfo:
    name: str = ""
    data_type: str = ""
    group: str = ""
    address: str = ""
    initial_value: str = ""
    retained: bool = False
    constant: bool = False
    comment: str = ""
    is_controller_var: bool = False
    source_format: str = "xml"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class DataTypeInfo:
    name: str = ""
    base_type: str = ""
    array_type: str = ""
    length: str = ""
    initial_value: str = ""
    enum_value: str = ""
    comment: str = ""
    is_controller_defined: bool = False
    members: list[DataTypeInfo] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class LadderSection:
    name: str = ""
    entity_id: str = ""
    ladder_format: str = ""
    rung_count: int = 0
    raw_payload: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class PouInfo:
    name: str = ""
    entity_id: str = ""
    kind: str = "Program"
    language: str = "Unknown"
    ladder_format: str = ""
    rung_count: int = 0
    st_source: str = ""
    variables: list[VariableInfo] = field(default_factory=list)
    raw_ladder_payload: str = ""
    sections: list[LadderSection] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class AxisInfo:
    name: str = ""
    entity_id: str = ""
    sections: list[str] = field(default_factory=list)
    details: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ServoInfo:
    device_name: str = ""
    model: str = ""
    type_name: str = ""
    family: str = ""
    firmware: str = ""
    vendor_id: str = ""
    product_code: str = ""
    revision: str = ""
    address: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class TaskInfo:
    name: str = ""
    entity_id: str = ""
    programs: list[str] = field(default_factory=list)
    details: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class HmiAction:
    name: str = ""
    resource_key: str = ""
    page_name: str = ""
    subroutine_name: str = ""
    variable_name: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class HmiEvent:
    name: str = ""
    resource_key: str = ""
    expression: str = ""
    actions: list[HmiAction] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class HmiAnimation:
    resource_key: str = ""
    expression: str = ""
    horizontal_expression: str = ""
    vertical_expression: str = ""
    direction: str = ""
    on_color: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class HmiControl:
    name: str = ""
    resource_key: str = ""
    left: float = 0.0
    top: float = 0.0
    width: float = 120.0
    height: float = 36.0
    text: str = ""
    fill: str = ""
    stroke: str = ""
    expression: str = ""
    variable_name: str = ""
    text_on: str = ""
    visibility_level: str = ""
    access_level: str = ""
    events: list[HmiEvent] = field(default_factory=list)
    animations: list[HmiAnimation] = field(default_factory=list)
    has_explicit_width: bool = True
    has_explicit_height: bool = True
    rotation_angle: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class HmiScreen:
    name: str = ""
    page_index: int | None = None
    width: int = 1280
    height: int = 800
    background: str = ""
    controls: list[HmiControl] = field(default_factory=list)
    page_type: str = ""
    background_page: str = ""
    events: list[HmiEvent] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class HmiInventory:
    present: bool = False
    devices: list[str] = field(default_factory=list)
    graphical_pages: list[str] = field(default_factory=list)
    vb_pages: list[str] = field(default_factory=list)
    alarms_count: int = 0
    recipes_count: int = 0
    data_logs_count: int = 0
    xaml_count: int = 0
    asset_count: int = 0
    screens: list[HmiScreen] = field(default_factory=list)
    vb_sources: dict[str, str] = field(default_factory=dict)
    alarm_groups: list[dict[str, Any]] = field(default_factory=list)
    recipes: list[dict[str, Any]] = field(default_factory=list)
    data_sets: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Scene3DInfo:
    present: bool = False
    obj_count: int = 0
    mtl_count: int = 0
    extobj_count: int = 0
    hulobj_count: int = 0
    axis_names: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class SafetyInfo:
    present: bool = False
    features: list[str] = field(default_factory=list)
    cip_safety_count: int = 0
    fsoe_slave_count: int = 0
    nested_zip_xml_count: int = 0
    binary_blob_count: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Smc2Project:
    solution_name: str = ""
    solution_id: str = ""
    controller_model: str = ""
    firmware_version: str = ""
    features: list[str] = field(default_factory=list)
    devices: list[DeviceInfo] = field(default_factory=list)
    programs: list[PouInfo] = field(default_factory=list)
    function_blocks: list[PouInfo] = field(default_factory=list)
    functions: list[PouInfo] = field(default_factory=list)
    global_variables: list[VariableInfo] = field(default_factory=list)
    data_types: list[DataTypeInfo] = field(default_factory=list)
    axes: list[AxisInfo] = field(default_factory=list)
    servos: list[ServoInfo] = field(default_factory=list)
    tasks: list[TaskInfo] = field(default_factory=list)
    hmi: HmiInventory = field(default_factory=HmiInventory)
    safety: SafetyInfo = field(default_factory=SafetyInfo)
    scene_3d: Scene3DInfo = field(default_factory=Scene3DInfo)
    entities_count: int = 0
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class _OemEntity:
    entity_id: str
    name: str
    entity_type: str
    subtype: str
    parent_id: str = ""
    children: list[str] = field(default_factory=list)


def _parse_manifest(text: str, project: Smc2Project) -> None:
    root = parse_xml_safe(text)
    for elem in root.iter():
        tag = _local_tag(elem.tag)
        if tag == "Solution":
            if not project.solution_name:
                project.solution_name = elem.attrib.get("solutionName", "")
            if not project.solution_id:
                project.solution_id = elem.attrib.get("id", "")
        elif tag == "ApplicationFeature":
            feat_name = elem.attrib.get("name", "")
            if feat_name and feat_name not in project.features:
                project.features.append(feat_name)
                if "safety" in feat_name.lower() and feat_name not in project.safety.features:
                    project.safety.features.append(feat_name)
                match = _SETUNIT_RE.search(feat_name)
                if match:
                    if not project.controller_model:
                        project.controller_model = match.group(1)
                    if not project.firmware_version:
                        project.firmware_version = match.group(2)


def _walk_oem_entity(
    elem: ET.Element,
    parent_id: str,
    entities: dict[str, _OemEntity],
) -> None:
    entity_id = elem.attrib.get("id", "").strip()
    entity_key = entity_id.lower()
    entity_type = elem.attrib.get("type", "")
    subtype = elem.attrib.get("subtype", "")
    name = elem.attrib.get("name", "")

    if entity_key:
        node = _OemEntity(
            entity_id=entity_id,
            name=name,
            entity_type=entity_type,
            subtype=subtype,
            parent_id=parent_id,
        )
        entities[entity_key] = node
        if parent_id and parent_id in entities:
            entities[parent_id].children.append(entity_key)

    next_parent = entity_key if entity_key else parent_id
    for child in elem:
        tag = _local_tag(child.tag)
        if tag == "ChildEntities":
            for grandchild in child:
                if _local_tag(grandchild.tag) == "Entity":
                    _walk_oem_entity(grandchild, next_parent, entities)
        elif tag == "Entity":
            _walk_oem_entity(child, next_parent, entities)


def _parse_oem(text: str, project: Smc2Project) -> dict[str, _OemEntity]:
    root = parse_xml_safe(text)
    entities: dict[str, _OemEntity] = {}
    for child in root:
        if _local_tag(child.tag) == "Entity":
            _walk_oem_entity(child, "", entities)

    project.entities_count = len(entities)

    for node in entities.values():
        etype = node.entity_type
        esub = node.subtype

        if etype == "Device":
            project.devices.append(
                DeviceInfo(
                    name=node.name,
                    entity_id=node.entity_id,
                    device_type=etype,
                    subtype=esub,
                )
            )
        elif etype == "HmiPage" and esub == "GraphicalPage":
            project.hmi.present = True
            project.hmi.graphical_pages.append(node.name)
        elif etype == "HmiPage" and esub == "VisualBasicPage":
            project.hmi.present = True
            project.hmi.vb_pages.append(node.name)
        elif etype == "HmiAlarms":
            project.hmi.present = True
            project.hmi.alarms_count += 1
        elif etype == "HmiRecipeTemplate":
            project.hmi.present = True
            project.hmi.recipes_count += 1
        elif etype == "HmiDataLogging":
            project.hmi.present = True
            project.hmi.data_logs_count += 1
        elif etype.startswith("Hmi"):
            project.hmi.present = True
        elif etype in _CIP_SAFETY_TYPES:
            project.safety.cip_safety_count += 1
        elif etype in _FSOE_SLAVE_TYPES:
            project.safety.fsoe_slave_count += 1

    return entities


def _pou_kind_for_entity(node: _OemEntity | None) -> str:
    if node is None:
        return "Program"
    if node.entity_type == "FunctionBlock":
        return "FunctionBlock"
    if node.entity_type == "Function":
        return "Function"
    return "Program"


def _find_owning_pou(
    stem: str,
    entities: dict[str, _OemEntity],
) -> _OemEntity | None:
    """Resolve a payload entity stem to its owning Program/FB/Function node."""
    node = entities.get(stem)
    if node is None:
        return None
    if node.entity_type in ("Program", "FunctionBlock", "Function"):
        return node
    if node.entity_type == "PouBody":
        parent = entities.get(node.parent_id)
        if parent is not None and parent.entity_type in ("Program", "FunctionBlock", "Function"):
            return parent
        return node
    if node.entity_type == "Variables":
        parent = entities.get(node.parent_id)
        if parent is not None and parent.entity_type in ("Program", "FunctionBlock", "Function"):
            return parent
    return None


def _get_or_create_pou(
    pou_node: _OemEntity | None,
    fallback_id: str,
    pou_map: dict[str, PouInfo],
    project: Smc2Project,
) -> PouInfo:
    key = pou_node.entity_id.lower() if pou_node is not None else fallback_id.lower()
    if key in pou_map:
        return pou_map[key]

    kind = _pou_kind_for_entity(pou_node)
    pou = PouInfo(
        name=pou_node.name if pou_node is not None else fallback_id,
        entity_id=pou_node.entity_id if pou_node is not None else fallback_id,
        kind=kind,
    )
    pou_map[key] = pou
    if kind == "FunctionBlock":
        project.function_blocks.append(pou)
    elif kind == "Function":
        project.functions.append(pou)
    else:
        project.programs.append(pou)
    return pou


def _parse_slwd_variables(text: str) -> list[VariableInfo]:
    """Parse [SLWD version=1.0] tab-delimited variable tables when _EN=Variables."""
    lines = text.splitlines()
    is_variables = False
    current_group = ""
    variables: list[VariableInfo] = []

    for raw_line in lines:
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("[SLWD"):
            continue
        if line.startswith("_EN="):
            en_value = line[4:].strip()
            if en_value == "Variables":
                is_variables = True
                continue
            return []
        if not is_variables:
            # Guard against non-variable SLWD files that never declare _EN=Variables.
            if line.startswith(("+", "++")):
                return []
            continue
        if line.startswith("+GN="):
            first_token = line.split("\t", 1)[0]
            current_group = first_token[4:].strip()
            continue
        if line.startswith("++"):
            fields: dict[str, str] = {}
            payload = line[2:]
            for token in payload.split("\t"):
                if "=" in token:
                    k, v = token.split("=", 1)
                    fields[k.strip()] = v.strip()
            name = fields.get("N", "")
            if not name:
                continue
            variables.append(
                VariableInfo(
                    name=name,
                    data_type=fields.get("D", ""),
                    group=fields.get("G", current_group),
                    address=fields.get("AT", ""),
                    initial_value=fields.get("IV", ""),
                    retained=_parse_bool(fields.get("Ret")),
                    constant=_parse_bool(fields.get("Const")),
                    comment=fields.get("Com", ""),
                    is_controller_var=False,
                    source_format="slwd",
                )
            )
    return variables


def _parse_xml_variable(elem: ET.Element, default_group: str = "") -> VariableInfo | None:
    attrib = elem.attrib
    name = attrib.get("Name", "")
    if not name:
        return None
    return VariableInfo(
        name=name,
        data_type=attrib.get("DataTypeName", attrib.get("DataType", "")),
        group=attrib.get("Group", default_group),
        address=attrib.get("Address", ""),
        initial_value=attrib.get("InitialValue", ""),
        retained=_parse_bool(attrib.get("Retained")),
        constant=_parse_bool(attrib.get("IsConstant")),
        comment=attrib.get("Comment", ""),
        is_controller_var=_parse_bool(attrib.get("IsControllerVariable")),
        source_format="xml",
    )


def _parse_xml_datatype(elem: ET.Element) -> DataTypeInfo:
    attrib = elem.attrib
    members: list[DataTypeInfo] = []
    for child in elem:
        if _local_tag(child.tag) == "DataType":
            members.append(_parse_xml_datatype(child))
    return DataTypeInfo(
        name=attrib.get("Name", ""),
        base_type=attrib.get("BaseType", ""),
        array_type=attrib.get("ArrayType", ""),
        length=attrib.get("Length", ""),
        initial_value=attrib.get("InitialValue", ""),
        enum_value=attrib.get("EnumValue", ""),
        comment=attrib.get("Comment", ""),
        is_controller_defined=_parse_bool(attrib.get("IsControllerDefinedType")),
        members=members,
    )


def _parse_servo_xml(root: ET.Element) -> ServoInfo:
    def _find_text(tag_name: str) -> str:
        for el in root.iter():
            if _local_tag(el.tag) == tag_name:
                val = el.attrib.get("Value", "")
                if val:
                    return val
                if el.text:
                    return el.text.strip()
        return ""

    return ServoInfo(
        device_name=root.attrib.get("DeviceName", "") or _find_text("DeviceName"),
        model=root.attrib.get("Model", "") or _find_text("Model"),
        type_name=root.attrib.get("TypeName", "") or _find_text("TypeName"),
        family=root.attrib.get("Family", "") or _find_text("Family"),
        firmware=root.attrib.get("Firmware", "") or _find_text("Firmware"),
        vendor_id=root.attrib.get("VendorId", "") or _find_text("VendorId"),
        product_code=root.attrib.get("ProductCode", "") or _find_text("ProductCode"),
        revision=root.attrib.get("Revision", "") or _find_text("Revision"),
        address=_find_text("Address"),
    )


def _parse_ndjson_ladder(text: str) -> tuple[bool, int, int]:
    """Return (is_ndjson_ladder, valid_rung_count, invalid_line_count)."""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if not lines:
        return False, 0, 0

    try:
        first_obj = json.loads(lines[0])
    except json.JSONDecodeError:
        return False, 0, 1
    if not isinstance(first_obj, dict) or "CLs" not in first_obj:
        return False, 0, 0

    rung_count = 0
    invalid_count = 0
    for line in lines:
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            invalid_count += 1
            continue
        if isinstance(obj, dict):
            rung_count += 1
    return True, rung_count, invalid_count


def _color_to_hex(value: Any) -> str:
    """Decode an Omron HMI JSON color dict ({c: int32} or WPF {A,R,G,B}) or hex string into #RRGGBB."""
    if isinstance(value, str):
        s = value.strip()
        if s.startswith("#") and len(s) in (4, 7):
            return s.upper()
        return ""
    if isinstance(value, dict):
        if "c" in value:
            raw = value.get("c")
            if isinstance(raw, (int, float)) and not isinstance(raw, bool):
                rgb = int(raw) & 0xFFFFFF
                return f"#{rgb:06X}"
        if all(k in value for k in ("R", "G", "B")):
            r, g, b = value.get("R"), value.get("G"), value.get("B")
            if all(isinstance(ch, (int, float)) and not isinstance(ch, bool) for ch in (r, g, b)):
                ri = max(0, min(255, int(r)))
                gi = max(0, min(255, int(g)))
                bi = max(0, min(255, int(b)))
                return f"#{ri:02X}{gi:02X}{bi:02X}"
    if isinstance(value, int) and not isinstance(value, bool):
        return f"#{value & 0xFFFFFF:06X}"
    return ""


def _as_float(value: Any, default: float) -> float:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.strip())
        except ValueError:
            return default
    return default


def _parse_localisation_resources(text: str, loc_map: dict[str, str]) -> None:
    """Extract {guid_lower: first_non_empty_text} entries from LocalisationResourcesModel XML."""
    stripped = text.lstrip()
    if "LocalisationResourcesModel" not in stripped or not stripped.startswith("<"):
        return
    try:
        root = parse_xml_safe(stripped)
    except ET.ParseError:
        return
    if _local_tag(root.tag) != "LocalisationResourcesModel":
        return

    for elem in root.iter():
        res_id = ""
        for attr_k in ("Id", "ID", "Key", "ResourceId", "Guid", "guid"):
            candidate = elem.attrib.get(attr_k, "").strip()
            if _UUID_RE.match(candidate):
                res_id = candidate.lower()
                break
        if not res_id:
            for child in elem:
                ctag = _local_tag(child.tag)
                if ctag in ("Id", "ID", "Key", "ResourceId", "Guid") and child.text:
                    candidate = child.text.strip()
                    if _UUID_RE.match(candidate):
                        res_id = candidate.lower()
                        break
        if not res_id or res_id in loc_map:
            continue

        # Prefer explicit Value/Text attribute or first non-empty descendant text value
        val = elem.attrib.get("Value", "").strip() or elem.attrib.get("Text", "").strip()
        if not val:
            for desc in elem.iter():
                dtag = _local_tag(desc.tag)
                if dtag in ("Value", "Text", "ResourceValue", "CultureValue") and desc.text:
                    cand = desc.text.strip()
                    if cand and not _UUID_RE.match(cand):
                        val = cand
                        break
        if not val:
            for child in elem:
                if child.text:
                    cand = child.text.strip()
                    if cand and not _UUID_RE.match(cand):
                        val = cand
                        break
        if val:
            loc_map[res_id] = val


def _resolve_hmi_text(raw_text: Any, loc_map: dict[str, str]) -> str:
    if not isinstance(raw_text, str):
        return ""
    s = raw_text.strip()
    if not s:
        return ""
    if _UUID_RE.match(s):
        return loc_map.get(s.lower(), "")
    return s


def _parse_hmi_events(raw_events: Any) -> list[HmiEvent]:
    """Parse declarative NA-HMI Events[] and nested Actions[] defensively."""
    if not isinstance(raw_events, list):
        return []
    events: list[HmiEvent] = []
    for ev in raw_events:
        if not isinstance(ev, dict):
            continue
        actions: list[HmiAction] = []
        raw_actions = ev.get("Actions")
        if isinstance(raw_actions, list):
            for act in raw_actions:
                if not isinstance(act, dict):
                    continue
                raw_var = act.get("VariableName")
                if isinstance(raw_var, dict):
                    var_name = str(raw_var.get("Name") or "")
                elif isinstance(raw_var, str):
                    var_name = raw_var
                else:
                    var_name = ""
                actions.append(
                    HmiAction(
                        name=str(act.get("Name") or ""),
                        resource_key=str(act.get("ResourceKey") or ""),
                        page_name=str(act.get("PageName") or ""),
                        subroutine_name=str(act.get("SubroutineName") or ""),
                        variable_name=var_name,
                    )
                )
        events.append(
            HmiEvent(
                name=str(ev.get("Name") or ""),
                resource_key=str(ev.get("ResourceKey") or ""),
                expression=str(ev.get("Expression") or "") if isinstance(ev.get("Expression"), str) else "",
                actions=actions,
            )
        )
    return events


def _parse_hmi_animations(raw_animations: Any) -> list[HmiAnimation]:
    """Parse NA-HMI Animations[] entries defensively."""
    if not isinstance(raw_animations, list):
        return []
    animations: list[HmiAnimation] = []
    for anim in raw_animations:
        if not isinstance(anim, dict):
            continue
        expr = anim.get("Expression")
        h_expr = anim.get("HorizontalExpression")
        v_expr = anim.get("VerticalExpression")
        direction = anim.get("Direction") or anim.get("DirectionOfFill")
        animations.append(
            HmiAnimation(
                resource_key=str(anim.get("ResourceKey") or ""),
                expression=expr if isinstance(expr, str) else "",
                horizontal_expression=h_expr if isinstance(h_expr, str) else "",
                vertical_expression=v_expr if isinstance(v_expr, str) else "",
                direction=direction if isinstance(direction, str) else "",
                on_color=_color_to_hex(anim.get("OnColor")),
            )
        )
    return animations


def _walk_hmi_controls(
    children: Any,
    offset_x: float,
    offset_y: float,
    loc_map: dict[str, str],
    out: list[HmiControl],
) -> None:
    if not isinstance(children, list):
        return
    for item in children:
        if not isinstance(item, dict):
            continue
        left = offset_x + _as_float(item.get("Left"), 0.0)
        top = offset_y + _as_float(item.get("Top"), 0.0)
        raw_w = _as_float(item.get("Width"), 0.0)
        raw_h = _as_float(item.get("Height"), 0.0)
        has_explicit_w = item.get("Width") is not None and raw_w > 0
        has_explicit_h = item.get("Height") is not None and raw_h > 0
        width = raw_w if has_explicit_w else 120.0
        height = raw_h if has_explicit_h else 36.0
        rotation_angle = _as_float(item.get("RotationAngle"), 0.0)

        name = str(item.get("Name") or "")
        resource_key = str(item.get("ResourceKey") or item.get("$type") or "")
        text = _resolve_hmi_text(item.get("Text"), loc_map)
        text_on = _resolve_hmi_text(item.get("TextOn"), loc_map)
        fill = _color_to_hex(item.get("Fill")) or _color_to_hex(item.get("Background"))
        stroke = _color_to_hex(item.get("Stroke")) or _color_to_hex(item.get("BorderBrush"))

        raw_expr = item.get("Expression")
        expression = raw_expr if isinstance(raw_expr, str) else ""
        raw_var = item.get("Variable")
        variable_name = str(raw_var.get("Name") or "") if isinstance(raw_var, dict) else ""
        raw_vis = item.get("VisibilityLevel")
        visibility_level = raw_vis if isinstance(raw_vis, str) else ""
        raw_acc = item.get("AccessLevel")
        access_level = raw_acc if isinstance(raw_acc, str) else ""

        out.append(
            HmiControl(
                name=name,
                resource_key=resource_key,
                left=left,
                top=top,
                width=width,
                height=height,
                text=text,
                fill=fill,
                stroke=stroke,
                expression=expression,
                variable_name=variable_name,
                text_on=text_on,
                visibility_level=visibility_level,
                access_level=access_level,
                events=_parse_hmi_events(item.get("Events")),
                animations=_parse_hmi_animations(item.get("Animations")),
                has_explicit_width=has_explicit_w,
                has_explicit_height=has_explicit_h,
                rotation_angle=rotation_angle,
            )
        )
        nested = item.get("ChildControls")
        if isinstance(nested, list) and nested:
            _walk_hmi_controls(nested, left, top, loc_map, out)
        nested_iag = item.get("IagControls")
        if isinstance(nested_iag, list) and nested_iag:
            _walk_hmi_controls(nested_iag, left, top, loc_map, out)


def _parse_hmi_screen(
    obj: dict[str, Any],
    fallback_name: str,
    loc_map: dict[str, str],
) -> HmiScreen:
    controls: list[HmiControl] = []
    _walk_hmi_controls(obj.get("ChildControls"), 0.0, 0.0, loc_map, controls)
    _walk_hmi_controls(obj.get("IagControls"), 0.0, 0.0, loc_map, controls)

    positive_ctrls = [c for c in controls if c.left + c.width > 0 and c.top + c.height > 0]
    margin = 12.0
    max_right = max((c.left + c.width for c in positive_ctrls), default=0.0)
    max_bottom = max((c.top + c.height for c in positive_ctrls), default=0.0)

    raw_w = obj.get("Width")
    raw_h = obj.get("Height")
    width_f = _as_float(raw_w, 0.0) if raw_w is not None else 0.0
    height_f = _as_float(raw_h, 0.0) if raw_h is not None else 0.0
    width = (
        round(width_f)
        if width_f > 0
        else (max(160, min(2560, round(max_right + margin))) if positive_ctrls else 1280)
    )
    height = (
        round(height_f)
        if height_f > 0
        else (max(100, min(1600, round(max_bottom + margin))) if positive_ctrls else 800)
    )

    raw_idx = obj.get("PageIndex")
    page_index = (
        int(raw_idx)
        if isinstance(raw_idx, (int, float)) and not isinstance(raw_idx, bool)
        else None
    )
    fallback_label = f"Page{page_index}" if page_index is not None else "Screen"
    screen_name = str(obj.get("Name") or fallback_name or fallback_label)
    background = _color_to_hex(obj.get("Background")) or _color_to_hex(obj.get("Fill"))
    page_type = obj.get("PageType") if isinstance(obj.get("PageType"), str) else ""
    background_page = obj.get("BackgroundPage") if isinstance(obj.get("BackgroundPage"), str) else ""

    return HmiScreen(
        name=screen_name,
        page_index=page_index,
        width=width,
        height=height,
        background=background,
        controls=controls,
        page_type=page_type,
        background_page=background_page,
        events=_parse_hmi_events(obj.get("Events")),
    )


def _xml_child_text(parent: ET.Element, tag: str) -> str:
    for child in parent:
        if _local_tag(child.tag) == tag and child.text is not None:
            return child.text.strip()
    return ""


def _extract_hmi_alarm_group(
    obj: dict[str, Any],
    node: _OemEntity | None,
    fallback_name: str,
) -> dict[str, Any]:
    raw_alarms = obj.get("Alarms")
    alarm_list = raw_alarms if isinstance(raw_alarms, list) else []
    items: list[dict[str, str]] = []
    for entry in alarm_list[:200]:
        if not isinstance(entry, dict):
            continue
        items.append(
            {
                "name": str(entry.get("Name") or ""),
                "event_code": str(entry.get("EventCode") or ""),
                "expression": str(entry.get("Expression") or ""),
                "message": str(entry.get("Message") or ""),
            }
        )
    if node is not None and (node.entity_type or node.subtype):
        entity_type = f"{node.entity_type}|{node.subtype}".strip("|")
    else:
        entity_type = "AlarmGroup"
    return {
        "name": str(obj.get("Name") or fallback_name or ""),
        "entity_type": entity_type,
        "count": len(alarm_list),
        "items": items,
    }


def _extract_hmi_recipe_template(
    root: ET.Element,
    node: _OemEntity | None,
    fallback_name: str,
) -> dict[str, Any]:
    ingredients: list[dict[str, str]] = []
    for el in root.iter():
        if _local_tag(el.tag) == "IngredientTemplateModel" and len(ingredients) < 200:
            ingredients.append(
                {
                    "name": _xml_child_text(el, "Name"),
                    "data_type": _xml_child_text(el, "DataTypeName"),
                    "default_value": _xml_child_text(el, "DefaultValue"),
                    "variable": _xml_child_text(el, "Variable"),
                }
            )
    return {
        "name": (node.name if node is not None and node.name else "")
        or root.attrib.get("Name", "")
        or fallback_name,
        "entity_type": "HmiRecipeTemplate",
        "count": sum(1 for el in root.iter() if _local_tag(el.tag) == "IngredientTemplateModel"),
        "items": ingredients,
    }


def _extract_hmi_recipe_instances(
    root: ET.Element,
    node: _OemEntity | None,
    fallback_name: str,
) -> dict[str, Any]:
    instances: list[dict[str, str]] = []
    for el in root.iter():
        if _local_tag(el.tag) == "RecipeInstanceModel" and len(instances) < 200:
            instances.append(
                {
                    "name": _xml_child_text(el, "Name"),
                    "sequence_number": _xml_child_text(el, "SequenceNumber"),
                }
            )
    return {
        "name": (node.name if node is not None and node.name else "")
        or root.attrib.get("Name", "")
        or fallback_name,
        "entity_type": "HmiRecipeInstances",
        "count": sum(1 for el in root.iter() if _local_tag(el.tag) == "RecipeInstanceModel"),
        "items": instances,
    }


def _extract_hmi_dataset(
    root: ET.Element,
    node: _OemEntity | None,
    fallback_name: str,
) -> dict[str, Any]:
    variables: list[str] = []
    total_items = 0
    for el in root.iter():
        if _local_tag(el.tag) == "DataLoggingItemModel":
            total_items += 1
            vname = _xml_child_text(el, "VariableName")
            if vname and len(variables) < 200:
                variables.append(vname)
    return {
        "name": (node.name if node is not None and node.name else "")
        or root.attrib.get("Name", "")
        or fallback_name,
        "entity_type": "HmiDataSet",
        "count": total_items,
        "storage_type": _xml_child_text(root, "StorageType"),
        "timing_type": _xml_child_text(root, "TimingType"),
        "update_rate": _xml_child_text(root, "UpdateRate"),
        "max_records": _xml_child_text(root, "MaxNumberOfRecords"),
        "variables": variables,
    }


def _parse_xml_member(
    name: str,
    text: str,
    entities: dict[str, _OemEntity],
    pou_map: dict[str, PouInfo],
    project: Smc2Project,
    loc_map: dict[str, str] | None = None,
) -> None:
    stripped = text.lstrip()
    if not stripped:
        return

    stem = _member_stem(name)
    node = entities.get(stem)

    if stripped.startswith("[SLWD"):
        variables = _parse_slwd_variables(stripped)
        if not variables:
            return
        pou_node = _find_owning_pou(stem, entities) if node and node.entity_type == "Variables" else None
        if pou_node is not None:
            pou = _get_or_create_pou(pou_node, stem, pou_map, project)
            pou.variables.extend(variables)
        else:
            project.global_variables.extend(variables)
        return

    if stripped.startswith("{"):
        is_ladder, rung_count, invalid_count = _parse_ndjson_ladder(stripped)
        if is_ladder:
            pou_node = _find_owning_pou(stem, entities)
            pou = _get_or_create_pou(pou_node, stem, pou_map, project)
            pou.language = "LAD"
            pou.ladder_format = "ndjson"
            pou.rung_count += rung_count
            pou.raw_ladder_payload = text
            section_name = node.name if node is not None and node.name else stem
            section_id = node.entity_id if node is not None else stem
            pou.sections.append(
                LadderSection(
                    name=section_name,
                    entity_id=section_id,
                    ladder_format="ndjson",
                    rung_count=rung_count,
                    raw_payload=text,
                )
            )
            if invalid_count:
                project.warnings.append(
                    f"Invalid JSON line in Ladder member {name}: {invalid_count}"
                )
            return

        obj = json.loads(stripped)
        if isinstance(obj, dict):
            ent_type = node.entity_type if node is not None else ""
            ent_subtype = node.subtype if node is not None else ""
            is_alarm_entity = (
                ent_type.lower() in ("alarmgroup", "subalarmgroup", "hmialarms")
                or ent_subtype.lower() in ("alarmgroup", "subalarmgroup")
                or isinstance(obj.get("Alarms"), list)
            )
            if is_alarm_entity or any(k in obj for k in _HMI_JSON_KEYS):
                project.hmi.present = True
                is_graphical_entity = ent_type == "HmiPage" and ent_subtype == "GraphicalPage"
                is_non_visual_entity = ent_type.lower() in (
                    "alarmgroup",
                    "subalarmgroup",
                    "globalevents",
                    "hmialarms",
                ) or "alarm" in ent_subtype.lower()
                fallback_name = node.name if node is not None and node.name else ""
                if is_alarm_entity:
                    alarm_entry = _extract_hmi_alarm_group(obj, node, fallback_name or stem)
                    if alarm_entry["name"] or alarm_entry["count"]:
                        project.hmi.alarm_groups.append(alarm_entry)
                if is_graphical_entity and fallback_name and fallback_name not in project.hmi.graphical_pages:
                    project.hmi.graphical_pages.append(fallback_name)
                if not is_non_visual_entity and not is_alarm_entity and (
                    is_graphical_entity or any(k in obj for k in ("ChildControls", "IagControls"))
                ):
                    screen = _parse_hmi_screen(obj, fallback_name, loc_map or {})
                    if _is_visual_screen(screen):
                        if screen.name and screen.name not in project.hmi.graphical_pages:
                            project.hmi.graphical_pages.append(screen.name)
                        project.hmi.screens.append(screen)
        return

    if not stripped.startswith("<"):
        return

    root = parse_xml_safe(stripped)
    root_tag = _local_tag(root.tag)

    if root_tag == "LadderDiagram":
        rung_count = sum(
            1
            for el in root.iter()
            if _local_tag(el.tag) == "DiagramElement" and _elem_type_attr(el) == "Rung"
        )
        pou_node = _find_owning_pou(stem, entities)
        pou = _get_or_create_pou(pou_node, stem, pou_map, project)
        pou.language = "LAD"
        pou.ladder_format = "xml"
        pou.rung_count += rung_count
        pou.raw_ladder_payload = text
        section_name = node.name if node is not None and node.name else stem
        section_id = node.entity_id if node is not None else stem
        pou.sections.append(
            LadderSection(
                name=section_name,
                entity_id=section_id,
                ladder_format="xml",
                rung_count=rung_count,
                raw_payload=text,
            )
        )
        return

    if root_tag == "StructuredTextModel":
        st_text = ""
        for el in root.iter():
            if _local_tag(el.tag) == "Text" and el.text:
                st_text = el.text
                break
        pou_node = _find_owning_pou(stem, entities)
        pou = _get_or_create_pou(pou_node, stem, pou_map, project)
        pou.language = "ST"
        pou.st_source = st_text
        return

    if root_tag == "Variables":
        variables: list[VariableInfo] = []
        for el in root.iter():
            if _local_tag(el.tag) == "Variable":
                var = _parse_xml_variable(el)
                if var is not None:
                    variables.append(var)
        pou_node = _find_owning_pou(stem, entities) if node and node.entity_type == "Variables" else None
        if pou_node is not None:
            pou = _get_or_create_pou(pou_node, stem, pou_map, project)
            pou.variables.extend(variables)
        else:
            project.global_variables.extend(variables)
        return

    if root_tag == "Servo":
        project.servos.append(_parse_servo_xml(root))
        return

    if root_tag == "DeviceHmiInfo":
        project.hmi.present = True
        dev_name = root.attrib.get("Name", "") or (node.name if node is not None else "")
        if dev_name and dev_name not in project.hmi.devices:
            project.hmi.devices.append(dev_name)
        return

    if root_tag == "CodeEditorModel" and (
        node is not None and node.entity_type == "HmiPage" and node.subtype == "VisualBasicPage"
    ):
        project.hmi.present = True
        vb_text = ""
        for child in root:
            if _local_tag(child.tag) == "Text" and child.text is not None:
                vb_text = child.text
                break
        page_key = node.name or stem
        project.hmi.vb_sources[page_key] = vb_text
        return

    if root_tag == "RecipeTemplateModel":
        project.hmi.present = True
        project.hmi.recipes.append(_extract_hmi_recipe_template(root, node, stem))
        return

    if root_tag == "RecipeInstancesModel":
        project.hmi.present = True
        project.hmi.recipes.append(_extract_hmi_recipe_instances(root, node, stem))
        return

    if root_tag == "DataSetModel":
        project.hmi.present = True
        project.hmi.data_sets.append(_extract_hmi_dataset(root, node, stem))
        return

    if root_tag.endswith("MachinePersistRootModel"):
        for el in root.iter():
            if _local_tag(el.tag) == "AxisNames":
                for child in el:
                    axis_name = (child.text or "").strip()
                    if axis_name and axis_name not in project.scene_3d.axis_names:
                        project.scene_3d.axis_names.append(axis_name)
        return

    if root_tag == "data":
        _parse_data_xml(root, stem, node, entities, pou_map, project)


def _parse_data_xml(
    root: ET.Element,
    stem: str,
    node: _OemEntity | None,
    entities: dict[str, _OemEntity],
    pou_map: dict[str, PouInfo],
    project: Smc2Project,
) -> None:
    var_groups = [el for el in root.iter() if _local_tag(el.tag) == "VariableGroup"]
    if var_groups:
        variables: list[VariableInfo] = []
        for vg in var_groups:
            vg_group = vg.attrib.get("Name", vg.attrib.get("Group", ""))
            for child in vg:
                if _local_tag(child.tag) == "Variable":
                    var = _parse_xml_variable(child, default_group=vg_group)
                    if var is not None:
                        variables.append(var)
        pou_node = _find_owning_pou(stem, entities) if node and node.entity_type == "Variables" else None
        if pou_node is not None:
            pou = _get_or_create_pou(pou_node, stem, pou_map, project)
            pou.variables.extend(variables)
        else:
            project.global_variables.extend(variables)

    for child in root:
        if _local_tag(child.tag) == "DataType":
            project.data_types.append(_parse_xml_datatype(child))

    axis_sections: list[str] = []
    axis_details: dict[str, str] = {}
    for el in root.iter():
        tag = _local_tag(el.tag)
        if tag.startswith("NexAxis"):
            if tag not in axis_sections:
                axis_sections.append(tag)
            for k, v in el.attrib.items():
                axis_details[f"{tag}.{k}"] = v
    if axis_sections:
        project.axes.append(
            AxisInfo(
                name=node.name if node is not None else stem,
                entity_id=node.entity_id if node is not None else stem,
                sections=axis_sections,
                details=axis_details,
            )
        )

    programs_el = None
    task_details: dict[str, str] = {}
    for el in root.iter():
        tag = _local_tag(el.tag)
        if tag == "Programs":
            programs_el = el
        elif tag == "GeneralSettingsData":
            for k, v in el.attrib.items():
                task_details[k] = v
    if programs_el is not None:
        prog_names: list[str] = []
        for child in programs_el:
            pname = child.attrib.get("Name", "") or (child.text or "").strip()
            if pname:
                prog_names.append(pname)
        project.tasks.append(
            TaskInfo(
                name=node.name if node is not None else stem,
                entity_id=node.entity_id if node is not None else stem,
                programs=prog_names,
                details=task_details,
            )
        )


def _open_zip(source: str | Path | bytes | BinaryIO) -> zipfile.ZipFile:
    if isinstance(source, bytes):
        return zipfile.ZipFile(io.BytesIO(source), mode="r")
    if isinstance(source, (str, Path)):
        return zipfile.ZipFile(Path(source), mode="r")
    return zipfile.ZipFile(source, mode="r")


def load_smc2(source: str | Path | bytes | BinaryIO) -> Smc2Project:
    """Load an Omron Sysmac Studio (.smc2) archive from a path, bytes, or binary stream."""
    project = Smc2Project()

    with _open_zip(source) as zf:
        check_zip_limits(zf)
        total_read = 0

        def _read_info(info: zipfile.ZipInfo) -> bytes:
            nonlocal total_read
            data = read_zip_member_bounded(zf, info)
            total_read += len(data)
            if total_read > MAX_ZIP_TOTAL_BYTES:
                raise ValueError(
                    f"ZIP archive exceeds maximum total decompressed size ({MAX_ZIP_TOTAL_BYTES} bytes)"
                )
            return data

        infos = [info for info in zf.infolist() if not info.is_dir()]

        manifest_members: list[zipfile.ZipInfo] = []
        manifest2_members: list[zipfile.ZipInfo] = []
        oem_members: list[zipfile.ZipInfo] = []
        xml_members: list[zipfile.ZipInfo] = []

        for info in infos:
            lower = info.filename.lower()
            suffix = Path(lower).suffix

            if suffix == ".manifest":
                manifest_members.append(info)
            elif suffix == ".manifest2":
                manifest2_members.append(info)
            elif suffix == ".oem":
                oem_members.append(info)
            elif suffix == ".xml":
                xml_members.append(info)
            elif suffix == ".cxil2":
                continue
            elif suffix == ".obj":
                project.scene_3d.obj_count += 1
            elif suffix == ".mtl":
                project.scene_3d.mtl_count += 1
            elif suffix == ".extobj":
                project.scene_3d.extobj_count += 1
            elif suffix == ".hulobj":
                project.scene_3d.hulobj_count += 1
            elif suffix == ".xaml":
                project.hmi.present = True
                project.hmi.xaml_count += 1
            elif suffix in _IMAGE_EXTS:
                project.hmi.present = True
                project.hmi.asset_count += 1
            elif suffix in _SAFETY_BLOB_EXTS:
                # Safety binary companion (.bin/.meta/.model); inventory count only, never decode.
                project.safety.binary_blob_count += 1
                continue
            elif suffix == "":
                # Extensionless UUID binary blob; skip cleanly.
                continue

        # 1. Parse .manifest (with .manifest2 fallback)
        for info in manifest_members or manifest2_members:
            try:
                text = _decode_text(_read_info(info))
                _parse_manifest(text, project)
            except (ET.ParseError, UnicodeDecodeError, KeyError, zipfile.BadZipFile) as exc:
                project.warnings.append(f"Failed to parse manifest {info.filename}: {exc}")

        # 2. Parse .oem master entity tree
        entities: dict[str, _OemEntity] = {}
        for info in oem_members:
            try:
                text = _decode_text(_read_info(info))
                entities.update(_parse_oem(text, project))
            except (ET.ParseError, UnicodeDecodeError, KeyError, zipfile.BadZipFile) as exc:
                project.warnings.append(f"Failed to parse .oem {info.filename}: {exc}")

        # 3. First pass: collect LocalisationResourcesModel GUID -> text mappings
        loc_map: dict[str, str] = {}
        xml_texts: list[tuple[str, str]] = []
        for info in xml_members:
            try:
                raw = _read_info(info)
                if not raw:
                    continue
                if raw.startswith(_ZIP_MAGIC):
                    # Nested ZIP container inside .xml (e.g. Safety_SL5x00); classify as
                    # nested_zip and skip before UTF-8 decoding or XML parsing.
                    project.safety.nested_zip_xml_count += 1
                    continue
                text = _decode_text(raw)
                xml_texts.append((info.filename, text))
                _parse_localisation_resources(text, loc_map)
            except (UnicodeDecodeError, KeyError, zipfile.BadZipFile) as exc:
                project.warnings.append(f"Failed to read member {info.filename}: {exc}")

        # 4. Sniff and parse .xml payloads
        pou_map: dict[str, PouInfo] = {}
        for filename, text in xml_texts:
            try:
                _parse_xml_member(filename, text, entities, pou_map, project, loc_map=loc_map)
            except (
                ET.ParseError,
                json.JSONDecodeError,
                UnicodeDecodeError,
                KeyError,
                zipfile.BadZipFile,
            ) as exc:
                project.warnings.append(f"Failed to parse member {filename}: {exc}")

        project.scene_3d.present = (
            project.scene_3d.obj_count > 0 or bool(project.scene_3d.axis_names)
        )

        if (
            project.safety.features
            or project.safety.cip_safety_count
            or project.safety.fsoe_slave_count
            or project.safety.nested_zip_xml_count
            or project.safety.binary_blob_count
        ):
            project.safety.present = True
            project.warnings.append(
                "NX-SL5x00 safety metadata detected: signed/binary safety logic "
                "(.bin, .meta, .model, and nested-ZIP .xml payloads) is inventoried "
                "as metadata only and is never decoded or modified."
            )

    return project
