"""Air-gapped localhost browser inspector for open-smc2 (stdlib http.server)."""

from __future__ import annotations

import base64
import json
import re
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from .bundle import build_export_bundle_bytes
from .html_dossier import render_html_dossier
from .linter import render_lint_sarif
from .plcopen import export_plcopen_xml
from .project import load_smc2
from .tia_migration import build_tia_migration_zip_bytes

__all__ = [
    "create_server",
    "run_web_ui",
]


def _parse_multipart(content_type: str, body: bytes) -> list[tuple[str, str, bytes]]:
    """Minimal pure-stdlib multipart/form-data parser returning (field, filename, data)."""
    match = re.search(r'boundary=(?:"([^"]+)"|([^\s;]+))', content_type, re.IGNORECASE)
    if not match:
        return []
    boundary = (match.group(1) or match.group(2)).encode("latin-1")
    delim = b"--" + boundary
    parts: list[tuple[str, str, bytes]] = []
    for chunk in body.split(delim)[1:]:
        if chunk.startswith(b"--"):
            break
        if chunk.startswith(b"\r\n"):
            chunk = chunk[2:]
        sep = chunk.find(b"\r\n\r\n")
        if sep == -1:
            continue
        raw_hdr = chunk[:sep].decode("latin-1", errors="replace")
        payload = chunk[sep + 4 :]
        if payload.endswith(b"\r\n"):
            payload = payload[:-2]
        fn_match = re.search(r'filename="([^"]*)"', raw_hdr, re.IGNORECASE)
        nm_match = re.search(r'name="([^"]*)"', raw_hdr, re.IGNORECASE)
        if fn_match or nm_match:
            parts.append(
                (
                    nm_match.group(1) if nm_match else "file",
                    fn_match.group(1) if fn_match else "",
                    payload,
                )
            )
    return parts


_SHELL_HTML = """<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>open-smc2 — Local Inspector</title>
<style>
  :root, [data-theme="light"] {
    --bg-canvas: #ECEEF2;
    --bg-surface: #F7F8FA;
    --bg-elevated: #FFFFFF;
    --ink-primary: #1E242B;
    --ink-secondary: #525D6B;
    --border: #CFD5DE;
    --accent-active: #2563EB;
    --accent-active-bg: #DBEAFE;
    --accent-error: #DC2626;
    --accent-info: #0369A1;
    --accent-info-bg: #E0F2FE;
  }
  [data-theme="dark"] {
    --bg-canvas: #1C2026;
    --bg-surface: #252B33;
    --bg-elevated: #2D3540;
    --ink-primary: #E2E6EC;
    --ink-secondary: #98A2B3;
    --border: #38414D;
    --accent-active: #2563EB;
    --accent-active-bg: rgba(37, 99, 235, 0.24);
    --accent-error: #DC2626;
    --accent-info: #0369A1;
    --accent-info-bg: rgba(3, 105, 161, 0.24);
  }
  * { box-sizing: border-box; }
  body {
    margin: 0;
    font-family: "Segoe UI", system-ui, -apple-system, Arial, sans-serif;
    background: var(--bg-canvas);
    color: var(--ink-primary);
    display: flex;
    flex-direction: column;
    height: 100vh;
  }
  header {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    padding: 9px 16px;
    background: var(--bg-surface);
    border-bottom: 1px solid var(--border);
    gap: 10px;
  }
  .brand { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
  .title { font-weight: 700; font-size: 15px; }
  .sub { font-size: 12px; color: var(--ink-secondary); }
  .pill-info {
    background: var(--accent-info-bg);
    color: var(--accent-info);
    border: 1px solid var(--border);
    border-radius: 999px;
    padding: 2px 10px;
    font-size: 11px;
    font-weight: 600;
  }
  [data-theme="dark"] .pill-info { color: var(--ink-primary); }
  .toolbar { display: flex; gap: 6px; flex-wrap: wrap; align-items: center; }
  .btn, a.btn {
    padding: 5px 10px;
    font-size: 12px;
    font-weight: 600;
    background: var(--bg-elevated);
    color: var(--ink-primary);
    border: 1px solid var(--border);
    border-radius: 4px;
    cursor: pointer;
    text-decoration: none;
    white-space: nowrap;
  }
  .btn:hover:not(:disabled), a.btn:hover:not([aria-disabled="true"]) { border-color: var(--accent-active); }
  .btn.active { border-color: var(--accent-active); background: var(--accent-active-bg); color: var(--accent-active); }
  .btn.primary { background: var(--accent-active); color: #fff; border-color: var(--accent-active); }
  .btn:disabled, a.btn[aria-disabled="true"] { opacity: 0.45; cursor: not-allowed; pointer-events: none; }
  .upload-bar {
    padding: 8px 16px;
    background: var(--bg-surface);
    border-bottom: 1px solid var(--border);
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
    justify-content: space-between;
  }
  .upload-left { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
  #status { font-size: 12px; color: var(--ink-secondary); }
  #status.err { color: var(--accent-error); font-weight: 600; }
  iframe#viewer {
    flex: 1;
    width: 100%;
    border: none;
    background: var(--bg-canvas);
  }
</style>
</head>
<body>
<header>
  <div class="brand">
    <div class="title">open-smc2</div>
    <span class="pill-info" data-i18n="localBadge">127.0.0.1 Air-Gapped Localhost</span>
    <span class="sub" id="project-label" data-i18n="subtitle">Offline .smc2 Inspector</span>
  </div>
  <div class="toolbar">
    <button id="btn-lang" class="btn" type="button">EN / ES</button>
    <button id="btn-theme" class="btn" type="button" data-i18n="toggleTheme">Toggle Theme</button>
  </div>
</header>
<div class="upload-bar">
  <div class="upload-left">
    <input type="file" id="smc2-input" accept=".smc2,.zip">
    <button id="btn-inspect" class="btn primary" type="button" data-i18n="inspectBtn">Inspect .smc2</button>
    <span id="status" data-i18n="ready">Select a .smc2 file to inspect locally.</span>
  </div>
  <div class="toolbar">
    <a class="btn" id="dl-html" href="/api/download/dossier.html" aria-disabled="true">dossier.html</a>
    <a class="btn" id="dl-json" href="/api/download/project.json" aria-disabled="true">project.json</a>
    <a class="btn" id="dl-plcopen" href="/api/download/plcopen.xml" aria-disabled="true">plcopen.xml</a>
    <a class="btn" id="dl-sarif" href="/api/download/lint.sarif" aria-disabled="true">lint.sarif</a>
    <a class="btn" id="dl-tia-zip" href="/api/download/tia_migration.zip" aria-disabled="true">tia_migration.zip</a>
    <a class="btn primary" id="dl-bundle" href="/api/download/export.zip" aria-disabled="true">export.zip</a>
  </div>
</div>
<iframe id="viewer" title="open-smc2 dossier"></iframe>
<script>
const I18N = {
  en: {
    localBadge: "127.0.0.1 Air-Gapped Localhost",
    subtitle: "Offline .smc2 Inspector",
    toggleTheme: "Toggle Theme",
    inspectBtn: "Inspect .smc2",
    ready: "Select a .smc2 file to inspect locally.",
    needFile: "Please select a .smc2 archive first.",
    loading: "Inspecting locally...",
    loaded: "Loaded: "
  },
  es: {
    localBadge: "127.0.0.1 Localhost Aislado",
    subtitle: "Inspector offline de .smc2",
    toggleTheme: "Cambiar tema",
    inspectBtn: "Inspeccionar .smc2",
    ready: "Seleccione un archivo .smc2 para inspeccionar localmente.",
    needFile: "Seleccione primero un archivo .smc2.",
    loading: "Inspeccionando localmente...",
    loaded: "Cargado: "
  }
};
let lang = localStorage.getItem("open-smc2-ui-lang") === "es" ? "es" : "en";
let theme = localStorage.getItem("open-smc2-ui-theme") === "dark" ? "dark" : "light";
let lastBlobUrl = null;
let lastFile = null;

function syncIframe() {
  const frame = document.getElementById("viewer");
  frame.contentWindow?.postMessage({ type: "setDossierTheme", theme }, "*");
}

function applyUi() {
  document.documentElement.lang = lang;
  document.documentElement.setAttribute("data-theme", theme);
  const d = I18N[lang];
  document.querySelectorAll("[data-i18n]").forEach(el => {
    const k = el.getAttribute("data-i18n");
    if (d[k]) el.textContent = d[k];
  });
  document.getElementById("btn-lang").textContent = lang === "es" ? "ES / EN" : "EN / ES";
  syncIframe();
}

function setDownloadsEnabled(enabled) {
  ["dl-html", "dl-json", "dl-plcopen", "dl-sarif", "dl-tia-zip", "dl-bundle"].forEach(id => {
    const el = document.getElementById(id);
    if (el) el.setAttribute("aria-disabled", enabled ? "false" : "true");
  });
}

function showHtml(htmlText) {
  const frame = document.getElementById("viewer");
  if (lastBlobUrl) URL.revokeObjectURL(lastBlobUrl);
  lastBlobUrl = URL.createObjectURL(new Blob([htmlText], { type: "text/html;charset=utf-8" }));
  frame.src = lastBlobUrl;
}

async function inspectFile(file) {
  const status = document.getElementById("status");
  if (!file) {
    status.className = "err";
    status.textContent = I18N[lang].needFile;
    return;
  }
  lastFile = file;
  status.className = "";
  status.textContent = I18N[lang].loading;
  const fd = new FormData();
  fd.append("file", file, file.name);
  fd.append("lang", lang);
  try {
    const resp = await fetch("/api/inspect", { method: "POST", body: fd });
    const data = await resp.json();
    if (!resp.ok || data.error) {
      throw new Error(data.error || ("HTTP " + resp.status));
    }
    showHtml(data.html);
    setDownloadsEnabled(true);
    document.getElementById("project-label").textContent = data.name || file.name;
    status.className = "";
    status.textContent = I18N[lang].loaded + (data.name || file.name);
  } catch (err) {
    status.className = "err";
    status.textContent = String(err.message || err);
  }
}

document.getElementById("btn-inspect").addEventListener("click", () => {
  const input = document.getElementById("smc2-input");
  inspectFile(input.files && input.files[0]);
});
document.getElementById("smc2-input").addEventListener("change", ev => {
  if (ev.target.files && ev.target.files[0]) inspectFile(ev.target.files[0]);
});
document.getElementById("btn-lang").addEventListener("click", () => {
  lang = lang === "en" ? "es" : "en";
  localStorage.setItem("open-smc2-ui-lang", lang);
  applyUi();
  if (lastFile) inspectFile(lastFile);
});
document.getElementById("btn-theme").addEventListener("click", () => {
  theme = theme === "light" ? "dark" : "light";
  localStorage.setItem("open-smc2-ui-theme", theme);
  applyUi();
});
document.getElementById("viewer").addEventListener("load", syncIframe);
window.addEventListener("message", ev => {
  if (ev.data && ev.data.type === "dossierThemeChanged") {
    theme = ev.data.theme === "dark" ? "dark" : "light";
    localStorage.setItem("open-smc2-ui-theme", theme);
    applyUi();
  }
});
applyUi();
</script>
</body>
</html>
"""


def _make_handler(state: dict[str, Any]) -> type[BaseHTTPRequestHandler]:
    class _Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

        def _send_bytes(self, code: int, body: bytes, content_type: str, download_name: str | None = None) -> None:
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            if download_name:
                self.send_header("Content-Disposition", f'attachment; filename="{download_name}"')
            self.end_headers()
            self.wfile.write(body)

        def _send_json(self, code: int, payload: dict[str, Any]) -> None:
            raw = json.dumps(payload).encode("utf-8")
            self._send_bytes(code, raw, "application/json; charset=utf-8")

        def do_GET(self) -> None:
            path = self.path.split("?", 1)[0]
            if path in ("/", "/index.html"):
                self._send_bytes(200, _SHELL_HTML.encode("utf-8"), "text/html; charset=utf-8")
                return
            if path.startswith("/api/download/"):
                name = path.rsplit("/", 1)[-1]
                downloads: dict[str, tuple[bytes, str]] = state.get("downloads", {})
                if name not in downloads:
                    self._send_json(404, {"error": f"Artifact not available: {name}"})
                    return
                body, mime = downloads[name]
                self._send_bytes(200, body, mime, download_name=name)
                return
            self._send_json(404, {"error": "Not found"})

        def do_POST(self) -> None:
            path = self.path.split("?", 1)[0]
            if path != "/api/inspect":
                self._send_json(404, {"error": "Not found"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._send_json(400, {"error": "Invalid Content-Length"})
                return
            raw_body = self.rfile.read(length) if length > 0 else b""
            ctype = self.headers.get("Content-Type", "")
            file_bytes = b""
            filename = "project.smc2"
            lang = "en"
            if "multipart/form-data" in ctype.lower():
                for field_name, fname, data in _parse_multipart(ctype, raw_body):
                    if field_name == "lang":
                        val = data.decode("utf-8", errors="ignore").strip().lower()
                        if val.startswith("es"):
                            lang = "es"
                    elif field_name == "file" or fname:
                        file_bytes = data
                        if fname:
                            filename = Path(fname).name
            else:
                file_bytes = raw_body
            if not file_bytes:
                self._send_json(400, {"error": "No .smc2 file uploaded."})
                return
            try:
                project = load_smc2(file_bytes)
                dossier_html = render_html_dossier(project, lang=lang)
                project_json = json.dumps(project.to_dict(), indent=2)
                plcopen_xml = export_plcopen_xml(project)
                lint_sarif = render_lint_sarif(project, source_uri=filename)
                tia_zip = build_tia_migration_zip_bytes(project)
                bundle_zip = build_export_bundle_bytes(project, lang=lang)
            except Exception as exc:  # noqa: BLE001
                self._send_json(400, {"error": str(exc)})
                return

            state["downloads"] = {
                "dossier.html": (dossier_html.encode("utf-8"), "text/html; charset=utf-8"),
                "project.json": (project_json.encode("utf-8"), "application/json; charset=utf-8"),
                "plcopen.xml": (plcopen_xml.encode("utf-8"), "application/xml; charset=utf-8"),
                "lint.sarif": (lint_sarif.encode("utf-8"), "application/sarif+json; charset=utf-8"),
                "tia_migration.zip": (tia_zip, "application/zip"),
                "export.zip": (bundle_zip, "application/zip"),
            }
            self._send_json(
                200,
                {
                    "name": project.solution_name or filename,
                    "html": dossier_html,
                    "json": project_json,
                    "plcopen": plcopen_xml,
                    "sarif": lint_sarif,
                    "bundle_b64": base64.b64encode(bundle_zip).decode("ascii"),
                },
            )

    return _Handler


def create_server(port: int = 8765) -> ThreadingHTTPServer:
    """Create a ThreadingHTTPServer bound strictly to 127.0.0.1."""
    state: dict[str, Any] = {"downloads": {}}
    return ThreadingHTTPServer(("127.0.0.1", int(port)), _make_handler(state))


def run_web_ui(port: int = 8765, open_browser: bool = True) -> int:
    """Start the air-gapped localhost browser inspector until interrupted."""
    server = create_server(port=port)
    actual_port = server.server_address[1]
    url = f"http://127.0.0.1:{actual_port}/"
    print(f"open-smc2 UI listening on {url} (Ctrl+C to stop)")
    if open_browser:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping open-smc2 UI.")
    finally:
        server.server_close()
    return 0
