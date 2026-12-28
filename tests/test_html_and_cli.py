from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from html.parser import HTMLParser
from pathlib import Path

from test_project import _classic_nj301_fixture, _modern_nx1p2_fixture

from open_smc2 import (
    AxisInfo,
    DataTypeInfo,
    DeviceInfo,
    HmiAction,
    HmiAnimation,
    HmiControl,
    HmiEvent,
    HmiInventory,
    HmiScreen,
    PouInfo,
    SafetyInfo,
    Scene3DInfo,
    ServoInfo,
    Smc2Project,
    TaskInfo,
    VariableInfo,
    cli,
    render_html_dossier,
)


def _sample_nj301_project() -> Smc2Project:
    return Smc2Project(
        solution_name="ClassicNj_Test",
        controller_model="NJ301-1200",
        firmware_version="1.09",
        devices=[DeviceInfo(name="Controller_0", entity_id="d1", device_type="Device", subtype="NJ301")],
        programs=[
            PouInfo(
                name="MainProg",
                entity_id="p1",
                kind="Program",
                language="LAD",
                ladder_format="xml",
                rung_count=2,
                variables=[VariableInfo(name="LocalFlag", data_type="BOOL", group="VAR")],
            )
        ],
        function_blocks=[
            PouInfo(
                name="CheckBounds",
                entity_id="fb1",
                kind="FunctionBlock",
                language="ST",
                st_source="Ok := (Val < 100) AND (Val > 0);",
            )
        ],
        global_variables=[
            VariableInfo(name="StartBtn", data_type="BOOL", group="VAR_GLOBAL", address="%I0.0"),
            VariableInfo(name="_SysFlag", data_type="BOOL", group="VAR_GLOBAL", is_controller_var=True),
        ],
        data_types=[
            DataTypeInfo(name="MotorStruct", base_type="STRUCT", is_controller_defined=False),
            DataTypeInfo(name="_sSYS", base_type="STRUCT", is_controller_defined=True),
        ],
        axes=[AxisInfo(name="Axis_X", entity_id="a1", sections=["NexAxisGeneralSetting"])],
        servos=[ServoInfo(device_name="Drive_1", model="R88D-KN01H-ECT", address="1001")],
        tasks=[TaskInfo(name="PrimaryTask", entity_id="t1", programs=["MainProg"])],
        scene_3d=Scene3DInfo(present=True, obj_count=1, mtl_count=1, axis_names=["Axis_X"]),
        warnings=["Sample non-fatal warning"],
    )


def test_render_html_dossier_sections_and_escaping() -> None:
    html_out = render_html_dossier(_sample_nj301_project(), lang="en")
    assert "<!DOCTYPE html>" in html_out
    assert "ClassicNj_Test" in html_out
    assert "NJ301-1200" in html_out
    assert "MainProg" in html_out
    assert "CheckBounds" in html_out
    assert "Ok := (Val &lt; 100) AND (Val &gt; 0);" in html_out
    assert "MotorStruct" in html_out
    assert "R88D-KN01H-ECT" in html_out
    assert "PrimaryTask" in html_out
    assert "3D Scene Inventory" in html_out
    assert "Launch 3D Viewer" in html_out
    assert "Sample non-fatal warning" in html_out


def test_render_html_dossier_on_nx1p2_fixture(tmp_path: Path) -> None:
    from open_smc2 import load_smc2

    proj = load_smc2(_modern_nx1p2_fixture())
    html_out = render_html_dossier(proj, lang="en")
    assert "ModernNxDemo" in html_out
    assert "CycleProg" in html_out
    assert "ScaleValue" in html_out
    assert "NA-HMI Inventory" in html_out
    assert "MainScreen" in html_out


def test_cli_inspect_exports_html_and_json(tmp_path: Path, capsys) -> None:
    smc2_path = tmp_path / "classic.smc2"
    smc2_path.write_bytes(_classic_nj301_fixture())
    html_out = tmp_path / "out.html"
    json_out = tmp_path / "out.json"

    code = cli.main(["inspect", str(smc2_path), "--html", str(html_out), "--json", str(json_out)])
    captured = capsys.readouterr()

    assert code == 0
    assert "ClassicNjDemo" in captured.out
    assert "NJ301-1200" in captured.out
    assert html_out.exists()
    assert len(html_out.read_text(encoding="utf-8")) > 500
    parsed = json.loads(json_out.read_text(encoding="utf-8"))
    assert parsed["solution_name"] == "ClassicNjDemo"


def test_build_pages_script_smoke(tmp_path: Path) -> None:
    script = Path(__file__).resolve().parent.parent / "scripts" / "build_pages.py"
    out_dir = tmp_path / "_site"
    res = subprocess.run(
        [sys.executable, str(script), "--out", str(out_dir)],
        capture_output=True,
        text=True,
        check=True,
    )
    assert res.returncode == 0
    assert (out_dir / "index.html").is_file()
    assert (out_dir / "demo.html").is_file()
    assert (out_dir / "demos" / "st_only.html").is_file()
    assert (out_dir / "demos" / "ld_only.html").is_file()
    assert (out_dir / "demos" / "mixed_3d.html").is_file()
    assert (out_dir / "demos" / "na5_hmi_recipes.html").is_file()
    assert (out_dir / "demos" / "pick_place_3d.html").is_file()
    assert (out_dir / "demos" / "st_only_es.html").is_file()
    assert (out_dir / "demos" / "ld_only_es.html").is_file()
    assert (out_dir / "demos" / "mixed_3d_es.html").is_file()
    assert (out_dir / "demos" / "na5_hmi_recipes_es.html").is_file()
    assert (out_dir / "demos" / "pick_place_3d_es.html").is_file()
    assert "líneas" in (out_dir / "demos" / "st_only_es.html").read_text(encoding="utf-8")
    assert (out_dir / "open_smc2_pkg.zip").is_file()
    assert "ServoStation_Demo" in (out_dir / "demo.html").read_text(encoding="utf-8")
    assert "BatchMixer_ST" in (out_dir / "demos" / "st_only.html").read_text(encoding="utf-8")
    assert "ConveyorLatch_LD" in (out_dir / "demos" / "ld_only.html").read_text(encoding="utf-8")
    assert "ServoStation_Demo" in (out_dir / "demos" / "mixed_3d.html").read_text(encoding="utf-8")
    hmi_text = (out_dir / "demos" / "na5_hmi_recipes.html").read_text(encoding="utf-8")
    assert "NA5_Recipes_Demo" in hmi_text
    assert "RecipeManager" in hmi_text
    assert "AlarmBanner" in hmi_text
    assert "OS001" in hmi_text
    pp_text = (out_dir / "demos" / "pick_place_3d.html").read_text(encoding="utf-8")
    assert "PickPlace_2Axis_3D_Demo" in pp_text
    assert "Axis_X" in pp_text
    assert "Axis_Z" in pp_text
    assert "R88D-1SN01H-ECT" in pp_text
    assert "R88D-1SN04H-ECT" in pp_text
    index_text = (out_dir / "index.html").read_text(encoding="utf-8")
    for opt_id in ("demo-st", "demo-ld", "demo-mixed", "demo-hmi", "demo-pickplace"):
        assert f'id="{opt_id}"' in index_text
    assert "NA5 HMI &amp; Recipes" in index_text
    assert "HMI NA5 y Recetas" in index_text
    assert "Pick &amp; Place (2-Axis + 3D)" in index_text
    assert "Pick & Place (2 Ejes + 3D)" in index_text
    assert 'data-theme="light"' in index_text
    assert "--bg-canvas: #ECEEF2;" in index_text
    assert "--accent-active: #2563EB;" in index_text
    assert 'data-layout-btn="classic"' in index_text
    assert 'data-layout-btn="compact"' in index_text
    # Canonical OS5.9 privacy pill, demo active dark text, and segmented toggle assertions
    assert "border: 1px solid #7DD3FC;" in index_text
    assert "background: #172554;" in index_text
    assert "color: #93C5FD;" in index_text
    assert "border-radius: 4px;" in index_text
    assert "font-size: 12px;" in index_text
    assert ".shell-select {" in index_text
    assert ".shell-select-export:not(:disabled) {" in index_text
    assert "background: #2563EB;" in index_text
    assert "color: #FFFFFF;" in index_text
    assert "max-width: 100%;" in index_text
    assert "overflow: hidden;" in index_text
    assert "text-overflow: ellipsis;" in index_text


class _PagesHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.stack: list[tuple[str, str | None]] = []
        self.inline_scripts: list[str] = []
        self._in_script = False
        self._script_src = False
        self._script_parts: list[str] = []
        self.file_input_nested_in_dropzone = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        element_id = attr_map.get("id")
        if tag == "input" and element_id == "file-input" and any(
            element_tag == "div" and element_id == "dropzone" or element_tag == "label" and element_id == "dropzone"
            for element_tag, element_id in self.stack
        ):
            self.file_input_nested_in_dropzone = True
        if tag == "script":
            self._in_script = True
            self._script_src = "src" in attr_map
            self._script_parts = []
        if tag not in {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}:
            self.stack.append((tag, element_id))

    def handle_endtag(self, tag: str) -> None:
        if tag == "script":
            if self._in_script and not self._script_src:
                self.inline_scripts.append("".join(self._script_parts))
            self._in_script = False
            self._script_src = False
            self._script_parts = []
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index][0] == tag:
                del self.stack[index:]
                break

    def handle_data(self, data: str) -> None:
        if self._in_script:
            self._script_parts.append(data)


def test_generated_pages_index_has_valid_inline_javascript(tmp_path: Path) -> None:
    script = Path(__file__).resolve().parent.parent / "scripts" / "build_pages.py"
    out_dir = tmp_path / "_site"
    subprocess.run(
        [sys.executable, str(script), "--out", str(out_dir)],
        capture_output=True,
        text=True,
        check=True,
    )
    index = (out_dir / "index.html").read_text(encoding="utf-8")

    assert "'import json, sys, zipfile\\n'" in index
    assert "URL.createObjectURL" in index
    assert "viewer.srcdoc =" not in index
    assert "dossierThemeChanged" in index
    assert 'id="btn-diff"' in index
    assert 'id="demo-select"' in index
    assert 'id="export-select"' in index
    assert ".shell-select" in index
    assert ".shell-select-export" in index
    assert 'id="dl-plcopen"' in index
    assert 'id="dl-sarif"' in index
    assert 'id="dl-bundle"' in index
    assert 'id="dl-tia-zip"' in index
    assert "tia_migration.zip" in index
    assert "build_tia_migration_zip_bytes" in index
    assert "export.zip" in index
    assert "build_export_bundle_bytes" in index
    assert "lint.sarif" in index
    assert "render_lint_sarif" in index
    assert "diff_projects" in index
    assert "render_diff_html" in index
    assert "export_plcopen_xml" in index
    assert "open_smc2_pkg.zip?v=" in index
    assert "cache: 'no-store'" in index
    assert "__BUILD_HASH__" not in index
    assert "not affiliated with or endorsed by OMRON Corporation" in index
    assert "no está afiliado ni respaldado por OMRON Corporation" in index
    mixed_demo = (out_dir / "demos" / "mixed_3d.html").read_text(encoding="utf-8")
    assert "data-copy-hmi-svg" in mixed_demo
    assert "data-dl-hmi-svg" in mixed_demo

    parser = _PagesHTMLParser()
    parser.feed(index)
    assert not parser.file_input_nested_in_dropzone

    node = shutil.which("node")
    for inline_script in parser.inline_scripts:
        if node:
            with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8", delete=False) as js_file:
                js_file.write(inline_script)
                js_path = Path(js_file.name)
            try:
                subprocess.run([node, "--check", str(js_path)], capture_output=True, text=True, check=True)
            finally:
                js_path.unlink(missing_ok=True)


def test_dossier_smooth_scroll_and_theme_postmessage() -> None:
    dossier = render_html_dossier(_sample_nj301_project(), lang="en")

    assert 'data-theme="light"' in dossier
    assert 'data-layout="classic"' in dossier
    assert "--bg-canvas: #ECEEF2;" in dossier
    assert "--accent-active: #2563EB;" in dossier
    assert "height: 26px;" in dossier
    assert "color: #FCA5A5;" in dossier
    assert "color: #FCD34D;" in dossier
    assert "color: #93C5FD;" in dossier
    assert "font-size: 14px;" in dossier
    assert "line-height: 1.5;" in dossier
    # OS5.10 canonical Classic Block Explorer and Compact Sidebar parity
    assert "grid-template-columns: 260px minmax(0, 1fr);" in dossier
    assert "grid-template-columns: 220px minmax(0, 1fr);" in dossier
    assert ".pou-explorer-item:last-child" not in dossier
    _pei_start = dossier.index(".pou-explorer-item {")
    _pei_block = dossier[_pei_start:dossier.index("}", _pei_start)]
    assert "border-bottom" not in _pei_block
    assert '[data-theme="dark"] .pou-explorer-item:hover { background: #333C48; }' in dossier
    assert ".pou-explorer-item .badge {" in dossier
    assert "color: #CBD5E1;" in dossier
    assert "pou-explorer-name mono" not in dossier
    assert "padding: 8px 18px;" in dossier
    assert "margin-top: 2px;" in dossier
    assert "padding: 8px 12px;" in dossier
    assert "color: #93C5FD;" in dossier
    assert "scrollbar-width: none;" in dossier
    assert "Globals (" in dossier
    assert 'data-tab="hardware">Hardware</button>' in dossier
    assert "font-size: 13px;" in dossier
    assert "color: #1D4ED8;" in dossier
    assert '[data-theme="dark"] .pou-explorer-item.active' in dossier
    assert "color: #E2E6EC;" in dossier
    assert 'class="classic-dossier-header"' in dossier
    assert 'class="classic-tabs"' in dossier
    assert 'class="pou-explorer"' in dossier
    assert "Block Explorer" in dossier
    assert ".sidebar a[href^=\"#\"]" in dossier
    assert "scrollIntoView" in dossier
    assert "dossierThemeChanged" in dossier
    assert "setDossierTheme" in dossier
    assert "setDossierLayout" in dossier
    assert "not affiliated with or endorsed by OMRON Corporation" in dossier
    assert "window.parent !== window" in dossier
    assert "el.style.display = 'none'" in dossier
    dossier_es = render_html_dossier(_sample_nj301_project(), lang="es")
    assert "no está afiliado ni respaldado por OMRON Corporation" in dossier_es


def test_lad_svg_min_width_and_right_aligned_coil() -> None:
    import xml.etree.ElementTree as ET

    from open_smc2.ladder_ast import LadderNode, LadderRung
    from open_smc2.ladder_svg import MIN_LAD_WIDTH, render_rung_svg

    rung = LadderRung(
        number=1,
        nodes=[
            LadderNode(kind="contact", var="StartBtn", x=0, y=0),
            LadderNode(kind="coil", var="MotorOut", x=1, y=0),
        ],
    )
    svg = render_rung_svg(rung, mode="lad")
    root = ET.fromstring(svg)
    assert root.tag.endswith("svg")
    assert int(root.attrib["width"]) >= MIN_LAD_WIDTH
    assert MIN_LAD_WIDTH == 960
    assert '<g class="svg-hdr">' in svg
    assert "MotorOut" in svg


def test_fbd_svg_single_negated_contact_and_iec_coil_box() -> None:
    import xml.etree.ElementTree as ET

    from open_smc2.ladder_ast import LadderNode, LadderRung
    from open_smc2.ladder_svg import render_rung_svg

    rung = LadderRung(
        number=1,
        nodes=[
            LadderNode(kind="contact", var="StartLatch", x=0, y=0, negated=True),
            LadderNode(kind="coil", var="ConveyorRun", x=1, y=0, reset_coil=True),
        ],
    )
    svg = render_rung_svg(rung, mode="fbd")
    root = ET.fromstring(svg)
    assert root.tag.endswith("svg")
    assert "&amp;" not in svg
    assert "<circle" in svg
    assert "NOT StartLatch" not in svg
    assert "StartLatch" in svg
    assert "ConveyorRun" in svg
    assert ">R<" in svg


def test_dossier_os45_visual_parity_controls() -> None:
    from open_smc2 import load_smc2

    proj = load_smc2(_modern_nx1p2_fixture())
    en_html = render_html_dossier(proj, lang="en")
    es_html = render_html_dossier(proj, lang="es")

    for needle in (
        'data-global-view="default"',
        'data-global-view="lad"',
        'data-global-view="fbd"',
        "pou-head",
        "pou-view-toggle",
        "btn-primary",
        "--svg-box-stroke: #525D6B;",
        "--svg-box-hdr: #E2E8F0;",
        "rung-body",
        "data-copy-svg",
        "data-dl-svg",
        "data-copy-st",
        "data-dl-st",
        'class="st-card"',
        ":focus-visible",
        '[data-layout="classic"] #pous > .toolbar { display: none; }',
    ):
        assert needle in en_html, f"Missing {needle!r} in EN dossier"

    sample_html = render_html_dossier(_sample_nj301_project(), lang="en")
    assert 'class="st-kw"' in sample_html

    for needle in ("Todo LAD", "Todo FBD", "Copiar PNG"):
        assert needle in es_html, f"Missing {needle!r} in ES dossier"
    assert "Copy PNG" in en_html
    assert "--svg-box: #252B33;" in en_html
    assert "function copySvgAsPng(" in en_html


def test_dossier_lint_tab_and_kpi_pills_en_es() -> None:
    proj = _sample_nj301_project()
    en_html = render_html_dossier(proj, lang="en")
    es_html = render_html_dossier(proj, lang="es")

    for needle in (
        "kpi-chip-error",
        "kpi-chip-warn",
        "kpi-chip-info",
        "Errors",
        "Warnings",
        "Info",
        'data-tab="lint"',
        'id="lint"',
        'data-lint-sev="all"',
        'data-lint-sev="error"',
        'data-lint-sev="warning"',
        'data-lint-sev="info"',
    ):
        assert needle in en_html, f"Missing {needle!r} in EN dossier"

    for needle in ("Errores", "Advertencias", "Info", "Diagnóstico"):
        assert needle in es_html, f"Missing {needle!r} in ES dossier"


def test_dossier_three_way_view_and_plcopen_tab() -> None:
    from open_smc2 import load_smc2

    proj = load_smc2(_modern_nx1p2_fixture())
    en_html = render_html_dossier(proj, lang="en")
    es_html = render_html_dossier(proj, lang="es")

    for needle in (
        'data-global-view="st"',
        'data-lad-mode="st"',
        'class="rung-st-wrap"',
        'data-tab="plcopen"',
        'id="plcopen"',
        'id="plcopen-raw"',
        "data-copy-plcopen",
        "data-dl-plcopen",
        "Res0",
    ):
        assert needle in en_html, f"Missing {needle!r} in EN dossier"

    assert "Todo ST" in es_html
    assert "PLCopen XML" in es_html


def test_dossier_tia_migration_tab_en_es() -> None:
    from open_smc2 import load_smc2

    proj = load_smc2(_modern_nx1p2_fixture())
    en_html = render_html_dossier(proj, lang="en")
    es_html = render_html_dossier(proj, lang="es")

    for needle in (
        'data-tab="tia"',
        'id="tia"',
        "TIA Migration",
        'id="tia-scl-raw"',
        'id="tia-udt-raw"',
        'id="tia-csv-raw"',
        'data-copy-tia="tia-scl-raw"',
    ):
        assert needle in en_html, f"Missing {needle!r} in EN dossier"

    assert "Migración TIA" in es_html


def test_wide_monitor_lad_svg_and_dossier_css() -> None:
    import xml.etree.ElementTree as ET

    from open_smc2.ladder_ast import LadderNode, LadderRung
    from open_smc2.ladder_svg import render_rung_svg

    normal_rung = LadderRung(
        number=1,
        nodes=[
            LadderNode(kind="contact", var="StartBtn", x=0, y=0),
            LadderNode(kind="coil", var="MotorOut", x=1, y=0),
        ],
    )
    wide_rung = LadderRung(
        number=2,
        nodes=[
            LadderNode(kind="contact", var=f"C{i}", x=i, y=0) for i in range(15)
        ]
        + [LadderNode(kind="coil", var="WideOut", x=15, y=0)],
    )

    normal_svg = render_rung_svg(normal_rung, mode="lad")
    wide_svg = render_rung_svg(wide_rung, mode="lad")
    fbd_svg = render_rung_svg(normal_rung, mode="fbd")

    assert 'class="ladder-svg ladder-lad"' in normal_svg
    assert "wide-svg" not in normal_svg
    assert int(ET.fromstring(normal_svg).attrib["width"]) <= 1600

    assert 'class="ladder-svg ladder-lad wide-svg"' in wide_svg
    assert int(ET.fromstring(wide_svg).attrib["width"]) > 1600

    assert 'class="ladder-svg ladder-fbd"' in fbd_svg

    doc = render_html_dossier(_sample_nj301_project(), lang="en")
    assert ".rung-body svg.ladder-lad, .rung-svg-wrap svg.ladder-lad { display: block; width: 100%; height: auto; }" in doc
    assert ".rung-body svg.ladder-lad.wide-svg, .rung-svg-wrap svg.ladder-lad.wide-svg { display: block; width: auto; min-width: 100%; max-width: none; height: auto; }" in doc
    assert ".rung-body svg.ladder-fbd, .rung-svg-wrap svg.ladder-fbd { display: block; max-width: 100%; height: auto; }" in doc


def test_compact_mode_desktop_space_and_embedded_theme_toggle(tmp_path: Path) -> None:
    dossier = render_html_dossier(_sample_nj301_project(), lang="en")
    assert ".main { padding: 20px 24px 40px; max-width: none; width: 100%; }" in dossier
    assert "max-width: 1280px;" not in dossier
    assert "var embeddedThemeBtn = document.getElementById('theme-toggle');" in dossier
    assert "embeddedThemeBtn.style.display = 'none';" in dossier

    script = Path(__file__).resolve().parent.parent / "scripts" / "build_pages.py"
    out_dir = tmp_path / "_site"
    subprocess.run(
        [sys.executable, str(script), "--out", str(out_dir)],
        capture_output=True,
        text=True,
        check=True,
    )
    index = (out_dir / "index.html").read_text(encoding="utf-8")
    assert "height: 100vh;" in index
    assert "overflow: hidden;" in index
    assert '[data-layout="compact"] .toolbar-bar {' in index
    assert "flex-wrap: nowrap;" in index
    assert '[data-layout="compact"] .dropzone-sub { display: none; }' in index
    assert '[data-layout="compact"] #viewer {' in index
    assert "min-height: 0;" in index


def test_text_code_visualizer_and_syntax_palette() -> None:
    proj = _sample_nj301_project()
    doc = render_html_dossier(proj, lang="en")
    assert "background: #161A20;" in doc
    assert "background: #F1F3F6;" in doc
    assert "padding: 12px 14px;" in doc
    assert "line-height: 1.5;" in doc
    assert "padding: 5px 10px;" in doc
    assert "#79C0FF" in doc
    assert "#FDBA74" in doc
    assert "#7EE787" in doc
    assert "#FFA657" in doc
    assert '[data-theme="dark"] .disclosure summary { color: #93C5FD; }' in doc
    assert "min-height: 44px;" in doc
    assert '[data-theme="dark"] .st-header .btn-primary' in doc
    assert '<span class="st-op">:=</span>' in doc


def test_render_html_dossier_safety_card_present_and_omitted() -> None:
    base_proj = _sample_nj301_project()
    empty_html = render_html_dossier(base_proj, lang="en")
    assert 'id="safety-metadata-card"' not in empty_html

    safety_proj = _sample_nj301_project()
    safety_proj.safety = SafetyInfo(
        present=True,
        features=["Safety_SL5x00_V1_4"],
        cip_safety_count=3,
        fsoe_slave_count=2,
        nested_zip_xml_count=4,
        binary_blob_count=5,
    )
    en_html = render_html_dossier(safety_proj, lang="en")
    assert 'id="safety-metadata-card"' in en_html
    assert "Safety Controller (Metadata Only)" in en_html
    assert "METADATA ONLY" in en_html
    assert "Safety_SL5x00_V1_4" in en_html
    assert "never decoded or modified" in en_html

    es_html = render_html_dossier(safety_proj, lang="es")
    assert "Controlador de Seguridad (Solo Metadatos)" in es_html
    assert "SOLO METADATOS" in es_html


def test_render_html_dossier_nahmi_details_and_escaped_vb() -> None:
    proj = _sample_nj301_project()
    proj.hmi = HmiInventory(
        present=True,
        devices=["HMI_NA5_0"],
        graphical_pages=["MainPage"],
        vb_pages=["PageCode"],
        screens=[
            HmiScreen(
                name="MainPage",
                page_index=0,
                width=1280,
                height=800,
                page_type="Normal",
                events=[
                    HmiEvent(
                        name="Loaded",
                        resource_key="PageLoaded",
                        actions=[HmiAction(name="InitSub", resource_key="CallSubroutine", subroutine_name="InitUI")],
                    )
                ],
                controls=[
                    HmiControl(
                        name="StartBtn",
                        resource_key="Omron.StandardControls.Button",
                        left=10,
                        top=20,
                        width=120,
                        height=40,
                        text="Start",
                        variable_name="gStart",
                        expression="gStart AND gReady",
                        rotation_angle=-90.0,
                        events=[
                            HmiEvent(
                                name="Click",
                                resource_key="Click",
                                actions=[
                                    HmiAction(name="GoSettings", resource_key="ShowPage", page_name="SettingsPage"),
                                    HmiAction(name="ClearFault", resource_key="ResetVariable", variable_name="gFault"),
                                ],
                            )
                        ],
                        animations=[
                            HmiAnimation(
                                resource_key="ColorAnimation",
                                expression="gRunning",
                                horizontal_expression="gPosX",
                                direction="Horizontal",
                                on_color="#22C55E",
                            )
                        ],
                    )
                ],
            )
        ],
        vb_sources={
            "PageCode": "Sub InitUI()\n    If x < 10 And y > 0 Then\n        MsgBox(\"<ok> & ready\")\n    End If\nEnd Sub"
        },
    )

    en_html = render_html_dossier(proj, lang="en")
    assert "Events &amp; Actions" in en_html
    assert "Animations" in en_html
    assert "ShowPage" in en_html
    assert "SettingsPage" in en_html
    assert "CallSubroutine" in en_html
    assert "InitUI" in en_html
    assert "ResetVariable" in en_html
    assert "gFault" in en_html
    assert "gStart" in en_html
    assert "gStart AND gReady" in en_html
    assert "-90\u00b0" in en_html
    assert "ColorAnimation" in en_html
    assert "H: gPosX" in en_html
    assert "#22C55E" in en_html
    assert 'id="hmi-vb-sources"' in en_html
    assert "VB.NET Code-Behind (Read-Only)" in en_html
    assert "If x &lt; 10 And y &gt; 0 Then" in en_html
    assert "&lt;ok&gt; &amp; ready" in en_html
    assert "<ok>" not in en_html

    es_html = render_html_dossier(proj, lang="es")
    assert "Eventos y acciones" in es_html
    assert "Código VB.NET (Solo Lectura)" in es_html
