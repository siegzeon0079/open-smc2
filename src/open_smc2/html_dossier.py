"""Self-contained, offline ISA-101 HTML dossier renderer for Smc2Project."""

from __future__ import annotations

import base64
import html
import re
from typing import Any

from .hmi_svg import render_hmi_screen_svg
from .ladder_ast import parse_pou_ladder
from .ladder_svg import render_rung_svg
from .linter import LintFinding, lint_project, summarize_lint
from .plcopen import export_plcopen_xml
from .project import (
    AxisInfo,
    DataTypeInfo,
    DeviceInfo,
    HmiScreen,
    PouInfo,
    SafetyInfo,
    ServoInfo,
    Smc2Project,
    TaskInfo,
    VariableInfo,
)
from .sfc_svg import extract_sfc_model, render_sfc_svg
from .st_export import render_pou_st
from .tia_migration import (
    analyze_tia_migration,
    render_tia_pou_scl,
    render_tia_tag_table_csv,
    render_tia_udt_scl,
)
from .xref import XRefEntry, build_xref

I18N: dict[str, dict[str, str]] = {
    "en": {
        "doc_suffix": "open-smc2 Dossier",
        "brand_subtitle": "Offline .smc2 Inspector",
        "theme_toggle": "Toggle Theme",
        "nav_overview": "Overview",
        "nav_pous": "POUs",
        "nav_globals": "Global Variables",
        "tab_globals": "Globals",
        "nav_datatypes": "Data Types",
        "nav_xref": "Cross-Reference",
        "nav_lint": "Lint",
        "nav_plcopen": "PLCopen XML",
        "nav_tia": "TIA Migration",
        "nav_hardware": "Hardware & Motion",
        "tab_hardware": "Hardware",
        "nav_tasks": "Tasks",
        "nav_hmi": "NA-HMI",
        "nav_scene3d": "3D Scene",
        "nav_warnings": "Warnings",
        "kpi_solution": "Solution",
        "kpi_controller": "Controller",
        "kpi_pous": "POUs (Prog / FB / FN)",
        "kpi_rungs": "Total Rungs",
        "kpi_vars": "Variables (Global / POU)",
        "kpi_datatypes": "User Data Types",
        "kpi_motion": "Axes / Servos",
        "kpi_hmi": "NA-HMI",
        "kpi_scene3d": "3D Scene",
        "kpi_warnings": "Warnings",
        "present": "Present",
        "absent": "None",
        "unknown": "Unknown",
        "sec_pous": "Program Organization Units (POUs)",
        "filter_all": "All",
        "filter_program": "Programs",
        "filter_fb": "Function Blocks",
        "filter_fn": "Functions",
        "search_placeholder": "Filter by name, type, or comment...",
        "col_name": "Name",
        "col_kind": "Kind",
        "col_lang": "Language",
        "col_format": "Format",
        "col_rungs": "Rungs",
        "col_vars": "Vars",
        "col_type": "Data Type",
        "col_group": "Group",
        "col_address": "Address",
        "col_initial": "Initial",
        "col_flags": "Flags",
        "col_comment": "Comment",
        "col_base": "Base Type",
        "col_array": "Array",
        "col_length": "Length",
        "col_enum": "Enum",
        "col_members": "Members",
        "col_entity_type": "Entity Type",
        "col_subtype": "Subtype",
        "col_model": "Model",
        "col_family": "Family",
        "col_firmware": "Firmware",
        "col_vendor": "Vendor / Product / Rev",
        "col_sections": "Sections",
        "col_programs": "Programs",
        "col_details": "Details",
        "toggle_st_source": "Structured Text Source",
        "lines_label": "lines",
        "block_explorer": "Block Explorer",
        "global_filter_placeholder": "Filter POUs, variables, symbols...",
        "kpi_chip_pous": "POUs",
        "kpi_chip_rungs": "Rungs",
        "kpi_chip_globals": "Globals",
        "kpi_chip_udts": "UDT",
        "kpi_chip_axes": "Axis",
        "kpi_chip_axes_plural": "Axes",
        "kpi_chip_errors": "Errors",
        "kpi_chip_warnings": "Warnings",
        "kpi_chip_info": "Info",
        "toggle_local_vars": "Local Variables",
        "ladder_sections": "Ladder Logic",
        "view_lad": "LAD",
        "view_fbd": "FBD",
        "view_st": "ST",
        "view_sfc": "SFC",
        "view_default": "Default",
        "view_all_lad": "All LAD",
        "view_all_fbd": "All FBD",
        "view_all_st": "All ST",
        "copy_svg": "Copy SVG",
        "download_svg": "Download SVG",
        "copy_png": "Copy PNG",
        "copied": "Copied",
        "copy_st": "Copy",
        "download_st": "Download .st",
        "rung_label": "Rung",
        "sec_globals": "Global Variables",
        "sec_datatypes": "Data Types",
        "show_controller_vars": "Show built-in controller variables",
        "show_controller_types": "Show controller-defined data types",
        "sec_hardware": "Hardware & Motion",
        "sub_devices": "Devices & Modules",
        "sub_servos": "EtherCAT Servos",
        "sub_axes": "Motion Axes",
        "col_category": "Category",
        "hw_search_placeholder": "Filter devices, servos, axes...",
        "hw_dl_csv": "Download hardware.csv",
        "sec_tasks": "Tasks",
        "sec_hmi": "NA-HMI Inventory",
        "hmi_graphical_pages": "Graphical Pages",
        "hmi_vb_pages": "Visual Basic Pages",
        "hmi_alarms": "Alarms",
        "hmi_recipes": "Recipe Templates",
        "hmi_datalogs": "Data Logs",
        "hmi_xaml": "XAML Layouts",
        "hmi_assets": "Image Assets",
        "hmi_devices": "HMI Devices",
        "hmi_screens": "Screen Wireframes",
        "hmi_controls": "controls",
        "hmi_controls_toggle": "Controls & Captions",
        "hmi_col_control": "Control",
        "hmi_col_caption": "Caption",
        "hmi_col_bounds": "Bounds (X, Y, W, H)",
        "hmi_col_type": "Widget Type",
        "hmi_events": "events",
        "hmi_animations": "animations",
        "hmi_events_toggle": "Events & Actions",
        "hmi_animations_toggle": "Animations",
        "hmi_col_binding": "Binding / Expression",
        "hmi_col_rotation": "Rotation",
        "hmi_col_events": "Events",
        "hmi_col_animations": "Animations",
        "hmi_col_source": "Source",
        "hmi_col_event": "Event",
        "hmi_col_action": "Action",
        "hmi_col_target": "Target / Parameter",
        "hmi_col_expr": "Expression",
        "hmi_col_hv_expr": "H / V Expression",
        "hmi_col_dir": "Direction",
        "hmi_col_color": "On Color",
        "hmi_vb_sources_title": "VB.NET Code-Behind (Read-Only)",
        "hmi_vb_readonly_note": "Extracted from archive as HTML-escaped text for inspection only; never executed.",
        "hmi_alarm_groups_title": "Alarms",
        "hmi_recipes_title": "Recipes",
        "hmi_datasets_title": "Data Logging",
        "hmi_col_name": "Name",
        "hmi_col_entity_type": "Entity Type",
        "hmi_col_count": "Items",
        "hmi_col_details": "Details",
        "hmi_page_type": "Page Type",
        "hmi_bg_page": "Background Page",
        "sec_safety": "Safety Controller (Metadata Only)",
        "safety_metadata_badge": "METADATA ONLY",
        "safety_note": "Signed/binary NX-SL5x00 safety payloads (.bin, .meta, .model, and nested-ZIP .xml) are inventoried as metadata only and never decoded or modified.",
        "safety_features": "Safety Features",
        "safety_cip_count": "CIP Safety Connections",
        "safety_fsoe_count": "FSoE Slaves",
        "safety_nested_zip": "Nested-ZIP XML Payloads",
        "safety_binary_blobs": "Binary Safety Blobs",
        "sec_scene3d": "3D Scene Inventory",
        "scene_obj": ".obj Meshes",
        "scene_mtl": ".mtl Materials",
        "scene_extobj": ".extobj Files",
        "scene_hulobj": ".hulobj Hulls",
        "scene_axes": "Scene Axis Names",
        "scene_wave2_note": "Interactive 3D scene embedding arrives in Wave 2 via smc2-3d-viewer.",
        "sec_xref": "Cross-Reference (XRef)",
        "xref_search_placeholder": "Filter symbols, POUs, or scope...",
        "xref_reads": "R",
        "xref_writes": "W",
        "xref_calls": "CALL",
        "sec_lint": "Static PLC Lint",
        "lint_col_rule": "Rule",
        "lint_col_severity": "Severity",
        "lint_col_pou_loc": "POU / Location",
        "lint_col_message": "Message",
        "lint_all": "ALL",
        "lint_error": "ERROR",
        "lint_warning": "WARNING",
        "lint_info": "INFO",
        "lint_empty": "No lint findings detected.",
        "sec_plcopen": "PLCopen TC6 XML 2.01",
        "dl_plcopen": "Download",
        "sec_tia": "Siemens TIA Portal Migration",
        "tia_kpi_pous": "POUs (.scl)",
        "tia_kpi_udts": "UDTs (.udt)",
        "tia_kpi_tags": "Global Tags",
        "tia_kpi_tasks": "Tasks (OB)",
        "tia_kpi_actions": "Action Items",
        "tia_col_severity": "Severity",
        "tia_col_category": "Category",
        "tia_col_item": "Item",
        "tia_col_rec": "Siemens TIA Portal Recommendation",
        "tia_preview_scl": "Sample SCL External Source",
        "tia_preview_udt": "UDT External Source",
        "tia_preview_csv": "PLC Tag Table CSV",
        "launch_3d_viewer": "Launch 3D Viewer",
        "focus_in_3d": "Focus in 3D",
        "sec_warnings": "Parser Warnings",
        "empty_none": "No items recorded.",
        "flag_retain": "RETAIN",
        "flag_const": "CONST",
        "flag_ctrl": "SYS",
        "badge_user": "USER",
        "footer_note": "Generated offline by open-smc2 (MIT, stdlib-only).",
        "footer_disclaimer": "open-smc2 is an independent clean-room open-source project and is not affiliated with or endorsed by OMRON Corporation, Siemens AG, or PLCopen. OMRON, Sysmac Studio, NA-Series, Siemens, SIMATIC, TIA Portal, and PLCopen are trademarks of their respective owners.",
    },
    "es": {
        "doc_suffix": "Dossier open-smc2",
        "brand_subtitle": "Inspector offline de .smc2",
        "theme_toggle": "Cambiar tema",
        "nav_overview": "Resumen",
        "nav_pous": "POUs",
        "nav_globals": "Variables globales",
        "tab_globals": "Globales",
        "nav_datatypes": "Tipos de datos",
        "nav_xref": "Referencia cruzada",
        "nav_lint": "Diagnóstico",
        "nav_plcopen": "PLCopen XML",
        "nav_tia": "Migración TIA",
        "nav_hardware": "Hardware y movimiento",
        "tab_hardware": "Hardware",
        "nav_tasks": "Tareas",
        "nav_hmi": "NA-HMI",
        "nav_scene3d": "Escena 3D",
        "nav_warnings": "Advertencias",
        "kpi_solution": "Solución",
        "kpi_controller": "Controlador",
        "kpi_pous": "POUs (Prog / FB / FN)",
        "kpi_rungs": "Total de renglones",
        "kpi_vars": "Variables (Globales / POU)",
        "kpi_datatypes": "Tipos de datos de usuario",
        "kpi_motion": "Ejes / Servos",
        "kpi_hmi": "NA-HMI",
        "kpi_scene3d": "Escena 3D",
        "kpi_warnings": "Advertencias",
        "present": "Presente",
        "absent": "Ninguno",
        "unknown": "Desconocido",
        "sec_pous": "Unidades de organización de programa (POUs)",
        "filter_all": "Todos",
        "filter_program": "Programas",
        "filter_fb": "Bloques de funciones",
        "filter_fn": "Funciones",
        "search_placeholder": "Filtrar por nombre, tipo o comentario...",
        "col_name": "Nombre",
        "col_kind": "Tipo",
        "col_lang": "Idioma",
        "col_format": "Formato",
        "col_rungs": "Renglones",
        "col_vars": "Variables",
        "col_type": "Tipo de datos",
        "col_group": "Grupo",
        "col_address": "Dirección",
        "col_initial": "Inicial",
        "col_flags": "Indicadores",
        "col_comment": "Comentario",
        "col_base": "Tipo base",
        "col_array": "Matriz",
        "col_length": "Longitud",
        "col_enum": "Enumeración",
        "col_members": "Miembros",
        "col_entity_type": "Tipo de entidad",
        "col_subtype": "Subtipo",
        "col_model": "Modelo",
        "col_family": "Familia",
        "col_firmware": "Firmware",
        "col_vendor": "Proveedor / Producto / Rev.",
        "col_sections": "Secciones",
        "col_programs": "Programas",
        "col_details": "Detalles",
        "toggle_st_source": "Código fuente de texto estructurado",
        "lines_label": "líneas",
        "block_explorer": "Explorador de bloques",
        "global_filter_placeholder": "Filtrar POUs, variables, símbolos...",
        "kpi_chip_pous": "POUs",
        "kpi_chip_rungs": "Renglones",
        "kpi_chip_globals": "Globales",
        "kpi_chip_udts": "UDT",
        "kpi_chip_axes": "Eje",
        "kpi_chip_axes_plural": "Ejes",
        "kpi_chip_errors": "Errores",
        "kpi_chip_warnings": "Advertencias",
        "kpi_chip_info": "Info",
        "toggle_local_vars": "Variables locales",
        "ladder_sections": "Lógica de escalera",
        "view_lad": "LAD",
        "view_fbd": "FBD",
        "view_st": "ST",
        "view_sfc": "SFC",
        "view_default": "Predeterminado",
        "view_all_lad": "Todo LAD",
        "view_all_fbd": "Todo FBD",
        "view_all_st": "Todo ST",
        "copy_svg": "Copiar SVG",
        "download_svg": "Descargar SVG",
        "copy_png": "Copiar PNG",
        "copied": "Copiado",
        "copy_st": "Copiar",
        "download_st": "Descargar .st",
        "rung_label": "Renglón",
        "sec_globals": "Variables globales",
        "sec_datatypes": "Tipos de datos",
        "show_controller_vars": "Mostrar variables integradas del controlador",
        "show_controller_types": "Mostrar tipos de datos definidos por el controlador",
        "sec_hardware": "Hardware y movimiento",
        "sub_devices": "Dispositivos y módulos",
        "sub_servos": "Servos EtherCAT",
        "sub_axes": "Ejes de movimiento",
        "col_category": "Categoría",
        "hw_search_placeholder": "Filtrar dispositivos, servos, ejes...",
        "hw_dl_csv": "Descargar hardware.csv",
        "sec_tasks": "Tareas",
        "sec_hmi": "Inventario NA-HMI",
        "hmi_graphical_pages": "Páginas gráficas",
        "hmi_vb_pages": "Páginas de Visual Basic",
        "hmi_alarms": "Alarmas",
        "hmi_recipes": "Plantillas de recetas",
        "hmi_datalogs": "Registros de datos",
        "hmi_xaml": "Diseños XAML",
        "hmi_assets": "Recursos de imagen",
        "hmi_devices": "Dispositivos HMI",
        "hmi_screens": "Bocetos de pantalla",
        "hmi_controls": "controles",
        "hmi_controls_toggle": "Controles y leyendas",
        "hmi_col_control": "Control",
        "hmi_col_caption": "Leyenda",
        "hmi_col_bounds": "Límites (X, Y, An, Al)",
        "hmi_col_type": "Tipo de widget",
        "hmi_events": "eventos",
        "hmi_animations": "animaciones",
        "hmi_events_toggle": "Eventos y acciones",
        "hmi_animations_toggle": "Animaciones",
        "hmi_col_binding": "Enlace / Expresión",
        "hmi_col_rotation": "Rotación",
        "hmi_col_events": "Eventos",
        "hmi_col_animations": "Animaciones",
        "hmi_col_source": "Origen",
        "hmi_col_event": "Evento",
        "hmi_col_action": "Acción",
        "hmi_col_target": "Destino / Parámetro",
        "hmi_col_expr": "Expresión",
        "hmi_col_hv_expr": "Expresión H / V",
        "hmi_col_dir": "Dirección",
        "hmi_col_color": "Color activo",
        "hmi_vb_sources_title": "Código VB.NET (Solo Lectura)",
        "hmi_vb_readonly_note": "Extraído del archivo como texto escapado para inspección únicamente; nunca se ejecuta.",
        "hmi_alarm_groups_title": "Alarmas",
        "hmi_recipes_title": "Recetas",
        "hmi_datasets_title": "Registro de Datos",
        "hmi_col_name": "Nombre",
        "hmi_col_entity_type": "Tipo de entidad",
        "hmi_col_count": "Elementos",
        "hmi_col_details": "Detalles",
        "hmi_page_type": "Tipo de página",
        "hmi_bg_page": "Página de fondo",
        "sec_safety": "Controlador de Seguridad (Solo Metadatos)",
        "safety_metadata_badge": "SOLO METADATOS",
        "safety_note": "Los archivos binarios/firmados de seguridad NX-SL5x00 (.bin, .meta, .model y .xml ZIP anidados) se inventarian solo como metadatos y nunca se decodifican ni modifican.",
        "safety_features": "Funciones de seguridad",
        "safety_cip_count": "Conexiones CIP Safety",
        "safety_fsoe_count": "Esclavos FSoE",
        "safety_nested_zip": "XML con ZIP anidado",
        "safety_binary_blobs": "Archivos binarios de seguridad",
        "sec_scene3d": "Inventario de escena 3D",
        "scene_obj": "Mallas .obj",
        "scene_mtl": "Materiales .mtl",
        "scene_extobj": "Archivos .extobj",
        "scene_hulobj": "Carcasas .hulobj",
        "scene_axes": "Nombres de ejes de escena",
        "scene_wave2_note": "La integración interactiva de escenas 3D llegará en Wave 2 mediante smc2-3d-viewer.",
        "sec_xref": "Referencia cruzada (XRef)",
        "xref_search_placeholder": "Filtrar símbolos, POUs o ámbito...",
        "xref_reads": "L",
        "xref_writes": "E",
        "xref_calls": "LLAM.",
        "sec_lint": "Diagnóstico estático PLC",
        "lint_col_rule": "Regla",
        "lint_col_severity": "Severidad",
        "lint_col_pou_loc": "POU / Ubicación",
        "lint_col_message": "Mensaje",
        "lint_all": "TODOS",
        "lint_error": "ERROR",
        "lint_warning": "ADVERTENCIA",
        "lint_info": "INFO",
        "lint_empty": "Sin hallazgos de diagnóstico.",
        "sec_plcopen": "PLCopen TC6 XML 2.01",
        "dl_plcopen": "Descargar",
        "sec_tia": "Migración a Siemens TIA Portal",
        "tia_kpi_pous": "POUs (.scl)",
        "tia_kpi_udts": "UDTs (.udt)",
        "tia_kpi_tags": "Tags globales",
        "tia_kpi_tasks": "Tareas (OB)",
        "tia_kpi_actions": "Acciones",
        "tia_col_severity": "Severidad",
        "tia_col_category": "Categoría",
        "tia_col_item": "Elemento",
        "tia_col_rec": "Recomendación Siemens TIA Portal",
        "tia_preview_scl": "Fuente externa SCL de ejemplo",
        "tia_preview_udt": "Fuente externa UDT",
        "tia_preview_csv": "CSV de tabla de tags PLC",
        "launch_3d_viewer": "Abrir visor 3D",
        "focus_in_3d": "Enfocar en 3D",
        "sec_warnings": "Advertencias del analizador",
        "empty_none": "No se registraron elementos.",
        "flag_retain": "RETAIN",
        "flag_const": "CONST",
        "flag_ctrl": "SYS",
        "badge_user": "USUARIO",
        "footer_note": "Generado sin conexión por open-smc2 (MIT, solo stdlib).",
        "footer_disclaimer": "open-smc2 es un proyecto independiente de código abierto (clean-room) y no está afiliado ni respaldado por OMRON Corporation, Siemens AG ni PLCopen. OMRON, Sysmac Studio, NA-Series, Siemens, SIMATIC, TIA Portal y PLCopen son marcas registradas de sus respectivos propietarios.",
    },
}


def _tr(lang: str) -> dict[str, str]:
    return I18N.get(lang, I18N["en"])


def _esc(value: Any) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def _var_flags(v: VariableInfo, t: dict[str, str]) -> str:
    badges: list[str] = []
    if v.retained:
        badges.append(f'<span class="badge badge-warn">{_esc(t["flag_retain"])}</span>')
    if v.constant:
        badges.append(f'<span class="badge badge-info">{_esc(t["flag_const"])}</span>')
    if v.is_controller_var:
        badges.append(f'<span class="badge badge-muted">{_esc(t["flag_ctrl"])}</span>')
    return " ".join(badges) if badges else '<span class="muted">-</span>'


def _render_var_table(
    variables: list[VariableInfo],
    t: dict[str, str],
    table_id: str = "",
    mark_controller: bool = False,
) -> str:
    if not variables:
        return f'<p class="empty-msg">{_esc(t["empty_none"])}</p>'
    id_attr = f' id="{_esc(table_id)}"' if table_id else ""
    rows: list[str] = []
    for v in variables:
        ctrl_attr = ' data-ctrl="1"' if (mark_controller and v.is_controller_var) else ' data-ctrl="0"'
        hidden_cls = ' class="is-ctrl-row hidden-row"' if (mark_controller and v.is_controller_var) else ""
        search_val = _esc(f"{v.name} {v.data_type} {v.group} {v.address} {v.comment}".lower())
        rows.append(
            f'<tr{ctrl_attr}{hidden_cls} data-search="{search_val}">'
            f'<td class="mono">{_esc(v.name)}</td>'
            f'<td class="mono">{_esc(v.data_type)}</td>'
            f'<td>{_esc(v.group)}</td>'
            f'<td class="mono">{_esc(v.address)}</td>'
            f'<td class="mono">{_esc(v.initial_value)}</td>'
            f'<td>{_var_flags(v, t)}</td>'
            f'<td>{_esc(v.comment)}</td>'
            f"</tr>"
        )
    body = "\n".join(rows)
    return (
        f'<div class="table-wrap"><table class="data-table"{id_attr}>'
        "<thead><tr>"
        f'<th>{_esc(t["col_name"])}</th>'
        f'<th>{_esc(t["col_type"])}</th>'
        f'<th>{_esc(t["col_group"])}</th>'
        f'<th>{_esc(t["col_address"])}</th>'
        f'<th>{_esc(t["col_initial"])}</th>'
        f'<th>{_esc(t["col_flags"])}</th>'
        f'<th>{_esc(t["col_comment"])}</th>'
        "</tr></thead>"
        f"<tbody>{body}</tbody></table></div>"
    )


_ST_TOKEN_RE = re.compile(
    r"(\(\*[\s\S]*?\*\)|//[^\n]*|\b(?:IF|THEN|ELSE|ELSIF|END_IF|CASE|OF|END_CASE|FOR|TO|BY|DO|END_FOR|WHILE|END_WHILE|REPEAT|UNTIL|END_REPEAT|AND|OR|XOR|NOT|TRUE|FALSE|RETURN|EXIT|VAR|VAR_INPUT|VAR_OUTPUT|VAR_IN_OUT|END_VAR)\b|\b\d+(?:\.\d+)?\b|:=)",
    re.IGNORECASE,
)


def _highlight_st(source: str) -> str:
    """Lightweight stdlib IEC 61131-3 ST syntax highlighter."""
    escaped = html.escape(source or "", quote=False)

    def _repl(match: re.Match[str]) -> str:
        tok = match.group(0)
        if tok.startswith(("(*", "//")):
            return f'<span class="st-cmt">{tok}</span>'
        if tok == ":=":
            return '<span class="st-op">:=</span>'
        if tok[0].isdigit():
            return f'<span class="st-num">{tok}</span>'
        return f'<span class="st-kw">{tok}</span>'

    return _ST_TOKEN_RE.sub(_repl, escaped)


def _slug_filename(name: str) -> str:
    return re.sub(r"[^a-zA-Z0-9._-]+", "_", name or "item").strip("_") or "item"


def _render_pou_card(pou: PouInfo, t: dict[str, str], idx: int = 0, lang: str = "en") -> str:
    fmt_label = pou.ladder_format.upper() if pou.ladder_format else "-"
    lang_badge_cls = "badge-info" if pou.language == "LAD" else ("badge-accent" if pou.language == "ST" else "badge-muted")
    search_val = _esc(f"{pou.name} {pou.kind} {pou.language} {pou.ladder_format}".lower())

    sfc_model = extract_sfc_model(pou, lang=lang)
    sfc_svg_html = render_sfc_svg(sfc_model, lang=lang) if sfc_model is not None else ""

    extras: list[str] = []
    has_ladder_rungs = False
    if pou.language == "LAD" and (pou.sections or pou.raw_ladder_payload):
        parsed_sections = [(sec_name, rungs) for sec_name, rungs in parse_pou_ladder(pou) if rungs]
        single_section = len(parsed_sections) == 1
        for sec_name, rungs in parsed_sections:
            has_ladder_rungs = True
            open_attr = "" if len(rungs) > 10 else " open"
            rung_cards: list[str] = []
            for rung in rungs:
                lad_svg = render_rung_svg(rung, mode="lad")
                fbd_svg = render_rung_svg(rung, mode="fbd")
                comment_sep = (
                    f' — <span class="rung-comment">{_esc(rung.comment)}</span>'
                    if rung.comment
                    else ""
                )
                svg_fname = _esc(_slug_filename(f"{pou.name}_{sec_name}_rung_{rung.number}") + ".svg")
                copied_lbl = _esc(t.get("copied", "Copied"))
                rung_cards.append(
                    '<div class="rung-card">'
                    '<div class="rung-header">'
                    f'<span class="rung-title"><strong>{_esc(t.get("rung_label", "Rung"))} {rung.number}</strong>{comment_sep}</span>'
                    '<div class="rung-actions">'
                    f'<button type="button" class="btn" data-copy-png="{svg_fname.replace(".svg", ".png")}" data-copied-label="{copied_lbl}">{_esc(t.get("copy_png", "Copy PNG"))}</button>'
                    "</div>"
                    "</div>"
                    f'<div class="rung-svg-wrap rung-body" data-view="lad">{lad_svg}</div>'
                    f'<div class="rung-svg-wrap rung-body" data-view="fbd" style="display:none">{fbd_svg}</div>'
                    "</div>"
                )
            if single_section:
                extras.append(
                    f'<div class="ladder-section ladder-section-flat">'
                    f'<div class="rung-list">{"".join(rung_cards)}</div>'
                    "</div>"
                )
            else:
                extras.append(
                    f'<details class="disclosure ladder-section"{open_attr}>'
                    f'<summary class="section-summary-neutral">{_esc(t.get("ladder_sections", "Ladder Logic"))}: '
                    f'<span class="mono">{_esc(sec_name)}</span> ({len(rungs)})</summary>'
                    f'<div class="rung-list">{"".join(rung_cards)}</div>'
                    "</details>"
                )
    if pou.st_source:
        line_count = len(pou.st_source.splitlines())
        st_fname = _esc(_slug_filename(pou.name) + ".st")
        copied_lbl = _esc(t.get("copied", "Copied"))
        st_card_html = (
            '<div class="st-card">'
            '<div class="st-header">'
            f'<span class="st-title">{_esc(t["toggle_st_source"])} ({line_count} {_esc(t.get("lines_label", "lines"))})</span>'
            '<div class="rung-actions">'
            f'<button type="button" class="btn btn-sm" data-copy-st data-copied-label="{copied_lbl}">{_esc(t.get("copy_st", "Copy"))}</button>'
            f'<button type="button" class="btn btn-sm btn-primary" data-dl-st="{st_fname}">{_esc(t.get("download_st", "Download .st"))}</button>'
            "</div>"
            "</div>"
            f'<textarea class="st-raw" hidden>{_esc(pou.st_source)}</textarea>'
            f'<pre class="code-block st-code"><code>{_highlight_st(pou.st_source)}</code></pre>'
            "</div>"
        )
        if sfc_svg_html and not has_ladder_rungs:
            extras.append(f'<div class="rung-st-wrap" data-view="st">{st_card_html}</div>')
        else:
            extras.append(st_card_html)
    if pou.variables:
        extras.append(
            '<details class="disclosure">'
            f'<summary>{_esc(t["toggle_local_vars"])} ({len(pou.variables)})</summary>'
            f'{_render_var_table(pou.variables, t)}'
            "</details>"
        )

    pou_switcher_html = ""
    if has_ladder_rungs:
        translated_st = render_pou_st(pou)
        st_line_count = len(translated_st.splitlines())
        st_fname = _esc(_slug_filename(pou.name) + ".st")
        copied_lbl = _esc(t.get("copied", "Copied"))
        extras.insert(
            0,
            '<div class="rung-st-wrap" data-view="st" style="display:none">'
            '<div class="st-card">'
            '<div class="st-header">'
            f'<span class="st-title">{_esc(t["toggle_st_source"])} ({st_line_count} {_esc(t.get("lines_label", "lines"))})</span>'
            '<div class="rung-actions">'
            f'<button type="button" class="btn btn-sm" data-copy-st data-copied-label="{copied_lbl}">{_esc(t.get("copy_st", "Copy"))}</button>'
            f'<button type="button" class="btn btn-sm btn-primary" data-dl-st="{st_fname}">{_esc(t.get("download_st", "Download .st"))}</button>'
            "</div>"
            "</div>"
            f'<textarea class="st-raw" hidden>{_esc(translated_st)}</textarea>'
            f'<pre class="code-block st-code"><code>{_highlight_st(translated_st)}</code></pre>'
            "</div>"
            "</div>",
        )
        sfc_btn_html = (
            f'<button type="button" class="btn btn-sm" data-lad-mode="sfc">{_esc(t.get("view_sfc", "SFC"))}</button>'
            if sfc_svg_html
            else ""
        )
        if sfc_svg_html:
            extras.insert(
                0,
                '<div class="rung-sfc-wrap" data-view="sfc" style="display:none">'
                f'<div class="sfc-card">{sfc_svg_html}</div>'
                "</div>",
            )
        pou_switcher_html = (
            '<div class="seg-toggle pou-view-toggle" role="group" aria-label="View mode">'
            f'<button type="button" class="btn btn-sm active" data-lad-mode="lad">{_esc(t.get("view_lad", "LAD"))}</button>'
            f'<button type="button" class="btn btn-sm" data-lad-mode="fbd">{_esc(t.get("view_fbd", "FBD"))}</button>'
            f'<button type="button" class="btn btn-sm" data-lad-mode="st">{_esc(t.get("view_st", "ST"))}</button>'
            f"{sfc_btn_html}"
            "</div>"
        )
    elif sfc_svg_html:
        extras.insert(
            0,
            '<div class="rung-sfc-wrap" data-view="sfc" style="display:none">'
            f'<div class="sfc-card">{sfc_svg_html}</div>'
            "</div>",
        )
        pou_switcher_html = (
            '<div class="seg-toggle pou-view-toggle" role="group" aria-label="View mode">'
            f'<button type="button" class="btn btn-sm active" data-lad-mode="st">{_esc(t.get("view_st", "ST"))}</button>'
            f'<button type="button" class="btn btn-sm" data-lad-mode="sfc">{_esc(t.get("view_sfc", "SFC"))}</button>'
            "</div>"
        )

    extras_html = "\n".join(extras)
    return (
        f'<article class="pou-card" data-pou-idx="{idx}" data-kind="{_esc(pou.kind)}" data-search="{search_val}">'
        '<div class="pou-header pou-head">'
        '<div class="pou-title-row">'
        f'<span class="pou-name">{_esc(pou.name)}</span>'
        f'<span class="badge badge-muted">{_esc(pou.kind)}</span>'
        f'<span class="badge {lang_badge_cls}">{_esc(pou.language)}</span>'
        "</div>"
        '<div class="pou-head-right">'
        '<div class="pou-meta">'
        f'<span><strong>{_esc(t["col_format"])}:</strong> {_esc(fmt_label)}</span>'
        f'<span><strong>{_esc(t["col_rungs"])}:</strong> {pou.rung_count}</span>'
        f'<span><strong>{_esc(t["col_vars"])}:</strong> {len(pou.variables)}</span>'
        "</div>"
        f"{pou_switcher_html}"
        "</div>"
        "</div>"
        f"{extras_html}"
        "</article>"
    )


def _render_datatype_table(data_types: list[DataTypeInfo], t: dict[str, str]) -> str:
    if not data_types:
        return f'<p class="empty-msg">{_esc(t["empty_none"])}</p>'
    ordered = sorted(data_types, key=lambda d: (d.is_controller_defined, d.name.lower()))
    rows: list[str] = []
    for dt in ordered:
        ctrl_attr = ' data-ctrl="1"' if dt.is_controller_defined else ' data-ctrl="0"'
        hidden_cls = ' class="is-ctrl-row hidden-row"' if dt.is_controller_defined else ""
        member_names = ", ".join(m.name for m in dt.members if m.name)
        origin_badge = (
            f'<span class="badge badge-muted">{_esc(t["flag_ctrl"])}</span>'
            if dt.is_controller_defined
            else f'<span class="badge badge-info">{_esc(t["badge_user"])}</span>'
        )
        search_val = _esc(f"{dt.name} {dt.base_type} {dt.comment} {member_names}".lower())
        rows.append(
            f'<tr{ctrl_attr}{hidden_cls} data-search="{search_val}">'
            f'<td class="mono">{_esc(dt.name)} {origin_badge}</td>'
            f'<td class="mono">{_esc(dt.base_type)}</td>'
            f'<td class="mono">{_esc(dt.array_type)}</td>'
            f'<td class="mono">{_esc(dt.length)}</td>'
            f'<td class="mono">{_esc(dt.enum_value)}</td>'
            f'<td class="mono">{_esc(member_names) if member_names else "-"}</td>'
            f'<td>{_esc(dt.comment)}</td>'
            "</tr>"
        )
    body = "\n".join(rows)
    return (
        '<div class="table-wrap"><table class="data-table" id="datatypes-table">'
        "<thead><tr>"
        f'<th>{_esc(t["col_name"])}</th>'
        f'<th>{_esc(t["col_base"])}</th>'
        f'<th>{_esc(t["col_array"])}</th>'
        f'<th>{_esc(t["col_length"])}</th>'
        f'<th>{_esc(t["col_enum"])}</th>'
        f'<th>{_esc(t["col_members"])}</th>'
        f'<th>{_esc(t["col_comment"])}</th>'
        "</tr></thead>"
        f"<tbody>{body}</tbody></table></div>"
    )


def _csv_cell(val: str) -> str:
    return f'"{val.replace(chr(34), chr(34) * 2)}"' if any(c in val for c in '",\n') else val


def _render_hardware_toolbar(project: Smc2Project, t: dict[str, str]) -> str:
    has_hw = bool(project.devices or project.servos or project.axes)
    rows: list[list[str]] = [["name", "model", "category", "location", "details"]]
    for d in project.devices:
        rows.append([d.name, d.device_type, "DEVICE", d.subtype or "-", d.entity_id or ""])
    for s in project.servos:
        details = f"{s.family} fw={s.firmware}".strip()
        rows.append([s.device_name, s.model or s.type_name, "SERVO", s.address or "-", details])
    for a in project.axes:
        details = ", ".join(f"{k}={v}" for k, v in a.details.items())
        rows.append([a.name, "Motion Axis", "AXIS", ", ".join(a.sections) or "-", details])
    csv_text = "\n".join(",".join(_csv_cell(str(c)) for c in r) for r in rows) + "\n"
    dl_btn = (
        f'<button type="button" class="btn btn-primary" data-dl-hw-csv>'
        f'{_esc(t.get("hw_dl_csv", "Download hardware.csv"))}</button>'
        if has_hw
        else ""
    )
    placeholder = _esc(t.get("hw_search_placeholder", "Filter devices, servos, axes..."))
    return (
        '<div class="toolbar">'
        f'<input type="search" class="search-input" id="hw-search" placeholder="{placeholder}">'
        f"{dl_btn}"
        "</div>"
        f'<textarea id="hw-csv-raw" hidden>{_esc(csv_text)}</textarea>'
    )


def _render_devices_table(devices: list[DeviceInfo], t: dict[str, str]) -> str:
    if not devices:
        return f'<p class="empty-msg">{_esc(t["empty_none"])}</p>'
    rows = [
        f'<tr class="hw-filter-row" data-hw-search="{_esc((d.name + " " + d.device_type + " " + d.subtype + " device").lower())}">'
        f'<td class="mono">{_esc(d.name)}</td>'
        f'<td>{_esc(d.device_type)}</td>'
        '<td><span class="badge badge-muted">DEVICE</span></td>'
        f'<td class="mono">{_esc(d.subtype)}</td>'
        f'<td class="mono muted">{_esc(d.entity_id)}</td>'
        "</tr>"
        for d in devices
    ]
    return (
        '<div class="table-wrap"><table class="data-table">'
        "<thead><tr>"
        f'<th>{_esc(t["col_name"])}</th>'
        f'<th>{_esc(t["col_entity_type"])}</th>'
        f'<th>{_esc(t.get("col_category", "Category"))}</th>'
        f'<th>{_esc(t["col_subtype"])}</th>'
        "<th>Entity ID</th>"
        "</tr></thead>"
        f'<tbody>{"".join(rows)}</tbody></table></div>'
    )


def _render_servos_table(servos: list[ServoInfo], t: dict[str, str]) -> str:
    if not servos:
        return f'<p class="empty-msg">{_esc(t["empty_none"])}</p>'
    rows: list[str] = []
    for s in servos:
        vendor_triplet = f"{s.vendor_id or '-'} / {s.product_code or '-'} / {s.revision or '-'}"
        rows.append(
            f'<tr class="hw-filter-row" data-hw-search="{_esc((s.device_name + " " + (s.model or s.type_name) + " " + s.family + " servo").lower())}">'
            f'<td class="mono">{_esc(s.device_name)}</td>'
            f'<td class="mono">{_esc(s.model or s.type_name)}</td>'
            '<td><span class="badge badge-muted">SERVO</span></td>'
            f'<td>{_esc(s.family)}</td>'
            f'<td class="mono">{_esc(s.firmware)}</td>'
            f'<td class="mono num">{_esc(s.address)}</td>'
            f'<td class="mono">{_esc(vendor_triplet)}</td>'
            "</tr>"
        )
    return (
        '<div class="table-wrap"><table class="data-table">'
        "<thead><tr>"
        f'<th>{_esc(t["col_name"])}</th>'
        f'<th>{_esc(t["col_model"])}</th>'
        f'<th>{_esc(t.get("col_category", "Category"))}</th>'
        f'<th>{_esc(t["col_family"])}</th>'
        f'<th>{_esc(t["col_firmware"])}</th>'
        f'<th class="num">{_esc(t["col_address"])}</th>'
        f'<th>{_esc(t["col_vendor"])}</th>'
        "</tr></thead>"
        f'<tbody>{"".join(rows)}</tbody></table></div>'
    )


def _render_axes_table(axes: list[AxisInfo], t: dict[str, str]) -> str:
    if not axes:
        return f'<p class="empty-msg">{_esc(t["empty_none"])}</p>'
    rows: list[str] = []
    for a in axes:
        details_str = ", ".join(f"{k}={v}" for k, v in a.details.items())
        rows.append(
            f'<tr class="hw-filter-row" data-hw-search="{_esc((a.name + " " + " ".join(a.sections) + " " + details_str + " axis").lower())}">'
            f'<td class="mono">{_esc(a.name)}</td>'
            '<td><span class="badge badge-muted">AXIS</span></td>'
            f'<td class="mono">{_esc(", ".join(a.sections))}</td>'
            f'<td class="mono">{_esc(details_str) if details_str else "-"}</td>'
            "</tr>"
        )
    return (
        '<div class="table-wrap"><table class="data-table">'
        "<thead><tr>"
        f'<th>{_esc(t["col_name"])}</th>'
        f'<th>{_esc(t.get("col_category", "Category"))}</th>'
        f'<th>{_esc(t["col_sections"])}</th>'
        f'<th>{_esc(t["col_details"])}</th>'
        "</tr></thead>"
        f'<tbody>{"".join(rows)}</tbody></table></div>'
    )


def _render_safety_card(safety: SafetyInfo, t: dict[str, str]) -> str:
    if not safety.present:
        return ""
    feats = ", ".join(safety.features) if safety.features else "-"
    return (
        '<div class="safety-card" id="safety-metadata-card">'
        '<div class="safety-card-hdr">'
        f'<h3>{_esc(t.get("sec_safety", "Safety Controller (Metadata Only)"))}</h3>'
        f'<span class="badge badge-warn">{_esc(t.get("safety_metadata_badge", "METADATA ONLY"))}</span>'
        "</div>"
        f'<p class="safety-note">{_esc(t.get("safety_note", ""))}</p>'
        '<div class="stat-grid">'
        f'<div class="stat-box"><div class="kpi-label">{_esc(t.get("safety_cip_count", "CIP Safety Connections"))}</div><div class="kpi-value">{safety.cip_safety_count}</div></div>'
        f'<div class="stat-box"><div class="kpi-label">{_esc(t.get("safety_fsoe_count", "FSoE Slaves"))}</div><div class="kpi-value">{safety.fsoe_slave_count}</div></div>'
        f'<div class="stat-box"><div class="kpi-label">{_esc(t.get("safety_nested_zip", "Nested-ZIP XML Payloads"))}</div><div class="kpi-value">{safety.nested_zip_xml_count}</div></div>'
        f'<div class="stat-box"><div class="kpi-label">{_esc(t.get("safety_binary_blobs", "Binary Safety Blobs"))}</div><div class="kpi-value">{safety.binary_blob_count}</div></div>'
        "</div>"
        f'<p class="safety-features"><strong>{_esc(t.get("safety_features", "Safety Features"))}:</strong> '
        f'<span class="mono">{_esc(feats)}</span></p>'
        "</div>"
    )


def _render_hmi_events_table(scr: HmiScreen, t: dict[str, str]) -> tuple[str, int]:
    rows: list[str] = []
    event_count = 0

    def _append_events(source_label: str, events: list[Any]) -> None:
        nonlocal event_count
        for ev in events:
            event_count += 1
            if ev.name and ev.resource_key and ev.name != ev.resource_key:
                ev_label = f"{ev.name} [{ev.resource_key}]"
            else:
                ev_label = ev.name or ev.resource_key or "-"
            ev_expr = ev.expression or ""
            ev_cell = f"{ev_label} ({ev_expr})" if ev_expr else ev_label
            if not ev.actions:
                rows.append(
                    "<tr>"
                    f'<td class="mono">{_esc(source_label)}</td>'
                    f'<td class="mono">{_esc(ev_cell)}</td>'
                    "<td>-</td>"
                    "<td>-</td>"
                    "</tr>"
                )
            else:
                for act in ev.actions:
                    if act.name and act.resource_key and act.name != act.resource_key:
                        act_label = f"{act.name} [{act.resource_key}]"
                    else:
                        act_label = act.name or act.resource_key or "-"
                    target_parts = [
                        p
                        for p in (
                            f"page={act.page_name}" if act.page_name else "",
                            f"sub={act.subroutine_name}" if act.subroutine_name else "",
                            f"var={act.variable_name}" if act.variable_name else "",
                        )
                        if p
                    ]
                    target_str = ", ".join(target_parts) if target_parts else "-"
                    rows.append(
                        "<tr>"
                        f'<td class="mono">{_esc(source_label)}</td>'
                        f'<td class="mono">{_esc(ev_cell)}</td>'
                        f'<td class="mono">{_esc(act_label)}</td>'
                        f'<td class="mono">{_esc(target_str)}</td>'
                        "</tr>"
                    )

    if scr.events:
        _append_events("(Screen)", scr.events)
    for c in scr.controls:
        if c.events:
            _append_events(c.name or "-", c.events)

    if not rows:
        return "", 0
    html_block = (
        '<details class="disclosure">'
        f'<summary>{_esc(t.get("hmi_events_toggle", "Events & Actions"))} ({event_count})</summary>'
        '<div class="table-wrap"><table class="data-table">'
        "<thead><tr>"
        f'<th>{_esc(t.get("hmi_col_source", "Source"))}</th>'
        f'<th>{_esc(t.get("hmi_col_event", "Event"))}</th>'
        f'<th>{_esc(t.get("hmi_col_action", "Action"))}</th>'
        f'<th>{_esc(t.get("hmi_col_target", "Target / Parameter"))}</th>'
        "</tr></thead>"
        f'<tbody>{"".join(rows)}</tbody></table></div>'
        "</details>"
    )
    return html_block, event_count


def _render_hmi_animations_table(scr: HmiScreen, t: dict[str, str]) -> tuple[str, int]:
    rows: list[str] = []
    anim_count = 0
    for c in scr.controls:
        for anim in c.animations:
            anim_count += 1
            hv_parts = [
                p
                for p in (
                    f"H: {anim.horizontal_expression}" if anim.horizontal_expression else "",
                    f"V: {anim.vertical_expression}" if anim.vertical_expression else "",
                )
                if p
            ]
            hv_str = " / ".join(hv_parts) if hv_parts else "-"
            rows.append(
                "<tr>"
                f'<td class="mono">{_esc(c.name or "-")}</td>'
                f'<td class="mono">{_esc(anim.resource_key or "-")}</td>'
                f'<td class="mono">{_esc(anim.expression or "-")}</td>'
                f'<td class="mono">{_esc(hv_str)}</td>'
                f'<td class="mono">{_esc(anim.direction or "-")}</td>'
                f'<td class="mono">{_esc(anim.on_color or "-")}</td>'
                "</tr>"
            )
    if not rows:
        return "", 0
    html_block = (
        '<details class="disclosure">'
        f'<summary>{_esc(t.get("hmi_animations_toggle", "Animations"))} ({anim_count})</summary>'
        '<div class="table-wrap"><table class="data-table">'
        "<thead><tr>"
        f'<th>{_esc(t.get("hmi_col_control", "Control"))}</th>'
        f'<th>{_esc(t.get("hmi_col_type", "Widget Type"))}</th>'
        f'<th>{_esc(t.get("hmi_col_expr", "Expression"))}</th>'
        f'<th>{_esc(t.get("hmi_col_hv_expr", "H / V Expression"))}</th>'
        f'<th>{_esc(t.get("hmi_col_dir", "Direction"))}</th>'
        f'<th>{_esc(t.get("hmi_col_color", "On Color"))}</th>'
        "</tr></thead>"
        f'<tbody>{"".join(rows)}</tbody></table></div>'
        "</details>"
    )
    return html_block, anim_count


def _render_hmi_vb_sources(vb_sources: dict[str, str], t: dict[str, str]) -> str:
    if not vb_sources:
        return ""
    items: list[str] = []
    for page_name, src in vb_sources.items():
        items.append(
            '<div class="vb-source-item">'
            f'<div class="vb-source-title mono">{_esc(page_name)}</div>'
            f'<pre class="code-block"><code>{_esc(src)}</code></pre>'
            "</div>"
        )
    return (
        '<details class="disclosure vb-sources-section" id="hmi-vb-sources">'
        f'<summary>{_esc(t.get("hmi_vb_sources_title", "VB.NET Code-Behind (Read-Only)"))} ({len(vb_sources)})</summary>'
        f'<p class="vb-readonly-note">{_esc(t.get("hmi_vb_readonly_note", ""))}</p>'
        f'<div class="vb-source-list">{"".join(items)}</div>'
        "</details>"
    )


def _render_hmi_alarm_groups(alarm_groups: list[dict[str, Any]], t: dict[str, str]) -> str:
    if not alarm_groups:
        return ""
    rows: list[str] = []
    for grp in alarm_groups:
        items = grp.get("items") or []
        sample = ", ".join(
            str(it.get("message") or it.get("name") or "") for it in items[:3] if isinstance(it, dict)
        )
        rows.append(
            "<tr>"
            f'<td class="mono">{_esc(str(grp.get("name", "")))}</td>'
            f'<td class="mono">{_esc(str(grp.get("entity_type", "")))}</td>'
            f'<td class="mono">{_esc(str(grp.get("count", len(items))))}</td>'
            f"<td>{_esc(sample or '-')}</td>"
            "</tr>"
        )
    return (
        '<details class="disclosure hmi-alarms-section" id="hmi-alarms-summary">'
        f'<summary>{_esc(t.get("hmi_alarm_groups_title", "Alarms"))} ({len(alarm_groups)})</summary>'
        '<table class="data-table"><thead><tr>'
        f'<th>{_esc(t.get("hmi_col_name", "Name"))}</th>'
        f'<th>{_esc(t.get("hmi_col_entity_type", "Entity Type"))}</th>'
        f'<th>{_esc(t.get("hmi_col_count", "Items"))}</th>'
        f'<th>{_esc(t.get("hmi_col_details", "Details"))}</th>'
        f'</tr></thead><tbody>{"".join(rows)}</tbody></table>'
        "</details>"
    )


def _render_hmi_recipes(recipes: list[dict[str, Any]], t: dict[str, str]) -> str:
    if not recipes:
        return ""
    rows: list[str] = []
    for rec in recipes:
        items = rec.get("items") or []
        sample = ", ".join(
            str(it.get("name") or "") for it in items[:4] if isinstance(it, dict)
        )
        rows.append(
            "<tr>"
            f'<td class="mono">{_esc(str(rec.get("name", "")))}</td>'
            f'<td class="mono">{_esc(str(rec.get("entity_type", "")))}</td>'
            f'<td class="mono">{_esc(str(rec.get("count", len(items))))}</td>'
            f"<td>{_esc(sample or '-')}</td>"
            "</tr>"
        )
    return (
        '<details class="disclosure hmi-recipes-section" id="hmi-recipes-summary">'
        f'<summary>{_esc(t.get("hmi_recipes_title", "Recipes"))} ({len(recipes)})</summary>'
        '<table class="data-table"><thead><tr>'
        f'<th>{_esc(t.get("hmi_col_name", "Name"))}</th>'
        f'<th>{_esc(t.get("hmi_col_entity_type", "Entity Type"))}</th>'
        f'<th>{_esc(t.get("hmi_col_count", "Items"))}</th>'
        f'<th>{_esc(t.get("hmi_col_details", "Details"))}</th>'
        f'</tr></thead><tbody>{"".join(rows)}</tbody></table>'
        "</details>"
    )


def _render_hmi_data_sets(data_sets: list[dict[str, Any]], t: dict[str, str]) -> str:
    if not data_sets:
        return ""
    rows: list[str] = []
    for ds in data_sets:
        meta_parts = [
            str(p)
            for p in (ds.get("storage_type"), ds.get("timing_type"), ds.get("update_rate"))
            if p
        ]
        vars_list = ds.get("variables") or []
        details = " · ".join(meta_parts)
        if vars_list:
            vars_preview = ", ".join(str(v) for v in vars_list[:4])
            details = f"{details} ({vars_preview})" if details else vars_preview
        rows.append(
            "<tr>"
            f'<td class="mono">{_esc(str(ds.get("name", "")))}</td>'
            f'<td class="mono">{_esc(str(ds.get("entity_type", "")))}</td>'
            f'<td class="mono">{_esc(str(ds.get("count", len(vars_list))))}</td>'
            f"<td>{_esc(details or '-')}</td>"
            "</tr>"
        )
    return (
        '<details class="disclosure hmi-datasets-section" id="hmi-datasets-summary">'
        f'<summary>{_esc(t.get("hmi_datasets_title", "Data Logging"))} ({len(data_sets)})</summary>'
        '<table class="data-table"><thead><tr>'
        f'<th>{_esc(t.get("hmi_col_name", "Name"))}</th>'
        f'<th>{_esc(t.get("hmi_col_entity_type", "Entity Type"))}</th>'
        f'<th>{_esc(t.get("hmi_col_count", "Items"))}</th>'
        f'<th>{_esc(t.get("hmi_col_details", "Details"))}</th>'
        f'</tr></thead><tbody>{"".join(rows)}</tbody></table>'
        "</details>"
    )


def _render_xref_section(xref_entries: list[XRefEntry], t: dict[str, str]) -> str:
    if not xref_entries:
        body = f'<p class="empty-msg">{_esc(t.get("empty_none", "No items recorded."))}</p>'
    else:
        rows: list[str] = []
        for entry in xref_entries:
            search_val = _esc(
                f"{entry.symbol} {entry.data_type} {entry.scope} "
                f"{' '.join(u.pou_name for u in entry.uses)}".lower()
            )
            use_items = "".join(
                f'<li class="mono">{_esc(u.pou_name)} &middot; {_esc(u.section_name)} '
                f'&middot; {_esc(u.rung_or_line)} &middot; '
                f'<span class="badge {"badge-warn" if u.access in ("W", "RW") else ("badge-accent" if u.access == "CALL" else "badge-info")}">'
                f'{_esc(u.access)}</span></li>'
                for u in entry.uses
            )
            rows.append(
                f'<tr data-search="{search_val}">'
                f'<td class="mono"><strong>{_esc(entry.symbol)}</strong></td>'
                f'<td class="mono">{_esc(entry.data_type) or "-"}</td>'
                f'<td class="mono">{_esc(entry.scope) or "-"}</td>'
                f'<td><span class="badge badge-info">{_esc(t.get("xref_reads", "R"))} {entry.reads}</span> '
                f'<span class="badge badge-warn">{_esc(t.get("xref_writes", "W"))} {entry.writes}</span> '
                f'<span class="badge badge-accent">{_esc(t.get("xref_calls", "CALL"))} {entry.calls}</span></td>'
                f'<td><details class="disclosure"><summary>{len(entry.uses)} uses</summary>'
                f'<ul class="xref-uses">{use_items}</ul></details></td>'
                "</tr>"
            )
        body = (
            '<div class="table-wrap"><table class="data-table" id="xref-table">'
            "<thead><tr>"
            f'<th>{_esc(t["col_name"])}</th>'
            f'<th>{_esc(t["col_type"])}</th>'
            "<th>Scope</th>"
            "<th>Counts</th>"
            "<th>Usages</th>"
            "</tr></thead>"
            f'<tbody>{"".join(rows)}</tbody></table></div>'
        )
    return (
        '<section class="section" id="xref">'
        f'<h2>{_esc(t.get("sec_xref", "Cross-Reference (XRef)"))} ({len(xref_entries)})</h2>'
        '<div class="toolbar">'
        f'<input type="search" class="search-input" id="xref-search" placeholder="{_esc(t.get("xref_search_placeholder", "Filter symbols, POUs, or scope..."))}">'
        "</div>"
        f"{body}"
        "</section>"
    )


def _render_tasks_table(tasks: list[TaskInfo], t: dict[str, str]) -> str:
    if not tasks:
        return f'<p class="empty-msg">{_esc(t["empty_none"])}</p>'
    rows: list[str] = []
    for task in tasks:
        details_str = ", ".join(f"{k}={v}" for k, v in task.details.items())
        rows.append(
            "<tr>"
            f'<td class="mono">{_esc(task.name)}</td>'
            f'<td class="mono">{_esc(", ".join(task.programs))}</td>'
            f'<td class="mono">{_esc(details_str) if details_str else "-"}</td>'
            "</tr>"
        )
    return (
        '<div class="table-wrap"><table class="data-table">'
        "<thead><tr>"
        f'<th>{_esc(t["col_name"])}</th>'
        f'<th>{_esc(t["col_programs"])}</th>'
        f'<th>{_esc(t["col_details"])}</th>'
        "</tr></thead>"
        f'<tbody>{"".join(rows)}</tbody></table></div>'
    )


_CSS = """
:root, [data-theme="light"] {
  --font-mono: ui-monospace, "Cascadia Code", "JetBrains Mono", Consolas, monospace;
  --bg-canvas: #ECEEF2;
  --bg-surface: #F7F8FA;
  --bg-elevated: #FFFFFF;
  --ink-primary: #1E242B;
  --ink-secondary: #525D6B;
  --border: #CFD5DE;
  --accent-active: #2563EB;
  --accent-active-bg: #DBEAFE;
  --accent-error: #DC2626;
  --accent-error-bg: #FEE2E2;
  --accent-warn: #D97706;
  --accent-warn-bg: #FEF3C7;
  --accent-info: #0369A1;
  --accent-info-bg: #E0F2FE;
  --svg-hdr-bg: #E8EDF3;
  --svg-hdr-line: #CBD5E1;
  --svg-hdr-title: #1E242B;
  --svg-wire: #525D6B;
  --svg-rail: #1E242B;
  --svg-sym: #1E242B;
  --svg-sym-accent: #2563EB;
  --svg-box: #FFFFFF;
  --svg-box-stroke: #525D6B;
  --svg-box-hdr: #E2E8F0;

  /* Compatibility aliases */
  --bg: var(--bg-canvas);
  --surface: var(--bg-elevated);
  --surface-alt: var(--bg-surface);
  --text: var(--ink-primary);
  --ink: var(--ink-primary);
  --muted: var(--ink-secondary);
  --accent: var(--accent-active);
  --info-bg: var(--accent-info-bg);
  --info-fg: var(--accent-info);
  --warn-bg: var(--accent-warn-bg);
  --warn-fg: var(--accent-warn);
  --accent-bg: var(--accent-active-bg);
  --accent-fg: var(--accent-active);
  --code-bg: var(--bg-surface);
  --shadow: 0 1px 2px rgba(15, 23, 42, 0.05);
}
[data-theme="dark"] {
  --bg-canvas: #1C2026;
  --bg-surface: #252B33;
  --bg-elevated: #2D3540;
  --ink-primary: #E2E6EC;
  --ink-secondary: #98A2B3;
  --border: #38414D;
  --accent-active: #2563EB;
  --accent-active-bg: rgba(37, 99, 235, 0.24);
  --accent-error: #DC2626;
  --accent-error-bg: rgba(220, 38, 38, 0.22);
  --accent-warn: #D97706;
  --accent-warn-bg: rgba(217, 119, 6, 0.22);
  --accent-info: #0369A1;
  --accent-info-bg: rgba(3, 105, 161, 0.24);
  --svg-bg: #2D3540;
  --svg-hdr-bg: #252B33;
  --svg-hdr-line: #38414D;
  --svg-hdr-title: #E2E6EC;
  --svg-wire: #98A2B3;
  --svg-rail: #CBD5E1;
  --svg-sym: #E2E6EC;
  --svg-sym-accent: #60A5FA;
  --svg-var-lbl: #E2E6EC;
  --svg-pin-lbl: #98A2B3;
  --svg-inst-lbl: #93C5FD;
  --svg-box: #252B33;
  --svg-box-stroke: #98A2B3;
  --svg-box-hdr: #333C48;
  --svg-box-title: #E2E6EC;

  /* Compatibility aliases */
  --bg: var(--bg-canvas);
  --surface: var(--bg-elevated);
  --surface-alt: var(--bg-surface);
  --text: var(--ink-primary);
  --ink: var(--ink-primary);
  --muted: var(--ink-secondary);
  --accent: var(--accent-active);
  --info-bg: var(--accent-info-bg);
  --info-fg: var(--ink-primary);
  --warn-bg: var(--accent-warn-bg);
  --warn-fg: #FCD34D;
  --accent-bg: var(--accent-active-bg);
  --accent-fg: #93C5FD;
  --code-bg: var(--bg-canvas);
  --shadow: none;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  font-family: "Segoe UI", system-ui, -apple-system, Arial, sans-serif;
  background: var(--bg-canvas);
  color: var(--ink-primary);
  font-size: 14px;
  line-height: 1.5;
}
.mono { font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; font-size: 13px; }
.muted { color: var(--ink-secondary); }
.layout { display: grid; grid-template-columns: 220px minmax(0, 1fr); min-height: 100vh; }
.sidebar {
  background: var(--bg-surface);
  border-right: 1px solid var(--border);
  padding: 16px 14px;
  position: sticky;
  top: 0;
  height: 100vh;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.brand-title { font-weight: 700; font-size: 15px; letter-spacing: -0.01em; color: var(--ink-primary); }
.brand-sub { font-size: 12px; color: var(--ink-secondary); }
.nav-links { display: flex; flex-direction: column; gap: 2px; }
.nav-links a {
  color: var(--ink-primary);
  text-decoration: none;
  padding: 6px 10px;
  border-radius: 5px;
  font-size: 13px;
  font-weight: 500;
}
.nav-links a:hover { background: var(--bg-canvas); }
.btn {
  border: 1px solid var(--border);
  background: var(--bg-elevated);
  color: var(--ink-primary);
  padding: 5px 10px;
  border-radius: 4px;
  cursor: pointer;
  font-size: 12px;
  font-weight: 500;
}
.btn:hover { border-color: var(--accent-active); }
.btn.active { background: var(--accent-active); color: #fff; border-color: var(--accent-active); }
.btn-primary, .btn.primary { background: var(--accent-active); color: #fff; border-color: var(--accent-active); }
.btn-primary:hover, .btn.primary:hover { filter: brightness(0.95); }
.main { padding: 20px 24px 40px; max-width: none; width: 100%; }
.top-header { display: flex; justify-content: space-between; align-items: baseline; flex-wrap: wrap; gap: 8px; margin-bottom: 16px; }
.top-header h1 { margin: 0; font-size: 20px; font-weight: 700; color: var(--ink-primary); }
.classic-dossier-header { display: none; }
.kpi-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(175px, 1fr));
  gap: 10px;
  margin-bottom: 22px;
}
.kpi-card {
  background: var(--bg-elevated);
  border: 1px solid var(--border);
  border-radius: 5px;
  padding: 10px 12px;
  box-shadow: var(--shadow);
}
.kpi-label { font-size: 11px; text-transform: uppercase; letter-spacing: 0.04em; color: var(--ink-secondary); }
.kpi-value { font-size: 16px; font-weight: 700; margin-top: 3px; word-break: break-word; }
.section {
  background: var(--bg-elevated);
  border: 1px solid var(--border);
  border-radius: 5px;
  padding: 16px 18px;
  margin-bottom: 18px;
  box-shadow: var(--shadow);
}
.section h2 { margin: 0 0 12px; font-size: 16px; font-weight: 700; border-bottom: 1px solid var(--border); padding-bottom: 6px; }
.section h3 { margin: 14px 0 8px; font-size: 12.5px; color: var(--ink-secondary); text-transform: uppercase; letter-spacing: 0.03em; }
.toolbar { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-bottom: 12px; }
.search-input {
  border: 1px solid var(--border);
  background: var(--bg-elevated);
  color: var(--ink-primary);
  padding: 5px 10px;
  border-radius: 4px;
  min-width: 260px;
  font-size: 12.5px;
}
.checkbox-label { display: inline-flex; align-items: center; gap: 6px; font-size: 12.5px; color: var(--ink-secondary); cursor: pointer; }
.table-wrap { overflow-x: auto; }
.data-table { width: 100%; border-collapse: collapse; font-size: 13px; background: var(--bg-elevated); }
.data-table th, .data-table td { border-bottom: 1px solid var(--border); padding: 7px 10px; text-align: left; vertical-align: top; }
.data-table th {
  background: var(--bg-surface);
  font-size: 11px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--ink-secondary);
}
.data-table td { font-size: 13px; font-weight: 400; }
.data-table tbody tr:hover td { background: #F7F8FA; }
[data-theme="dark"] .data-table tbody tr:hover td { background: #333C48; }
.data-table td.mono, .data-table th.mono { font-family: var(--font-mono); }
.data-table td.num, .data-table th.num { font-variant-numeric: tabular-nums; text-align: right; }
.data-table a { color: #1D4ED8; text-decoration: none; font-weight: 600; }
.data-table a:hover { text-decoration: underline; }
[data-theme="dark"] .data-table a { color: #93C5FD; }
.pou-list { display: flex; flex-direction: column; gap: 10px; }
.pou-card { border: 1px solid var(--border); border-radius: 5px; padding: 10px 12px; background: var(--bg-surface); }
.pou-header, .pou-head { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px; }
.pou-title-row { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.pou-head-right { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.pou-name { font-family: inherit; font-weight: 700; font-size: 14px; color: var(--ink-primary); }
.pou-head .badge {
  font-family: inherit;
  font-size: 11px;
  font-weight: 600;
  padding: 2px 7px;
  border-radius: 4px;
  border: 1px solid var(--border);
  background: var(--bg-elevated);
  color: var(--ink-secondary);
}
.pou-head .seg-toggle .btn {
  font-family: inherit;
  font-size: 12px;
  font-weight: 600;
  padding: 4px 9px;
  background: var(--bg-elevated);
  color: var(--ink-primary);
}
.pou-head .seg-toggle .btn.active {
  background: #2563EB;
  color: #FFFFFF;
}
.pou-meta { display: flex; gap: 14px; font-size: 12px; color: var(--ink-secondary); }
.seg-toggle { display: inline-flex; align-items: center; border: 1px solid var(--border); border-radius: 4px; overflow: hidden; flex-shrink: 0; }
.seg-toggle .btn { border: 0; border-radius: 0; border-right: 1px solid var(--border); }
.seg-toggle .btn:last-child { border-right: 0; }
.disclosure { margin-top: 8px; border-top: 1px dashed var(--border); padding-top: 6px; }
.disclosure summary { cursor: pointer; font-size: 12.5px; font-weight: 600; color: #1D4ED8; }
[data-theme="dark"] .disclosure summary { color: #93C5FD; }
.disclosure summary.section-summary-neutral { color: var(--ink-secondary); font-weight: 600; }
.ladder-section-flat { margin-top: 10px; }
.code-block {
  background: #F1F3F6;
  color: #1E242B;
  border: 1px solid var(--border);
  border-radius: 4px;
  padding: 12px 14px;
  overflow-x: auto;
  font-family: ui-monospace, "Cascadia Code", "JetBrains Mono", Consolas, monospace;
  font-size: 13px;
  line-height: 1.5;
  margin: 8px 0 0;
}
.badge {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 7px;
  border-radius: 4px;
  border: 1px solid #CFD5DE;
  font-size: 11px;
  font-weight: 600;
  line-height: 1.3;
  letter-spacing: 0.02em;
  white-space: nowrap;
}
.badge-info { background: #E0F2FE; border-color: #0369A1; color: #0369A1; }
[data-theme="dark"] .badge-info { background: rgba(3, 105, 161, 0.24); border-color: #38BDF8; color: #93C5FD; }
.badge-warn { background: #FEF3C7; border-color: #D97706; color: #B45309; }
[data-theme="dark"] .badge-warn { background: rgba(217, 119, 6, 0.22); border-color: #F59E0B; color: #FCD34D; }
.badge-error { background: #FEE2E2; border-color: #DC2626; color: #B91C1C; }
[data-theme="dark"] .badge-error { background: rgba(220, 38, 38, 0.22); border-color: #EF4444; color: #FCA5A5; }
.badge-accent { background: var(--accent-active-bg); border-color: var(--accent-active); color: var(--accent-fg); }
[data-theme="dark"] .badge-accent { color: #93C5FD; border-color: #3B82F6; }
.badge-muted { background: #F7F8FA; border-color: #CFD5DE; color: #525D6B; }
[data-theme="dark"] .badge-muted { background: #252B33; border-color: #38414D; color: #CBD5E1; }
.lint-pill {
  background: var(--bg-surface);
  color: var(--ink-primary);
  border: 1px solid var(--border);
  border-radius: 4px;
  padding: 4px 10px;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
}
.lint-pill:hover { border-color: var(--accent-active); }
.lint-pill.active { background: var(--accent-active); color: #fff; border-color: var(--accent-active); }
.hidden-row { display: none; }
.empty-msg { color: var(--ink-secondary); font-style: italic; margin: 6px 0; }
.stat-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(160px, 1fr)); gap: 8px; margin-bottom: 10px; }
.stat-box { background: var(--bg-surface); border: 1px solid var(--border); border-radius: 4px; padding: 8px 10px; }
.warn-list { margin: 0; padding-left: 18px; }
.warn-list li { margin-bottom: 4px; }
.footer { font-size: 12px; color: var(--ink-secondary); margin-top: 16px; }
.footer-disclaimer { font-size: 11px; color: var(--ink-secondary); margin-top: 4px; opacity: 0.9; }
.btn-sm { padding: 2px 8px; font-size: 11px; }
.ladder-toolbar { display: flex; gap: 6px; margin: 8px 0; }
.rung-list { display: flex; flex-direction: column; padding: 10px 12px; gap: 10px; }
.rung-card { border: 1px solid var(--border); border-radius: 5px; background: var(--bg-elevated); padding: 0; overflow: hidden; }
.rung-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
  background: var(--bg-surface);
  border-bottom: 1px solid var(--border);
  padding: 6px 12px;
  font-size: 13px;
  line-height: 1.3;
}
.rung-title { font-size: 13px; line-height: 1.3; color: var(--ink-primary); }
.rung-title strong { font-weight: 600; }
.rung-comment { font-size: 13px; color: var(--ink-secondary); font-weight: 400; }
.rung-actions { display: inline-flex; align-items: center; gap: 6px; flex-wrap: wrap; }
[data-copy-png], [data-copy-hmi-png] {
  font-family: inherit;
  font-size: 12px;
  font-weight: 600;
  line-height: 1.2;
  padding: 5px 10px;
  border-radius: 4px;
}
.rung-svg-wrap, .rung-body { padding: 8px 10px; overflow-x: auto; background: var(--bg-elevated); }
.rung-svg-wrap svg .svg-hdr, .rung-body svg .svg-hdr { display: none; }
.ladder-svg { max-width: 100%; height: auto; display: block; border: 0; border-radius: 3px; }
.rung-body svg.ladder-lad, .rung-svg-wrap svg.ladder-lad { display: block; width: 100%; height: auto; }
.rung-body svg.ladder-lad.wide-svg, .rung-svg-wrap svg.ladder-lad.wide-svg { display: block; width: auto; min-width: 100%; max-width: none; height: auto; }
.rung-body svg.ladder-fbd, .rung-svg-wrap svg.ladder-fbd { display: block; max-width: 100%; height: auto; }
.rung-sfc-wrap { padding: 8px 10px; overflow-x: auto; background: var(--bg-elevated); }
.sfc-card { display: flex; justify-content: flex-start; overflow-x: auto; }
.sfc-card svg.sfc-svg { display: block; max-width: 100%; height: auto; }
.st-card { border: 1px solid var(--border); border-radius: 5px; background: var(--bg-elevated); margin-top: 10px; overflow: hidden; }
.st-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
  background: var(--bg-surface);
  border-bottom: 1px solid var(--border);
  padding: 6px 12px;
}
.st-title { font-size: 12.5px; font-weight: 600; color: var(--ink-primary); }
.st-header .btn, .code-toolbar .btn {
  font-family: inherit;
  font-size: 12px;
  font-weight: 600;
  padding: 5px 10px;
  border-radius: 4px;
  background: #FFFFFF;
  color: #1E242B;
  border: 1px solid #CFD5DE;
}
[data-theme="dark"] .st-header .btn, [data-theme="dark"] .code-toolbar .btn {
  background: #2D3540;
  color: #E2E6EC;
  border-color: #38414D;
}
.st-header .btn-primary,
.code-toolbar .btn-primary,
.rung-actions .btn-primary,
[data-theme="dark"] .st-header .btn-primary,
[data-theme="dark"] .code-toolbar .btn-primary,
[data-theme="dark"] .rung-actions .btn-primary {
  background: #2563EB;
  color: #FFFFFF;
  border-color: #2563EB;
}
.st-code {
  margin: 0;
  border: 0;
  border-radius: 0;
  background: #F1F3F6;
  color: #1E242B;
  font-family: ui-monospace, "Cascadia Code", "JetBrains Mono", Consolas, monospace;
  font-size: 13px;
  line-height: 1.5;
  padding: 12px 14px;
}
[data-theme="dark"] .st-code, [data-theme="dark"] .code-block {
  background: #161A20;
  color: #E2E6EC;
}
.st-kw { color: #0550AE; font-weight: 600; }
.st-cmt { color: #6B7280; font-style: italic; }
.st-num { color: #9A3412; }
.st-str { color: #116329; }
.st-op { color: #953800; }
[data-theme="dark"] .st-kw { color: #79C0FF; font-weight: 600; }
[data-theme="dark"] .st-cmt { color: #8B949E; font-style: italic; }
[data-theme="dark"] .st-num { color: #FDBA74; }
[data-theme="dark"] .st-str { color: #7EE787; }
[data-theme="dark"] .st-op { color: #FFA657; }
.xref-uses { margin: 4px 0 0; padding-left: 16px; font-size: 12px; }
.xref-uses li { margin-bottom: 2px; }
.viewer3d-actions { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin: 10px 0; }
.viewer3d-frame { width: 100%; height: 520px; border: 1px solid var(--border); border-radius: 4px; background: var(--bg-canvas); margin-top: 10px; }
.hmi-screen-list { display: flex; flex-direction: column; gap: 14px; margin-top: 14px; }
.hmi-screen-card {
  background: var(--bg-surface);
  border: 1px solid var(--border);
  border-radius: 6px;
  padding: 12px 14px;
}
.hmi-screen-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 10px;
}
.hmi-screen-title { font-weight: 600; font-size: 14px; color: var(--ink-primary); }
.hmi-screen-meta { display: flex; gap: 6px; align-items: center; flex-wrap: wrap; }
.hmi-svg-wrap {
  overflow-x: auto;
  border: 1px solid var(--border);
  border-radius: 4px;
  background: var(--bg-canvas);
  padding: 6px;
}
.hmi-svg { max-width: 100%; height: auto; display: block; margin: 0 auto; }
.safety-card {
  background: var(--bg-surface);
  border: 1px solid var(--accent-warn);
  border-radius: 6px;
  padding: 12px 14px;
  margin-bottom: 14px;
}
.safety-card-hdr {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
}
.safety-card-hdr h3 { margin: 0; }
.safety-note { margin: 6px 0 10px; font-size: 12.5px; color: var(--ink-secondary); }
.safety-features { margin: 8px 0 0; font-size: 12.5px; }
.vb-sources-section { margin-top: 14px; }
.vb-readonly-note { margin: 6px 0 10px; font-size: 12.5px; color: var(--ink-secondary); }
.vb-source-list { display: flex; flex-direction: column; gap: 10px; }
.vb-source-item {
  background: var(--bg-surface);
  border: 1px solid var(--border);
  border-radius: 4px;
  padding: 8px 10px;
}
.vb-source-title { font-weight: 600; font-size: 12.5px; color: var(--ink-primary); margin-bottom: 6px; }

/* Horizontal flat underline tabs (classic mode) */
.classic-tabs {
  display: none;
  flex-wrap: nowrap;
  overflow-x: auto;
  scrollbar-width: none;
  gap: 2px;
  background: var(--bg-surface);
  border-bottom: 1px solid var(--border);
  padding: 0 14px;
}
.classic-tabs::-webkit-scrollbar { display: none; }
.classic-tab-btn {
  border: 0;
  border-bottom: 2px solid transparent;
  background: transparent;
  color: var(--ink-secondary);
  font-family: inherit;
  font-size: 13px;
  font-weight: 600;
  line-height: 1.3;
  padding: 8px 12px;
  cursor: pointer;
  white-space: nowrap;
}
.classic-tab-btn:hover { color: var(--ink-primary); }
.classic-tab-btn:focus { outline: none; }
.classic-tab-btn:focus-visible { outline: 2px solid var(--accent-active); outline-offset: -2px; border-radius: 3px; }
.classic-tab-btn.active {
  color: #1D4ED8;
  border-bottom: 2px solid #2563EB;
}
[data-theme="dark"] .classic-tab-btn.active {
  color: #93C5FD;
  border-bottom: 2px solid #2563EB;
}
.classic-tabs-right {
  margin-left: auto;
  display: inline-flex;
  align-items: center;
  align-self: center;
  border: 1px solid var(--border);
  border-radius: 4px;
  overflow: hidden;
  flex-shrink: 0;
}
.classic-tabs-right .btn {
  border: 0;
  border-radius: 0;
  border-right: 1px solid var(--border);
  font-family: inherit;
  font-size: 12px;
  font-weight: 600;
  padding: 3px 8px;
  background: var(--bg-elevated);
  color: var(--ink-primary);
}
.classic-tabs-right .btn.active {
  background: #2563EB;
  color: #FFFFFF;
}
.classic-tabs-right .btn:last-child { border-right: 0; }

/* 2-pane POU explorer (classic mode) */
.pou-split { display: block; }
.pou-explorer { display: none; }
.pou-explorer-hdr {
  font-size: 11px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--ink-secondary);
  padding: 8px 12px;
  border-bottom: 1px solid var(--border);
  background: var(--bg-surface);
}
.pou-explorer-list { display: flex; flex-direction: column; overflow-y: auto; flex: 1; }
.pou-explorer-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  width: 100%;
  text-align: left;
  border: 0;
  border-left: 3px solid transparent;
  background: transparent;
  color: var(--ink-primary);
  padding: 7px 10px;
  cursor: pointer;
  font-family: inherit;
  font-size: 13px;
  font-weight: 400;
}
.pou-explorer-item:hover { background: #F7F8FA; }
[data-theme="dark"] .pou-explorer-item:hover { background: #333C48; }
.pou-explorer-item.active,
.pou-explorer-item.active:hover {
  background: #DBEAFE;
  border-left: 3px solid #2563EB;
  color: #1D4ED8;
  font-weight: 600;
}
[data-theme="dark"] .pou-explorer-item.active,
[data-theme="dark"] .pou-explorer-item.active:hover {
  background: rgba(37, 99, 235, 0.24);
  border-left: 3px solid #2563EB;
  color: #E2E6EC;
}
.pou-explorer-item .badge {
  font-family: inherit;
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.03em;
  text-transform: uppercase;
  padding: 2px 6px;
  border-radius: 4px;
  background: #F7F8FA;
  color: #525D6B;
  border: 1px solid #CFD5DE;
  white-space: nowrap;
  flex-shrink: 0;
}
.pou-explorer-item.active .badge {
  background: #FFFFFF;
  color: #1D4ED8;
  border-color: #93C5FD;
}
[data-theme="dark"] .pou-explorer-item .badge {
  background: #252B33;
  color: #CBD5E1;
  border-color: #38414D;
}
[data-theme="dark"] .pou-explorer-item.active .badge {
  background: rgba(37, 99, 235, 0.18);
  color: #E2E6EC;
  border-color: #3B82F6;
}
.pou-explorer-name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

/* Classic layout: open-awl / open-zap exact geometry */
[data-layout="classic"] .layout { display: block; min-height: 100vh; }
[data-layout="classic"] .sidebar { display: none; }
[data-layout="classic"] .top-header { display: none; }
[data-layout="classic"] .kpi-grid { display: none; }
[data-layout="classic"] .main {
  max-width: none;
  padding: 0;
  display: flex;
  flex-direction: column;
  min-height: 100vh;
  background: var(--bg-canvas);
}
[data-layout="classic"] .classic-dossier-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  background: var(--bg-surface);
  border-bottom: 1px solid var(--border);
  padding: 8px 18px;
}
.cdh-left { display: flex; flex-direction: column; min-width: 160px; }
.cdh-title { font-size: 20px; font-weight: 700; color: var(--ink-primary); line-height: 1.5; }
.cdh-sub { font-size: 12px; color: var(--ink-secondary); margin-top: 2px; }
.cdh-chips { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
.kpi-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  height: 26px;
  padding: 0 10px;
  font-size: 12px;
  font-weight: 600;
  border-radius: 4px;
  border: 1px solid #CFD5DE;
  background: #FFFFFF;
  color: #1E242B;
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}
[data-theme="dark"] .kpi-chip {
  background: #2D3540;
  border-color: #38414D;
  color: #E2E6EC;
}
.kpi-chip-error {
  background: #FEE2E2;
  border-color: #DC2626;
  color: #B91C1C;
}
[data-theme="dark"] .kpi-chip-error {
  background: rgba(220, 38, 38, 0.22);
  border-color: #EF4444;
  color: #FCA5A5;
}
.kpi-chip-warn {
  background: #FEF3C7;
  border-color: #D97706;
  color: #B45309;
}
[data-theme="dark"] .kpi-chip-warn {
  background: rgba(217, 119, 6, 0.22);
  border-color: #F59E0B;
  color: #FCD34D;
}
.kpi-chip-info, .kpi-chip-ok {
  background: #E0F2FE;
  border-color: #0369A1;
  color: #0369A1;
}
[data-theme="dark"] .kpi-chip-info,
[data-theme="dark"] .kpi-chip-ok {
  background: rgba(3, 105, 161, 0.24);
  border-color: #38BDF8;
  color: #93C5FD;
}
.cdh-search { min-width: 220px; width: 240px; }

[data-layout="classic"] .classic-tabs { display: flex; }
[data-layout="classic"] .section {
  display: none;
  margin: 12px;
  border: 1px solid var(--border);
  border-radius: 6px;
  box-shadow: var(--shadow);
  background: var(--bg-elevated);
  flex: 1;
}
[data-layout="classic"] .section.tab-active { display: block; }
[data-layout="classic"] #pous.tab-active {
  display: flex;
  flex-direction: column;
  margin: 0;
  border: 0;
  border-radius: 0;
  box-shadow: none;
  padding: 0;
  background: var(--bg-canvas);
}
[data-layout="classic"] #pous > h2 { display: none; }
[data-layout="classic"] #pous > .toolbar { display: none; }
[data-layout="classic"] #globals > h2,
[data-layout="classic"] #datatypes > h2,
[data-layout="classic"] #xref > h2,
[data-layout="classic"] #lint > h2,
[data-layout="classic"] #tia > h2,
[data-layout="classic"] #plcopen > h2,
[data-layout="classic"] #hardware > h2,
[data-layout="classic"] #tasks > h2 { display: none; }
[data-layout="classic"] #globals,
[data-layout="classic"] #datatypes,
[data-layout="classic"] #xref,
[data-layout="classic"] #lint,
[data-layout="classic"] #tasks {
  padding: 0;
  overflow: hidden;
}
[data-layout="classic"] #globals > .toolbar,
[data-layout="classic"] #datatypes > .toolbar,
[data-layout="classic"] #xref > .toolbar,
[data-layout="classic"] #lint > .toolbar,
[data-layout="classic"] #hardware > .toolbar {
  padding: 8px 12px;
  margin-bottom: 0;
  background: var(--bg-surface);
  border-bottom: 1px solid var(--border);
  justify-content: space-between;
}
[data-layout="classic"] #hardware {
  padding: 0;
  overflow: hidden;
}
[data-layout="classic"] #hardware > h3 {
  margin: 0;
  padding: 8px 12px;
  background: var(--bg-surface);
  border-bottom: 1px solid var(--border);
  border-top: 1px solid var(--border);
}
[data-layout="classic"] #hardware > h3:first-of-type { border-top: 0; }
[data-layout="classic"] #hardware > .empty-msg,
[data-layout="classic"] #globals > .empty-msg,
[data-layout="classic"] #datatypes > .empty-msg,
[data-layout="classic"] #xref > .empty-msg,
[data-layout="classic"] #lint > .empty-msg,
[data-layout="classic"] #tasks > .empty-msg {
  padding: 12px 14px;
  margin: 0;
}
[data-layout="classic"] .section > .toolbar .btn {
  border-radius: 4px;
  font-size: 12px;
  font-weight: 600;
  padding: 4px 10px;
}
[data-layout="classic"] .pou-split {
  display: grid;
  grid-template-columns: 260px minmax(0, 1fr);
  gap: 12px;
  padding: 12px;
  flex: 1;
  min-height: 62vh;
  background: var(--bg-canvas);
}
[data-layout="classic"] .pou-explorer {
  display: flex;
  flex-direction: column;
  border: 1px solid var(--border);
  border-radius: 6px;
  overflow: hidden;
  background: var(--bg-elevated);
  min-height: 62vh;
}
[data-layout="classic"] .pou-viewer {
  background: var(--bg-elevated);
  border: 1px solid var(--border);
  border-radius: 6px;
  padding: 0;
  overflow: hidden;
  min-height: 62vh;
}
[data-layout="classic"] .pou-head {
  padding: 8px 14px;
  min-height: 44px;
  background: var(--bg-surface);
  border-bottom: 1px solid var(--border);
}
[data-layout="classic"] .pou-card > :not(.pou-head) {
  margin-left: 12px;
  margin-right: 12px;
}
[data-layout="classic"] .pou-card > .ladder-section-flat,
[data-layout="classic"] .pou-card > .rung-list {
  margin: 0;
}
[data-layout="classic"] .pou-card > :last-child {
  margin-bottom: 12px;
}
[data-layout="classic"] .pou-card {
  display: none;
  border: 0;
  border-radius: 0;
  padding: 0;
  background: transparent;
}
[data-layout="classic"] .pou-card.pou-selected { display: block; }
[data-layout="classic"] .footer {
  margin: 0;
  padding: 8px 16px;
  background: var(--bg-surface);
  border-top: 1px solid var(--border);
}

@media (max-width: 820px) {
  .layout { grid-template-columns: 1fr; }
  .sidebar { position: static; height: auto; border-right: none; border-bottom: 1px solid var(--border); }
  [data-layout="classic"] .pou-split { grid-template-columns: 1fr; }
  [data-layout="classic"] .pou-explorer { border-right: 0; border-bottom: 1px solid var(--border); min-height: auto; max-height: 240px; }
}
"""

_JS = """
(function() {
  if (window.parent && window.parent !== window) {
    document.querySelectorAll('.footer').forEach(function(el) {
      el.style.display = 'none';
    });
    var embeddedThemeBtn = document.getElementById('theme-toggle');
    if (embeddedThemeBtn) {
      embeddedThemeBtn.style.display = 'none';
    }
  }
  var themeBtn = document.getElementById('theme-toggle');
  if (themeBtn) {
    themeBtn.addEventListener('click', function() {
      var cur = document.documentElement.getAttribute('data-theme') || 'light';
      var next = cur === 'dark' ? 'light' : 'dark';
      document.documentElement.setAttribute('data-theme', next);
      if (window.parent && window.parent !== window) {
        window.parent.postMessage({ type: 'dossierThemeChanged', theme: next }, '*');
      }
    });
  }

  document.querySelectorAll('.sidebar a[href^="#"]').forEach(function(link) {
    link.addEventListener('click', function(e) {
      var id = link.getAttribute('href').slice(1);
      var target = document.getElementById(id);
      if (!target) return;
      e.preventDefault();
      target.scrollIntoView({ behavior: 'smooth', block: 'start' });
    });
  });

  var pouKind = 'All';
  var pouSearch = '';
  var selectedPouIdx = null;
  function selectPou(idx) {
    selectedPouIdx = idx;
    document.querySelectorAll('.pou-card').forEach(function(card) {
      card.classList.toggle('pou-selected', card.getAttribute('data-pou-idx') === idx);
    });
    document.querySelectorAll('.pou-explorer-item').forEach(function(item) {
      item.classList.toggle('active', item.getAttribute('data-pou-idx') === idx);
    });
  }
  function applyPouFilters() {
    var firstVisible = null;
    var selectedStillVisible = false;
    document.querySelectorAll('.pou-card').forEach(function(card) {
      var kindOk = (pouKind === 'All') || (card.getAttribute('data-kind') === pouKind);
      var q = (card.getAttribute('data-search') || '');
      var textOk = !pouSearch || q.indexOf(pouSearch) !== -1;
      var visible = kindOk && textOk;
      var idx = card.getAttribute('data-pou-idx');
      card.style.display = '';
      card.classList.toggle('hidden-row', !visible);
      if (visible && firstVisible === null) firstVisible = idx;
      if (visible && idx === selectedPouIdx) selectedStillVisible = true;
      var item = document.querySelector('.pou-explorer-item[data-pou-idx="' + idx + '"]');
      if (item) item.style.display = visible ? '' : 'none';
    });
    if (!selectedStillVisible && firstVisible !== null) {
      selectPou(firstVisible);
    }
  }
  document.querySelectorAll('.pou-explorer-item').forEach(function(item) {
    item.addEventListener('click', function() {
      selectPou(item.getAttribute('data-pou-idx'));
    });
  });
  var initialPou = document.querySelector('.pou-explorer-item');
  if (initialPou) selectPou(initialPou.getAttribute('data-pou-idx'));

  function setActiveTab(tabId) {
    document.querySelectorAll('.classic-tab-btn').forEach(function(btn) {
      btn.classList.toggle('active', btn.getAttribute('data-tab') === tabId);
    });
    document.querySelectorAll('.main > .section').forEach(function(sec) {
      sec.classList.toggle('tab-active', sec.id === tabId);
    });
    var viewSwitcher = document.querySelector('.classic-tabs-right');
    if (viewSwitcher) {
      viewSwitcher.style.display = (tabId === 'pous') ? 'inline-flex' : 'none';
    }
  }
  document.querySelectorAll('.classic-tab-btn').forEach(function(btn) {
    btn.addEventListener('click', function() {
      setActiveTab(btn.getAttribute('data-tab'));
    });
  });
  var firstTab = document.querySelector('.classic-tab-btn');
  if (firstTab) setActiveTab(firstTab.getAttribute('data-tab'));
  document.querySelectorAll('[data-pou-filter]').forEach(function(btn) {
    btn.addEventListener('click', function() {
      document.querySelectorAll('[data-pou-filter]').forEach(function(b) { b.classList.remove('active'); });
      btn.classList.add('active');
      pouKind = btn.getAttribute('data-pou-filter');
      applyPouFilters();
    });
  });
  var pouInput = document.getElementById('pou-search');
  if (pouInput) {
    pouInput.addEventListener('input', function() {
      pouSearch = pouInput.value.trim().toLowerCase();
      applyPouFilters();
    });
  }
  var globalQuickInput = document.getElementById('global-quick-search');
  if (globalQuickInput) {
    globalQuickInput.addEventListener('input', function() {
      var q = globalQuickInput.value.trim().toLowerCase();
      pouSearch = q;
      if (pouInput) pouInput.value = globalQuickInput.value;
      applyPouFilters();
      ['globals-search', 'datatypes-search', 'xref-search'].forEach(function(id) {
        var el = document.getElementById(id);
        if (el) {
          el.value = globalQuickInput.value;
          el.dispatchEvent(new Event('input'));
        }
      });
      if (typeof applyLintFilters === 'function') applyLintFilters();
    });
  }

  var activeLintSev = 'all';
  function applyLintFilters() {
    var table = document.getElementById('lint-table');
    if (!table) return;
    var q = globalQuickInput ? globalQuickInput.value.trim().toLowerCase() : '';
    table.querySelectorAll('tbody tr[data-sev]').forEach(function(row) {
      var sev = row.getAttribute('data-sev') || '';
      var hay = row.getAttribute('data-search') || '';
      var sevOk = (activeLintSev === 'all') || (sev === activeLintSev);
      var textOk = !q || hay.indexOf(q) !== -1;
      row.classList.toggle('hidden-row', !(sevOk && textOk));
    });
  }
  document.querySelectorAll('.lint-pill').forEach(function(pill) {
    pill.addEventListener('click', function() {
      activeLintSev = pill.getAttribute('data-lint-sev') || 'all';
      document.querySelectorAll('.lint-pill').forEach(function(p) {
        p.classList.toggle('active', p === pill);
      });
      applyLintFilters();
    });
  });

  function wireTableFilter(tableId, searchId, ctrlToggleId) {
    var table = document.getElementById(tableId);
    if (!table) return;
    var searchEl = document.getElementById(searchId);
    var toggleEl = document.getElementById(ctrlToggleId);
    function update() {
      var q = searchEl ? searchEl.value.trim().toLowerCase() : '';
      var showCtrl = toggleEl ? toggleEl.checked : true;
      var rows = table.querySelectorAll('tbody tr');
      rows.forEach(function(row) {
        var isCtrl = row.getAttribute('data-ctrl') === '1';
        var hay = row.getAttribute('data-search') || '';
        var ctrlOk = showCtrl || !isCtrl;
        var textOk = !q || hay.indexOf(q) !== -1;
        row.classList.toggle('hidden-row', !(ctrlOk && textOk));
      });
    }
    if (searchEl) searchEl.addEventListener('input', update);
    if (toggleEl) toggleEl.addEventListener('change', update);
  }
  wireTableFilter('globals-table', 'globals-search', 'toggle-ctrl-vars');
  wireTableFilter('datatypes-table', 'datatypes-search', 'toggle-ctrl-types');
  wireTableFilter('xref-table', 'xref-search', null);

  var viewerFrame = null;
  var pendingBufferMsg = null;
  var launchBtn = document.getElementById('launch-3d-btn');
  var mountEl = document.getElementById('viewer3d-mount');

  function sendToViewer(msg) {
    if (viewerFrame && viewerFrame.contentWindow) {
      viewerFrame.contentWindow.postMessage(msg, '*');
    }
  }

  function applyDossierLang(nextLang) {
    var key = (nextLang === 'es') ? 'es' : 'en';
    document.documentElement.setAttribute('lang', key);
    document.querySelectorAll('[data-en][data-es]').forEach(function(el) {
      el.textContent = el.getAttribute('data-' + key);
    });
  }

  window.addEventListener('message', function(ev) {
    var data = ev.data;
    if (!data || typeof data !== 'object') return;
    if (data.type === 'setDossierTheme' && (data.theme === 'dark' || data.theme === 'light')) {
      document.documentElement.setAttribute('data-theme', data.theme);
      return;
    }
    if (data.type === 'setDossierLayout' && (data.layout === 'classic' || data.layout === 'compact')) {
      document.documentElement.setAttribute('data-layout', data.layout);
      return;
    }
    if (data.type === 'setDossierLang' && (data.lang === 'en' || data.lang === 'es')) {
      applyDossierLang(data.lang);
      return;
    }
    if (data.type === 'smc2ViewerReady' && pendingBufferMsg) {
      sendToViewer(pendingBufferMsg);
      pendingBufferMsg = null;
    } else if (data.type === 'loadSmc2Buffer' && data.buffer) {
      if (viewerFrame && viewerFrame.contentWindow) {
        sendToViewer(data);
      } else {
        pendingBufferMsg = data;
      }
    }
  });

  if (launchBtn && mountEl) {
    launchBtn.addEventListener('click', function() {
      var url = launchBtn.getAttribute('data-viewer-url');
      var srcdocEl = document.getElementById('viewer3d-srcdoc');
      var b64El = document.getElementById('viewer3d-b64');
      if (b64El && b64El.value && !pendingBufferMsg) {
        var binStr = atob(b64El.value.trim());
        var bytes = new Uint8Array(binStr.length);
        for (var i = 0; i < binStr.length; i++) { bytes[i] = binStr.charCodeAt(i); }
        pendingBufferMsg = { type: 'loadSmc2Buffer', buffer: bytes.buffer, filename: b64El.getAttribute('data-filename') || 'embedded.smc2' };
      }
      if (!viewerFrame && (srcdocEl || url)) {
        viewerFrame = document.createElement('iframe');
        if (srcdocEl && srcdocEl.value) {
          viewerFrame.srcdoc = srcdocEl.value;
        } else {
          viewerFrame.src = url;
        }
        viewerFrame.className = 'viewer3d-frame';
        viewerFrame.title = 'smc2-3d-viewer';
        viewerFrame.addEventListener('load', function() {
          if (pendingBufferMsg) {
            sendToViewer(pendingBufferMsg);
            pendingBufferMsg = null;
          }
          if (window.parent && window.parent !== window) {
            window.parent.postMessage({ type: 'requestSmc2Buffer' }, '*');
          }
        });
        mountEl.innerHTML = '';
        mountEl.appendChild(viewerFrame);
        launchBtn.disabled = true;
      }
    });
  }

  document.querySelectorAll('[data-focus-axis]').forEach(function(btn) {
    btn.addEventListener('click', function() {
      var axisName = btn.getAttribute('data-focus-axis');
      if (axisName) sendToViewer({ type: 'focusAxis', axisName: axisName });
    });
  });

  function setPouMode(card, mode) {
    card.querySelectorAll('[data-lad-mode]').forEach(function(b) {
      b.classList.toggle('active', b.getAttribute('data-lad-mode') === mode);
    });
    var showSt = (mode === 'st');
    var showSfc = (mode === 'sfc');
    card.querySelectorAll('.ladder-section').forEach(function(sec) {
      sec.style.display = (showSt || showSfc) ? 'none' : '';
    });
    card.querySelectorAll('.rung-st-wrap').forEach(function(wrap) {
      wrap.style.display = showSt ? '' : 'none';
    });
    card.querySelectorAll('.rung-sfc-wrap').forEach(function(wrap) {
      wrap.style.display = showSfc ? '' : 'none';
    });
    if (!showSt && !showSfc) {
      card.querySelectorAll('.rung-svg-wrap').forEach(function(wrap) {
        wrap.style.display = (wrap.getAttribute('data-view') === mode) ? '' : 'none';
      });
      var label = mode === 'fbd' ? 'FBD' : 'LAD';
      card.querySelectorAll('.rung-mode-badge').forEach(function(badge) {
        badge.textContent = label;
      });
    }
  }

  document.querySelectorAll('.pou-card').forEach(function(card) {
    card.querySelectorAll('[data-lad-mode]').forEach(function(btn) {
      btn.addEventListener('click', function() {
        setPouMode(card, btn.getAttribute('data-lad-mode'));
      });
    });
  });

  document.querySelectorAll('[data-global-view]').forEach(function(btn) {
    btn.addEventListener('click', function() {
      var view = btn.getAttribute('data-global-view');
      document.querySelectorAll('[data-global-view]').forEach(function(b) {
        b.classList.toggle('active', b === btn);
      });
      var mode = (view === 'fbd') ? 'fbd' : ((view === 'st') ? 'st' : 'lad');
      document.querySelectorAll('.pou-card').forEach(function(card) {
        if (card.querySelector('[data-lad-mode]')) {
          setPouMode(card, mode);
        }
      });
    });
  });

  function copyTextWithFeedback(text, btn) {
    var orig = btn.textContent;
    var copiedLabel = btn.getAttribute('data-copied-label') || 'Copied';
    function done() {
      btn.textContent = copiedLabel;
      setTimeout(function() { btn.textContent = orig; }, 1200);
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done, done);
    } else {
      var ta = document.createElement('textarea');
      ta.value = text;
      document.body.appendChild(ta);
      ta.select();
      try { document.execCommand('copy'); } catch (e) {}
      ta.remove();
      done();
    }
  }

  function downloadBlob(text, filename, mime) {
    var blob = new Blob([text], { type: mime });
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  }

  function visibleRungSvgText(btn) {
    var card = btn.closest('.rung-card');
    if (!card) return '';
    var wraps = card.querySelectorAll('.rung-svg-wrap');
    for (var i = 0; i < wraps.length; i++) {
      if (wraps[i].style.display !== 'none') {
        var svg = wraps[i].querySelector('svg');
        if (svg) return svg.outerHTML;
      }
    }
    return '';
  }

  function copySvgAsPng(svgEl, btn, filename) {
    if (!svgEl) return;
    var isDark = document.documentElement.getAttribute('data-theme') === 'dark';
    var bgFill = isDark ? '#2D3540' : '#FFFFFF';
    var rootStyle = getComputedStyle(document.documentElement);
    var cloned = svgEl.cloneNode(true);
    cloned.querySelectorAll('.svg-hdr').forEach(function(g) { g.removeAttribute('style'); });
    var vb = (cloned.getAttribute('data-orig-viewbox') || cloned.getAttribute('viewBox') || '').split(/\\s+/).map(Number);
    if (vb.length === 4) cloned.setAttribute('viewBox', vb.join(' '));
    var origH = cloned.getAttribute('data-orig-height');
    if (origH) cloned.setAttribute('height', origH);
    var w = Number(cloned.getAttribute('width')) || (vb.length === 4 ? vb[2] : 960);
    var h = Number(origH || cloned.getAttribute('height')) || (vb.length === 4 ? vb[3] : 200);
    cloned.setAttribute('width', String(w));
    cloned.setAttribute('height', String(h));
    var serialized = new XMLSerializer().serializeToString(cloned).replace(/var\\((--[a-z-]+)\\s*,\\s*([^)]+)\\)/g, function(_, name, fb) {
      var val = rootStyle.getPropertyValue(name).trim();
      return val || fb.trim();
    });
    var blob = new Blob([serialized], { type: 'image/svg+xml;charset=utf-8' });
    var url = URL.createObjectURL(blob);
    var img = new Image();
    img.onload = function() {
      var scale = 2;
      var canvas = document.createElement('canvas');
      canvas.width = Math.ceil(w * scale);
      canvas.height = Math.ceil(h * scale);
      var ctx = canvas.getContext('2d');
      ctx.fillStyle = bgFill;
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      ctx.scale(scale, scale);
      ctx.drawImage(img, 0, 0, w, h);
      URL.revokeObjectURL(url);
      canvas.toBlob(function(pngBlob) {
        if (!pngBlob) return;
        if (navigator.clipboard && window.ClipboardItem) {
          navigator.clipboard.write([new ClipboardItem({ 'image/png': pngBlob })]).then(function() {
            var old = btn.textContent;
            btn.textContent = btn.getAttribute('data-copied-label') || 'Copied';
            setTimeout(function() { btn.textContent = old; }, 1200);
          }).catch(function() {
            var a = document.createElement('a');
            a.href = URL.createObjectURL(pngBlob);
            a.download = filename || 'diagram.png';
            a.click();
            setTimeout(function() { URL.revokeObjectURL(a.href); }, 1500);
          });
        } else {
          var a = document.createElement('a');
          a.href = URL.createObjectURL(pngBlob);
          a.download = filename || 'diagram.png';
          a.click();
          setTimeout(function() { URL.revokeObjectURL(a.href); }, 1500);
        }
      }, 'image/png');
    };
    img.onerror = function() { URL.revokeObjectURL(url); };
    img.src = url;
  }

  document.querySelectorAll('.rung-svg-wrap svg').forEach(function(svg) {
    if (!svg.querySelector('.svg-hdr')) return;
    var origVb = svg.getAttribute('viewBox') || '';
    var vb = origVb.split(/\\s+/).map(Number);
    if (vb.length === 4 && vb[1] === 0 && vb[3] > 60) {
      var origH = svg.getAttribute('height') || String(vb[3]);
      svg.setAttribute('data-orig-viewbox', origVb);
      svg.setAttribute('data-orig-height', origH);
      var croppedH = String(vb[3] - 44);
      svg.setAttribute('viewBox', '0 44 ' + vb[2] + ' ' + croppedH);
      svg.setAttribute('height', croppedH);
    }
  });

  document.querySelectorAll('[data-copy-png]').forEach(function(btn) {
    btn.addEventListener('click', function() {
      var card = btn.closest('.rung-card');
      if (!card) return;
      var wraps = card.querySelectorAll('.rung-svg-wrap');
      for (var i = 0; i < wraps.length; i++) {
        if (wraps[i].style.display !== 'none') {
          var svg = wraps[i].querySelector('svg');
          if (svg) { copySvgAsPng(svg, btn, btn.getAttribute('data-copy-png') || 'rung.png'); return; }
        }
      }
    });
  });
  document.querySelectorAll('[data-copy-hmi-png]').forEach(function(btn) {
    btn.addEventListener('click', function() {
      var card = btn.closest('.hmi-screen-card');
      var svg = card ? card.querySelector('.hmi-svg-wrap svg') : null;
      if (svg) copySvgAsPng(svg, btn, btn.getAttribute('data-copy-hmi-png') || 'screen.png');
    });
  });
  document.querySelectorAll('[data-copy-svg]').forEach(function(btn) {
    btn.addEventListener('click', function() {
      var txt = visibleRungSvgText(btn);
      if (txt) copyTextWithFeedback(txt, btn);
    });
  });
  document.querySelectorAll('[data-dl-svg]').forEach(function(btn) {
    btn.addEventListener('click', function() {
      var txt = visibleRungSvgText(btn);
      if (txt) downloadBlob(txt, btn.getAttribute('data-dl-svg') || 'rung.svg', 'image/svg+xml;charset=utf-8');
    });
  });
  document.querySelectorAll('[data-copy-hmi-svg]').forEach(function(btn) {
    btn.addEventListener('click', function() {
      var card = btn.closest('.hmi-screen-card');
      var svg = card ? card.querySelector('.hmi-svg-wrap svg') : null;
      if (svg) copyTextWithFeedback(svg.outerHTML, btn);
    });
  });
  document.querySelectorAll('[data-dl-hmi-svg]').forEach(function(btn) {
    btn.addEventListener('click', function() {
      var card = btn.closest('.hmi-screen-card');
      var svg = card ? card.querySelector('.hmi-svg-wrap svg') : null;
      if (svg) downloadBlob(svg.outerHTML, btn.getAttribute('data-dl-hmi-svg') || 'screen.svg', 'image/svg+xml;charset=utf-8');
    });
  });
  document.querySelectorAll('[data-copy-st]').forEach(function(btn) {
    btn.addEventListener('click', function() {
      var card = btn.closest('.st-card');
      var raw = card ? card.querySelector('.st-raw') : null;
      if (raw) copyTextWithFeedback(raw.value, btn);
    });
  });
  document.querySelectorAll('[data-dl-st]').forEach(function(btn) {
    btn.addEventListener('click', function() {
      var card = btn.closest('.st-card');
      var raw = card ? card.querySelector('.st-raw') : null;
      if (raw) downloadBlob(raw.value, btn.getAttribute('data-dl-st') || 'pou.st', 'text/plain;charset=utf-8');
    });
  });
  document.querySelectorAll('[data-copy-plcopen]').forEach(function(btn) {
    btn.addEventListener('click', function() {
      var raw = document.getElementById('plcopen-raw');
      if (raw) copyTextWithFeedback(raw.value, btn);
    });
  });
  var hwSearch = document.getElementById('hw-search');
  if (hwSearch) {
    hwSearch.addEventListener('input', function() {
      var q = hwSearch.value.trim().toLowerCase();
      document.querySelectorAll('#hardware .hw-filter-row').forEach(function(tr) {
        var hay = tr.getAttribute('data-hw-search') || '';
        tr.style.display = (!q || hay.indexOf(q) !== -1) ? '' : 'none';
      });
    });
  }
  document.querySelectorAll('[data-dl-hw-csv]').forEach(function(btn) {
    btn.addEventListener('click', function() {
      var raw = document.getElementById('hw-csv-raw');
      if (raw) downloadBlob(raw.value, 'hardware.csv', 'text/csv;charset=utf-8');
    });
  });
  document.querySelectorAll('[data-dl-plcopen]').forEach(function(btn) {
    btn.addEventListener('click', function() {
      var raw = document.getElementById('plcopen-raw');
      if (raw) downloadBlob(raw.value, 'plcopen.xml', 'application/xml;charset=utf-8');
    });
  });
  document.querySelectorAll('[data-copy-tia]').forEach(function(btn) {
    btn.addEventListener('click', function() {
      var targetId = btn.getAttribute('data-copy-tia');
      var raw = targetId ? document.getElementById(targetId) : null;
      if (raw) copyTextWithFeedback(raw.value, btn);
    });
  });
})();
"""


def _render_lint_section(
    findings: list[LintFinding],
    t: dict[str, str],
    lang: str,
) -> str:
    summary = summarize_lint(findings)
    is_es = str(lang).lower().startswith("es")
    summary_txt = f"{summary['errors']}E / {summary['warnings']}W / {summary['info']}I"
    pills_html = (
        '<div class="toolbar">'
        '<div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center">'
        f'<button type="button" class="lint-pill active" data-lint-sev="all">{_esc(t["lint_all"])} ({summary["total"]})</button>'
        f'<button type="button" class="lint-pill" data-lint-sev="error">{_esc(t["lint_error"])} ({summary["errors"]})</button>'
        f'<button type="button" class="lint-pill" data-lint-sev="warning">{_esc(t["lint_warning"])} ({summary["warnings"]})</button>'
        f'<button type="button" class="lint-pill" data-lint-sev="info">{_esc(t["lint_info"])} ({summary["info"]})</button>'
        "</div>"
        f'<span class="badge badge-muted mono">{_esc(summary_txt)}</span>'
        "</div>"
    )
    if not findings:
        table_html = f'<p class="empty-msg">{_esc(t["lint_empty"])}</p>'
    else:
        rows: list[str] = []
        for f in findings:
            msg = f.message_es if is_es else f.message
            sev_key = f.severity.lower()
            if sev_key == "error":
                sev_cls = "badge badge-error"
                sev_lbl = t["lint_error"]
            elif sev_key == "warning":
                sev_cls = "badge badge-warn"
                sev_lbl = t["lint_warning"]
            else:
                sev_cls = "badge badge-info"
                sev_lbl = t["lint_info"]
            pou_loc = f"{f.pou} / {f.location}" if f.location else f.pou
            search_hay = _esc(f"{f.rule_id} {f.severity} {f.pou} {f.location} {msg}".lower())
            rows.append(
                f'<tr data-sev="{_esc(sev_key)}" data-search="{search_hay}">'
                f'<td class="mono">{_esc(f.rule_id)}</td>'
                f'<td><span class="{sev_cls}">{_esc(sev_lbl)}</span></td>'
                f'<td class="mono">{_esc(pou_loc)}</td>'
                f"<td>{_esc(msg)}</td>"
                "</tr>"
            )
        table_html = (
            '<div class="table-wrap"><table class="data-table" id="lint-table">'
            "<thead><tr>"
            f'<th>{_esc(t["lint_col_rule"])}</th>'
            f'<th>{_esc(t["lint_col_severity"])}</th>'
            f'<th>{_esc(t["lint_col_pou_loc"])}</th>'
            f'<th>{_esc(t["lint_col_message"])}</th>'
            "</tr></thead>"
            f'<tbody>{"".join(rows)}</tbody></table></div>'
        )
    return (
        '<section class="section" id="lint">'
        f'<h2>{_esc(t["sec_lint"])} ({summary["total"]})</h2>'
        f"{pills_html}"
        f"{table_html}"
        "</section>"
    )


def _render_plcopen_section(plcopen_xml: str, t: dict[str, str]) -> str:
    copied_lbl = _esc(t.get("copied", "Copied"))
    return (
        '<section class="section" id="plcopen">'
        f'<h2>{_esc(t.get("sec_plcopen", "PLCopen TC6 XML 2.01"))}</h2>'
        '<div class="st-card" style="margin-top:0">'
        '<div class="st-header">'
        '<span class="st-title"><strong class="mono">plcopen.xml</strong> '
        '<span class="badge badge-muted">TC6 XML (tc6_0201)</span></span>'
        '<div class="rung-actions">'
        f'<button type="button" class="btn btn-sm" data-copy-plcopen data-copied-label="{copied_lbl}">{_esc(t.get("copy_st", "Copy"))}</button>'
        f'<button type="button" class="btn btn-sm btn-primary" data-dl-plcopen>{_esc(t.get("dl_plcopen", "Download"))}</button>'
        "</div>"
        "</div>"
        f'<textarea id="plcopen-raw" hidden>{_esc(plcopen_xml)}</textarea>'
        f'<pre class="code-block st-code" style="max-height:620px;overflow:auto"><code>{_esc(plcopen_xml)}</code></pre>'
        "</div>"
        "</section>"
    )


def _render_tia_section(project: Smc2Project, t: dict[str, str], lang: str) -> str:
    analysis = analyze_tia_migration(project)
    counts = analysis["counts"]
    is_es = str(lang).lower().startswith("es")
    copied_lbl = _esc(t.get("copied", "Copied"))
    copy_lbl = _esc(t.get("copy_st", "Copy"))

    kpi_html = (
        '<div class="stat-grid">'
        f'<div class="stat-box"><div class="kpi-label">{_esc(t["tia_kpi_pous"])}</div><div class="kpi-value">{counts["pous"]}</div></div>'
        f'<div class="stat-box"><div class="kpi-label">{_esc(t["tia_kpi_udts"])}</div><div class="kpi-value">{counts["udts"]}</div></div>'
        f'<div class="stat-box"><div class="kpi-label">{_esc(t["tia_kpi_tags"])}</div><div class="kpi-value">{counts["global_tags"]}</div></div>'
        f'<div class="stat-box"><div class="kpi-label">{_esc(t["tia_kpi_tasks"])}</div><div class="kpi-value">{counts["tasks"]}</div></div>'
        f'<div class="stat-box"><div class="kpi-label">{_esc(t["tia_kpi_actions"])}</div><div class="kpi-value">{counts["actions"]}</div></div>'
        "</div>"
    )

    rows: list[str] = []
    for item in analysis["checklist"]:
        sev = item["severity"].lower()
        sev_cls = "badge badge-error" if sev == "action" else ("badge badge-warn" if sev == "warning" else "badge badge-info")
        rec = item["recommendation_es"] if is_es else item["recommendation"]
        rows.append(
            "<tr>"
            f'<td><span class="{sev_cls}">{_esc(sev.upper())}</span></td>'
            f'<td>{_esc(item["category"])}</td>'
            f'<td class="mono">{_esc(item["item"])}</td>'
            f"<td>{_esc(rec)}</td>"
            "</tr>"
        )
    table_html = (
        '<div class="table-wrap"><table class="data-table">'
        "<thead><tr>"
        f'<th>{_esc(t["tia_col_severity"])}</th>'
        f'<th>{_esc(t["tia_col_category"])}</th>'
        f'<th>{_esc(t["tia_col_item"])}</th>'
        f'<th>{_esc(t["tia_col_rec"])}</th>'
        "</tr></thead>"
        f'<tbody>{"".join(rows)}</tbody></table></div>'
    )

    all_pous = list(project.programs) + list(project.function_blocks) + list(project.functions)
    scl_preview = render_tia_pou_scl(all_pous[0], project) if all_pous else "// No POUs found.\n"
    udt_preview = render_tia_udt_scl(project)
    csv_preview = render_tia_tag_table_csv(project)

    def _snippet_card(title: str, badge: str, elem_id: str, text: str, highlight: bool = False) -> str:
        rendered = _highlight_st(text) if highlight else _esc(text)
        return (
            '<div class="st-card">'
            '<div class="st-header">'
            f'<span class="st-title">{_esc(title)} <span class="badge badge-muted mono">{_esc(badge)}</span></span>'
            f'<button type="button" class="btn btn-sm" data-copy-tia="{_esc(elem_id)}" data-copied-label="{copied_lbl}">{copy_lbl}</button>'
            "</div>"
            f'<textarea id="{_esc(elem_id)}" hidden>{_esc(text)}</textarea>'
            f'<pre class="code-block st-code" style="max-height:260px;overflow:auto"><code>{rendered}</code></pre>'
            "</div>"
        )

    previews = (
        _snippet_card(t["tia_preview_scl"], "scl/*.scl", "tia-scl-raw", scl_preview, highlight=True)
        + _snippet_card(t["tia_preview_udt"], "udts/*.udt", "tia-udt-raw", udt_preview, highlight=True)
        + _snippet_card(t["tia_preview_csv"], "tags/PLC_Tags.csv", "tia-csv-raw", csv_preview, highlight=False)
    )

    return (
        '<section class="section" id="tia">'
        f'<h2>{_esc(t["sec_tia"])}</h2>'
        f"{kpi_html}"
        f"{table_html}"
        f"{previews}"
        "</section>"
    )


def render_html_dossier(
    project: Smc2Project,
    lang: str = "en",
    viewer_url: str = "https://siegzeon0079.github.io/smc2-3d-viewer/",
    embed_3d_html: str | None = None,
    smc2_bytes: bytes | None = None,
) -> str:
    """Render a self-contained, offline ISA-101 HTML dossier for an Smc2Project."""
    t = _tr(lang)
    all_pous = list(project.programs) + list(project.function_blocks) + list(project.functions)
    xref_entries = build_xref(project)
    lint_findings = lint_project(project)
    lint_summary = summarize_lint(lint_findings)
    plcopen_xml = export_plcopen_xml(project)
    total_rungs = sum(p.rung_count for p in all_pous)
    pou_var_count = sum(len(p.variables) for p in all_pous)
    user_dt_count = sum(1 for dt in project.data_types if not dt.is_controller_defined)

    sol_title = project.solution_name or t["unknown"]
    ctrl_parts = [p for p in (project.controller_model, project.firmware_version) if p]
    ctrl_label = " / ".join(ctrl_parts) if ctrl_parts else t["unknown"]
    pou_summary = f"{len(project.programs)} / {len(project.function_blocks)} / {len(project.functions)}"
    vars_summary = f"{len(project.global_variables)} / {pou_var_count}"
    motion_summary = f"{len(project.axes)} / {len(project.servos)}"
    hmi_badge = (
        f'<span class="badge badge-info">{_esc(t["present"])}</span>'
        if project.hmi.present
        else f'<span class="badge badge-muted">{_esc(t["absent"])}</span>'
    )
    scene_badge = (
        f'<span class="badge badge-info">{_esc(t["present"])}</span>'
        if project.scene_3d.present
        else f'<span class="badge badge-muted">{_esc(t["absent"])}</span>'
    )
    warn_cls = "badge-warn" if project.warnings else "badge-muted"
    warn_badge = f'<span class="badge {warn_cls}">{len(project.warnings)}</span>'

    pou_explorer_items: list[str] = []
    pou_cards_list: list[str] = []
    for idx, p in enumerate(all_pous):
        lang_badge_cls = "badge-info" if p.language == "LAD" else ("badge-accent" if p.language == "ST" else "badge-muted")
        pou_explorer_items.append(
            f'<button type="button" class="pou-explorer-item{" active" if idx == 0 else ""}" data-pou-idx="{idx}">'
            f'<span class="pou-explorer-name">{_esc(p.name)}</span>'
            f'<span class="badge {lang_badge_cls}">{_esc(p.language)}</span>'
            "</button>"
        )
        pou_cards_list.append(_render_pou_card(p, t, idx=idx, lang=lang))
    pou_explorer_html = "\n".join(pou_explorer_items)
    pou_cards_html = "\n".join(pou_cards_list)
    if not pou_cards_html:
        pou_cards_html = f'<p class="empty-msg">{_esc(t["empty_none"])}</p>'

    globals_html = _render_var_table(
        project.global_variables, t, table_id="globals-table", mark_controller=True
    )
    datatypes_html = _render_datatype_table(project.data_types, t)

    hmi_section = ""
    if project.hmi.present:
        gp_list = ", ".join(project.hmi.graphical_pages) or "-"
        vb_list = ", ".join(project.hmi.vb_pages) or "-"
        dev_list = ", ".join(project.hmi.devices) or "-"
        screens_html = ""
        if project.hmi.screens:
            screen_cards: list[str] = []
            for scr in project.hmi.screens:
                w_int = round(scr.width)
                h_int = round(scr.height)
                svg_wrap = f'<div class="hmi-svg-wrap">{render_hmi_screen_svg(scr)}</div>' if scr.controls else ""
                ctrl_rows_list: list[str] = []
                for c in scr.controls:
                    bind_parts = [
                        p
                        for p in (
                            c.variable_name if c.variable_name else "",
                            c.expression if c.expression and c.expression != c.variable_name else "",
                        )
                        if p
                    ]
                    bind_str = " / ".join(bind_parts) if bind_parts else "-"
                    rot_str = f"{c.rotation_angle:g}\u00b0" if c.rotation_angle else "-"
                    ev_n = len(c.events)
                    an_n = len(c.animations)
                    ctrl_rows_list.append(
                        "<tr>"
                        f'<td class="mono">{_esc(c.name or "-")}</td>'
                        f'<td class="mono">{_esc(c.resource_key or "-")}</td>'
                        f'<td>{_esc(c.text or "-")}</td>'
                        f'<td class="mono">{_esc(bind_str)}</td>'
                        f'<td class="mono">{_esc(rot_str)}</td>'
                        f'<td class="mono">{ev_n}</td>'
                        f'<td class="mono">{an_n}</td>'
                        f'<td class="mono">{round(c.left)}, {round(c.top)}, {round(c.width)}, {round(c.height)}</td>'
                        "</tr>"
                    )
                ctrl_rows = "".join(ctrl_rows_list)
                ctrl_table = (
                    '<details class="disclosure">'
                    f'<summary>{_esc(t.get("hmi_controls_toggle", "Controls & Captions"))} ({len(scr.controls)})</summary>'
                    '<div class="table-wrap"><table class="data-table">'
                    "<thead><tr>"
                    f'<th>{_esc(t.get("hmi_col_control", "Control"))}</th>'
                    f'<th>{_esc(t.get("hmi_col_type", "Widget Type"))}</th>'
                    f'<th>{_esc(t.get("hmi_col_caption", "Caption"))}</th>'
                    f'<th>{_esc(t.get("hmi_col_binding", "Binding / Expression"))}</th>'
                    f'<th>{_esc(t.get("hmi_col_rotation", "Rotation"))}</th>'
                    f'<th>{_esc(t.get("hmi_col_events", "Events"))}</th>'
                    f'<th>{_esc(t.get("hmi_col_animations", "Animations"))}</th>'
                    f'<th>{_esc(t.get("hmi_col_bounds", "Bounds (X, Y, W, H)"))}</th>'
                    "</tr></thead>"
                    f"<tbody>{ctrl_rows}</tbody></table></div>"
                    "</details>"
                ) if scr.controls else ""
                events_table, scr_event_count = _render_hmi_events_table(scr, t)
                anims_table, scr_anim_count = _render_hmi_animations_table(scr, t)
                fallback_title = f"Page{scr.page_index}" if scr.page_index is not None else "Screen"
                scr_title = scr.name or fallback_title
                hmi_svg_fname = _esc(_slug_filename(scr_title) + ".svg")
                copied_lbl = _esc(t.get("copied", "Copied"))
                extra_badges = ""
                if scr.page_type:
                    extra_badges += f'<span class="badge badge-muted mono">{_esc(scr.page_type)}</span>'
                if scr_event_count:
                    extra_badges += (
                        f'<span class="badge badge-accent">{scr_event_count} '
                        f'{_esc(t.get("hmi_events", "events"))}</span>'
                    )
                if scr_anim_count:
                    extra_badges += (
                        f'<span class="badge badge-info">{scr_anim_count} '
                        f'{_esc(t.get("hmi_animations", "animations"))}</span>'
                    )
                screen_cards.append(
                    '<article class="hmi-screen-card">'
                    '<div class="hmi-screen-header">'
                    f'<span class="hmi-screen-title mono">{_esc(scr_title)}</span>'
                    '<div class="hmi-screen-meta">'
                    f'<span class="badge badge-info mono">{w_int} &times; {h_int}</span>'
                    f'<span class="badge badge-muted">{len(scr.controls)} {_esc(t.get("hmi_controls", "controls"))}</span>'
                    f"{extra_badges}"
                    f'<button type="button" class="btn" data-copy-hmi-png="{hmi_svg_fname.replace(".svg", ".png")}" data-copied-label="{copied_lbl}">{_esc(t.get("copy_png", "Copy PNG"))}</button>'
                    "</div>"
                    "</div>"
                    f"{svg_wrap}"
                    f"{ctrl_table}"
                    f"{events_table}"
                    f"{anims_table}"
                    "</article>"
                )
            screens_html = (
                f'<h3>{_esc(t.get("hmi_screens", "Screen Wireframes"))} ({len(project.hmi.screens)})</h3>'
                f'<div class="hmi-screen-list">{"".join(screen_cards)}</div>'
            )

        vb_sources_html = _render_hmi_vb_sources(project.hmi.vb_sources, t)
        alarm_groups_html = _render_hmi_alarm_groups(project.hmi.alarm_groups, t)
        recipes_html = _render_hmi_recipes(project.hmi.recipes, t)
        data_sets_html = _render_hmi_data_sets(project.hmi.data_sets, t)

        hmi_section = (
            '<section class="section" id="hmi">'
            f'<h2>{_esc(t["sec_hmi"])}</h2>'
            '<div class="stat-grid">'
            f'<div class="stat-box"><div class="kpi-label">{_esc(t["hmi_alarms"])}</div><div class="kpi-value">{project.hmi.alarms_count}</div></div>'
            f'<div class="stat-box"><div class="kpi-label">{_esc(t["hmi_recipes"])}</div><div class="kpi-value">{project.hmi.recipes_count}</div></div>'
            f'<div class="stat-box"><div class="kpi-label">{_esc(t["hmi_datalogs"])}</div><div class="kpi-value">{project.hmi.data_logs_count}</div></div>'
            f'<div class="stat-box"><div class="kpi-label">{_esc(t["hmi_xaml"])}</div><div class="kpi-value">{project.hmi.xaml_count}</div></div>'
            f'<div class="stat-box"><div class="kpi-label">{_esc(t["hmi_assets"])}</div><div class="kpi-value">{project.hmi.asset_count}</div></div>'
            "</div>"
            f'<p><strong>{_esc(t["hmi_devices"])}:</strong> <span class="mono">{_esc(dev_list)}</span></p>'
            f'<p><strong>{_esc(t["hmi_graphical_pages"])}:</strong> <span class="mono">{_esc(gp_list)}</span></p>'
            f'<p><strong>{_esc(t["hmi_vb_pages"])}:</strong> <span class="mono">{_esc(vb_list)}</span></p>'
            f"{screens_html}"
            f"{vb_sources_html}"
            f"{alarm_groups_html}"
            f"{recipes_html}"
            f"{data_sets_html}"
            "</section>"
        )

    scene_section = ""
    if project.scene_3d.present:
        axis_list = ", ".join(project.scene_3d.axis_names) or "-"
        focus_buttons = "".join(
            f'<button type="button" class="btn" data-focus-axis="{_esc(ax)}">'
            f'{_esc(t.get("focus_in_3d", "Focus in 3D"))}: {_esc(ax)}</button>'
            for ax in project.scene_3d.axis_names
        )
        embed_assets = ""
        if embed_3d_html is not None:
            embed_assets += f'<textarea id="viewer3d-srcdoc" hidden>{_esc(embed_3d_html)}</textarea>'
        if smc2_bytes is not None:
            b64_data = base64.b64encode(smc2_bytes).decode("ascii")
            fname = _esc(f"{project.solution_name or 'embedded'}.smc2")
            embed_assets += f'<textarea id="viewer3d-b64" data-filename="{fname}" hidden>{b64_data}</textarea>'
        scene_section = (
            '<section class="section" id="scene3d">'
            f'<h2>{_esc(t["sec_scene3d"])}</h2>'
            '<div class="stat-grid">'
            f'<div class="stat-box"><div class="kpi-label">{_esc(t["scene_obj"])}</div><div class="kpi-value">{project.scene_3d.obj_count}</div></div>'
            f'<div class="stat-box"><div class="kpi-label">{_esc(t["scene_mtl"])}</div><div class="kpi-value">{project.scene_3d.mtl_count}</div></div>'
            f'<div class="stat-box"><div class="kpi-label">{_esc(t["scene_extobj"])}</div><div class="kpi-value">{project.scene_3d.extobj_count}</div></div>'
            f'<div class="stat-box"><div class="kpi-label">{_esc(t["scene_hulobj"])}</div><div class="kpi-value">{project.scene_3d.hulobj_count}</div></div>'
            "</div>"
            f'<p><strong>{_esc(t["scene_axes"])}:</strong> <span class="mono">{_esc(axis_list)}</span></p>'
            '<div class="viewer3d-actions">'
            f'<button type="button" class="btn active" id="launch-3d-btn" data-viewer-url="{_esc(viewer_url)}">'
            f'{_esc(t.get("launch_3d_viewer", "Launch 3D Viewer"))}</button>'
            f"{focus_buttons}"
            "</div>"
            f"{embed_assets}"
            '<div id="viewer3d-mount"></div>'
            "</section>"
        )

    warnings_section = ""
    if project.warnings:
        items = "".join(f"<li>{_esc(w)}</li>" for w in project.warnings)
        warnings_section = (
            '<section class="section" id="warnings">'
            f'<h2>{_esc(t["sec_warnings"])} ({len(project.warnings)})</h2>'
            f'<ul class="warn-list">{items}</ul>'
            "</section>"
        )

    nav_hmi = f'<a href="#hmi">{_esc(t["nav_hmi"])}</a>' if project.hmi.present else ""
    nav_scene = f'<a href="#scene3d">{_esc(t["nav_scene3d"])}</a>' if project.scene_3d.present else ""
    nav_warn = f'<a href="#warnings">{_esc(t["nav_warnings"])} ({len(project.warnings)})</a>' if project.warnings else ""

    tab_hmi = f'<button type="button" class="classic-tab-btn" data-tab="hmi">{_esc(t["nav_hmi"])}</button>' if project.hmi.present else ""
    tab_scene = f'<button type="button" class="classic-tab-btn" data-tab="scene3d">{_esc(t["nav_scene3d"])}</button>' if project.scene_3d.present else ""
    tab_warn = f'<button type="button" class="classic-tab-btn" data-tab="warnings">{_esc(t["nav_warnings"])} ({len(project.warnings)})</button>' if project.warnings else ""

    axis_word = t.get("kpi_chip_axes", "Axis") if len(project.axes) == 1 else t.get("kpi_chip_axes_plural", "Axes")
    err_lbl = t.get("kpi_chip_errors", "Errors")
    warn_lbl = t.get("kpi_chip_warnings", "Warnings")
    info_lbl = t.get("kpi_chip_info", "Info")
    classic_chips_html = (
        f'<span class="kpi-chip">{len(all_pous)} {_esc(t.get("kpi_chip_pous", "POUs"))}</span>'
        f'<span class="kpi-chip">{total_rungs} {_esc(t.get("kpi_chip_rungs", "Rungs"))}</span>'
        f'<span class="kpi-chip">{len(project.global_variables)} {_esc(t.get("kpi_chip_globals", "Globals"))}</span>'
        f'<span class="kpi-chip">{user_dt_count} {_esc(t.get("kpi_chip_udts", "UDT"))}</span>'
        + (f'<span class="kpi-chip">{len(project.axes)} {_esc(axis_word)}</span>' if project.axes else "")
        + f'<span class="kpi-chip kpi-chip-error">! {lint_summary["errors"]} {_esc(err_lbl)}</span>'
        + f'<span class="kpi-chip kpi-chip-warn">&#9650; {lint_summary["warnings"]} {_esc(warn_lbl)}</span>'
        + f'<span class="kpi-chip kpi-chip-info">&#9670; {lint_summary["info"]} {_esc(info_lbl)}</span>'
    )

    safe_lang = _esc(lang if lang in I18N else "en")
    doc = f"""<!DOCTYPE html>
<html lang="{safe_lang}" data-theme="light" data-layout="classic">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_esc(sol_title)} — {_esc(t["doc_suffix"])}</title>
<style>{_CSS}</style>
</head>
<body>
<div class="layout">
  <aside class="sidebar">
    <div>
      <div class="brand-title">open-smc2</div>
      <div class="brand-sub">{_esc(t["brand_subtitle"])}</div>
    </div>
    <nav class="nav-links">
      <a href="#overview">{_esc(t["nav_overview"])}</a>
      <a href="#pous">{_esc(t["nav_pous"])} ({len(all_pous)})</a>
      <a href="#globals">{_esc(t["nav_globals"])} ({len(project.global_variables)})</a>
      <a href="#datatypes">{_esc(t["nav_datatypes"])} ({user_dt_count})</a>
      <a href="#xref">{_esc(t.get("nav_xref", "Cross-Reference"))} ({len(xref_entries)})</a>
      <a href="#lint">{_esc(t.get("nav_lint", "Lint"))} ({len(lint_findings)})</a>
      <a href="#plcopen">{_esc(t.get("nav_plcopen", "PLCopen XML"))}</a>
      <a href="#tia">{_esc(t.get("nav_tia", "TIA Migration"))}</a>
      <a href="#hardware">{_esc(t["nav_hardware"])}</a>
      <a href="#tasks">{_esc(t["nav_tasks"])} ({len(project.tasks)})</a>
      {nav_hmi}
      {nav_scene}
      {nav_warn}
    </nav>
    <button type="button" class="btn" id="theme-toggle">{_esc(t["theme_toggle"])}</button>
  </aside>
  <main class="main">
    <header class="classic-dossier-header">
      <div class="cdh-left">
        <div class="cdh-title">{_esc(sol_title)}</div>
        <div class="cdh-sub">open-smc2 ISA-101 Dossier &middot; {_esc(ctrl_label)}</div>
      </div>
      <div class="cdh-chips">{classic_chips_html}</div>
      <input type="search" class="search-input cdh-search" id="global-quick-search" placeholder="{_esc(t.get("global_filter_placeholder", "Filter POUs, variables, symbols..."))}">
    </header>

    <header class="top-header" id="overview">
      <h1>{_esc(sol_title)}</h1>
      <span class="badge badge-info mono">{_esc(ctrl_label)}</span>
    </header>

    <div class="kpi-grid">
      <div class="kpi-card"><div class="kpi-label">{_esc(t["kpi_solution"])}</div><div class="kpi-value">{_esc(sol_title)}</div></div>
      <div class="kpi-card"><div class="kpi-label">{_esc(t["kpi_controller"])}</div><div class="kpi-value mono">{_esc(ctrl_label)}</div></div>
      <div class="kpi-card"><div class="kpi-label">{_esc(t["kpi_pous"])}</div><div class="kpi-value">{_esc(pou_summary)}</div></div>
      <div class="kpi-card"><div class="kpi-label">{_esc(t["kpi_rungs"])}</div><div class="kpi-value">{total_rungs}</div></div>
      <div class="kpi-card"><div class="kpi-label">{_esc(t["kpi_vars"])}</div><div class="kpi-value">{_esc(vars_summary)}</div></div>
      <div class="kpi-card"><div class="kpi-label">{_esc(t["kpi_datatypes"])}</div><div class="kpi-value">{user_dt_count}</div></div>
      <div class="kpi-card"><div class="kpi-label">{_esc(t["kpi_motion"])}</div><div class="kpi-value">{_esc(motion_summary)}</div></div>
      <div class="kpi-card"><div class="kpi-label">{_esc(t["kpi_hmi"])}</div><div class="kpi-value">{hmi_badge}</div></div>
      <div class="kpi-card"><div class="kpi-label">{_esc(t["kpi_scene3d"])}</div><div class="kpi-value">{scene_badge}</div></div>
      <div class="kpi-card"><div class="kpi-label">{_esc(t["kpi_warnings"])}</div><div class="kpi-value">{warn_badge}</div></div>
    </div>

    <nav class="classic-tabs" aria-label="Dossier sections">
      <button type="button" class="classic-tab-btn active" data-tab="pous">{_esc(t["nav_pous"])} ({len(all_pous)})</button>
      <button type="button" class="classic-tab-btn" data-tab="globals">{_esc(t.get("tab_globals", "Globals"))} ({len(project.global_variables)})</button>
      <button type="button" class="classic-tab-btn" data-tab="datatypes">{_esc(t["nav_datatypes"])} ({user_dt_count})</button>
      <button type="button" class="classic-tab-btn" data-tab="xref">{_esc(t.get("nav_xref", "Cross-Reference"))} ({len(xref_entries)})</button>
      <button type="button" class="classic-tab-btn" data-tab="lint">{_esc(t.get("nav_lint", "Lint"))} ({len(lint_findings)})</button>
      <button type="button" class="classic-tab-btn" data-tab="plcopen">{_esc(t.get("nav_plcopen", "PLCopen XML"))}</button>
      <button type="button" class="classic-tab-btn" data-tab="tia">{_esc(t.get("nav_tia", "TIA Migration"))}</button>
      <button type="button" class="classic-tab-btn" data-tab="hardware">{_esc(t.get("tab_hardware", "Hardware"))}</button>
      <button type="button" class="classic-tab-btn" data-tab="tasks">{_esc(t["nav_tasks"])} ({len(project.tasks)})</button>
      {tab_hmi}
      {tab_scene}
      {tab_warn}
      <div class="classic-tabs-right" aria-label="Global view">
        <button type="button" class="btn btn-sm active" data-global-view="default">{_esc(t.get("view_default", "Default"))}</button>
        <button type="button" class="btn btn-sm" data-global-view="lad">{_esc(t.get("view_all_lad", "All LAD"))}</button>
        <button type="button" class="btn btn-sm" data-global-view="fbd">{_esc(t.get("view_all_fbd", "All FBD"))}</button>
        <button type="button" class="btn btn-sm" data-global-view="st">{_esc(t.get("view_all_st", "All ST"))}</button>
      </div>
    </nav>

    <section class="section tab-active" id="pous">
      <h2>{_esc(t["sec_pous"])}</h2>
      <div class="toolbar">
        <button type="button" class="btn active" data-pou-filter="All">{_esc(t["filter_all"])}</button>
        <button type="button" class="btn" data-pou-filter="Program">{_esc(t["filter_program"])}</button>
        <button type="button" class="btn" data-pou-filter="FunctionBlock">{_esc(t["filter_fb"])}</button>
        <button type="button" class="btn" data-pou-filter="Function">{_esc(t["filter_fn"])}</button>
        <input type="search" class="search-input" id="pou-search" placeholder="{_esc(t["search_placeholder"])}">
      </div>
      <div class="pou-split">
        <aside class="pou-explorer">
          <div class="pou-explorer-hdr">{_esc(t.get("block_explorer", "Block Explorer"))}</div>
          <div class="pou-explorer-list">{pou_explorer_html}</div>
        </aside>
        <div class="pou-viewer pou-list">{pou_cards_html}</div>
      </div>
    </section>

    <section class="section" id="globals">
      <h2>{_esc(t["sec_globals"])}</h2>
      <div class="toolbar">
        <input type="search" class="search-input" id="globals-search" placeholder="{_esc(t["search_placeholder"])}">
        <label class="checkbox-label"><input type="checkbox" id="toggle-ctrl-vars"> {_esc(t["show_controller_vars"])}</label>
      </div>
      {globals_html}
    </section>

    <section class="section" id="datatypes">
      <h2>{_esc(t["sec_datatypes"])}</h2>
      <div class="toolbar">
        <input type="search" class="search-input" id="datatypes-search" placeholder="{_esc(t["search_placeholder"])}">
        <label class="checkbox-label"><input type="checkbox" id="toggle-ctrl-types"> {_esc(t["show_controller_types"])}</label>
      </div>
      {datatypes_html}
    </section>

    {_render_xref_section(xref_entries, t)}

    {_render_lint_section(lint_findings, t, lang)}

    {_render_plcopen_section(plcopen_xml, t)}

    {_render_tia_section(project, t, lang)}

    <section class="section" id="hardware">
      <h2>{_esc(t["sec_hardware"])}</h2>
      {_render_safety_card(project.safety, t)}
      {_render_hardware_toolbar(project, t)}
      <h3>{_esc(t["sub_devices"])}</h3>
      {_render_devices_table(project.devices, t)}
      <h3>{_esc(t["sub_servos"])}</h3>
      {_render_servos_table(project.servos, t)}
      <h3>{_esc(t["sub_axes"])}</h3>
      {_render_axes_table(project.axes, t)}
    </section>

    <section class="section" id="tasks">
      <h2>{_esc(t["sec_tasks"])}</h2>
      {_render_tasks_table(project.tasks, t)}
    </section>

    {hmi_section}
    {scene_section}
    {warnings_section}

    <footer class="footer">
      <div>{_esc(t["footer_note"])}</div>
      <div class="footer-disclaimer">{_esc(t["footer_disclaimer"])}</div>
    </footer>
  </main>
</div>
<script>{_JS}</script>
</body>
</html>
"""
    return doc
