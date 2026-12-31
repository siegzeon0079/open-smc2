# Changelog

All notable changes to `open-smc2` will be documented in this file.

## [Unreleased]

## [0.12.4] - 2026-12-30

### Fixed
- Added a `loadSeq` race guard to the web UI file/demo loader so stale asynchronous loads cannot replace newer selections.

### Documentation
- Synchronized the English and Spanish READMEs, including feature/version details, documentation links, development notices, and disclaimers.
- Added Early Development (0.x) notices and updated package metadata and the exported Python version to `0.12.4`.

## [0.12.3] - 2026-12-30

### Security & CI
- **Security Hardening & Two-Job GitHub Pages CI (`OS7.7`):**
  - Split `.github/workflows/pages.yml` into separate `build` (`actions/checkout`, `actions/configure-pages@v5`, static build, `actions/upload-pages-artifact@v3`) and `deploy` (`needs: build`, `actions/deploy-pages@v4`) jobs with `concurrency: { group: pages, cancel-in-progress: false }`.
  - Added `validate_zip_member_path()` (rejecting `..` traversal, absolute paths, drive letters, and NUL bytes) inside `check_zip_limits()` and `parse_xml_safe()` (rejecting `<!DOCTYPE`/`<!ENTITY` declarations) in `src/open_smc2/limits.py`, and wired `parse_xml_safe()` into `src/open_smc2/project.py` and `src/open_smc2/ladder_ast.py`.
  - Added `sanitize_csv_cell()` in `src/open_smc2/csv_export.py` (prefixing formula-leading `=`, `+`, `-`, `@`, `\t`, `\r` string cells with `'`, while preserving pure negative numeric values) and applied it across `csv_export.py` and `tia_migration.py`.
  - Updated external `target="_blank"` link in `scripts/build_pages.py` to include `rel="noopener noreferrer"`.
  - Added focused unit tests in `tests/test_security_hardening.py`.

### Fixed
- **Power-Flow Pin Bus Alignment (`OS7.6`):**
  - Updated `_normalize_pin_rows()` in `src/open_smc2/ladder_svg.py` so real power-flow pins (`is_power_flow=True` or `EN`/`ENO`, e.g. `Enable`/`Status`, `Execute`/`Done`) move to row 0 aligned with the horizontal power bus without prepending synthetic `EN`/`ENO` rows; `EN`/`ENO` are only synthesized when no power-flow pin is present.
  - Kept external pin stubs/labels strictly on non-row-0 data pins so row-0 power-flow pins never draw duplicate stubs over the power bus.
  - Hardened XML `FunctionConnectionPoint` parsing in `src/open_smc2/ladder_ast.py` to set `is_power_flow=True` for `EN`, `ENO`, `Enable`, `Execute`, `Status`, `Done`, and any pin wired to a `Contact`, `Coil`, or power rail element.
  - Added regression tests in `tests/test_ladder.py` covering `MC_Power`, `MC_Home`, plain FBs without power-flow pins, and XML power-flow inference.
- **Classic XML FB/FN Pin Binding, Coil Ordering & External Pin Stubs (`OS7.5`):**
  - Updated `src/open_smc2/ladder_ast.py` to populate `node.name` (type/definition) and `node.var` (instance name) on XML `FunctionBlockElement`s, parse `FunctionConnectionPoint` pin metadata (`arg`, `direction`, `pin_type`, `is_power_flow`), absorb bound `VariableElement`s onto FB/FN `inputs`/`outputs` (preserving standalone `VariableElement`s), and resolve `ConnectionPointEdge` graphs so FB output coils always render to the right of their driving FB.
  - Updated `src/open_smc2/ladder_svg.py` to render external horizontal pin stubs and `pin.var` labels for non-`EN`/`ENO` pins in LAD and FBD SVGs, reserve left/right external label widths in column layout, break the LAD power bus cleanly behind FB/FN/IST boxes, and size row/canvas height so tall multi-pin FBs never clip out of the SVG `viewBox`.
  - Added synthetic XML FB pin-binding, ordering, stub-rendering, and standalone-variable regression tests in `tests/test_ladder.py`.

### Documentation
- **Doc & Screenshot Parity (`OS7.6`):** Renamed `docs/ARCHITECTURE.md` → `docs/architecture.md`, added `docs/SMC2_PROGRAMMING_GUIDE.md`, added `1280×800` ISA-101 Web UI demo screenshots (`docs/assets/isa101_web_ui.png`, `isa101_nahmi_preview.png`, `isa101_hardware_dark.png`), and synced bilingual README links and embeds.

## [0.12.2] - 2026-12-28

### Added
- **Parallel Local Sample Runner (`scripts/test_samples.py`):** Added pure-stdlib `ProcessPoolExecutor` sample-archive runner with `-j`/`--workers` (`--workers 1` sequential mode) and `Smc2Project` attribute alignment (`programs`, `function_blocks`, `functions`, `global_variables`).

## [0.12.1] - 2026-12-28

### Added
- **NA-HMI Alarms, Recipes & Data Logging (`OS7.2`):** Extracted `alarm_groups`, `recipes`, and `data_sets` into `HmiInventory` and surfaced collapsible EN/ES summary tables in the HMI tab.
- **NA-HMI Inline SVG Screen Preview (`OS7.4`):** Hardened `src/open_smc2/hmi_svg.py` (`max_controls` cap, `1px` hairline preservation, transparent unstyled `Label`s, UUID suppression with raw UUID preserved in `<title>` tooltips, center-preserving orthogonal `RotationAngle`, viewport culling) and conditional `.hmi-svg-wrap` embedding in `html_dossier.py`.

## [0.12.0] - 2026-12-28

### Added
- **Inferred SFC/GRAFCET & Safety Sniff (`OS6.2`–`OS6.3`):** Added conditional bilingual inferred SFC/GRAFCET SVG renderer (`src/open_smc2/sfc_svg.py`) and defensive `PK\x03\x04` nested-ZIP `.xml` sniffing with NX-SL5x00 `SafetyInfo` metadata detection.
- **Deep NA-HMI Parsing & Dossier Surfacing (`OS6.4`–`OS7.1`):** Parsed `Expression`, `Variable.Name`, `IagControls[]`, `Events[]`/`Actions[]`, `Animations[]`, dual `{c}` / `{A,R,G,B}` colors, `<CodeEditorModel><Text>` VB.NET code-behind, visual-page filtering, `RotationAngle`, and `UUID_RE`/`is_uuid()`; surfaced `SafetyInfo` and NA-HMI metadata in `html_dossier.py`.
- **Format Docs Sync (`OS6.0`, `OS6.6`):** Synced `docs/SMC2_FORMAT.md`, `TODO.md`, and bilingual READMEs.

## [0.11.3] - 2026-12-27

### Security
- **Bounded archive decompression caps (`src/open_smc2/limits.py`):** Added `MAX_DECOMPRESSED_BYTES` (128 MiB), `MAX_ZIP_TOTAL_BYTES` (256 MiB), `MAX_ZIP_MEMBERS` (10,000), `MAX_ZIP_DEPTH` (3), `check_zip_limits()`, `read_zip_member_bounded()`, and `decompress_zlib_bounded()`, wired into `load_smc2()` in `src/open_smc2/project.py` with running cumulative byte tracking.

## [0.11.2] - 2026-12-26

### Fixed
- **FBD Output Coil Horizontal & Vertical Clearance (`src/open_smc2/ladder_svg.py`):**
  - Computed `max_coil_half_px` before `out_x` and expanded `out_gap = max(28, round(max_coil_half_px - coil_box_w / 2.0 + 16))` when a gate or FB/function box precedes output coils so long centered coil labels never extend leftward over `ENO` or gate boxes.
  - Enforced `coil_step = max(56, coil_box_h + 26)` for stacked FBD coils.
- Added regression test `test_fbd_stacked_long_coils_clear_fb_box_and_each_other` in `tests/test_ladder.py`.

## [0.11.1] - 2026-12-26

### Fixed
- **Dynamic LAD/FBD SVG Box & Label Widths (`src/open_smc2/ladder_svg.py`):**
  - Added `_measure_fb_box_w()` to dynamically size FB/function boxes from the widest of title text, instance name, and `max_in_pin + max_out_pin + center_gap` (`7.5px`/char, `24px` minimum center clearance) in both LAD and FBD renderers.
  - Dynamically widened LAD contact/coil columns and right-rail coil margin (`half_label_px + 16`) so long 28–36 character English tag names stay strictly inside the SVG `viewBox`.
  - Dynamically sized FBD left input margin and right coil viewport padding.
- Added regression test `test_long_fb_pins_and_coil_label_dynamic_widths` in `tests/test_ladder.py`.

## [0.11.0] - 2026-12-26

### Added
- **Expanded Built-In Instant Demo Library (`scripts/build_pages.py`):** Expanded the `DEMOS` dropdown from 3 to 5 clean-room MIT synthetic demos (each rendered in both EN and ES) by adding:
  - **NA5 HMI & Recipes** (`demos/na5_hmi_recipes.html` / `demos/na5_hmi_recipes_es.html`): Multi-screen NA5 HMI (`Overview`, `RecipeManager`, `AlarmBanner`) with buttons/displays/indicators, recipes/alarms/data-logs inventory, user UDTs, scheduled tasks, ST/LD lint findings (`OS001`–`OS003`), and TIA Portal migration mappings.
  - **Pick & Place (2-Axis + 3D)** (`demos/pick_place_3d.html` / `demos/pick_place_3d_es.html`): Dual-axis EtherCAT gantry (`Axis_X`, `Axis_Z`) with two 1S servos (`R88D-1SN01H-ECT`, `R88D-1SN04H-ECT`), `MC_Power`/`MC_Home`/`MC_MoveAbsolute` LD/ST calls, and a synthetic 3D scene inventory.
- Updated `tests/test_html_and_cli.py` to assert all 5 EN + 5 ES demo HTML files and all 5 `#demo-select` options.

## [0.10.0] - 2026-12-26

### Changed
- **Unified ISA-101 Outer Shell Dropdowns (`scripts/build_pages.py`):** Replaced the demo button strip and export button strip with two canonical `.shell-select` dropdowns (`#demo-select` left with muted uppercase `DEMOS` label, centered `flex: 1; min-width: 240px` dropzone, and reset-on-change `#export-select` right in `#2563EB` when enabled) with full Light/Dark, EN/ES, and 3D Viewer parity.
- Updated Section 2 (`Outer GitHub Pages Shell`) in `docs/design_guidelines.md` and synced byte-for-byte across all 4 web repos (`open-smc2`, `open-awl`, `open-zap`, `smc2-3d-viewer`).

## [0.9.1] - 2026-12-26

### Fixed
- **Pre-1.0 Stabilization & CLI/Metadata Parity:** Verified `ruff check src tests` at 0 errors, added `-V` alias for `--version` in `cli.py`, and added `"Development Status :: 4 - Beta"` classifiers in `pyproject.toml`.
- **README Refresh:** Removed stale `## v0.5.3 features` heading and `Copy SVG` / `Download SVG` references; updated feature summary to reflect `v0.9.x` capabilities.

## [0.9.0] - 2026-12-26

### Changed
- **Hardware, Motion & Device Inventory (Section 3g):** Aligned `#hardware` with a top toolbar strip (`filter` + `Download hardware.csv` when hardware rows exist), added neutral slate `CATEGORY` badges (`DEVICE`, `SERVO`, `AXIS`) across the stacked `Devices & Modules` / `EtherCAT Servos` / `Motion Axes` tables, and added EN/ES i18n keys.
- Added **Section 3g — ISA-101.01 Hardware, Motion & Device Inventory Standard** (ISA-101.01 + IEC 62714 AutomationML hierarchy) to `docs/design_guidelines.md` and synced byte-for-byte across all 4 web repos.

## [0.8.1] - 2026-12-26

### Fixed
- **Dark-Mode Inline Table Badges (Section 3e):** Fixed `.badge-error` (`#FCA5A5` / `#EF4444` border), `.badge-warn` (`#FCD34D` / `#F59E0B`), `.badge-info` (`#93C5FD` / `#38BDF8` border), and `.badge-muted` (`#CBD5E1` / `#38414D`) to match Section 2 & 3e.
- **PLCopen XML Classic Header (Section 3f):** Hid redundant `<h2>PLCopen TC6 XML 2.01</h2>` inside `[data-layout="classic"] #plcopen` (kept visible in compact mode).
- Updated `docs/design_guidelines.md` (Section 3e badges, Section 3f export/migration panels, and Section 2/3 cleanup) and synced byte-for-byte across all 4 web repos.

## [0.8.0] - 2026-12-26

### Changed
- **ISA-101.01 Data Tables Standardization (Section 3e):** Flush data-table cards (`padding: 0`) with `8px 12px` toolbar strip, hidden redundant tab-level `<h2>` headings inside `[data-layout="classic"]` data-table tabs (`Globals`, `Data Types`, `Cross-Reference`, `Lint`, `TIA Migration`, `Hardware`, `Tasks`), standardized `<th>` (`11px` / `700` / UPPERCASE / `0.04em` / `7px 10px` / `var(--bg-surface)`) and `<td>` (`13px` / `7px 10px`, no zebra striping, `#F7F8FA`/`#333C48` row hover), `4px` radius `.lint-pill`, monospace/`tabular-nums` helpers, and `#1D4ED8`/`#93C5FD` table links.
- Added **Section 3e — ISA-101.01 Data Tables Standard** to `docs/design_guidelines.md` and synced byte-for-byte across all 4 web repos.

## [0.7.0] - 2026-12-26

### Changed
- **Milestone Alignment & Strict SemVer 2.0.0:** Aligned `open-smc2`, `open-zap`, and `open-awl` at **`v0.7.0`** marking completion of the ISA-101.01 + IEC 61131-3:2013 (Ed. 3) graphical visualizer parity milestone (sharp `rx="0"` logic boxes & SFC steps, uppercase `EN`/`ENO`, attached Table 42 `[ Qualifier | Action ]` blocks, implicit downward flow, solid upward loop-back arrows, `2×` HiDPI `Copy PNG`, and `export.zip` SVG bundles), and adopted strict SemVer 2.0.0 going forward.

## [0.5.18] - 2026-12-26

### Changed
- **IEC 61131-3 Sharp Logic Boxes (`OS5.19`):** Updated FB/FN/FBD/output rectangles in `src/open_smc2/ladder_svg.py` from `rx="2"` to sharp square corners (`rx="0"`). (Classic `.pou-head` → `.rung-card` doubled spacing fix `OS5.18b` shipped in `v0.5.17`.)

## [0.5.17] - 2026-12-26

### Fixed
- **Classic `.pou-head` → `.rung-card` Spacing (`OS5.18b`):** Zeroed margins on `[data-layout="classic"] .pou-card > .ladder-section-flat, [data-layout="classic"] .pou-card > .rung-list { margin: 0; }` in `src/open_smc2/html_dossier.py` so the only spacing between `.pou-head` and `Rung 0` (and left/right edges) is `.rung-list`'s exact `padding: 10px 12px; gap: 10px;`.

## [0.5.16] - 2026-12-26

### Changed
- **Visualizer Typography Parity (`OS5.18`):** Removed `.btn-sm` from `Copy PNG` buttons (`[data-copy-png]`, `[data-copy-hmi-png]`) and locked them to `font-family: inherit; font-size: 12px; font-weight: 600; line-height: 1.2; padding: 5px 10px; border-radius: 4px;`; aligned `.rung-header` / `.rung-title` / `.rung-comment` to `13px`, `line-height: 1.3` (`strong` `600`, comment `400`); added `font-weight="500"` to all `10.5px` pin labels in `ladder_svg.py`.

## [0.5.15] - 2026-12-26

### Fixed
- **SVG Viewport Cropping & Outer Card Padding (`OS5.17`):** Updated inline `.rung-svg-wrap svg` cropping to update `height` alongside `viewBox` (`data-orig-viewbox` and `data-orig-height` saved and restored in `copySvgAsPng()`); locked `.rung-list` to `padding: 10px 12px; gap: 10px;` (zeroing horizontal margins on `.pou-card > .rung-list` to prevent double gutters) and aligned `.pou-card > :not(.pou-head)` horizontal/bottom margins to `12px`.

## [0.5.14] - 2026-12-26

### Changed
- **ISA-101.01 Graphical Visualizer Parity (`OS5.16`):** Updated `ladder_svg.py` (`MIN_LAD_WIDTH = 960`, `_CELL_H = 56`, `_PAD_Y = 14`, `2.5px` rails, `11.5px` operand/title, `10.5px` pin, unified monospace stack, `<g class="svg-hdr">`), standardized dark `--svg-box: #252B33` / `--svg-bg: #2D3540`, removed inner SVG border, unified `.rung-svg-wrap` padding to `8px 10px` on `var(--bg-elevated)`, cropped duplicate `.svg-hdr` banner inline via `viewBox` (keeping `<g class="svg-hdr">` intact in exported SVGs and `bundle.py` `export.zip`), and replaced per-card `Copy SVG` + `Download SVG` with single `2×` HiDPI `Copy PNG` (`copySvgAsPng()`).

## [0.5.13] - 2026-12-26

### Changed
- **Canonical Viewer Pane Header Bar (`OS5.15`):** Made `[data-layout="classic"] .pou-viewer` flush (`padding: 0; overflow: hidden;`), added `[data-layout="classic"] .pou-head` (`padding: 8px 14px; min-height: 44px; background: var(--bg-surface); border-bottom: 1px solid var(--border);`), removed `mono` from `.pou-name` (`14px`, `700`), styled `.pou-head .badge` (`11px`, `600`, `2px 7px`, `4px` radius) and `.pou-head .seg-toggle .btn` (`4px 9px`), added Dark-mode `#2563EB` specificity rules for `.st-header` / `.code-toolbar` / `.rung-actions .btn-primary`, and highlighted `:=` with `<span class="st-op">:=</span>` in `_highlight_st()`.

## [0.5.12] - 2026-12-26

### Changed
- `OS5.14`: Locked Text Code Visualizer (`.st-code` / `.code-block` recessed well `#F1F3F6`/`#161A20`, `font-family: ui-monospace, "Cascadia Code", "JetBrains Mono", Consolas, monospace; font-size: 13px; line-height: 1.5; padding: 12px 14px;`), ISA-101.01 ST syntax palette (`.st-kw` `#0550AE`/`#79C0FF`, `.st-cmt` `#6B7280`/`#8B949E`, `.st-num` `#9A3412`/`#FDBA74`, `.st-str` `#116329`/`#7EE787`, `.st-op` `#953800`/`#FFA657`), `.disclosure summary` (`#1D4ED8` Light / `#93C5FD` Dark), and `.st-header .btn` `Copy`/`Download .st` buttons (`12px`, `600`, `padding: 5px 10px;`, `4px` radius) in `src/open_smc2/html_dossier.py`.

## [0.5.11] - 2026-12-26

### Changed
- `OS5.13b`: Shortened Classic tab labels (`Global Variables` → `Globals` / ES `Globales`, `Hardware & Motion` → `Hardware`) while preserving section `<h2>` headings and Compact sidebar labels, and added `scrollbar-width: none;` + `.classic-tabs::-webkit-scrollbar { display: none; }` on `.classic-tabs` in `src/open_smc2/html_dossier.py` so all tabs + bulk toggle fit cleanly with zero scrollbar at `1368×768` and `1920×1080`.

## [0.5.10] - 2026-12-26

### Changed
- `OS5.13`: Locked Classic Tab Bar (`.classic-tabs` / `.classic-tab-btn` / `.classic-tab-btn.active`) and `.classic-tabs-right .btn` bulk view toggle in `src/open_smc2/html_dossier.py` to the canonical ISA-101.01 spec (`font-family: inherit; font-size: 13px; font-weight: 600; line-height: 1.3; padding: 8px 12px;`, active Light `#1D4ED8` / Dark `#93C5FD` with `2px solid #2563EB`, bulk toggle `12px` / `600` / `3px 8px` / active `#2563EB` on `#FFFFFF`).

## [0.5.9] - 2026-12-26

### Changed
- `OS5.12`: Aligned `.classic-dossier-header` padding (`8px 18px`), `.cdh-title` `line-height: 1.5;`, and `.cdh-sub` `margin-top: 2px;` in `src/open_smc2/html_dossier.py` so the dossier header height (`67px`) matches `open-awl` and `open-zap` pixel-for-pixel.

## [0.5.8] - 2026-12-26

### Changed
- `OS5.11`: Locked Block Explorer rows, hover, active, font, and identifier badges in `src/open_smc2/html_dossier.py` to match `open-awl` `v0.6.18` and `open-zap` `v0.6.19` pixel-for-pixel: removed `.pou-explorer-item` `border-bottom` dividers and `:last-child` rule, removed `mono` from `.pou-explorer-name`, locked `font-family: inherit; font-weight: 400;`, added Light `#F7F8FA` / Dark `#333C48` hover and active+hover states, and added scoped ISA-101 neutral-slate `.pou-explorer-item .badge` styles (`11px`, `600`, `#CBD5E1` dark).

## [0.5.7] - 2026-12-26

### Changed
- `OS5.10`: Locked Classic Block Explorer (`grid-template-columns: 260px minmax(0, 1fr);`) and Compact Sidebar (`grid-template-columns: 220px minmax(0, 1fr);`) in `src/open_smc2/html_dossier.py` to match `open-awl` and `open-zap` pixel-for-pixel: updated `.pou-explorer-hdr` (`font-weight: 700; letter-spacing: 0.05em; padding: 8px 12px;`), `.pou-explorer-item` (`gap: 8px; font-size: 13px;`, plus `:last-child { border-bottom: 0; }`), and `.pou-explorer-item.active` (`#1D4ED8` light, `#E2E6EC` dark).

## [0.5.6] - 2026-12-25

### Changed
- `OS5.9`: Aligned `open-smc2` 100% with the locked `docs/design_guidelines.md` ISA-101.01 visual contract (matching `open-awl` `v0.6.15` and `open-zap` `v0.6.14`):
  - Updated outer shell `.privacy-pill` (`12px`, `600`, `3px 10px`, `border-radius: 4px`, Light `#E0F2FE`/`#0369A1`/`#7DD3FC`, Dark `#172554`/`#93C5FD`/`#1D4ED8`), `.pill-group` segmented toggles (`font-weight: 600`, solid `#2563EB`/`#FFFFFF` active in Light & Dark), `.demo-btn` (`#DBEAFE`/`#1D4ED8`/`#2563EB` Light active, `rgba(37, 99, 235, 0.28)`/`#93C5FD`/`#3B82F6` Dark active), `.export-btn` (`12px`/`500`/`4px 9px`), and `footer` overflow clipping (`max-width: 100%; overflow: hidden; text-overflow: ellipsis;`) (`scripts/build_pages.py`).
  - Applied the ISA-101.01 desktop typography scale (`14px` body, `13px` nav/table/code, `16px` KPI/`h2`, `20px` `h1`) and uniform `26px` `.kpi-chip` Light/Dark severity indicator pills (Dark `#FCA5A5`, `#FCD34D`, `#93C5FD`) in `src/open_smc2/html_dossier.py`.
  - Added canonical parity assertions in `tests/test_html_and_cli.py`.

## [0.5.5] - 2026-12-25

### Changed
- `OS5.7`: Optimized desktop/laptop screen space in `Compact` mode (`scripts/build_pages.py` and `src/open_smc2/html_dossier.py`):
  - Locked the outer Pages shell to `height: 100vh; overflow: hidden;` with `flex-shrink: 0` on `<header>` / `<footer>` and internal `#viewer` scrolling so the top `open-smc2` bar stays visible in `Compact` mode.
  - Collapsed `Compact` mode's 3-row stacked `.toolbar-bar` into a single `flex-wrap: nowrap` row matching `Classic` mode's height (~`44px`) at `1280px`–`1920px+`.
  - Hid the Compact sidebar's duplicate `Toggle Theme` button (`#theme-toggle`) when embedded (`window.parent !== window`), keeping it visible in standalone offline exports.
  - Uncapped `.main` width (`max-width: none; width: 100%;`) so Ladder and ST cards fill 100% of the available pane width on wide screens.

## [0.5.4] - 2026-12-25

### Fixed
- `OS5.6`: Deduplicate case-insensitive ZIP archive paths (`udts/<name>.udt` and `scl/<name>.scl`) in `build_tia_migration_zip_bytes()` (`src/open_smc2/tia_migration.py`) by appending `_2`, `_3`, ... on collision so `zipfile` never emits `UserWarning: Duplicate name`.

### Changed
- `OS5.6`: Mirror `open-awl` wide-monitor (`1920px+`) LAD SVG fill and `> 1600px` horizontal-scroll CSS in `src/open_smc2/ladder_svg.py` (`wide-svg` class when `width > 1600`) and `src/open_smc2/html_dossier.py` (`.ladder-lad`, `.ladder-lad.wide-svg`, `.ladder-fbd`).

## [0.5.3] - 2026-12-25

### Added
- `OS5.4`: Siemens TIA Portal migration kit (`src/open_smc2/tia_migration.py`: `SYSMAC_TO_TIA_TYPES`, `analyze_tia_migration()`, `render_tia_udt_scl()`, `render_tia_pou_scl()`, `render_tia_tag_table_csv()`, `render_tia_migration_markdown()`, `build_tia_migration_zip_bytes()`).
- Bilingual `TIA Migration` / `Migración TIA` dossier tab next to `PLCopen XML` with readiness KPIs, actionable Omron -> Siemens checklist (`MC_*`, EtherCAT/servo axes, `AT` I/O bindings, NA-HMI screens, tasks), and copyable `.scl` / `.udt` / `PLC_Tags.csv` previews (`src/open_smc2/html_dossier.py`).
- CLI subcommand `open-smc2 migrate-tia <file.smc2> -o <out.zip>` (`src/open_smc2/cli.py`).
- `tia_migration.zip` download in `web_ui.py` (`/api/download/tia_migration.zip`) and GitHub Pages (`#dl-tia-zip` in `scripts/build_pages.py`).
- Public re-exports in `open_smc2`: `analyze_tia_migration`, `build_tia_migration_zip_bytes`, `render_tia_migration_markdown`.

## [0.5.2] - 2026-12-25

### Added
- `OS5.3`: Offline export bundle builder (`src/open_smc2/bundle.py`: `build_export_bundle_bytes()`, `export_project_dir()`) producing `dossier.html`, `project.json`, `plcopen.xml`, `lint.sarif`, `lint.md`, `csv/{variables,xref,hardware}.csv`, `st/<pou>.st`, `svg/lad/*.svg`, `svg/fbd/*.svg`, and `svg/hmi/*.svg`.
- Air-gapped `127.0.0.1` localhost browser inspector (`src/open_smc2/web_ui.py`) using stdlib `http.server` with ISA-101 Light/Dark + EN/ES shell, Blob-URL `<iframe>` isolation, `POST /api/inspect`, and direct downloads for `dossier.html`, `project.json`, `plcopen.xml`, `lint.sarif`, and `export.zip`.
- CLI subcommands `open-smc2 export <file> -o <out_dir> [--lang en|es]`, `open-smc2 batch <folder> -o <out_dir> [--lang en|es]`, and `open-smc2 ui [--port 8765] [--no-browser]` (`src/open_smc2/cli.py`).
- GitHub Pages Row 2 `export.zip` (`#dl-bundle`) export button wired to Pyodide `build_export_bundle_bytes()` (`scripts/build_pages.py`).
- Public re-exports in `open_smc2`: `build_export_bundle_bytes`, `export_project_dir`.

### Changed
- `export_plcopen_xml()` (`src/open_smc2/plcopen.py`) now pretty-prints XML with `ET.indent(root, space="  ")` and uses `open_smc2.__version__` for `<fileHeader productVersion="...">`.

## [0.5.1] - 2026-12-25

### Added
- `OS5.2`: Clean-room IEC 61131-3 `LAD -> ST` translator (`src/open_smc2/st_export.py`: `render_rung_st()`, `render_pou_st()`) supporting series `AND`, parallel `OR` branches, `NOT` contacts, `R_TRIG`/`F_TRIG` edge detection helpers, normal/Set/Reset/negated coils, `IF <cond> THEN <BoxName>(...); END_IF;` calls, inline ST, and rung comment preservation.
- 3-way `LAD | FBD | ST` per-POU switcher in `.pou-head` (with syntax-highlighted `.st-card`, `Copy`, and primary blue `Download .st`) and 4-way `Default | All LAD | All FBD | All ST` (`Predeterminado | Todo LAD | Todo FBD | Todo ST`) tab-bar switcher in `src/open_smc2/html_dossier.py`.
- Dedicated `PLCopen XML` dossier tab (and Compact sidebar link) with scrollable `plcopen.xml` preview, `Copy`, and primary blue `Download` buttons (`src/open_smc2/html_dossier.py`).
- Public re-exports in `open_smc2`: `render_pou_st`, `render_rung_st`.

### Changed
- `export_plcopen_xml()` (`src/open_smc2/plcopen.py`) now emits translated IEC 61131-3 `<ST>` bodies via `render_pou_st(pou)` for Ladder POUs and uses `<resource name="Res0">` with `<task>`/`<pouInstance>` entries (falling back to a default `MainTask` at `T#20ms` when no tasks are defined) for OpenPLC Editor / Beremiz import compatibility.

## [0.5.0] - 2026-12-25

### Added
- `OS5.1`: Static PLC Linter engine (`src/open_smc2/linter.py`) implementing 6 clean-room Sysmac Studio rules (`OS001` duplicate normal output coil, `OS002` unused global variable, `OS003` unused local variable, `OS004` empty ladder rung / empty POU, `OS005` unresolved block call with IEC/Sysmac prefix exemptions, `OS006` unassigned Program POU when tasks exist).
- Export helpers: `render_lint_markdown()`, `render_lint_json()`, and `render_lint_sarif()` (valid SARIF 2.1.0 JSON matching `open-awl` / `open-zap` with sanitized relative URIs and `primaryLocationLineHash` fingerprints).
- CLI subcommand `open-smc2 lint <file> [--format md|json|sarif] [-o <out>] [--fail-on-error]` (`src/open_smc2/cli.py`).
- Dossier `Lint (N)` / `Diagnóstico (N)` tab with filterable severity pills (`ALL`, `ERROR`, `WARNING`, `INFO`), semantic ISA-101 KPI pills (`! N Errors`, `▲ N Warnings`, `◆ N Info`) in EN/ES, and Compact sidebar entry (`src/open_smc2/html_dossier.py`).
- GitHub Pages Row 2 `lint.sarif` (`#dl-sarif`) export button wired to Pyodide `render_lint_sarif(project)` (`scripts/build_pages.py`).
- Public re-exports in `open_smc2`: `LintFinding`, `lint_project`, `summarize_lint`, `render_lint_markdown`, `render_lint_json`, `render_lint_sarif`.

## [0.4.9] - 2026-12-25

### Changed
- `OS4.8`: Exact `open-awl` schematic SVG geometry & visual parity:
  - Replaced literal text LAD contacts with zero-gap `24px`-tall `2px` SVG `<line>` bars (plus diagonal NC slash and `#2563EB` `P`/`N` edge labels) flush with horizontal power wires (`src/open_smc2/ladder_svg.py`).
  - Upgraded Function/FB/gate/output borders to crisp `1.5px` dark slate (`#525D6B` light / `#98A2B3` dark) with `#E2E8F0` / `#333C48` shaded header bands, and colored LAD coil modifiers (`S`, `R`, `/`, `P`, `N`) inside curved `<path>` arcs in `#2563EB` (`#60A5FA` dark).
  - Baked a self-contained `44px` schematic header strip (`Rung N — <comment>` left + solid `#2563EB` `LAD` or `FBD` pill right) into every emitted SVG, removed the duplicate badge from `.rung-header`, and styled `.rung-body` with `--bg-surface` padding backdrop (`src/open_smc2/html_dossier.py`).
  - Omitted the extra collapsible `Ladder Logic` wrapper when a POU has a single section (`.ladder-section-flat`) and styled multi-section `<summary>` labels neutrally (`.section-summary-neutral`).
  - Synced Section 3 of `docs/design_guidelines.md` with the zero-gap wire, `1.5px #525D6B` box border, `#2563EB` coil modifier, and baked-in SVG banner rules.

## [0.4.8] - 2026-12-25

### Changed
- `OS4.7`: IEC 61131-3 LD/FBD graphic compliance & `open-awl` UI alignment:
  - LAD and FBD `fn`/`fb` boxes now use neutral ISA-101 slate borders (`var(--border)` / `#525D6B`), shaded header bands (`var(--bg-surface)` / `#E8EDF3`), optional instance name above FB boxes, and explicit `EN`/`ENO` pins aligned vertically with the horizontal power/signal wire (`src/open_smc2/ladder_svg.py`).
  - Replaced literal text `( )` / `(S)` / `(R)` / `(/)` coils in `_render_lad_svg()` with curved SVG `<path>` arcs and centered modifier labels (`S`, `R`, `/`, `P`, `N`), preserving `MIN_LAD_WIDTH = 760` and right-aligned trailing coils.
  - Updated FBD output assignment boxes (`=`, `S`, `R`, `/=`, `P`, `N`) to single-body rectangular boxes (removed top header band) with the tag name above, operator centered inside, and wire/inversion `<circle>` entering at the left-edge vertical midpoint.
  - Unified all static signal wires across both LAD and FBD to `var(--ink-secondary, #525D6B)`.
  - Moved the per-POU segmented `LAD | FBD` switcher right-aligned into `.pou-head` (removing the standalone `.ladder-toolbar` row) and kept it synced with the global `Default | All LAD | All FBD` switcher (`src/open_smc2/html_dossier.py`).
  - Styled `Download SVG` (rung & HMI) and `Download .st` as primary blue buttons (`btn-primary`) beside neutral outline `Copy SVG` / `Copy` buttons (`src/open_smc2/html_dossier.py`).
  - Styled active Instant Demo pills with `open-awl`'s soft ISA-101 tint (`var(--accent-active-bg)` / `var(--accent-active)`) in `scripts/build_pages.py`.

## [0.4.7] - 2026-12-25

### Added
- `OS4.6`: NA-HMI wireframe shape rendering (`Triangle`/`Arrow` `<polygon>`, `Ellipse`/`Circle` `<ellipse>`, `Line` `<line>`), suppression of uncaptioned `Rectangle`/`Container` labels, adaptive font sizing (`9.5px`/`11.0px`), and 2-line `<tspan>` word wrapping in `src/open_smc2/hmi_svg.py`.
- Per-screen `Copy SVG` and `Download SVG` buttons (EN/ES) inside `.hmi-screen-header` and scoped `.classic-tabs-right` (`Default | All LAD | All FBD`) switcher to the `POUs` tab in `src/open_smc2/html_dossier.py`.
- SHA-256 build hash cache busting (`?v=<hash>`, `cache: 'no-store'`) on `open_smc2_pkg.zip` and demo HTML loads in `scripts/build_pages.py`.

## [0.4.6] - 2026-12-25

### Changed
- `OS4.5`: Closed 6 remaining companion visual parity gaps against `open-awl` and `open-zap`:
  - Shaded ISA-101 rung card headers with live `LAD`/`FBD` mode badge plus per-rung `Copy SVG` and `Download SVG` buttons (EN/ES).
  - Right-aligned `Default | All LAD | All FBD` segmented switcher in `.classic-tabs` and clean `:focus-visible` tab focus styling.
  - Hid the redundant second `[All] [Programs] ...` filter bar in Classic mode.
  - Upgraded FBD SVG rendering (`src/open_smc2/ladder_svg.py`) to eliminate redundant 1-input `&` gates, draw IEC inversion bubbles (`<circle>`) for negated contacts, and render output coils as shaded-header IEC assignment boxes (`=`, `S`, `R`, `/=`, `P`, `N`) with variable labels above.
  - Opened ST POU source directly in a `.st-card` with stdlib keyword/comment/number highlighting and `Copy` / `Download .st` buttons.
  - Tightened the GitHub Pages outer `<footer>` to a single slim line at 1440px (wrapping only under `< 1100px`) with concise EN/ES trademark disclaimers.

## [0.4.5] - 2026-12-25

### Fixed
- `OS4.4`: Enforced consistent `MIN_LAD_WIDTH = 760` in `src/open_smc2/ladder_svg.py` so every rung's right power rail aligns vertically, and right-aligned trailing output coils near the right power rail.
- Hid duplicate inner dossier `.footer` when embedded inside an iframe (`window.parent !== window`) while preserving it for offline exported `.html` dossiers.
- Styled the GitHub Pages shell `<footer>` as a single slim flex bar (disclaimer left, companion links right).

## [0.4.4] - 2026-12-25

### Added
- `OS4.3`: Added bilingual (EN/ES) trademark and non-affiliation disclaimer to both the GitHub Pages shell footer (`scripts/build_pages.py`) and standalone exported HTML dossier footers (`src/open_smc2/html_dossier.py`).

## [0.4.3] - 2026-12-25

### Added
- `OS4.2`: Added browser-side `Semantic Diff (2 Files)` header button and collapsible `#diff-bar` drawer (`Before .smc2` / `After .smc2`, `Compare`, `Close`) powered by Pyodide `diff_projects` and `render_diff_html` with full EN/ES UI translations.
- Added Row 2 `plcopen.xml` (`#dl-plcopen`) export pill powered by `export_plcopen_xml` (downloads `<base>_plcopen.xml`).

## [0.4.2] - 2026-12-25

### Added
- `OS4.1`: NA-HMI screen geometry extraction (`HmiControl`, `HmiScreen` on `HmiInventory`), `<LocalisationResourcesModel>` GUID caption resolution, and `{"c": ...}` ARGB color decoding in `src/open_smc2/project.py`.
- Clean-room ISA-101 inline SVG wireframe renderer (`src/open_smc2/hmi_svg.py`: `render_hmi_screen_svg`) embedded in the `NA-HMI` dossier section with collapsible control/caption tables (EN + ES).
- Synthetic `MainScreen` (`1280x800`, 6 controls) added to the `Mixed + 3D` demo (`ServoStation_Demo`) in `scripts/build_pages.py`.

### Fixed
- Polished Classic layout gutters (`--bg-canvas`, `12px` padding, `1px solid var(--border)` rounded `6px` panes) for the `Block Explorer` + detail viewer split and active tab panels.

## [0.4.1] - 2026-12-25

### Fixed
- `OS3.6`: Matched `open-awl` / `open-zap` exact ISA-101 light/dark color tokens (`--bg-canvas`, `--bg-surface`, `--bg-elevated`, `--ink-primary`, `--ink-secondary`, `--accent-*`) and `light` default theme across both `scripts/build_pages.py` and `src/open_smc2/html_dossier.py`.
- Aligned Classic outer shell geometry (`49px` header bar with GitHub link and privacy pill, full-bleed single-row Row 2 utility bar, seamless full-bleed `#viewer` iframe) and Classic inner dossier geometry (single-row dossier header with compact KPI chips + global filter, flat underline tabs, edge-to-edge 2-pane `Block Explorer` + POU viewer).
- Translated `"lines"` to `"líneas"` in Spanish ST source disclosure headers.

## [0.4.0] - 2026-12-25

### Added
- `OS3.5`: True `Classic` (horizontal section tabs + 2-pane POU explorer, ISA-101 dark default) vs. `Compact` (vertical-scroll sidebar dossier) layout parity via `data-layout` and `postMessage` (`setDossierLayout`, `setDossierTheme`).
- Top-right `Toggle Theme` header control in the Pages shell with `localStorage` persistence (`open_smc2_theme`) pushed into `#viewer` on every iframe `load`.
- Pre-rendered Spanish built-in demos (`demos/st_only_es.html`, `demos/ld_only_es.html`, `demos/mixed_3d_es.html`) swapped automatically on `EN` / `ES` toggle.

### Fixed
- Widened `.search-input` (`min-width: 260px`) so filter placeholders are no longer clipped.

## [0.3.3] - 2026-12-25

### Fixed
- Prevented GitHub Pages iframe inception by rendering loaded dossiers from Blob URLs, synchronized outer dark theme state with dossier theme changes, and enabled live EN/ES re-rendering for loaded `.smc2` buffers.

## [0.3.2] - 2026-12-25

### Added
- `OS3.3`: Upgraded `scripts/build_pages.py` to sibling-parity layout with a live `Classic` / `Compact` layout switcher (`localStorage` key `open_smc2_layout`), live `EN / ES` UI translations, and 3 built-in clean-room synthetic demos (`demos/st_only.html`, `demos/ld_only.html`, `demos/mixed_3d.html`, plus `demo.html`).

## [0.3.1] - 2026-12-25

### Fixed
- Escaped JavaScript newline sequences in the GitHub Pages `runPythonAsync` payload strings in `scripts/build_pages.py`, restoring valid inline JavaScript, click-to-browse, and page buttons.

## [Unreleased]

### Added
- `OS0.2`: Initialized clean-room `open-smc2` repository with MIT license, `.gitignore`, `pyproject.toml` (Python 3.11+, stdlib-only), `src/open_smc2` package skeleton, smoke tests, GitHub Actions CI, GitHub Pages workflow, `README.md`, `TODO.md`, and `docs/SMC2_FORMAT.md`.

## [0.3.0] - 2026-12-25

### Added
- Wave 2: dual XML/NDJSON Ladder AST, LAD/FBD SVG viewer, multi-section POUs, Cross-Reference matrix, and lazy `smc2-3d-viewer` iframe `postMessage` integration.
- Wave 3: PLCopen TC6 XML 2.01 export, semantic two-archive diff, CSV exports, offline `--embed-3d` HTML dossiers, and NA-HMI inventory.
- Complete English/Spanish i18n parity, including dossier and semantic-diff UI translations.
- Release finishing sweep edge-case tests and bilingual documentation sync.

## [0.1.0] - 2026-12-25

### Added
- Wave 0 repository, format, and stdlib-only package bootstrap.
- Wave 1 archive reader, manifest/OEM parsing, CLI and JSON/HTML exports.
- Complete Spanish dossier UI translation with English fallback.
- Negative and malformed archive edge-case tests.
- Bilingual README documentation and architecture notes.
- Static GitHub Pages/Pyodide build with English/Spanish selection and clean-room companion links.
