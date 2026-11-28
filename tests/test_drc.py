from pcb_ai.drc import run_drc
from pcb_ai.models import Component, Design, Pin


def test_drc_detects_component_outside_board():
    r = Component("R1", "10k", "R_0603", [Pin("1", "A"), Pin("2", "B")],
                  x_mm=0.2, y_mm=0.2)
    issues = run_drc(Design("edge", [r], [], board=__import__(
        "pcb_ai.models", fromlist=["Board"]).Board(10, 10)))
    assert any(i.code in {"DRC_COMPONENT_OUTSIDE", "DRC_PAD_OUTSIDE"} for i in issues)


def test_drc_accepts_separated_components():
    a = Component("R1", "10k", "R_0603", [Pin("1", "A"), Pin("2", "B")],
                  x_mm=5, y_mm=5)
    b = Component("R2", "10k", "R_0603", [Pin("1", "A"), Pin("2", "B")],
                  x_mm=15, y_mm=5)
    issues = run_drc(Design("clear", [a, b], []))
    assert not any(i.severity == "error" for i in issues)
