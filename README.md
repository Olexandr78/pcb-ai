# PCB AI

A Python-first, hybrid-AI PCB design environment. The goal is to produce **real editable engineering
artifacts**, not pictures of circuit boards.

## Project targets

- Component catalogue: manufacturer part numbers, values, electrical limits, pin definitions,
  package/footprint references and datasheet URLs.
- Editable schematic and multilayer PCB model.
- Component placement, copper routing and design-rule checks.
- Local and cloud AI providers. AI suggestions must be converted into structured designs and
  validated; model output is never treated as electrical truth.
- Interoperability with KiCad and manufacturing outputs: KiCad schematic/PCB, Gerber, Excellon,
  BOM and STEP.

## Current status

This repository is the start of the engineering core. The first milestone implements a typed
design document, connectivity validation, BOM generation and a command-line interface. It does
**not yet** claim to generate manufacturing-ready KiCad projects. Routing, full ERC/DRC,
verified footprint libraries, native KiCad serialization and fabrication exports are subsequent
milestones.

## Install

```bash
python -m pip install -e ".[dev]"
```

## Validate an example design

```bash
pcb-ai validate examples/blink_controller.json
pcb-ai bom examples/blink_controller.json --out build/bom.csv
pcb-ai netlist examples/blink_controller.json --out build/netlist.json
```

## Design document

The JSON format is intentionally explicit: components have stable references, values, footprints,
and named pins; nets connect those pins; board settings define layers and outline dimensions.
Unknown pins, duplicate references, unconnected required pins and invalid net membership are
reported instead of silently guessed.

## AI safety model

AI providers may propose a design document, component substitutions or placement hints. The
deterministic core validates all proposals. API keys are read from environment variables and must
never be committed to the repository.
