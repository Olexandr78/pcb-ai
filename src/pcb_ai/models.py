"""Typed data model for editable PCB design documents.

The model deliberately separates components, pins, nets and board geometry. This makes
connectivity explicit and allows deterministic validation before any CAD export is attempted.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class Pin:
    number: str
    name: str
    electrical_type: str = "passive"
    required: bool = True


@dataclass
class Component:
    reference: str
    value: str
    footprint: str
    pins: list[Pin]
    manufacturer: str = ""
    mpn: str = ""
    datasheet: str = ""
    x_mm: float = 0.0
    y_mm: float = 0.0
    rotation_deg: float = 0.0
    side: str = "top"
    properties: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Component":
        pins = [Pin(**pin) for pin in data.get("pins", [])]
        known = {
            "reference", "value", "footprint", "pins", "manufacturer", "mpn",
            "datasheet", "x_mm", "y_mm", "rotation_deg", "side", "properties",
        }
        return cls(
            reference=str(data["reference"]),
            value=str(data.get("value", "")),
            footprint=str(data.get("footprint", "")),
            pins=pins,
            manufacturer=str(data.get("manufacturer", "")),
            mpn=str(data.get("mpn", "")),
            datasheet=str(data.get("datasheet", "")),
            x_mm=float(data.get("x_mm", 0)),
            y_mm=float(data.get("y_mm", 0)),
            rotation_deg=float(data.get("rotation_deg", 0)),
            side=str(data.get("side", "top")),
            properties={k: v for k, v in data.items() if k not in known},
        )


@dataclass(frozen=True)
class Net:
    name: str
    nodes: tuple[tuple[str, str], ...]
    net_class: str = "Default"

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Net":
        nodes = tuple((str(node["ref"]), str(node["pin"])) for node in data.get("nodes", []))
        return cls(name=str(data["name"]), nodes=nodes,
                   net_class=str(data.get("net_class", "Default")))


@dataclass
class Board:
    width_mm: float = 50.0
    height_mm: float = 30.0
    layers: int = 2
    thickness_mm: float = 1.6
    copper_weight_oz: float = 1.0


@dataclass
class Design:
    name: str
    components: list[Component]
    nets: list[Net]
    board: Board = field(default_factory=Board)
    metadata: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Design":
        board_data = data.get("board", {})
        board = Board(
            width_mm=float(board_data.get("width_mm", 50)),
            height_mm=float(board_data.get("height_mm", 30)),
            layers=int(board_data.get("layers", 2)),
            thickness_mm=float(board_data.get("thickness_mm", 1.6)),
            copper_weight_oz=float(board_data.get("copper_weight_oz", 1.0)),
        )
        return cls(
            name=str(data.get("name", "Untitled PCB")),
            components=[Component.from_dict(item) for item in data.get("components", [])],
            nets=[Net.from_dict(item) for item in data.get("nets", [])],
            board=board,
            metadata=dict(data.get("metadata", {})),
        )

    @classmethod
    def load(cls, path: str | Path) -> "Design":
        with Path(path).open("r", encoding="utf-8") as stream:
            return cls.from_dict(json.load(stream))

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "metadata": self.metadata,
            "board": {
                "width_mm": self.board.width_mm,
                "height_mm": self.board.height_mm,
                "layers": self.board.layers,
                "thickness_mm": self.board.thickness_mm,
                "copper_weight_oz": self.board.copper_weight_oz,
            },
            "components": [
                {
                    "reference": c.reference, "value": c.value, "footprint": c.footprint,
                    "pins": [vars(p) for p in c.pins], "manufacturer": c.manufacturer,
                    "mpn": c.mpn, "datasheet": c.datasheet, "x_mm": c.x_mm,
                    "y_mm": c.y_mm, "rotation_deg": c.rotation_deg, "side": c.side,
                    **c.properties,
                } for c in self.components
            ],
            "nets": [
                {"name": n.name, "net_class": n.net_class,
                 "nodes": [{"ref": ref, "pin": pin} for ref, pin in n.nodes]}
                for n in self.nets
            ],
        }
