from __future__ import annotations

import io
import xml.etree.ElementTree as ET
import zipfile

import pytest

from open_smc2 import (
    Smc2Project,
    build_xref,
    diff_projects,
    export_plcopen_xml,
    load_smc2,
    parse_ladder,
    render_diff_html,
    render_html_dossier,
)
from open_smc2.html_dossier import I18N


def _zip_bytes(entries: dict[str, bytes | str]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, content in entries.items():
            archive.writestr(
                name,
                content.encode("utf-8") if isinstance(content, str) else content,
            )
    return buffer.getvalue()


def test_malformed_xml_member_is_non_fatal() -> None:
    source = _zip_bytes({"Payload.xml": "<LadderDiagram><Rung>"})

    project = load_smc2(source)

    assert isinstance(project, Smc2Project)
    assert project.warnings
    assert any("Payload.xml" in warning for warning in project.warnings)


def test_missing_manifest_and_oem_use_empty_defaults() -> None:
    project = load_smc2(_zip_bytes({"empty.txt": "synthetic"}))

    assert project.solution_name == ""
    assert project.controller_model == ""
    assert project.devices == []
    assert project.global_variables == []
    assert project.warnings == []


def test_empty_xml_non_variable_slwd_and_malformed_ladder_line_do_not_crash() -> None:
    source = _zip_bytes(
        {
            "Empty.xml": b"",
            "NonVariables.xml": "[SLWD version=1.0]\n_EN=It\n++N=Sample\tD=BOOL\n",
            "Ladder.xml": '{"CLs": []}\n{not valid json}\n',
        }
    )

    project = load_smc2(source)

    assert project.global_variables == []
    assert any("Invalid JSON line" in warning for warning in project.warnings)


def test_corrupted_bytes_raise_bad_zip_file() -> None:
    with pytest.raises(zipfile.BadZipFile):
        load_smc2(b"not a zip archive")


def test_spanish_rendering_and_english_fallback() -> None:
    project = Smc2Project(solution_name="Synthetic")

    spanish = render_html_dossier(project, lang="es")
    fallback = render_html_dossier(project, lang="fr")

    assert "Resumen" in spanish
    assert 'lang="es"' in spanish
    assert "Overview" in fallback
    assert 'lang="en"' in fallback


def test_i18n_key_parity() -> None:
    assert set(I18N["en"]) == set(I18N["es"])


def test_malformed_ladder_payloads_parse_cleanly() -> None:
    assert parse_ladder("{not valid json", "ndjson") == []
    assert parse_ladder("<LadderDiagram><Rung>", "xml") == []


def test_empty_xref_is_empty() -> None:
    assert build_xref(Smc2Project()) == []


def test_identical_diff_is_empty_and_spanish_rendering() -> None:
    project = Smc2Project(solution_name="Synthetic")

    diff = diff_projects(project, project)

    assert diff.metadata_changes == []
    assert diff.pous == []
    assert diff.global_variables == []
    assert diff.data_types == []
    assert diff.axes == []
    assert diff.servos == []
    assert diff.tasks == []
    assert diff.hmi_pages == []
    html_out = render_diff_html(diff, lang="es")
    assert "Diferencias open-smc2" in html_out
    assert 'lang="es"' in html_out


def test_empty_plcopen_export_is_valid_xml() -> None:
    root = ET.fromstring(export_plcopen_xml(Smc2Project()))
    assert root.tag.endswith("project") or "project" in root.tag
