# PCB AI — Design Studio

Python desktop application and hybrid-AI-assisted PCB engineering toolkit. It works with editable design data and exports an editable KiCad PCB board file.

## Included

- Tkinter desktop application: project open/save, component/net tables, JSON editor, board placement preview, AI draft, validation, ERC, preliminary DRC, autoroute and exports.
- Typed design model for components, pins, nets, board dimensions and component placement.
- Local Ollama-compatible and cloud OpenAI-compatible AI draft adapter.
- Starter footprint geometry: R/C 0603, R/C 0805, SOT-23 and DIP-8.
- Pad coordinate transformation for component position, rotation and board side.
- Grid A* routing for two- and multi-terminal nets, with other-net track keepouts.
- Structural validation, electrical-rule checks, preliminary geometric DRC.
- Editable KiCad `.kicad_pcb` export, including routed front-copper segments.
- Preliminary Gerber RS-274X and Excellon drill export, plus BOM CSV and connectivity JSON.
- GitHub Actions test workflow.

## Install and launch on Windows

Install Python 3.10 or newer. In the repository directory:

```powershell
py -m pip install -e ".[dev]"
pcb-ai-studio
```

If the command is not found immediately after installation, reopen the terminal or launch with:

```powershell
py -m pcb_ai.app
```

## CLI

```powershell
pcb-ai validate examples/blink_controller.json
pcb-ai erc examples/blink_controller.json
pcb-ai drc examples/blink_controller.json
pcb-ai bom examples/blink_controller.json --out build/bom.csv
pcb-ai netlist examples/blink_controller.json --out build/netlist.json
pcb-ai route examples/routing_job.json --out build/routes.json
pcb-ai route-design path/to/design.json --out build/routes.json
pcb-ai export-kicad path/to/design.json --out build/board.kicad_pcb
# Official KiCad checks and manufacturing outputs (requires KiCad installed)
pcb-ai kicad-drc build/board.kicad_pcb --report build/drc.rpt
pcb-ai kicad-erc path/to/project.kicad_sch --report build/erc.rpt
pcb-ai kicad-fabricate build/board.kicad_pcb --out build/cam
```

## AI setup

Configure `PCB_AI_PROVIDER=local` or `cloud`, `PCB_AI_MODEL`, and optionally `PCB_AI_BASE_URL`. Local defaults to an Ollama-compatible endpoint at `http://localhost:11434/v1`; cloud defaults to the OpenAI-compatible endpoint. Set `PCB_AI_API_KEY` in the environment for providers that require it. Never commit API keys.

## Engineering limitations — read before fabrication

This is an actively developed prototype, **not yet a complete manufacturing-grade PCB CAD system**. AI output is only a draft. Built-in footprint geometries are nominal examples, not verified manufacturer or KiCad library footprints. The desktop board view is a placement/connectivity preview, not a full schematic/PCB drawing editor. The autorouter currently uses orthogonal grid routing on one copper layer; it does not yet support multilayer routing, rip-up/reroute, length matching, via planning or a complete copper-zone engine. ERC/DRC are preliminary and are not equivalent to KiCad's full rule engines. KiCad export currently includes board outline, placed footprint pads and net assignments, but not autorouted tracks, copper zones, schematic symbols or 3D models. Gerber/Excellon export is a preliminary implementation for the current nominal footprint set and front-copper router; bottom-side pad flashes and basic plated-hole drills are included, but silkscreen text, NPTH drills, board stackup, impedance rules and complete CAM validation are not. The built-in lightweight Gerber exporter is preliminary. For CAM and STEP generation, `kicad-fabricate` delegates to the installed official KiCad CLI; native KiCad ERC/DRC are available through `kicad-erc` and `kicad-drc`. These commands require valid native `.kicad_sch` or `.kicad_pcb` files and a KiCad installation. This integration does not turn the current preview UI or nominal footprints into a complete CAD system.

Always open exported boards in KiCad, assign verified production footprints, run KiCad ERC/DRC, inspect all clearances and connectivity, and only then consider fabrication.
