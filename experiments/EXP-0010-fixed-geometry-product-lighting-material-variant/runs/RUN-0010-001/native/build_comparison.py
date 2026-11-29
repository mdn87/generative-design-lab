#!/usr/bin/env python3
"""Build registered visual evidence without changing source or variant pixels."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import subprocess


RUN_DIR = Path(__file__).resolve().parents[1]
EXPERIMENT_DIR = RUN_DIR.parents[1]
SOURCE = EXPERIMENT_DIR / "assets" / "reference" / "EXP-0009-guided-source.png"
VARIANT = RUN_DIR / "output" / "charcoal-low-key-variant.png"
SHEET = RUN_DIR / "output" / "registered-side-by-side.png"
SOURCE_EDGES = RUN_DIR / "output" / "source-edges.png"
VARIANT_EDGES = RUN_DIR / "output" / "variant-edges.png"
EDGE_DIFF = RUN_DIR / "output" / "edge-difference.png"
PIXEL_DIFF = RUN_DIR / "output" / "pixel-difference.png"
MANIFEST = RUN_DIR / "output" / "comparison-manifest.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def identify(path: Path) -> dict[str, object]:
    raw = subprocess.run(
        ["magick", "identify", "-format", "%w,%h,%[channels]", str(path)],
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


def rmse(first: Path, second: Path) -> float:
    result = subprocess.run(
        ["magick", "compare", "-metric", "RMSE", str(first), str(second), "null:"],
        check=False,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    match = re.search(r"\((\d*\.?\d+)\)", result.stderr)
    if not match:
        raise ValueError(f"Could not parse ImageMagick RMSE: {result.stderr}")
    return float(match.group(1))


def mean(path: Path) -> float:
    return float(
        subprocess.run(
            ["magick", str(path), "-format", "%[fx:mean]", "info:"],
            check=True,
            stdout=subprocess.PIPE,
            text=True,
        ).stdout
    )


def main() -> None:
    if not SOURCE.exists() or not VARIANT.exists():
        raise FileNotFoundError("Source and variant must exist")
    source_hash = sha256(SOURCE)
    variant_hash = sha256(VARIANT)
    source_meta = identify(SOURCE)
    variant_meta = identify(VARIANT)
    if source_meta["width"] != variant_meta["width"] or source_meta["height"] != variant_meta["height"]:
        raise ValueError("Source and variant dimensions differ")
    if not source_meta["fully_opaque"] or not variant_meta["fully_opaque"]:
        raise ValueError("Source and variant must be fully opaque")

    subprocess.run(
        ["magick", str(SOURCE), str(VARIANT), "+append", "-strip", str(SHEET)],
        check=True,
    )
    for input_path, output_path in ((SOURCE, SOURCE_EDGES), (VARIANT, VARIANT_EDGES)):
        subprocess.run(
            [
                "magick",
                str(input_path),
                "-colorspace",
                "Gray",
                "-blur",
                "0x2",
                "-canny",
                "0x1+8%+25%",
                "-strip",
                str(output_path),
            ],
            check=True,
        )
    subprocess.run(
        ["magick", str(SOURCE_EDGES), str(VARIANT_EDGES), "-compose", "difference", "-composite", "-strip", str(EDGE_DIFF)],
        check=True,
    )
    subprocess.run(
        ["magick", str(SOURCE), str(VARIANT), "-compose", "difference", "-composite", "-auto-level", "-strip", str(PIXEL_DIFF)],
        check=True,
    )
    if sha256(SOURCE) != source_hash or sha256(VARIANT) != variant_hash:
        raise ValueError("Primary evidence changed while building comparison")

    outputs = {}
    for name, path in {
        "registered_side_by_side": SHEET,
        "source_edges": SOURCE_EDGES,
        "variant_edges": VARIANT_EDGES,
        "edge_difference": EDGE_DIFF,
        "pixel_difference": PIXEL_DIFF,
    }.items():
        outputs[name] = {"path": f"output/{path.name}", "sha256": sha256(path), "byte_size": path.stat().st_size}
    manifest = {
        "record_type": "registered_image_comparison",
        "schema_version": "1.0.0",
        "experiment_id": "EXP-0010",
        "run_id": "RUN-0010-001",
        "source": {"sha256": source_hash, "byte_size": SOURCE.stat().st_size, **source_meta},
        "variant": {"sha256": variant_hash, "byte_size": VARIANT.stat().st_size, **variant_meta},
        "registration": {
            "transform": "none",
            "same_dimensions": True,
            "raw_pixel_rmse_normalized": round(rmse(SOURCE, VARIANT), 8),
            "edge_map_rmse_normalized": round(rmse(SOURCE_EDGES, VARIANT_EDGES), 8),
            "edge_difference_mean": round(mean(EDGE_DIFF), 8),
            "notes": "Raw difference is dominated by the intended material and lighting change. Edge metrics are diagnostic proxies, not semantic proof of geometry preservation.",
        },
        "outputs": outputs,
        "post_generation_retouch_operations": 0,
    }
    MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
