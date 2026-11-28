"""Footprint geometry and component-pad coordinate resolution.

Coordinates are millimetres. Built-ins are intentionally small starter footprints; production
designs should use verified manufacturer/library footprints before fabrication.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Iterable

from .models import Component, Design
from .routing import Pad, Point


@dataclass(frozen=True)
class FootprintPad:
    number: str
    x_mm: float
    y_mm: float
    width_mm: float
    height_mm: float
    shape: str = "rect"


@dataclass(frozen=True)
class Footprint:
    name: str
    pads: tuple[FootprintPad, ...]
    body: tuple[float, float, float, float]


# Pad positions and body extents are local to the footprint origin. These are nominal
# routing geometries, not fabrication-certified library data.
BUILTIN_FOOTPRINTS: dict[str, Footprint] = {
    "R_0603": Footprint("R_0603", (
        FootprintPad("1", -0.8, 0, 0.9, 0.95), FootprintPad("2", 0.8, 0, 0.9, 0.95)
    ), (-1.55, -0.85, 1.55, 0.85)),
    "C_0603": Footprint("C_0603", (
        FootprintPad("1", -0.8, 0, 0.9, 0.95), FootprintPad("2", 0.8, 0, 0.9, 0.95)
    ), (-1.55, -0.85, 1.55, 0.85)),
    "R_0805": Footprint("R_0805", (
        FootprintPad("1", -1.0, 0, 1.1, 1.4), FootprintPad("2", 1.0, 0, 1.1, 1.4)
    ), (-1.9, -1.0, 1.9, 1.0)),
    "C_0805": Footprint("C_0805", (
        FootprintPad("1", -1.0, 0, 1.1, 1.4), FootprintPad("2", 1.0, 0, 1.1, 1.4)
    ), (-1.9, -1.0, 1.9, 1.0)),
    "SOT-23": Footprint("SOT-23", (
        FootprintPad("1", -0.95, 0.95, 0.8, 0.6),
        FootprintPad("2", 0.95, 0.95, 0.8, 0.6),
        FootprintPad("3", 0, -1.0, 0.8, 0.6),
    ), (-1.5, -1.5, 1.5, 1.5)),
    "DIP-8": Footprint("DIP-8", tuple(
        [FootprintPad(str(i + 1), -3.81, 3.81 - i * 2.54, 1.8, 1.8) for i in range(4)]
        + [FootprintPad(str(i + 5), 3.81, -3.81 + i * 2.54, 1.8, 1.8) for i in range(4)]
    ), (-5.5, -5.5, 5.5, 5.5)),
}


class FootprintError(ValueError):
    """A component has no usable footprint geometry."""


def get_footprint(name: str) -> Footprint:
    key = name.rsplit(":", 1)[-1]
    try:
        return BUILTIN_FOOTPRINTS[key]
    except KeyError as exc:
        raise FootprintError(
            f"unknown footprint {name!r}; available built-ins: {', '.join(sorted(BUILTIN_FOOTPRINTS))}"
        ) from exc


def transform_pad(component: Component, pad: FootprintPad) -> Point:
    angle = math.radians(component.rotation_deg)
    x = pad.x_mm * math.cos(angle) - pad.y_mm * math.sin(angle)
    y = pad.x_mm * math.sin(angle) + pad.y_mm * math.cos(angle)
    if component.side.lower() in {"bottom", "back", "b.cu"}:
        x = -x
    return Point(round(component.x_mm + x, 4), round(component.y_mm + y, 4))


def resolve_design_pads(design: Design) -> tuple[list[Pad], list[tuple[float, float, float, float]]]:
    """Resolve all connected net nodes to world-space pads and component body keepouts."""
    components = {component.reference: component for component in design.components}
    pads_by_ref: dict[str, dict[str, Point]] = {}
    keepouts: list[tuple[float, float, float, float]] = []
    for component in design.components:
        footprint = get_footprint(component.footprint)
        footprint_pads = {pad.number: transform_pad(component, pad) for pad in footprint.pads}
        pads_by_ref[component.reference] = footprint_pads
        corners = [
            transform_pad(component, FootprintPad("_", x, y, 0, 0))
            for x, y in ((footprint.body[0], footprint.body[1]),
                         (footprint.body[0], footprint.body[3]),
                         (footprint.body[2], footprint.body[1]),
                         (footprint.body[2], footprint.body[3]))
        ]
        keepouts.append((
            min(point.x for point in corners), min(point.y for point in corners),
            max(point.x for point in corners), max(point.y for point in corners),
        ))

    resolved: list[Pad] = []
    for net in design.nets:
        for reference, pin_number in net.nodes:
            if reference not in components:
                raise FootprintError(f"net {net.name}: unknown component {reference}")
            position = pads_by_ref[reference].get(pin_number)
            if position is None:
                raise FootprintError(
                    f"net {net.name}: {reference}.{pin_number} is absent from "
                    f"footprint {components[reference].footprint}"
                )
            resolved.append(Pad(reference, pin_number, position, net.name))
    return resolved, keepouts


def footprint_names() -> tuple[str, ...]:
    return tuple(sorted(BUILTIN_FOOTPRINTS))
