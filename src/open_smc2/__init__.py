"""Clean-room, stdlib-only offline inspector for Omron Sysmac Studio (.smc2) projects."""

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
from .xref import XRefEntry, XRefUse, build_xref
from .project import (
    AxisInfo,
    DataTypeInfo,
    DeviceInfo,
    HmiInventory,
    LadderSection,
    PouInfo,
    Scene3DInfo,
    ServoInfo,
    Smc2Project,
    TaskInfo,
    VariableInfo,
    load_smc2,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "AxisInfo",
    "DataTypeInfo",
    "DeviceInfo",
    "HmiInventory",
    "LadderBranch",
    "LadderNode",
    "LadderPin",
    "LadderRung",
    "LadderSection",
    "PouInfo",
    "Scene3DInfo",
    "ServoInfo",
    "Smc2Project",
    "TaskInfo",
    "VariableInfo",
    "XRefEntry",
    "XRefUse",
    "build_xref",
    "load_smc2",
    "parse_ladder",
    "parse_pou_ladder",
    "render_html_dossier",
    "render_rung_svg",
    "render_section_svgs",
]
