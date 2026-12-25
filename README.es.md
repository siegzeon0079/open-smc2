# open-smc2

Inspector limpio y offline, basado únicamente en la biblioteca estándar de Python 3.11+, para proyectos Omron Sysmac Studio (`.smc2`).

GitHub Pages en vivo: https://siegzeon0079.github.io/open-smc2/

## Funciones de v0.3.0

- AST de escalera dual XML/NDJSON y visualización SVG LAD/FBD.
- Matriz de referencias cruzadas (XRef).
- Integración diferida de `smc2-3d-viewer` mediante `<iframe>` y el puente `postMessage`; `--embed-3d` genera un dossier HTML aislado.
- Exportación PLCopen TC6 XML 2.01.
- Diferencia semántica de dos archivos con `open-smc2 diff`.
- Exportaciones CSV con `--csv-dir`.
- Inventario NA-HMI.

## Política de mantenimiento por paridad

v0.3.0 es la versión base completa. La documentación y la paridad se mantienen de forma continua y se actualizan únicamente cuando se incorporan funciones principales importantes en `open-awl` o `open-zap`; las versiones de corrección rutinarias no requieren barrido de paridad.

## Instalación

```bash
pip install -e .
```

## CLI

```bash
open-smc2 inspect ruta/al/proyecto.smc2
open-smc2 inspect ruta/al/proyecto.smc2 --html dossier.html --lang es
open-smc2 diff antes.smc2 despues.smc2 --html diff.html
open-smc2 inspect ruta/al/proyecto.smc2 --html dossier.html --embed-3d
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
