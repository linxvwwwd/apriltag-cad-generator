"""Planar, closed straight-edged polylines in millimeters."""
import ezdxf

MODES = ("Complete pattern", "Black pattern only")


def export_dxf(tag, path, mode="Complete pattern"):
    if mode not in MODES:
        raise ValueError("Unknown DXF export mode.")
    doc = ezdxf.new("R2010")
    doc.units = 4
    doc.header["$INSUNITS"] = 4
    doc.header["$MEASUREMENT"] = 1
    doc.header["$INSBASE"] = (0, 0, 0)
    doc.layers.new("TAG_PATTERN", dxfattribs={"color": 7})
    doc.layers.new("OUTER_BOUNDARY", dxfattribs={"color": 7})
    model = doc.modelspace()
    for ring in tag.contours_mm():
        model.add_lwpolyline(ring, close=True, dxfattribs={"layer": "TAG_PATTERN", "elevation": 0})
    if mode == "Complete pattern":
        model.add_lwpolyline(tag.outer_boundary(), close=True,
                             dxfattribs={"layer": "OUTER_BOUNDARY", "elevation": 0})
    doc.saveas(path)
