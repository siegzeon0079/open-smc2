# open-smc2

Clean-room, Python 3.11+ stdlib-only offline inspector for Omron Sysmac Studio (`.smc2`) projects.

Live GitHub Pages: https://siegzeon0079.github.io/open-smc2/

## v0.3.0 features

- Dual XML/NDJSON Ladder AST and LAD/FBD SVG viewing.
- Cross-Reference (XRef) symbol matrix.
- Lazy `smc2-3d-viewer` 3D `<iframe>` integration using the `postMessage` bridge; `--embed-3d` produces an air-gapped HTML dossier.
- PLCopen TC6 XML 2.01 export.
- Semantic diff for two archives with `open-smc2 diff`.
- CSV exports with `--csv-dir`.
- NA-HMI inventory.

## Rolling-parity policy

v0.3.0 is the baseline feature-complete release. Documentation and feature parity are maintained on a rolling basis and updated only when major sibling features land in `open-awl` or `open-zap`; routine patch releases do not trigger a parity sweep.

## Installation

```bash
pip install -e .
```

## CLI

```bash
open-smc2 inspect path/to/project.smc2
open-smc2 inspect path/to/project.smc2 --html dossier.html --lang es
open-smc2 diff before.smc2 after.smc2 --html diff.html
open-smc2 inspect path/to/project.smc2 --html dossier.html --embed-3d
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
- [Spanish README](README.es.md)

## Clean-room and companions

This project is MIT clean-room software built from synthetic fixtures and independent format observations, with no proprietary source or customer/project data. Companion clean-room projects:

- [open-zap](https://github.com/siegzeon0079/open-zap)
- [open-awl](https://github.com/siegzeon0079/open-awl)
- [smc2-3d-viewer](https://github.com/siegzeon0079/smc2-3d-viewer)

MIT license: [`LICENSE`](LICENSE).
