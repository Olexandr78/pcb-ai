"""Native KiCad PCB board-file serializer for the starter footprint set.

The serializer writes editable board objects and connectivity. It does not write routed tracks,
zones, 3D models, schematic symbols or a complete manufacturing setup.
"""
from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from .footprints import get_footprint
from .models import Design
from .routing import Track


def _q(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ") + '"'


def _n(value: float) -> str:
    return f"{value:.4f}".rstrip("0").rstrip(".") or "0"


def render_kicad_pcb(design: Design, tracks: tuple[Track, ...] | list[Track] = ()) -> str:
    """Return an editable .kicad_pcb board document."""
    if design.board.layers not in {1, 2, 4, 6, 8, 10, 12, 14, 16}:
        raise ValueError("KiCad export supports 1, 2, 4, 6, 8, 10, 12, 14 or 16 copper layers")
    net_names = sorted({net.name for net in design.nets})
    net_ids = {name: index + 1 for index, name in enumerate(net_names)}
    pin_nets: dict[tuple[str, str], str] = {}
    for net in design.nets:
        for node in net.nodes:
            if node in pin_nets:
                raise ValueError(f"{node[0]}.{node[1]} belongs to multiple nets")
            pin_nets[node] = net.name

    lines = [
        '(kicad_pcb (version 20241229) (generator "pcb-ai")',
        f'  (general (thickness {_n(design.board.thickness_mm)}))',
        '  (paper "A4")',
        '  (layers',
        '    (0 "F.Cu" signal)',
        '    (1 "In1.Cu" signal)',
        '    (2 "In2.Cu" signal)',
        '    (3 "In3.Cu" signal)',
        '    (4 "B.Paste" user)',
        '    (5 "F.Paste" user)',
        '    (31 "B.Cu" signal)',
        '    (32 "B.Adhes" user)',
        '    (33 "F.Adhes" user)',
        '    (36 "B.SilkS" user)',
        '    (37 "F.SilkS" user)',
        '    (38 "B.Mask" user)',
        '    (39 "F.Mask" user)',
        '    (44 "Edge.Cuts" user)',
        '  )',
        '  (setup (pad_to_mask_clearance 0))',
        '  (net 0 "")',
    ]
    for name, index in net_ids.items():
        lines.append(f'  (net {index} {_q(name)})')

    lines.extend([
        f'  (gr_rect (start 0 0) (end {_n(design.board.width_mm)} {_n(design.board.height_mm)})',
        '    (stroke (width 0.05) (type default)) (fill none) (layer "Edge.Cuts"))',
    ])

    for component in design.components:
        footprint = get_footprint(component.footprint)
        side = component.side.lower()
        is_bottom = side in {"bottom", "back", "b.cu"}
        copper = "B.Cu" if is_bottom else "F.Cu"
        silk = "B.SilkS" if is_bottom else "F.SilkS"
        mask = "B.Mask" if is_bottom else "F.Mask"
        paste = "B.Paste" if is_bottom else "F.Paste"
        identifier = "PCB_AI:" + footprint.name
        lines.extend([
            f'  (footprint {_q(identifier)} (layer {_q(copper)})',
            f'    (at {_n(component.x_mm)} {_n(component.y_mm)} {_n(component.rotation_deg)})',
            f'    (property "Reference" {_q(component.reference)} (at 0 -2.0 0) (layer {_q(silk)}))',
            f'    (property "Value" {_q(component.value)} (at 0 2.0 0) (layer {_q(silk)}))',
            *([] if footprint.name == "DIP-8" else ['    (attr smd)']),
        ])
        for pad in footprint.pads:
            net_name = pin_nets.get((component.reference, pad.number))
            net_clause = f' (net {net_ids[net_name]} {_q(net_name)})' if net_name else ""
            shape = "circle" if pad.shape == "circle" or footprint.name == "DIP-8" else "rect"
            if footprint.name == "DIP-8":
                pad_spec = (f'(pad {_q(pad.number)} thru_hole {shape} '
                            f'(at {_n(pad.x_mm)} {_n(pad.y_mm)}) '
                            f'(size {_n(pad.width_mm)} {_n(pad.height_mm)}) '
                            f'(drill 0.9) (layers "*.Cu" "*.Mask"){net_clause})')
            else:
                pad_spec = (f'(pad {_q(pad.number)} smd {shape} '
                            f'(at {_n(pad.x_mm)} {_n(pad.y_mm)}) '
                            f'(size {_n(pad.width_mm)} {_n(pad.height_mm)}) '
                            f'(layers {_q(copper)} {_q(paste)} {_q(mask)}){net_clause})')
            lines.append('    ' + pad_spec)
        x0, y0, x1, y1 = footprint.body
        lines.append(
            f'    (fp_rect (start {_n(x0)} {_n(y0)}) (end {_n(x1)} {_n(y1)}) '
            f'(stroke (width 0.05) (type default)) (fill none) (layer {_q(silk)}))'
        )
        lines.append('  )')

    for track in tracks:
        if track.net not in net_ids:
            raise ValueError(f"track references unknown net {track.net!r}")
        for start, end in zip(track.points, track.points[1:]):
            lines.append(
                f'  (segment (start {_n(start.x)} {_n(start.y)}) '
                f'(end {_n(end.x)} {_n(end.y)}) (width {_n(track.width_mm)}) '
                f'(layer {_q(track.layer)}) (net {net_ids[track.net]}) (uuid "{uuid4()}"))'
            )

    lines.append(')')
    return "\n".join(lines) + "\n"


def write_kicad_pcb(design: Design, destination: str | Path,
                    tracks: tuple[Track, ...] | list[Track] = ()) -> None:
    path = Path(destination)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_kicad_pcb(design, tracks), encoding="utf-8")
