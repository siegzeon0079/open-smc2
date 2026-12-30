"""CSV exporters for variables, Cross-Reference (XRef), and hardware inventory."""

from __future__ import annotations

import csv
import io
import re

from .project import Smc2Project
from .xref import build_xref

_NUMERIC_RE = re.compile(r"^-[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?$")
_CSV_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def sanitize_csv_cell(value: object) -> object:
    """Neutralize spreadsheet formula injection while preserving pure negative numbers."""
    if not isinstance(value, str):
        return value
    if value.startswith(_CSV_FORMULA_PREFIXES):
        if value.startswith("-") and _NUMERIC_RE.match(value):
            return value
        return "'" + value
    return value


def _write_safe_row(writer: csv.writer, row: list[object]) -> None:
    writer.writerow([sanitize_csv_cell(cell) for cell in row])


def export_variables_csv(project: Smc2Project, include_controller_vars: bool = False) -> str:
    """Export global and POU variables to CSV."""
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(
        [
            "Scope",
            "Group",
            "Name",
            "DataType",
            "Address",
            "InitialValue",
            "Retained",
            "Constant",
            "Comment",
            "SourceFormat",
        ]
    )

    for var in project.global_variables:
        if not include_controller_vars and var.is_controller_var:
            continue
        _write_safe_row(
            writer,
            [
                "GLOBAL",
                var.group,
                var.name,
                var.data_type,
                var.address,
                var.initial_value,
                str(var.retained),
                str(var.constant),
                var.comment,
                var.source_format,
            ],
        )

    for pou in list(project.programs) + list(project.function_blocks) + list(project.functions):
        for var in pou.variables:
            if not include_controller_vars and var.is_controller_var:
                continue
            _write_safe_row(
                writer,
                [
                    pou.name,
                    var.group,
                    var.name,
                    var.data_type,
                    var.address,
                    var.initial_value,
                    str(var.retained),
                    str(var.constant),
                    var.comment,
                    var.source_format,
                ],
            )

    return buf.getvalue()


def export_xref_csv(project: Smc2Project) -> str:
    """Export the Cross-Reference (XRef) matrix to CSV."""
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(["Symbol", "DataType", "Scope", "Reads", "Writes", "Calls", "Locations"])

    for entry in build_xref(project):
        locs = "; ".join(
            f"{u.pou_name}.{u.section_name}:{u.rung_or_line}({u.access})" for u in entry.uses
        )
        _write_safe_row(
            writer,
            [
                entry.symbol,
                entry.data_type,
                entry.scope,
                entry.reads,
                entry.writes,
                entry.calls,
                locs,
            ],
        )

    return buf.getvalue()


def export_hardware_csv(project: Smc2Project) -> str:
    """Export devices, EtherCAT servos, axes, and tasks to CSV."""
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(["Category", "Name", "TypeOrModel", "AddressOrSubtype", "FirmwareOrPeriod", "Details"])

    for dev in project.devices:
        _write_safe_row(writer, ["Device", dev.name, dev.device_type, dev.subtype, "", dev.entity_id])
    for servo in project.servos:
        details = f"family={servo.family}; vendor={servo.vendor_id}; product={servo.product_code}; rev={servo.revision}"
        _write_safe_row(
            writer,
            ["Servo", servo.device_name, servo.model or servo.type_name, servo.address, servo.firmware, details],
        )
    for axis in project.axes:
        _write_safe_row(writer, ["Axis", axis.name, "NexAxis", "", "", "; ".join(axis.sections)])
    for task in project.tasks:
        _write_safe_row(writer, ["Task", task.name, "Task", "", task.details.get("Period", ""), "; ".join(task.programs)])

    return buf.getvalue()
