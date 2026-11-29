#!/usr/bin/env python3
"""Render the editable Mica SVG into a deterministic conditioning PNG."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess


HERE = Path(__file__).resolve().parent
SOURCE = HERE / "mica-model-sheet.svg"
OUTPUT = HERE / "mica-model-sheet.png"
MANIFEST = HERE / "model-sheet-manifest.json"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    source_hash = sha256(SOURCE)
    subprocess.run(
        ["magick", "-background", "#e9edf0", str(SOURCE), "-strip", str(OUTPUT)],
        check=True,
    )
    if sha256(SOURCE) != source_hash:
        raise ValueError("Editable model sheet changed during render")
    raw = subprocess.run(
        ["magick", "identify", "-format", "%w,%h,%[channels]", str(OUTPUT)],
        check=True,
        stdout=subprocess.PIPE,
        text=True,
    ).stdout
    width, height, channels = raw.split(",", 2)
    manifest = {
        "record_type": "reference_render_manifest",
        "schema_version": "1.0.0",
        "experiment_id": "EXP-0012",
        "source": {"path": "assets/reference/mica-model-sheet.svg", "sha256": source_hash, "byte_size": SOURCE.stat().st_size},
        "output": {
            "path": "assets/reference/mica-model-sheet.png",
            "sha256": sha256(OUTPUT),
            "byte_size": OUTPUT.stat().st_size,
            "width": int(width),
            "height": int(height),
            "channels": channels.strip(),
        },
        "transform": "ImageMagick SVG render with metadata stripped",
    }
    MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
