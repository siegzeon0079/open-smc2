# Architecture

open-smc2 uses a Python 3.11+ standard-library-only pipeline:

`project.py` loads and defensively parses `.smc2` ZIP archives. `html_dossier.py` turns the resulting `Smc2Project` model into a self-contained dossier and provides English/Spanish UI text. `cli.py` exposes archive inspection and export commands. `scripts/build_pages.py` creates the static GitHub Pages bundle and packages `open_smc2` for the browser-side Pyodide pipeline.

Wave 2/3 processing is split into `ladder_ast.py` (XML/NDJSON ladder parsing), `ladder_svg.py` (LAD/FBD SVG rendering), `xref.py` (cross-reference matrix), `plcopen.py` (PLCopen TC6 export), `diff.py` (semantic two-archive comparison), and `csv_export.py` (CSV exporters). These modules remain Python 3.11+ standard-library-only and feed the dossier, CLI, and static build surfaces.

The browser package follows the same project → renderer path: Pyodide loads the stdlib-only package, `load_smc2()` parses uploaded bytes, and `render_html_dossier(..., lang=...)` renders the selected UI language locally.

Format notes and clean-room observations are maintained in [SMC2_FORMAT.md](SMC2_FORMAT.md).
