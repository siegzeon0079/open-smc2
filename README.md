# open-smc2

Clean-room, Python 3.11+ stdlib-only offline inspector for Omron Sysmac Studio (`.smc2`) projects.

Live GitHub Pages: https://siegzeon0079.github.io/open-smc2/

## Features (`v0.9.x`)

- **Strict SemVer 2.0.0 & Zero Dependencies:** Pure Python 3.11+ stdlib with CLI `--version` / `-V` parity (`python3 -m open_smc2 --version`).
- **IEC 61131-3:2013 & ISA-101.01 Visualizers:** Light/Dark palettes, `Classic | Compact` layouts, standardized Section 3e data tables & Dark-mode inline badges, sharp `rx="0"` logic boxes, uppercase `EN`/`ENO`, `LAD | FBD | ST` zero-gap SVG viewer with global `Default | All LAD | All FBD | All ST` switcher, single-action **`Copy PNG`** (`2×` HiDPI), and **`export.zip`** full SVG bundles.
- **Hardware & Motion Inventory (Section 3g / IEC 62714):** Single flush **Hardware** card with stacked `DEVICES & MODULES`, `ETHERCAT SERVOS`, and `MOTION AXES` tables, neutral slate `CATEGORY` badges (`DEVICE`, `SERVO`, `AXIS`), filter toolbar, and `hardware.csv` export.
- **PLCopen TC6 XML v2.01 & Cross-Vendor Migration:** Dedicated `PLCopen XML` tab (OpenPLC/Beremiz-ready `<ST>` bodies, `<resource>`, `<task>`, `<pouInstance>`) and bilingual `TIA Migration` kit (`tia_migration.py`, `open-smc2 migrate-tia`, `tia_migration.zip` generating `.scl`, `.udt`, `PLC_Tags.csv`, and `MIGRATION_GUIDE.md`).
- **Offline Bundle, Batch & Air-Gapped UI:** `export.zip` bundle (`open-smc2 export` & Pages `#dl-bundle` pill), recursive `open-smc2 batch`, and `127.0.0.1` localhost browser inspector (`open-smc2 ui`).
- **Static PLC Linter (`OS001`–`OS006`):** `open-smc2 lint [--format md|json|sarif] [--fail-on-error]`, `Lint` dossier tab, semantic `! Errors / ▲ Warnings / ◆ Info` KPI pills, and Pages `lint.sarif` export.
- **NA-HMI Wireframes & Bilingual `EN`/`ES` Support:** NA-HMI inventory + inline ISA-101.01 SVG screen wireframes (`hmi_svg.py`) with `Copy PNG`, full `EN`/`ES` UI i18n, browser 2-file `Semantic Diff`, CSV exports (`--csv-dir`), lazy `smc2-3d-viewer` bridge (`--embed-3d`), and SHA-256 cache-busted Pyodide GitHub Pages app.
- Companion visual specification in [`docs/design_guidelines.md`](docs/design_guidelines.md) (ISA-101.01, IEC 61131-3:2013, and IEC 62714 standard).

## Rolling-parity policy

Documentation and feature parity are maintained on a rolling basis as companion milestones land across `open-smc2`, `open-awl`, and `open-zap`.

## Installation

```bash
pip install -e .
```

## CLI

```bash
python3 -m open_smc2 --version
open-smc2 inspect path/to/project.smc2
python3 -m open_smc2 --version
open-smc2 inspect path/to/project.smc2 --html dossier.html --lang es
open-smc2 diff before.smc2 after.smc2 --html diff.html
open-smc2 lint path/to/project.smc2 --format sarif -o lint.sarif --fail-on-error
open-smc2 export path/to/project.smc2 -o out_bundle
open-smc2 batch path/to/archives -o out_batch
open-smc2 migrate-tia path/to/project.smc2 -o tia_migration.zip
open-smc2 ui --port 8765
python3 -m open_smc2 --version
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
