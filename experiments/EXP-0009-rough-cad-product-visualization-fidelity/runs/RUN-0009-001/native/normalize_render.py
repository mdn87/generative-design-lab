#!/usr/bin/env python3
"""Create a deterministic 1024 review export while preserving service-native evidence."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess


RUN_DIR = Path(__file__).resolve().parents[1]
SOURCE = RUN_DIR / "output" / "text-only-product-render.png"
OUTPUT = RUN_DIR / "output" / "text-only-product-render-1024.png"
MANIFEST = RUN_DIR / "output" / "output-manifest.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def identify(path: Path) -> dict[str, object]:
    raw = subprocess.run(
        [
            "magick",
            "identify",
            "-format",
            "%w,%h,%[channels]",
            str(path),
        ],
        check=True,
        stdout=subprocess.PIPE,
        text=True,
    ).stdout
    width, height, channels = raw.split(",", 2)
    return {
        "width": int(width),
        "height": int(height),
        "channels": channels.strip(),
        "fully_opaque": "a" not in channels.lower(),
    }


def main() -> None:
    if not SOURCE.exists():
        raise FileNotFoundError(SOURCE)
    source_hash = sha256(SOURCE)
    source_meta = identify(SOURCE)
    subprocess.run(
        [
            "magick",
            str(SOURCE),
            "-filter",
            "Lanczos",
            "-resize",
            "1024x1024!",
            "-strip",
            str(OUTPUT),
        ],
        check=True,
    )
    if sha256(SOURCE) != source_hash:
        raise ValueError("Service-native source changed during export")
    output_meta = identify(OUTPUT)
    if output_meta["width"] != 1024 or output_meta["height"] != 1024:
        raise ValueError(f"Unexpected review dimensions: {output_meta}")
    if not output_meta["fully_opaque"]:
        raise ValueError("Review export is not fully opaque")
    manifest = {
        "record_type": "product_render_manifest",
        "schema_version": "1.0.0",
        "experiment_id": "EXP-0009",
        "run_id": "RUN-0009-001",
        "source": {
            "path": "output/text-only-product-render.png",
            "sha256": source_hash,
            "byte_size": SOURCE.stat().st_size,
            **source_meta,
        },
        "review_export": {
            "path": "output/text-only-product-render-1024.png",
            "sha256": sha256(OUTPUT),
            "byte_size": OUTPUT.stat().st_size,
            **output_meta,
        },
        "transform": {
            "operation": "deterministic delivery resize",
            "filter": "Lanczos",
            "source_pixels_modified": False,
            "post_generation_retouch_operations": 0,
        },
    }
    MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
