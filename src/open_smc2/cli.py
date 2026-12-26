"""Command-line interface for open-smc2."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path

from . import __version__
from .bundle import export_project_dir
from .csv_export import export_hardware_csv, export_variables_csv, export_xref_csv
from .diff import diff_projects, render_diff_html, render_diff_markdown
from .html_dossier import render_html_dossier
from .linter import (
    lint_project,
    render_lint_json,
    render_lint_markdown,
    render_lint_sarif,
)
from .plcopen import export_plcopen_xml
from .project import Smc2Project, load_smc2
from .tia_migration import build_tia_migration_zip_bytes
from .web_ui import run_web_ui


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="open-smc2",
        description="Clean-room offline inspector for Omron Sysmac Studio (.smc2) projects.",
    )
    parser.add_argument(
        "-V",
        "--version",
        action="store_true",
        help="Print version and exit.",
    )
    subparsers = parser.add_subparsers(dest="command")

    inspect_parser = subparsers.add_parser(
        "inspect",
        help="Inspect a .smc2 archive and optionally export HTML/JSON/PLCopen/CSV.",
    )
    inspect_parser.add_argument("file", help="Path to the .smc2 archive.")
    inspect_parser.add_argument("--html", dest="html_out", help="Write ISA-101 HTML dossier to path.")
    inspect_parser.add_argument("--json", dest="json_out", help="Write JSON summary to path.")
    inspect_parser.add_argument("--plcopen", dest="plcopen_out", help="Write PLCopen TC6 XML 2.01 to path.")
    inspect_parser.add_argument("--csv-dir", dest="csv_dir", help="Write variables.csv, xref.csv, hardware.csv into dir.")
    inspect_parser.add_argument("--embed-3d", dest="embed_3d", help="Embed local single-file 3D viewer HTML for offline use.")
    inspect_parser.add_argument(
        "--lang",
        choices=("en", "es"),
        default="en",
        help="UI language code (default: en).",
    )

    diff_parser = subparsers.add_parser(
        "diff",
        help="Compute a semantic diff between two .smc2 archives.",
    )
    diff_parser.add_argument("before", help="Path to the baseline .smc2 archive.")
    diff_parser.add_argument("after", help="Path to the updated .smc2 archive.")
    diff_parser.add_argument("--md", dest="md_out", help="Write Markdown diff report to path.")
    diff_parser.add_argument("--html", dest="html_out", help="Write HTML diff report to path.")
    diff_parser.add_argument("--json", dest="json_out", help="Write JSON diff report to path.")
    diff_parser.add_argument(
        "--lang",
        choices=("en", "es"),
        default="en",
        help="UI language code (default: en).",
    )

    lint_parser = subparsers.add_parser(
        "lint",
        help="Run static PLC lint rules (OS001-OS006) on a .smc2 archive.",
    )
    lint_parser.add_argument("file", help="Path to the .smc2 archive.")
    lint_parser.add_argument(
        "--format",
        dest="fmt",
        choices=("md", "json", "sarif"),
        default="md",
        help="Output report format (default: md).",
    )
    lint_parser.add_argument("-o", "--output", dest="output", help="Write lint report to path.")
    lint_parser.add_argument(
        "--fail-on-error",
        action="store_true",
        help="Exit with code 1 if any error finding is reported.",
    )

    export_parser = subparsers.add_parser(
        "export",
        help="Export a complete offline bundle directory for a .smc2 archive.",
    )
    export_parser.add_argument("file", help="Path to the .smc2 archive.")
    export_parser.add_argument("-o", "--output", dest="output", required=True, help="Output directory.")
    export_parser.add_argument(
        "--lang",
        choices=("en", "es"),
        default="en",
        help="UI language code (default: en).",
    )

    batch_parser = subparsers.add_parser(
        "batch",
        help="Recursively export all *.smc2 archives in a folder.",
    )
    batch_parser.add_argument("folder", help="Root folder containing *.smc2 files.")
    batch_parser.add_argument("-o", "--output", dest="output", required=True, help="Output root directory.")
    batch_parser.add_argument(
        "--lang",
        choices=("en", "es"),
        default="en",
        help="UI language code (default: en).",
    )

    ui_parser = subparsers.add_parser(
        "ui",
        help="Start the air-gapped 127.0.0.1 localhost browser inspector.",
    )
    ui_parser.add_argument("--port", type=int, default=8765, help="Localhost port (default: 8765).")
    ui_parser.add_argument("--no-browser", action="store_true", help="Do not auto-open the web browser.")

    tia_parser = subparsers.add_parser(
        "migrate-tia",
        help="Generate a Siemens TIA Portal migration ZIP bundle from a .smc2 archive.",
    )
    tia_parser.add_argument("file", help="Path to the .smc2 archive.")
    tia_parser.add_argument("-o", "--output", dest="output", required=True, help="Output ZIP file path.")
    return parser


def _print_summary(project: Smc2Project) -> None:
    all_pous = list(project.programs) + list(project.function_blocks) + list(project.functions)
    total_rungs = sum(p.rung_count for p in all_pous)
    pou_vars = sum(len(p.variables) for p in all_pous)
    ctrl_label = project.controller_model or "Unknown"
    if project.firmware_version:
        ctrl_label = f"{ctrl_label} Ver. {project.firmware_version}"
    print(f"Solution:   {project.solution_name or 'Unknown'}")
    print(f"Controller: {ctrl_label}")
    print(
        f"POUs:       {len(project.programs)} programs, "
        f"{len(project.function_blocks)} FBs, "
        f"{len(project.functions)} functions"
    )
    print(f"Rungs:      {total_rungs}")
    print(f"Variables:  {len(project.global_variables)} global, {pou_vars} POU")
    print(f"Motion:     {len(project.axes)} axes, {len(project.servos)} servos")
    print(f"HMI:        {'yes' if project.hmi.present else 'no'}")
    print(f"3D Scene:   {'yes' if project.scene_3d.present else 'no'}")
    print(f"Warnings:   {len(project.warnings)}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.version:
        print(f"open-smc2 {__version__}")
        return 0
    if args.command == "inspect":
        smc2_path = Path(args.file)
        raw_bytes = smc2_path.read_bytes()
        project = load_smc2(raw_bytes)
        _print_summary(project)
        if args.html_out:
            html_path = Path(args.html_out)
            html_path.parent.mkdir(parents=True, exist_ok=True)
            embed_html = Path(args.embed_3d).read_text(encoding="utf-8") if args.embed_3d else None
            embed_bytes = raw_bytes if args.embed_3d else None
            html_path.write_text(
                render_html_dossier(
                    project,
                    lang=args.lang,
                    embed_3d_html=embed_html,
                    smc2_bytes=embed_bytes,
                ),
                encoding="utf-8",
            )
        if args.json_out:
            json_path = Path(args.json_out)
            json_path.parent.mkdir(parents=True, exist_ok=True)
            json_path.write_text(json.dumps(project.to_dict(), indent=2), encoding="utf-8")
        if args.plcopen_out:
            plc_path = Path(args.plcopen_out)
            plc_path.parent.mkdir(parents=True, exist_ok=True)
            plc_path.write_text(export_plcopen_xml(project), encoding="utf-8")
        if args.csv_dir:
            out_dir = Path(args.csv_dir)
            out_dir.mkdir(parents=True, exist_ok=True)
            (out_dir / "variables.csv").write_text(export_variables_csv(project), encoding="utf-8")
            (out_dir / "xref.csv").write_text(export_xref_csv(project), encoding="utf-8")
            (out_dir / "hardware.csv").write_text(export_hardware_csv(project), encoding="utf-8")
        return 0
    if args.command == "diff":
        before = load_smc2(Path(args.before))
        after = load_smc2(Path(args.after))
        diff = diff_projects(before, after)
        print(
            f"Diff {diff.before_name} -> {diff.after_name}: "
            f"{len(diff.pous)} POUs, {len(diff.global_variables)} globals, "
            f"{len(diff.servos)} servos"
        )
        if args.md_out:
            p = Path(args.md_out)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(render_diff_markdown(diff), encoding="utf-8")
        if args.html_out:
            p = Path(args.html_out)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(render_diff_html(diff, lang=args.lang), encoding="utf-8")
        if args.json_out:
            p = Path(args.json_out)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps(diff.to_dict(), indent=2), encoding="utf-8")
        return 0
    if args.command == "lint":
        smc2_path = Path(args.file)
        project = load_smc2(smc2_path)
        findings = lint_project(project)
        if args.fmt == "json":
            rendered = render_lint_json(project, findings)
        elif args.fmt == "sarif":
            rendered = render_lint_sarif(project, findings, source_uri=smc2_path.name)
        else:
            rendered = render_lint_markdown(project, findings)
        if args.output:
            out_path = Path(args.output)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(rendered, encoding="utf-8")
        else:
            print(rendered, end="" if rendered.endswith("\n") else "\n")
        if args.fail_on_error and any(f.severity == "error" for f in findings):
            return 1
        return 0
    if args.command == "export":
        smc2_path = Path(args.file)
        project = load_smc2(smc2_path)
        out_dir = export_project_dir(project, args.output, lang=args.lang)
        print(f"Exported {project.solution_name or smc2_path.stem} -> {out_dir}")
        return 0
    if args.command == "batch":
        src_root = Path(args.folder)
        out_root = Path(args.output)
        archives = sorted(src_root.rglob("*.smc2"))
        ok = 0
        failed = 0
        for archive in archives:
            rel_parent = archive.relative_to(src_root).parent
            dest = out_root / rel_parent / archive.stem
            try:
                project = load_smc2(archive)
                export_project_dir(project, dest, lang=args.lang)
                ok += 1
                print(f"OK   {archive} -> {dest}")
            except Exception as exc:  # noqa: BLE001
                failed += 1
                print(f"FAIL {archive}: {exc}")
        print(f"Batch complete: {ok} exported, {failed} failed ({len(archives)} total)")
        return 1 if failed else 0
    if args.command == "ui":
        return run_web_ui(port=args.port, open_browser=not args.no_browser)
    if args.command == "migrate-tia":
        smc2_path = Path(args.file)
        project = load_smc2(smc2_path)
        zip_bytes = build_tia_migration_zip_bytes(project)
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(zip_bytes)
        print(f"Wrote TIA migration bundle ({len(zip_bytes)} bytes) -> {out_path}")
        return 0
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
