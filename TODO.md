# open-smc2 TODO

Roadmap for the clean-room, stdlib-only `.smc2` offline inspector.

> **Note:** A rolling-parity freeze applies after `v0.3.0`.

## OS0 — Repository & Format Bootstrap
- [x] `OS0.1` — Document initial `.smc2` format findings (`docs/SMC2_FORMAT.md`)
- [x] `OS0.2` — Initialize `open-smc2` repository, Python 3.11+ package skeleton, CI, and Pages workflow

## OS1 — Core Reader & Documentation
- [x] `OS1.1` — Archive / container reader and manifest extraction
- [x] `OS1.2` — CLI inspection commands and structured JSON output
- [x] `OS1.3` — Complete Wave 1 finishing sweep: Spanish i18n, edge-case tests, bilingual docs, and release v0.1.0

## OS2 — Symbols, POUs & Structure
- [x] `OS2.1` — Dual XML/NDJSON Ladder AST, LAD/FBD SVG renderer, and multi-section POUs
- [x] `OS2.2` — Cross-Reference matrix and lazy 3D viewer postMessage bridge

## OS3 — Static Site & Parity Release
- [ ] `OS3.1` — Static site builder (`scripts/build_pages.py`) for GitHub Pages
- [ ] `OS3.2` — Rolling-parity verification and `v0.3.0` release freeze
