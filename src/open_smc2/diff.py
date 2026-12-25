"""Semantic diff between two Smc2Project archives."""

from __future__ import annotations

import html
from dataclasses import asdict, dataclass, field
from typing import Any

from .project import Smc2Project

DIFF_I18N = {
    "en": {
        "title": "open-smc2 Diff",
        "no_changes": "No changes.",
        "metadata": "Metadata",
        "pous": "POUs",
        "globals": "Global Variables",
        "datatypes": "User Data Types",
        "axes": "Axes",
        "servos": "EtherCAT Servos",
        "tasks": "Tasks",
        "hmi": "NA-HMI Pages",
        "status": "Status",
        "name": "Name",
        "details": "Details",
    },
    "es": {
        "title": "Diferencias open-smc2",
        "no_changes": "Sin cambios.",
        "metadata": "Metadatos",
        "pous": "POUs",
        "globals": "Variables globales",
        "datatypes": "Tipos de datos de usuario",
        "axes": "Ejes",
        "servos": "Servos EtherCAT",
        "tasks": "Tareas",
        "hmi": "Páginas NA-HMI",
        "status": "Estado",
        "name": "Nombre",
        "details": "Detalles",
    },
}


@dataclass
class ChangeItem:
    name: str
    status: str  # "added", "removed", "modified"
    details: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Smc2DiffResult:
    before_name: str = ""
    after_name: str = ""
    metadata_changes: list[ChangeItem] = field(default_factory=list)
    pous: list[ChangeItem] = field(default_factory=list)
    global_variables: list[ChangeItem] = field(default_factory=list)
    data_types: list[ChangeItem] = field(default_factory=list)
    axes: list[ChangeItem] = field(default_factory=list)
    servos: list[ChangeItem] = field(default_factory=list)
    tasks: list[ChangeItem] = field(default_factory=list)
    hmi_pages: list[ChangeItem] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _diff_simple_map(
    before_map: dict[str, str],
    after_map: dict[str, str],
) -> list[ChangeItem]:
    items: list[ChangeItem] = []
    all_keys = sorted(set(before_map) | set(after_map), key=lambda s: s.lower())
    for key in all_keys:
        if key not in before_map:
            items.append(ChangeItem(name=key, status="added", details=after_map[key]))
        elif key not in after_map:
            items.append(ChangeItem(name=key, status="removed", details=before_map[key]))
        elif before_map[key] != after_map[key]:
            items.append(
                ChangeItem(
                    name=key,
                    status="modified",
                    details=f"{before_map[key]} -> {after_map[key]}",
                )
            )
    return items


def diff_projects(before: Smc2Project, after: Smc2Project) -> Smc2DiffResult:
    """Compute a structured semantic diff between two Smc2Project instances."""
    res = Smc2DiffResult(
        before_name=before.solution_name or "before",
        after_name=after.solution_name or "after",
    )

    if before.controller_model != after.controller_model:
        res.metadata_changes.append(
            ChangeItem(
                name="controller_model",
                status="modified",
                details=f"{before.controller_model} -> {after.controller_model}",
            )
        )
    if before.firmware_version != after.firmware_version:
        res.metadata_changes.append(
            ChangeItem(
                name="firmware_version",
                status="modified",
                details=f"{before.firmware_version} -> {after.firmware_version}",
            )
        )

    b_pous = {
        p.name: (p.kind, p.language, p.rung_count, p.st_source)
        for p in list(before.programs) + list(before.function_blocks) + list(before.functions)
    }
    a_pous = {
        p.name: (p.kind, p.language, p.rung_count, p.st_source)
        for p in list(after.programs) + list(after.function_blocks) + list(after.functions)
    }
    for name in sorted(set(b_pous) | set(a_pous), key=lambda s: s.lower()):
        if name not in b_pous:
            kind, lang, rungs, _ = a_pous[name]
            res.pous.append(ChangeItem(name=name, status="added", details=f"{kind} {lang} ({rungs} rungs)"))
        elif name not in a_pous:
            kind, lang, rungs, _ = b_pous[name]
            res.pous.append(ChangeItem(name=name, status="removed", details=f"{kind} {lang} ({rungs} rungs)"))
        else:
            bk, bl, br, bst = b_pous[name]
            ak, al, ar, ast = a_pous[name]
            changes: list[str] = []
            if bl != al:
                changes.append(f"lang {bl} -> {al}")
            if br != ar:
                changes.append(f"rungs {br} -> {ar}")
            if bst != ast:
                changes.append("ST source changed")
            if bk != ak:
                changes.append(f"kind {bk} -> {ak}")
            if changes:
                res.pous.append(ChangeItem(name=name, status="modified", details="; ".join(changes)))

    b_gvars = {
        v.name: f"{v.data_type}|{v.initial_value}|{v.address}"
        for v in before.global_variables
        if not v.is_controller_var
    }
    a_gvars = {
        v.name: f"{v.data_type}|{v.initial_value}|{v.address}"
        for v in after.global_variables
        if not v.is_controller_var
    }
    res.global_variables = _diff_simple_map(b_gvars, a_gvars)

    b_dts = {
        d.name: f"{d.base_type}|{','.join(m.name for m in d.members)}"
        for d in before.data_types
        if not d.is_controller_defined
    }
    a_dts = {
        d.name: f"{d.base_type}|{','.join(m.name for m in d.members)}"
        for d in after.data_types
        if not d.is_controller_defined
    }
    res.data_types = _diff_simple_map(b_dts, a_dts)

    b_axes = {a.name: ",".join(a.sections) for a in before.axes}
    a_axes = {a.name: ",".join(a.sections) for a in after.axes}
    res.axes = _diff_simple_map(b_axes, a_axes)

    b_servos = {s.device_name: f"{s.model}|{s.firmware}|{s.address}" for s in before.servos}
    a_servos = {s.device_name: f"{s.model}|{s.firmware}|{s.address}" for s in after.servos}
    res.servos = _diff_simple_map(b_servos, a_servos)

    b_tasks = {t.name: ",".join(t.programs) for t in before.tasks}
    a_tasks = {t.name: ",".join(t.programs) for t in after.tasks}
    res.tasks = _diff_simple_map(b_tasks, a_tasks)

    b_pages = {p: "graphical" for p in before.hmi.graphical_pages}
    b_pages.update({p: "vb" for p in before.hmi.vb_pages})
    a_pages = {p: "graphical" for p in after.hmi.graphical_pages}
    a_pages.update({p: "vb" for p in after.hmi.vb_pages})
    res.hmi_pages = _diff_simple_map(b_pages, a_pages)

    return res


def _md_section(title: str, items: list[ChangeItem]) -> list[str]:
    lines = [f"## {title} ({len(items)})"]
    if not items:
        lines.append("- _No changes._")
    else:
        for item in items:
            suffix = f" — `{item.details}`" if item.details else ""
            lines.append(f"- **{item.status.upper()}** `{item.name}`{suffix}")
    lines.append("")
    return lines


def render_diff_markdown(diff: Smc2DiffResult) -> str:
    """Render a Smc2DiffResult as a readable Markdown report."""
    lines: list[str] = [
        f"# open-smc2 Diff: `{diff.before_name}` -> `{diff.after_name}`",
        "",
    ]
    lines.extend(_md_section("Metadata", diff.metadata_changes))
    lines.extend(_md_section("POUs", diff.pous))
    lines.extend(_md_section("Global Variables", diff.global_variables))
    lines.extend(_md_section("User Data Types", diff.data_types))
    lines.extend(_md_section("Axes", diff.axes))
    lines.extend(_md_section("EtherCAT Servos", diff.servos))
    lines.extend(_md_section("Tasks", diff.tasks))
    lines.extend(_md_section("NA-HMI Pages", diff.hmi_pages))
    return "\n".join(lines)


def _html_section(title: str, items: list[ChangeItem], t: dict[str, str]) -> str:
    esc = html.escape
    if not items:
        return f'<section class="card"><h2>{esc(title)} (0)</h2><p class="muted">{esc(t["no_changes"])}</p></section>'
    rows = "".join(
        f'<tr><td><span class="badge badge-{esc(it.status)}">{esc(it.status.upper())}</span></td>'
        f'<td class="mono">{esc(it.name)}</td>'
        f'<td class="mono">{esc(it.details)}</td></tr>'
        for it in items
    )
    return (
        f'<section class="card"><h2>{esc(title)} ({len(items)})</h2>'
        f'<table><thead><tr><th>{esc(t["status"])}</th><th>{esc(t["name"])}</th><th>{esc(t["details"])}</th></tr></thead>'
        f"<tbody>{rows}</tbody></table></section>"
    )


def render_diff_html(diff: Smc2DiffResult, lang: str = "en") -> str:
    """Render a self-contained offline ISA-101 HTML report for Smc2DiffResult."""
    esc = html.escape
    safe_lang = lang if lang in DIFF_I18N else "en"
    t = DIFF_I18N[safe_lang]
    sections = "".join(
        [
            _html_section(t["metadata"], diff.metadata_changes, t),
            _html_section(t["pous"], diff.pous, t),
            _html_section(t["globals"], diff.global_variables, t),
            _html_section(t["datatypes"], diff.data_types, t),
            _html_section(t["axes"], diff.axes, t),
            _html_section(t["servos"], diff.servos, t),
            _html_section(t["tasks"], diff.tasks, t),
            _html_section(t["hmi"], diff.hmi_pages, t),
        ]
    )
    return f"""<!DOCTYPE html>
<html lang="{esc(safe_lang)}">
<head>
<meta charset="utf-8">
<title>open-smc2 Diff — {esc(diff.before_name)} vs {esc(diff.after_name)}</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; background: #f3f4f6; color: #1f242c; margin: 0; padding: 20px; }}
  h1 {{ font-size: 20px; margin: 0 0 16px; }}
  .card {{ background: #fff; border: 1px solid #d0d5dd; border-radius: 6px; padding: 14px 16px; margin-bottom: 14px; }}
  h2 {{ font-size: 15px; margin: 0 0 10px; border-bottom: 1px solid #e5e7eb; padding-bottom: 4px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
  th, td {{ text-align: left; padding: 6px 8px; border-bottom: 1px solid #e5e7eb; }}
  .mono {{ font-family: ui-monospace, monospace; font-size: 12px; }}
  .muted {{ color: #6b7280; font-style: italic; }}
  .badge {{ padding: 2px 6px; border-radius: 4px; font-size: 11px; font-weight: 600; }}
  .badge-added {{ background: #dcfce7; color: #166534; }}
  .badge-removed {{ background: #fee2e2; color: #991b1b; }}
  .badge-modified {{ background: #fef3c7; color: #92400e; }}
</style>
</head>
<body>
<h1>{esc(t["title"])}: <span class="mono">{esc(diff.before_name)}</span> &rarr; <span class="mono">{esc(diff.after_name)}</span></h1>
{sections}
</body>
</html>
"""
