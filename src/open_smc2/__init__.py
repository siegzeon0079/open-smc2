"""Clean-room, stdlib-only offline inspector for Omron Sysmac Studio (.smc2) projects."""

from .project import (
    AxisInfo,
    DataTypeInfo,
    DeviceInfo,
    HmiInventory,
    PouInfo,
    Scene3DInfo,
    ServoInfo,
    Smc2Project,
    TaskInfo,
    VariableInfo,
    load_smc2,
)

__version__ = "0.1.0-dev"

__all__ = [
    "__version__",
    "AxisInfo",
    "DataTypeInfo",
    "DeviceInfo",
    "HmiInventory",
    "PouInfo",
    "Scene3DInfo",
    "ServoInfo",
    "Smc2Project",
    "TaskInfo",
    "VariableInfo",
    "load_smc2",
]
