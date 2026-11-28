"""Geometric design-rule checks for placed components and footprint pads."""
from __future__ import annotations

from dataclasses import dataclass

from .footprints import FootprintError, get_footprint, transform_pad
from .models import Design


@dataclass(frozen=True)
class DRCIssue:
    severity: str
    code: str
    message: str


def _overlap(a: tuple[float, float, float, float],
             b: tuple[float, float, float, float], clearance: float = 0.0) -> bool:
    return not (a[2] + clearance <= b[0] or b[2] + clearance <= a[0]
                or a[3] + clearance <= b[1] or b[3] + clearance <= a[1])


def run_drc(design: Design, *, copper_clearance_mm: float = 0.2) -> list[DRCIssue]:
    """Check board-edge clearance, pad overlap and footprint-body collisions.

    This is a preliminary geometry DRC, not a replacement for KiCad's full DRC engine.
    """
    issues: list[DRCIssue] = []
    if copper_clearance_mm < 0:
        return [DRCIssue("error", "DRC_CLEARANCE_NEGATIVE", "copper clearance cannot be negative")]
    bodies: list[tuple[str, tuple[float, float, float, float]]] = []
    pads: list[tuple[str, tuple[float, float, float, float]]] = []
    for component in design.components:
        try:
            footprint = get_footprint(component.footprint)
        except FootprintError as error:
            issues.append(DRCIssue("error", "DRC_UNKNOWN_FOOTPRINT",
                                   f"{component.reference}: {error}"))
            continue
        x0, y0, x1, y1 = footprint.body
        body_corners = [transform_pad(component, type(footprint.pads[0])("_", x, y, 0, 0))
                        for x, y in ((x0, y0), (x0, y1), (x1, y0), (x1, y1))]
        body = (min(p.x for p in body_corners), min(p.y for p in body_corners),
                max(p.x for p in body_corners), max(p.y for p in body_corners))
        bodies.append((component.reference, body))
        if (body[0] < 0 or body[1] < 0 or body[2] > design.board.width_mm
                or body[3] > design.board.height_mm):
            issues.append(DRCIssue("error", "DRC_COMPONENT_OUTSIDE",
                                   f"{component.reference}: footprint body crosses board edge"))
        for pad in footprint.pads:
            center = transform_pad(component, pad)
            # Conservative axis-aligned pad bounds; adequate for detecting obvious overlaps.
            half_w, half_h = pad.width_mm / 2, pad.height_mm / 2
            rect = (center.x-half_w, center.y-half_h, center.x+half_w, center.y+half_h)
            pads.append((f"{component.reference}.{pad.number}", rect))
            if (rect[0] < 0 or rect[1] < 0 or rect[2] > design.board.width_mm
                    or rect[3] > design.board.height_mm):
                issues.append(DRCIssue("error", "DRC_PAD_OUTSIDE",
                                       f"{component.reference}.{pad.number}: pad crosses board edge"))

    for index, (name_a, rect_a) in enumerate(pads):
        for name_b, rect_b in pads[index + 1:]:
            if name_a.split(".")[0] == name_b.split(".")[0]:
                continue
            if _overlap(rect_a, rect_b, copper_clearance_mm):
                issues.append(DRCIssue("error", "DRC_PAD_CLEARANCE",
                                       f"{name_a} and {name_b}: pad clearance is below "
                                       f"{copper_clearance_mm:g} mm"))

    for index, (ref_a, body_a) in enumerate(bodies):
        for ref_b, body_b in bodies[index + 1:]:
            if _overlap(body_a, body_b):
                issues.append(DRCIssue("warning", "DRC_BODY_OVERLAP",
                                       f"{ref_a} and {ref_b}: component body outlines overlap"))
    return issues
