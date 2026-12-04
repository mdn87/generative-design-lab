"""Evidence checks for the linear Orca deposition reader and contact test."""

import hashlib
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from gryphon_toolpaths import (
    Footprint,
    Line,
    describe_layers,
    extract,
    placement,
    touches,
)


def line(points, feature="outer wall", width=0.4, role="perimeter"):
    path = Line(role, [points[0]])
    for point in points[1:]:
        path.append(point, feature, width)
    return path


def square(x, y, size, seam=0.0):
    return line([(x, y), (x + size, y), (x + size, y + size), (x, y + size), (x, y + seam)])


class EmittedToolpathTests(unittest.TestCase):
    def test_3mf_toolpath_identity_includes_part_orientation_and_hash(self):
        with TemporaryDirectory() as scratch:
            root = Path(scratch)
            gcode = root / "plate_1.gcode"
            gcode.write_bytes(b"sample toolpath")
            model = (
                '<model xmlns:p="urn:3mf-production"><resources><object><components>'
                '<component p:path="/3D/part.model" transform="1 0 0 0 1 0 0 0 1 0 0 0"/>'
                '</components></object></resources><build><item transform="1 0 0 0 1 0 0 0 1 112 108 15"/>'
                "</build></model>"
            )
            with ZipFile(root / "placement.3mf", "w") as archive:
                archive.writestr("3D/3dmodel.model", model)
                archive.writestr("3D/part.model", b"sample part")
                archive.writestr(
                    "Metadata/plate_1.gcode.md5",
                    hashlib.md5(gcode.read_bytes(), usedforsecurity=False).hexdigest(),
                )
            identity, xy = placement(gcode)
            self.assertEqual(xy, (112, 108))
            self.assertEqual(identity[0], hashlib.sha256(b"sample part").hexdigest())
            self.assertEqual(identity[-1], 15)
            gcode.write_bytes(b"different toolpath")
            with self.assertRaisesRegex(ValueError, "does not match"):
                placement(gcode)

    def test_extract_preserves_width_feature_breaks_travel_and_support_outside_object(
        self,
    ):
        sample = """;Z:0.2
;HEIGHT:0.2
M83
EXCLUDE_OBJECT_START NAME=obj
;TYPE:Outer wall
;WIDTH:0.4
G1 X1 Y0 E.1
;TYPE:Overhang wall
;WIDTH:0.5
G1 X2 Y0 E.1
G1 X3 Y0
G1 X4 Y0 E.1
;WIPE_START
G1 X5 Y0 E.1
;WIPE_END
EXCLUDE_OBJECT_END NAME=obj
;TYPE:Support interface
G1 X6 Y0 E.1
"""
        paths = extract(sample)[0][0.2]
        self.assertEqual([p.role for p in paths], ["perimeter", "perimeter", "support"])
        self.assertEqual(paths[0].points_mm, [(0, 0), (1, 0), (2, 0)])
        self.assertEqual(paths[0].runs, [[0, "outer wall", 0.4], [1, "overhang wall", 0.5]])
        self.assertEqual(paths[1].points_mm, [(3, 0), (4, 0)])
        self.assertEqual(paths[2].points_mm, [(5, 0), (6, 0)])
        with self.assertRaisesRegex(ValueError, "G2"):
            extract(sample + "G2 X7 Y0 I1 J1 E.1\n")

    def test_bead_intersection_checks_width_crossings_and_enclosed_prior_material(self):
        self.assertTrue(touches(((0, 0), (2, 0), 0.2), ((1, -1), (1, 1), 0.2)))
        self.assertTrue(touches(((0, 0), (2, 0), 0.2), ((0, 0.39), (2, 0.39), 0.2)))
        self.assertFalse(touches(((0, 0), (2, 0), 0.2), ((0, 0.41), (2, 0.41), 0.2)))
        self.assertTrue(
            Footprint([line([(1, 1), (2, 1)], role="support")]).intersects_enclosure(square(0, 0, 4))
        )

    def test_marks_only_seam_closed_island_and_looks_through_support_only_sublayer(
        self,
    ):
        remote = square(12, 12, 2)
        island = square(0, 0, 2, seam=0.04)
        open_path = square(20, 20, 2, seam=0.8)
        base = line([(0, 1), (2, 1)], "support interface", role="support")
        layers = {
            0.2: [remote, base],
            0.3: [base],
            0.4: [remote],
            0.6: [remote, island, open_path],
        }
        steps = {0.2: 0.2, 0.3: 0.1, 0.4: 0.1, 0.6: 0.2}
        report, candidates = describe_layers(layers, steps, 0.2, 0.2, 0.2)
        self.assertEqual(report[-1]["paths"]["open_paths"], 1)
        self.assertEqual(len(candidates), 1)
        self.assertEqual(candidates[0]["bounds_xy_mm"], [0, 0, 2, 2])
        self.assertEqual(candidates[0]["seam_gap_mm"], 0.04)
        self.assertEqual(candidates[0]["support_z_under_enclosure_mm"], [0.2, 0.3])
