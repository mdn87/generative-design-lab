"""Tests for the deterministic mesh QA check.

Skips gracefully when trimesh is not installed (it is an optional evaluation-lane dependency,
not part of the core lab env), so `make test` stays green everywhere while the tool is real.
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

try:
    import trimesh  # noqa: F401

    HAS_TRIMESH = True
except ImportError:
    HAS_TRIMESH = False

if HAS_TRIMESH:
    from mesh_qa import analyze_mesh


@unittest.skipUnless(HAS_TRIMESH, "trimesh not installed")
class MeshQaTests(unittest.TestCase):
    def _export(self, mesh, suffix: str) -> str:
        tmp = tempfile.NamedTemporaryFile(suffix=suffix, delete=False)
        tmp.close()
        mesh.export(tmp.name)
        return tmp.name

    def test_box_is_clean_and_watertight(self) -> None:
        box = trimesh.creation.box(extents=[1.0, 2.0, 3.0])
        report = analyze_mesh(self._export(box, ".glb"))
        self.assertEqual(8, report["vertex_count"])
        self.assertEqual(12, report["face_count"])
        self.assertEqual(1, report["connected_components"])
        self.assertTrue(report["is_watertight"])
        self.assertTrue(report["slicer_ready_geometry"])
        self.assertEqual([1.0, 2.0, 3.0], report["bbox_extents"])
        self.assertEqual(3.0, report["bbox_longest_axis"])
        self.assertRegex(report["sha256"], r"^[a-f0-9]{64}$")
        self.assertNotIn("not-watertight: needs repair before slicing", report["flags"])

    def test_scale_target_factor(self) -> None:
        box = trimesh.creation.box(extents=[1.0, 2.0, 3.0])
        report = analyze_mesh(self._export(box, ".glb"), scale_target_mm=6.0)
        self.assertEqual(6.0, report["scale_target_mm"])
        self.assertAlmostEqual(2.0, report["scale_factor_to_target"])  # 6 / 3

    def test_multi_body_is_flagged(self) -> None:
        a = trimesh.creation.box(extents=[1, 1, 1])
        b = trimesh.creation.box(extents=[1, 1, 1])
        b.apply_translation([5, 0, 0])
        scene = trimesh.Scene([a, b])
        report = analyze_mesh(self._export(scene, ".glb"))
        self.assertEqual(2, report["connected_components"])
        self.assertTrue(any("multi-body" in flag for flag in report["flags"]))

    def test_open_mesh_not_watertight(self) -> None:
        # A single triangle is an open surface: not watertight, not slicer-ready.
        mesh = trimesh.Trimesh(vertices=[[0, 0, 0], [1, 0, 0], [0, 1, 0]], faces=[[0, 1, 2]])
        report = analyze_mesh(self._export(mesh, ".ply"))
        self.assertFalse(report["is_watertight"])
        self.assertFalse(report["slicer_ready_geometry"])
        self.assertIsNone(report["volume"])
        self.assertTrue(any("not-watertight" in flag for flag in report["flags"]))


if __name__ == "__main__":
    unittest.main()


def test_uv_seam_duplicated_vertices_do_not_split_bodies(tmp_path):
    """A textured export unwelds vertices along UV seams; QA must still see one watertight body."""
    import trimesh
    from scripts.mesh_qa import analyze_mesh

    box = trimesh.creation.box()
    box.unmerge_vertices()  # every face gets its own vertices, like a UV-split GLB
    assert len(box.vertices) == 36
    path = tmp_path / "unwelded.glb"
    box.export(path)
    result = analyze_mesh(path)
    assert result["connected_components"] == 1
    assert result["is_watertight"] is True
