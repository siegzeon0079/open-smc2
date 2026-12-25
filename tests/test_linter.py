from __future__ import annotations

import json
from pathlib import Path

from test_project import _classic_nj301_fixture

from open_smc2 import (
    LadderSection,
    LintFinding,
    PouInfo,
    Smc2Project,
    TaskInfo,
    VariableInfo,
    cli,
    lint_project,
    render_lint_json,
    render_lint_markdown,
    render_lint_sarif,
    summarize_lint,
)


def _ndjson_rungs(*rungs: dict) -> str:
    return "\n".join(json.dumps(r) for r in rungs)


def test_os001_duplicate_output_coil() -> None:
    payload = _ndjson_rungs(
        {
            "CLs": [
                {"__type": "LD", "Var": "StartBtn", "X": 0, "Y": 0},
                {"__type": "ST", "Var": "MotorOut", "X": 1, "Y": 0},
            ],
            "VLs": [],
        },
        {
            "CLs": [
                {"__type": "LD", "Var": "AutoBtn", "X": 0, "Y": 0},
                {"__type": "ST", "Var": "MotorOut", "X": 1, "Y": 0},
            ],
            "VLs": [],
        },
    )
    proj = Smc2Project(
        solution_name="DupCoil",
        programs=[
            PouInfo(
                name="Main",
                kind="Program",
                language="LAD",
                ladder_format="ndjson",
                rung_count=2,
                raw_ladder_payload=payload,
                sections=[LadderSection(name="Main", ladder_format="ndjson", rung_count=2, raw_payload=payload)],
            )
        ],
    )
    findings = [f for f in lint_project(proj) if f.rule_id == "OS001"]
    assert len(findings) == 2
    assert all(f.severity == "warning" for f in findings)
    assert all("MotorOut" in f.message for f in findings)
    assert all("duplicada" in f.message_es for f in findings)


def test_os001_ignores_set_and_reset_coils() -> None:
    payload = _ndjson_rungs(
        {
            "CLs": [
                {"__type": "LD", "Var": "StartBtn", "X": 0, "Y": 0},
                {"__type": "ST", "Var": "LatchBit", "X": 1, "Y": 0, "S": True},
            ],
            "VLs": [],
        },
        {
            "CLs": [
                {"__type": "LD", "Var": "StopBtn", "X": 0, "Y": 0},
                {"__type": "ST", "Var": "LatchBit", "X": 1, "Y": 0, "RS": True},
            ],
            "VLs": [],
        },
    )
    proj = Smc2Project(
        solution_name="SetReset",
        programs=[
            PouInfo(
                name="Main",
                kind="Program",
                language="LAD",
                ladder_format="ndjson",
                rung_count=2,
                raw_ladder_payload=payload,
                sections=[LadderSection(name="Main", ladder_format="ndjson", rung_count=2, raw_payload=payload)],
            )
        ],
    )
    assert [f for f in lint_project(proj) if f.rule_id == "OS001"] == []


def test_os002_unused_global_variable() -> None:
    proj = Smc2Project(
        solution_name="UnusedGlobal",
        programs=[
            PouInfo(name="Main", kind="Program", language="ST", st_source="UsedVar := TRUE;\n"),
        ],
        global_variables=[
            VariableInfo(name="UsedVar", data_type="BOOL", group="VAR_GLOBAL"),
            VariableInfo(name="OrphanGlobal", data_type="INT", group="VAR_GLOBAL"),
            VariableInfo(name="_BuiltInFlag", data_type="BOOL", group="VAR_GLOBAL", is_controller_var=True),
        ],
    )
    findings = [f for f in lint_project(proj) if f.rule_id == "OS002"]
    assert len(findings) == 1
    assert findings[0].severity == "info"
    assert findings[0].pou == "GLOBAL"
    assert "OrphanGlobal" in findings[0].message


def test_os003_unused_local_variable() -> None:
    proj = Smc2Project(
        solution_name="UnusedLocal",
        programs=[
            PouInfo(
                name="ProgA",
                kind="Program",
                language="ST",
                st_source="UsedLocal := 1;\n",
                variables=[
                    VariableInfo(name="UsedLocal", data_type="INT", group="VAR"),
                    VariableInfo(name="UnusedLocal", data_type="BOOL", group="VAR"),
                ],
            )
        ],
    )
    findings = [f for f in lint_project(proj) if f.rule_id == "OS003"]
    assert len(findings) == 1
    assert findings[0].severity == "info"
    assert findings[0].pou == "ProgA"
    assert "UnusedLocal" in findings[0].message


def test_os004_empty_pou_and_empty_rung() -> None:
    empty_rung_payload = _ndjson_rungs({"CLs": [], "VLs": []})
    proj = Smc2Project(
        solution_name="EmptyChecks",
        programs=[
            PouInfo(name="EmptyPou", kind="Program", language="ST", st_source="   \n"),
            PouInfo(
                name="EmptyRungPou",
                kind="Program",
                language="LAD",
                ladder_format="ndjson",
                rung_count=1,
                raw_ladder_payload=empty_rung_payload,
                sections=[
                    LadderSection(
                        name="Sec1",
                        ladder_format="ndjson",
                        rung_count=1,
                        raw_payload=empty_rung_payload,
                    )
                ],
            ),
        ],
    )
    findings = [f for f in lint_project(proj) if f.rule_id == "OS004"]
    assert len(findings) == 2
    pous = {f.pou for f in findings}
    assert pous == {"EmptyPou", "EmptyRungPou"}
    assert all(f.severity == "warning" for f in findings)


def test_os005_unresolved_block_call_vs_standard_prefix() -> None:
    payload = _ndjson_rungs(
        {
            "CLs": [
                {"__type": "LD", "Var": "EnBit", "X": 0, "Y": 0},
                {"__type": "FB", "Name": "TON_Delay", "X": 1, "Y": 0},
                {"__type": "FB", "Name": "MC_MoveAbsolute", "X": 2, "Y": 0},
                {"__type": "FB", "Name": "KnownFb", "X": 3, "Y": 0},
                {"__type": "FB", "Name": "MysteryBlock", "X": 4, "Y": 0},
            ],
            "VLs": [],
        }
    )
    proj = Smc2Project(
        solution_name="BlockCalls",
        programs=[
            PouInfo(
                name="Main",
                kind="Program",
                language="LAD",
                ladder_format="ndjson",
                rung_count=1,
                raw_ladder_payload=payload,
                sections=[LadderSection(name="Main", ladder_format="ndjson", rung_count=1, raw_payload=payload)],
            )
        ],
        function_blocks=[
            PouInfo(name="KnownFb", kind="FunctionBlock", language="ST", st_source="Out := In;\n"),
        ],
    )
    findings = [f for f in lint_project(proj) if f.rule_id == "OS005"]
    assert len(findings) == 1
    assert findings[0].severity == "warning"
    assert "MysteryBlock" in findings[0].message


def test_os006_unassigned_program_pou() -> None:
    proj = Smc2Project(
        solution_name="Unscheduled",
        programs=[
            PouInfo(name="ScheduledProg", kind="Program", language="ST", st_source="A := TRUE;\n"),
            PouInfo(name="OrphanProg", kind="Program", language="ST", st_source="B := TRUE;\n"),
        ],
        tasks=[
            TaskInfo(name="PrimaryTask", programs=["ScheduledProg"]),
        ],
    )
    findings = [f for f in lint_project(proj) if f.rule_id == "OS006"]
    assert len(findings) == 1
    assert findings[0].severity == "warning"
    assert findings[0].pou == "OrphanProg"

    # No OS006 when project.tasks is empty
    proj_no_tasks = Smc2Project(
        solution_name="NoTasks",
        programs=[PouInfo(name="OrphanProg", kind="Program", language="ST", st_source="B := TRUE;\n")],
    )
    assert [f for f in lint_project(proj_no_tasks) if f.rule_id == "OS006"] == []


def test_render_lint_markdown_json_and_sarif() -> None:
    proj = Smc2Project(
        solution_name="ExportDemo",
        programs=[PouInfo(name="EmptyProg", kind="Program", language="ST", st_source="")],
    )
    findings = lint_project(proj)
    summary = summarize_lint(findings)
    assert summary["warnings"] >= 1
    assert summary["by_rule"]["OS004"] == 1

    md_en = render_lint_markdown(proj, findings, lang="en")
    assert "# Lint Report: ExportDemo" in md_en
    assert "`OS004`" in md_en

    md_es = render_lint_markdown(proj, findings, lang="es")
    assert "# Informe de diagnóstico: ExportDemo" in md_es
    assert "POU vacía" in md_es

    js_data = json.loads(render_lint_json(proj, findings))
    assert js_data["project"] == "ExportDemo"
    assert js_data["summary"]["warnings"] == summary["warnings"]
    assert len(js_data["findings"]) == len(findings)

    sarif = json.loads(render_lint_sarif(proj, findings, source_uri="C:\\secret\\path\\demo.smc2"))
    assert sarif["version"] == "2.1.0"
    assert sarif["$schema"] == "https://json.schemastore.org/sarif-2.1.0.json"
    run = sarif["runs"][0]
    assert run["tool"]["driver"]["name"] == "open-smc2"
    assert len(run["tool"]["driver"]["rules"]) == 6
    assert len(run["results"]) == len(findings)
    uri = run["results"][0]["locations"][0]["physicalLocation"]["artifactLocation"]["uri"]
    assert uri == "demo.smc2"
    assert "primaryLocationLineHash" in run["results"][0]["partialFingerprints"]


def test_cli_lint_formats_output_and_fail_on_error(tmp_path: Path, capsys, monkeypatch) -> None:
    smc2_path = tmp_path / "classic.smc2"
    smc2_path.write_bytes(_classic_nj301_fixture())

    md_out = tmp_path / "report.md"
    json_out = tmp_path / "report.json"
    sarif_out = tmp_path / "report.sarif"

    assert cli.main(["lint", str(smc2_path), "--format", "md", "-o", str(md_out)]) == 0
    assert md_out.is_file()
    assert "# Lint Report:" in md_out.read_text(encoding="utf-8")

    assert cli.main(["lint", str(smc2_path), "--format", "json", "-o", str(json_out)]) == 0
    assert json.loads(json_out.read_text(encoding="utf-8"))["summary"]

    assert cli.main(["lint", str(smc2_path), "--format", "sarif", "-o", str(sarif_out)]) == 0
    sarif = json.loads(sarif_out.read_text(encoding="utf-8"))
    assert sarif["version"] == "2.1.0"
    assert len(sarif["runs"][0]["tool"]["driver"]["rules"]) == 6

    # Without errors, --fail-on-error exits 0
    assert cli.main(["lint", str(smc2_path), "--format", "md", "--fail-on-error"]) == 0
    capsys.readouterr()

    # With an error finding, --fail-on-error exits 1
    fake_err = [
        LintFinding(
            rule_id="OS001",
            severity="error",
            pou="Main",
            location="R0",
            message="Simulated error",
            message_es="Error simulado",
        )
    ]
    monkeypatch.setattr(cli, "lint_project", lambda _proj: fake_err)
    assert cli.main(["lint", str(smc2_path), "--format", "md", "--fail-on-error"]) == 1
