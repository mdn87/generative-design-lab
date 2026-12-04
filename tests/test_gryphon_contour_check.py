"""Checks for distinguishing a real missing contour from a seam or unsupported island."""

import importlib.util
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from gryphon_contour_check import check_floating, compare_layer, completed_rings


def section(z, paths):
    return {
        "print_z_mm": z,
        "plane_z_mm": z - 0.1,
        "closed_paths_xy": paths,
        "open_chains_xy": [],
        "branch_nodes_xy": [],
        "gap_pairs": [],
    }


def square(x):
    return [[x, 0], [x + 2, 0], [x + 2, 2], [x, 2], [x, 0]]


@unittest.skipUnless(
    importlib.util.find_spec("shapely") and importlib.util.find_spec("numpy"),
    "The Blender geometry lane requires NumPy and Shapely",
)
class ContourTests(unittest.TestCase):
    def test_open_seam_reconstructs_ring_but_missing_native_material_remains_measurable(self):
        import numpy as np

        s = section(0.2, [])
        s.update(
            open_chains_xy=[[[0.01, 0], [2, 0], [2, 2], [0, 2], [0, 0]]],
            gap_pairs=[{"end_chain": 0, "start_chain": 0, "distance_mm": 0.01}],
        )
        layer = {
            "layer_id": 0,
            "print_z": 0.2,
            "slice_z": 0.1,
            "height": 0.2,
            "sliced_polygons": [{"contour": [0, 0, 2000000, 0, 2000000, 2000000, 0, 2000000], "holes": []}],
        }
        equal = compare_layer(s, layer, np.eye(2), np.zeros(2), 0.4)
        self.assertAlmostEqual(equal["difference_mm2"], 0)
        self.assertAlmostEqual(equal["joins"][0]["gap_mm"], 0.01)
        layer["sliced_polygons"] = []
        missing = compare_layer(s, layer, np.eye(2), np.zeros(2), 0.4)
        self.assertAlmostEqual(missing["difference_mm2"], 4)
        self.assertGreater(missing["bead_core_mm2"], 0)

    def test_floating_island_can_be_closed_with_no_material_below(self):
        import numpy as np

        frozen = [section(0.2, [square(0)]), section(0.4, [square(0), square(5)])]
        island = {
            "layer_id": 1,
            "print_z_mm": 0.4,
            "slice_z_mm": 0.3,
            "exterior_cache_xy_mm": square(5),
            "holes_cache_xy_mm": [],
            "representative_plate_xy_mm": [6, 1],
            "distance_to_previous_extrudable_mm": 3,
        }
        (result,) = check_floating([island], frozen, np.eye(2), np.zeros(2))
        self.assertEqual(result["covered_by_source_fraction"], 1)
        self.assertEqual(result["distance_to_previous_source_mm"], 3)

    def test_rejects_branches_incomplete_pairing_and_mismatched_heights(self):
        import numpy as np

        s = section(0.2, [])
        s["branch_nodes_xy"] = [[0, 0]]
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            completed_rings(s)
        s.update(branch_nodes_xy=[], open_chains_xy=[[[0, 1], [1, 1]]])
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            completed_rings(s)
        with self.assertRaisesRegex(ValueError, "different native plane"):
            compare_layer(s, {"slice_z": 0.3, "print_z": 0.4}, np.eye(2), np.zeros(2), 0.4)
