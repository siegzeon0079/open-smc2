"""Focused unit tests for OS7.7 security hardening guards."""

from __future__ import annotations

import io
import zipfile

import pytest

from open_smc2.csv_export import export_variables_csv, sanitize_csv_cell
from open_smc2.limits import check_zip_limits, parse_xml_safe, validate_zip_member_path
from open_smc2.project import Smc2Project, VariableInfo
from open_smc2.tia_migration import render_tia_tag_table_csv


def _make_zip_bytes(names: list[str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name in names:
            zf.writestr(name, b"ok")
    return buf.getvalue()


@pytest.mark.parametrize(
    "bad_path",
    [
        "",
        "../evil.xml",
        "dir/../../evil.xml",
        "/etc/passwd",
        "\\windows\\system32\\cmd.exe",
        "C:\\evil.xml",
        "good\x00evil.xml",
    ],
)
def test_validate_zip_member_path_rejects_traversal_and_absolute(bad_path: str) -> None:
    with pytest.raises(ValueError):
        validate_zip_member_path(bad_path)


def test_check_zip_limits_rejects_traversal_member() -> None:
    data = _make_zip_bytes(["ok.xml", "../escape.xml"])
    with (
        zipfile.ZipFile(io.BytesIO(data), "r") as zf,
        pytest.raises(ValueError, match="traversal"),
    ):
        check_zip_limits(zf)


def test_check_zip_limits_accepts_valid_relative_members() -> None:
    data = _make_zip_bytes(["project.manifest", "dir/sub/data.xml"])
    with zipfile.ZipFile(io.BytesIO(data), "r") as zf:
        check_zip_limits(zf)


@pytest.mark.parametrize(
    "payload",
    [
        '<!DOCTYPE foo [<!ENTITY xxe "boom">]><root/>',
        "<!doctype html><root/>",
        '<?xml version="1.0"?><!ENTITY test "x"><root/>',
    ],
)
def test_parse_xml_safe_rejects_dtd_and_entity(payload: str) -> None:
    with pytest.raises(ValueError, match="DTD/ENTITY"):
        parse_xml_safe(payload)


def test_parse_xml_safe_accepts_valid_xml() -> None:
    root = parse_xml_safe('<root id="1"><child>ok</child></root>')
    assert root.tag == "root"
    assert root.findtext("child") == "ok"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("=SUM(A1:A2)", "'=SUM(A1:A2)"),
        ("+cmd|' /C calc'!A0", "'+cmd|' /C calc'!A0"),
        ("-cmd|' /C calc'!A0", "'-cmd|' /C calc'!A0"),
        ("@SUM(1+1)", "'@SUM(1+1)"),
        ("\t=1+1", "'\t=1+1"),
        ("\r=1+1", "'\r=1+1"),
        ("-42", "-42"),
        ("-3.14", "-3.14"),
        ("-1.5e-3", "-1.5e-3"),
        ("normal_tag", "normal_tag"),
        (-12, -12),
        (3.5, 3.5),
    ],
)
def test_sanitize_csv_cell(raw: object, expected: object) -> None:
    assert sanitize_csv_cell(raw) == expected


def test_csv_exporters_neutralize_formula_injection() -> None:
    project = Smc2Project()
    project.global_variables.append(
        VariableInfo(
            name="=EVIL",
            data_type="INT",
            initial_value="-42",
            comment="@cmd",
        )
    )
    vars_csv = export_variables_csv(project)
    assert "'=EVIL" in vars_csv
    assert "'@cmd" in vars_csv
    assert ",-42," in vars_csv

    tia_csv = render_tia_tag_table_csv(project)
    assert "'=EVIL" in tia_csv
    assert "'@cmd" in tia_csv
