"""Command line interface."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .ai import AIProviderError, draft_design
from .exports import write_bom_csv, write_netlist_json
from .erc import run_erc
from .drc import run_drc
from .footprints import resolve_design_pads
from .kicad import write_kicad_pcb
from .kicad_cli import KiCadCLIError, export_manufacturing, pcb_drc, schematic_erc
from .models import Design
from .routing import Pad, Point, route_nets, route_two_terminal_nets
from .validation import has_errors, validate_design


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="pcb-ai", description="Validate and export PCB design data")
    commands = parser.add_subparsers(dest="command", required=True)
    validate = commands.add_parser("validate", help="run deterministic design checks")
    validate.add_argument("design")
    erc = commands.add_parser("erc", help="run electrical rule checks")
    erc.add_argument("design")
    drc = commands.add_parser("drc", help="run preliminary geometric design rule checks")
    drc.add_argument("design")
    drc.add_argument("--clearance", type=float, default=0.2)
    bom = commands.add_parser("bom", help="export grouped BOM as CSV")
    bom.add_argument("design")
    bom.add_argument("--out", required=True)
    netlist = commands.add_parser("netlist", help="export connectivity as JSON")
    netlist.add_argument("design")
    netlist.add_argument("--out", required=True)
    ai = commands.add_parser("ai-draft", help="draft a design JSON with local or cloud AI")
    ai.add_argument("prompt", help="plain-language description of the circuit")
    ai.add_argument("--provider", choices=("local", "cloud"))
    ai.add_argument("--out", required=True)
    route = commands.add_parser("route", help="autoroute explicit pad coordinates from a JSON file")
    route.add_argument("input", help="JSON file containing board, pads and optional obstacles")
    route.add_argument("--out", required=True)
    route_design = commands.add_parser("route-design", help="route nets using component footprint geometry")
    route_design.add_argument("design", help="PCB-AI design JSON")
    route_design.add_argument("--out", required=True)
    route_design.add_argument("--grid", type=float, default=0.25)
    route_design.add_argument("--clearance", type=float, default=0.2)
    route_design.add_argument("--track-width", type=float, default=0.25)
    export_kicad = commands.add_parser("export-kicad", help="export an editable KiCad PCB board file")
    export_kicad.add_argument("design", help="PCB-AI design JSON")
    export_kicad.add_argument("--out", required=True, help="destination .kicad_pcb file")
    export_kicad.add_argument("--autoroute", action="store_true", help="route nets before exporting")
    export_kicad.add_argument("--grid", type=float, default=0.25)
    export_kicad.add_argument("--clearance", type=float, default=0.2)
    export_kicad.add_argument("--track-width", type=float, default=0.25)
    native_drc = commands.add_parser("kicad-drc", help="run the official KiCad PCB DRC")
    native_drc.add_argument("board")
    native_drc.add_argument("--report")
    native_drc.add_argument("--kicad-cli")
    native_erc = commands.add_parser("kicad-erc", help="run the official KiCad schematic ERC")
    native_erc.add_argument("schematic")
    native_erc.add_argument("--report")
    native_erc.add_argument("--kicad-cli")
    fabricate = commands.add_parser("kicad-fabricate", help="export Gerber, drill and STEP via KiCad")
    fabricate.add_argument("board")
    fabricate.add_argument("--out", required=True)
    fabricate.add_argument("--no-step", action="store_true")
    fabricate.add_argument("--kicad-cli")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        if args.command == "kicad-drc":
            result = pcb_drc(args.board, report=args.report, executable=args.kicad_cli)
            print(result.stdout.strip() or "KiCad PCB DRC completed.")
            if result.output:
                print(f"DRC report: {result.output}")
            return 0
        if args.command == "kicad-erc":
            result = schematic_erc(args.schematic, report=args.report, executable=args.kicad_cli)
            print(result.stdout.strip() or "KiCad schematic ERC completed.")
            if result.output:
                print(f"ERC report: {result.output}")
            return 0
        if args.command == "kicad-fabricate":
            results = export_manufacturing(args.board, args.out,
                                           executable=args.kicad_cli, step=not args.no_step)
            for result in results:
                print(f"{result.operation}: {result.output or 'completed'}")
            print("Review generated CAM data before fabrication.")
            return 0
        if args.command == "route":
            import json
            from pathlib import Path
            payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
            board = payload["board"]
            pads = [Pad(str(p["reference"]), str(p["pin"]),
                        Point(float(p["x_mm"]), float(p["y_mm"])), str(p["net"]))
                    for p in payload.get("pads", [])]
            result = route_nets(
                pads, width_mm=float(board["width_mm"]), height_mm=float(board["height_mm"]),
                grid_mm=float(payload.get("grid_mm", 0.25)),
                clearance_mm=float(payload.get("clearance_mm", 0.2)),
                track_width_mm=float(payload.get("track_width_mm", 0.25)),
                obstacles=[tuple(map(float, rect)) for rect in payload.get("obstacles", [])],
            )
            output = {
                "tracks": [{"net": track.net, "layer": track.layer,
                            "width_mm": track.width_mm,
                            "points": [{"x_mm": p.x, "y_mm": p.y} for p in track.points]}
                           for track in result.tracks],
                "unrouted": list(result.unrouted),
                "note": "Explicit pad coordinates; single-layer orthogonal routing; no rip-up/reroute."
            }
            destination = Path(args.out)
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(json.dumps(output, indent=2), encoding="utf-8")
            print(f"Routed {len(result.tracks)} net(s); unrouted: {len(result.unrouted)}")
            return 1 if result.unrouted else 0
        if args.command == "export-kicad":
            design = Design.load(args.design)
            tracks = ()
            unrouted = ()
            if args.autoroute:
                pads, _keepouts = resolve_design_pads(design)
                route_result = route_nets(
                    pads, width_mm=design.board.width_mm, height_mm=design.board.height_mm,
                    grid_mm=args.grid, clearance_mm=args.clearance,
                    track_width_mm=args.track_width, obstacles=_keepouts,
                )
                tracks, unrouted = route_result.tracks, route_result.unrouted
            write_kicad_pcb(design, args.out, tracks)
            print(f"KiCad PCB board written to {args.out}; copper segments: "
                  f"{sum(max(0, len(t.points)-1) for t in tracks)}")
            if unrouted:
                print("Unrouted nets: " + ", ".join(unrouted))
                return 1
            return 0
        if args.command == "route-design":
            design = Design.load(args.design)
            pads, _keepouts = resolve_design_pads(design)
            result = route_two_terminal_nets(
                pads, width_mm=design.board.width_mm, height_mm=design.board.height_mm,
                grid_mm=args.grid, clearance_mm=args.clearance,
                track_width_mm=args.track_width, obstacles=_keepouts,
            )
            output = {
                "design": design.name,
                "tracks": [{"net": track.net, "layer": track.layer,
                            "width_mm": track.width_mm,
                            "points": [{"x_mm": p.x, "y_mm": p.y} for p in track.points]}
                           for track in result.tracks],
                "unrouted": list(result.unrouted),
                "warnings": ["Starter footprint geometry only; verify footprints and clearances.",
                             "Current router supports multi-terminal nets on F.Cu only; no rip-up/reroute."],
            }
            destination = Path(args.out)
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(json.dumps(output, indent=2), encoding="utf-8")
            print(f"Routed {len(result.tracks)} net(s); unrouted: {len(result.unrouted)}")
            return 1 if result.unrouted else 0
        if args.command == "ai-draft":
            payload = draft_design(args.prompt, provider=args.provider)
            design = Design.from_dict(payload)
            issues = validate_design(design)
            destination = Path(args.out)
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(json.dumps(design.to_dict(), indent=2), encoding="utf-8")
            print(f"AI draft saved to {destination}")
            if issues:
                for issue in issues:
                    print(f"{issue.severity.upper():7} {issue.code}: {issue.message}")
                print("Draft is NOT approved for fabrication; review all warnings and errors.")
            else:
                print("Structural checks passed. Electrical correctness is not guaranteed.")
            return 1 if has_errors(issues) else 0

        design = Design.load(args.design)
        if args.command == "erc":
            issues = run_erc(design)
            for issue in issues:
                print(f"{issue.severity.upper():7} {issue.code}: {issue.message}")
            if not issues:
                print("ERC: no electrical rule issues found")
            return 1 if any(i.severity == "error" for i in issues) else 0
        if args.command == "drc":
            issues = run_drc(design, copper_clearance_mm=args.clearance)
            for issue in issues:
                print(f"{issue.severity.upper():7} {issue.code}: {issue.message}")
            if not issues:
                print("DRC: no preliminary geometry issues found")
            return 1 if any(i.severity == "error" for i in issues) else 0
        if args.command == "validate":
            issues = validate_design(design)
            if not issues:
                print("OK: no validation issues found")
            for issue in issues:
                print(f"{issue.severity.upper():7} {issue.code}: {issue.message}")
            return 1 if has_errors(issues) else 0
        if args.command == "bom":
            write_bom_csv(design, args.out)
            print(f"BOM written to {args.out}")
            return 0
        if args.command == "netlist":
            write_netlist_json(design, args.out)
            print(f"Netlist written to {args.out}")
            return 0
    except (OSError, ValueError, KeyError, AIProviderError, KiCadCLIError) as exc:
        print(f"pcb-ai: {exc}", file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
