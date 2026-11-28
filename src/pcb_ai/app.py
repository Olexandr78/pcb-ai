"""Tk desktop application for viewing and editing PCB-AI design documents.

The canvas is a placement/connectivity preview. It is not a substitute for a schematic or PCB CAD editor.
"""
from __future__ import annotations

import json
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk
from pathlib import Path

from .ai import AIProviderError, draft_design
from .drc import run_drc
from .erc import run_erc
from .exports import write_bom_csv, write_netlist_json
from .footprints import FootprintError, get_footprint, transform_pad, resolve_design_pads
from .kicad import write_kicad_pcb
from .models import Design
from .routing import Pad, route_nets
from .validation import has_errors, validate_design


class PCBApplication(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("PCB AI — Design Studio")
        self.geometry("1180x760")
        self.minsize(850, 560)
        self.design: Design | None = None
        self.current_path: Path | None = None
        self._build_ui()
        self._log("Ready. Open a PCB-AI JSON project or create one with AI.")

    def _build_ui(self) -> None:
        toolbar = ttk.Frame(self, padding=6)
        toolbar.pack(fill="x")
        actions = [
            ("New", self.new_design), ("Open", self.open_design),
            ("Save", self.save_design), ("AI draft", self.ai_draft),
            ("Validate", self.validate), ("ERC", self.erc),
            ("DRC", self.drc), ("Autoroute", self.autoroute),
            ("Export KiCad", self.export_kicad), ("BOM CSV", self.export_bom),
        ]
        for label, callback in actions:
            ttk.Button(toolbar, text=label, command=callback).pack(side="left", padx=2)

        panes = ttk.Panedwindow(self, orient="horizontal")
        panes.pack(fill="both", expand=True, padx=6, pady=4)
        left = ttk.Frame(panes)
        right = ttk.Frame(panes)
        panes.add(left, weight=1)
        panes.add(right, weight=3)

        self.tabs = ttk.Notebook(left)
        self.tabs.pack(fill="both", expand=True)
        self.components_tree = self._tree(self.tabs, ("ref", "value", "footprint"),
                                           ("Reference", "Value", "Footprint"))
        self.nets_tree = self._tree(self.tabs, ("net", "nodes"),
                                    ("Net", "Connections"))
        self.json_text = tk.Text(self.tabs, wrap="none", undo=True, font=("Consolas", 9))
        self.tabs.add(self.json_text, text="JSON")

        self.board = tk.Canvas(right, background="#202630", highlightthickness=0)
        self.board.pack(fill="both", expand=True)
        log_frame = ttk.LabelFrame(self, text="Messages", padding=4)
        log_frame.pack(fill="x", padx=6, pady=(0, 6))
        self.log_text = tk.Text(log_frame, height=7, wrap="word", state="disabled",
                                font=("Consolas", 9))
        self.log_text.pack(fill="x")

    def _tree(self, notebook, columns, headings):
        frame = ttk.Frame(notebook)
        tree = ttk.Treeview(frame, columns=columns, show="headings", height=18)
        for column, heading in zip(columns, headings):
            tree.heading(column, text=heading)
            tree.column(column, width=110 if column != "nodes" else 260)
        scroll = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        notebook.add(frame, text="Components" if columns[0] == "ref" else "Nets")
        return tree

    def _log(self, message: str) -> None:
        self.log_text.configure(state="normal")
        self.log_text.insert("end", message.rstrip() + "\n")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def _set_design(self, design: Design, path: Path | None = None) -> None:
        self.design, self.current_path = design, path
        self.refresh()

    def refresh(self) -> None:
        if self.design is None:
            return
        for tree in (self.components_tree, self.nets_tree):
            tree.delete(*tree.get_children())
        for component in self.design.components:
            self.components_tree.insert("", "end", values=(
                component.reference, component.value, component.footprint))
        for net in self.design.nets:
            self.nets_tree.insert("", "end", values=(
                net.name, ", ".join(f"{ref}.{pin}" for ref, pin in net.nodes)))
        self.json_text.delete("1.0", "end")
        self.json_text.insert("1.0", json.dumps(self.design.to_dict(), indent=2, ensure_ascii=False))
        self._draw_board()

    def _draw_board(self) -> None:
        canvas = self.board
        canvas.delete("all")
        if self.design is None:
            return
        canvas.update_idletasks()
        cw, ch = max(canvas.winfo_width(), 400), max(canvas.winfo_height(), 300)
        margin = 45
        scale = min((cw - 2 * margin) / self.design.board.width_mm,
                    (ch - 2 * margin) / self.design.board.height_mm)
        ox, oy = margin, margin
        def xy(x, y):
            return ox + x * scale, oy + (self.design.board.height_mm - y) * scale
        x0, y0 = xy(0, self.design.board.height_mm)
        x1, y1 = xy(self.design.board.width_mm, 0)
        canvas.create_rectangle(x0, y0, x1, y1, outline="#9aa9b8", width=2)
        colors = ["#6fcf97", "#56ccf2", "#f2c94c", "#bb6bd9", "#f2994a"]
        components = {c.reference: c for c in self.design.components}
        pad_positions = {}
        for net_index, net in enumerate(self.design.nets):
            pts = []
            for ref, number in net.nodes:
                component = components.get(ref)
                if component is None:
                    continue
                try:
                    fp = get_footprint(component.footprint)
                    pad = next(p for p in fp.pads if p.number == number)
                    point = transform_pad(component, pad)
                    pad_positions[(ref, number)] = point
                    pts.append(xy(point.x, point.y))
                except (FootprintError, StopIteration):
                    continue
            if len(pts) >= 2:
                for a, b in zip(pts, pts[1:]):
                    canvas.create_line(*a, *b, fill=colors[net_index % len(colors)],
                                       dash=(4, 4), width=1)
        for component in self.design.components:
            try:
                fp = get_footprint(component.footprint)
                xlo, ylo, xhi, yhi = fp.body
                corners = [transform_pad(component, type(fp.pads[0])("_", x, y, 0, 0))
                           for x, y in ((xlo, ylo), (xlo, yhi), (xhi, ylo), (xhi, yhi))]
                xs, ys = [xy(p.x, p.y) for p in corners], None
                canvas.create_rectangle(min(p[0] for p in xs), min(p[1] for p in xs),
                                        max(p[0] for p in xs), max(p[1] for p in xs),
                                        fill="#34495e", outline="#d8e2ed", width=1)
                cx, cy = xy(component.x_mm, component.y_mm)
                canvas.create_text(cx, cy, text=component.reference, fill="white")
                for pad in fp.pads:
                    point = transform_pad(component, pad)
                    px, py = xy(point.x, point.y)
                    canvas.create_oval(px-3, py-3, px+3, py+3,
                                       fill="#f2c94c", outline="#fff")
            except FootprintError:
                continue
        canvas.create_text(margin, ch - 16, anchor="w",
                           text=f"{self.design.name}  |  {self.design.board.width_mm:g} × "
                                f"{self.design.board.height_mm:g} mm",
                           fill="#d8e2ed")

    def new_design(self) -> None:
        self._set_design(Design("Untitled PCB", [], []))
        self._log("Created an empty design.")

    def open_design(self) -> None:
        filename = filedialog.askopenfilename(filetypes=[("PCB-AI design", "*.json"),
                                                          ("JSON", "*.json"), ("All files", "*.*")])
        if not filename:
            return
        try:
            self._set_design(Design.load(filename), Path(filename))
            self._log(f"Opened {filename}")
        except (OSError, ValueError, KeyError) as error:
            messagebox.showerror("Open failed", str(error))

    def _read_editor(self) -> Design:
        return Design.from_dict(json.loads(self.json_text.get("1.0", "end")))
    
    def save_design(self) -> None:
        try:
            design = self._read_editor()
            filename = self.current_path or Path(filedialog.asksaveasfilename(
                defaultextension=".json", filetypes=[("PCB-AI design", "*.json")]))
            if not str(filename):
                return
            filename.write_text(json.dumps(design.to_dict(), indent=2, ensure_ascii=False),
                                encoding="utf-8")
            self._set_design(design, filename)
            self._log(f"Saved {filename}")
        except (OSError, ValueError, KeyError, TypeError) as error:
            messagebox.showerror("Save failed", str(error))

    def _current(self) -> Design:
        self.design = self._read_editor()
        return self.design

    def ai_draft(self) -> None:
        prompt = simpledialog.askstring("AI circuit draft", "Describe the circuit:")
        if not prompt:
            return
        try:
            payload = draft_design(prompt)
            self._set_design(Design.from_dict(payload))
            self._log("AI returned a draft. Review every component and connection.")
        except (AIProviderError, ValueError, KeyError) as error:
            messagebox.showerror("AI draft failed", str(error))

    def validate(self) -> None:
        try:
            issues = validate_design(self._current())
            self._report("Structural validation", issues)
        except (ValueError, KeyError, TypeError) as error:
            messagebox.showerror("Invalid design JSON", str(error))

    def erc(self) -> None:
        try:
            self._report("ERC", run_erc(self._current()))
        except (ValueError, KeyError, TypeError) as error:
            messagebox.showerror("ERC failed", str(error))

    def drc(self) -> None:
        try:
            self._report("Preliminary DRC", run_drc(self._current()))
        except (ValueError, KeyError, TypeError) as error:
            messagebox.showerror("DRC failed", str(error))

    def _report(self, title, issues) -> None:
        if not issues:
            self._log(f"{title}: no issues found.")
            return
        for issue in issues:
            self._log(f"{title}: {issue.severity.upper()} {issue.code}: {issue.message}")
        if any(issue.severity == "error" for issue in issues):
            self._log(f"{title}: FAILED")

    def autoroute(self) -> None:
        try:
            design = self._current()
            pads, keepouts = resolve_design_pads(design)
            result = route_nets(
                pads, width_mm=design.board.width_mm, height_mm=design.board.height_mm,
                obstacles=keepouts,
            )
            self._log(f"Autoroute: {len(result.tracks)} segments; unrouted: "
                      f"{', '.join(result.unrouted) or 'none'}")
            filename = filedialog.asksaveasfilename(defaultextension=".json",
                                                     initialfile="routes.json")
            if filename:
                payload = {"tracks": [
                    {"net": t.net, "layer": t.layer, "width_mm": t.width_mm,
                     "points": [{"x_mm": p.x, "y_mm": p.y} for p in t.points]}
                    for t in result.tracks], "unrouted": result.unrouted}
                Path(filename).write_text(json.dumps(payload, indent=2), encoding="utf-8")
                self._log(f"Routes saved to {filename}")
        except (ValueError, KeyError, StopIteration, FootprintError) as error:
            messagebox.showerror("Autoroute failed", str(error))

    def export_kicad(self) -> None:
        try:
            design = self._current()
            filename = filedialog.asksaveasfilename(defaultextension=".kicad_pcb",
                                                     filetypes=[("KiCad PCB", "*.kicad_pcb")])
            if filename:
                pads, keepouts = resolve_design_pads(design)
                result = route_nets(
                    pads, width_mm=design.board.width_mm, height_mm=design.board.height_mm,
                    obstacles=keepouts,
                )
                write_kicad_pcb(design, filename, result.tracks)
                self._log(
                    f"KiCad board exported with {len(result.tracks)} routed track(s): {filename}"
                )
                if result.unrouted:
                    self._log("Unrouted nets: " + ", ".join(result.unrouted))
        except (ValueError, KeyError, FootprintError) as error:
            messagebox.showerror("KiCad export failed", str(error))

    def export_bom(self) -> None:
        try:
            design = self._current()
            filename = filedialog.asksaveasfilename(defaultextension=".csv",
                                                     filetypes=[("CSV", "*.csv")])
            if filename:
                write_bom_csv(design, filename)
                self._log(f"BOM exported: {filename}")
        except (ValueError, KeyError) as error:
            messagebox.showerror("BOM export failed", str(error))


def main() -> None:
    app = PCBApplication()
    app.mainloop()


if __name__ == "__main__":
    main()
