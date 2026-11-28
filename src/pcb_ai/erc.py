"""Electrical-rule checks (ERC) for PCB-AI connectivity models."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from .models import Design


@dataclass(frozen=True)
class ERCIssue:
    severity: str
    code: str
    net: str
    message: str


_DRIVERS = {"output", "power_out", "open_collector", "open_emitter", "tri_state"}
_INPUTS = {"input", "power_in"}
_VALID_TYPES = _DRIVERS | _INPUTS | {"bidirectional", "passive", "no_connect"}


def run_erc(design: Design) -> list[ERCIssue]:
    """Check pin electrical types against each other on every logical net."""
    result: list[ERCIssue] = []
    components = {c.reference: c for c in design.components}
    seen: set[tuple[str, str]] = set()
    for net in design.nets:
        typed: list[tuple[str, str, str]] = []
        for reference, number in net.nodes:
            component = components.get(reference)
            if component is None:
                continue
            pin = next((p for p in component.pins if p.number == number), None)
            if pin is None:
                continue
            kind = pin.electrical_type.lower()
            typed.append((reference, number, kind))
            if kind not in _VALID_TYPES:
                result.append(ERCIssue("error", "ERC_UNKNOWN_PIN_TYPE", net.name,
                                       f"{reference}.{number}: unknown electrical type {kind!r}"))
            if kind == "no_connect":
                result.append(ERCIssue("error", "ERC_NC_CONNECTED", net.name,
                                       f"{reference}.{number}: no-connect pin is assigned to a net"))
            seen.add((reference, number))

        drivers = [(r, p, t) for r, p, t in typed if t in _DRIVERS]
        outputs = [(r, p, t) for r, p, t in drivers if t in {"output", "power_out"}]
        power_inputs = [(r, p) for r, p, t in typed if t == "power_in"]
        ordinary_inputs = [(r, p) for r, p, t in typed if t == "input"]
        if len(outputs) > 1:
            names = ", ".join(f"{r}.{p}" for r, p, _ in outputs)
            result.append(ERCIssue("error", "ERC_MULTIPLE_DRIVERS", net.name,
                                   f"multiple push-pull/power drivers on net: {names}"))
        if power_inputs and not any(t == "power_out" for _, _, t in typed):
            names = ", ".join(f"{r}.{p}" for r, p in power_inputs)
            result.append(ERCIssue("warning", "ERC_POWER_NOT_DRIVEN", net.name,
                                   f"power input(s) {names} have no power_out pin on this net"))
        if ordinary_inputs and not drivers and not any(t == "bidirectional" for _, _, t in typed):
            names = ", ".join(f"{r}.{p}" for r, p in ordinary_inputs)
            result.append(ERCIssue("warning", "ERC_INPUT_NOT_DRIVEN", net.name,
                                   f"input(s) {names} have no recognized output driver"))
        if any(t == "no_connect" for _, _, t in typed) and len(typed) > 1:
            continue

    # Pins omitted from every net are reported separately from the structural validator.
    for component in design.components:
        for pin in component.pins:
            if pin.electrical_type.lower() == "no_connect" and (component.reference, pin.number) in seen:
                continue
            if pin.required and (component.reference, pin.number) not in seen:
                result.append(ERCIssue("warning", "ERC_UNCONNECTED_PIN", "",
                                       f"{component.reference}.{pin.number} ({pin.name}) is unconnected"))
    return result
