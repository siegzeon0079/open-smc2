"""Offline export bundle builder (`export.zip` and directory export) for open-smc2."""

from __future__ import annotations

import io
import json
import re
import zipfile
from pathlib import Path

from .csv_export import export_hardware_csv, export_variables_csv, export_xref_csv
from .hmi_svg import render_hmi_screen_svg
from .html_dossier import render_html_dossier
from .ladder_ast import parse_pou_ladder
from .ladder_svg import render_rung_svg
from .linter import lint_project, render_lint_markdown, render_lint_sarif
from .plcopen import export_plcopen_xml
from .project import Smc2Project
from .st_export import render_pou_st

__all__ = [
    "build_export_bundle_bytes",
    "export_project_dir",
]


def _slug(name: str, fallback: str = "item") -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9._-]+", "_", (name or "").strip()).strip("_")
    return cleaned or fallback


def _collect_bundle_files(project: Smc2Project, lang: str = "en") -> dict[str, bytes]:
    """Build the mapping of relative bundle path -> UTF-8 encoded bytes."""
    norm_lang = "es" if str(lang).lower().startswith("es") else "en"
    findings = lint_project(project)

    files: dict[str, bytes] = {
        "dossier.html": render_html_dossier(project, lang=norm_lang).encode("utf-8"),
        "project.json": json.dumps(project.to_dict(), indent=2).encode("utf-8"),
        "plcopen.xml": export_plcopen_xml(project).encode("utf-8"),
        "lint.sarif": render_lint_sarif(project, findings).encode("utf-8"),
        "lint.md": render_lint_markdown(project, findings, lang=norm_lang).encode("utf-8"),
        "csv/variables.csv": export_variables_csv(project).encode("utf-8"),
        "csv/xref.csv": export_xref_csv(project).encode("utf-8"),
        "csv/hardware.csv": export_hardware_csv(project).encode("utf-8"),
    }

    all_pous = list(project.programs) + list(project.function_blocks) + list(project.functions)
    for pou in all_pous:
        pou_slug = _slug(pou.name, "pou")
        st_code = render_pou_st(pou)
        if st_code:
            files[f"st/{pou_slug}.st"] = st_code.encode("utf-8")

        if pou.language == "LAD" and (pou.sections or pou.raw_ladder_payload):
            for _sec_name, rungs in parse_pou_ladder(pou):
                for rung in rungs:
                    lad_svg = render_rung_svg(rung, mode="lad")
                    fbd_svg = render_rung_svg(rung, mode="fbd")
                    files[f"svg/lad/{pou_slug}_rung_{rung.number}.svg"] = lad_svg.encode("utf-8")
                    files[f"svg/fbd/{pou_slug}_rung_{rung.number}.svg"] = fbd_svg.encode("utf-8")

    for idx, screen in enumerate(project.hmi.screens):
        fallback = f"screen_{idx}"
        scr_slug = _slug(screen.name, fallback)
        files[f"svg/hmi/{scr_slug}.svg"] = render_hmi_screen_svg(screen).encode("utf-8")

    return files


def build_export_bundle_bytes(project: Smc2Project, lang: str = "en") -> bytes:
    """Return an in-memory ``export.zip`` archive containing all offline project artifacts."""
    buf = io.BytesIO()
    bundle_files = _collect_bundle_files(project, lang=lang)
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel_path in sorted(bundle_files):
            zf.writestr(rel_path, bundle_files[rel_path])
    return buf.getvalue()


def export_project_dir(project: Smc2Project, out_dir: str | Path, lang: str = "en") -> Path:
    """Write the complete offline export bundle into ``out_dir`` and return its Path."""
    dest = Path(out_dir)
    bundle_files = _collect_bundle_files(project, lang=lang)
    for rel_path, content in sorted(bundle_files.items()):
        target = dest / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    return dest
