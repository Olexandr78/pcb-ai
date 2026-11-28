import pytest

from pcb_ai.footprints import (
    FootprintError, footprint_names, get_footprint, resolve_design_pads, transform_pad,
)
from pcb_ai.models import Component, Design, Net, Pin
from pcb_ai.routing import Point


def component(reference="R1", footprint="R_0603", x=10, y=10, rotation=0, side="top"):
    return Component(reference, "10k", footprint, [Pin("1", "A"), Pin("2", "B")],
                     x_mm=x, y_mm=y, rotation_deg=rotation, side=side)


def test_builtin_footprints_are_discoverable():
    assert "R_0603" in footprint_names()
    assert len(get_footprint("Package:R_0603").pads) == 2


def test_pad_transform_applies_rotation_and_translation():
    pad = get_footprint("R_0603").pads[0]
    point = transform_pad(component(rotation=90), pad)
    assert point.x == 10
    assert point.y == 9.2


def test_bottom_side_mirrors_x():
    pad = get_footprint("R_0603").pads[0]
    assert transform_pad(component(side="bottom"), pad) == Point(10.8, 10)


def test_resolve_design_pads_uses_component_placement():
    r1 = component()
    r2 = component("R2", x=20)
    design = Design("test", [r1, r2], [Net("N1", (("R1", "1"), ("R2", "2")))])
    pads, keepouts = resolve_design_pads(design)
    assert [(pad.reference, pad.pin) for pad in pads] == [("R1", "1"), ("R2", "2")]
    assert pads[0].position == Point(9.2, 10)
    assert pads[1].position == Point(20.8, 10)
    assert len(keepouts) == 2


def test_unknown_footprint_fails_loudly():
    with pytest.raises(FootprintError, match="unknown footprint"):
        get_footprint("MysteryPart")
