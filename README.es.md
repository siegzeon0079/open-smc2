# open-smc2

Inspector limpio y offline, basado únicamente en la biblioteca estándar de Python 3.11+, para proyectos Omron Sysmac Studio (`.smc2`).

GitHub Pages en vivo: https://siegzeon0079.github.io/open-smc2/

![Dossier ISA-101.01 de open-smc2 mostrando lógica ladder de ConveyorLatch_LD en modo claro](docs/assets/isa101_web_ui.png)

| Vista Previa SVG NA-HMI Integrada (Claro) | Hardware, Servos EtherCAT y Ejes (Oscuro) |
| --- | --- |
| ![Vista previa SVG NA-HMI de open-smc2 para NA5_Recipes_Demo](docs/assets/isa101_nahmi_preview.png) | ![Inventario de Hardware en modo oscuro de open-smc2 mostrando dispositivos, servos EtherCAT y ejes](docs/assets/isa101_hardware_dark.png) |

## Funciones de v0.5.3

- Visor SVG ISA-101 Claro/Oscuro e IEC 61131-3 `LAD | FBD | ST` sin espacios en blanco (arcos `<path>` curvos para bobinas, bloques `EN`/`ENO` con encabezado sombreado, encabezados esquemáticos integrados, `Copiar SVG` / `Descargar SVG`, selector global `Predeterminado | Todo LAD | Todo FBD | Todo ST`), renderizado SVG bilingüe de SFC inferido y traductor `LAD -> ST` (`st_export.py`) con tarjetas ST abiertas con resaltado de sintaxis (`Copiar` / `Descargar .st`).
- Inventario de seguridad NX-SL5x00 solo de metadatos (`SafetyInfo`) y detección defensiva de `.xml` con ZIP anidado `PK\x03\x04` (sin decodificar ni ejecutar cargas útiles binarias/firmadas de seguridad).
- Kit de migración a Siemens TIA Portal (`tia_migration.py`): pestaña bilingüe `Migración TIA` en el dossier, `open-smc2 migrate-tia` y botón `tia_migration.zip` en Pages que genera `.scl`, `.udt`, `PLC_Tags.csv` y `MIGRATION_GUIDE.md`.
- Paquete offline `export.zip` (`open-smc2 export` y botón `#dl-bundle` en Pages), conversión recursiva de directorios `open-smc2 batch` e inspector web local aislado en `127.0.0.1` (`open-smc2 ui`).
- Pestaña dedicada `PLCopen XML` en el dossier respaldada por exportación `PLCopen TC6 XML 2.01` con formato legible y compatible con OpenPLC/Beremiz (cuerpos `<ST>` mediante `render_pou_st()`, `<resource name="Res0">`, `<task>` / `<pouInstance>` con `MainTask` predeterminada a `T#20ms`).
- Analizador estático PLC (`OS001`–`OS006`) con `open-smc2 lint [--format md|json|sarif] [--fail-on-error]`, pestaña `Diagnóstico` en el dossier, indicadores KPI semánticos (`! Errores / ▲ Advertencias / ◆ Info`) y exportación `lint.sarif` en Pages.
- Inventario profundo NA-HMI y bocetos de pantalla SVG ISA-101 integrados (`hmi_svg.py`) con `Copiar SVG` / `Descargar SVG`, enlaces de controles (`Expression`, `Variable.Name`, `IagControls[]`), `Events[]`/`Actions[]`, `Animations[]`, decodificación dual de color `{c}` / `{A,R,G,B}`, extracción de código VB.NET `<CodeEditorModel>`, filtrado de páginas visuales, `RotationAngle` y búsqueda reforzada en `LocalisationResourcesModel`.
- `Diferencia semántica` de 2 archivos en el navegador, exportaciones CSV (`--csv-dir`), puente diferido `smc2-3d-viewer` (`--embed-3d`) y aplicación Pyodide de GitHub Pages con invalidación de caché SHA-256.
- Especificación visual compartida en [`docs/design_guidelines.md`](docs/design_guidelines.md) (estándar ISA-101 e IEC 61131-3).

## Política de mantenimiento por paridad

La documentación y la paridad de funciones se mantienen de forma continua a medida que avanzan los hitos compartidos entre `open-smc2`, `open-awl` y `open-zap`.

## Instalación

```bash
pip install -e .
```

## CLI

```bash
open-smc2 inspect ruta/al/proyecto.smc2
open-smc2 inspect ruta/al/proyecto.smc2 --html dossier.html --lang es
open-smc2 diff antes.smc2 despues.smc2 --html diff.html
open-smc2 lint ruta/al/proyecto.smc2 --format sarif -o lint.sarif --fail-on-error
open-smc2 export ruta/al/proyecto.smc2 -o out_bundle
open-smc2 batch ruta/a/archivos -o out_batch
open-smc2 migrate-tia ruta/al/proyecto.smc2 -o tia_migration.zip
open-smc2 ui --port 8765
open-smc2 inspect ruta/al/proyecto.smc2 --html dossier.html --embed-3d viewer.html
```

## API de Python

```python
from open_smc2 import load_smc2, render_html_dossier

project = load_smc2("proyecto.smc2")
html = render_html_dossier(project, lang="es")
```

## Documentación

- Pruebas paralelas de corpus local: `python scripts/test_samples.py` (con `-j`/`--workers`; `Samples/` es solo local y está en `.gitignore`).
- [`docs/SMC2_FORMAT.md`](docs/SMC2_FORMAT.md)
- [`docs/SMC2_PROGRAMMING_GUIDE.md`](docs/SMC2_PROGRAMMING_GUIDE.md)
- [`docs/architecture.md`](docs/architecture.md)
- [`docs/design_guidelines.md`](docs/design_guidelines.md)
- [README en inglés](README.md)

## Ecosistema Hermano

| Repositorio | Plataforma Destino | Formatos |
| :--- | :--- | :--- |
| **[open-smc2](https://github.com/siegzeon0079/open-smc2)** | **Omron Sysmac Studio** | **`.smc2`** |
| **[open-awl](https://github.com/siegzeon0079/open-awl)** | Siemens STEP 7 (Classic) | `.s7p`, `.zip` |
| **[open-zap](https://github.com/siegzeon0079/open-zap)** | Siemens TIA Portal | `.zap*`, `.ap*` |
| **[open-ab](https://github.com/siegzeon0079/open-ab)** | Rockwell / Allen-Bradley (Studio 5000, RSLogix 500, CCW, PanelView, PowerFlex) | `.ACD`, `.L5X`, `.L5K`, `.RSS`, `.ccwarc`, `.apa`, `.csf`, `.iuux` |
| **[open-loguito](https://github.com/siegzeon0079/open-loguito)** | Siemens LOGO!Soft Comfort | `.lsc`, `.lld`, `.lma`, `.lnp`, `.mnp`, `.zip` |

Licencia MIT: [`LICENSE`](LICENSE).
