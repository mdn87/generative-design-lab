import importlib.util
import re
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))


@unittest.skipUnless(
    all(importlib.util.find_spec(p) for p in ("numpy", "scipy", "shapely", "PIL")),
    "The repair workflow requires the optional geometry environment",
)
class RepairTrialTests(unittest.TestCase):
    def test_packet_cannot_claim_a_selected_repair_without_replay(self):
        from blender_job import Job, save, verified_job

        with tempfile.TemporaryDirectory() as tmp:
            job = Job(Path(tmp) / "study", "gryphon-repair-comparison", 30)
            attempt = {"iteration": 1, "checks": {"fresh_replay": True}}
            save(job.root / "attempt-01-result.json", attempt)
            save(job.root / "result.json", {"passed": True, "selected": "attempt-01", "attempts": [attempt]})
            job.finish()
            with self.assertRaisesRegex(ValueError, "Missing selected repair and replay"):
                verified_job(job.root, "gryphon-repair-comparison")

    def test_3mf_bookkeeping_is_allowed_and_print_settings_stay_frozen(self):
        from gryphon_repair_trial import verify_slice_settings

        original = {"enable_support": "0", "layer_height": "0.2", "different_settings_to_system": ";;"}
        fixed = dict(
            original, upward_compatible_machine="", different_settings_to_system="enable_prime_tower;;"
        )
        on = dict(fixed, enable_support="1")
        verify_slice_settings(original, fixed, fixed, on, on)
        for bad in (dict(on, layer_height="0.3"), dict(on, unexpected="1"), fixed):
            with self.assertRaisesRegex(ValueError, "profile change"):
                verify_slice_settings(original, fixed, fixed, bad, bad)

    def test_pose_change_preserves_orcas_original_xml_prefixes_and_part(self):
        from gryphon_repair_trial import fixed_project

        identity = "1 0 0 0 1 0 0 0 1 0 0 0"
        core = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
        prod = "http://schemas.microsoft.com/3dmanufacturing/production/2015/06"
        model = (
            f'<model xmlns="{core}" xmlns:p="{prod}" unit="millimeter">'
            f'<resources><object id="2"><components><component objectid="1" p:path="/3D/Objects/part.model" '
            f'transform="{identity}"/></components></object></resources>'
            f'<build><item objectid="2" transform="{identity}"/></build></model>'
        ).encode()
        mesh = (
            f'<model xmlns="{core}"><resources><object id="1"><mesh><vertices>'
            '<vertex x="1" y="0" z="0"/><vertex x="0" y="1" z="0"/><vertex x="0" y="0" z="1"/>'
            '</vertices><triangles><triangle v1="0" v2="1" v3="2"/></triangles>'
            "</mesh></object></resources></model>"
        ).encode()
        metadata = (
            "<config>"
            + "".join(f'<metadata key="source_offset_{axis}" value="0"/>' for axis in "xyz")
            + "</config>"
        )
        with tempfile.TemporaryDirectory() as temp:
            src = Path(temp) / "input.3mf"
            out = Path(temp) / "placed.3mf"
            with zipfile.ZipFile(src, "x") as z:
                z.writestr("3D/3dmodel.model", model)
                z.writestr("3D/Objects/part.model", mesh)
                z.writestr("Metadata/model_settings.config", metadata)
            pose = fixed_project(
                src,
                out,
                {
                    "source_to_plate_rotation_rows": [[0, 1, 0], [-1, 0, 0], [0, 0, 1]],
                    "source_to_plate_translation_mm": [15, 20, 0],
                },
                zmin=0,
            )
            self.assertEqual(pose["source_to_plate_translation_mm"], [15, 20, 0])
            with zipfile.ZipFile(out) as z:
                changed = z.read("3D/3dmodel.model")
                self.assertEqual(z.read("3D/Objects/part.model"), mesh)
            self.assertNotEqual(changed, model)
            mask = rb'(<item\b[^>]*?\btransform=")[^"]*(")'
            self.assertEqual(
                re.sub(mask, rb"\g<1>PLACEMENT\2", changed), re.sub(mask, rb"\g<1>PLACEMENT\2", model)
            )

    def test_silhouette_measurement_compares_alpha_masks_from_each_frozen_view(self):
        from gryphon_repair_trial import ANGLES, silhouettes
        from PIL import Image

        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp) / "candidate", Path(tmp) / "original"
            a.mkdir()
            b.mkdir()
            for angle in ANGLES:
                for folder, pixels in ((a, 2), (b, 3)):
                    img = Image.new("RGBA", (4, 4))
                    for n in range(pixels):
                        img.putpixel((n, 0), (10, 10, 10, 255))
                    img.save(folder / (angle + ".png"))
            self.assertTrue(all(abs(x - 2 / 3) < 1e-8 for x in silhouettes(a, b).values()))
