#!/usr/bin/env python3
"""Emit an immutable GPU-runner manifest after a generation run.

Each container calls this after its model command. It hashes the input/output files,
reads GPU identity, and writes a manifest.json matching
integrations/gpu-runner/manifest.contract.json. The lab's
scripts/import_runner_manifest.py then imports that manifest as a normalized run record,
so cost and provenance are captured with no manual transcription.

The manifest assembly (build_manifest) is pure so it can be unit tested without a GPU.
Runtime gathering (env vars, nvidia-smi) lives in main().

Usage:
    python emit_manifest.py \
        --input reference-image=/vol/inputs/mica.png \
        --output mesh-glb=/vol/out/mica.glb \
        --output point-cloud=/vol/out/mica.ply \
        --started 2026-08-24T18:00:00Z --ended 2026-08-24T18:00:09Z \
        --out /vol/runs/manifest.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
from pathlib import Path
from typing import Any

MANIFEST_TYPE = "gpu_runner_manifest"
MANIFEST_VERSION = "1.0.0"

# Extension -> media type for the asset roles these containers emit.
MEDIA_TYPES = {
    ".glb": "model/gltf-binary",
    ".obj": "text/plain",
    ".ply": "application/octet-stream",
    ".stl": "model/stl",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".mp4": "video/mp4",
    ".webm": "video/webm",
    ".exr": "image/x-exr",
}


def _iso_seconds(stamp: str) -> float:
    """Parse an ISO-8601 UTC stamp (…Z) into epoch seconds for duration math."""
    from datetime import datetime, timezone

    return datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def media_type_for(path: Path) -> str:
    return MEDIA_TYPES.get(path.suffix.lower(), "application/octet-stream")


def asset_entry(role: str, path: Path, external_location: str) -> dict[str, Any]:
    return {
        "role": role,
        "media_type": media_type_for(path),
        "sha256": sha256_file(path),
        "byte_size": path.stat().st_size,
        "external_location": external_location,
        "path": None,
        "status": "external",
        "notes": path.name,
    }


def build_manifest(
    config: dict[str, Any],
    inputs: list[dict[str, Any]],
    outputs: list[dict[str, Any]],
    gpu: dict[str, Any],
) -> dict[str, Any]:
    """Pure manifest assembly. Kept side-effect free for unit testing."""
    return {
        "manifest_type": MANIFEST_TYPE,
        "manifest_version": MANIFEST_VERSION,
        "runner": config["runner"],
        "source_system": config.get("source_system", "local_script"),
        "experiment_id": config["experiment_id"],
        "run_purpose": config.get("run_purpose", config.get("model", "")),
        "status": config.get("status", "completed" if outputs else "partial"),
        "generator": {
            "provider": config.get("provider", "unknown"),
            "model": config.get("model", "unknown"),
            "model_revision": config.get("model_revision"),
            "deployment": config.get("deployment", "rental_gpu"),
        },
        "container": {
            "image": config.get("image"),
            "digest": config.get("image_digest"),
            "cuda": config.get("cuda"),
            "python": config.get("python"),
        },
        "gpu": gpu,
        "os": config.get("os", ""),
        "software": config.get("software", []),
        "workflow": config.get("workflow", {"name": config["runner"], "version": None, "hash": None, "files": []}),
        "prompt": config.get("prompt", {"text_path": None, "negative_path": None, "sha256": None, "notes": ""}),
        "parameters": config.get("parameters", {}),
        "seed": config.get("seed"),
        "inputs": inputs,
        "outputs": outputs,
        "timing": config.get("timing", {"started_at": None, "ended_at": None, "duration_seconds": None}),
        "cost": config.get("cost", {"amount": None, "currency": "USD", "basis": "gpu-time", "estimated": True}),
        "manual_interventions": config.get("manual_interventions", []),
        "error": config.get("error"),
        "notes": config.get("notes", ""),
    }


def read_gpu() -> dict[str, Any]:
    """Best-effort GPU identity via nvidia-smi; degrades gracefully off-GPU."""
    gpu: dict[str, Any] = {
        "name": os.environ.get("GDL_GPU_NAME", "unknown-gpu"),
        "vram_gb": None,
        "provider": os.environ.get("GDL_GPU_PROVIDER"),
        "instance_type": os.environ.get("GDL_INSTANCE_TYPE"),
        "region": os.environ.get("GDL_REGION"),
        "driver": None,
    }
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"],
            text=True,
        ).strip().splitlines()[0]
        name, mem, driver = [part.strip() for part in out.split(",")]
        gpu["name"] = name
        gpu["driver"] = driver
        # memory.total is like "24564 MiB"
        mib = float(mem.split()[0])
        gpu["vram_gb"] = round(mib / 1024)
    except (OSError, subprocess.CalledProcessError, ValueError, IndexError):
        pass
    return gpu


def _pairs(values: list[str]) -> list[tuple[str, str]]:
    pairs = []
    for value in values:
        if "=" not in value:
            raise SystemExit(f"Expected role=path, got {value!r}")
        role, path = value.split("=", 1)
        pairs.append((role, path))
    return pairs


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", action="append", default=[], help="role=path (repeatable)")
    parser.add_argument("--output", action="append", default=[], help="role=path (repeatable)")
    parser.add_argument("--started")
    parser.add_argument("--ended")
    parser.add_argument("--duration", type=float)
    parser.add_argument("--out", required=True, help="Where to write manifest.json")
    return parser.parse_args()


def config_from_env() -> dict[str, Any]:
    return {
        "runner": os.environ.get("GDL_RUNNER", "gpu-runner"),
        "source_system": os.environ.get("GDL_SOURCE_SYSTEM", "local_script"),
        "experiment_id": os.environ.get("GDL_EXPERIMENT_ID", "EXP-0000"),
        "run_purpose": os.environ.get("GDL_RUN_PURPOSE", ""),
        "provider": os.environ.get("GDL_PROVIDER", "unknown"),
        "model": os.environ.get("GDL_MODEL", "unknown"),
        "model_revision": os.environ.get("GDL_MODEL_REVISION"),
        "deployment": os.environ.get("GDL_DEPLOYMENT", "rental_gpu"),
        "image": os.environ.get("GDL_IMAGE"),
        "image_digest": os.environ.get("GDL_IMAGE_DIGEST"),
        "cuda": os.environ.get("GDL_CUDA"),
        "python": os.environ.get("GDL_PYTHON"),
        "os": os.environ.get("GDL_OS", ""),
    }


def main() -> int:
    args = parse_args()
    external = os.environ.get("GDL_EXTERNAL_LOCATION", "rented-gpu network volume; stored outside git per artifact policy")
    inputs = [asset_entry(role, Path(path), external) for role, path in _pairs(args.input)]
    outputs = [asset_entry(role, Path(path), external) for role, path in _pairs(args.output)]

    config = config_from_env()
    if args.started or args.ended or args.duration is not None:
        config["timing"] = {
            "started_at": args.started,
            "ended_at": args.ended,
            "duration_seconds": args.duration,
        }
    duration = config.get("timing", {}).get("duration_seconds")
    if duration is None and args.started and args.ended:
        duration = _iso_seconds(args.ended) - _iso_seconds(args.started)
        config.setdefault("timing", {})["duration_seconds"] = duration
    if os.environ.get("GDL_COST_AMOUNT"):
        # Operator-supplied final cost (e.g. reconciled from provider billing).
        config["cost"] = {
            "amount": float(os.environ["GDL_COST_AMOUNT"]),
            "currency": os.environ.get("GDL_COST_CURRENCY", "USD"),
            "basis": os.environ.get("GDL_COST_BASIS", "gpu-time (reconciled)"),
            "estimated": os.environ.get("GDL_COST_ESTIMATED", "false").lower() == "true",
        }
    elif os.environ.get("GDL_GPU_RATE_USD_HR") and duration is not None:
        # Auto-estimate compute cost from the hourly rate the start script recorded.
        rate = float(os.environ["GDL_GPU_RATE_USD_HR"])
        config["cost"] = {
            "amount": round(rate * duration / 3600.0, 4),
            "currency": "USD",
            "basis": f"gpu-seconds @ ${rate}/hr (compute only; add startup+idle+storage from stop.sh)",
            "estimated": True,
        }

    manifest = build_manifest(config, inputs, outputs, read_gpu())
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote manifest {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
