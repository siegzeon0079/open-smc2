"""Clean-room, stdlib-only offline inspector for Omron Sysmac Studio (.smc2) projects."""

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
from .plcopen import export_plcopen_xml
from .project import (
    AxisInfo,
    DataTypeInfo,
    DeviceInfo,
    HmiControl,
    HmiInventory,
    HmiScreen,
    LadderSection,
    PouInfo,
    Scene3DInfo,
    ServoInfo,
    Smc2Project,
    TaskInfo,
    VariableInfo,
    load_smc2,
)
from .xref import XRefEntry, XRefUse, build_xref

__version__ = "0.4.4"

__all__ = [
    "AxisInfo",
    "ChangeItem",
    "DataTypeInfo",
    "DeviceInfo",
    "HmiControl",
    "HmiInventory",
    "HmiScreen",
    "LadderBranch",
    "LadderNode",
    "LadderPin",
    "LadderRung",
    "LadderSection",
    "PouInfo",
    "Scene3DInfo",
    "ServoInfo",
    "Smc2DiffResult",
    "Smc2Project",
    "TaskInfo",
    "VariableInfo",
    "XRefEntry",
    "XRefUse",
    "__version__",
    "build_xref",
    "diff_projects",
    "export_hardware_csv",
    "export_plcopen_xml",
    "export_variables_csv",
    "export_xref_csv",
    "load_smc2",
    "parse_ladder",
    "parse_pou_ladder",
    "render_diff_html",
    "render_diff_markdown",
    "render_hmi_screen_svg",
    "render_html_dossier",
    "render_rung_svg",
    "render_section_svgs",
]
