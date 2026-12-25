# open-smc2

Inspector limpio y offline, basado únicamente en la biblioteca estándar de Python 3.11+, para proyectos Omron Sysmac Studio (`.smc2`).

GitHub Pages en vivo: https://siegzeon0079.github.io/open-smc2/

## Instalación

```bash
pip install -e .
```

## CLI

```bash
open-smc2 inspect ruta/al/proyecto.smc2
open-smc2 inspect ruta/al/proyecto.smc2 --html dossier.html --lang es
```

## API de Python

```python
from open_smc2 import load_smc2, render_html_dossier

project = load_smc2("proyecto.smc2")
html = render_html_dossier(project, lang="es")
```

## Documentación

- [`docs/SMC2_FORMAT.md`](docs/SMC2_FORMAT.md)
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)
- [README en inglés](README.md)

## MIT de sala limpia y proyectos relacionados

Este proyecto usa una licencia MIT de sala limpia, con fixtures sintéticos y observaciones independientes del formato; no incluye código propietario ni datos de clientes o proyectos. Proyectos hermanos de sala limpia:

- [open-zap](https://github.com/siegzeon0079/open-zap)
- [open-awl](https://github.com/siegzeon0079/open-awl)
- [smc2-3d-viewer](https://github.com/siegzeon0079/smc2-3d-viewer)

Licencia MIT: [`LICENSE`](LICENSE).
