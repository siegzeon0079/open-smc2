"""Clean-room, stdlib-only offline inspector for Omron Sysmac Studio (.smc2) projects."""

from .bundle import build_export_bundle_bytes, export_project_dir
from .csv_export import export_hardware_csv, export_variables_csv, export_xref_csv
from .diff import (
    ChangeItem,
    Smc2DiffResult,
    diff_projects,
    render_diff_html,
    render_diff_markdown,
)
from .hmi_svg import render_hmi_screen_svg
from .html_dossier import render_html_dossier
from .ladder_ast import (
    LadderBranch,
    LadderNode,
    LadderPin,
    LadderRung,
    parse_ladder,
    parse_pou_ladder,
)
from .ladder_svg import render_rung_svg, render_section_svgs
from .linter import (
    LintFinding,
    lint_project,
    render_lint_json,
    render_lint_markdown,
    render_lint_sarif,
    summarize_lint,
)
from .plcopen import export_plcopen_xml
from .project import (
    AxisInfo,
    DataTypeInfo,
    DeviceInfo,
    HmiAction,
    HmiAnimation,
    HmiControl,
    HmiEvent,
    HmiInventory,
    HmiScreen,
    LadderSection,
    PouInfo,
    SafetyInfo,
    Scene3DInfo,
    ServoInfo,
    Smc2Project,
    TaskInfo,
    VariableInfo,
    load_smc2,
)
from .st_export import render_pou_st, render_rung_st
from .tia_migration import (
    analyze_tia_migration,
    build_tia_migration_zip_bytes,
    render_tia_migration_markdown,
)
from .xref import XRefEntry, XRefUse, build_xref

__version__ = "0.12.0"

__all__ = [
    "AxisInfo",
    "ChangeItem",
    "DataTypeInfo",
    "DeviceInfo",
    "HmiAction",
    "HmiAnimation",
    "HmiControl",
    "HmiEvent",
    "HmiInventory",
    "HmiScreen",
    "LadderBranch",
    "LadderNode",
    "LadderPin",
    "LadderRung",
    "LadderSection",
    "LintFinding",
    "PouInfo",
    "SafetyInfo",
    "Scene3DInfo",
    "ServoInfo",
    "Smc2DiffResult",
    "Smc2Project",
    "TaskInfo",
    "VariableInfo",
    "XRefEntry",
    "XRefUse",
    "__version__",
    "analyze_tia_migration",
    "build_export_bundle_bytes",
    "build_tia_migration_zip_bytes",
    "build_xref",
    "diff_projects",
    "export_hardware_csv",
    "export_plcopen_xml",
    "export_project_dir",
    "export_variables_csv",
    "export_xref_csv",
    "lint_project",
    "load_smc2",
    "parse_ladder",
    "parse_pou_ladder",
    "render_diff_html",
    "render_diff_markdown",
    "render_hmi_screen_svg",
    "render_html_dossier",
    "render_lint_json",
    "render_lint_markdown",
    "render_lint_sarif",
    "render_pou_st",
    "render_rung_st",
    "render_rung_svg",
    "render_section_svgs",
    "render_tia_migration_markdown",
    "summarize_lint",
]
