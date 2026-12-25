# open-smc2

Clean-room, Python 3.11+ stdlib-only offline inspector for Omron Sysmac Studio (`.smc2`) projects.

Live GitHub Pages: https://siegzeon0079.github.io/open-smc2/

## v0.5.1 features

- ISA-101 Light/Dark + IEC 61131-3 `LAD | FBD | ST` zero-gap SVG viewer (curved `<path>` coil arcs, shaded-header `EN`/`ENO` blocks, baked-in schematic headers, `Copy SVG` / `Download SVG`, global `Default | All LAD | All FBD | All ST` switcher) and clean-room `LAD -> ST` translator (`st_export.py`) with open syntax-highlighted ST cards (`Copy` / `Download .st`).
- Dedicated `PLCopen XML` dossier tab backed by OpenPLC/Beremiz-ready `PLCopen TC6 XML 2.01` export (`<ST>` bodies via `render_pou_st()`, `<resource name="Res0">`, `<task>` / `<pouInstance>` with default `MainTask` at `T#20ms`).
- Static PLC Linter (`OS001`–`OS006`) with `open-smc2 lint [--format md|json|sarif] [--fail-on-error]`, `Lint` dossier tab, semantic `! Errors / ▲ Warnings / ◆ Info` KPI pills, and Pages `lint.sarif` export.
- NA-HMI inventory + inline ISA-101 SVG screen wireframes (`hmi_svg.py`) with `Copy SVG` / `Download SVG`.
- Browser 2-file `Semantic Diff`, CSV exports (`--csv-dir`), lazy `smc2-3d-viewer` bridge (`--embed-3d`), and SHA-256 cache-busted Pyodide GitHub Pages app.
- Companion visual specification in [`docs/design_guidelines.md`](docs/design_guidelines.md) (ISA-101 & IEC 61131-3 standard).

## Rolling-parity policy

Documentation and feature parity are maintained on a rolling basis as companion milestones land across `open-smc2`, `open-awl`, and `open-zap`.

## Installation

```bash
pip install -e .
```

## CLI

```bash
open-smc2 inspect path/to/project.smc2
open-smc2 inspect path/to/project.smc2 --html dossier.html --lang es
open-smc2 diff before.smc2 after.smc2 --html diff.html
open-smc2 lint path/to/project.smc2 --format sarif -o lint.sarif --fail-on-error
open-smc2 inspect path/to/project.smc2 --html dossier.html --embed-3d viewer.html
```

## Python API

```python
from open_smc2 import load_smc2, render_html_dossier

project = load_smc2("project.smc2")
html = render_html_dossier(project, lang="en")
```

## Documentation

- [`docs/SMC2_FORMAT.md`](docs/SMC2_FORMAT.md)
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)
- [`docs/design_guidelines.md`](docs/design_guidelines.md)
- [Spanish README](README.es.md)

## Clean-room and companions

This project is MIT clean-room software built from synthetic fixtures and independent format observations, with no proprietary source or customer/project data. Companion clean-room projects:

- [open-zap](https://github.com/siegzeon0079/open-zap)
- [open-awl](https://github.com/siegzeon0079/open-awl)
- [smc2-3d-viewer](https://github.com/siegzeon0079/smc2-3d-viewer)

MIT license: [`LICENSE`](LICENSE).
