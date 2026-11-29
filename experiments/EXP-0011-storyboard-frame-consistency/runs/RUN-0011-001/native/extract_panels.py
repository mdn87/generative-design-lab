#!/usr/bin/env python3
"""Extract the three observed storyboard panels without changing the native sheet."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess


RUN_DIR = Path(__file__).resolve().parents[1]
SHEET = RUN_DIR / "output" / "storyboard-sheet.png"
MANIFEST = RUN_DIR / "output" / "panel-manifest.json"
PANELS = [
    ("frame-01-approach.png", {"x": 14, "y": 14, "width": 1226, "height": 476}),
    ("frame-02-scan.png", {"x": 14, "y": 500, "width": 1226, "height": 329}),
    ("frame-03-exit.png", {"x": 14, "y": 840, "width": 1226, "height": 400}),
]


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


def main() -> None:
    if not SHEET.exists():
        raise FileNotFoundError(SHEET)
    source_hash = sha256(SHEET)
    source_meta = identify(SHEET)
    if source_meta["width"] != 1254 or source_meta["height"] != 1254:
        raise ValueError("Expected a 1254 x 1254 service-native sheet")
    if not source_meta["fully_opaque"]:
        raise ValueError("Expected a fully opaque service-native sheet")

    outputs = []
    for frame_number, (name, box) in enumerate(PANELS, start=1):
        output = RUN_DIR / "output" / name
        geometry = f"{box['width']}x{box['height']}+{box['x']}+{box['y']}"
        subprocess.run(
            ["magick", str(SHEET), "-crop", geometry, "+repage", "-strip", str(output)],
            check=True,
        )
        meta = identify(output)
        outputs.append(
            {
                "frame": frame_number,
                "path": f"output/{name}",
                "crop_box": box,
                "sha256": sha256(output),
                "byte_size": output.stat().st_size,
                **meta,
            }
        )

    if sha256(SHEET) != source_hash:
        raise ValueError("Native sheet changed during extraction")
    equal_dimensions = len({(item["width"], item["height"]) for item in outputs}) == 1
    manifest = {
        "record_type": "storyboard_panel_manifest",
        "schema_version": "1.0.0",
        "experiment_id": "EXP-0011",
        "run_id": "RUN-0011-001",
        "source": {
            "path": "output/storyboard-sheet.png",
            "sha256": source_hash,
            "byte_size": SHEET.stat().st_size,
            **source_meta,
        },
        "panel_order": "top_to_bottom",
        "panel_count": len(outputs),
        "equal_panel_dimensions": equal_dimensions,
        "panel_structure_note": (
            "The generator produced three horizontal panels with unequal observed heights. "
            "Crop boxes preserve the complete visible panel content and exclude outer borders and gutters."
        ),
        "outputs": outputs,
        "transform": "crop observed panel bounds and strip derived metadata",
        "post_generation_semantic_retouch_operations": 0,
    }
    MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
