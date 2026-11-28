"""Command line interface."""
from __future__ import annotations

import argparse
import sys

from .exports import write_bom_csv, write_netlist_json
from .models import Design
from .validation import has_errors, validate_design


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="pcb-ai", description="Validate and export PCB design data")
    commands = parser.add_subparsers(dest="command", required=True)
    validate = commands.add_parser("validate", help="run deterministic design checks")
    validate.add_argument("design")
    bom = commands.add_parser("bom", help="export grouped BOM as CSV")
    bom.add_argument("design")
    bom.add_argument("--out", required=True)
    netlist = commands.add_parser("netlist", help="export connectivity as JSON")
    netlist.add_argument("design")
    netlist.add_argument("--out", required=True)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        design = Design.load(args.design)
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
    except (OSError, ValueError, KeyError) as exc:
        print(f"pcb-ai: {exc}", file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
