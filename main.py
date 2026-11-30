"""Run with: python main.py"""
import os
from pathlib import Path
import subprocess
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from PIL import ImageTk

from dxf_exporter import MODES, export_dxf
from tag_generator import Dimensions, FAMILIES, Tag, export_png, export_svg, render_image

ROOT = Path(__file__).resolve().parent


class App:
    def __init__(self, root):
        self.root = root
        root.title("AprilTag CAD Generator")
        self.variables = {name: tk.StringVar(value=value) for name, value in {
            "family": "tag36h11", "id": "0", "tag": "50", "total": "62.5",
            "margin": "6.25", "origin": "Center", "mode": "Complete pattern",
            "directory": str(ROOT / "output"), "filename": "tag36h11_id0_50mm",
        }.items()}
        self.standard = tk.BooleanVar(value=True)
        self.updating = False
        self.authority = "tag"
        self.pending = None
        self.tag = None
        self.photo = None
        form = ttk.Frame(root, padding=16)
        form.grid(row=0, column=0, sticky="nsew")
        preview = ttk.Frame(root, padding=16)
        preview.grid(row=0, column=1, sticky="nsew")
        row = 0
        for name, label, choices in [
            ("family", "Tag family", FAMILIES), ("id", "Tag ID (0–586)", None),
            ("tag", "Tag size (mm)", None), ("total", "Total size (mm)", None),
            ("margin", "White margin (mm)", None), ("origin", "CAD origin", ("Center", "Bottom-left")),
            ("mode", "DXF mode", MODES), ("directory", "Output directory", None),
            ("filename", "Output filename (without extension)", None),
        ]:
            ttk.Label(form, text=label).grid(row=row, column=0, sticky="w", pady=(8, 1))
            row += 1
            if choices:
                widget = ttk.Combobox(form, textvariable=self.variables[name], values=choices,
                                      state="readonly", width=37)
            else:
                widget = ttk.Entry(form, textvariable=self.variables[name], width=40)
            widget.grid(row=row, column=0, sticky="ew")
            row += 1
            if name == "margin":
                self.margin_entry = widget
                ttk.Checkbutton(form, text="Standard margin (1 cell)", variable=self.standard,
                                command=lambda: self.changed("margin")).grid(row=row, column=0, sticky="w")
                row += 1
            if name == "directory":
                ttk.Button(form, text="Browse…", command=self.browse).grid(row=row, column=0, sticky="w")
                row += 1
        ttk.Button(form, text="Generate / Preview", command=self.refresh).grid(row=row, column=0, pady=12)
        row += 1
        self.export_buttons = []
        buttons = ttk.Frame(form)
        buttons.grid(row=row, column=0)
        for column, extension in enumerate(("DXF", "SVG", "PNG")):
            button = ttk.Button(buttons, text=f"Export {extension}",
                                command=lambda ext=extension.lower(): self.export(ext))
            button.grid(row=0, column=column, padx=3)
            self.export_buttons.append(button)
        ttk.Button(form, text="Open output folder", command=self.open_folder).grid(row=row + 1, column=0, pady=8)
        self.canvas = tk.Canvas(preview, width=440, height=440, background="#dedede", highlightthickness=0)
        self.canvas.pack()
        self.details = ttk.Label(preview, justify="left", font=("TkDefaultFont", 11))
        self.details.pack(anchor="w", pady=12)
        self.status = ttk.Label(preview, wraplength=440, justify="left")
        self.status.pack(anchor="w", pady=8)
        for name in ("family", "id", "tag", "total", "margin", "origin"):
            self.variables[name].trace_add("write", lambda *_args, key=name: self.changed(key))
        self.refresh()

    def changed(self, name):
        if self.updating:
            return
        if name in ("tag", "total"):
            self.authority = name
        # Never export an old preview while an input is incomplete or invalid.
        self.tag = None
        for button in self.export_buttons:
            button.state(["disabled"])
        if self.pending is not None:
            self.root.after_cancel(self.pending)
        self.pending = self.root.after(180, self.refresh)

    def refresh(self):
        if self.pending is not None:
            self.root.after_cancel(self.pending)
            self.pending = None
        self.margin_entry.configure(state="disabled" if self.standard.get() else "normal")
        try:
            margin = None if self.standard.get() else self.variables["margin"].get()
            if self.authority == "total":
                dimensions = Dimensions.from_total(self.variables["total"].get(), margin)
            else:
                dimensions = Dimensions.from_tag(self.variables["tag"].get(), margin)
            tag = Tag(self.variables["id"].get(), dimensions,
                      self.variables["family"].get(), self.variables["origin"].get())
            photo = ImageTk.PhotoImage(render_image(tag, 440), master=self.root)
            self.updating = True
            try:
                for key, value in (("tag", dimensions.tag_size), ("total", dimensions.total_size),
                                   ("margin", dimensions.margin)):
                    self.variables[key].set(format(value, ".15g"))
            finally:
                self.updating = False
            self.photo, self.tag = photo, tag
            self.canvas.delete("all")
            self.canvas.create_image(220, 220, image=photo)
            self.details.configure(text=(
                f"{tag.family}  •  ID {tag.tag_id}\n"
                f"Black border: {dimensions.tag_size:.12g} × {dimensions.tag_size:.12g} mm\n"
                f"Full pattern: {dimensions.total_size:.12g} × {dimensions.total_size:.12g} mm\n"
                f"Cell size: {dimensions.cell_size:.12g} mm\n"
                f"White margin: {dimensions.margin:.12g} mm\n"
                f"CAD origin: {tag.origin}"))
            self.status.configure(text="Ready. Tag size is the black frame outer edge; preview is a top view.")
            for button in self.export_buttons:
                button.state(["!disabled"])
        except (ValueError, OSError) as error:
            self.tag = None
            self.canvas.delete("all")
            self.details.configure(text="")
            self.status.configure(text=str(error))
            for button in self.export_buttons:
                button.state(["disabled"])

    def browse(self):
        directory = filedialog.askdirectory(parent=self.root)
        if directory:
            self.variables["directory"].set(directory)

    def output_directory(self):
        value = self.variables["directory"].get().strip()
        if not value:
            raise ValueError("Choose an output directory.")
        directory = Path(value).expanduser()
        directory.mkdir(parents=True, exist_ok=True)
        return directory

    def export(self, extension):
        self.refresh()
        if self.tag is None:
            return
        try:
            filename = self.variables["filename"].get().strip()
            if (not filename or filename.endswith((".", " "))
                    or any(c in filename for c in '<>:"/\\|?*')
                    or any(ord(c) < 32 for c in filename)
                    or filename.split(".")[0].upper() in
                    {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)),
                     *(f"LPT{i}" for i in range(1, 10))}):
                raise ValueError("Enter a valid filename without folders or reserved characters.")
            path = self.output_directory() / f"{filename}.{extension}"
            if path.exists() and not messagebox.askyesno("Overwrite file?", str(path), parent=self.root):
                return
            if extension == "dxf":
                export_dxf(self.tag, path, self.variables["mode"].get())
            elif extension == "svg":
                export_svg(self.tag, path)
            else:
                export_png(self.tag, path)
            self.status.configure(text=f"Saved: {path}")
        except (ValueError, OSError) as error:
            messagebox.showerror("Export failed", str(error), parent=self.root)

    def open_folder(self):
        try:
            directory = str(self.output_directory().resolve())
            if sys.platform == "win32":
                os.startfile(directory)
            elif sys.platform == "darwin":
                subprocess.Popen(["open", directory])
            else:
                subprocess.Popen(["xdg-open", directory])
        except OSError as error:
            messagebox.showerror("Cannot open folder", str(error), parent=self.root)


if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()
