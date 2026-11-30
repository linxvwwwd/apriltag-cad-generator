"""Rebuild all three reference outputs without starting the GUI."""
from pathlib import Path
from dxf_exporter import export_dxf
from tag_generator import Dimensions, Tag, export_png, export_svg


def main():
    directory = Path(__file__).resolve().parent / "examples"
    directory.mkdir(exist_ok=True)
    tag = Tag(0, Dimensions.from_tag(50))
    stem = directory / "tag36h11_id0_50mm"
    export_dxf(tag, stem.with_suffix(".dxf"))
    export_svg(tag, stem.with_suffix(".svg"))
    export_png(tag, stem.with_suffix(".png"))
    print("Generated ID 0: black frame 50 x 50 mm; full pattern 62.5 x 62.5 mm.")


if __name__ == "__main__":
    main()
