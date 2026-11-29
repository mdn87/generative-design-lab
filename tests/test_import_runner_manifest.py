"""Tests for the GPU-runner manifest import adapter.

These run without a GPU: they exercise the pure mapping from an immutable manifest to a
schema-valid run record, using the committed example manifest as a fixture.
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "docker" / "common"))

from import_runner_manifest import (  # noqa: E402
    build_run_record,
    validate_manifest,
    _derive_status,
)
from emit_manifest import build_manifest  # noqa: E402

EXAMPLE = ROOT / "integrations" / "gpu-runner" / "manifest.example.json"
RUN_SCHEMA = ROOT / "schemas" / "run.schema.json"


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


class ImportRunnerManifestTests(unittest.TestCase):
    def setUp(self) -> None:
        self.manifest = load(EXAMPLE)
        self.sha = "a" * 64
        self.record = build_run_record(
            self.manifest,
            run_id="RUN-0017-001",
            iteration=1,
            native_manifest_relpath="experiments/EXP-0017-x/runs/RUN-0017-001/native/manifest.json",
            manifest_sha256=self.sha,
        )

    def test_example_manifest_is_valid(self) -> None:
        validate_manifest(self.manifest)

    def test_built_record_matches_run_schema(self) -> None:
        import jsonschema

        jsonschema.validate(self.record, load(RUN_SCHEMA))

    def test_identity_and_source_record(self) -> None:
        self.assertEqual("run", self.record["record_type"])
        self.assertEqual("RUN-0017-001", self.record["id"])
        self.assertEqual("EXP-0017", self.record["experiment_id"])
        self.assertEqual(1, self.record["iteration"])
        # The manifest's own hash is preserved so imported evidence is traceable.
        self.assertEqual(self.sha, self.record["source_record"]["sha256"])
        self.assertIs(True, self.record["source_record"]["immutable"])
        self.assertEqual(
            self.manifest["container"]["digest"], self.record["source_record"]["commit"]
        )

    def test_generator_and_environment_mapping(self) -> None:
        self.assertEqual("SPAR3D", self.record["generator"]["model"])
        self.assertEqual("rental_gpu", self.record["generator"]["deployment"])
        self.assertIn("24GB", self.record["environment"]["hardware"])
        self.assertEqual("24GB", self.record["environment"]["instance_type"])
        self.assertIn("region=US-OR", self.record["environment"]["notes"])

    def test_assets_default_to_external_with_hashes(self) -> None:
        self.assertEqual(1, len(self.record["input_assets"]))
        self.assertEqual(2, len(self.record["output_assets"]))
        for asset in self.record["output_assets"]:
            self.assertEqual("external", asset["status"])
            self.assertRegex(asset["sha256"], r"^[a-fA-F0-9]{64}$")

    def test_completed_run_has_outputs(self) -> None:
        # Mirrors the validator rule: a completed run must carry at least one output.
        self.assertEqual("completed", self.record["status"])
        self.assertGreaterEqual(len(self.record["output_assets"]), 1)

    def test_changed_variable_never_defaults_to_initial_conditions(self) -> None:
        # Later iterations with "initial_conditions" are rejected by the validator.
        self.assertNotEqual("initial_conditions", self.record["changed_variable"]["name"])

    def test_status_derivation(self) -> None:
        self.assertEqual("failed", _derive_status({"error": {"category": "generation"}}))
        self.assertEqual("completed", _derive_status({"outputs": [{"role": "x"}]}))
        self.assertEqual("partial", _derive_status({}))
        self.assertEqual("running", _derive_status({"status": "running"}))

    def test_mapping_is_deterministic(self) -> None:
        again = build_run_record(
            self.manifest,
            run_id="RUN-0017-001",
            iteration=1,
            native_manifest_relpath="experiments/EXP-0017-x/runs/RUN-0017-001/native/manifest.json",
            manifest_sha256=self.sha,
        )
        self.assertEqual(
            json.dumps(self.record, sort_keys=True), json.dumps(again, sort_keys=True)
        )

    def test_missing_required_key_is_rejected(self) -> None:
        broken = dict(self.manifest)
        del broken["generator"]
        with self.assertRaises(SystemExit):
            validate_manifest(broken)

    def test_bad_experiment_id_is_rejected(self) -> None:
        broken = dict(self.manifest)
        broken["experiment_id"] = "EXP-17"
        with self.assertRaises(SystemExit):
            validate_manifest(broken)


class EmitToImportRoundTripTests(unittest.TestCase):
    """The manifest a container emits must import cleanly into a schema-valid run record."""

    def test_emitted_manifest_imports_to_valid_run(self) -> None:
        import jsonschema

        config = {
            "runner": "gdl-trellis2",
            "source_system": "local_script",
            "experiment_id": "EXP-0017",
            "run_purpose": "TRELLIS.2 high-quality 3D",
            "provider": "microsoft",
            "model": "TRELLIS.2-4B",
            "model_revision": "hf:microsoft/TRELLIS.2-4B@abc123",
            "deployment": "rental_gpu",
            "image": "ghcr.io/mdn87/gdl-trellis2",
            "image_digest": "sha256:" + "b" * 64,
            "cuda": "12.4.1",
            "python": "3.10",
            "timing": {"started_at": "2026-08-24T18:00:00Z", "ended_at": "2026-08-24T18:01:00Z", "duration_seconds": 60.0},
        }
        inputs = [{
            "role": "reference-image", "media_type": "image/png", "sha256": "c" * 64,
            "byte_size": 1000, "external_location": "vol", "path": None, "status": "external", "notes": "in",
        }]
        outputs = [{
            "role": "mesh-glb", "media_type": "model/gltf-binary", "sha256": "d" * 64,
            "byte_size": 2000, "external_location": "vol", "path": None, "status": "external", "notes": "out",
        }]
        gpu = {"name": "NVIDIA A100 80GB", "vram_gb": 80, "provider": "runpod",
               "instance_type": "48GB", "region": "US", "driver": "550"}

        manifest = build_manifest(config, inputs, outputs, gpu)
        validate_manifest(manifest)
        record = build_run_record(manifest, "RUN-0017-002", 2, "native/manifest.json", "e" * 64)
        jsonschema.validate(record, load(RUN_SCHEMA))
        self.assertEqual("completed", record["status"])
        self.assertEqual("TRELLIS.2-4B", record["generator"]["model"])
        self.assertEqual(1, len(record["output_assets"]))


if __name__ == "__main__":
    unittest.main()
