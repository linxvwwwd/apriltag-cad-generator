"""Official tag36h11 data, consistent dimensions and exact grid boundaries."""
from dataclasses import dataclass
from functools import lru_cache
import hashlib
import math
from pathlib import Path
import re

from PIL import Image, ImageDraw

ASSETS = Path(__file__).resolve().parent / "assets"
FAMILIES = ("tag36h11",)


@lru_cache(maxsize=1)
def family_data(family="tag36h11"):
    if family not in FAMILIES:
        raise ValueError("Only tag36h11 is supported.")
    raw = (ASSETS / "tag36h11.c").read_bytes().replace(b"\r\n", b"\n")
    # Check the original Git blob hash, including its header, before using data.
    digest = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    if digest != "94acacaaa473d5b1bc530dee625eb7ea388f4928":
        raise ValueError("Official encoding resource is damaged; restore assets/tag36h11.c.")
    source = raw.decode("utf-8")
    codes = tuple(int(code, 16) for code in re.findall(r"0x([0-9a-f]+)UL", source))
    xs = dict((int(i), int(x)) for i, x in re.findall(r"bit_x\[(\d+)\] = (\d+);", source))
    ys = dict((int(i), int(y)) for i, y in re.findall(r"bit_y\[(\d+)\] = (\d+);", source))
    assert len(codes) == 587 and len(xs) == len(ys) == 36
    return codes, tuple((xs[i], ys[i]) for i in range(36))


def validate_id(tag_id, family="tag36h11"):
    codes, _ = family_data(family)
    if isinstance(tag_id, bool) or not re.fullmatch(r"[0-9]+", str(tag_id)):
        raise ValueError("Tag ID must be an integer from 0 to 586.")
    tag_id = int(tag_id)
    if not 0 <= tag_id < len(codes):
        raise ValueError("Tag ID must be from 0 to 586.")
    return tag_id


def positive_number(value, name):
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a finite positive number.") from None
    if not math.isfinite(number) or number <= 0:
        raise ValueError(f"{name} must be a finite positive number.")
    return number


@dataclass(frozen=True)
class Dimensions:
    tag_size: float
    margin: float

    def __post_init__(self):
        object.__setattr__(self, "tag_size", positive_number(self.tag_size, "Tag size"))
        object.__setattr__(self, "margin", positive_number(self.margin, "White margin"))
        if not math.isfinite(self.total_size):
            raise ValueError("Total size is too large.")
        if self.cell_size == 0 or self.total_size <= self.tag_size:
            raise ValueError("Dimensions cannot be represented accurately; increase the margin.")

    @property
    def cell_size(self):
        return self.tag_size / 8

    @property
    def total_size(self):
        return self.tag_size + 2 * self.margin

    @classmethod
    def from_tag(cls, tag_size, margin=None):
        tag = positive_number(tag_size, "Tag size")
        return cls(tag, tag / 8 if margin is None else positive_number(margin, "White margin"))

    @classmethod
    def from_total(cls, total_size, margin=None):
        total = positive_number(total_size, "Total size")
        if margin is None:
            return cls.from_tag(total * 8 / 10)
        margin = positive_number(margin, "White margin")
        return cls.from_tag(total - 2 * margin, margin)


def official_image(tag_id, family="tag36h11"):
    """Direct implementation of AprilRobotics apriltag_to_image (no bit guessing)."""
    tag_id = validate_id(tag_id, family)
    codes, coordinates = family_data(family)
    image = Image.new("L", (10, 10), 255)
    image.paste(0, (1, 1, 9, 9))
    for index, (x, y) in enumerate(coordinates):
        if codes[tag_id] & (1 << (35 - index)):
            image.putpixel((x + 1, y + 1), 255)
    return image


def black_cells(tag_id, family="tag36h11"):
    """Integer cells in CAD coordinates: X right, Y up, black frame spans 0..8."""
    image = official_image(tag_id, family)
    return {(x, 7 - y) for y in range(8) for x in range(8)
            if image.getpixel((x + 1, y + 1)) == 0}


def signed_area(points):
    return sum(a[0] * b[1] - b[0] * a[1]
               for a, b in zip(points, points[1:] + points[:1])) / 2


def _split_repeated_vertices(walk):
    """A connected region can touch itself at a corner; split into simple rings."""
    seen = {}
    for index, point in enumerate(walk):
        if point in seen:
            start = seen[point]
            yield from _split_repeated_vertices(walk[start:index])
            yield from _split_repeated_vertices(walk[:start] + walk[index:])
            return
        seen[point] = index
    if walk:
        yield walk


def grid_contours(cells):
    """Cancel shared unit edges; trace with black on left. No floating point here.

    At a checkerboard vertex take the left turn to keep diagonal pixels separate.
    Split residual pinch vertices, retaining signed outer/hole orientation.
    """
    edges = set()
    for x, y in cells:
        ring = [(x, y), (x + 1, y), (x + 1, y + 1), (x, y + 1)]
        for a, b in zip(ring, ring[1:] + ring[:1]):
            if (b, a) in edges:
                edges.remove((b, a))
            else:
                edges.add((a, b))
    outgoing = {}
    for a, b in edges:
        outgoing.setdefault(a, []).append(b)
    directions = {(1, 0): 0, (0, 1): 1, (-1, 0): 2, (0, -1): 3}
    successors = {}
    for a, b in edges:
        incoming = directions[(b[0] - a[0], b[1] - a[1])]
        def turn_priority(c):
            direction = directions[(c[0] - b[0], c[1] - b[1])]
            return {1: 0, 0: 1, 3: 2, 2: 3}[(direction - incoming) % 4]
        successors[(a, b)] = (b, min(outgoing[b], key=turn_priority))
    contours = []
    while edges:
        first = min(edges)
        edge = first
        walk = []
        while True:
            edges.remove(edge)
            walk.append(edge[0])
            edge = successors[edge]
            if edge == first:
                break
        for ring in _split_repeated_vertices(walk):
            # Only eliminate exactly collinear vertices; never approximate geometry.
            corners = []
            for i, b in enumerate(ring):
                a, c = ring[i - 1], ring[(i + 1) % len(ring)]
                if (b[0] - a[0]) * (c[1] - b[1]) != (b[1] - a[1]) * (c[0] - b[0]):
                    corners.append(b)
            contours.append(corners)
    return contours


@dataclass(frozen=True)
class Tag:
    tag_id: int
    dimensions: Dimensions
    family: str = "tag36h11"
    origin: str = "Center"

    def __post_init__(self):
        object.__setattr__(self, "tag_id", validate_id(self.tag_id, self.family))
        if self.origin not in ("Center", "Bottom-left"):
            raise ValueError("Origin must be Center or Bottom-left.")

    @property
    def cells(self):
        return black_cells(self.tag_id, self.family)

    @property
    def offset(self):
        return -self.dimensions.total_size / 2 if self.origin == "Center" else 0.0

    def point_mm(self, point):
        d = self.dimensions
        return tuple(self.offset + d.margin + coord * d.cell_size for coord in point)

    def contours_mm(self):
        return [[self.point_mm(point) for point in ring] for ring in grid_contours(self.cells)]

    def outer_boundary(self):
        lo, hi = self.offset, self.offset + self.dimensions.total_size
        return [(lo, lo), (hi, lo), (hi, hi), (lo, hi)]


def render_image(tag, pixels=1000):
    """Rasterize exact cells with hard edges. Pixel rounding is only for preview/PNG."""
    if not isinstance(pixels, int) or not 10 <= pixels <= 10000:
        raise ValueError("Image size must be an integer from 10 to 10000 pixels.")
    d = tag.dimensions
    image = Image.new("L", (pixels, pixels), 255)
    draw = ImageDraw.Draw(image)
    boundaries = [round((d.margin + i * d.cell_size) / d.total_size * pixels) for i in range(9)]
    if any(b <= a for a, b in zip(boundaries, boundaries[1:])):
        raise ValueError("Margin is too wide for this raster resolution; use DXF/SVG.")
    for x, y in tag.cells:
        top = 7 - y
        draw.rectangle((boundaries[x], boundaries[top], boundaries[x + 1] - 1,
                        boundaries[top + 1] - 1), fill=0)
    return image


def export_png(tag, path, pixels=1000):
    dpi = pixels / (tag.dimensions.total_size / 25.4)
    render_image(tag, pixels).save(path, dpi=(dpi, dpi))


def export_svg(tag, path):
    """SVG uses Y down; map exact CAD rings once, without mirroring X."""
    total = tag.dimensions.total_size
    commands = []
    for ring in tag.contours_mm():
        points = [(x - tag.offset, total - (y - tag.offset)) for x, y in ring]
        commands.append("M " + " L ".join(f"{x:.15g},{y:.15g}" for x, y in points) + " Z")
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{total:.15g}mm" '
           f'height="{total:.15g}mm" viewBox="0 0 {total:.15g} {total:.15g}" '
           'shape-rendering="crispEdges">\n'
           f'<rect width="{total:.15g}" height="{total:.15g}" fill="white"/>\n'
           f'<path d="{" ".join(commands)}" fill="black" fill-rule="evenodd"/>\n</svg>\n')
    Path(path).write_text(svg, encoding="utf-8")
