"""The Lantern CLI verifies a moved offline kit and rejects damaged packet inventories."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
from blender_job import digest
from tableforge_beacon_lantern import (
    PACKET_CHECKS,
    Assets,
    check_embedded,
    make_page,
    page_assets,
)


class PortableBeaconTests(unittest.TestCase):
    def test_standalone_page_contains_every_original_payload_after_moving(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "kit"
            (root / "views").mkdir(parents=True)
            paths = page_assets(root)
            for name, path in paths.items():
                path.write_bytes(f"fixture for {name}".encode())
            evidence = make_page(root)
            page = root / "index.html"
            (Path(tmp) / "moved.html").write_bytes(page.read_bytes())
            contents = (Path(tmp) / "moved.html").read_text(encoding="utf-8")
            visitor = Assets()
            visitor.feed(contents)
            self.assertEqual(
                visitor.embedded, {name: digest(p) for name, p in paths.items()}
            )
            self.assertEqual(len(visitor.embedded), 12)
            self.assertEqual(evidence["embedded_sha256"], visitor.embedded)
            paths["lit.glb"].write_bytes(b"replaced GLB")
            with self.assertRaisesRegex(ValueError, "reproduce every original"):
                check_embedded(root, paths)
            with self.assertRaisesRegex(ValueError, "Expected an embedded asset"):
                Assets().feed(
                    '<img data-asset="lit.png" src="https://example.invalid/image.png">'
                )

    def test_workflow_verify_rejects_incomplete_and_tampered_lantern(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            page = root / "index.html"
            page.write_text("<p>partial attempt</p>", encoding="utf-8")
            report = {
                "schema_version": 1,
                "kind": "tableforge-beacon-lantern",
                "status": "passed",
                "checks": dict.fromkeys(PACKET_CHECKS, True),
                "artifacts": {"index.html": digest(page)},
            }
            (root / "manifest.json").write_text(json.dumps(report), encoding="utf-8")

            def verify():
                return subprocess.run(
                    [
                        sys.executable,
                        str(SCRIPTS / "blender_workflow.py"),
                        "verify",
                        str(root),
                    ],
                    encoding="utf-8",
                    capture_output=True,
                    check=False,
                )

            missing = verify()
            self.assertNotEqual(missing.returncode, 0)
            self.assertIn("Incomplete Beacon Lantern packet", missing.stderr)
            page.write_text("<p>changed</p>", encoding="utf-8")
            changed = verify()
            self.assertNotEqual(changed.returncode, 0)
            self.assertIn("Evidence changed", changed.stderr)
