# Architecture

open-smc2 uses a Python 3.11+ standard-library-only pipeline:

`project.py` loads and defensively parses `.smc2` ZIP archives. `html_dossier.py` turns the resulting `Smc2Project` model into a self-contained dossier and provides English/Spanish UI text. `cli.py` exposes archive inspection, semantic diff, and static lint commands. `scripts/build_pages.py` creates the static GitHub Pages bundle and packages `open_smc2` for the browser-side Pyodide pipeline.

Analysis and rendering modules remain Python 3.11+ standard-library-only and feed the dossier, CLI, and static build surfaces:

- `ladder_ast.py` — dual XML/NDJSON ladder parsing.
- `ladder_svg.py` — IEC 61131-3 `LAD` / `FBD` zero-gap SVG rendering with baked-in schematic headers.
- `hmi_svg.py` — NA-HMI inline ISA-101 SVG screen wireframes (geometric shapes, adaptive captions, clipping).
- `xref.py` — cross-reference symbol matrix.
- `linter.py` — static PLC lint rules (`OS001`–`OS006`) with Markdown, JSON, and SARIF 2.1.0 export.
- `st_export.py` — clean-room IEC 61131-3 `LAD -> ST` translator (`render_rung_st()`, `render_pou_st()`).
- `plcopen.py` — OpenPLC/Beremiz-ready PLCopen TC6 XML 2.01 export (`<ST>` bodies via `render_pou_st()`, `<resource name="Res0">`).
- `diff.py` — semantic two-archive comparison.
- `csv_export.py` — variables, XRef, and hardware CSV exporters.

The browser package follows the same project -> renderer path: Pyodide loads the stdlib-only package bundle, `load_smc2()` parses uploaded bytes, `render_html_dossier(..., lang=...)` renders the selected UI language locally, and `render_lint_sarif()` powers the `lint.sarif` export button. Dynamic HTML is mounted inside the viewer `<iframe>` via `Blob` URLs (`URL.createObjectURL`) rather than `srcdoc`, isolating navigation and preventing nested frames. `scripts/build_pages.py` computes a short SHA-256 build hash of `open_smc2_pkg.zip` and appends `?v=<hash>` (with `cache: 'no-store'`) on the bundle fetch and demo HTML loads.

Format notes and visual standards are maintained in [SMC2_FORMAT.md](SMC2_FORMAT.md) and [design_guidelines.md](design_guidelines.md).
