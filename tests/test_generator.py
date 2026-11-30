"""Independent geometry, code dictionary, detector, export and GUI checks.

Run from project root: python -m unittest discover -s tests -v
"""
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

import cv2
import ezdxf
import numpy as np
from PIL import Image

from dxf_exporter import export_dxf
from tag_generator import (Dimensions, Tag, black_cells, export_png, export_svg,
                           family_data, grid_contours, official_image,
                           signed_area)

IDS = (0, 1, 10, 100, 586)
SIZES = (20, 30, 50, 100, 37.5)
EPSILON = 1e-6


def edges(ring):
    return list(zip(ring, ring[1:] + ring[:1]))


def contains(ring, point):
    x, y = point
    inside = False
    for a, b in edges(ring):
        if (a[1] > y) != (b[1] > y):
            crossing_x = a[0] + (y - a[1]) * (b[0] - a[0]) / (b[1] - a[1])
            if x < crossing_x:
                inside = not inside
    return inside


def intersect(a, b, c, d):
    # General segment test, including collinear overlap and endpoint contacts.
    def cross(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    if (max(a[0], b[0]) < min(c[0], d[0]) or max(c[0], d[0]) < min(a[0], b[0])
            or max(a[1], b[1]) < min(c[1], d[1]) or max(c[1], d[1]) < min(a[1], b[1])):
        return False
    return cross(a, b, c) * cross(a, b, d) <= 0 and cross(c, d, a) * cross(c, d, b) <= 0


def assert_rings(test, rings):
    segments = set()
    for ring in rings:
        test.assertGreaterEqual(len(ring), 4)
        test.assertEqual(len(ring), len(set(ring)), "Repeated pinch vertex")
        test.assertNotEqual(signed_area(ring), 0)
        ring_edges = edges(ring)
        for i, (a, b) in enumerate(ring_edges):
            test.assertNotEqual(a, b)
            key = tuple(sorted((a, b)))
            test.assertNotIn(key, segments)
            segments.add(key)
            for j in range(i + 1, len(ring_edges)):
                if j == i + 1 or (i == 0 and j == len(ring_edges) - 1):
                    continue
                test.assertFalse(intersect(a, b, *ring_edges[j]), "Self-intersection")


def dxf_rings(doc, layer):
    return [[(float(p[0]), float(p[1])) for p in entity.get_points("xy")]
            for entity in doc.modelspace() if entity.dxf.layer == layer]


def bbox(rings):
    points = [p for ring in rings for p in ring]
    return tuple(max(p[i] for p in points) - min(p[i] for p in points) for i in range(2))


def dxf_pixels(rings, tag):
    """Sample reloaded CAD boundaries, independent of the raster exporter."""
    d = tag.dimensions
    # Standard margin: a 10x10 exact-cell grid, with image Y downward.
    image = Image.new("L", (10, 10), 255)
    for y in range(10):
        for x in range(10):
            point = (tag.offset + (x + .5) * d.cell_size,
                     tag.offset + (9 - y + .5) * d.cell_size)
            winding = sum((1 if signed_area(ring) > 0 else -1)
                          for ring in rings if contains(ring, point))
            if winding == 1:
                image.putpixel((x, y), 0)
            elif winding != 0:
                raise AssertionError(f"Invalid winding: {winding}")
    return image


class EncodingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36h11)
        cls.detector = cv2.aruco.ArucoDetector(cls.dictionary)

    def assert_detected(self, image, tag_id):
        raster = np.asarray(image.resize((600, 600), Image.Resampling.NEAREST))
        _corners, ids, _rejected = self.detector.detectMarkers(raster)
        self.assertIsNotNone(ids)
        self.assertEqual(ids.flatten().tolist(), [tag_id])

    def test_all_587_official_codes_against_independent_dictionary_and_detector(self):
        self.assertEqual(len(family_data()[0]), 587)
        for tag_id in range(587):
            with self.subTest(tag_id=tag_id):
                image = official_image(tag_id)
                marker = cv2.aruco.generateImageMarker(self.dictionary, tag_id, 8)
                # OpenCV canonical marker is 180 degrees from AprilRobotics' renderer.
                np.testing.assert_array_equal(np.asarray(image)[1:9, 1:9], np.rot90(marker, 2))
                self.assert_detected(image, tag_id)

    def test_all_587_exact_topology_area_and_pixel_membership(self):
        for tag_id in range(587):
            with self.subTest(tag_id=tag_id):
                cells = black_cells(tag_id)
                rings = grid_contours(cells)
                assert_rings(self, rings)
                self.assertEqual(sum(map(signed_area, rings)), len(cells))
                for y in range(8):
                    for x in range(8):
                        winding = sum((1 if signed_area(ring) > 0 else -1)
                                      for ring in rings if contains(ring, (x + .5, y + .5)))
                        self.assertEqual(winding, int((x, y) in cells))

    def test_no_mirror_and_all_rotations(self):
        for tag_id in IDS:
            image = official_image(tag_id)
            for rotation in (0, 90, 180, 270):
                self.assert_detected(image.rotate(rotation), tag_id)
            original = np.asarray(image)
            self.assertFalse(np.array_equal(original, np.fliplr(original)))
            self.assertFalse(np.array_equal(original, np.flipud(original)))


class GeometryTests(unittest.TestCase):
    def test_exhaustive_3x3_topologies_and_corner_contacts(self):
        for mask in range(512):
            cells = {(i % 3, i // 3) for i in range(9) if mask & (1 << i)}
            rings = grid_contours(cells)
            assert_rings(self, rings)
            self.assertEqual(sum(map(signed_area, rings)), len(cells))
        diagonal = grid_contours({(0, 0), (1, 1)})
        self.assertEqual(len(diagonal), 2)
        hole = grid_contours({(x, y) for x in range(3) for y in range(3)} - {(1, 1)})
        self.assertEqual(sorted(map(signed_area, hole)), [-1, 9])

    def test_25_size_id_pairs_both_origins_reloaded_dxf_and_detector(self):
        detector = EncodingTests()
        detector.detector = cv2.aruco.ArucoDetector(
            cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36h11))
        with tempfile.TemporaryDirectory() as directory:
            for tag_id in IDS:
                for size in SIZES:
                    for origin in ("Center", "Bottom-left"):
                        with self.subTest(tag_id=tag_id, size=size, origin=origin):
                            tag = Tag(tag_id, Dimensions.from_tag(size), origin=origin)
                            path = Path(directory) / "test.dxf"
                            export_dxf(tag, path)
                            doc = ezdxf.readfile(path)
                            self.assertFalse(doc.audit().has_errors)
                            self.assertEqual(doc.header["$INSUNITS"], 4)
                            self.assertEqual(doc.header["$MEASUREMENT"], 1)
                            for entity in doc.modelspace():
                                self.assertEqual(entity.dxftype(), "LWPOLYLINE")
                                self.assertTrue(entity.closed)
                                self.assertEqual(entity.dxf.elevation, 0)
                                self.assertTrue(all(p[4] == 0 for p in entity.get_points()))
                            pattern = dxf_rings(doc, "TAG_PATTERN")
                            outer = dxf_rings(doc, "OUTER_BOUNDARY")
                            assert_rings(self, pattern + outer)
                            for actual in bbox(pattern):
                                self.assertLessEqual(abs(actual - size), EPSILON)
                            for actual in bbox(outer):
                                self.assertLessEqual(abs(actual - size * 1.25), EPSILON)
                            area = sum(map(signed_area, pattern))
                            self.assertLessEqual(abs(area - len(tag.cells) * (size / 8) ** 2), EPSILON)
                            expected_offset = -size * 1.25 / 2 if origin == "Center" else 0
                            self.assertEqual(min(x for x, y in outer[0]), expected_offset)
                            image = dxf_pixels(pattern, tag)
                            np.testing.assert_array_equal(np.asarray(image), np.asarray(official_image(tag_id)))
                            detector.assert_detected(image, tag_id)

    def test_custom_margin_modes_svg_png_and_size_inverses(self):
        with tempfile.TemporaryDirectory() as directory:
            for size in SIZES:
                for margin in (.75, 2.5, 7.125):
                    d = Dimensions.from_tag(size, margin)
                    reverse = Dimensions.from_total(d.total_size, margin)
                    self.assertAlmostEqual(reverse.tag_size, size, delta=EPSILON)
                    tag = Tag(100, d, origin="Bottom-left")
                    path = Path(directory) / "test.dxf"
                    export_dxf(tag, path)
                    doc = ezdxf.readfile(path)
                    self.assertEqual(bbox(dxf_rings(doc, "OUTER_BOUNDARY")), (d.total_size, d.total_size))
                    export_dxf(tag, path, "Black pattern only")
                    doc = ezdxf.readfile(path)
                    self.assertFalse(dxf_rings(doc, "OUTER_BOUNDARY"))
                    export_svg(tag, Path(directory) / "test.svg")
                    svg = ET.parse(Path(directory) / "test.svg").getroot()
                    self.assertEqual(svg.attrib["width"], f"{d.total_size:.15g}mm")
                    self.assertEqual(svg.attrib["viewBox"], f"0 0 {d.total_size:.15g} {d.total_size:.15g}")
                    # Sample actual SVG path coordinates with its even-odd fill rule.
                    import re
                    svg_rings = []
                    for subpath in svg[1].attrib["d"].split(" Z"):
                        coordinates = re.findall(r"([-+\d.eE]+),([-+\d.eE]+)", subpath)
                        if coordinates:
                            svg_rings.append([(float(x), float(y)) for x, y in coordinates])
                    for y in range(8):
                        for x in range(8):
                            point = (margin + (x + .5) * d.cell_size, margin + (y + .5) * d.cell_size)
                            self.assertEqual(sum(contains(r, point) for r in svg_rings) % 2,
                                             int((x, 7 - y) in tag.cells))
                    export_png(tag, Path(directory) / "test.png")
                    with Image.open(Path(directory) / "test.png") as image:
                        self.assertEqual(image.size, (1000, 1000))
                        self.assertEqual(set(np.asarray(image).flatten()), {0, 255})
                        for x, y in tag.cells:
                            pixel = (int((margin + (x + .5) * d.cell_size) / d.total_size * 1000),
                                     int((margin + (7 - y + .5) * d.cell_size) / d.total_size * 1000))
                            self.assertEqual(image.getpixel(pixel), 0)
            self.assertAlmostEqual(Dimensions.from_total(62.5).tag_size, 50)
            self.assertAlmostEqual(Dimensions.from_tag(50).margin, 6.25)

    def test_invalid_parameters(self):
        for value in ("", " ", "abc", 0, -1, "nan", "inf", None):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    Dimensions.from_tag(value)
                with self.assertRaises(ValueError):
                    Dimensions.from_total(value)
                if value is not None:  # None intentionally requests the standard margin.
                    with self.assertRaises(ValueError):
                        Dimensions.from_tag(50, value)
        for tag_id in (-1, 587, "", "1.0", 1.5, True, None):
            with self.assertRaises(ValueError):
                Tag(tag_id, Dimensions.from_tag(50))
        with self.assertRaises(ValueError):
            Dimensions.from_total(10, 6)
        with self.assertRaises(ValueError):
            Tag(0, Dimensions.from_tag(50), family="tag25h9")
        with self.assertRaises(ValueError):
            Tag(0, Dimensions.from_tag(50), origin="invalid")


if __name__ == "__main__":
    unittest.main()
