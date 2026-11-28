from pathlib import Path
from unittest.mock import patch
import subprocess

import pytest

from pcb_ai.kicad_cli import (
    KiCadCLIError, export_manufacturing, find_kicad_cli, pcb_drc, schematic_erc,
)


def test_missing_kicad_cli_is_actionable():
    with patch("pcb_ai.kicad_cli.shutil.which", return_value=None):
        with pytest.raises(KiCadCLIError, match="Install KiCad"):
            find_kicad_cli("kicad-cli")


def test_pcb_drc_invokes_native_checker(tmp_path):
    board = tmp_path / "board.kicad_pcb"
    board.write_text("(kicad_pcb)", encoding="utf-8")
    report = tmp_path / "reports" / "drc.txt"
    completed = subprocess.CompletedProcess(["kicad-cli"], 0, "DRC complete", "")
    with (\n        patch("pcb_ai.kicad_cli.find_kicad_cli", return_value="kicad-cli"),\n        patch("pcb_ai.kicad_cli.subprocess.run", return_value=completed) as run,\n    ):
        result = pcb_drc(board, report=report)
    assert result.returncode == 0
    assert result.output == report.resolve()
    command = run.call_args.args[0]
    assert command[:3] == ["kicad-cli", "pcb", "drc"]
    assert str(board.resolve()) == command[-1]
    assert report.parent.is_dir()


def test_schematic_erc_requires_existing_file(tmp_path):
    with pytest.raises(KiCadCLIError, match="does not exist"):
        schematic_erc(tmp_path / "missing.kicad_sch")


def test_manufacturing_runs_gerber_drill_and_step(tmp_path):
    board = tmp_path / "board.kicad_pcb"
    board.write_text("(kicad_pcb)", encoding="utf-8")
    completed = subprocess.CompletedProcess(["kicad-cli"], 0, "", "")
    with patch("pcb_ai.kicad_cli.find_kicad_cli", return_value="kicad-cli"), \\
         patch("pcb_ai.kicad_cli.subprocess.run", return_value=completed) as run:
        results = export_manufacturing(board, tmp_path / "cam")
    assert [item.operation for item in results] == [
        "Gerber export", "Excellon drill export", "STEP export"
    ]
    assert run.call_count == 3
    assert (tmp_path / "cam").is_dir()
