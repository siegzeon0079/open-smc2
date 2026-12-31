# open-smc2

> [!WARNING]
> **Desarrollo inicial (0.x):** Este proyecto es anterior a la versión 1.0; las interfaces y los formatos de salida pueden cambiar. Verifique los resultados y artefactos generados antes de utilizarlos en flujos de trabajo de ingeniería.

Inspector limpio y offline, basado únicamente en la biblioteca estándar de Python 3.11+, para proyectos Omron Sysmac Studio (`.smc2`).

GitHub Pages en vivo: https://siegzeon0079.github.io/open-smc2/

![Dossier ISA-101.01 de open-smc2 mostrando lógica ladder de ConveyorLatch_LD en modo claro](docs/assets/isa101_web_ui.png)

| Vista previa SVG NA-HMI integrada (claro) | Hardware, servos EtherCAT y ejes (oscuro) |
| --- | --- |
| ![Vista previa SVG NA-HMI de open-smc2 para NA5_Recipes_Demo](docs/assets/isa101_nahmi_preview.png) | ![Inventario de hardware en modo oscuro de open-smc2 mostrando dispositivos, servos EtherCAT y ejes](docs/assets/isa101_hardware_dark.png) |

## Funciones (`v0.12.4`)

- **SemVer 2.0.0 estricto y cero dependencias:** Python 3.11+ puro de biblioteca estándar con paridad de CLI para `--version` / `-V` (`python3 -m open_smc2 --version`).
- **Shell unificado de GitHub Pages `v0.10.0` y 5 demos instantáneas bilingües (`EN`/`ES`):** Incluye el menú desplegable `Demos`, zona de carga centrada y menú desplegable `Export` que se restablece al cambiar, con 5 demos instantáneas sintéticas y limpias integradas en inglés y español: **`ST Only`**, **`LD Only`**, **`Mixed + 3D`**, **`NA5 HMI & Recipes`** y **`Pick & Place (2-Axis + 3D)`**.
- **Visualizadores IEC 61131-3:2013 e ISA-101.01:** Paletas claro/oscuro, diseños `Classic | Compact`, tablas de datos estandarizadas de la sección 3e e insignias integradas en modo oscuro, cuadros de lógica nítidos `rx="0"`, `EN`/`ENO` en mayúsculas, visor SVG `LAD | FBD | ST` sin espacios con selector global `Default | All LAD | All FBD | All ST`, renderizado SVG bilingüe de SFC inferido, acción única **`Copy PNG`** (HiDPI `2×`) y paquetes SVG completos `export.zip`.
- **Inventario de hardware, movimiento y seguridad (sección 3g / IEC 62714):** Tarjeta única **Hardware** sin relleno con tablas apiladas `DEVICES & MODULES`, `ETHERCAT SERVOS` y `MOTION AXES`, insignias neutrales `CATEGORY` (`DEVICE`, `SERVO`, `AXIS`), barra de filtros, exportación `hardware.csv` e inventario de metadatos `SafetyInfo` NX-SL5x00 con detección defensiva de `.xml` en ZIP anidado `PK\x03\x04` (nunca decodifica cargas útiles de seguridad firmadas/binarias).
- **PLCopen TC6 XML v2.01 y migración entre fabricantes:** Pestaña dedicada `PLCopen XML` (cuerpos `<ST>` compatibles con OpenPLC/Beremiz, `<resource>`, `<task>`, `<pouInstance>`) y kit bilingüe `TIA Migration` (`tia_migration.py`, `open-smc2 migrate-tia`, `tia_migration.zip` que genera `.scl`, `.udt`, `PLC_Tags.csv` y `MIGRATION_GUIDE.md`).
- **Paquete offline, procesamiento por lotes e interfaz aislada:** Paquete `export.zip` (`open-smc2 export` y píldora Pages `#dl-bundle`), procesamiento recursivo `open-smc2 batch` e inspector de navegador local en `127.0.0.1` (`open-smc2 ui`).
- **Analizador estático PLC (`OS001`–`OS006`):** `open-smc2 lint [--format md|json|sarif] [--fail-on-error]`, pestaña `Lint` del dossier, indicadores KPI semánticos `! Errors / ▲ Warnings / ◆ Info` y exportación `lint.sarif` en Pages.
- **Inventario profundo NA-HMI, wireframes y compatibilidad bilingüe `EN`/`ES`:** Inventario NA-HMI y wireframes SVG de pantallas ISA-101.01 (`hmi_svg.py`) con `Copy PNG`, enlaces completos de controles (`Expression`, `Variable.Name`, `IagControls[]`), `Events[]`/`Actions[]`, `Animations[]`, decodificación dual de colores `{c}` / `{A,R,G,B}`, extracción de código fuente VB.NET `<CodeEditorModel>`, filtrado de páginas visuales, `RotationAngle`, búsqueda reforzada de `LocalisationResourcesModel`, i18n completa de interfaz `EN`/`ES`, `Semantic Diff` de 2 archivos en el navegador, exportaciones CSV (`--csv-dir`), puente diferido `smc2-3d-viewer` (`--embed-3d`) y aplicación GitHub Pages Pyodide con caché invalidada por SHA-256.
- Especificación visual complementaria en [`docs/design_guidelines.md`](docs/design_guidelines.md) (estándares ISA-101.01, IEC 61131-3:2013 e IEC 62714).

## Política de paridad continua

La documentación y la paridad de funciones se mantienen de forma continua a medida que avanzan los hitos compartidos entre `open-smc2`, `open-awl` y `open-zap`.

## Instalación

```bash
pip install -e .
```

## CLI

```bash
python3 -m open_smc2 --version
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

- Pruebas paralelas del corpus local: `python scripts/test_samples.py` (con `-j`/`--workers`; `Samples/` es solo local y está en `.gitignore`).
- [`docs/SMC2_FORMAT.md`](docs/SMC2_FORMAT.md)
- [`docs/SMC2_PROGRAMMING_GUIDE.md`](docs/SMC2_PROGRAMMING_GUIDE.md)
- [`docs/architecture.md`](docs/architecture.md)
- [`docs/design_guidelines.md`](docs/design_guidelines.md)
- [README en inglés](README.md)

## Avisos y descargos de responsabilidad

### Marcas registradas y ausencia de afiliación

`open-smc2` es un proyecto independiente de código abierto y desarrollo limpio (*clean-room*); **no está afiliado, respaldado ni patrocinado por OMRON Corporation, Siemens AG ni PLCopen**.

OMRON y Sysmac Studio son marcas registradas de OMRON Corporation. Siemens, SIMATIC, STEP 7, TIA Portal y SINAMICS son marcas registradas de Siemens AG. PLCopen es una marca registrada de PLCopen.

### Ingeniería y seguridad industrial

`open-smc2` es una herramienta de solo lectura para inspección, documentación, análisis estático y asistencia de migración offline, ofrecida **«TAL CUAL», sin garantías de ningún tipo**, bajo la [Licencia MIT](LICENSE). **No está certificada para seguridad**; toda lógica PLC, parámetros de movimiento y configuración de hardware deben verificarse con el software oficial de ingeniería del fabricante antes de la puesta en servicio en maquinaria industrial activa.

### Aviso de desarrollo limpio y privacidad

`open-smc2` es software MIT de desarrollo limpio (*clean-room*), creado a partir de fixtures sintéticos y observaciones independientes del formato, sin telemetría, sin dependencias externas de Python en tiempo de ejecución y sin binarios de fabricantes ni archivos propietarios en el repositorio. La CLI funciona sin conexión. En la aplicación web de GitHub Pages, todo el análisis de archivos se ejecuta al 100 % en el navegador mediante WebAssembly (Pyodide); los archivos seleccionados no se cargan en un servidor del proyecto.

### Desarrollo asistido por IA

`open-smc2` fue diseñado, implementado, probado y documentado con asistencia de herramientas de ingeniería de software basadas en IA, bajo dirección, revisión y verificación humanas.

## Ecosistema hermano

| Repositorio | Plataforma de destino | Formatos |
| :--- | :--- | :--- |
| **[open-smc2](https://github.com/siegzeon0079/open-smc2)** | **Omron Sysmac Studio** | **`.smc2`** |
| **[open-awl](https://github.com/siegzeon0079/open-awl)** | Siemens STEP 7 (Classic) | `.s7p`, `.zip` |
| **[open-zap](https://github.com/siegzeon0079/open-zap)** | Siemens TIA Portal | `.zap*`, `.ap*` |
| **[open-ab](https://github.com/siegzeon0079/open-ab)** | Rockwell / Allen-Bradley (Studio 5000, RSLogix 500, CCW, PanelView, PowerFlex) | `.ACD`, `.L5X`, `.L5K`, `.RSS`, `.ccwarc`, `.apa`, `.csf`, `.iuux` |
| **[open-loguito](https://github.com/siegzeon0079/open-loguito)** | Siemens LOGO!Soft Comfort | `.lsc`, `.lld`, `.lma`, `.lnp`, `.mnp`, `.zip` |

Licencia MIT: [`LICENSE`](LICENSE).
