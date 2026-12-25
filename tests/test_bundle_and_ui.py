from __future__ import annotations

import io
import json
import threading
import urllib.request
import zipfile
from pathlib import Path

from test_project import _classic_nj301_fixture, _modern_nx1p2_fixture

from open_smc2 import (
    HmiControl,
    HmiInventory,
    HmiScreen,
    LadderSection,
    PouInfo,
    Smc2Project,
    TaskInfo,
    VariableInfo,
    __version__,
    build_export_bundle_bytes,
    cli,
)
from open_smc2.web_ui import create_server


def _rich_bundle_project() -> Smc2Project:
    ndjson = json.dumps(
        {
            "CLs": [
                {"__type": "LD", "Var": "StartPB", "X": 0, "Y": 0},
                {"__type": "ST", "Var": "MotorOut", "X": 1, "Y": 0},
            ],
            "CMT": "Run motor",
        }
    )
    return Smc2Project(
        solution_name="BundleDemo",
        controller_model="NX102-9000",
        firmware_version="1.50",
        programs=[
            PouInfo(
                name="MainProg",
                kind="Program",
                language="LAD",
                ladder_format="ndjson",
                rung_count=1,
                raw_ladder_payload=ndjson,
                sections=[LadderSection(name="Main", ladder_format="ndjson", rung_count=1, raw_payload=ndjson)],
            )
        ],
        function_blocks=[
            PouInfo(name="ScaleFB", kind="FunctionBlock", language="ST", st_source="Out := In * 2;\n")
        ],
        global_variables=[
            VariableInfo(name="StartPB", data_type="BOOL", group="VAR_GLOBAL", address="%I0.0"),
            VariableInfo(name="MotorOut", data_type="BOOL", group="VAR_GLOBAL", address="%Q0.0"),
        ],
        tasks=[TaskInfo(name="PrimaryTask", programs=["MainProg"], details={"Period": "4000"})],
        hmi=HmiInventory(
            present=True,
            graphical_pages=["MainScreen"],
            screens=[
                HmiScreen(
                    name="MainScreen",
                    page_index=0,
                    width=800,
                    height=600,
                    controls=[HmiControl(name="Btn1", resource_key="Button", left=10, top=10, width=120, height=40, text="Start")],
                )
            ],
        ),
    )


def test_build_export_bundle_bytes_contents_and_plcopen_header() -> None:
    raw_zip = build_export_bundle_bytes(_rich_bundle_project(), lang="en")
    with zipfile.ZipFile(io.BytesIO(raw_zip), "r") as zf:
        names = set(zf.namelist())
        for required in (
            "dossier.html",
            "project.json",
            "plcopen.xml",
            "lint.sarif",
            "lint.md",
            "csv/variables.csv",
            "csv/xref.csv",
            "csv/hardware.csv",
        ):
            assert required in names, f"Missing {required} in export.zip"
        assert any(n.startswith("st/") and n.endswith(".st") for n in names)
        assert any(n.startswith("svg/lad/") and n.endswith(".svg") for n in names)
        assert any(n.startswith("svg/fbd/") and n.endswith(".svg") for n in names)
        assert any(n.startswith("svg/hmi/") and n.endswith(".svg") for n in names)

        plcopen_xml = zf.read("plcopen.xml").decode("utf-8")
        assert "\n  <" in plcopen_xml
        assert f'productVersion="{__version__}"' in plcopen_xml

        sarif = json.loads(zf.read("lint.sarif").decode("utf-8"))
        assert sarif["version"] == "2.1.0"


def test_cli_export_and_batch(tmp_path: Path, capsys) -> None:
    src_dir = tmp_path / "inputs"
    sub_dir = src_dir / "nested"
    sub_dir.mkdir(parents=True)
    file1 = src_dir / "classic.smc2"
    file2 = sub_dir / "modern.smc2"
    file1.write_bytes(_classic_nj301_fixture())
    file2.write_bytes(_modern_nx1p2_fixture())

    export_out = tmp_path / "single_export"
    assert cli.main(["export", str(file1), "-o", str(export_out), "--lang", "en"]) == 0
    assert (export_out / "dossier.html").is_file()
    assert (export_out / "plcopen.xml").is_file()
    assert (export_out / "lint.sarif").is_file()
    assert (export_out / "csv" / "variables.csv").is_file()

    batch_out = tmp_path / "batch_export"
    assert cli.main(["batch", str(src_dir), "-o", str(batch_out), "--lang", "es"]) == 0
    out_text = capsys.readouterr().out
    assert "Batch complete: 2 exported, 0 failed" in out_text
    assert (batch_out / "classic" / "dossier.html").is_file()
    assert (batch_out / "nested" / "modern" / "dossier.html").is_file()


def test_web_ui_server_inspect_and_download() -> None:
    server = create_server(port=0)
    host, port = server.server_address
    assert host == "127.0.0.1"
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        base = f"http://127.0.0.1:{port}"
        with urllib.request.urlopen(f"{base}/", timeout=5) as resp:
            assert resp.status == 200
            shell_html = resp.read().decode("utf-8")
            assert "open-smc2" in shell_html
            assert "127.0.0.1" in shell_html

        req = urllib.request.Request(
            f"{base}/api/inspect",
            data=_classic_nj301_fixture(),
            headers={"Content-Type": "application/octet-stream"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            assert resp.status == 200
            payload = json.loads(resp.read().decode("utf-8"))
            assert payload["name"] == "ClassicNjDemo"
            assert "<!DOCTYPE html>" in payload["html"]
            assert payload["bundle_b64"]

        with urllib.request.urlopen(f"{base}/api/download/export.zip", timeout=5) as resp:
            assert resp.status == 200
            zip_bytes = resp.read()
        with zipfile.ZipFile(io.BytesIO(zip_bytes), "r") as zf:
            assert "dossier.html" in zf.namelist()
            assert "plcopen.xml" in zf.namelist()
            assert "lint.sarif" in zf.namelist()

        with urllib.request.urlopen(f"{base}/api/download/tia_migration.zip", timeout=5) as resp:
            assert resp.status == 200
            tia_bytes = resp.read()
        with zipfile.ZipFile(io.BytesIO(tia_bytes), "r") as zf:
            assert "MIGRATION_GUIDE.md" in zf.namelist()
            assert "tags/PLC_Tags.csv" in zf.namelist()
            assert "plcopen.xml" in zf.namelist()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
