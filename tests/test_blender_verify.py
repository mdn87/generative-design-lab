"""Tests for the independent Blender pilot verifier (binary STL + OrcaSlicer G-code)."""

from __future__ import annotations

import hashlib
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from blender_verify import (  # noqa: E402
    StlError,
    canonical_geometry_sha256,
    quantize_mm,
    read_gcode,
    read_stl,
)

TRIANGLES = [
    ((0.0, 0.0, 0.0), (10.0, 0.0, 0.0), (0.0, 20.0, 0.0)),
    ((-1.5, 2.0, 3.0), (0.0, 0.0, 5.5), (4.0, -2.25, 1.0)),
]


def stl_bytes(triangles, header: bytes = b"blender export", attr: int = 0, normal=(0.0, 0.0, 1.0)) -> bytes:
    out = bytearray(header.ljust(80, b"\0")[:80])
    out += struct.pack("<I", len(triangles))
    for tri in triangles:
        out += struct.pack("<12fH", *normal, *tri[0], *tri[1], *tri[2], attr)
    return bytes(out)


class Fixture(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)

    def write(self, name: str, data: bytes | str) -> Path:
        path = self.dir / name
        path.write_bytes(data.encode("utf-8") if isinstance(data, str) else data)
        return path


class ReadStlTests(Fixture):
    def test_measures_binary_stl(self) -> None:
        data = stl_bytes(TRIANGLES)
        report = read_stl(self.write("a.stl", data))
        self.assertEqual(hashlib.sha256(data).hexdigest(), report["sha256"])
        self.assertEqual(2, report["triangles"])
        self.assertEqual([-1.5, -2.25, 0.0], report["min_mm"])
        self.assertEqual([10.0, 20.0, 5.5], report["max_mm"])
        self.assertEqual([11.5, 22.25, 5.5], report["dimensions_mm"])
        self.assertEqual(22.25, report["longest_axis_mm"])
        self.assertRegex(report["geometry_sha256"], r"^[0-9a-f]{64}$")

    def test_dimensions_round_float32_like_receipts(self) -> None:
        tri = [((0.0, 0.0, 0.0), (1.0, 55.3, 0.0), (0.0, 0.0, 1.0))]
        report = read_stl(self.write("f32.stl", stl_bytes(tri)))
        self.assertEqual(55.299999, report["dimensions_mm"][1])  # float32(55.3) = 55.29999923...

    def test_geometry_digest_matches_documented_packing(self) -> None:
        tri = [((1.0, 0.0, 0.0), (0.0, 0.0, 0.0), (-0.25, 2.0, 0.5))]
        # Sorted signed micrometre vertices: (-250,2000,500) < (0,0,0) < (1000,0,0).
        expected = hashlib.sha256(struct.pack("<9q", -250, 2000, 500, 0, 0, 0, 1000, 0, 0)).hexdigest()
        self.assertEqual(expected, read_stl(self.write("one.stl", stl_bytes(tri)))["geometry_sha256"])
        self.assertEqual(expected, canonical_geometry_sha256(tri))

    def test_triangles_sorted_as_full_signed_tuples(self) -> None:
        a = ((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0))
        b = ((-2.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, 0.0, 2.0))
        rows = sorted([(0, 0, 0, 0, 1000, 0, 1000, 0, 0), (-2000, 0, 0, 0, 0, 1000, 0, 0, 2000)])
        expected = hashlib.sha256(b"".join(struct.pack("<9q", *row) for row in rows)).hexdigest()
        self.assertEqual(expected, canonical_geometry_sha256([a, b]))

    def test_digest_ignores_order_header_normals_and_attributes(self) -> None:
        base = read_stl(self.write("base.stl", stl_bytes(TRIANGLES)))
        shuffled = [tuple(tri[1:] + tri[:1]) for tri in reversed(TRIANGLES)]
        other = read_stl(self.write("other.stl", stl_bytes(shuffled, header=b"other", attr=7, normal=(1.0, 0.0, 0.0))))
        self.assertNotEqual(base["sha256"], other["sha256"])
        self.assertEqual(base["geometry_sha256"], other["geometry_sha256"])

    def test_digest_resolution_is_one_micrometre(self) -> None:
        base = canonical_geometry_sha256(TRIANGLES)
        nudged = [((0.0, 0.0, 0.0), (10.0002, 0.0, 0.0), (0.0, 20.0, 0.0)), TRIANGLES[1]]
        moved = [((0.0, 0.0, 0.0), (10.002, 0.0, 0.0), (0.0, 20.0, 0.0)), TRIANGLES[1]]
        self.assertEqual(base, canonical_geometry_sha256(nudged))
        self.assertNotEqual(base, canonical_geometry_sha256(moved))

    def test_quantize_rounds_ties_to_even(self) -> None:
        self.assertEqual(62, quantize_mm(0.0625))  # 62.5 -> 62
        self.assertEqual(188, quantize_mm(0.1875))  # 187.5 -> 188
        self.assertEqual(-62, quantize_mm(-0.0625))
        self.assertEqual(1234, quantize_mm(1.2344))

    def test_binary_header_starting_with_solid_is_accepted(self) -> None:
        report = read_stl(self.write("solid.stl", stl_bytes(TRIANGLES, header=b"solid exported by blender")))
        self.assertEqual(2, report["triangles"])

    def test_rejects_corrupt_inputs(self) -> None:
        good = stl_bytes(TRIANGLES)
        cases = {
            "short-header": good[:50],
            "truncated": good[:-1],
            "trailing": good + b"\0\0",
            "empty": stl_bytes([]),
            "ascii": b"solid t\nfacet normal 0 0 1\nouter loop\nvertex 0 0 0\nvertex 1 0 0\n"
            b"vertex 0 1 0\nendloop\nendfacet\nendsolid t\n",
            "nan": stl_bytes([((0.0, 0.0, 0.0), (float("nan"), 0.0, 0.0), (0.0, 1.0, 0.0))]),
            "inf": stl_bytes([((0.0, 0.0, float("inf")), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0))]),
        }
        for name, data in cases.items():
            with self.subTest(name), self.assertRaises(StlError):
                read_stl(self.write(f"{name}.stl", data))
        with self.assertRaisesRegex(StlError, "ASCII"):
            read_stl(self.write("ascii2.stl", cases["ascii"]))
        self.assertTrue(issubclass(StlError, ValueError))


ORCA_GCODE = """\
; HEADER_BLOCK_START
; generated by OrcaSlicer 2.3.2-rc
; HEADER_BLOCK_END
G90
M83
G28
G1 X5 Y1 E3 ; priming before any feature
;TYPE:Custom
G1 Z0.3 F600
G1 X10 Y5 E5 ; machine purge line
G1 X60 Y5 E10
G92 E0
;LAYER_CHANGE
;Z:0.2
G1 Z.2 F600
EXCLUDE_OBJECT_START NAME=cube
;TYPE:Outer wall
G1 X0 Y0 F9000
G1 X10 Y0 E.5
G1 X10 Y10 E0.5
G1 E-.8
G1 E.8
G1 X10 Y10 E.1
;TYPE:Support
G1 X20 Y10 E1
;TYPE:Inner wall
G1 X20 Y20 E1
;WIPE_START
G1 X15 Y20 E-.2
;WIPE_END
;LAYER_CHANGE
;Z:0.4
G1 Z.4
G1 X0 Y20 E.3
G91
G1 X5 Y0 E.2
G1 X0 Y-5 Z0 E.2
G90
EXCLUDE_OBJECT_END NAME=cube
G1 X30 Y30 E1
;TYPE:Custom
G1 X40 Y40 E2
; CONFIG_BLOCK_START
; layer_height = 0.2
; printer_settings_id = Elegoo Neptune 4 (0.4 nozzle)
; filament_settings_id = "Generic PLA @Elegoo"
; notes = café
; empty_value =
; CONFIG_BLOCK_END
"""

ORCA_PROFILE_JSON = (
    r'{"empty_value":"","filament_settings_id":"\"Generic PLA @Elegoo\"","layer_height":"0.2",'
    r'"notes":"café","printer_settings_id":"Elegoo Neptune 4 (0.4 nozzle)"}'
)


class ReadGcodeTests(Fixture):
    def test_counts_only_positive_xy_model_extrusion(self) -> None:
        path = self.write("plate.gcode", ORCA_GCODE)
        report, segments = read_gcode(path)
        self.assertEqual(hashlib.sha256(ORCA_GCODE.encode("utf-8")).hexdigest(), report["sha256"])
        self.assertEqual(2, report["extruding_layers"])
        self.assertEqual(6, report["positive_xy_moves"])
        self.assertEqual(2.7, report["positive_filament_mm"])
        self.assertEqual({"Inner wall": 4, "Outer wall": 2}, report["feature_moves"])
        # priming x3, support, outside the object, end custom
        self.assertEqual(6, report["excluded_positive_xy_moves"])
        # Default 10 mm layer is above this tiny print.
        self.assertIsNone(report["layer_z_mm"])
        self.assertEqual(0, report["layer_moves"])
        self.assertEqual([], segments)
        self.assertIn("no extruding layer at or above 10.0 mm", report["warnings"])

    def test_layer_segments_carry_feature_and_object_across_layers(self) -> None:
        path = self.write("plate.gcode", ORCA_GCODE)
        report, segments = read_gcode(path, layer_mm=0.4)
        self.assertEqual(0.4, report["layer_z_mm"])
        self.assertEqual(3, report["layer_moves"])
        self.assertEqual(
            [
                [15.0, 20.0, 0.0, 20.0, "Inner wall"],
                [0.0, 20.0, 5.0, 20.0, "Inner wall"],
                [5.0, 20.0, 5.0, 15.0, "Inner wall"],
            ],
            segments,
        )
        report, segments = read_gcode(path, layer_mm=0.2)
        self.assertEqual(
            [[0.0, 0.0, 10.0, 0.0, "Outer wall"], [10.0, 0.0, 10.0, 10.0, "Outer wall"],
             [20.0, 10.0, 20.0, 20.0, "Inner wall"]],
            segments,
        )
        self.assertEqual(0.4, read_gcode(path, layer_mm=0.3)[0]["layer_z_mm"])

    def test_effective_profile_digest(self) -> None:
        expected = hashlib.sha256(ORCA_PROFILE_JSON.encode("utf-8")).hexdigest()
        report, _ = read_gcode(self.write("plate.gcode", ORCA_GCODE))
        self.assertEqual(expected, report["effective_sha256"])
        self.assertEqual(5, report["settings_count"])

        crlf, _ = read_gcode(self.write("crlf.gcode", ORCA_GCODE.replace("\n", "\r\n")))
        self.assertEqual(expected, crlf["effective_sha256"])

        lines = ORCA_GCODE.splitlines()
        start = lines.index("; CONFIG_BLOCK_START")
        end = lines.index("; CONFIG_BLOCK_END")
        reordered = lines[: start + 1] + list(reversed(lines[start + 1 : end])) + lines[end:]
        report, _ = read_gcode(self.write("reordered.gcode", "\n".join(reordered) + "\n"))
        self.assertEqual(expected, report["effective_sha256"])

        changed, _ = read_gcode(self.write("changed.gcode", ORCA_GCODE.replace("layer_height = 0.2", "layer_height = 0.28")))
        self.assertNotEqual(expected, changed["effective_sha256"])

    def test_missing_and_malformed_profiles_warn(self) -> None:
        body = ORCA_GCODE.split("; CONFIG_BLOCK_START")[0]
        report, _ = read_gcode(self.write("none.gcode", body))
        self.assertIsNone(report["effective_sha256"])
        self.assertEqual(0, report["settings_count"])
        self.assertTrue(any("no CONFIG_BLOCK" in w for w in report["warnings"]))

        broken = body + "; CONFIG_BLOCK_START\n; a = 1\n; a = 2\n;no equals here\n"
        report, _ = read_gcode(self.write("broken.gcode", broken))
        self.assertEqual(hashlib.sha256(b'{"a":"2"}').hexdigest(), report["effective_sha256"])
        joined = "\n".join(report["warnings"])
        self.assertIn("duplicate CONFIG_BLOCK key", joined)
        self.assertIn("malformed CONFIG_BLOCK line", joined)
        self.assertIn("unterminated CONFIG_BLOCK", joined)

    def test_absolute_extrusion_and_g92_reset(self) -> None:
        gcode = "\n".join([
            "G90", "M82", "G92 E0", "; FEATURE: Outer wall", "G1 Z0.2", "G1 X0 Y0",
            "G1 X10 Y0 E1.0",  # +1.0 counted
            "G1 X10 Y10 E1.0",  # no extrusion
            "G1 X0 Y10 E.5",  # retraction
            "G1 X0 Y0 E1.5",  # +1.0 counted
            "G92 E0",
            "N12 G1 X5 Y0 E.25*71",  # +0.25 counted, line number and checksum stripped
        ]) + "\n"
        report, segments = read_gcode(self.write("abs.gcode", gcode), layer_mm=0.2)
        self.assertEqual(3, report["positive_xy_moves"])
        self.assertEqual(1, report["extruding_layers"])
        self.assertEqual(2.25, report["positive_filament_mm"])
        self.assertEqual([0.0, 0.0, 5.0, 0.0, "Outer wall"], segments[-1])

    def test_relative_xyz_mode_makes_extrusion_relative(self) -> None:
        gcode = "G91\nM82\n;TYPE:Inner wall\nG1 Z0.2\nG1 X1 E.1\nG1 X1 E.1\n"
        report, segments = read_gcode(self.write("rel.gcode", gcode), layer_mm=0.2)
        self.assertEqual(2, report["positive_xy_moves"])
        self.assertEqual([[0.0, 0.0, 1.0, 0.0, "Inner wall"], [1.0, 0.0, 2.0, 0.0, "Inner wall"]], segments)

    def test_comment_object_labels_gate_model_extrusion(self) -> None:
        gcode = "\n".join([
            "G90", "M83", ";TYPE:Outer wall", "G1 Z0.2",
            "; start printing object, unique label id: 15",
            "G1 X1 Y0 E.1",  # counted
            "; stop printing object, unique label id: 15",
            "G1 X2 Y0 E.1",  # outside object
            ";LAYER_CHANGE", "G1 Z0.4",
            "; start printing object, unique label id: 15",
            "G1 X3 Y0 E.1",  # counted, feature carried over
        ]) + "\n"
        report, _ = read_gcode(self.write("labels.gcode", gcode))
        self.assertEqual(2, report["positive_xy_moves"])
        self.assertEqual(2, report["extruding_layers"])
        self.assertEqual(1, report["excluded_positive_xy_moves"])

    def test_empty_gcode_reports_no_extrusion(self) -> None:
        report, segments = read_gcode(self.write("empty.gcode", ""))
        self.assertEqual(0, report["extruding_layers"])
        self.assertEqual(0, report["positive_xy_moves"])
        self.assertEqual([], segments)
        self.assertIn("no positive XY model extrusion found", report["warnings"])

    def test_model_layer_ignores_priming_unknown_features_and_nozzle_lift(self):
        gcode = "\n".join(["G90","M83",";Z:0.2",";TYPE:Outer wall","G1 X1 E1",
                           "; printing object Figure",";TYPE:Maintenance line","G1 X2 E1",
                           ";TYPE:Outer wall","G1 X3 Z0.2 E1","G1 X4 Z0.25 E1"])
        report, segments = read_gcode(self.write("lift.gcode",gcode),.2)
        self.assertEqual((report["extruding_layers"],report["positive_xy_moves"],len(segments)),(1,2,2))


if __name__ == "__main__":
    unittest.main()
