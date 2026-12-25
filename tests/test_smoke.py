from __future__ import annotations

import open_smc2
from open_smc2 import cli


def test_version_is_defined() -> None:
    assert open_smc2.__version__ == "0.1.0-dev"


def test_cli_version_flag(capsys) -> None:
    code = cli.main(["--version"])
    captured = capsys.readouterr()
    assert code == 0
    assert captured.out.strip() == f"open-smc2 {open_smc2.__version__}"
