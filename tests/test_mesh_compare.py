"""Tests for ground-truth mesh comparison.

Skips when trimesh/scipy aren't installed (optional eval-lane deps). Uses synthetic meshes so
the test is deterministic and doesn't depend on any committed STL.
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

try:
    import trimesh
    import scipy  # noqa: F401

    HAS_DEPS = True
except ImportError:
    HAS_DEPS = False

if HAS_DEPS:
    from mesh_compare import compare


@unittest.skipUnless(HAS_DEPS, "trimesh/scipy not installed")
class MeshCompareTests(unittest.TestCase):
    def _save(self, mesh, name: str) -> Path:
        tmp = tempfile.NamedTemporaryFile(suffix=name, delete=False)
        tmp.close()
        mesh.export(tmp.name)
        return Path(tmp.name)

    def test_self_compare_is_tight_and_discriminates(self) -> None:
        box = self._save(trimesh.creation.box(extents=[1, 1, 1]), ".stl")
        sphere = self._save(trimesh.creation.icosphere(subdivisions=3, radius=0.6), ".stl")

        same = compare(box, [box], samples=6000)
        diff = compare(sphere, [box], samples=6000)

        # A shape vs itself is far closer to ground truth than a different shape.
        self.assertLess(same["chamfer"], diff["chamfer"])
        self.assertGreater(same["fscore"], diff["fscore"])
        # Alignment should converge well for the identical pair.
        self.assertLess(same["alignment_cost"], 0.05)
        self.assertRegex(same["generated_sha256"], r"^[a-f0-9]{64}$")

    def test_combined_truth_accepts_multiple_parts(self) -> None:
        box = self._save(trimesh.creation.box(extents=[1, 1, 1]), ".stl")
        base = self._save(trimesh.creation.box(extents=[2, 2, 0.1]), ".stl")
        report = compare(box, [box, base], samples=4000)
        self.assertEqual(2, len(report["truth"]))
        self.assertIn("chamfer", report)


if __name__ == "__main__":
    unittest.main()
