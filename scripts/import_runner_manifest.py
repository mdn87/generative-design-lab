#!/usr/bin/env python3
"""Import an immutable GPU-runner / ComfyUI manifest as a normalized lab run record.

The rented-GPU and ComfyUI runtimes own generation. They emit an immutable output
packet (a "manifest"). This adapter converts one manifest into a run record that
validates against ``schemas/run.schema.json`` and stores the original manifest as
untouched source evidence. It performs no generation and makes no network calls, so
it runs and is tested locally without a GPU.

Usage:
    python scripts/import_runner_manifest.py <manifest.json> [--experiment EXP-0017] [--iteration N]

See integrations/gpu-runner/README.md for the manifest contract.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]

MANIFEST_TYPE = "gpu_runner_manifest"
RUN_SCHEMA_VERSION = "1.0.0"

# Manifest keys that must be present before an import is attempted.
REQUIRED_MANIFEST_KEYS = (
    "manifest_type",
    "manifest_version",
    "source_system",
    "experiment_id",
    "generator",
    "container",
    "gpu",
    "outputs",
)

VALID_SOURCE_SYSTEMS = {"manual", "fusionai", "comfyui", "hosted_service", "local_script", "other"}
VALID_DEPLOYMENTS = {"local", "rental_gpu", "hosted_api", "desktop_app", "manual", "other"}


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def write_json(path: Path, data: Any) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def validate_manifest(manifest: dict[str, Any]) -> None:
    """Raise SystemExit with a clear message if the manifest is unusable."""
    missing = [key for key in REQUIRED_MANIFEST_KEYS if key not in manifest]
    if missing:
        raise SystemExit(f"Manifest missing required keys: {', '.join(missing)}")
    if manifest["manifest_type"] != MANIFEST_TYPE:
        raise SystemExit(f"Unexpected manifest_type {manifest['manifest_type']!r}; expected {MANIFEST_TYPE!r}.")
    if manifest["source_system"] not in VALID_SOURCE_SYSTEMS:
        raise SystemExit(f"Invalid source_system {manifest['source_system']!r}.")
    if not re.fullmatch(r"EXP-\d{4}", manifest["experiment_id"]):
        raise SystemExit("Manifest experiment_id must match EXP-####.")
    deployment = manifest["generator"].get("deployment")
    if deployment not in VALID_DEPLOYMENTS:
        raise SystemExit(f"Invalid generator.deployment {deployment!r}.")


def _assets(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Map manifest input/output entries onto run asset records.

    Binaries are gitignored, so imported assets default to ``external`` status and
    carry sha256 plus an external_location rather than a committed path.
    """
    mapped: list[dict[str, Any]] = []
    for entry in entries:
        mapped.append(
            {
                "role": entry["role"],
                "path": entry.get("path"),
                "media_type": entry["media_type"],
                "status": entry.get("status", "external"),
                "sha256": entry.get("sha256"),
                "external_location": entry.get("external_location"),
                "byte_size": entry.get("byte_size"),
                "notes": entry.get("notes", ""),
            }
        )
    return mapped


def _derive_status(manifest: dict[str, Any]) -> str:
    explicit = manifest.get("status")
    if explicit in {"planned", "running", "completed", "partial", "failed", "aborted"}:
        return explicit
    if manifest.get("error"):
        return "failed"
    if manifest.get("outputs"):
        return "completed"
    return "partial"


def build_run_record(
    manifest: dict[str, Any],
    run_id: str,
    iteration: int,
    native_manifest_relpath: str,
    manifest_sha256: str,
) -> dict[str, Any]:
    """Pure mapping from an immutable manifest to a lab run record.

    Kept side-effect free so it can be unit tested without touching the filesystem.
    """
    gpu = manifest["gpu"]
    container = manifest["container"]
    generator = manifest["generator"]
    prompt = manifest.get("prompt", {})
    changed = manifest.get("changed_variable") or {
        "name": "generation_path",
        "from": None,
        "to": manifest.get("run_purpose", generator.get("model")),
        "reason": manifest.get("run_purpose", "Imported runner manifest."),
    }

    hardware = gpu.get("name", "unknown-gpu")
    if gpu.get("vram_gb") is not None:
        hardware = f"{hardware} ({gpu['vram_gb']}GB)"

    software = [
        item
        for item in [
            container.get("image"),
            f"cuda {container['cuda']}" if container.get("cuda") else None,
            f"python {container['python']}" if container.get("python") else None,
        ]
        + list(manifest.get("software", []))
        if item
    ]

    record: dict[str, Any] = {
        "record_type": "run",
        "schema_version": RUN_SCHEMA_VERSION,
        "id": run_id,
        "experiment_id": manifest["experiment_id"],
        "iteration": iteration,
        "status": _derive_status(manifest),
        "source_system": manifest["source_system"],
        "source_record": {
            "repository": container.get("image"),
            "commit": container.get("digest"),
            "path": native_manifest_relpath,
            "schema_version": manifest.get("manifest_version"),
            "sha256": manifest_sha256,
            "immutable": True,
        },
        "generator": {
            "provider": generator.get("provider", "unknown"),
            "model": generator.get("model", "unknown"),
            "model_revision": generator.get("model_revision"),
            "deployment": generator.get("deployment", "rental_gpu"),
        },
        "environment": {
            "hardware": hardware,
            "software": software,
            "operating_system": manifest.get("os", ""),
            "instance_type": gpu.get("instance_type"),
            "notes": " ".join(
                part
                for part in [
                    f"provider={gpu['provider']}" if gpu.get("provider") else "",
                    f"region={gpu['region']}" if gpu.get("region") else "",
                    f"driver={gpu['driver']}" if gpu.get("driver") else "",
                ]
                if part
            ),
        },
        "workflow": {
            "name": manifest.get("workflow", {}).get("name", manifest.get("runner", "gpu-runner")),
            "version": manifest.get("workflow", {}).get("version"),
            "hash": manifest.get("workflow", {}).get("hash"),
            "files": manifest.get("workflow", {}).get("files", []),
        },
        "prompt_evidence": {
            "prompt_path": prompt.get("text_path"),
            "negative_prompt_path": prompt.get("negative_path"),
            "prompt_sha256": prompt.get("sha256"),
            "notes": prompt.get("notes", ""),
        },
        "parameters": manifest.get("parameters", {}),
        "seed": manifest.get("seed"),
        "changed_variable": {
            "name": changed.get("name", "generation_path"),
            "from": changed.get("from"),
            "to": changed.get("to"),
            "reason": changed.get("reason", ""),
        },
        "input_assets": _assets(manifest.get("inputs", [])),
        "output_assets": _assets(manifest.get("outputs", [])),
        "timing": {
            "started_at": manifest.get("timing", {}).get("started_at"),
            "ended_at": manifest.get("timing", {}).get("ended_at"),
            "duration_seconds": manifest.get("timing", {}).get("duration_seconds"),
        },
        "cost": {
            "amount": manifest.get("cost", {}).get("amount"),
            "currency": manifest.get("cost", {}).get("currency", "USD"),
            "basis": manifest.get("cost", {}).get("basis", "gpu-time"),
            "estimated": manifest.get("cost", {}).get("estimated", False),
        },
        "manual_interventions": manifest.get("manual_interventions", []),
        "error": manifest.get("error"),
        "notes": manifest.get("notes", ""),
    }
    return record


def next_run_sequence(experiment_folder: Path, exp_num: str) -> int:
    existing: list[int] = []
    for path in (experiment_folder / "runs").glob(f"RUN-{exp_num}-*/run.json"):
        match = re.fullmatch(rf"RUN-{exp_num}-(\d{{3}})", path.parent.name)
        if match:
            existing.append(int(match.group(1)))
    return max(existing, default=0) + 1


def find_experiment(experiment_id: str) -> Path:
    matches = list((ROOT / "experiments").glob(f"{experiment_id}-*/experiment.json"))
    if len(matches) != 1:
        raise SystemExit(f"Expected one experiment for {experiment_id}, found {len(matches)}.")
    return matches[0]


def schema_validate(record: dict[str, Any]) -> None:
    """Validate the produced record against the run schema when jsonschema is available."""
    try:
        import jsonschema
    except ImportError:
        return
    schema = load_json(ROOT / "schemas" / "run.schema.json")
    jsonschema.validate(record, schema)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", help="Path to the runner manifest JSON.")
    parser.add_argument("--experiment", help="Override the manifest experiment_id (EXP-####).")
    parser.add_argument("--iteration", type=int, help="Force an iteration number instead of auto-incrementing.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    manifest_path = Path(args.manifest)
    manifest_raw = manifest_path.read_bytes()
    manifest = json.loads(manifest_raw)
    if args.experiment:
        manifest["experiment_id"] = args.experiment
    validate_manifest(manifest)

    experiment_id = manifest["experiment_id"]
    exp_num = experiment_id[-4:]
    experiment_folder = find_experiment(experiment_id).parent

    iteration = args.iteration or next_run_sequence(experiment_folder, exp_num)
    run_id = f"RUN-{exp_num}-{iteration:03d}"
    run_folder = experiment_folder / "runs" / run_id
    if run_folder.exists():
        raise SystemExit(f"Run folder already exists: {run_folder.relative_to(ROOT)}")
    (run_folder / "native").mkdir(parents=True)
    (run_folder / "output").mkdir()
    (run_folder / "output" / ".gitkeep").write_text("", encoding="utf-8")

    native_manifest = run_folder / "native" / "manifest.json"
    shutil.copyfile(manifest_path, native_manifest)
    manifest_sha256 = sha256_bytes(manifest_raw)
    native_relpath = native_manifest.relative_to(ROOT).as_posix()

    record = build_run_record(manifest, run_id, iteration, native_relpath, manifest_sha256)
    schema_validate(record)
    write_json(run_folder / "run.json", record)

    from build_index import main as build_index_main

    build_index_main()
    print(f"Imported {run_id} from {manifest_path.name} into {run_folder.relative_to(ROOT).as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
