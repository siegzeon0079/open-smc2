"""Synthetic unit tests for nested-ZIP .xml sniffing and NX-SL5x00 SafetyInfo detection."""

from __future__ import annotations

import io
import zipfile

from open_smc2 import load_smc2


def _make_zip_bytes(entries: dict[str, bytes | str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, content in entries.items():
            data = content.encode("utf-8") if isinstance(content, str) else content
            zf.writestr(name, data)
    return buf.getvalue()


def test_nested_zip_xml_skipped_cleanly_without_decode_errors() -> None:
    inner_zip = _make_zip_bytes({"inner.txt": "opaque safety payload"})
    archive = _make_zip_bytes(
        {
            "nested_payload.xml": inner_zip,
        }
    )
    project = load_smc2(archive)
    assert project.safety.present is True
    assert project.safety.nested_zip_xml_count == 1
    assert not any("Failed to read member" in w for w in project.warnings)
    assert not any("Failed to parse member" in w for w in project.warnings)
    assert any("metadata only" in w for w in project.warnings)


def test_safety_info_populated_from_manifest_oem_and_blobs() -> None:
    manifest = """<?xml version="1.0" encoding="utf-8"?>
<SolutionManifest>
  <Solution solutionName="SafetyDemo" id="11111111-1111-1111-1111-111111111111" />
  <ApplicationFeature name="SetUnit NX102-9000 Ver. 1.50" />
  <ApplicationFeature name="Safety_SL5x00_V1_3" />
  <ApplicationFeature name="Safety_SL5x00_V1_4" />
</SolutionManifest>
"""
    oem = """<?xml version="1.0" encoding="utf-8"?>
<Entities>
  <Entity id="e1" name="MainCPU" type="Device" subtype="NX102" />
  <Entity id="e2" name="CipConn1" type="EipSafetyConnectionSettings" subtype="" />
  <Entity id="e3" name="CipDev1" type="CipSafetyDevice" subtype="" />
  <Entity id="e4" name="CipTgt1" type="CipSafetyTarget" subtype="" />
  <Entity id="e5" name="Fsoe1" type="SafetySlave" subtype="" />
  <Entity id="e6" name="Mon1" type="MotionSafetyMonitoring" subtype="" />
</Entities>
"""
    inner_zip = _make_zip_bytes({"data.bin": b"\x00\x01\x02\x03"})
    safety_header = bytes.fromhex("21 1D 30 85 6A FC 6F 07") + b"\x00" * 16

    archive = _make_zip_bytes(
        {
            "project.manifest": manifest,
            "project.oem": oem,
            "safety_pkg.xml": inner_zip,
            "logic.bin": safety_header,
            "logic.meta": safety_header,
            "logic.model": b"\x00\x01\x00\x00\x00\xff\xff\xff\xff",
        }
    )

    project = load_smc2(archive)
    safety = project.safety
    assert safety.present is True
    assert safety.features == ["Safety_SL5x00_V1_3", "Safety_SL5x00_V1_4"]
    assert safety.cip_safety_count == 3
    assert safety.fsoe_slave_count == 2
    assert safety.nested_zip_xml_count == 1
    assert safety.binary_blob_count == 3
    assert any("NX-SL5x00" in w and "metadata only" in w for w in project.warnings)
    assert safety.to_dict()["present"] is True
    assert project.to_dict()["safety"]["binary_blob_count"] == 3


def test_non_safety_archive_leaves_safety_present_false() -> None:
    manifest = """<?xml version="1.0" encoding="utf-8"?>
<SolutionManifest>
  <Solution solutionName="StandardDemo" id="22222222-2222-2222-2222-222222222222" />
  <ApplicationFeature name="SetUnit NJ501-1500 Ver. 1.40" />
</SolutionManifest>
"""
    oem = """<?xml version="1.0" encoding="utf-8"?>
<Entities>
  <Entity id="e1" name="MainCPU" type="Device" subtype="NJ501" />
</Entities>
"""
    archive = _make_zip_bytes(
        {
            "project.manifest": manifest,
            "project.oem": oem,
        }
    )
    project = load_smc2(archive)
    assert project.safety.present is False
    assert project.safety.features == []
    assert project.safety.cip_safety_count == 0
    assert project.safety.fsoe_slave_count == 0
    assert project.safety.nested_zip_xml_count == 0
    assert project.safety.binary_blob_count == 0
    assert not any("NX-SL5x00" in w for w in project.warnings)
