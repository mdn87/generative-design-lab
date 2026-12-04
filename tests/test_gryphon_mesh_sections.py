"""Section diagnostics keep unmodified gaps separate from inferred closure."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
try:
    import numpy as np
    from gryphon_mesh_sections import SourceMesh, layer_planes
except ImportError:
    np = None


@unittest.skipIf(np is None, "NumPy/SciPy are optional Blender-lane dependencies")
class MeshSectionTests(unittest.TestCase):
    def cube(self):
        vertices = np.array(
            [(0, 0, 0), (2, 0, 0), (2, 2, 0), (0, 2, 0), (0, 0, 2), (2, 0, 2), (2, 2, 2), (0, 2, 2)],
            dtype=float,
        )
        faces = [
            (0, 2, 1),
            (0, 3, 2),
            (4, 5, 6),
            (4, 6, 7),
            (0, 1, 5),
            (0, 5, 4),
            (1, 2, 6),
            (1, 6, 5),
            (2, 3, 7),
            (2, 7, 6),
            (3, 0, 4),
            (3, 4, 7),
        ]
        return vertices[np.array(faces)]

    def test_closed_cube_and_missing_wall(self):
        cube = self.cube()
        closed = SourceMesh(cube).section(1)
        self.assertEqual(len(closed["closed_paths_xy"]), 1)
        self.assertEqual(closed["closed_paths_xy"][0][0], closed["closed_paths_xy"][0][-1])
        self.assertEqual(closed["gap_pairs"], [])

        opened = SourceMesh(np.delete(cube, [4, 5], axis=0)).section(1)
        self.assertEqual(opened["closed_paths_xy"], [])
        self.assertEqual(len(opened["open_chains_xy"]), 1)
        self.assertEqual(opened["gap_pairs"], [{"end_chain": 0, "start_chain": 0, "distance_mm": 2}])

    def test_near_coincident_wall_is_measured_without_welding(self):
        cube = self.cube()
        cube[4:6, :, 1] -= 0.002
        section = SourceMesh(cube).section(1)
        self.assertEqual(len(section["open_chains_xy"]), 2)
        self.assertEqual(len(section["closed_paths_xy"]), 0)
        self.assertEqual({g["end_chain"] for g in section["gap_pairs"]}, {0, 1})
        self.assertEqual({g["start_chain"] for g in section["gap_pairs"]}, {0, 1})
        for gap in section["gap_pairs"]:
            self.assertAlmostEqual(gap["distance_mm"], 0.002)

    def test_local_winding_and_stored_normals_are_separate(self):
        cube = self.cube()
        normals = np.cross(cube[:, 1] - cube[:, 0], cube[:, 2] - cube[:, 0])
        cube[0] = cube[0, ::-1]
        counts, defects = SourceMesh(cube).topology(normals)
        self.assertEqual(counts["boundary_edges"], 0)
        self.assertEqual(counts["more_than_two_faces_edges"], 0)
        self.assertEqual(counts["two_faces_same_direction_edges"], 3)
        self.assertEqual(len(defects["opposed_stored_normal_faces_xyz"]), 1)

    def test_native_cache_keeps_unextruded_top_slice(self):
        with tempfile.TemporaryDirectory() as d:
            cache, gcode = Path(d) / "obj_3.json", Path(d) / "plate.gcode"
            cache.write_text(
                json.dumps({"layers": [{"print_z": 0.2, "slice_z": 0.1}, {"print_z": 0.4, "slice_z": 0.3}]})
            )
            gcode.write_text(";Z:0.2\n;HEIGHT:0.2\n")
            self.assertEqual(layer_planes(cache), [(0.2, 0.1), (0.4, 0.3)])
            self.assertEqual(layer_planes(gcode), [(0.2, 0.1)])
