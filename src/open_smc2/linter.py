"""Static PLC linter (OS001-OS006) with Markdown, JSON, and SARIF 2.1.0 export."""

from __future__ import annotations

import hashlib
import json
import re
from collections import defaultdict
from dataclasses import asdict, dataclass
from typing import Any

from .ladder_ast import parse_pou_ladder
from .project import PouInfo, Smc2Project
from .xref import build_xref

_HELP_URI = "https://github.com/siegzeon0079/open-smc2#static-plc-linter"
_SARIF_SCHEMA = "https://json.schemastore.org/sarif-2.1.0.json"

STANDARD_BLOCK_PREFIXES: tuple[str, ...] = (
    "TON",
    "TOF",
    "TP",
    "CTU",
    "CTD",
    "CTUD",
    "R_TRIG",
    "F_TRIG",
    "RS",
    "SR",
    "MC_",
    "MOVE",
    "ADD",
    "SUB",
    "MUL",
    "DIV",
)

LINT_RULES: dict[str, dict[str, str]] = {
    "OS001": {
        "id": "OS001",
        "name": "DuplicateOutputCoil",
        "shortDescription": "Duplicate normal output coil writes to the same variable.",
        "fullDescription": (
            "The same variable is driven by more than one normal ( ) output coil across "
            "ladder rungs; only the last scan write takes effect (classic double-coil bug)."
        ),
        "defaultLevel": "warning",
        "severity": "warning",
        "helpUri": _HELP_URI,
    },
    "OS002": {
        "id": "OS002",
        "name": "UnusedGlobalVariable",
        "shortDescription": "Global variable is never referenced in any POU.",
        "fullDescription": (
            "A user-declared global variable does not appear in any ladder rung or "
            "Structured Text body in the project cross-reference."
        ),
        "defaultLevel": "note",
        "severity": "info",
        "helpUri": _HELP_URI,
    },
    "OS003": {
        "id": "OS003",
        "name": "UnusedLocalVariable",
        "shortDescription": "POU local variable is never referenced in its own body.",
        "fullDescription": (
            "A local variable declared inside a POU is never referenced in that POU's "
            "own ladder rungs or Structured Text source."
        ),
        "defaultLevel": "note",
        "severity": "info",
        "helpUri": _HELP_URI,
    },
    "OS004": {
        "id": "OS004",
        "name": "EmptyRungOrPou",
        "shortDescription": "Empty ladder rung or empty POU body.",
        "fullDescription": (
            "A POU has zero ladder rungs and an empty Structured Text body, or a ladder "
            "rung contains no contacts, function/FB boxes, inline ST, or coils."
        ),
        "defaultLevel": "warning",
        "severity": "warning",
        "helpUri": _HELP_URI,
    },
    "OS005": {
        "id": "OS005",
        "name": "UnresolvedBlockCall",
        "shortDescription": "Ladder box calls an unknown POU or function block.",
        "fullDescription": (
            "A ladder function or function block call references a target name that is "
            "neither a known project POU nor a standard IEC 61131-3 / Sysmac block prefix."
        ),
        "defaultLevel": "warning",
        "severity": "warning",
        "helpUri": _HELP_URI,
    },
    "OS006": {
        "id": "OS006",
        "name": "UnassignedProgramPou",
        "shortDescription": "Program POU is not assigned to any task.",
        "fullDescription": (
            "When the project defines one or more tasks, every Program POU should be "
            "scheduled in a task so it executes during the controller cycle."
        ),
        "defaultLevel": "warning",
        "severity": "warning",
        "helpUri": _HELP_URI,
    },
}

_SEVERITY_TO_SARIF: dict[str, str] = {
    "error": "error",
    "warning": "warning",
    "info": "note",
}

_ACTIVE_LADDER_KINDS = frozenset({"contact", "coil", "fn", "fb", "ist"})


@dataclass
class LintFinding:
    rule_id: str
    severity: str  # "error" | "warning" | "info"
    pou: str
    location: str
    message: str
    message_es: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _all_pous(project: Smc2Project) -> list[PouInfo]:
    return list(project.programs) + list(project.function_blocks) + list(project.functions)


def _is_known_or_standard_block(name: str, known_pou_names: set[str]) -> bool:
    cleaned = name.strip()
    if not cleaned:
        return True
    if cleaned.lower() in known_pou_names:
        return True
    upper = cleaned.upper()
    return upper.startswith(STANDARD_BLOCK_PREFIXES)


def _sanitize_uri(uri: str) -> str:
    """Ensure SARIF artifactLocation.uri is relative and never leaks absolute local paths."""
    cleaned = uri.strip().replace("\\", "/")
    if not cleaned:
        return "project.smc2"
    is_abs = bool(re.match(r"^[A-Za-z]:/", cleaned)) or cleaned.startswith(("/", "//"))
    if is_abs:
        return cleaned.rsplit("/", 1)[-1] or "project.smc2"
    return cleaned.lstrip("./") or "project.smc2"


def lint_project(project: Smc2Project) -> list[LintFinding]:
    """Run static lint rules OS001-OS006 on a loaded Smc2Project."""
    findings: list[LintFinding] = []
    pous = _all_pous(project)
    known_pou_names = {p.name.strip().lower() for p in pous if p.name.strip()}

    # Build XRef once for OS002 (unused globals) and OS003 (unused locals)
    xref_entries = build_xref(project)
    used_symbols: set[str] = set()
    pou_used_symbols: dict[str, set[str]] = defaultdict(set)
    for entry in xref_entries:
        sym_low = entry.symbol.strip().lower()
        if not sym_low:
            continue
        if entry.reads + entry.writes + entry.calls > 0:
            used_symbols.add(sym_low)
        for use in entry.uses:
            pou_used_symbols[use.pou_name.strip().lower()].add(sym_low)

    # Track normal ( ) output coils for OS001
    coil_sites: dict[str, list[tuple[str, str, str]]] = defaultdict(list)

    for pou in pous:
        parsed_sections: list[tuple[str, list[Any]]] = []
        has_ladder_payload = bool(pou.sections or pou.raw_ladder_payload)
        if has_ladder_payload:
            parsed_sections = parse_pou_ladder(pou)

        total_parsed_rungs = sum(len(rungs) for _, rungs in parsed_sections)
        has_st_body = bool((pou.st_source or "").strip())

        # OS004: Empty POU
        if not has_st_body and pou.rung_count == 0 and total_parsed_rungs == 0:
            findings.append(
                LintFinding(
                    rule_id="OS004",
                    severity="warning",
                    pou=pou.name,
                    location=pou.kind,
                    message=f"Empty POU '{pou.name}': no ladder rungs and empty ST body.",
                    message_es=f"POU vacía '{pou.name}': sin renglones ladder y cuerpo ST vacío.",
                )
            )

        # Scan parsed ladder rungs for OS001, OS004 (empty rung), OS005 (unresolved call)
        for sec_name, rungs in parsed_sections:
            for rung in rungs:
                loc = f"{sec_name}:R{rung.number}" if sec_name and sec_name != pou.name else f"R{rung.number}"
                active_nodes = [n for n in rung.nodes if n.kind in _ACTIVE_LADDER_KINDS]
                if not active_nodes:
                    findings.append(
                        LintFinding(
                            rule_id="OS004",
                            severity="warning",
                            pou=pou.name,
                            location=loc,
                            message=f"Empty ladder rung {loc} in '{pou.name}' (no contacts, boxes, or coils).",
                            message_es=f"Renglón ladder vacío {loc} en '{pou.name}' (sin contactos, bloques ni bobinas).",
                        )
                    )
                    continue

                for node in rung.nodes:
                    if node.kind == "coil" and node.var and not node.set_coil and not node.reset_coil:
                        coil_sites[node.var.strip().lower()].append((node.var.strip(), pou.name, loc))
                    elif (
                        node.kind in ("fn", "fb")
                        and node.name
                        and not _is_known_or_standard_block(node.name, known_pou_names)
                    ):
                        findings.append(
                            LintFinding(
                                rule_id="OS005",
                                severity="warning",
                                pou=pou.name,
                                location=loc,
                                message=(
                                    f"Unresolved block call '{node.name}' at {loc} in '{pou.name}'."
                                ),
                                message_es=(
                                    f"Llamada a bloque no resuelta '{node.name}' en {loc} de '{pou.name}'."
                                ),
                            )
                        )

        # OS003: Unused local variable
        local_used = pou_used_symbols.get(pou.name.strip().lower(), set())
        for var in pou.variables:
            if not var.name or var.is_controller_var:
                continue
            if var.name.strip().lower() not in local_used:
                loc = var.group or "VAR"
                findings.append(
                    LintFinding(
                        rule_id="OS003",
                        severity="info",
                        pou=pou.name,
                        location=loc,
                        message=(
                            f"Unused local variable '{var.name}' ({var.data_type or 'UNKNOWN'}) "
                            f"in POU '{pou.name}'."
                        ),
                        message_es=(
                            f"Variable local sin usar '{var.name}' ({var.data_type or 'UNKNOWN'}) "
                            f"en la POU '{pou.name}'."
                        ),
                    )
                )

    # OS001: Emit findings for duplicate normal output coils
    for key in sorted(coil_sites):
        sites = coil_sites[key]
        if len(sites) > 1:
            total = len(sites)
            for display_var, pou_name, loc in sites:
                findings.append(
                    LintFinding(
                        rule_id="OS001",
                        severity="warning",
                        pou=pou_name,
                        location=loc,
                        message=(
                            f"Duplicate output coil '( )' for '{display_var}' at {loc} "
                            f"({total} total coil sites)."
                        ),
                        message_es=(
                            f"Bobina de salida duplicada '( )' para '{display_var}' en {loc} "
                            f"({total} bobinas en total)."
                        ),
                    )
                )

    # OS002: Unused global variable
    for var in project.global_variables:
        if not var.name or var.is_controller_var:
            continue
        if var.name.strip().lower() not in used_symbols:
            loc = var.group or "VAR_GLOBAL"
            findings.append(
                LintFinding(
                    rule_id="OS002",
                    severity="info",
                    pou="GLOBAL",
                    location=loc,
                    message=(
                        f"Unused global variable '{var.name}' ({var.data_type or 'UNKNOWN'}) "
                        f"is never referenced in any POU."
                    ),
                    message_es=(
                        f"Variable global sin usar '{var.name}' ({var.data_type or 'UNKNOWN'}) "
                        f"no se referencia en ninguna POU."
                    ),
                )
            )

    # OS006: Unassigned / unscheduled Program POU (when project.tasks is non-empty)
    if project.tasks:
        scheduled = {
            prog_name.strip().lower()
            for task in project.tasks
            for prog_name in task.programs
            if prog_name.strip()
        }
        for pou in project.programs:
            if pou.name.strip().lower() not in scheduled:
                findings.append(
                    LintFinding(
                        rule_id="OS006",
                        severity="warning",
                        pou=pou.name,
                        location="Tasks",
                        message=(
                            f"Program POU '{pou.name}' is not assigned to any task."
                        ),
                        message_es=(
                            f"La POU de programa '{pou.name}' no está asignada a ninguna tarea."
                        ),
                    )
                )

    return findings


def summarize_lint(findings: list[LintFinding]) -> dict[str, Any]:
    """Return compact severity and per-rule counts for lint findings."""
    errors = sum(1 for f in findings if f.severity == "error")
    warnings = sum(1 for f in findings if f.severity == "warning")
    info = sum(1 for f in findings if f.severity == "info")
    by_rule: dict[str, int] = {}
    for f in findings:
        by_rule[f.rule_id] = by_rule.get(f.rule_id, 0) + 1
    return {
        "total": len(findings),
        "errors": errors,
        "warnings": warnings,
        "info": info,
        "by_rule": dict(sorted(by_rule.items())),
    }


def render_lint_markdown(
    project: Smc2Project,
    findings: list[LintFinding] | None = None,
    lang: str = "en",
) -> str:
    """Render lint findings as a clean Markdown report."""
    if findings is None:
        findings = lint_project(project)
    summary = summarize_lint(findings)
    project_name = project.solution_name or "project"
    is_es = str(lang).lower().startswith("es")
    if is_es:
        lines = [
            f"# Informe de diagnóstico: {project_name}",
            "",
            f"- **Hallazgos totales:** {summary['total']}",
            f"- **Errores / Advertencias / Info:** {summary['errors']} / {summary['warnings']} / {summary['info']}",
            "",
        ]
        if not findings:
            lines.append("No se detectaron problemas de diagnóstico.")
            return "\n".join(lines) + "\n"
        lines.append("| Regla | Severidad | POU | Ubicación | Mensaje |")
        lines.append("| --- | --- | --- | --- | --- |")
        for f in findings:
            lines.append(
                f"| `{f.rule_id}` | {f.severity.upper()} | {f.pou} | {f.location} | {f.message_es} |"
            )
        return "\n".join(lines) + "\n"

    lines = [
        f"# Lint Report: {project_name}",
        "",
        f"- **Total findings:** {summary['total']}",
        f"- **Errors / Warnings / Info:** {summary['errors']} / {summary['warnings']} / {summary['info']}",
        "",
    ]
    if not findings:
        lines.append("No lint issues detected.")
        return "\n".join(lines) + "\n"

    lines.append("| Rule | Severity | POU | Location | Message |")
    lines.append("| --- | --- | --- | --- | --- |")
    for f in findings:
        lines.append(
            f"| `{f.rule_id}` | {f.severity.upper()} | {f.pou} | {f.location} | {f.message} |"
        )
    return "\n".join(lines) + "\n"


def render_lint_json(
    project: Smc2Project,
    findings: list[LintFinding] | None = None,
) -> str:
    """Render lint findings and summary as formatted JSON."""
    from . import __version__

    if findings is None:
        findings = lint_project(project)
    payload = {
        "project": project.solution_name or "project",
        "version": __version__,
        "summary": summarize_lint(findings),
        "findings": [f.to_dict() for f in findings],
    }
    return json.dumps(payload, indent=2)


def render_lint_sarif(
    project: Smc2Project,
    findings: list[LintFinding] | None = None,
    *,
    source_uri: str | None = None,
    tool_version: str | None = None,
) -> str:
    """Produce a valid SARIF 2.1.0 JSON string from lint findings."""
    from . import __version__

    if findings is None:
        findings = lint_project(project)
    default_name = f"{project.solution_name}.smc2" if project.solution_name else "project.smc2"
    safe_uri = _sanitize_uri(source_uri or default_name)

    rules_list = [
        {
            "id": rule["id"],
            "name": rule["name"],
            "shortDescription": {"text": rule["shortDescription"]},
            "fullDescription": {"text": rule["fullDescription"]},
            "defaultConfiguration": {"level": rule["defaultLevel"]},
            "helpUri": rule["helpUri"],
        }
        for rule in LINT_RULES.values()
    ]

    results: list[dict[str, Any]] = []
    for f in findings:
        fp_src = f"{f.rule_id}|{f.pou}|{f.location}|{f.message}"
        fp_hash = hashlib.sha256(fp_src.encode("utf-8")).hexdigest()[:32]
        line_no = 1
        match = re.search(r"R(\d+)", f.location)
        if match:
            line_no = max(1, int(match.group(1)) + 1)
        results.append(
            {
                "ruleId": f.rule_id,
                "level": _SEVERITY_TO_SARIF.get(f.severity, "note"),
                "message": {"text": f.message},
                "locations": [
                    {
                        "physicalLocation": {
                            "artifactLocation": {"uri": safe_uri},
                            "region": {"startLine": line_no},
                        }
                    }
                ],
                "partialFingerprints": {
                    "primaryLocationLineHash": fp_hash,
                },
            }
        )

    sarif = {
        "$schema": _SARIF_SCHEMA,
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "open-smc2",
                        "version": tool_version or __version__,
                        "informationUri": "https://github.com/siegzeon0079/open-smc2",
                        "rules": rules_list,
                    }
                },
                "results": results,
            }
        ],
    }
    return json.dumps(sarif, indent=2)
