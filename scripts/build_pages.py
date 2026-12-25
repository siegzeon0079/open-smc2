"""Build the static GitHub Pages Pyodide web app for open-smc2."""

from __future__ import annotations

import argparse
import json
import sys
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
PKG_DIR = SRC_DIR / "open_smc2"

if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from open_smc2 import (  # noqa: E402
    AxisInfo,
    DataTypeInfo,
    DeviceInfo,
    HmiInventory,
    LadderSection,
    PouInfo,
    Scene3DInfo,
    ServoInfo,
    Smc2Project,
    TaskInfo,
    VariableInfo,
    render_html_dossier,
)


def _build_demo_project() -> Smc2Project:
    """Return a clean-room synthetic Smc2Project for the instant demo dossier."""
    demo_ndjson = "\n".join(
        [
            json.dumps(
                {
                    "CLs": [
                        {"__type": "LD", "Var": "StartButton", "X": 0, "Y": 0},
                        {"__type": "LD", "Var": "CycleReady", "X": 1, "Y": 0},
                        {
                            "__type": "FB",
                            "Name": "ScaleSetpoint",
                            "X": 2,
                            "Y": 0,
                            "In": [{"__type": "PF", "Arg": "EN"}],
                            "Out": [{"__type": "PF", "Arg": "ENO"}],
                        },
                        {"__type": "ST", "Var": "ConveyorRun", "X": 3, "Y": 0},
                    ],
                    "VLs": [],
                    "CMT": "Start conveyor when cycle ready",
                }
            ),
            json.dumps(
                {
                    "CLs": [
                        {"__type": "LD", "Var": "StartLatch", "X": 0, "Y": 0, "Not": True},
                        {"__type": "ST", "Var": "ConveyorRun", "X": 1, "Y": 0, "RS": True},
                    ],
                    "VLs": [],
                    "CMT": "Reset conveyor output",
                }
            ),
        ]
    )
    return Smc2Project(
        solution_name="ServoStation_Demo",
        solution_id="00000000-0000-0000-0000-000000000001",
        controller_model="NX1P2-1040DT1",
        firmware_version="1.60",
        features=["V102Project", "SetUnit NX1P2-1040DT1 Ver. 1.60"],
        devices=[
            DeviceInfo(
                name="Controller_0",
                entity_id="00000000-0000-0000-0000-000000000010",
                device_type="Device",
                subtype="NX1P2",
            )
        ],
        programs=[
            PouInfo(
                name="MainProgram",
                entity_id="00000000-0000-0000-0000-000000000020",
                kind="Program",
                language="LAD",
                ladder_format="ndjson",
                rung_count=2,
                raw_ladder_payload=demo_ndjson,
                sections=[
                    LadderSection(
                        name="MainSection",
                        entity_id="00000000-0000-0000-0000-000000000021",
                        ladder_format="ndjson",
                        rung_count=2,
                        raw_payload=demo_ndjson,
                    )
                ],
                variables=[
                    VariableInfo(
                        name="StartLatch",
                        data_type="BOOL",
                        group="VAR",
                        comment="Cycle start latch",
                        source_format="slwd",
                    ),
                    VariableInfo(
                        name="CycleReady",
                        data_type="BOOL",
                        group="VAR",
                        initial_value="FALSE",
                        comment="Axis homed and ready",
                        source_format="slwd",
                    ),
                ],
            )
        ],
        function_blocks=[
            PouInfo(
                name="ScaleSetpoint",
                entity_id="00000000-0000-0000-0000-000000000030",
                kind="FunctionBlock",
                language="ST",
                st_source=(
                    "IF Enable THEN\n"
                    "    ScaledOut := RawIn * Gain;\n"
                    "ELSE\n"
                    "    ScaledOut := 0.0;\n"
                    "END_IF;\n"
                ),
                variables=[
                    VariableInfo(name="Enable", data_type="BOOL", group="VAR_INPUT", source_format="slwd"),
                    VariableInfo(name="RawIn", data_type="REAL", group="VAR_INPUT", source_format="slwd"),
                    VariableInfo(name="Gain", data_type="REAL", group="VAR_INPUT", initial_value="1.0", source_format="slwd"),
                    VariableInfo(name="ScaledOut", data_type="REAL", group="VAR_OUTPUT", source_format="slwd"),
                ],
            )
        ],
        functions=[],
        global_variables=[
            VariableInfo(
                name="StartButton",
                data_type="BOOL",
                group="VAR_GLOBAL",
                address="%I0.0",
                comment="Operator start pushbutton",
                source_format="slwd",
            ),
            VariableInfo(
                name="ConveyorRun",
                data_type="BOOL",
                group="VAR_GLOBAL",
                address="%Q0.0",
                comment="Conveyor drive run output",
                source_format="slwd",
            ),
            VariableInfo(
                name="_SystemClock",
                data_type="BOOL",
                group="VAR_GLOBAL",
                is_controller_var=True,
                comment="Built-in system flag",
                source_format="xml",
            ),
        ],
        data_types=[
            DataTypeInfo(
                name="AxisRecipe",
                base_type="STRUCT",
                is_controller_defined=False,
                comment="Motion recipe parameters",
                members=[
                    DataTypeInfo(name="TargetPos", base_type="LREAL", initial_value="100.0"),
                    DataTypeInfo(name="Velocity", base_type="LREAL", initial_value="250.0"),
                ],
            ),
            DataTypeInfo(
                name="_sSYSTEM_TIME",
                base_type="STRUCT",
                is_controller_defined=True,
                comment="Built-in controller type",
            ),
        ],
        axes=[
            AxisInfo(
                name="Axis000",
                entity_id="00000000-0000-0000-0000-000000000060",
                sections=["NexAxisGeneralSetting", "NexAxisDynamics"],
                details={"NexAxisDynamics.MaxVelocity": "1000"},
            )
        ],
        servos=[
            ServoInfo(
                device_name="ServoDrive_0",
                model="R88D-1SN01H-ECT",
                type_name="R88D-1SN01H-ECT",
                family="1S",
                firmware="2.00",
                vendor_id="131",
                product_code="10",
                revision="1",
                address="1001",
            )
        ],
        tasks=[
            TaskInfo(
                name="PrimaryTask",
                entity_id="00000000-0000-0000-0000-000000000070",
                programs=["MainProgram"],
                details={"Period": "2000"},
            )
        ],
        hmi=HmiInventory(
            present=True,
            devices=["NA5_Demo"],
            graphical_pages=["MainScreen", "AlarmScreen"],
            vb_pages=["PageEvents"],
            alarms_count=1,
            recipes_count=1,
            data_logs_count=0,
            xaml_count=2,
            asset_count=4,
        ),
        scene_3d=Scene3DInfo(
            present=True,
            obj_count=3,
            mtl_count=2,
            extobj_count=0,
            hulobj_count=1,
            axis_names=["Axis000"],
        ),
        entities_count=14,
        warnings=[],
    )


def _package_wheel_zip(out_zip: Path) -> None:
    """Bundle src/open_smc2/*.py into a pure-Python zip importable by Pyodide."""
    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for py_file in sorted(PKG_DIR.glob("*.py")):
            arcname = f"open_smc2/{py_file.name}"
            zf.write(py_file, arcname=arcname)


_INDEX_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>open-smc2 — Client-Side .smc2 Inspector</title>
<style>
  :root {
    --bg: #f3f4f6;
    --surface: #ffffff;
    --border: #d0d5dd;
    --text: #1f242c;
    --muted: #5a6472;
    --accent: #2c5282;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    background: var(--bg);
    color: var(--text);
    display: flex;
    flex-direction: column;
    min-height: 100vh;
  }
  header {
    background: var(--surface);
    border-bottom: 1px solid var(--border);
    padding: 12px 20px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 10px;
  }
  .title { font-weight: 700; font-size: 16px; }
  .subtitle { font-size: 12.5px; color: var(--muted); }
  .actions { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }
  .btn, .link-btn {
    border: 1px solid var(--border);
    background: var(--surface);
    color: var(--text);
    padding: 6px 12px;
    border-radius: 5px;
    cursor: pointer;
    font-size: 13px;
    text-decoration: none;
    font-weight: 500;
  }
  .btn-primary { background: var(--accent); color: #fff; border-color: var(--accent); }
  .btn:disabled { opacity: 0.5; cursor: not-allowed; }
  .lang-toggle { display: inline-flex; }
  .lang-toggle .btn { border-radius: 0; }
  .lang-toggle .btn:first-child { border-radius: 5px 0 0 5px; }
  .lang-toggle .btn:last-child { border-radius: 0 5px 5px 0; }
  .lang-toggle .active { background: var(--accent); color: #fff; border-color: var(--accent); }
  footer { padding: 8px 20px; color: var(--muted); font-size: 11px; text-align: center; }
  footer a { color: var(--muted); }
  .container { padding: 16px 20px; flex: 1; display: flex; flex-direction: column; gap: 12px; }
  .dropzone {
    border: 2px dashed var(--border);
    border-radius: 8px;
    background: var(--surface);
    padding: 28px 20px;
    text-align: center;
    cursor: pointer;
    transition: border-color 0.15s;
  }
  .dropzone.dragover { border-color: var(--accent); }
  .status { font-size: 13px; color: var(--muted); }
  #viewer {
    flex: 1;
    width: 100%;
    min-height: 70vh;
    border: 1px solid var(--border);
    border-radius: 6px;
    background: var(--surface);
    display: none;
  }
</style>
</head>
<body>
<header>
  <div>
    <div class="title">open-smc2</div>
    <div class="subtitle">100% client-side, offline-first Omron Sysmac Studio (.smc2) inspector (Pyodide WebAssembly)</div>
  </div>
  <div class="actions">
    <div class="lang-toggle" aria-label="Language">
      <button type="button" class="btn active" data-lang="en">EN</button>
      <button type="button" class="btn" data-lang="es">ES</button>
    </div>
    <a class="link-btn" href="demo.html">Open Demo Dossier</a>
    <button type="button" class="btn" id="open-3d" hidden>Open in 3D Viewer</button>
    <button type="button" class="btn" id="dl-html" disabled>Download HTML</button>
    <button type="button" class="btn" id="dl-json" disabled>Download JSON</button>
  </div>
</header>
<main class="container">
  <div class="dropzone" id="dropzone">
    <strong>Drop a <code>.smc2</code> archive here</strong> or click to browse.
    <div class="subtitle" style="margin-top:6px;">Files stay entirely inside your browser — nothing is uploaded.</div>
  </div>
  <input type="file" id="file-input" accept=".smc2,.zip" hidden>
  <div class="status" id="status">Pyodide loads automatically on first file inspection.</div>
  <iframe id="viewer" sandbox="allow-scripts allow-same-origin" title="open-smc2 dossier"></iframe>
</main>
<footer>
  MIT clean-room companions:
  <a href="https://github.com/siegzeon0079/open-zap">open-zap</a> ·
  <a href="https://github.com/siegzeon0079/open-awl">open-awl</a> ·
  <a href="https://github.com/siegzeon0079/smc2-3d-viewer">smc2-3d-viewer</a>
</footer>
<script src="https://cdn.jsdelivr.net/pyodide/v0.26.4/full/pyodide.js"></script>
<script>
(function() {
  var pyodideReady = null;
  var lastHtml = '';
  var lastJson = '';
  var lastBaseName = 'dossier';
  var lastBuffer = null;
  var lastFilename = '';
  var selectedLang = 'en';

  var dropzone = document.getElementById('dropzone');
  var fileInput = document.getElementById('file-input');
  var statusEl = document.getElementById('status');
  var viewer = document.getElementById('viewer');
  var open3dBtn = document.getElementById('open-3d');
  var dlHtmlBtn = document.getElementById('dl-html');
  var dlJsonBtn = document.getElementById('dl-json');

  document.querySelectorAll('[data-lang]').forEach(function(btn) {
    btn.addEventListener('click', function() {
      selectedLang = btn.getAttribute('data-lang');
      document.querySelectorAll('[data-lang]').forEach(function(b) { b.classList.remove('active'); });
      btn.classList.add('active');
    });
  });

  function setStatus(msg) {
    statusEl.textContent = msg;
  }

  async function initPyodide() {
    if (pyodideReady) return pyodideReady;
    pyodideReady = (async function() {
      setStatus('Loading Pyodide runtime...');
      var pyodide = await loadPyodide();
      setStatus('Loading open-smc2 package...');
      var resp = await fetch('open_smc2_pkg.zip');
      if (!resp.ok) throw new Error('Failed to fetch open_smc2_pkg.zip');
      var pkgBytes = new Uint8Array(await resp.arrayBuffer());
      pyodide.FS.writeFile('/tmp/open_smc2_pkg.zip', pkgBytes);
      await pyodide.runPythonAsync(
        'import json, sys, zipfile\\n' +
        'with zipfile.ZipFile("/tmp/open_smc2_pkg.zip", "r") as zf:\\n' +
        '    zf.extractall("/tmp/open_smc2_src")\\n' +
        'if "/tmp/open_smc2_src" not in sys.path:\\n' +
        '    sys.path.insert(0, "/tmp/open_smc2_src")\\n' +
        'from open_smc2 import load_smc2, render_html_dossier\\n' +
        'import json\\n'
      );
      return pyodide;
    })();
    return pyodideReady;
  }

  async function handleFile(file) {
    if (!file) return;
    lastBaseName = file.name.replace(/\\.[^.]+$/, '') || 'dossier';
    try {
      var pyodide = await initPyodide();
      setStatus('Inspecting ' + file.name + '...');
      var rawBuf = await file.arrayBuffer();
      lastBuffer = rawBuf;
      lastFilename = file.name;
      var buf = new Uint8Array(rawBuf);
      pyodide.globals.set('_smc2_bytes', buf);
      pyodide.globals.set('_selected_lang', selectedLang);
      var resultJson = await pyodide.runPythonAsync(
        '_proj = load_smc2(bytes(_smc2_bytes))\\n' +
        '_html = render_html_dossier(_proj, lang=str(_selected_lang))\\n' +
        '_data = json.dumps(_proj.to_dict(), indent=2)\\n' +
        'json.dumps({"html": _html, "json": _data, "has3d": bool(_proj.scene_3d.present)})\\n'
      );
      var parsed = JSON.parse(resultJson);
      lastHtml = parsed.html;
      lastJson = parsed.json;
      viewer.srcdoc = lastHtml;
      viewer.style.display = 'block';
      if (open3dBtn) open3dBtn.hidden = !parsed.has3d;
      dlHtmlBtn.disabled = false;
      dlJsonBtn.disabled = false;
      setStatus('Loaded ' + file.name + ' successfully.');
    } catch (err) {
      setStatus('Error: ' + err.message);
    }
  }

  function downloadText(content, filename, mime) {
    var blob = new Blob([content], { type: mime });
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  }

  window.addEventListener('message', function(ev) {
    if (ev.data && ev.data.type === 'requestSmc2Buffer' && lastBuffer && viewer.contentWindow) {
      viewer.contentWindow.postMessage(
        { type: 'loadSmc2Buffer', buffer: lastBuffer, filename: lastFilename },
        '*'
      );
    }
  });

  if (open3dBtn) {
    open3dBtn.addEventListener('click', function() {
      if (!viewer.contentWindow || !lastBuffer) return;
      var launch = viewer.contentDocument && viewer.contentDocument.getElementById('launch-3d-btn');
      if (launch && !launch.disabled) launch.click();
      viewer.contentWindow.postMessage(
        { type: 'loadSmc2Buffer', buffer: lastBuffer, filename: lastFilename },
        '*'
      );
    });
  }

  dlHtmlBtn.addEventListener('click', function() {
    if (lastHtml) downloadText(lastHtml, lastBaseName + '.html', 'text/html;charset=utf-8');
  });
  dlJsonBtn.addEventListener('click', function() {
    if (lastJson) downloadText(lastJson, lastBaseName + '.json', 'application/json;charset=utf-8');
  });

  dropzone.addEventListener('click', function() { fileInput.click(); });
  fileInput.addEventListener('change', function() {
    if (fileInput.files && fileInput.files.length) {
      handleFile(fileInput.files[0]);
    }
    fileInput.value = '';
  });
  dropzone.addEventListener('dragover', function(e) {
    e.preventDefault();
    dropzone.classList.add('dragover');
  });
  dropzone.addEventListener('dragleave', function() {
    dropzone.classList.remove('dragover');
  });
  dropzone.addEventListener('drop', function(e) {
    e.preventDefault();
    dropzone.classList.remove('dragover');
    if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files.length) {
      handleFile(e.dataTransfer.files[0]);
    }
  });
})();
</script>
</body>
</html>
"""


def build_pages(out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    _package_wheel_zip(out_dir / "open_smc2_pkg.zip")
    demo_html = render_html_dossier(_build_demo_project(), lang="en")
    (out_dir / "demo.html").write_text(demo_html, encoding="utf-8")
    (out_dir / "index.html").write_text(_INDEX_HTML, encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build static GitHub Pages bundle for open-smc2.")
    parser.add_argument("--out", default="_site", help="Output directory (default: _site)")
    args = parser.parse_args(argv)
    build_pages(Path(args.out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
