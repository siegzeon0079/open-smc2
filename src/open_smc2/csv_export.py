"""CSV exporters for variables, Cross-Reference (XRef), and hardware inventory."""

from __future__ import annotations

import csv
import io

from .project import Smc2Project
from .xref import build_xref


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
        writer.writerow(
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
            ]
        )

    for pou in list(project.programs) + list(project.function_blocks) + list(project.functions):
        for var in pou.variables:
            if not include_controller_vars and var.is_controller_var:
                continue
            writer.writerow(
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
                ]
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
        writer.writerow(
            [
                entry.symbol,
                entry.data_type,
                entry.scope,
                entry.reads,
                entry.writes,
                entry.calls,
                locs,
            ]
        )

    return buf.getvalue()


def export_hardware_csv(project: Smc2Project) -> str:
    """Export devices, EtherCAT servos, axes, and tasks to CSV."""
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(["Category", "Name", "TypeOrModel", "AddressOrSubtype", "FirmwareOrPeriod", "Details"])

    for dev in project.devices:
        writer.writerow(["Device", dev.name, dev.device_type, dev.subtype, "", dev.entity_id])
    for servo in project.servos:
        details = f"family={servo.family}; vendor={servo.vendor_id}; product={servo.product_code}; rev={servo.revision}"
        writer.writerow(["Servo", servo.device_name, servo.model or servo.type_name, servo.address, servo.firmware, details])
    for axis in project.axes:
        writer.writerow(["Axis", axis.name, "NexAxis", "", "", "; ".join(axis.sections)])
    for task in project.tasks:
        writer.writerow(["Task", task.name, "Task", "", task.details.get("Period", ""), "; ".join(task.programs)])

    return buf.getvalue()
