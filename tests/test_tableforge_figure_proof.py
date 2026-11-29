"""Regression cases for mirrored geometry, stale portraits and an incorrect download behind a correct-looking page."""

import importlib.util
import struct
import sys
import tempfile
import unittest
from pathlib import Path

FEATURE = (
    Path(__file__).resolve().parents[1]
    / "experiments/EXP-0025-tableforge-project-lineage/continuation-06"
)
HAS_PIL = importlib.util.find_spec("PIL") is not None
if HAS_PIL:
    from PIL import Image

    sys.path.insert(0, str(FEATURE))
    from check_figure import (
        ART,
        compare_mesh,
        is_report,
        normalized,
        pixels,
        portrait,
        reference_mask,
        sha,
        triangles,
    )
    from prepare_characters import solid
    from check_figure_ui import sheet


def block(lo, hi):
    x, y, z = lo
    xx, yy, zz = hi
    plane = [(x, y), (xx, y), (xx, yy), (x, yy)]
    return solid([(u, v, z) for u, v in plane], [(u, v, zz) for u, v in plane])


def source_mesh():
    return (
        block((-0.6, -0.4, 0), (0.6, 0.4, 0.3))
        + block((-0.4, -0.2, 0.3), (0.1, 0.2, 1.2))
        + block((-0.1, -0.2, 1.15), (0.5, 0.2, 1.7))
    )


def pack_binary(faces):
    return (
        b"test".ljust(80, b"\0")
        + struct.pack("<I", len(faces))
        + b"".join(
            struct.pack("<12fH", 0, 0, 0, *(v for point in face for v in point), 0)
            for face in faces
        )
    )


@unittest.skipUnless(HAS_PIL, "Pillow is needed for the artwork observer")
class FigureProofTests(unittest.TestCase):
    def test_scaled_geometry_and_fixed_views(self):
        shape = source_mesh()
        export = normalized(shape, 30 / 1.7)
        loaded = triangles(pack_binary(export))
        self.assertTrue(compare_mesh(shape, loaded, 30)["same_shape"])
        self.assertTrue(compare_mesh(shape, loaded, 30)["correct_size"])
        self.assertFalse(compare_mesh(shape, loaded, 36)["correct_size"])
        mirror = [[(-x, y, z) for x, y, z in t] for t in loaded]
        self.assertFalse(compare_mesh(shape, mirror, 30)["same_shape"])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "face.png"
            front = reference_mask(shape, "front")
            art = Image.new("RGBA", front.size, "#a48956")
            art.putalpha(front)
            art.save(path)
            self.assertTrue(portrait(path, shape, "front")["silhouette_matches"])
            self.assertFalse(portrait(path, shape, "back")["silhouette_matches"])

    def test_same_geometry_retriangulated_and_report_uses_receipt(self):
        shape = source_mesh()

        def divide(tri):
            a, b, c = tri
            mid = [(b[i] + c[i]) / 2 for i in range(3)]
            return [(a, b, mid), (a, mid, c)]

        split = [q for tri in normalized(shape, 30 / 1.7) for q in divide(tri)]
        self.assertTrue(compare_mesh(shape, split, 30)["same_shape"])
        meta = {
            "character_id": "courier",
            "revision": 9,
            "source_sha256": "a" * 64,
            "target_height_mm": 27.5,
        }
        self.assertTrue(is_report(meta, meta))
        self.assertFalse(is_report({**meta, "source_sha256": "b" * 64}, meta))

    @unittest.skipUnless(
        importlib.util.find_spec("playwright") is not None,
        "Playwright is needed for the browser observer",
    )
    def test_browser_checks_the_actual_pngs_and_stl(self):
        from playwright.sync_api import sync_playwright

        edge = Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")
        if not edge.exists():
            self.skipTest("Microsoft Edge is unavailable")
        with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
            root = Path(tmp)
            mesh = pack_binary(source_mesh())
            (root / "miniature.stl").write_bytes(mesh)
            (root / "other.stl").write_bytes(b"wrong mesh")
            files = {
                "expected": {"revision": 3, "height_mm": 36.0},
                "mesh": {"sha256": sha(mesh)},
                "portraits": {},
            }
            for i, name in enumerate(ART):
                path = root / (name + ".png")
                Image.new("RGB", (256, 256), (10 * i, 77, 92)).save(path)
                files["portraits"][name] = pixels(path.read_bytes())

            def page(wrong):
                pictures = "".join(
                    f'<img data-view="{name}" alt="{name}" src="{("back" if wrong and name == "front" else name)}.png">'
                    for name in ART
                )
                link = "other.stl" if wrong else "miniature.stl"
                (root / "index.html").write_text(
                    f'<meta name="viewport" content="width=device-width"><p>Revision 3 at 36 mm</p>{pictures}<a href="{link}">Download STL</a>',
                    encoding="utf8",
                )

            with pw.chromium.launch(executable_path=str(edge)) as browser:
                page(False)
                good = sheet(browser, root, files)
                self.assertTrue(
                    good["mesh_link_matches"]
                    and good["revision_visible"]
                    and good["height_visible"]
                )
                self.assertTrue(
                    all(v["actual_export_pixels"] for v in good["displayed"].values())
                )
                page(True)
                bad = sheet(browser, root, files)
                self.assertFalse(bad["mesh_link_matches"])
                self.assertFalse(bad["displayed"]["front"]["actual_export_pixels"])
