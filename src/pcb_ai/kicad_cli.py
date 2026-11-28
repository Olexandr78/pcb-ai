"""Integration with the official KiCad command-line tools.

PCB-AI's own checks are useful during drafting. This module delegates final electrical,
geometric and manufacturing operations to KiCad when it is installed, rather than pretending
that the lightweight internal exporters are production CAM tools.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import shutil
import subprocess


class KiCadCLIError(RuntimeError):
    """KiCad is missing or rejected a requested operation."""


@dataclass(frozen=True)
class KiCadResult:
    operation: str
    command: tuple[str, ...]
    returncode: int
    stdout: str
    stderr: str
    output: Path | None = None


def find_kicad_cli(executable: str | None = None) -> str:
    """Resolve kicad-cli from PATH or an explicitly supplied executable."""
    candidate = executable or "kicad-cli"
    resolved = shutil.which(candidate)
    if resolved:
        return resolved
    path = Path(candidate).expanduser()
    if path.is_file():
        return str(path.resolve())
    raise KiCadCLIError(
        "kicad-cli was not found. Install KiCad and add its bin directory to PATH, "
        "or pass --kicad-cli with the full executable path."
    )


def _run(operation: str, args: list[str], *, executable: str | None = None,
         output: Path | None = None) -> KiCadResult:
    cli = find_kicad_cli(executable)
    command = (cli, *args)
    completed = subprocess.run(command, capture_output=True, text=True, check=False)
    result = KiCadResult(operation, command, completed.returncode,
                         completed.stdout, completed.stderr, output)
    if completed.returncode:
        detail = (completed.stderr or completed.stdout).strip()
        raise KiCadCLIError(
            f"KiCad {operation} failed (exit {completed.returncode}): "
            f"{detail or 'no diagnostic output'}"
        )
    return result


def pcb_drc(board: str | Path, *, report: str | Path | None = None,
            executable: str | None = None) -> KiCadResult:
    """Run KiCad's native PCB design-rule checker."""
    source = Path(board).resolve()
    if not source.is_file():
        raise KiCadCLIError(f"PCB board file does not exist: {source}")
    args = ["pcb", "drc", "--severity-all"]
    output = Path(report).resolve() if report else None
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        args += ["-o", str(output)]
    args.append(str(source))
    return _run("PCB DRC", args, executable=executable, output=output)


def schematic_erc(schematic: str | Path, *, report: str | Path | None = None,
                  executable: str | None = None) -> KiCadResult:
    """Run KiCad's native schematic electrical-rule checker."""
    source = Path(schematic).resolve()
    if not source.is_file():
        raise KiCadCLIError(f"Schematic file does not exist: {source}")
    args = ["sch", "erc"]
    output = Path(report).resolve() if report else None
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        args += ["-o", str(output)]
    args.append(str(source))
    return _run("schematic ERC", args, executable=executable, output=output)


def export_manufacturing(board: str | Path, destination: str | Path, *,
                         executable: str | None = None, step: bool = True) -> list[KiCadResult]:
    """Export Gerber layers, Excellon drill data and optionally a STEP assembly via KiCad."""
    source = Path(board).resolve()
    if not source.is_file():
        raise KiCadCLIError(f"PCB board file does not exist: {source}")
    out = Path(destination).resolve()
    out.mkdir(parents=True, exist_ok=True)
    results = [
        _run("Gerber export", [
            "pcb", "export", "gerbers", "-o", str(out) + str(Path("/")),
            "--layers", "F.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts",
            str(source),
        ], executable=executable, output=out),
        _run("Excellon drill export", [
            "pcb", "export", "drill", "-o", str(out) + str(Path("/")),
            "--format", "excellon", "--excellon-units", "mm", str(source),
        ], executable=executable, output=out),
    ]
    if step:
        step_path = out / (source.stem + ".step")
        results.append(_run("STEP export", [
            "pcb", "export", "step", "-o", str(step_path), str(source),
        ], executable=executable, output=step_path))
    return results
