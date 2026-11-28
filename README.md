# PCB AI

Python-first hybrid-AI PCB engineering project. The application is intended to create editable circuit and PCB data, not raster pictures.

## Implemented now

- Typed JSON design model for components, pins, nets and board parameters.
- Structural connectivity validation and grouped BOM / connectivity JSON export.
- Local Ollama-compatible and cloud OpenAI-compatible AI draft adapter.
- Starter footprint geometry for R/C 0603, R/C 0805, SOT-23 and DIP-8.
- Transformation of footprint pad coordinates using component position, rotation and board side.
- Grid A* router for explicit pads and a design-level route command that resolves pads from footprints.
- Pytest suite and GitHub Actions workflow.

## Important limitations

This is **not yet a complete PCB CAD application** and outputs are not approved for fabrication. Built-in footprints are nominal routing geometry, not verified production library footprints. The current router supports only two-terminal nets, one front-copper layer, and does not yet perform track-to-track collision avoidance. There is no native schematic editor, full KiCad-equivalent ERC/DRC, multi-layer routing, Gerber/Excellon or STEP exporter yet. ERC/DRC here are preliminary checks and must be followed by KiCad validation. KiCad export currently writes placed footprint geometry and net assignments, but no routed tracks, copper zones or 3D models. Do not manufacture a board from these prototype outputs.

## Install

```bash
python -m pip install -e ".[dev]"
```

## Commands

```bash
pcb-ai validate examples/blink_controller.json
pcb-ai bom examples/blink_controller.json --out build/bom.csv
pcb-ai netlist examples/blink_controller.json --out build/netlist.json
pcb-ai route examples/routing_job.json --out build/routes.json
pcb-ai route-design path/to/design.json --out build/routes.json
```

`route-design` resolves pad coordinates from the component footprint name and placement in the design JSON. Current built-in footprint names are `R_0603`, `C_0603`, `R_0805`, `C_0805`, `SOT-23` and `DIP-8`. A footprint can also be written with a library prefix, for example `Device:R_0603`.

## AI configuration

Set `PCB_AI_PROVIDER=local` or `cloud`, `PCB_AI_MODEL`, and optionally `PCB_AI_BASE_URL`. Local defaults to an Ollama-compatible endpoint at `http://localhost:11434/v1`; cloud defaults to the OpenAI-compatible endpoint. Set `PCB_AI_API_KEY` through the environment for providers that require it. Never commit API keys.

AI responses are drafts, not electrical truth. Structural checks do not prove electrical correctness or safety.
