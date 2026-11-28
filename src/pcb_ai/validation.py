"""Deterministic validation for design documents."""
from __future__ import annotations

from dataclasses import dataclass
import re

from .models import Design


@dataclass(frozen=True)
class Issue:
    severity: str
    code: str
    message: str


def validate_design(design: Design) -> list[Issue]:
    issues: list[Issue] = []
    refs: dict[str, object] = {}
    pins_by_ref: dict[str, set[str]] = {}

    for component in design.components:
        if not re.fullmatch(r"[A-Z][A-Z0-9_]*[0-9]+", component.reference):
            issues.append(Issue("error", "REF_FORMAT",
                                f"{component.reference}: invalid reference designator"))
        if component.reference in refs:
            issues.append(Issue("error", "REF_DUPLICATE",
                                f"{component.reference}: duplicate component reference"))
        refs[component.reference] = component
        pin_numbers = [pin.number for pin in component.pins]
        if len(pin_numbers) != len(set(pin_numbers)):
            issues.append(Issue("error", "PIN_DUPLICATE",
                                f"{component.reference}: duplicate pin numbers"))
        pins_by_ref[component.reference] = set(pin_numbers)
        if not component.footprint:
            issues.append(Issue("error", "FOOTPRINT_MISSING",
                                f"{component.reference}: footprint is not specified"))
        if component.side not in {"top", "bottom"}:
            issues.append(Issue("error", "SIDE_INVALID",
                                f"{component.reference}: side must be top or bottom"))
        if not (0 <= component.x_mm <= design.board.width_mm
                and 0 <= component.y_mm <= design.board.height_mm):
            issues.append(Issue("warning", "PLACEMENT_OUTSIDE",
                                f"{component.reference}: origin is outside board outline"))

    net_names: set[str] = set()
    connected: set[tuple[str, str]] = set()
    for net in design.nets:
        if net.name in net_names:
            issues.append(Issue("error", "NET_DUPLICATE", f"{net.name}: duplicate net name"))
        net_names.add(net.name)
        if len(net.nodes) < 2:
            issues.append(Issue("warning", "NET_SINGLETON",
                                f"{net.name}: net has fewer than two pins"))
        for ref, pin in net.nodes:
            if ref not in refs:
                issues.append(Issue("error", "NET_UNKNOWN_REF",
                                    f"{net.name}: references missing component {ref}"))
                continue
            if pin not in pins_by_ref[ref]:
                issues.append(Issue("error", "NET_UNKNOWN_PIN",
                                    f"{net.name}: {ref}.{pin} does not exist"))
                continue
            node = (ref, pin)
            if node in connected:
                issues.append(Issue("error", "PIN_MULTI_NET",
                                    f"{ref}.{pin} is assigned to more than one net"))
            connected.add(node)

    for component in design.components:
        for pin in component.pins:
            if pin.required and (component.reference, pin.number) not in connected:
                issues.append(Issue("warning", "PIN_UNCONNECTED",
                                    f"{component.reference}.{pin.number} ({pin.name}) is unconnected"))

    if design.board.layers not in {1, 2, 4, 6, 8, 10, 12, 14, 16}:
        issues.append(Issue("error", "LAYER_COUNT", "unsupported copper layer count"))
    if design.board.width_mm <= 0 or design.board.height_mm <= 0:
        issues.append(Issue("error", "BOARD_SIZE", "board dimensions must be positive"))
    if design.board.thickness_mm <= 0:
        issues.append(Issue("error", "BOARD_THICKNESS", "board thickness must be positive"))
    return issues


def has_errors(issues: list[Issue]) -> bool:
    return any(issue.severity == "error" for issue in issues)
