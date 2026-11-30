"""Desktop-only smoke test; on headless Ubuntu run via xvfb-run."""
import tkinter as tk
from unittest.mock import patch
import tempfile
from pathlib import Path
from main import App


def run():
    root = tk.Tk()
    root.withdraw()
    try:
        app = App(root)
        root.update()
        assert app.tag.dimensions.tag_size == 50
        app.variables["total"].set("100")
        app.refresh()
        assert app.tag.dimensions.tag_size == 80
        app.standard.set(False)
        app.variables["margin"].set("5")
        app.refresh()
        assert app.tag.dimensions.tag_size == 90
        app.variables["tag"].set("37.5")
        app.refresh()
        assert app.tag.dimensions.total_size == 47.5
        app.variables["id"].set("587")
        app.refresh()
        assert app.tag is None
        assert all("disabled" in b.state() for b in app.export_buttons)
        app.variables["id"].set("586")
        app.refresh()
        assert app.tag.tag_id == 586
        app.variables["tag"].set("")
        app.refresh()
        assert app.tag is None
        app.variables["tag"].set("50")
        app.refresh()
        with tempfile.TemporaryDirectory() as directory:
            app.variables["directory"].set(directory)
            app.variables["filename"].set("smoke")
            for extension in ("dxf", "svg", "png"):
                app.export(extension)
                assert (Path(directory) / f"smoke.{extension}").is_file()
            app.variables["filename"].set("../bad")
            with patch("main.messagebox.showerror") as error:
                app.export("dxf")
                error.assert_called_once()
        print("GUI smoke passed: preview, size coupling, validation, all exports.")
    finally:
        root.destroy()


if __name__ == "__main__":
    run()
