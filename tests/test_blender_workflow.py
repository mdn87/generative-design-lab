"""Public CLI and evidence invariants that run without a desktop toolchain."""
import hashlib
import json
from pathlib import Path
import subprocess
import struct
import sys
import tempfile
import unittest


CLI = Path(__file__).resolve().parents[1] / "scripts" / "blender_workflow.py"


class WorkflowTests(unittest.TestCase):
    def invoke(self, *args):
        return subprocess.run([sys.executable, str(CLI), *map(str, args)], capture_output=True, text=True)

    def test_pid_binding_accepts_dirty_scene_only_at_the_original_path(self):
        sys.path.insert(0, str(CLI.parent))
        try:
            from blender_native import scene_matches
            target = Path.cwd()/"target"/"checkpoint.blend"
            decoy = Path.cwd()/"decoy"/"checkpoint.blend"
            for suffix in (""," (unsaved changes)"):
                receipt = f'scene "Figure workspace"\nfile {target}{suffix}\nactive Figure'
                self.assertTrue(scene_matches(receipt,target))
                self.assertFalse(scene_matches(receipt,decoy))
            self.assertFalse(scene_matches("no active file",target))
        finally:
            sys.path.pop(0)

    def test_sample_is_stable_and_protects_existing_mesh(self):
        with tempfile.TemporaryDirectory() as tmp:
            mesh = Path(tmp)/"fixture.stl"
            self.assertEqual(self.invoke("sample","--out",mesh).returncode,0)
            data = mesh.read_bytes()
            # Different platforms' libm can round coordinates extremely near zero differently.
            self.assertEqual(int.from_bytes(data[80:84],"little"),4032)
            self.assertEqual(len(data),84+50*4032)
            self.assertNotEqual(self.invoke("sample","--out",mesh).returncode,0)
            self.assertEqual(mesh.read_bytes(),data)

    def test_failed_run_is_recorded_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            job = root / "attempt"
            result = self.invoke("run", root / "absent.glb", "--out", job)
            self.assertNotEqual(result.returncode, 0)
            receipt = job / "manifest.json"
            data = receipt.read_bytes()
            manifest = json.loads(data)
            self.assertEqual(manifest["status"], "failed")
            self.assertIn("absent.glb", manifest["error"])
            self.assertNotEqual(self.invoke("run", root / "absent.glb", "--out", job).returncode, 0)
            self.assertEqual(receipt.read_bytes(), data)
            self.assertNotEqual(self.invoke("verify", job).returncode, 0)

    def test_pair_retains_both_failed_arms(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root/"pair"
            self.assertNotEqual(self.invoke("pair",root/"missing.stl","--out",out).returncode,0)
            order = json.loads((out/"orders.json").read_bytes())[0]
            self.assertEqual(set(order),{"bridge","recipe"})
            for arm in order.values():
                self.assertEqual(arm["status"],"failed")
                self.assertEqual(json.loads((out/arm["directory"]/"manifest.json").read_bytes())["status"],"failed")
            self.assertFalse((out/"comparison/index.html").exists())

    def test_glb_with_external_resources_requires_packing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            chunk = json.dumps({"asset":{"version":"2.0"},"buffers":[{"uri":"geometry.bin"}]}).encode()
            chunk += b" "*(-len(chunk)%4)
            src = root/"figure.glb"
            src.write_bytes(struct.pack("<4sIIII",b"glTF",2,20+len(chunk),len(chunk),0x4e4f534a)+chunk)
            result=self.invoke("run",src,"--out",root/"attempt")
            self.assertNotEqual(result.returncode,0)
            self.assertIn("Pack external GLB resources",result.stderr)

    def test_verify_rejects_incomplete_and_changed_packets(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = {"schema_version": 1, "kind": "run", "status": "passed", "artifacts": {}, "checks": {}}
            def verify():
                (root / "manifest.json").write_text(json.dumps(data), encoding="utf-8")
                return self.invoke("verify", root)
            self.assertNotEqual(verify().returncode, 0)
            (root / "file").write_bytes(b"changed")
            data["artifacts"] = {"file": hashlib.sha256(b"sealed").hexdigest()}
            self.assertNotEqual(verify().returncode, 0)
            data["artifacts"] = {"../file": "0"*64}
            self.assertNotEqual(verify().returncode, 0)

    def test_rejects_nan_target_and_keeps_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "part.stl"
            src.write_bytes(b"source")
            result = self.invoke("run", src, "--out", Path(tmp)/"attempt", "--size-mm", "nan")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("size", result.stderr.lower())
            self.assertEqual(src.read_bytes(), b"source")

if __name__ == "__main__":
    unittest.main()
