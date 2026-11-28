from pcb_ai.kicad import render_kicad_pcb
from pcb_ai.models import Component, Design, Net, Pin
from pcb_ai.routing import Point, Track


def sample():
    r1 = Component("R1", "10k", "R_0603",
                   [Pin("1", "A"), Pin("2", "B")], x_mm=10, y_mm=10)
    r2 = Component("R2", "1k", "R_0603",
                   [Pin("1", "A"), Pin("2", "B")], x_mm=20, y_mm=10)
    return Design("KiCad export test", [r1, r2],
                  [Net("SIGNAL", (("R1", "2"), ("R2", "1")))])


def test_kicad_export_contains_editable_footprints_and_nets():
    result = render_kicad_pcb(sample())
    assert result.startswith('(kicad_pcb (version 20241229)')
    assert '(footprint "PCB_AI:R_0603"' in result
    assert '(property "Reference" "R1"' in result
    assert '(net 1 "SIGNAL")' in result
    assert '(net 1 "SIGNAL"))' in result
    assert '(pad "2" smd rect' in result
    assert '(layer "Edge.Cuts")' in result


def test_dip_footprint_exports_through_hole_pads():
    component = Component("U1", "IC", "DIP-8",
                          [Pin(str(i), f"P{i}") for i in range(1, 9)],
                          x_mm=15, y_mm=15)
    result = render_kicad_pcb(Design("DIP", [component], []))
    assert '(pad "1" thru_hole circle' in result
    assert '(drill 0.9)' in result
    assert '(attr smd)' not in result


def test_kicad_export_rejects_pin_assigned_to_two_nets():
    component = Component("R1", "10k", "R_0603", [Pin("1", "A"), Pin("2", "B")])
    design = Design("invalid", [component], [
        Net("A", (("R1", "1"), ("R1", "2"))),
        Net("B", (("R1", "1"), ("R1", "2"))),
    ])
    try:
        render_kicad_pcb(design)
    except ValueError as error:
        assert "multiple nets" in str(error)
    else:
        raise AssertionError("expected duplicate net membership to be rejected")



def test_kicad_export_includes_routed_copper_segments():
    track = Track("SIGNAL", "F.Cu", 0.25,
                  (Point(10, 10), Point(12, 10), Point(12, 15)))
    result = render_kicad_pcb(sample(), [track])
    assert result.count("(segment ") == 2
    assert '(layer "F.Cu") (net 1)' in result
