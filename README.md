# open-smc2

Clean-room, Python 3.11+ stdlib-only offline inspector for Omron Sysmac Studio (`.smc2`) projects.

Live GitHub Pages: https://siegzeon0079.github.io/open-smc2/

## Installation

```bash
pip install -e .
```

## CLI

```bash
open-smc2 inspect path/to/project.smc2
open-smc2 inspect path/to/project.smc2 --html dossier.html --lang es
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
