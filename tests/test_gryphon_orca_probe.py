"""Isolate the Orca sharp-tail rule and its coordinate convention on simple sections."""

import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

try:
    from gryphon_orca_probe import (
        extrudable,
        floating_candidates,
        original_triangles,
        study_layers,
    )
    from shapely.geometry import Polygon, box
except ModuleNotFoundError as exc:
    if exc.name not in {"numpy", "shapely"}:
        raise
    Polygon = None


@unittest.skipIf(Polygon is None, "Requires the mesh diagnostic dependencies")
class OrcaSliceTests(unittest.TestCase):
    def test_narrow_gap_supported_and_small_island_filtered(self):
        lower = box(0, 0, 2, 2)
        self.assertEqual(floating_candidates(box(2.02, 0, 3, 1), lower, 0.4), [])
        self.assertEqual(floating_candidates(box(3, 0, 3.07, 1), lower, 0.4), [])
        self.assertEqual(len(floating_candidates(box(2.1, 0, 3, 1), lower, 0.4)), 1)
        self.assertTrue(extrudable(box(0, 0, 0.3, 3), 0.4).is_empty)

    def test_registered_disconnected_island_over_void(self):
        def record(bounds, holes=()):
            def ring(b):
                return [int(v * 1e6) for xy in box(*b).exterior.coords[:-1] for v in xy]

            return {"contour": ring(bounds), "holes": [ring(h) for h in holes]}

        # A connected lower frame has a hole under the new upper island.
        lower = record((0, 0, 6, 6), [(1, 1, 5, 5)])
        upper = record((2, 2, 3, 3))
        layers = [
            {"layer_id": i, "print_z": (i + 1) * 0.2, "slice_z": (i + 0.5) * 0.2, "sliced_polygons": polygons}
            for i, polygons in enumerate([[lower], [lower, upper]])
        ]
        # A rotated STL maps to this cache with an independent 3MF translation.
        pose = {
            "cache_to_plate_xy_mm": [10, 20],
            "source_to_plate_translation_mm": [10, 20, 4],
            "source_to_plate_rotation_rows": [[0, 1, 0], [-1, 0, 0], [0, 0, 1]],
        }
        result, invalid = study_layers(layers, 0.4, pose)
        self.assertEqual(invalid, 0)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["representative_plate_xy_mm"], [12.5, 22.5])
        self.assertEqual(result[0]["representative_source_xyz_mm"], [2.5, -2.5, -3.7])
        self.assertAlmostEqual(result[0]["distance_to_previous_extrudable_mm"], 1.0)

    def test_unaltered_source_corner_order_and_malformed_stl(self):
        vertices = (1, 1, 0, 4, 1, 0, 2, 3, 0)
        data = b" " * 80 + struct.pack("<I12fH", 1, 0, 0, 1, *vertices, 0)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "mesh.stl"
            path.write_bytes(data)
            self.assertEqual(original_triangles(path)[0].flatten().tolist(), list(vertices))
            path.write_bytes(data[:-1])
            with self.assertRaises(ValueError):
                original_triangles(path)
