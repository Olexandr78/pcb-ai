"""Deterministic data exports; manufacturing CAD serializers are separate milestones."""
from __future__ import annotations

import csv
import json
from pathlib import Path

from .models import Design


def write_bom_csv(design: Design, destination: str | Path) -> None:
    path = Path(destination)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=[
            "Reference", "Quantity", "Value", "Footprint", "Manufacturer", "MPN", "Datasheet"
        ])
        writer.writeheader()
        groups: dict[tuple[str, str, str, str, str], list[str]] = {}
        for component in design.components:
            key = (component.value, component.footprint, component.manufacturer,
                   component.mpn, component.datasheet)
            groups.setdefault(key, []).append(component.reference)
        for (value, footprint, manufacturer, mpn, datasheet), refs in sorted(groups.items()):
            writer.writerow({
                "Reference": ", ".join(sorted(refs)), "Quantity": len(refs), "Value": value,
                "Footprint": footprint, "Manufacturer": manufacturer, "MPN": mpn,
                "Datasheet": datasheet,
            })


def write_netlist_json(design: Design, destination: str | Path) -> None:
    path = Path(destination)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "design": design.name,
        "nets": [
            {"name": net.name, "class": net.net_class,
             "nodes": [{"reference": ref, "pin": pin} for ref, pin in net.nodes]}
            for net in design.nets
        ],
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
