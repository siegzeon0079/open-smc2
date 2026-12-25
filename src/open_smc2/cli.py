"""Command-line interface for open-smc2."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Sequence

from . import __version__
from .html_dossier import render_html_dossier
from .project import Smc2Project, load_smc2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="open-smc2",
        description="Clean-room offline inspector for Omron Sysmac Studio (.smc2) projects.",
    )
    parser.add_argument(
        "--version",
        action="store_true",
        help="Print version and exit.",
    )
    subparsers = parser.add_subparsers(dest="command")

    inspect_parser = subparsers.add_parser(
        "inspect",
        help="Inspect a .smc2 archive and optionally export HTML/JSON.",
    )
    inspect_parser.add_argument("file", help="Path to the .smc2 archive.")
    inspect_parser.add_argument("--html", dest="html_out", help="Write ISA-101 HTML dossier to path.")
    inspect_parser.add_argument("--json", dest="json_out", help="Write JSON summary to path.")
    inspect_parser.add_argument(
        "--lang",
        choices=("en", "es"),
        default="en",
        help="UI language code (default: en).",
    )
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
        project = load_smc2(Path(args.file))
        _print_summary(project)
        if args.html_out:
            html_path = Path(args.html_out)
            html_path.parent.mkdir(parents=True, exist_ok=True)
            html_path.write_text(render_html_dossier(project, lang=args.lang), encoding="utf-8")
        if args.json_out:
            json_path = Path(args.json_out)
            json_path.parent.mkdir(parents=True, exist_ok=True)
            json_path.write_text(json.dumps(project.to_dict(), indent=2), encoding="utf-8")
        return 0
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
