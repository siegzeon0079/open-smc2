"""Clean-room Omron Sysmac Studio (.smc2) -> Siemens TIA Portal (S7-1200/S7-1500) migration kit."""

from __future__ import annotations

import csv
import io
import re
import zipfile
from typing import Any

from .csv_export import sanitize_csv_cell
from .ladder_ast import parse_pou_ladder
from .plcopen import export_plcopen_xml
from .project import DataTypeInfo, PouInfo, Smc2Project, VariableInfo
from .st_export import render_pou_st

__all__ = [
    "SYSMAC_TO_TIA_TYPES",
    "analyze_tia_migration",
    "build_tia_migration_zip_bytes",
    "render_tia_migration_markdown",
    "render_tia_pou_scl",
    "render_tia_tag_table_csv",
    "render_tia_udt_scl",
]

SYSMAC_TO_TIA_TYPES: dict[str, str] = {
    "BOOL": "Bool",
    "BYTE": "Byte",
    "WORD": "Word",
    "DWORD": "DWord",
    "LWORD": "LWord",
    "SINT": "SInt",
    "INT": "Int",
    "DINT": "DInt",
    "LINT": "LInt",
    "USINT": "USInt",
    "UINT": "UInt",
    "UDINT": "UDInt",
    "ULINT": "ULInt",
    "REAL": "Real",
    "LREAL": "LReal",
    "STRING": "String",
    "TIME": "Time",
    "DATE": "Date",
    "DATE_AND_TIME": "DTL",
    "TIME_OF_DAY": "TOD",
}

_MC_RE = re.compile(r"\bMC_[A-Za-z0-9_]+\b")
_AT_IO_RE = re.compile(r"%[IQM]", re.IGNORECASE)
_GROUP_TO_SCL = {
    "VAR_INPUT": "VAR_INPUT",
    "VAR_OUTPUT": "VAR_OUTPUT",
    "VAR_IN_OUT": "VAR_IN_OUT",
    "VAR_TEMP": "VAR_TEMP",
    "VAR": "VAR",
}


def _slug(name: str, fallback: str = "item") -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9._-]+", "_", (name or "").strip()).strip("_")
    return cleaned or fallback


def _unique_archive_path(folder: str, stem: str, ext: str, used_lower: set[str]) -> str:
    candidate = f"{folder}/{stem}.{ext}"
    suffix = 2
    while candidate.lower() in used_lower:
        candidate = f"{folder}/{stem}_{suffix}.{ext}"
        suffix += 1
    used_lower.add(candidate.lower())
    return candidate


def map_sysmac_type_to_tia(type_name: str) -> str:
    """Map an Omron Sysmac Studio IEC type name to a Siemens TIA Portal type name."""
    cleaned = (type_name or "BOOL").strip()
    if not cleaned:
        return "Bool"
    upper = cleaned.upper()
    if upper in SYSMAC_TO_TIA_TYPES:
        return SYSMAC_TO_TIA_TYPES[upper]
    if upper.startswith("STRING[") and cleaned.endswith("]"):
        return f"String{cleaned[6:]}"
    return cleaned


def _format_tia_type_ref(type_name: str) -> str:
    mapped = map_sysmac_type_to_tia(type_name)
    if mapped in SYSMAC_TO_TIA_TYPES.values() or mapped.startswith("String["):
        return mapped
    return f'"{mapped}"'


def _format_scl_comment(text: str) -> str:
    if not text:
        return ""
    safe = text.replace("\r", " ").replace("\n", " ").strip()
    return f" // {safe}" if safe else ""


def _render_single_udt(dt: DataTypeInfo) -> str:
    name = dt.name or "UnnamedType"
    lines = [f'TYPE "{name}"', "VERSION : 0.1"]
    if dt.comment:
        lines.append(f"// {dt.comment.strip()}")
    if dt.members:
        lines.append("   STRUCT")
        for member in dt.members:
            if not member.name:
                continue
            mtype = _format_tia_type_ref(member.base_type or "INT")
            init_part = f" := {member.initial_value}" if member.initial_value else ""
            cmt = _format_scl_comment(member.comment)
            lines.append(f'      "{member.name}" : {mtype}{init_part};{cmt}')
        lines.append("   END_STRUCT;")
    else:
        base_ref = _format_tia_type_ref(dt.base_type or "INT")
        lines.append("   STRUCT")
        lines.append(f'      "Value" : {base_ref};')
        lines.append("   END_STRUCT;")
    lines.append("END_TYPE")
    return "\n".join(lines) + "\n"


def render_tia_udt_scl(project: Smc2Project) -> str:
    """Render all user-defined data types as TIA Portal External Source `.udt` text."""
    user_dts = [dt for dt in project.data_types if not dt.is_controller_defined and dt.name]
    if not user_dts:
        return "// No user-defined data types (UDTs) found in project.\n"
    return "\n\n".join(_render_single_udt(dt).rstrip() for dt in user_dts) + "\n"


def render_tia_pou_scl(pou: PouInfo, project: Smc2Project) -> str:
    """Render a PouInfo as a TIA Portal External Source `.scl` block."""
    kind = pou.kind
    name = pou.name or "UnnamedPOU"
    if kind == "Program":
        header = f'ORGANIZATION_BLOCK "{name}"'
        footer = "END_ORGANIZATION_BLOCK"
    elif kind == "FunctionBlock":
        header = f'FUNCTION_BLOCK "{name}"'
        footer = "END_FUNCTION_BLOCK"
    else:
        header = f'FUNCTION "{name}" : Void'
        footer = "END_FUNCTION"

    lines = [
        header,
        "{ S7_Optimized_Access := 'TRUE' }",
        "VERSION : 0.1",
        f"// Migrated from Omron Sysmac Studio ({project.controller_model or 'NJ/NX'}) via open-smc2",
    ]

    grouped: dict[str, list[VariableInfo]] = {}
    for var in pou.variables:
        if not var.name:
            continue
        sec = _GROUP_TO_SCL.get(var.group.upper(), "VAR")
        grouped.setdefault(sec, []).append(var)

    for sec in ("VAR_INPUT", "VAR_OUTPUT", "VAR_IN_OUT", "VAR_TEMP", "VAR"):
        sec_vars = grouped.get(sec)
        if not sec_vars:
            continue
        lines.append(f"   {sec}")
        for var in sec_vars:
            vtype = _format_tia_type_ref(var.data_type)
            init_part = f" := {var.initial_value}" if var.initial_value else ""
            cmt = _format_scl_comment(var.comment)
            lines.append(f'      "{var.name}" : {vtype}{init_part};{cmt}')
        lines.append("   END_VAR")

    lines.append("")
    lines.append("BEGIN")
    body = render_pou_st(pou).rstrip()
    if body:
        for b_line in body.splitlines():
            lines.append(f"\t{b_line}" if b_line.strip() else "")
    else:
        lines.append("\t// Empty POU body")
    lines.append(footer)
    return "\n".join(lines) + "\n"


def render_tia_tag_table_csv(project: Smc2Project) -> str:
    """Render user global variables as a TIA Portal PLC Tag Table CSV."""
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(
        ["Name", "Path", "Data Type", "Logical Address", "Comment", "Hmi Visible", "Hmi Accessible"]
    )
    table_path = "Default tag table"
    for var in project.global_variables:
        if not var.name or var.is_controller_var:
            continue
        writer.writerow(
            [
                sanitize_csv_cell(cell)
                for cell in [
                    var.name,
                    table_path,
                    map_sysmac_type_to_tia(var.data_type),
                    var.address or "",
                    var.comment or "",
                    "True",
                    "True",
                ]
            ]
        )
    return buf.getvalue()


def _collect_mc_calls(project: Smc2Project) -> list[str]:
    found: set[str] = set()
    all_pous = list(project.programs) + list(project.function_blocks) + list(project.functions)
    for pou in all_pous:
        if pou.st_source:
            for m in _MC_RE.findall(pou.st_source):
                found.add(m)
        if pou.language == "LAD" and (pou.sections or pou.raw_ladder_payload):
            for _sec_name, rungs in parse_pou_ladder(pou):
                for rung in rungs:
                    for node in rung.nodes:
                        if node.kind in ("fn", "fb") and node.name and node.name.upper().startswith("MC_"):
                            found.add(node.name)
    return sorted(found)


def analyze_tia_migration(project: Smc2Project) -> dict[str, Any]:
    """Return structured Omron Sysmac Studio -> Siemens TIA Portal readiness summary."""
    all_pous = list(project.programs) + list(project.function_blocks) + list(project.functions)
    user_dts = [dt for dt in project.data_types if not dt.is_controller_defined and dt.name]
    user_globals = [v for v in project.global_variables if not v.is_controller_var and v.name]
    at_bound = [v for v in user_globals if v.address and _AT_IO_RE.search(v.address)]
    mc_calls = _collect_mc_calls(project)

    checklist: list[dict[str, str]] = []
    if mc_calls:
        sample = ", ".join(mc_calls[:6])
        checklist.append(
            {
                "severity": "action",
                "category": "Motion",
                "item": f"PLCopen Motion calls ({len(mc_calls)}): {sample}",
                "recommendation": "Replace Omron MC_* instructions with Siemens Motion Control instructions wired to TO_PositioningAxis / TO_SpeedAxis Technology Objects.",
                "recommendation_es": "Reemplace las instrucciones MC_* de Omron por bloques Motion Control de Siemens vinculados a objetos tecnológicos TO_PositioningAxis / TO_SpeedAxis.",
            }
        )
    if project.axes or project.servos:
        checklist.append(
            {
                "severity": "action",
                "category": "Hardware",
                "item": f"EtherCAT motion hardware: {len(project.axes)} axes, {len(project.servos)} servos",
                "recommendation": "Re-map EtherCAT servo drives to PROFINET IO / IRT devices (e.g., SINAMICS S210/G120) and recreate axis kinematics in TIA Portal Technology Objects.",
                "recommendation_es": "Reasigne los servodrives EtherCAT a dispositivos PROFINET IO / IRT (p. ej., SINAMICS S210/G120) y recree los ejes en Objetos Tecnológicos de TIA Portal.",
            }
        )
    if at_bound:
        checklist.append(
            {
                "severity": "warning",
                "category": "I/O Tags",
                "item": f"{len(at_bound)} global tags with physical AT I/O addresses",
                "recommendation": "Verify imported %I/%Q/%M addresses in the TIA Portal PLC Tag Table after assigning S7-1200/S7-1500 I/O modules.",
                "recommendation_es": "Verifique las direcciones físicas %I/%Q/%M importadas en la tabla de variables de TIA Portal tras asignar los módulos de E/S S7-1200/S7-1500.",
            }
        )
    if project.hmi.present:
        scr_cnt = len(project.hmi.screens) or len(project.hmi.graphical_pages)
        checklist.append(
            {
                "severity": "action",
                "category": "HMI",
                "item": f"NA-HMI project ({scr_cnt} screens, {project.hmi.alarms_count} alarms)",
                "recommendation": "Rebuild operator screens and alarms in WinCC Unified or Comfort Panel using the exported SVG wireframes as visual reference.",
                "recommendation_es": "Reconstruya pantallas y alarmas de operador en WinCC Unified o Comfort Panel usando los bocetos SVG exportados como referencia visual.",
            }
        )
    if project.tasks:
        periods = [
            f"{t.name} ({t.details.get('Period', '?')} us)" if t.details.get("Period") else t.name
            for t in project.tasks
        ]
        checklist.append(
            {
                "severity": "info",
                "category": "Tasks",
                "item": f"{len(project.tasks)} task(s): {', '.join(periods)}",
                "recommendation": "Map the primary task to OB1 (Main) and periodic/high-speed tasks to Cyclic Interrupt OBs (e.g., OB30) matching scan intervals.",
                "recommendation_es": "Asigne la tarea principal a OB1 (Main) y las tareas periódicas a OBs de interrupción cíclica (p. ej., OB30) con el mismo intervalo.",
            }
        )
    if not checklist:
        checklist.append(
            {
                "severity": "info",
                "category": "Readiness",
                "item": "Pure logic project with no motion/HMI blockers",
                "recommendation": "Import tags/PLC_Tags.csv, udts/*.udt, and scl/*.scl directly via TIA Portal External Source Files.",
                "recommendation_es": "Importe tags/PLC_Tags.csv, udts/*.udt y scl/*.scl directamente mediante Archivos fuente externos en TIA Portal.",
            }
        )

    mappings = [
        {"omron": "Sysmac Studio NJ/NX", "siemens": "TIA Portal S7-1200 / S7-1500"},
        {"omron": "DATE_AND_TIME", "siemens": "DTL"},
        {"omron": "TIME_OF_DAY", "siemens": "TOD"},
        {"omron": "Primary / Periodic Task", "siemens": "OB1 / Cyclic Interrupt OB30"},
        {"omron": "EtherCAT Axis + MC_*", "siemens": "PROFINET IO + TO_PositioningAxis"},
        {"omron": "NA-Series HMI", "siemens": "WinCC Unified / Comfort Panel"},
    ]

    action_count = sum(1 for item in checklist if item["severity"] == "action")
    return {
        "solution": project.solution_name or "Untitled",
        "source_controller": project.controller_model or "NJ/NX",
        "counts": {
            "pous": len(all_pous),
            "udts": len(user_dts),
            "global_tags": len(user_globals),
            "tasks": len(project.tasks),
            "axes": len(project.axes),
            "mc_calls": len(mc_calls),
            "hmi_screens": len(project.hmi.screens) or len(project.hmi.graphical_pages),
            "actions": action_count,
        },
        "mc_calls": mc_calls,
        "checklist": checklist,
        "mappings": mappings,
    }


def render_tia_migration_markdown(project: Smc2Project) -> str:
    """Render a concise Omron -> Siemens TIA Portal migration guide (`MIGRATION_GUIDE.md`)."""
    analysis = analyze_tia_migration(project)
    counts = analysis["counts"]
    lines = [
        f"# TIA Portal Migration Guide — {analysis['solution']}",
        "",
        f"- **Source Controller:** Omron {analysis['source_controller']}",
        "- **Target Platform:** Siemens TIA Portal (S7-1200 / S7-1500)",
        f"- **POUs (`.scl`):** {counts['pous']}",
        f"- **UDTs (`.udt`):** {counts['udts']}",
        f"- **Global Tags (`PLC_Tags.csv`):** {counts['global_tags']}",
        f"- **Tasks (`OB`):** {counts['tasks']}",
        f"- **Axes / Motion Calls:** {counts['axes']} axes / {counts['mc_calls']} `MC_*` calls",
        f"- **HMI Screens:** {counts['hmi_screens']}",
        "",
        "## Actionable Checklist",
        "",
        "| Severity | Category | Item | Siemens TIA Portal Recommendation |",
        "| --- | --- | --- | --- |",
    ]
    for item in analysis["checklist"]:
        lines.append(
            f"| `{item['severity'].upper()}` | {item['category']} | {item['item']} | {item['recommendation']} |"
        )
    lines.extend(
        [
            "",
            "## Type & Concept Mapping",
            "",
            "| Omron Sysmac Studio | Siemens TIA Portal |",
            "| --- | --- |",
        ]
    )
    for row in analysis["mappings"]:
        lines.append(f"| {row['omron']} | {row['siemens']} |")
    lines.extend(
        [
            "",
            "## Import Order in TIA Portal",
            "",
            "1. Import `tags/PLC_Tags.csv` into **PLC tags -> Default tag table**.",
            "2. Import `udts/*.udt` via **External source files -> Generate blocks from source**.",
            "3. Import `scl/*.scl` via **External source files -> Generate blocks from source**.",
            "4. Verify I/O addresses, OB assignments, and any flagged Motion/HMI items above.",
            "",
        ]
    )
    return "\n".join(lines)


def build_tia_migration_zip_bytes(project: Smc2Project) -> bytes:
    """Build an in-memory `tia_migration.zip` bundle for Siemens TIA Portal import."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("MIGRATION_GUIDE.md", render_tia_migration_markdown(project).encode("utf-8"))
        zf.writestr("tags/PLC_Tags.csv", render_tia_tag_table_csv(project).encode("utf-8"))

        used_lower: set[str] = {"migration_guide.md", "tags/plc_tags.csv", "plcopen.xml"}

        user_dts = [dt for dt in project.data_types if not dt.is_controller_defined and dt.name]
        for dt in user_dts:
            arc_name = _unique_archive_path("udts", _slug(dt.name, "udt"), "udt", used_lower)
            zf.writestr(arc_name, _render_single_udt(dt).encode("utf-8"))

        all_pous = list(project.programs) + list(project.function_blocks) + list(project.functions)
        for pou in all_pous:
            arc_name = _unique_archive_path("scl", _slug(pou.name, "pou"), "scl", used_lower)
            zf.writestr(
                arc_name,
                render_tia_pou_scl(pou, project).encode("utf-8"),
            )

        zf.writestr("plcopen.xml", export_plcopen_xml(project).encode("utf-8"))
    return buf.getvalue()
