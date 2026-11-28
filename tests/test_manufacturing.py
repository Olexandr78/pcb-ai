from pathlib import Path

from pcb_ai.manufacturing import export_gerbers
from pcb_ai.models import Component, Design, Pin
from pcb_ai.routing import Point, Track


def test_gerber_export_creates_copper_mask_paste_outline_and_drill(tmp_path: Path):
    smd = Component("R1", "10k", "R_0603",
                    [Pin("1", "A"), Pin("2", "B")], x_mm=10, y_mm=10)
    through_hole = Component("U1", "IC", "DIP-8",
                              [Pin(str(i), f"P{i}") for i in range(1, 9)],
                              x_mm=20, y_mm=15)
    design = Design("Manufacturing test", [smd, through_hole], [])
    track = Track("N1", "F.Cu", 0.25, (Point(9.2, 10), Point(12, 10)))
    files = export_gerbers(design, tmp_path, [track])
    names = {path.name for path in files}
    assert {"F_Cu.gbr", "B_Cu.gbr", "F_Mask.gbr", "B_Mask.gbr",
            "F_Paste.gbr", "B_Paste.gbr", "F_Silkscreen.gbr",
            "Edge_Cuts.gbr", "PTH.drl"} <= names
    copper = (tmp_path / "F_Cu.gbr").read_text()
    assert "D01*" in copper
    assert "D03*" in copper
    assert "M02*" in copper
    drill = (tmp_path / "PTH.drl").read_text()
    assert "T1C0.900" in drill
    assert drill.count("X") == 8
