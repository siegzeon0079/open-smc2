# Omron Sysmac Studio (`.smc2`) Programming Guide (`open-smc2`)

> **Scope:** Concise, source-verified guide to how `open-smc2` parses, lowers, lints, and visualizes NJ/NX Ladder, Structured Text (ST), inferred SFC/GRAFCET, Safety metadata (`SafetyInfo`), and NA-HMI projects. For container formats, decompression bounds, and decoded vs. undecoded boundaries, see [`SMC2_FORMAT.md`](SMC2_FORMAT.md). For pipeline layout, see [`architecture.md`](architecture.md). For visual tokens and layout rules, see [`design_guidelines.md`](design_guidelines.md).

---

## 1. NJ/NX Ladder (`LD` / `FBD`)

- **AST & Parser:** `src/open_smc2/ladder_ast.py` parses both XML and NDJSON ladder sections into `LadderRung`, `LadderBranch`, `LadderNode`, and `LadderPin` structures via `parse_ladder()` and `parse_pou_ladder()`.
- **SVG Rendering:** `src/open_smc2/ladder_svg.py` renders zero-gap IEC 61131-3:2013 `LAD` and `FBD` SVGs (`render_rung_svg()`, `render_section_svgs()`):
  - Sharp `rx="0"` rectangles for FB/FN/FBD/output boxes.
  - Uppercase `EN`/`ENO` pins and curved `<path>` coil arcs.
  - Dynamic box widths, column stride, and right-coil clearance for long pin pairs and tag names.
  - Embedded `<g class="svg-hdr">` headers cropped inline in the dossier viewer and retained for standalone SVG exports (`export.zip`).

## 2. Structured Text (`ST`)

- **Direct ST & `LAD -> ST` Lowering:** `src/open_smc2/st_export.py` provides `render_rung_st()` and `render_pou_st()` to deterministically lower ladder rungs to readable IEC 61131-3 ST.
- **3-Way Switcher:** Every POUs card in the dossier supports `LAD | FBD | ST` per-section switching plus a global `Default | All LAD | All FBD | All ST` toggle.
- **PLCopen TC6 XML v2.01:** `src/open_smc2/plcopen.py` (`export_plcopen_xml()`) emits OpenPLC/Beremiz-ready `<ST>` bodies inside `<resource>`, `<task>`, and `<pouInstance>` elements.
- **TIA Portal Migration:** `src/open_smc2/tia_migration.py` exports `.scl` / `.udt` files, `PLC_Tags.csv`, and `MIGRATION_GUIDE.md` in `tia_migration.zip`.

## 3. Inferred SFC / GRAFCET

- **Renderer:** `src/open_smc2/sfc_svg.py` conditionally detects state-machine / step-transition patterns in POU logic and renders bilingual (`EN`/`ES`) inferred SFC/GRAFCET SVG diagrams directly in the HTML dossier.
- **Boundary:** Inferred SFC diagrams visualize detected step/transition flow and are clearly labeled as inferred rather than native Sysmac SFC source.

## 4. Safety (`SafetyInfo` Metadata-Only)

- **Detection:** `src/open_smc2/project.py` identifies NX-SL5x00 safety controller metadata (`SafetyInfo`) and handles nested `PK\x03\x04` ZIP `.xml` members defensively using the bounds in `src/open_smc2/limits.py`.
- **Surfacing:** The Hardware tab renders a dedicated metadata-only Safety card when `SafetyInfo` is present.
- **Boundary:** Signed/binary safety payloads are **never** decoded, modified, or executed. Safety logic must always be reviewed in official Sysmac Studio software.

## 5. NA-HMI Conventions & SVG Wireframes

- **Inventory & Bindings:** `src/open_smc2/project.py` extracts `HmiInventory`, `HmiScreen`, `HmiControl`, `HmiEvent`, `HmiAction`, and `HmiAnimation`:
  - Control bindings (`Expression`, `Variable.Name`, flattened `IagControls[]`).
  - Dual color shapes (`{c: int32}` legacy and WPF `{A,R,G,B}`).
  - Visual-page filtering (`_is_visual_screen()`), `RotationAngle`, and explicit width/height flags (`has_explicit_width`, `has_explicit_height`).
  - `LocalisationResourcesModel` lookup with `UUID_RE` / `is_uuid()`.
  - Read-only HTML-escaped VB.NET code-behind (`<CodeEditorModel><Text>` -> `vb_sources`).
  - Alarm groups (`alarm_groups`), recipes (`recipes`), and data logging sets (`data_sets`) surfaced in conditional collapsible EN/ES summary tables.
- **Inline SVG Wireframes:** `src/open_smc2/hmi_svg.py` (`render_hmi_screen_svg(screen, *, max_controls=1500)`) renders responsive ISA-101.01 previews:
  - Preserves `1px` hairlines on `Rectangle` and `Line` elements (never inflates thin grid lines).
  - Unstyled `Label` controls render with transparent fill and no border.
  - Distinct subtle shapes for `MomentaryButton`, `Button`, `DataEdit`, `DataDisplay`, and `Lamp`.
  - Orthogonal rotations (`abs((angle % 180) - 90) < 1.0`) use center-preserving swapped bounds and rotated `<text>`.
  - Raw UUID captions are suppressed from visible `<text>` and preserved in rich `<title>` tooltips alongside bindings, rotation, events, and animations.
  - Embedded conditionally inside `.hmi-svg-wrap` only when `screen.controls` is non-empty.

## 6. Static PLC Linter (`OS001`–`OS006`)

- `src/open_smc2/linter.py` runs read-only checks (`OS001`–`OS006`) with CLI export in Markdown, JSON, and SARIF 2.1.0 (`open-smc2 lint --format sarif -o lint.sarif --fail-on-error`).
