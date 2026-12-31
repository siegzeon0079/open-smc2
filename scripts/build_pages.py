"""Build the static GitHub Pages Pyodide web app for open-smc2."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
PKG_DIR = SRC_DIR / "open_smc2"

if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from open_smc2 import (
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
    render_html_dossier,
)


def _build_st_demo_project() -> Smc2Project:
    """Return a clean-room synthetic ST-only Smc2Project (BatchMixer_ST)."""
    return Smc2Project(
        solution_name="BatchMixer_ST",
        solution_id="00000000-0000-0000-0000-000000000101",
        controller_model="NX102-9000",
        firmware_version="1.50",
        features=["V102Project", "SetUnit NX102-9000 Ver. 1.50"],
        devices=[
            DeviceInfo(
                name="Controller_NX",
                entity_id="00000000-0000-0000-0000-000000000110",
                device_type="Device",
                subtype="NX102",
            )
        ],
        programs=[
            PouInfo(
                name="BatchSequence",
                entity_id="00000000-0000-0000-0000-000000000120",
                kind="Program",
                language="ST",
                st_source=(
                    "// Clean-room batch mixer state machine\n"
                    "CASE MixState OF\n"
                    "    0: (* Idle *)\n"
                    "        MixerValve := FALSE;\n"
                    "        IF StartBatch THEN\n"
                    "            MixState := 10;\n"
                    "        END_IF;\n"
                    "    10: (* Fill & Agitate *)\n"
                    "        MixerValve := TRUE;\n"
                    "        ScaledLevel := ScaleAnalog(RawIn := TankRaw, Gain := 0.25);\n"
                    "        IF ScaledLevel >= TargetLevel THEN\n"
                    "            MixState := 0;\n"
                    "        END_IF;\n"
                    "END_CASE;\n"
                ),
                variables=[
                    VariableInfo(name="MixState", data_type="INT", group="VAR", initial_value="0", source_format="slwd"),
                    VariableInfo(name="ScaledLevel", data_type="REAL", group="VAR", initial_value="0.0", source_format="slwd"),
                ],
            )
        ],
        function_blocks=[
            PouInfo(
                name="AgitatorCtrl",
                entity_id="00000000-0000-0000-0000-000000000130",
                kind="FunctionBlock",
                language="ST",
                st_source=(
                    "IF RunCmd AND NOT FaultIn THEN\n"
                    "    MotorOut := TRUE;\n"
                    "ELSE\n"
                    "    MotorOut := FALSE;\n"
                    "END_IF;\n"
                ),
                variables=[
                    VariableInfo(name="RunCmd", data_type="BOOL", group="VAR_INPUT", source_format="slwd"),
                    VariableInfo(name="FaultIn", data_type="BOOL", group="VAR_INPUT", source_format="slwd"),
                    VariableInfo(name="MotorOut", data_type="BOOL", group="VAR_OUTPUT", source_format="slwd"),
                ],
            )
        ],
        functions=[
            PouInfo(
                name="ScaleAnalog",
                entity_id="00000000-0000-0000-0000-000000000140",
                kind="Function",
                language="ST",
                st_source="ScaleAnalog := RawIn * Gain;\n",
                variables=[
                    VariableInfo(name="RawIn", data_type="REAL", group="VAR_INPUT", source_format="slwd"),
                    VariableInfo(name="Gain", data_type="REAL", group="VAR_INPUT", source_format="slwd"),
                ],
            )
        ],
        global_variables=[
            VariableInfo(name="StartBatch", data_type="BOOL", group="VAR_GLOBAL", address="%I0.0", comment="Batch start command", source_format="slwd"),
            VariableInfo(name="MixerValve", data_type="BOOL", group="VAR_GLOBAL", address="%Q0.0", comment="Inlet valve solenoid", source_format="slwd"),
            VariableInfo(name="TankRaw", data_type="REAL", group="VAR_GLOBAL", comment="Raw tank level sensor", source_format="slwd"),
            VariableInfo(name="TargetLevel", data_type="REAL", group="VAR_GLOBAL", initial_value="85.0", comment="Target fill level", source_format="slwd"),
        ],
        data_types=[
            DataTypeInfo(
                name="BatchRecipe",
                base_type="STRUCT",
                is_controller_defined=False,
                comment="Batch mixer recipe parameters",
                members=[
                    DataTypeInfo(name="FillSetpoint", base_type="REAL", initial_value="85.0"),
                    DataTypeInfo(name="MixSeconds", base_type="INT", initial_value="45"),
                ],
            )
        ],
        tasks=[
            TaskInfo(
                name="PrimaryTask",
                entity_id="00000000-0000-0000-0000-000000000170",
                programs=["BatchSequence"],
                details={"Period": "4000"},
            )
        ],
        entities_count=9,
        warnings=[],
    )


def _build_ld_demo_project() -> Smc2Project:
    """Return a clean-room synthetic LD-only Smc2Project (ConveyorLatch_LD)."""
    sec_latch = "\n".join(
        [
            json.dumps(
                {
                    "CLs": [
                        {"__type": "LD", "Var": "StartPB", "X": 0, "Y": 0},
                        {"__type": "LD", "Var": "StopPB", "X": 1, "Y": 0, "Not": True},
                        {"__type": "ST", "Var": "BeltLatch", "X": 2, "Y": 0, "S": True},
                    ],
                    "VLs": [],
                    "CMT": "Latch conveyor run request",
                }
            ),
            json.dumps(
                {
                    "CLs": [
                        {"__type": "LD", "Var": "StopPB", "X": 0, "Y": 0},
                        {"__type": "ST", "Var": "BeltLatch", "X": 1, "Y": 0, "RS": True},
                    ],
                    "VLs": [],
                    "CMT": "Reset conveyor latch on stop",
                }
            ),
        ]
    )
    sec_out = "\n".join(
        [
            json.dumps(
                {
                    "CLs": [
                        {"__type": "LD", "Var": "BeltLatch", "X": 0, "Y": 0},
                        {
                            "__type": "FB",
                            "Name": "TON_StartDelay",
                            "X": 1,
                            "Y": 0,
                            "In": [{"__type": "PF", "Arg": "EN"}],
                            "Out": [{"__type": "PF", "Arg": "ENO"}],
                        },
                        {"__type": "ST", "Var": "BeltMotor", "X": 2, "Y": 0},
                    ],
                    "VLs": [],
                    "CMT": "Delayed conveyor motor output",
                }
            ),
        ]
    )
    return Smc2Project(
        solution_name="ConveyorLatch_LD",
        solution_id="00000000-0000-0000-0000-000000000201",
        controller_model="NJ301-1100",
        firmware_version="1.09",
        features=["V100Project", "SetUnit NJ301-1100 Ver. 1.09"],
        devices=[
            DeviceInfo(
                name="Controller_NJ",
                entity_id="00000000-0000-0000-0000-000000000210",
                device_type="Device",
                subtype="NJ301",
            )
        ],
        programs=[
            PouInfo(
                name="ConveyorControl",
                entity_id="00000000-0000-0000-0000-000000000220",
                kind="Program",
                language="LAD",
                ladder_format="ndjson",
                rung_count=3,
                raw_ladder_payload=sec_latch,
                sections=[
                    LadderSection(
                        name="LatchSection",
                        entity_id="00000000-0000-0000-0000-000000000221",
                        ladder_format="ndjson",
                        rung_count=2,
                        raw_payload=sec_latch,
                    ),
                    LadderSection(
                        name="OutputSection",
                        entity_id="00000000-0000-0000-0000-000000000222",
                        ladder_format="ndjson",
                        rung_count=1,
                        raw_payload=sec_out,
                    ),
                ],
                variables=[
                    VariableInfo(name="BeltLatch", data_type="BOOL", group="VAR", comment="Internal run latch", source_format="xml"),
                ],
            )
        ],
        global_variables=[
            VariableInfo(name="StartPB", data_type="BOOL", group="VAR_GLOBAL", address="%I0.0", comment="Start pushbutton", source_format="xml"),
            VariableInfo(name="StopPB", data_type="BOOL", group="VAR_GLOBAL", address="%I0.1", comment="Stop pushbutton", source_format="xml"),
            VariableInfo(name="BeltMotor", data_type="BOOL", group="VAR_GLOBAL", address="%Q0.0", comment="Conveyor motor contactor", source_format="xml"),
        ],
        tasks=[
            TaskInfo(
                name="PrimaryTask",
                entity_id="00000000-0000-0000-0000-000000000270",
                programs=["ConveyorControl"],
                details={"Period": "2000"},
            )
        ],
        entities_count=7,
        warnings=[],
    )


def _build_demo_project() -> Smc2Project:
    """Return a clean-room synthetic Mixed + 3D Smc2Project (ServoStation_Demo)."""
    demo_ndjson = "\n".join(
        [
            json.dumps(
                {
                    "CLs": [
                        {"__type": "LD", "Var": "StartButton", "X": 0, "Y": 0},
                        {"__type": "LD", "Var": "CycleReady", "X": 1, "Y": 0},
                        {
                            "__type": "FB",
                            "Name": "ScaleSetpoint",
                            "X": 2,
                            "Y": 0,
                            "In": [{"__type": "PF", "Arg": "EN"}],
                            "Out": [{"__type": "PF", "Arg": "ENO"}],
                        },
                        {"__type": "ST", "Var": "ConveyorRun", "X": 3, "Y": 0},
                    ],
                    "VLs": [],
                    "CMT": "Start conveyor when cycle ready",
                }
            ),
            json.dumps(
                {
                    "CLs": [
                        {"__type": "LD", "Var": "StartLatch", "X": 0, "Y": 0, "Not": True},
                        {"__type": "ST", "Var": "ConveyorRun", "X": 1, "Y": 0, "RS": True},
                    ],
                    "VLs": [],
                    "CMT": "Reset conveyor output",
                }
            ),
        ]
    )
    return Smc2Project(
        solution_name="ServoStation_Demo",
        solution_id="00000000-0000-0000-0000-000000000001",
        controller_model="NJ301-1100",
        firmware_version="1.09",
        features=["V100Project", "SetUnit NJ301-1100 Ver. 1.09"],
        devices=[
            DeviceInfo(
                name="Controller_0",
                entity_id="00000000-0000-0000-0000-000000000010",
                device_type="Device",
                subtype="NJ301",
            )
        ],
        programs=[
            PouInfo(
                name="MainProgram",
                entity_id="00000000-0000-0000-0000-000000000020",
                kind="Program",
                language="LAD",
                ladder_format="ndjson",
                rung_count=2,
                raw_ladder_payload=demo_ndjson,
                sections=[
                    LadderSection(
                        name="MainSection",
                        entity_id="00000000-0000-0000-0000-000000000021",
                        ladder_format="ndjson",
                        rung_count=2,
                        raw_payload=demo_ndjson,
                    )
                ],
                variables=[
                    VariableInfo(
                        name="StartLatch",
                        data_type="BOOL",
                        group="VAR",
                        comment="Cycle start latch",
                        source_format="slwd",
                    ),
                    VariableInfo(
                        name="CycleReady",
                        data_type="BOOL",
                        group="VAR",
                        initial_value="FALSE",
                        comment="Axis homed and ready",
                        source_format="slwd",
                    ),
                ],
            )
        ],
        function_blocks=[
            PouInfo(
                name="ScaleSetpoint",
                entity_id="00000000-0000-0000-0000-000000000030",
                kind="FunctionBlock",
                language="ST",
                st_source=(
                    "IF Enable THEN\n"
                    "    ScaledOut := RawIn * Gain;\n"
                    "ELSE\n"
                    "    ScaledOut := 0.0;\n"
                    "END_IF;\n"
                ),
                variables=[
                    VariableInfo(name="Enable", data_type="BOOL", group="VAR_INPUT", source_format="slwd"),
                    VariableInfo(name="RawIn", data_type="REAL", group="VAR_INPUT", source_format="slwd"),
                    VariableInfo(name="Gain", data_type="REAL", group="VAR_INPUT", initial_value="1.0", source_format="slwd"),
                    VariableInfo(name="ScaledOut", data_type="REAL", group="VAR_OUTPUT", source_format="slwd"),
                ],
            )
        ],
        functions=[],
        global_variables=[
            VariableInfo(
                name="StartButton",
                data_type="BOOL",
                group="VAR_GLOBAL",
                address="%I0.0",
                comment="Operator start pushbutton",
                source_format="slwd",
            ),
            VariableInfo(
                name="ConveyorRun",
                data_type="BOOL",
                group="VAR_GLOBAL",
                address="%Q0.0",
                comment="Conveyor drive run output",
                source_format="slwd",
            ),
            VariableInfo(
                name="_SystemClock",
                data_type="BOOL",
                group="VAR_GLOBAL",
                is_controller_var=True,
                comment="Built-in system flag",
                source_format="xml",
            ),
        ],
        data_types=[
            DataTypeInfo(
                name="AxisRecipe",
                base_type="STRUCT",
                is_controller_defined=False,
                comment="Motion recipe parameters",
                members=[
                    DataTypeInfo(name="TargetPos", base_type="LREAL", initial_value="100.0"),
                    DataTypeInfo(name="Velocity", base_type="LREAL", initial_value="250.0"),
                ],
            ),
            DataTypeInfo(
                name="_sSYSTEM_TIME",
                base_type="STRUCT",
                is_controller_defined=True,
                comment="Built-in controller type",
            ),
        ],
        axes=[
            AxisInfo(
                name="Axis000",
                entity_id="00000000-0000-0000-0000-000000000060",
                sections=["NexAxisGeneralSetting", "NexAxisDynamics"],
                details={"NexAxisDynamics.MaxVelocity": "1000"},
            )
        ],
        servos=[
            ServoInfo(
                device_name="ServoDrive_0",
                model="R88D-1SN01H-ECT",
                type_name="R88D-1SN01H-ECT",
                family="1S",
                firmware="2.00",
                vendor_id="131",
                product_code="10",
                revision="1",
                address="1001",
            )
        ],
        tasks=[
            TaskInfo(
                name="PrimaryTask",
                entity_id="00000000-0000-0000-0000-000000000070",
                programs=["MainProgram"],
                details={"Period": "2000"},
            )
        ],
        hmi=HmiInventory(
            present=True,
            devices=["NA5_Demo"],
            graphical_pages=["MainScreen", "AlarmScreen"],
            vb_pages=["PageEvents"],
            alarms_count=1,
            recipes_count=1,
            data_logs_count=0,
            xaml_count=2,
            asset_count=4,
            screens=[
                HmiScreen(
                    name="MainScreen",
                    page_index=0,
                    width=1280,
                    height=800,
                    background="#F7F8FA",
                    controls=[
                        HmiControl(
                            name="TitleBanner",
                            resource_key="Rectangle",
                            left=0,
                            top=0,
                            width=1280,
                            height=84,
                            text="ServoStation Operator Overview",
                            fill="#1E242B",
                            stroke="#38414D",
                        ),
                        HmiControl(
                            name="BtnStart",
                            resource_key="Button",
                            left=48,
                            top=140,
                            width=220,
                            height=88,
                            text="Start Cycle",
                            fill="#DBEAFE",
                            stroke="#2563EB",
                        ),
                        HmiControl(
                            name="BtnStop",
                            resource_key="Button",
                            left=300,
                            top=140,
                            width=220,
                            height=88,
                            text="Stop Cycle",
                            fill="#FEE2E2",
                            stroke="#DC2626",
                        ),
                        HmiControl(
                            name="SpeedDisplay",
                            resource_key="NumericDisplay",
                            left=48,
                            top=270,
                            width=260,
                            height=80,
                            text="Speed: 250.0 mm/s",
                            fill="#FFFFFF",
                            stroke="#525D6B",
                        ),
                        HmiControl(
                            name="StatusLamp",
                            resource_key="Indicator",
                            left=340,
                            top=270,
                            width=180,
                            height=80,
                            text="Axis Ready",
                            fill="#FEF3C7",
                            stroke="#D97706",
                        ),
                        HmiControl(
                            name="AlarmBanner",
                            resource_key="AlarmViewer",
                            left=48,
                            top=560,
                            width=1172,
                            height=180,
                            text="Active Alarms: 0",
                        ),
                    ],
                )
            ],
        ),
        scene_3d=Scene3DInfo(
            present=True,
            obj_count=3,
            mtl_count=2,
            extobj_count=0,
            hulobj_count=1,
            axis_names=["Axis000"],
        ),
        entities_count=14,
        warnings=[],
    )


def _build_na5_hmi_recipes_demo_project() -> Smc2Project:
    """Return a clean-room synthetic NA5 HMI & Recipes Smc2Project with lint findings."""
    sec_valve = "\n".join(
        [
            json.dumps(
                {
                    "CLs": [
                        {"__type": "LD", "Var": "RecipeStartPB", "X": 0, "Y": 0},
                        {"__type": "LD", "Var": "SafetyGateOK", "X": 1, "Y": 0},
                        {"__type": "ST", "Var": "DoseValveCmd", "X": 2, "Y": 0},
                    ],
                    "VLs": [],
                    "CMT": "Primary dosing valve enable",
                }
            ),
            json.dumps(
                {
                    "CLs": [
                        {"__type": "LD", "Var": "ManualPurgePB", "X": 0, "Y": 0},
                        {"__type": "ST", "Var": "DoseValveCmd", "X": 1, "Y": 0},
                    ],
                    "VLs": [],
                    "CMT": "Intentional OS001 duplicate coil on DoseValveCmd",
                }
            ),
        ]
    )
    return Smc2Project(
        solution_name="NA5_Recipes_Demo",
        solution_id="00000000-0000-0000-0000-000000000301",
        controller_model="NX1P2-1140DT",
        firmware_version="1.61",
        features=["V102Project", "SetUnit NX1P2-1140DT Ver. 1.61", "NA5-12W101S"],
        devices=[
            DeviceInfo(
                name="Controller_NX1P2",
                entity_id="00000000-0000-0000-0000-000000000310",
                device_type="Device",
                subtype="NX1P2",
            ),
            DeviceInfo(
                name="HMI_NA5_12W",
                entity_id="00000000-0000-0000-0000-000000000311",
                device_type="HMI",
                subtype="NA5-12W101S",
            ),
        ],
        programs=[
            PouInfo(
                name="RecipeSupervisor",
                entity_id="00000000-0000-0000-0000-000000000320",
                kind="Program",
                language="ST",
                st_source=(
                    "// NA5 Recipe loader and batch sequencer\n"
                    "IF RecipeLoadCmd THEN\n"
                    "    ActiveRecipe.BatchWeight := SelectedWeight;\n"
                    "    ActiveRecipe.MixSeconds := SelectedTime;\n"
                    "    RecipeLoaded := TRUE;\n"
                    "END_IF;\n"
                    "IF RecipeStartPB AND RecipeLoaded AND SafetyGateOK THEN\n"
                    "    BatchRunning := TRUE;\n"
                    "ELSIF AlarmActive THEN\n"
                    "    BatchRunning := FALSE;\n"
                    "END_IF;\n"
                ),
                variables=[
                    VariableInfo(name="RecipeLoaded", data_type="BOOL", group="VAR", initial_value="FALSE", source_format="slwd"),
                    VariableInfo(name="DebugStepCount", data_type="INT", group="VAR", initial_value="0", comment="Intentional OS003 unused local", source_format="slwd"),
                ],
            ),
            PouInfo(
                name="DosingValveLD",
                entity_id="00000000-0000-0000-0000-000000000321",
                kind="Program",
                language="LAD",
                ladder_format="ndjson",
                rung_count=2,
                raw_ladder_payload=sec_valve,
                sections=[
                    LadderSection(
                        name="ValveControl",
                        entity_id="00000000-0000-0000-0000-000000000322",
                        ladder_format="ndjson",
                        rung_count=2,
                        raw_payload=sec_valve,
                    )
                ],
                variables=[],
            ),
        ],
        function_blocks=[
            PouInfo(
                name="FB_AlarmLatch",
                entity_id="00000000-0000-0000-0000-000000000330",
                kind="FunctionBlock",
                language="ST",
                st_source=(
                    "IF FaultInput THEN\n"
                    "    LatchedOut := TRUE;\n"
                    "ELSIF AckInput THEN\n"
                    "    LatchedOut := FALSE;\n"
                    "END_IF;\n"
                ),
                variables=[
                    VariableInfo(name="FaultInput", data_type="BOOL", group="VAR_INPUT", source_format="slwd"),
                    VariableInfo(name="AckInput", data_type="BOOL", group="VAR_INPUT", source_format="slwd"),
                    VariableInfo(name="LatchedOut", data_type="BOOL", group="VAR_OUTPUT", source_format="slwd"),
                ],
            )
        ],
        functions=[],
        global_variables=[
            VariableInfo(name="RecipeStartPB", data_type="BOOL", group="VAR_GLOBAL", address="%I0.0", comment="HMI recipe start command", source_format="slwd"),
            VariableInfo(name="ManualPurgePB", data_type="BOOL", group="VAR_GLOBAL", address="%I0.1", comment="Manual purge pushbutton", source_format="slwd"),
            VariableInfo(name="SafetyGateOK", data_type="BOOL", group="VAR_GLOBAL", address="%I0.2", comment="Safety interlock healthy", source_format="slwd"),
            VariableInfo(name="RecipeLoadCmd", data_type="BOOL", group="VAR_GLOBAL", comment="Load selected NA5 recipe", source_format="slwd"),
            VariableInfo(name="SelectedWeight", data_type="REAL", group="VAR_GLOBAL", initial_value="125.0", comment="Target weight (kg)", source_format="slwd"),
            VariableInfo(name="SelectedTime", data_type="INT", group="VAR_GLOBAL", initial_value="60", comment="Mix duration (s)", source_format="slwd"),
            VariableInfo(name="DoseValveCmd", data_type="BOOL", group="VAR_GLOBAL", address="%Q0.0", comment="Dosing valve solenoid", source_format="slwd"),
            VariableInfo(name="BatchRunning", data_type="BOOL", group="VAR_GLOBAL", address="%Q0.1", comment="Batch active indicator", source_format="slwd"),
            VariableInfo(name="AlarmActive", data_type="BOOL", group="VAR_GLOBAL", comment="Active plant alarm summary", source_format="slwd"),
            VariableInfo(name="ActiveRecipe", data_type="RecipeRecord", group="VAR_GLOBAL", comment="Active batch recipe UDT", source_format="slwd"),
            VariableInfo(name="SpareInterlock", data_type="BOOL", group="VAR_GLOBAL", comment="Intentional OS002 unused global", source_format="slwd"),
        ],
        data_types=[
            DataTypeInfo(
                name="RecipeRecord",
                base_type="STRUCT",
                is_controller_defined=False,
                comment="Operator batch recipe structure",
                members=[
                    DataTypeInfo(name="BatchWeight", base_type="REAL", initial_value="125.0"),
                    DataTypeInfo(name="MixSeconds", base_type="INT", initial_value="60"),
                    DataTypeInfo(name="TempTarget", base_type="REAL", initial_value="72.5"),
                ],
            ),
            DataTypeInfo(
                name="AlarmSummary",
                base_type="STRUCT",
                is_controller_defined=False,
                comment="HMI alarm status flags",
                members=[
                    DataTypeInfo(name="CriticalCount", base_type="INT", initial_value="0"),
                    DataTypeInfo(name="WarningCount", base_type="INT", initial_value="0"),
                ],
            ),
        ],
        tasks=[
            TaskInfo(
                name="PrimaryTask",
                entity_id="00000000-0000-0000-0000-000000000370",
                programs=["RecipeSupervisor", "DosingValveLD"],
                details={"Period": "4000"},
            )
        ],
        hmi=HmiInventory(
            present=True,
            devices=["HMI_NA5_12W"],
            graphical_pages=["Overview", "RecipeManager", "AlarmBanner"],
            vb_pages=["RecipeEvents", "AlarmAckHandler"],
            alarms_count=18,
            recipes_count=6,
            data_logs_count=3,
            xaml_count=5,
            asset_count=12,
            screens=[
                HmiScreen(
                    name="Overview",
                    page_index=0,
                    width=1280,
                    height=800,
                    background="#F7F8FA",
                    controls=[
                        HmiControl(name="TopHeader", resource_key="Rectangle", left=0, top=0, width=1280, height=76, text="NA5 Batch Cell — Overview", fill="#1E242B", stroke="#38414D"),
                        HmiControl(name="BtnStartBatch", resource_key="Button", left=48, top=120, width=220, height=84, text="Start Batch", fill="#DBEAFE", stroke="#2563EB"),
                        HmiControl(name="BtnPurge", resource_key="Button", left=296, top=120, width=220, height=84, text="Manual Purge", fill="#FEF3C7", stroke="#D97706"),
                        HmiControl(name="WeightDisp", resource_key="NumericDisplay", left=48, top=240, width=280, height=76, text="Weight: 125.0 kg", fill="#FFFFFF", stroke="#525D6B"),
                        HmiControl(name="TempDisp", resource_key="NumericDisplay", left=356, top=240, width=280, height=76, text="Temp: 72.5 °C", fill="#FFFFFF", stroke="#525D6B"),
                        HmiControl(name="LampBatchRun", resource_key="Indicator", left=680, top=120, width=180, height=84, text="Batch Active", fill="#DCFCE7", stroke="#16A34A"),
                    ],
                ),
                HmiScreen(
                    name="RecipeManager",
                    page_index=1,
                    width=1280,
                    height=800,
                    background="#F7F8FA",
                    controls=[
                        HmiControl(name="RecipeHeader", resource_key="Rectangle", left=0, top=0, width=1280, height=76, text="Recipe Manager (6 Recipes)", fill="#1E242B", stroke="#38414D"),
                        HmiControl(name="LblRecipeName", resource_key="Label", left=48, top=116, width=420, height=44, text="Active Recipe: Standard_Blend_A", fill="#FFFFFF", stroke="#CFD5DE"),
                        HmiControl(name="NumWeightSP", resource_key="NumericDisplay", left=48, top=184, width=260, height=72, text="Weight SP: 125.0 kg", fill="#FFFFFF", stroke="#525D6B"),
                        HmiControl(name="NumMixTimeSP", resource_key="NumericDisplay", left=340, top=184, width=260, height=72, text="Mix Time: 60 s", fill="#FFFFFF", stroke="#525D6B"),
                        HmiControl(name="BtnLoadRec", resource_key="Button", left=48, top=300, width=210, height=76, text="Load Recipe", fill="#DBEAFE", stroke="#2563EB"),
                        HmiControl(name="BtnSaveRec", resource_key="Button", left=286, top=300, width=210, height=76, text="Save Recipe", fill="#E0F2FE", stroke="#0369A1"),
                    ],
                ),
                HmiScreen(
                    name="AlarmBanner",
                    page_index=2,
                    width=1280,
                    height=800,
                    background="#F7F8FA",
                    controls=[
                        HmiControl(name="AlarmHeader", resource_key="Rectangle", left=0, top=0, width=1280, height=76, text="Plant Alarm Summary (18 Configured)", fill="#1E242B", stroke="#38414D"),
                        HmiControl(name="AlarmTable", resource_key="AlarmViewer", left=48, top=116, width=1184, height=420, text="Active Alarms: 0 | Historical Logs: 3"),
                        HmiControl(name="BtnAckAll", resource_key="Button", left=48, top=572, width=240, height=76, text="Acknowledge All", fill="#FEE2E2", stroke="#DC2626"),
                        HmiControl(name="LampSafety", resource_key="Indicator", left=320, top=572, width=220, height=76, text="Safety Gate OK", fill="#DCFCE7", stroke="#16A34A"),
                    ],
                ),
            ],
        ),
        entities_count=18,
        warnings=[],
    )


def _build_pick_place_motion_3d_demo_project() -> Smc2Project:
    """Return a clean-room synthetic 2-Axis Pick & Place + 3D Smc2Project."""
    motion_ld = "\n".join(
        [
            json.dumps(
                {
                    "CLs": [
                        {"__type": "LD", "Var": "ServoEnablePB", "X": 0, "Y": 0},
                        {
                            "__type": "FB",
                            "Name": "MC_Power",
                            "X": 1,
                            "Y": 0,
                            "In": [{"__type": "PF", "Arg": "Enable"}],
                            "Out": [{"__type": "PF", "Arg": "Status"}],
                        },
                        {"__type": "ST", "Var": "AxisX_Ready", "X": 2, "Y": 0},
                    ],
                    "VLs": [],
                    "CMT": "Power on Axis_X 1S servo drive",
                }
            ),
            json.dumps(
                {
                    "CLs": [
                        {"__type": "LD", "Var": "HomeAllCmd", "X": 0, "Y": 0},
                        {"__type": "LD", "Var": "AxisX_Ready", "X": 1, "Y": 0},
                        {
                            "__type": "FB",
                            "Name": "MC_Home",
                            "X": 2,
                            "Y": 0,
                            "In": [{"__type": "PF", "Arg": "Execute"}],
                            "Out": [{"__type": "PF", "Arg": "Done"}],
                        },
                        {"__type": "ST", "Var": "AxesHomed", "X": 3, "Y": 0},
                    ],
                    "VLs": [],
                    "CMT": "Home gantry X and Z axes",
                }
            ),
            json.dumps(
                {
                    "CLs": [
                        {"__type": "LD", "Var": "CycleStartPB", "X": 0, "Y": 0},
                        {"__type": "LD", "Var": "AxesHomed", "X": 1, "Y": 0},
                        {
                            "__type": "FB",
                            "Name": "MC_MoveAbsolute",
                            "X": 2,
                            "Y": 0,
                            "In": [{"__type": "PF", "Arg": "Execute"}],
                            "Out": [{"__type": "PF", "Arg": "Done"}],
                        },
                        {"__type": "ST", "Var": "MoveComplete", "X": 3, "Y": 0},
                    ],
                    "VLs": [],
                    "CMT": "Execute pick-and-place absolute move",
                }
            ),
        ]
    )
    return Smc2Project(
        solution_name="PickPlace_2Axis_3D_Demo",
        solution_id="00000000-0000-0000-0000-000000000401",
        controller_model="NJ501-1500",
        firmware_version="1.64",
        features=["V102Project", "SetUnit NJ501-1500 Ver. 1.64", "EtherCAT Motion 2-Axis"],
        devices=[
            DeviceInfo(
                name="Controller_NJ501",
                entity_id="00000000-0000-0000-0000-000000000410",
                device_type="Device",
                subtype="NJ501",
            )
        ],
        programs=[
            PouInfo(
                name="GantryMotionLD",
                entity_id="00000000-0000-0000-0000-000000000420",
                kind="Program",
                language="LAD",
                ladder_format="ndjson",
                rung_count=3,
                raw_ladder_payload=motion_ld,
                sections=[
                    LadderSection(
                        name="ServoControl",
                        entity_id="00000000-0000-0000-0000-000000000421",
                        ladder_format="ndjson",
                        rung_count=3,
                        raw_payload=motion_ld,
                    )
                ],
                variables=[
                    VariableInfo(name="MoveComplete", data_type="BOOL", group="VAR", source_format="slwd"),
                ],
            ),
            PouInfo(
                name="PickPlaceSequenceST",
                entity_id="00000000-0000-0000-0000-000000000425",
                kind="Program",
                language="ST",
                st_source=(
                    "// 2-Axis EtherCAT Pick & Place Coordinator\n"
                    "MC_Power_Z(Axis := Axis_Z, Enable := ServoEnablePB, Status => AxisZ_Ready);\n"
                    "CASE PickStep OF\n"
                    "    0: (* Ready *)\n"
                    "        IF CycleStartPB AND AxesHomed AND AxisZ_Ready THEN\n"
                    "            PickStep := 10;\n"
                    "        END_IF;\n"
                    "    10: (* Move X to pick position *)\n"
                    "        MC_MoveAbsolute_X(Axis := Axis_X, Execute := TRUE, Position := PickPosX, Velocity := 600.0);\n"
                    "        IF MC_MoveAbsolute_X.Done THEN\n"
                    "            PickStep := 20;\n"
                    "        END_IF;\n"
                    "    20: (* Lower Z and grip part *)\n"
                    "        MC_MoveAbsolute_Z(Axis := Axis_Z, Execute := TRUE, Position := PickPosZ, Velocity := 350.0);\n"
                    "        IF MC_MoveAbsolute_Z.Done THEN\n"
                    "            GripperClose := TRUE;\n"
                    "            PickStep := 30;\n"
                    "        END_IF;\n"
                    "    30: (* Transfer to place lane *)\n"
                    "        MC_MoveAbsolute_X(Axis := Axis_X, Execute := TRUE, Position := PlacePosX, Velocity := 600.0);\n"
                    "        IF MC_MoveAbsolute_X.Done THEN\n"
                    "            GripperClose := FALSE;\n"
                    "            PickStep := 0;\n"
                    "        END_IF;\n"
                    "END_CASE;\n"
                ),
                variables=[
                    VariableInfo(name="PickStep", data_type="INT", group="VAR", initial_value="0", source_format="slwd"),
                    VariableInfo(name="AxisZ_Ready", data_type="BOOL", group="VAR", source_format="slwd"),
                ],
            ),
        ],
        function_blocks=[],
        functions=[],
        global_variables=[
            VariableInfo(name="ServoEnablePB", data_type="BOOL", group="VAR_GLOBAL", address="%I0.0", comment="Enable servo drives", source_format="slwd"),
            VariableInfo(name="HomeAllCmd", data_type="BOOL", group="VAR_GLOBAL", address="%I0.1", comment="Home X and Z axes", source_format="slwd"),
            VariableInfo(name="CycleStartPB", data_type="BOOL", group="VAR_GLOBAL", address="%I0.2", comment="Start pick & place cycle", source_format="slwd"),
            VariableInfo(name="AxisX_Ready", data_type="BOOL", group="VAR_GLOBAL", comment="Axis_X servo ready", source_format="slwd"),
            VariableInfo(name="AxesHomed", data_type="BOOL", group="VAR_GLOBAL", comment="Both gantry axes homed", source_format="slwd"),
            VariableInfo(name="GripperClose", data_type="BOOL", group="VAR_GLOBAL", address="%Q0.0", comment="Pneumatic vacuum gripper", source_format="slwd"),
            VariableInfo(name="PickPosX", data_type="LREAL", group="VAR_GLOBAL", initial_value="120.0", comment="Pick X coordinate (mm)", source_format="slwd"),
            VariableInfo(name="PickPosZ", data_type="LREAL", group="VAR_GLOBAL", initial_value="85.0", comment="Pick Z coordinate (mm)", source_format="slwd"),
            VariableInfo(name="PlacePosX", data_type="LREAL", group="VAR_GLOBAL", initial_value="480.0", comment="Place X coordinate (mm)", source_format="slwd"),
        ],
        data_types=[
            DataTypeInfo(
                name="GantryPoint",
                base_type="STRUCT",
                is_controller_defined=False,
                comment="2-Axis gantry target point",
                members=[
                    DataTypeInfo(name="PosX", base_type="LREAL", initial_value="120.0"),
                    DataTypeInfo(name="PosZ", base_type="LREAL", initial_value="85.0"),
                    DataTypeInfo(name="Speed", base_type="LREAL", initial_value="600.0"),
                ],
            )
        ],
        axes=[
            AxisInfo(
                name="Axis_X",
                entity_id="00000000-0000-0000-0000-000000000460",
                sections=["NexAxisGeneralSetting", "NexAxisDynamics", "NexAxisHoming"],
                details={"NexAxisDynamics.MaxVelocity": "1200", "NexAxisGeneralSetting.AxisNo": "0"},
            ),
            AxisInfo(
                name="Axis_Z",
                entity_id="00000000-0000-0000-0000-000000000461",
                sections=["NexAxisGeneralSetting", "NexAxisDynamics", "NexAxisHoming"],
                details={"NexAxisDynamics.MaxVelocity": "800", "NexAxisGeneralSetting.AxisNo": "1"},
            ),
        ],
        servos=[
            ServoInfo(
                device_name="Drive_AxisX",
                model="R88D-1SN01H-ECT",
                type_name="R88D-1SN01H-ECT",
                family="1S",
                firmware="2.10",
                vendor_id="131",
                product_code="10",
                revision="2",
                address="1001",
            ),
            ServoInfo(
                device_name="Drive_AxisZ",
                model="R88D-1SN04H-ECT",
                type_name="R88D-1SN04H-ECT",
                family="1S",
                firmware="2.10",
                vendor_id="131",
                product_code="12",
                revision="2",
                address="1002",
            ),
        ],
        tasks=[
            TaskInfo(
                name="PrimaryTask",
                entity_id="00000000-0000-0000-0000-000000000470",
                programs=["GantryMotionLD", "PickPlaceSequenceST"],
                details={"Period": "1000"},
            )
        ],
        scene_3d=Scene3DInfo(
            present=True,
            obj_count=6,
            mtl_count=4,
            extobj_count=2,
            hulobj_count=2,
            axis_names=["Axis_X", "Axis_Z"],
        ),
        entities_count=20,
        warnings=[],
    )


def _package_wheel_zip(out_zip: Path) -> None:
    """Bundle src/open_smc2/*.py into a pure-Python zip importable by Pyodide."""
    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for py_file in sorted(PKG_DIR.glob("*.py")):
            arcname = f"open_smc2/{py_file.name}"
            zf.write(py_file, arcname=arcname)


_INDEX_HTML = r"""<!DOCTYPE html>
<html lang="en" data-theme="light" data-layout="classic">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>open-smc2 — Client-Side .smc2 Inspector</title>
<style>
  :root, [data-theme="light"] {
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
  }
  * { box-sizing: border-box; }
  body {
    margin: 0;
    font-family: "Segoe UI", system-ui, -apple-system, Arial, sans-serif;
    background: var(--bg-canvas);
    color: var(--ink-primary);
    display: flex;
    flex-direction: column;
    height: 100vh;
    overflow: hidden;
    font-size: 13px;
  }
  header {
    height: 49px;
    flex-shrink: 0;
    background: var(--bg-surface);
    border-bottom: 1px solid var(--border);
    padding: 0 16px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    flex-wrap: nowrap;
  }
  .hdr-left { display: flex; align-items: center; gap: 10px; min-width: 0; overflow: hidden; }
  .title { font-weight: 700; font-size: 15px; color: var(--ink-primary); white-space: nowrap; }
  .gh-link {
    font-size: 12px;
    color: var(--accent-active);
    text-decoration: none;
    white-space: nowrap;
  }
  .gh-link:hover { text-decoration: underline; }
  .privacy-pill {
    background: #E0F2FE;
    color: #0369A1;
    border: 1px solid #7DD3FC;
    border-radius: 4px;
    padding: 3px 10px;
    font-size: 12px;
    font-weight: 600;
    box-shadow: none;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  [data-theme="dark"] .privacy-pill {
    background: #172554;
    color: #93C5FD;
    border-color: #1D4ED8;
  }
  .actions { display: flex; gap: 6px; flex-wrap: nowrap; align-items: center; flex-shrink: 0; }
  .pill-group { display: inline-flex; border: 1px solid var(--border); border-radius: 4px; overflow: hidden; }
  .pill-group .btn {
    border: 0;
    border-radius: 0;
    padding: 4px 9px;
    font-size: 12px;
    font-weight: 600;
    background: var(--bg-elevated);
    color: var(--ink-primary);
  }
  .pill-group .btn.active,
  [data-theme="dark"] .pill-group .btn.active {
    background: #2563EB;
    color: #FFFFFF;
  }
  .btn {
    border: 1px solid var(--border);
    background: var(--bg-elevated);
    color: var(--ink-primary);
    padding: 4px 10px;
    border-radius: 4px;
    cursor: pointer;
    font-size: 12px;
    font-weight: 500;
    white-space: nowrap;
  }
  .btn:hover { border-color: var(--accent-active); }
  .btn.active { background: var(--accent-active); color: #fff; border-color: var(--accent-active); }
  .shell-label {
    font-size: 11px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: var(--ink-secondary);
    white-space: nowrap;
  }
  .shell-select {
    height: 28px;
    padding: 0 26px 0 10px;
    font-family: inherit;
    font-size: 12px;
    font-weight: 600;
    border-radius: 4px;
    border: 1px solid var(--border);
    background-color: var(--bg-elevated);
    background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='10' height='6' viewBox='0 0 10 6'%3E%3Cpath d='M1 1l4 4 4-4' fill='none' stroke='%23525D6B' stroke-width='1.5' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E");
    background-repeat: no-repeat;
    background-position: right 9px center;
    color: var(--ink-primary);
    cursor: pointer;
    appearance: none;
    -webkit-appearance: none;
    white-space: nowrap;
  }
  [data-theme="dark"] .shell-select {
    background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='10' height='6' viewBox='0 0 10 6'%3E%3Cpath d='M1 1l4 4 4-4' fill='none' stroke='%2398A2B3' stroke-width='1.5' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E");
  }
  .shell-select:hover:not(:disabled) { border-color: #2563EB; }
  .shell-select:focus-visible { outline: 2px solid #2563EB; outline-offset: 1px; border-color: #2563EB; }
  .shell-select:disabled { opacity: 0.45; cursor: not-allowed; }
  .shell-select-export:not(:disabled) {
    border-color: #2563EB;
    background-color: #2563EB;
    color: #FFFFFF;
    background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='10' height='6' viewBox='0 0 10 6'%3E%3Cpath d='M1 1l4 4 4-4' fill='none' stroke='%23FFFFFF' stroke-width='1.5' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E");
  }
  .shell-select-export option {
    background-color: var(--bg-elevated);
    color: var(--ink-primary);
  }
  .btn:disabled { opacity: 0.48; cursor: not-allowed; }
  .container { flex: 1; display: flex; flex-direction: column; min-height: 0; overflow: hidden; }

  /* Classic (open-awl / open-zap exact geometry): full-bleed Row 2 utility bar + seamless viewer */
  [data-layout="classic"] .toolbar-bar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: nowrap;
    gap: 12px;
    background: var(--bg-surface);
    border-bottom: 1px solid var(--border);
    padding: 6px 14px;
    min-height: 44px;
    flex-shrink: 0;
  }
  [data-layout="classic"] .demo-strip { display: flex; gap: 6px; align-items: center; flex-wrap: nowrap; flex-shrink: 0; }
  [data-layout="classic"] #dropzone {
    flex: 1;
    min-width: 240px;
    border: 1px dashed var(--border);
    border-radius: 4px;
    background: var(--bg-elevated);
    padding: 5px 12px;
    cursor: pointer;
    font-size: 12px;
    text-align: center;
    color: var(--ink-secondary);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  [data-layout="classic"] #dropzone strong { font-weight: 500; color: var(--ink-secondary); }
  [data-layout="classic"] .dropzone-sub { display: none; }
  .export-strip { display: flex; gap: 6px; align-items: center; flex-wrap: nowrap; flex-shrink: 0; }
  [data-layout="classic"] .status {
    display: none;
  }
  [data-layout="classic"] #viewer {
    flex: 1;
    width: 100%;
    min-height: 0;
    border: 0;
    border-radius: 0;
    margin: 0;
    background: var(--bg-canvas);
    display: none;
  }

  /* Compact (open-smc2-only sidebar workspace) — locked 100vh shell + single-row utility bar */
  [data-layout="compact"] .toolbar-bar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: nowrap;
    gap: 12px;
    background: var(--bg-surface);
    border-bottom: 1px solid var(--border);
    padding: 6px 14px;
    min-height: 44px;
    flex-shrink: 0;
  }
  [data-layout="compact"] .demo-strip {
    display: flex;
    gap: 6px;
    align-items: center;
    flex-wrap: nowrap;
    flex-shrink: 0;
  }
  [data-layout="compact"] #dropzone {
    flex: 1;
    min-width: 240px;
    border: 1px dashed var(--border);
    border-radius: 4px;
    background: var(--bg-elevated);
    padding: 5px 12px;
    cursor: pointer;
    font-size: 12px;
    text-align: center;
    color: var(--ink-secondary);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  [data-layout="compact"] #dropzone strong { font-weight: 500; color: var(--ink-secondary); }
  [data-layout="compact"] .dropzone-sub { display: none; }
  [data-layout="compact"] .export-strip {
    display: flex;
    gap: 6px;
    align-items: center;
    flex-wrap: nowrap;
    flex-shrink: 0;
  }
  [data-layout="compact"] .status { display: none; }
  [data-layout="compact"] #viewer {
    flex: 1;
    width: 100%;
    min-height: 0;
    border: 0;
    border-radius: 0;
    margin: 0;
    background: var(--bg-canvas);
    display: none;
  }

  #dropzone.dragover { border-color: var(--accent-active); background: var(--accent-active-bg); }
  #diff-bar {
    display: none;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 10px;
    background: var(--bg-surface);
    border-bottom: 1px solid var(--border);
    padding: 8px 16px;
  }
  #diff-bar.open { display: flex; }
  .diff-field { display: inline-flex; align-items: center; gap: 6px; font-size: 12px; color: var(--ink-secondary); }
  .diff-field input[type="file"] { font-size: 12px; color: var(--ink-primary); max-width: 220px; }
  .diff-actions { display: inline-flex; align-items: center; gap: 6px; }
  .btn-primary {
    border: 1px solid var(--accent-active);
    background: var(--accent-active);
    color: #fff;
    padding: 4px 12px;
    border-radius: 4px;
    cursor: pointer;
    font-size: 12px;
    font-weight: 600;
    white-space: nowrap;
  }
  .btn-primary:hover { filter: brightness(0.95); }
  .status { font-size: 12px; color: var(--ink-secondary); }
  footer {
    flex-shrink: 0;
    max-width: 100%;
    overflow: hidden;
    text-overflow: ellipsis;
    background: var(--bg-surface);
    border-top: 1px solid var(--border);
    padding: 6px 14px;
    font-size: 10.5px;
    line-height: 1.3;
    color: var(--ink-secondary);
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
    white-space: nowrap;
  }
  footer a { color: var(--accent-active); text-decoration: none; }
  footer a:hover { text-decoration: underline; }
  .footer-disclaimer { color: var(--ink-secondary); text-align: left; }
  .footer-links { white-space: nowrap; }
  @media (max-width: 1100px) {
    footer { flex-wrap: wrap; white-space: normal; }
  }
  @media (max-width: 960px) {
    .privacy-pill { display: none; }
  }
</style>
</head>
<body>
<input type="file" id="file-input" accept=".smc2,.zip" hidden>
<header>
  <div class="hdr-left">
    <div class="title">open-smc2</div>
    <a class="gh-link" href="https://github.com/siegzeon0079/open-smc2" target="_blank" rel="noopener noreferrer">GitHub</a>
    <span class="privacy-pill" id="hdr-subtitle">100% Local in Your Browser (WebAssembly) — Files Never Leave Your Device</span>
  </div>
  <div class="actions">
    <button type="button" class="btn hdr-btn" id="btn-diff">Semantic Diff (2 Files)</button>
    <div class="pill-group" aria-label="Layout">
      <button type="button" class="btn active" data-layout-btn="classic" id="btn-layout-classic">Classic</button>
      <button type="button" class="btn" data-layout-btn="compact" id="btn-layout-compact">Compact</button>
    </div>
    <div class="pill-group" aria-label="Language">
      <button type="button" class="btn active" data-lang="en">EN</button>
      <button type="button" class="btn" data-lang="es">ES</button>
    </div>
    <button type="button" class="btn" id="theme-toggle">Toggle Theme</button>
  </div>
</header>
<main class="container">
  <div class="toolbar-bar">
    <div class="demo-strip">
      <label for="demo-select" class="shell-label" id="demo-label">Demos</label>
      <select id="demo-select" class="shell-select" aria-label="Instant Demos">
        <option value="" disabled id="demo-placeholder">Instant Demos…</option>
        <option value="demos/st_only.html" id="demo-st">ST Only</option>
        <option value="demos/ld_only.html" id="demo-ld">LD Only</option>
        <option value="demos/mixed_3d.html" id="demo-mixed" selected>Mixed + 3D</option>
        <option value="demos/na5_hmi_recipes.html" id="demo-hmi">NA5 HMI &amp; Recipes</option>
        <option value="demos/pick_place_3d.html" id="demo-pickplace">Pick &amp; Place (2-Axis + 3D)</option>
      </select>
    </div>
    <div id="dropzone" role="button" tabindex="0">
      <strong id="dropzone-label">Drop a .smc2 archive here, or click to select</strong>
      <div class="dropzone-sub" id="dropzone-sub">Files stay entirely inside your browser — nothing is uploaded.</div>
    </div>
    <div class="export-strip">
      <button type="button" class="btn" id="open-3d" hidden>3D Viewer</button>
      <select id="export-select" class="shell-select shell-select-export" aria-label="Export" disabled>
        <option value="" id="export-placeholder">Export…</option>
        <option id="dl-html" value="html">dossier.html</option>
        <option id="dl-json" value="json">project.json</option>
        <option id="dl-plcopen" value="plcopen">plcopen.xml</option>
        <option id="dl-sarif" value="sarif">lint.sarif</option>
        <option id="dl-tia-zip" value="tia_zip">tia_migration.zip</option>
        <option id="dl-bundle" value="bundle">export.zip</option>
      </select>
    </div>
  </div>
  <div id="diff-bar" aria-label="Semantic Diff">
    <label class="diff-field"><span id="diff-before-label">Before .smc2</span> <input type="file" id="diff-before" accept=".smc2,.zip"></label>
    <label class="diff-field"><span id="diff-after-label">After .smc2</span> <input type="file" id="diff-after" accept=".smc2,.zip"></label>
    <div class="diff-actions">
      <button type="button" class="btn-primary" id="btn-run-diff">Compare</button>
      <button type="button" class="btn hdr-btn" id="btn-close-diff">Close</button>
    </div>
  </div>
  <div class="status" id="status">Ready. Select a built-in demo or drop a .smc2 file (Pyodide loads on first file inspection).</div>
  <iframe id="viewer" sandbox="allow-scripts allow-same-origin" title="open-smc2 dossier"></iframe>
</main>
<footer>
  <div class="footer-disclaimer" id="footer-disclaimer">Independent clean-room MIT project — not affiliated with or endorsed by OMRON Corporation, Siemens AG, or PLCopen. All trademarks belong to their respective owners.</div>
  <div class="footer-links">
    <a href="https://github.com/siegzeon0079/open-zap">open-zap</a> ·
    <a href="https://github.com/siegzeon0079/open-awl">open-awl</a> ·
    <a href="https://github.com/siegzeon0079/smc2-3d-viewer">smc2-3d-viewer</a>
  </div>
</footer>
<script src="https://cdn.jsdelivr.net/pyodide/v0.26.4/full/pyodide.js"></script>
<script>
(function() {
  var UI_TEXT = {
    en: {
      subtitle: '100% Local in Your Browser (WebAssembly) — Files Never Leave Your Device',
      classic: 'Classic',
      compact: 'Compact',
      themeToggle: 'Toggle Theme',
      demoLabel: 'Demos',
      demoPlaceholder: 'Instant Demos…',
      exportPlaceholder: 'Export…',
      open3d: '3D Viewer',
      dlHtml: 'dossier.html',
      dlJson: 'project.json',
      dlPlcopen: 'plcopen.xml',
      dlSarif: 'lint.sarif',
      dlTiaZip: 'tia_migration.zip',
      dlBundle: 'export.zip',
      diffBtn: 'Semantic Diff (2 Files)',
      diffBefore: 'Before .smc2',
      diffAfter: 'After .smc2',
      diffRun: 'Compare',
      diffClose: 'Close',
      dropLabel: 'Drop a .smc2 archive here, or click to select',
      dropSub: 'Files stay entirely inside your browser — nothing is uploaded.',
      demoSt: 'ST Only',
      demoLd: 'LD Only',
      demoMixed: 'Mixed + 3D',
      demoHmi: 'NA5 HMI & Recipes',
      demoPickPlace: 'Pick & Place (2-Axis + 3D)',
      ready: 'Ready. Select a built-in demo or drop a .smc2 file (Pyodide loads on first file inspection).',
      footerDisclaimer: 'Independent clean-room MIT project — not affiliated with or endorsed by OMRON Corporation, Siemens AG, or PLCopen. All trademarks belong to their respective owners.'
    },
    es: {
      subtitle: '100% local en tu navegador (WebAssembly) — Los archivos nunca salen de tu dispositivo',
      classic: 'Clásico',
      compact: 'Compacto',
      themeToggle: 'Cambiar tema',
      demoLabel: 'Demos',
      demoPlaceholder: 'Demos rápidos…',
      exportPlaceholder: 'Exportar…',
      open3d: 'Visor 3D',
      dlHtml: 'dossier.html',
      dlJson: 'project.json',
      dlPlcopen: 'plcopen.xml',
      dlSarif: 'lint.sarif',
      dlTiaZip: 'tia_migration.zip',
      dlBundle: 'export.zip',
      diffBtn: 'Diferencia semántica (2 archivos)',
      diffBefore: 'Antes .smc2',
      diffAfter: 'Después .smc2',
      diffRun: 'Comparar',
      diffClose: 'Cerrar',
      dropLabel: 'Arrastre un archivo .smc2 aquí o haga clic para seleccionar',
      dropSub: 'Los archivos permanecen en su navegador — no se sube nada.',
      demoSt: 'Solo ST',
      demoLd: 'Solo LD',
      demoMixed: 'Mixto + 3D',
      demoHmi: 'HMI NA5 y Recetas',
      demoPickPlace: 'Pick & Place (2 Ejes + 3D)',
      ready: 'Listo. Seleccione una demo integrada o arrastre un archivo .smc2 (Pyodide se carga al inspeccionar).',
      footerDisclaimer: 'Proyecto independiente MIT (clean-room) — no está afiliado ni respaldado por OMRON Corporation, Siemens AG ni PLCopen. Todas las marcas pertenecen a sus respectivos propietarios.'
    }
  };

  var pyodideReady = null;
  var lastHtml = '';
  var lastJson = '';
  var lastPlcopen = '';
  var lastSarif = '';
  var lastTiaZipB64 = '';
  var lastBundleB64 = '';
  var lastBaseName = 'dossier';
  var lastBuffer = null;
  var lastFilename = '';
  var selectedLang = 'en';
  var selectedLayout = 'classic';
  var selectedTheme = 'light';
  var currentDemoBase = 'demos/mixed_3d.html';
  var hasLoadedContent = false;
  var isViewingUserFile = false;
  var lastBlobUrl = null;
  var loadSeq = 0;

  try {
    var saved = localStorage.getItem('open_smc2_layout');
    if (saved === 'classic' || saved === 'compact') selectedLayout = saved;
    var savedTheme = localStorage.getItem('open_smc2_theme');
    if (savedTheme === 'dark' || savedTheme === 'light') selectedTheme = savedTheme;
  } catch (e) {}

  var dropzone = document.getElementById('dropzone');
  var fileInput = document.getElementById('file-input');
  var statusEl = document.getElementById('status');
  var viewer = document.getElementById('viewer');
  var themeToggleBtn = document.getElementById('theme-toggle');
  var demoSelect = document.getElementById('demo-select');
  var exportSelect = document.getElementById('export-select');
  var open3dBtn = document.getElementById('open-3d');
  var dlHtmlOpt = document.getElementById('dl-html');
  var dlJsonOpt = document.getElementById('dl-json');
  var dlPlcopenOpt = document.getElementById('dl-plcopen');
  var dlSarifOpt = document.getElementById('dl-sarif');
  var dlTiaZipOpt = document.getElementById('dl-tia-zip');
  var dlBundleOpt = document.getElementById('dl-bundle');
  var btnDiff = document.getElementById('btn-diff');
  var diffBar = document.getElementById('diff-bar');
  var diffBeforeInput = document.getElementById('diff-before');
  var diffAfterInput = document.getElementById('diff-after');
  var btnRunDiff = document.getElementById('btn-run-diff');
  var btnCloseDiff = document.getElementById('btn-close-diff');

  function syncViewerPrefs() {
    if (!viewer.contentWindow) return;
    viewer.contentWindow.postMessage({ type: 'setDossierTheme', theme: selectedTheme }, '*');
    viewer.contentWindow.postMessage({ type: 'setDossierLayout', layout: selectedLayout }, '*');
  }

  function applyTheme(theme) {
    selectedTheme = (theme === 'light') ? 'light' : 'dark';
    document.documentElement.setAttribute('data-theme', selectedTheme);
    try { localStorage.setItem('open_smc2_theme', selectedTheme); } catch (e) {}
    syncViewerPrefs();
  }

  function demoUrlForLang(baseSrc) {
    if (selectedLang === 'es') {
      return baseSrc.replace(/\.html$/, '_es.html');
    }
    return baseSrc;
  }

  function clearBlobUrl() {
    if (lastBlobUrl) {
      URL.revokeObjectURL(lastBlobUrl);
      lastBlobUrl = null;
    }
  }

  function showLoadedHtml() {
    clearBlobUrl();
    lastBlobUrl = URL.createObjectURL(new Blob([lastHtml], { type: 'text/html;charset=utf-8' }));
    viewer.removeAttribute('srcdoc');
    viewer.removeAttribute('src');
    viewer.src = lastBlobUrl;
  }

  function applyLang(lang) {
    selectedLang = UI_TEXT[lang] ? lang : 'en';
    var t = UI_TEXT[selectedLang];
    document.getElementById('hdr-subtitle').textContent = t.subtitle;
    document.getElementById('btn-layout-classic').textContent = t.classic;
    document.getElementById('btn-layout-compact').textContent = t.compact;
    if (themeToggleBtn) themeToggleBtn.textContent = t.themeToggle;
    var demoLabelEl = document.getElementById('demo-label');
    if (demoLabelEl) demoLabelEl.textContent = t.demoLabel;
    var demoPhEl = document.getElementById('demo-placeholder');
    if (demoPhEl) demoPhEl.textContent = t.demoPlaceholder;
    var exportPhEl = document.getElementById('export-placeholder');
    if (exportPhEl) exportPhEl.textContent = t.exportPlaceholder;
    open3dBtn.textContent = t.open3d;
    if (dlHtmlOpt) dlHtmlOpt.textContent = t.dlHtml;
    if (dlJsonOpt) dlJsonOpt.textContent = t.dlJson;
    if (dlPlcopenOpt) dlPlcopenOpt.textContent = t.dlPlcopen;
    if (dlSarifOpt) dlSarifOpt.textContent = t.dlSarif;
    if (dlTiaZipOpt) dlTiaZipOpt.textContent = t.dlTiaZip;
    if (dlBundleOpt) dlBundleOpt.textContent = t.dlBundle;
    if (btnDiff) btnDiff.textContent = t.diffBtn;
    var diffBeforeLbl = document.getElementById('diff-before-label');
    if (diffBeforeLbl) diffBeforeLbl.textContent = t.diffBefore;
    var diffAfterLbl = document.getElementById('diff-after-label');
    if (diffAfterLbl) diffAfterLbl.textContent = t.diffAfter;
    if (btnRunDiff) btnRunDiff.textContent = t.diffRun;
    if (btnCloseDiff) btnCloseDiff.textContent = t.diffClose;
    document.getElementById('dropzone-label').textContent = t.dropLabel;
    document.getElementById('dropzone-sub').textContent = t.dropSub;
    document.getElementById('demo-st').textContent = t.demoSt;
    document.getElementById('demo-ld').textContent = t.demoLd;
    document.getElementById('demo-mixed').textContent = t.demoMixed;
    document.getElementById('demo-hmi').textContent = t.demoHmi;
    document.getElementById('demo-pickplace').textContent = t.demoPickPlace;
    var footerDiscEl = document.getElementById('footer-disclaimer');
    if (footerDiscEl) footerDiscEl.textContent = t.footerDisclaimer;
    if (!hasLoadedContent) statusEl.textContent = t.ready;
    document.querySelectorAll('[data-lang]').forEach(function(b) {
      b.classList.toggle('active', b.getAttribute('data-lang') === selectedLang);
    });
    if (isViewingUserFile && lastBuffer) {
      var seq = loadSeq;
      renderLoadedBuffer(seq).catch(function(err) {
        if (seq === loadSeq) setStatus('Error: ' + err.message);
      });
    } else if (hasLoadedContent && currentDemoBase) {
      loadDemo(currentDemoBase);
    }
  }

  function applyLayout(layout) {
    selectedLayout = (layout === 'compact') ? 'compact' : 'classic';
    document.documentElement.setAttribute('data-layout', selectedLayout);
    try { localStorage.setItem('open_smc2_layout', selectedLayout); } catch (e) {}
    document.querySelectorAll('[data-layout-btn]').forEach(function(b) {
      b.classList.toggle('active', b.getAttribute('data-layout-btn') === selectedLayout);
    });
    syncViewerPrefs();
    if (selectedLayout === 'classic' && !hasLoadedContent) {
      loadDemo('demos/mixed_3d.html');
    } else if (selectedLayout === 'compact' && !hasLoadedContent) {
      viewer.style.display = 'none';
    }
  }

  function setExportState(enabled, onlyHtml) {
    if (!exportSelect) return;
    exportSelect.disabled = !enabled;
    exportSelect.value = '';
    if (dlHtmlOpt) dlHtmlOpt.disabled = !enabled;
    var restDisabled = !enabled || Boolean(onlyHtml);
    if (dlJsonOpt) dlJsonOpt.disabled = restDisabled;
    if (dlPlcopenOpt) dlPlcopenOpt.disabled = restDisabled;
    if (dlSarifOpt) dlSarifOpt.disabled = restDisabled;
    if (dlTiaZipOpt) dlTiaZipOpt.disabled = restDisabled;
    if (dlBundleOpt) dlBundleOpt.disabled = restDisabled;
  }

  function loadDemo(src) {
    loadSeq += 1;
    clearBlobUrl();
    currentDemoBase = src;
    var resolvedSrc = demoUrlForLang(src) + '?v=__BUILD_HASH__';
    isViewingUserFile = false;
    hasLoadedContent = true;
    viewer.removeAttribute('srcdoc');
    viewer.src = resolvedSrc;
    viewer.style.display = 'block';
    if (demoSelect) demoSelect.value = src;
    if (open3dBtn) open3dBtn.hidden = true;
    setExportState(false, false);
    statusEl.textContent = 'Demo: ' + resolvedSrc;
  }

  function setStatus(msg) {
    statusEl.textContent = msg;
  }

  async function initPyodide(seq) {
    if (pyodideReady) return pyodideReady;
    pyodideReady = (async function() {
      if (seq === undefined || seq === loadSeq) setStatus('Loading Pyodide runtime...');
      var pyodide = await loadPyodide();
      if (seq === undefined || seq === loadSeq) setStatus('Loading open-smc2 package...');
      var resp = await fetch('open_smc2_pkg.zip?v=__BUILD_HASH__', { cache: 'no-store' });
      if (!resp.ok) throw new Error('Failed to fetch open_smc2_pkg.zip');
      var pkgBytes = new Uint8Array(await resp.arrayBuffer());
      pyodide.FS.writeFile('/tmp/open_smc2_pkg.zip', pkgBytes);
      await pyodide.runPythonAsync(
        'import json, sys, zipfile\n' +
        'import base64\n' +
        'with zipfile.ZipFile("/tmp/open_smc2_pkg.zip", "r") as zf:\n' +
        '    zf.extractall("/tmp/open_smc2_src")\n' +
        'if "/tmp/open_smc2_src" not in sys.path:\n' +
        '    sys.path.insert(0, "/tmp/open_smc2_src")\n' +
        'from open_smc2 import diff_projects, export_plcopen_xml, load_smc2, render_diff_html, render_html_dossier\n' +
        'from open_smc2.bundle import build_export_bundle_bytes\n' +
        'from open_smc2.linter import render_lint_sarif\n' +
        'from open_smc2.tia_migration import build_tia_migration_zip_bytes\n'
      );
      return pyodide;
    })();
    return pyodideReady;
  }

  async function handleFile(file) {
    if (!file) return;
    var seq = ++loadSeq;
    lastBaseName = file.name.replace(/\.[^.]+$/, '') || 'dossier';
    isViewingUserFile = true;
    try {
      setStatus('Inspecting ' + file.name + '...');
      var rawBuf = await file.arrayBuffer();
      if (seq !== loadSeq) return;
      lastBuffer = rawBuf;
      lastFilename = file.name;
      await renderLoadedBuffer(seq);
      if (seq !== loadSeq) return;
      setStatus('Loaded ' + file.name + ' successfully.');
    } catch (err) {
      if (seq !== loadSeq) return;
      setStatus('Error: ' + err.message);
    }
  }

  async function renderLoadedBuffer(seq) {
    var buffer = lastBuffer;
    var lang = selectedLang;
    var pyodide = await initPyodide(seq);
    if (seq !== loadSeq || buffer !== lastBuffer || lang !== selectedLang) return;
    setStatus('Rendering ' + (lastFilename || 'dossier') + '...');
    var buf = new Uint8Array(buffer);
    pyodide.globals.set('_smc2_bytes', buf);
    pyodide.globals.set('_selected_lang', lang);
    var resultJson = await pyodide.runPythonAsync(
      '_proj = load_smc2(bytes(_smc2_bytes))\n' +
      '_html = render_html_dossier(_proj, lang=str(_selected_lang))\n' +
      '_data = json.dumps(_proj.to_dict(), indent=2)\n' +
      '_plcopen = export_plcopen_xml(_proj)\n' +
      '_sarif = render_lint_sarif(_proj)\n' +
      '_tia_zip = base64.b64encode(build_tia_migration_zip_bytes(_proj)).decode("ascii")\n' +
      '_bundle = base64.b64encode(build_export_bundle_bytes(_proj, lang=str(_selected_lang))).decode("ascii")\n' +
      'json.dumps({"html": _html, "json": _data, "plcopen": _plcopen, "sarif": _sarif, "tia_zip_b64": _tia_zip, "bundle_b64": _bundle, "has3d": bool(_proj.scene_3d.present)})\n'
    );
    if (seq !== loadSeq || buffer !== lastBuffer || lang !== selectedLang) return;
    var parsed = JSON.parse(resultJson);
    lastHtml = parsed.html;
    lastJson = parsed.json;
    lastPlcopen = parsed.plcopen;
    lastSarif = parsed.sarif;
    lastTiaZipB64 = parsed.tia_zip_b64;
    lastBundleB64 = parsed.bundle_b64;
    hasLoadedContent = true;
    showLoadedHtml();
    viewer.style.display = 'block';
    if (demoSelect) demoSelect.value = '';
    if (open3dBtn) open3dBtn.hidden = !parsed.has3d;
    setExportState(true, false);
  }

  async function runSemanticDiff() {
    var f1 = diffBeforeInput && diffBeforeInput.files ? diffBeforeInput.files[0] : null;
    var f2 = diffAfterInput && diffAfterInput.files ? diffAfterInput.files[0] : null;
    if (!f1 || !f2) {
      setStatus('Select both Before and After .smc2 archives to compare.');
      return;
    }
    var seq = ++loadSeq;
    try {
      var pyodide = await initPyodide(seq);
      if (seq !== loadSeq) return;
      setStatus('Comparing ' + f1.name + ' vs ' + f2.name + '...');
      var b1 = new Uint8Array(await f1.arrayBuffer());
      if (seq !== loadSeq) return;
      var b2 = new Uint8Array(await f2.arrayBuffer());
      if (seq !== loadSeq) return;
      pyodide.globals.set('_b1', b1);
      pyodide.globals.set('_b2', b2);
      pyodide.globals.set('_selected_lang', selectedLang);
      var diffHtml = await pyodide.runPythonAsync(
        'render_diff_html(diff_projects(load_smc2(bytes(_b1)), load_smc2(bytes(_b2))), lang=str(_selected_lang))\n'
      );
      if (seq !== loadSeq) return;
      lastHtml = diffHtml;
      lastJson = '';
      lastPlcopen = '';
      lastSarif = '';
      lastTiaZipB64 = '';
      lastBundleB64 = '';
      lastBaseName = 'semantic_diff';
      isViewingUserFile = false;
      hasLoadedContent = true;
      showLoadedHtml();
      viewer.style.display = 'block';
      if (demoSelect) demoSelect.value = '';
      if (open3dBtn) open3dBtn.hidden = true;
      setExportState(true, true);
      setStatus('Semantic diff ready: ' + f1.name + ' -> ' + f2.name);
    } catch (err) {
      if (seq !== loadSeq) return;
      setStatus('Diff error: ' + err.message);
    }
  }

  function downloadText(content, filename, mime) {
    var blob = new Blob([content], { type: mime });
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  }

  document.querySelectorAll('[data-lang]').forEach(function(btn) {
    btn.addEventListener('click', function() { applyLang(btn.getAttribute('data-lang')); });
  });
  document.querySelectorAll('[data-layout-btn]').forEach(function(btn) {
    btn.addEventListener('click', function() { applyLayout(btn.getAttribute('data-layout-btn')); });
  });
  if (demoSelect) {
    demoSelect.addEventListener('change', function() {
      if (demoSelect.value) loadDemo(demoSelect.value);
    });
  }
  if (themeToggleBtn) {
    themeToggleBtn.addEventListener('click', function() {
      applyTheme(selectedTheme === 'dark' ? 'light' : 'dark');
    });
  }
  viewer.addEventListener('load', syncViewerPrefs);

  window.addEventListener('message', function(ev) {
    if (ev.data && ev.data.type === 'dossierThemeChanged') {
      applyTheme(ev.data.theme === 'dark' ? 'dark' : 'light');
      return;
    }
    if (ev.data && ev.data.type === 'requestSmc2Buffer' && lastBuffer && viewer.contentWindow) {
      viewer.contentWindow.postMessage(
        { type: 'loadSmc2Buffer', buffer: lastBuffer, filename: lastFilename },
        '*'
      );
    }
  });
  window.addEventListener('beforeunload', clearBlobUrl);

  if (open3dBtn) {
    open3dBtn.addEventListener('click', function() {
      if (!viewer.contentWindow || !lastBuffer) return;
      var launch = viewer.contentDocument && viewer.contentDocument.getElementById('launch-3d-btn');
      if (launch && !launch.disabled) launch.click();
      viewer.contentWindow.postMessage(
        { type: 'loadSmc2Buffer', buffer: lastBuffer, filename: lastFilename },
        '*'
      );
    });
  }

  function downloadBase64Zip(b64, filename) {
    var bin = atob(b64);
    var bytes = new Uint8Array(bin.length);
    for (var i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    var url = URL.createObjectURL(new Blob([bytes], { type: 'application/zip' }));
    var a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  }
  if (exportSelect) {
    exportSelect.addEventListener('change', function() {
      var kind = exportSelect.value;
      exportSelect.value = '';
      if (!kind) return;
      if (kind === 'html' && lastHtml) {
        downloadText(lastHtml, lastBaseName + '.html', 'text/html;charset=utf-8');
      } else if (kind === 'json' && lastJson) {
        downloadText(lastJson, lastBaseName + '.json', 'application/json;charset=utf-8');
      } else if (kind === 'plcopen' && lastPlcopen) {
        downloadText(lastPlcopen, lastBaseName + '_plcopen.xml', 'application/xml;charset=utf-8');
      } else if (kind === 'sarif' && lastSarif) {
        downloadText(lastSarif, lastBaseName + '_lint.sarif', 'application/sarif+json;charset=utf-8');
      } else if (kind === 'tia_zip' && lastTiaZipB64) {
        downloadBase64Zip(lastTiaZipB64, lastBaseName + '_tia_migration.zip');
      } else if (kind === 'bundle' && lastBundleB64) {
        downloadBase64Zip(lastBundleB64, lastBaseName + '_export.zip');
      }
    });
  }
  if (btnDiff && diffBar) {
    btnDiff.addEventListener('click', function() {
      var isOpen = diffBar.classList.toggle('open');
      btnDiff.classList.toggle('active', isOpen);
    });
  }
  if (btnCloseDiff && diffBar) {
    btnCloseDiff.addEventListener('click', function() {
      diffBar.classList.remove('open');
      if (btnDiff) btnDiff.classList.remove('active');
    });
  }
  if (btnRunDiff) {
    btnRunDiff.addEventListener('click', function() {
      runSemanticDiff();
    });
  }

  dropzone.addEventListener('click', function() { fileInput.click(); });
  fileInput.addEventListener('change', function() {
    if (fileInput.files && fileInput.files.length) handleFile(fileInput.files[0]);
    fileInput.value = '';
  });
  dropzone.addEventListener('dragover', function(e) {
    e.preventDefault();
    dropzone.classList.add('dragover');
  });
  dropzone.addEventListener('dragleave', function() {
    dropzone.classList.remove('dragover');
  });
  dropzone.addEventListener('drop', function(e) {
    e.preventDefault();
    dropzone.classList.remove('dragover');
    if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files.length) {
      handleFile(e.dataTransfer.files[0]);
    }
  });

  applyTheme(selectedTheme);
  applyLang('en');
  applyLayout(selectedLayout);
})();
</script>
</body>
</html>
"""


def build_pages(out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    demos_dir = out_dir / "demos"
    demos_dir.mkdir(parents=True, exist_ok=True)

    pkg_path = out_dir / "open_smc2_pkg.zip"
    _package_wheel_zip(pkg_path)
    build_hash = hashlib.sha256(pkg_path.read_bytes()).hexdigest()[:8]

    st_html = render_html_dossier(_build_st_demo_project(), lang="en")
    ld_html = render_html_dossier(_build_ld_demo_project(), lang="en")
    mixed_html = render_html_dossier(_build_demo_project(), lang="en")
    hmi_html = render_html_dossier(_build_na5_hmi_recipes_demo_project(), lang="en")
    pickplace_html = render_html_dossier(_build_pick_place_motion_3d_demo_project(), lang="en")

    st_html_es = render_html_dossier(_build_st_demo_project(), lang="es")
    ld_html_es = render_html_dossier(_build_ld_demo_project(), lang="es")
    mixed_html_es = render_html_dossier(_build_demo_project(), lang="es")
    hmi_html_es = render_html_dossier(_build_na5_hmi_recipes_demo_project(), lang="es")
    pickplace_html_es = render_html_dossier(_build_pick_place_motion_3d_demo_project(), lang="es")

    (demos_dir / "st_only.html").write_text(st_html, encoding="utf-8")
    (demos_dir / "ld_only.html").write_text(ld_html, encoding="utf-8")
    (demos_dir / "mixed_3d.html").write_text(mixed_html, encoding="utf-8")
    (demos_dir / "na5_hmi_recipes.html").write_text(hmi_html, encoding="utf-8")
    (demos_dir / "pick_place_3d.html").write_text(pickplace_html, encoding="utf-8")
    (demos_dir / "st_only_es.html").write_text(st_html_es, encoding="utf-8")
    (demos_dir / "ld_only_es.html").write_text(ld_html_es, encoding="utf-8")
    (demos_dir / "mixed_3d_es.html").write_text(mixed_html_es, encoding="utf-8")
    (demos_dir / "na5_hmi_recipes_es.html").write_text(hmi_html_es, encoding="utf-8")
    (demos_dir / "pick_place_3d_es.html").write_text(pickplace_html_es, encoding="utf-8")
    (out_dir / "demo.html").write_text(mixed_html, encoding="utf-8")
    (out_dir / "index.html").write_text(
        _INDEX_HTML.replace("__BUILD_HASH__", build_hash), encoding="utf-8"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build static GitHub Pages bundle for open-smc2.")
    parser.add_argument("--out", default="_site", help="Output directory (default: _site)")
    args = parser.parse_args(argv)
    build_pages(Path(args.out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
