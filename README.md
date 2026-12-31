# open-smc2

> [!WARNING]
> **Early Development (0.x):** This project is pre-1.0; interfaces and output formats may change. Verify findings and generated artifacts before using them in engineering workflows.

Clean-room, Python 3.11+ stdlib-only offline inspector for Omron Sysmac Studio (`.smc2`) projects.

Live GitHub Pages: https://siegzeon0079.github.io/open-smc2/

![open-smc2 ISA-101.01 dossier showing ConveyorLatch_LD ladder logic in light mode](docs/assets/isa101_web_ui.png)

| NA-HMI Inline SVG Screen Preview (Light) | Hardware, EtherCAT Servos & Axes (Dark) |
| --- | --- |
| ![open-smc2 NA-HMI inline SVG screen preview for NA5_Recipes_Demo](docs/assets/isa101_nahmi_preview.png) | ![open-smc2 dark-mode Hardware inventory showing devices, EtherCAT servos, and motion axes](docs/assets/isa101_hardware_dark.png) |

## Features (`v0.12.4`)

- **Strict SemVer 2.0.0 & Zero Dependencies:** Pure Python 3.11+ stdlib with CLI `--version` / `-V` parity (`python3 -m open_smc2 --version`).
- **Unified `v0.10.0` GitHub Pages Shell & 5 Bilingual (`EN`/`ES`) Instant Demos:** Features the `Demos` dropdown, centered drop zone, and reset-on-change `Export` dropdown with 5 built-in clean-room synthetic instant demos in both English and Spanish: **`ST Only`**, **`LD Only`**, **`Mixed + 3D`**, **`NA5 HMI & Recipes`**, and **`Pick & Place (2-Axis + 3D)`**.
- **IEC 61131-3:2013 & ISA-101.01 Visualizers:** Light/Dark palettes, `Classic | Compact` layouts, standardized Section 3e data tables & Dark-mode inline badges, sharp `rx="0"` logic boxes, uppercase `EN`/`ENO`, `LAD | FBD | ST` zero-gap SVG viewer with global `Default | All LAD | All FBD | All ST` switcher, bilingual inferred SFC SVG rendering, single-action **`Copy PNG`** (`2×` HiDPI), and **`export.zip`** full SVG bundles.
- **Hardware, Motion & Safety Inventory (Section 3g / IEC 62714):** Single flush **Hardware** card with stacked `DEVICES & MODULES`, `ETHERCAT SERVOS`, and `MOTION AXES` tables, neutral slate `CATEGORY` badges (`DEVICE`, `SERVO`, `AXIS`), filter toolbar, `hardware.csv` export, and NX-SL5x00 `SafetyInfo` metadata-only inventory with defensive `PK\x03\x04` nested-ZIP `.xml` sniffing (never decoding signed/binary safety payloads).
- **PLCopen TC6 XML v2.01 & Cross-Vendor Migration:** Dedicated `PLCopen XML` tab (OpenPLC/Beremiz-ready `<ST>` bodies, `<resource>`, `<task>`, `<pouInstance>`) and bilingual `TIA Migration` kit (`tia_migration.py`, `open-smc2 migrate-tia`, `tia_migration.zip` generating `.scl`, `.udt`, `PLC_Tags.csv`, and `MIGRATION_GUIDE.md`).
- **Offline Bundle, Batch & Air-Gapped UI:** `export.zip` bundle (`open-smc2 export` & Pages `#dl-bundle` pill), recursive `open-smc2 batch`, and `127.0.0.1` localhost browser inspector (`open-smc2 ui`).
- **Static PLC Linter (`OS001`–`OS006`):** `open-smc2 lint [--format md|json|sarif] [--fail-on-error]`, `Lint` dossier tab, semantic `! Errors / ▲ Warnings / ◆ Info` KPI pills, and Pages `lint.sarif` export.
- **NA-HMI Deep Inventory, Wireframes & Bilingual `EN`/`ES` Support:** NA-HMI inventory + inline ISA-101.01 SVG screen wireframes (`hmi_svg.py`) with `Copy PNG`, full control bindings (`Expression`, `Variable.Name`, `IagControls[]`), `Events[]`/`Actions[]`, `Animations[]`, dual `{c}` / `{A,R,G,B}` color decoding, `<CodeEditorModel>` VB.NET source extraction, visual-page filtering, `RotationAngle`, hardened `LocalisationResourcesModel` lookup, full `EN`/`ES` UI i18n, browser 2-file `Semantic Diff`, CSV exports (`--csv-dir`), lazy `smc2-3d-viewer` bridge (`--embed-3d`), and SHA-256 cache-busted Pyodide GitHub Pages app.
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

- Parallel local sample corpus testing: `python scripts/test_samples.py` (with `-j`/`--workers`, `Samples/` is local-only and gitignored).
- [`docs/SMC2_FORMAT.md`](docs/SMC2_FORMAT.md)
- [`docs/SMC2_PROGRAMMING_GUIDE.md`](docs/SMC2_PROGRAMMING_GUIDE.md)
- [`docs/architecture.md`](docs/architecture.md)
- [`docs/design_guidelines.md`](docs/design_guidelines.md)
- [Spanish README](README.es.md)

## Disclaimers & Notices

### Trademark & Non-Affiliation Disclaimer

`open-smc2` is an independent, clean-room open-source project and is **not affiliated with, endorsed by, or sponsored by OMRON Corporation, Siemens AG, or PLCopen**.

OMRON and Sysmac Studio are trademarks of OMRON Corporation. Siemens, SIMATIC, STEP 7, TIA Portal, and SINAMICS are trademarks of Siemens AG. PLCopen is a trademark of PLCopen.

### Engineering & Industrial Safety Disclaimer

`open-smc2` is a read-only offline inspection, documentation, linting, and migration-assistance tool provided **"AS IS," without warranty of any kind**, under the [MIT License](LICENSE). It is **not safety-rated**; all PLC logic, motion parameters, and hardware configurations must be verified in official vendor engineering software before commissioning on live industrial machinery.

### Clean-Room & Privacy Notice

`open-smc2` is MIT clean-room software built from synthetic fixtures and independent format observations, with zero telemetry, zero external Python runtime dependencies, and no vendor binaries or proprietary archives committed. The CLI works offline. In the GitHub Pages web app, all archive parsing runs 100% client-side in your browser via WebAssembly (Pyodide); selected archives are not uploaded to a project server.

### AI-Assisted Development

`open-smc2` was designed, implemented, tested, and documented with the assistance of AI-assisted software engineering tools under human direction, review, and verification.

## Sibling Ecosystem

| Repository | Target Platform | Formats |
| :--- | :--- | :--- |
| **[open-smc2](https://github.com/siegzeon0079/open-smc2)** | **Omron Sysmac Studio** | **`.smc2`** |
| **[open-awl](https://github.com/siegzeon0079/open-awl)** | Siemens STEP 7 (Classic) | `.s7p`, `.zip` |
| **[open-zap](https://github.com/siegzeon0079/open-zap)** | Siemens TIA Portal | `.zap*`, `.ap*` |
| **[open-ab](https://github.com/siegzeon0079/open-ab)** | Rockwell / Allen-Bradley (Studio 5000, RSLogix 500, CCW, PanelView, PowerFlex) | `.ACD`, `.L5X`, `.L5K`, `.RSS`, `.ccwarc`, `.apa`, `.csf`, `.iuux` |
| **[open-loguito](https://github.com/siegzeon0079/open-loguito)** | Siemens LOGO!Soft Comfort | `.lsc`, `.lld`, `.lma`, `.lnp`, `.mnp`, `.zip` |

MIT license: [`LICENSE`](LICENSE).
