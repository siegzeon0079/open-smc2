# open-smc2 TODO

Roadmap for the clean-room, stdlib-only `.smc2` offline inspector.

## OS0 — Repository & Format Bootstrap
- [x] `OS0.1` — Document initial `.smc2` format findings (`docs/SMC2_FORMAT.md`)
- [x] `OS0.2` — Initialize `open-smc2` repository, Python 3.11+ package skeleton, CI, and Pages workflow

## OS1 — Core Reader & Documentation
- [x] `OS1.1` — Archive / container reader and manifest extraction
- [x] `OS1.2` — CLI inspection commands and structured JSON output
- [x] `OS1.3` — Complete Wave 1 finishing sweep: Spanish i18n, edge-case tests, bilingual docs, and release `v0.1.0`

## OS2 — Symbols, POUs & Structure
- [x] `OS2.1` — Dual XML/NDJSON Ladder AST, LAD/FBD SVG renderer, and multi-section POUs
- [x] `OS2.2` — Cross-Reference matrix and lazy 3D viewer postMessage bridge
- [x] `OS2.3` — Rolled into `OS3.2` final finishing sweep and release freeze

## OS3 — Static Site & Parity Release
- [x] `OS3.1` — PLCopen TC6 XML 2.01, Semantic Diff, CSV exports, and offline `--embed-3d`
- [x] `OS3.2` — Rolling-parity verification and `v0.3.0` release freeze

## OS4 — Visual Parity, NA-HMI Wireframes & Design Standard (`v0.4.0`–`v0.4.9`)
- [x] `OS4.1` — Classic 2-pane Block Explorer, ISA-101 light/dark tokens, and NA-HMI SVG screen wireframes (`hmi_svg.py`)
- [x] `OS4.2` — Browser 2-file `Semantic Diff` drawer and Row 2 `plcopen.xml` export pill
- [x] `OS4.3` — Bilingual EN/ES trademark and non-affiliation disclaimer
- [x] `OS4.4`–`OS4.8` — IEC 61131-3 zero-gap LD/FBD SVG parity (curved coil arcs, shaded-header `EN`/`ENO` blocks, baked-in schematic headers), per-rung/screen `Copy SVG` / `Download SVG`, open ST cards, SHA-256 cache busting, and `docs/design_guidelines.md`

## OS5 — Static Analysis, Translation & Migration
- [x] `OS5.1` (`v0.5.0`) — Static PLC Linter (`OS001`–`OS006`), SARIF 2.1.0 export, `open-smc2 lint`, semantic KPI pills, `Lint` / `Diagnóstico` tab, and Pages `lint.sarif` export
- [x] `OS5.2` (`v0.5.1`) — `LAD -> ST` translator (`st_export.py`), 3-way `LAD | FBD | ST` switcher, `PLCopen XML` dossier tab, and OpenPLC-ready `<resource>/<task>/<pouInstance>`
- [x] `OS5.3` (`v0.5.2`) — Air-gapped localhost UI (`open-smc2 ui` / `web_ui.py`), `export.zip` bundle, and `open-smc2 batch`
- [x] `OS5.4` (`v0.5.3`) — `TIA Portal Migration` (`tia_migration.py`, `.scl`/`.udt`/Tag Table/checklist + `tia_migration.zip`)
- [x] `OS5.6` (`v0.5.4`) — Deduplicate `udts/*.udt` & `scl/*.scl` ZIP entries in `tia_migration.py` and mirror `open-awl` wide-monitor (`1920px+`) LAD SVG fill + `> 1600px` `wide-svg` horizontal-scroll CSS
- [x] `OS5.7` (`v0.5.5`) — Optimize desktop/laptop `Compact` mode: locked `100vh` shell, single-row utility bar, hide embedded sidebar `Toggle Theme`, and uncap `.main` width
- [x] `OS5.9` (`v0.5.6`) — Align `.privacy-pill`, `.demo-btn` dark active text, segmented toggles, `26px` `.kpi-chip` severity pills, and ISA-101.01 typography with `docs/design_guidelines.md`
- [x] `OS5.10` (`v0.5.7`) — Lock Classic Block Explorer (`260px minmax(0, 1fr)`) and Compact Sidebar (`220px minmax(0, 1fr)`), row spacing/dividers, and Light `#1D4ED8` / Dark `#E2E6EC` active text to match `open-awl` and `open-zap`
- [x] `OS5.11` (`v0.5.8`) — Remove unselected `.pou-explorer-item` dividers, remove `mono` from `.pou-explorer-name`, lock hover (`#F7F8FA` / `#333C48`), active + active-hover, and scoped ISA-101 neutral-slate `.pou-explorer-item .badge` styles (`11px`, `600`, `#CBD5E1` dark)
- [x] `OS5.12` (`v0.5.9`) — Align `.classic-dossier-header` padding (`8px 18px`), `.cdh-title` `line-height: 1.5`, and `.cdh-sub` `margin-top: 2px` to match `open-awl` and `open-zap` (`67px`)
- [x] `OS5.13` (`v0.5.10`) — Lock Classic Tab Bar (`.classic-tabs` / `.classic-tab-btn`) and `.classic-tabs-right .btn` bulk view toggle to the canonical ISA-101.01 spec matching `open-awl` `v0.6.20` and `open-zap` `v0.6.20`
- [x] `OS5.13b` (`v0.5.11`) — Shorten Classic tab labels (`Globals` / `Globales`, `Hardware`) and hide `.classic-tabs` scrollbar (`scrollbar-width: none;`) for zero-scrollbar fit at `1368×768` and `1920×1080`
- [x] `OS5.14` (`v0.5.12`) — Lock Text Code Visualizer (`.st-code` / `.code-block`), ISA-101.01 ST syntax tokens, `.disclosure summary` dark contrast, and `.st-header .btn` `Copy`/`Download .st` buttons (`12px`, `5px 10px`)
- [x] `OS5.15` (`v0.5.13`) — Lock Viewer Pane Header Bar (`[data-layout="classic"] .pou-head` `44px`, `8px 14px`, `14px` `700` title, `11px` `600` metadata pill, `4px 9px` toggle, Dark `#2563EB` primary button specificity, and `:=` `.st-op` highlighting)
- [x] `OS5.16` (`v0.5.14`) — ISA-101.01 Graphical Visualizer parity (`ladder_svg.py` `MIN_LAD_WIDTH=960`, `#252B33` dark box body, `<g class="svg-hdr">` inline crop, single `Copy PNG`, verified `bundle.py` `export.zip` SVGs)
- [x] `OS5.17` (`v0.5.15`) — Crop inline SVG `height` attr alongside `viewBox` (`data-orig-viewbox`/`data-orig-height` restore in `copySvgAsPng`), lock `.rung-list` (`10px 12px`, `gap: 10px`) and `.pou-card > :not(.pou-head)` (`12px` margins)
- [x] `OS5.18` (`v0.5.16`) — Standardize `Copy PNG` (`12px`/`600`/`5px 10px`, removed `.btn-sm`), `.rung-header`/`.rung-title` (`13px`), and `ladder_svg.py` pin labels (`10.5px` `font-weight="500"`)
- [x] `OS5.18b` (`v0.5.17`) — Fix doubled spacing between `.pou-head` and `.rung-card` list via `[data-layout="classic"] .pou-card > .ladder-section-flat, [data-layout="classic"] .pou-card > .rung-list { margin: 0; }`
- [x] `OS5.19` (`v0.5.18`) — Use sharp IEC 61131-3 square corners (`rx="0"`) on FB/FN/FBD/output rectangles in `ladder_svg.py`
- [x] **Milestone `v0.7.0`** — Aligned with `open-zap` and `open-awl` at `v0.7.0` (ISA-101.01 + IEC 61131-3 parity milestone; strict SemVer 2.0.0 adopted)
- [x] **Milestone `v0.8.0`** — Standardized Data Tables to ISA-101.01 Section 3e (flush cards, `8px 12px` toolbar, hidden classic `<h2>` headings, `7px 10px` cells, `4px` `.lint-pill`); added Section 3e to `docs/design_guidelines.md` and synced across all 4 repos
- [x] **Patch `v0.8.1`** — Fixed Dark-mode `.badge-*` contrast, hid `[data-layout="classic"] #plcopen > h2`, added Section 3e badges & Section 3f to `docs/design_guidelines.md` and synced across all 4 repos
- [x] **Milestone `v0.9.0`** — Aligned `#hardware` to Section 3g (toolbar strip with filter + `hardware.csv`, neutral `CATEGORY` badges `DEVICE`/`SERVO`/`AXIS`); added Section 3g to `docs/design_guidelines.md` and synced across all 4 repos
- [x] **Patch `v0.9.1`** — Pre-1.0 stabilization pass: 0 ruff errors, `-V` alias for `--version`, `Development Status :: 4 - Beta`, refreshed `README.md`
- [x] **Milestone `v0.10.0`** — Replaced Pages demo/export button strips with unified ISA-101 `#demo-select` & `#export-select` dropdowns (`.shell-select`); updated Section 2 of `docs/design_guidelines.md` and synced across all 4 repos
- [x] **Milestone `v0.11.0`** — Expanded built-in instant demo library from 3 to 5 clean-room MIT synthetic demos (`NA5 HMI & Recipes` and `Pick & Place (2-Axis + 3D)`, EN + ES) with full test coverage
- [x] **Patch `v0.11.1`** — Dynamic LAD/FBD SVG box width, column stride, and right-coil margin sizing (`ladder_svg.py`) so long FB pin pairs and 32-char English tag names never collide or overflow, with regression test
- [x] **Patch `v0.11.2`** — Dynamic FBD coil `out_gap` clearance past FB/gate boxes and enforced `coil_step >= coil_box_h + 26` for stacked long coils, with regression test
- [x] **Patch `v0.11.3`** — Bounded ZIP and zlib decompression caps (`src/open_smc2/limits.py`: `MAX_DECOMPRESSED_BYTES`, `MAX_ZIP_TOTAL_BYTES`, `MAX_ZIP_MEMBERS`, `MAX_ZIP_DEPTH`, `check_zip_limits()`, `read_zip_member_bounded()`, `decompress_zlib_bounded()`, and cumulative byte tracking in `load_smc2()`) (`ed9a6d0`)

## OS6 — Format Docs & Hardening Sync
- [x] `OS6.0` — Sync `docs/SMC2_FORMAT.md` (safety/decompression bounds + decoded vs. undecoded NA-HMI scope) and `TODO.md` to `v0.11.3`
- [x] `OS6.2` — Add conditional bilingual inferred SFC/GRAFCET SVG renderer (`src/open_smc2/sfc_svg.py`), wire into `html_dossier.py`, and add synthetic tests (`tests/test_sfc_svg.py`)
- [x] `OS6.3` — Add `PK\x03\x04` nested-ZIP `.xml` sniff handling and clean-room NX-SL5x00 `SafetyInfo` metadata detection (`project.py`, `docs/SMC2_FORMAT.md`, `tests/test_safety_sniff.py`)
- [x] `OS6.4` — Parse verified NA-HMI bindings (`Expression`, `Variable.Name`, `IagControls[]`), `Events[]`/`Actions[]`, `Animations[]`, dual color shapes (`{c: int32}` + WPF `{A,R,G,B}`), and `<CodeEditorModel><Text>` VB.NET code-behind (`project.py`, `docs/SMC2_FORMAT.md`, `tests/test_nahmi_bindings.py`)
- [x] `OS6.5` — Port NA-HMI visual-page filtering (`_is_visual_screen()`), `RotationAngle` + `has_explicit_width`/`has_explicit_height`, unsized popup bounding-box sizing, and `UUID_RE`/`is_uuid()` helper (`project.py`, `docs/SMC2_FORMAT.md`, `tests/test_nahmi_bindings.py`)

## OS7 — Dossier Rich Metadata Surfacing
- [x] `OS7.1` — Surface `SafetyInfo` metadata-only card in Hardware tab and NA-HMI `Events[]`/`Actions[]`, `Animations[]`, `Expression`/`Variable.Name`, `RotationAngle`, and HTML-escaped read-only `vb_sources` in HMI tab (`html_dossier.py`, `tests/test_html_and_cli.py`)
- [x] `OS7.2` — Extract NA-HMI `alarm_groups` (`AlarmGroup|SubAlarmGroup`), `recipes` (`HmiRecipeTemplate|`, `HmiRecipeInstances|`), and `data_sets` (`HmiDataSet|`) into `HmiInventory` and surface conditional EN/ES collapsible ISA-101 summary tables in the HMI tab (`project.py`, `html_dossier.py`, `tests/test_nahmi_bindings.py`)
- [x] `OS7.4` — Harden pure-stdlib NA-HMI inline SVG renderer (`hmi_svg.py`): `max_controls` cap, `1px` hairline preservation, transparent unstyled `Label`s, UUID suppression with raw UUID preserved in rich `<title>` tooltips, center-preserving orthogonal rotation (`RotationAngle`), viewport culling, and conditional `.hmi-svg-wrap` embedding in `html_dossier.py` (`tests/test_nahmi_bindings.py`)
- [x] `OS7.5` — Parse classic XML FB/FN `FunctionConnectionPoint` pins (`name`/`var` split, `in`/`out`/`inout`, power-flow), absorb attached `VariableElement`s into FB/FN `inputs`/`outputs`, fix topological ordering of FB output coils via `ConnectionPointEdge`, and render external pin argument stubs with non-clipping tall-FB SVG geometry (`ladder_ast.py`, `ladder_svg.py`, `tests/test_ladder.py`)
- [x] `OS7.6` — Align real power-flow pins (`Enable`/`Status`, `Execute`/`Done`, or any pin wired to a `Contact`/`Coil`/power rail) directly on row 0 with the power bus without prepending synthetic `EN`/`ENO` rows (`ladder_svg.py`, `ladder_ast.py`, `tests/test_ladder.py`)
- [x] `OS7.7` — Security hardening & two-job GitHub Pages CI: split `.github/workflows/pages.yml` into `build` + `deploy` jobs, add ZIP member path-traversal guard (`validate_zip_member_path()`) and DTD/ENTITY rejection (`parse_xml_safe()`) in `limits.py`, add CSV formula-injection neutralization (`sanitize_csv_cell()`) in `csv_export.py` and `tia_migration.py`, add `rel="noopener noreferrer"` to external link in `scripts/build_pages.py`, and add focused unit tests (`tests/test_security_hardening.py`)
