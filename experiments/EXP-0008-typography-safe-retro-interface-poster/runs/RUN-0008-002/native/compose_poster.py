#!/usr/bin/env python3
"""Compose EXP-0008 typography over the immutable generated background."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET


RUN_DIR = Path(__file__).resolve().parents[1]
OUTPUT_DIR = RUN_DIR / "output"
BACKGROUND = OUTPUT_DIR / "text-free-background.png"
LAYOUT = OUTPUT_DIR / "poster-layout.svg"
PREVIEW = OUTPUT_DIR / "final-poster-preview.png"
MANIFEST = OUTPUT_DIR / "typography-manifest.json"

WIDTH = 1024
HEIGHT = 1536
EXPECTED_TEXT = [
    "SIGNAL / NOISE",
    "DESIGN SYSTEMS AFTER DARK",
    "OCT 17 · 7 PM",
    "ORBIT HALL · DETROIT",
]
COLORS = {
    "paper": "#F4E4C1",
    "navy": "#102D3C",
    "orange": "#C94B12",
    "teal": "#2F6665",
}
ZONES = {
    "headline": {"x": 80, "y": 80, "width": 864, "height": 400},
    "details": {"x": 80, "y": 1240, "width": 864, "height": 216},
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def relative_luminance(hex_color: str) -> float:
    channels = [int(hex_color[index : index + 2], 16) / 255 for index in (1, 3, 5)]
    linear = [
        channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4
        for channel in channels
    ]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast_ratio(first: str, second: str) -> float:
    bright, dark = sorted(
        [relative_luminance(first), relative_luminance(second)], reverse=True
    )
    return (bright + 0.05) / (dark + 0.05)


def zone_edge_density(zone: dict[str, int]) -> float:
    crop = f"{zone['width']}x{zone['height']}+{zone['x']}+{zone['y']}"
    result = subprocess.run(
        [
            "magick",
            str(BACKGROUND),
            "-crop",
            crop,
            "+repage",
            "-colorspace",
            "Gray",
            "-blur",
            "0x3",
            "-canny",
            "0x1+10%+30%",
            "-format",
            "%[fx:mean]",
            "info:",
        ],
        check=True,
        stdout=subprocess.PIPE,
        text=True,
    )
    return float(result.stdout.strip())


def svg_document() -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="1024" height="1536" viewBox="0 0 1024 1536" role="img" aria-labelledby="title desc">
<title id="title">Signal Noise event poster</title>
<desc id="desc">Retro interface machine illustration with conventionally composed event typography.</desc>
<g id="generated-imagery-layer">
  <image id="generated-background" x="0" y="0" width="1024" height="1536" xlink:href="text-free-background.png" preserveAspectRatio="xMidYMid slice"/>
</g>
<g id="headline-surface">
  <rect x="56" y="48" width="912" height="416" fill="{COLORS['paper']}" fill-opacity="0.94" stroke="{COLORS['navy']}" stroke-width="8"/>
  <rect x="78" y="72" width="18" height="324" fill="{COLORS['orange']}"/>
  <rect x="78" y="410" width="868" height="18" fill="{COLORS['orange']}"/>
</g>
<g id="headline-type" fill="{COLORS['navy']}">
  <text id="event-name" x="122" y="258" font-family="Arial Black, Arial" font-size="126" font-weight="900" letter-spacing="2" textLength="790" lengthAdjust="spacingAndGlyphs">SIGNAL / NOISE</text>
  <text id="event-descriptor" x="124" y="354" font-family="Arial Narrow, Arial" font-size="43" font-weight="700" letter-spacing="5" textLength="784" lengthAdjust="spacingAndGlyphs">DESIGN SYSTEMS AFTER DARK</text>
</g>
<g id="details-surface">
  <rect x="56" y="1230" width="912" height="242" fill="{COLORS['paper']}" fill-opacity="0.96" stroke="{COLORS['navy']}" stroke-width="8"/>
  <circle cx="104" cy="1282" r="14" fill="{COLORS['orange']}"/>
  <circle cx="104" cy="1376" r="14" fill="{COLORS['teal']}"/>
  <rect x="850" y="1268" width="92" height="12" fill="{COLORS['orange']}"/>
  <rect x="850" y="1362" width="92" height="12" fill="{COLORS['teal']}"/>
</g>
<g id="details-type" fill="{COLORS['navy']}">
  <text id="event-time" x="142" y="1312" font-family="Arial Black, Arial" font-size="58" font-weight="900" letter-spacing="3" textLength="654" lengthAdjust="spacingAndGlyphs">OCT 17 · 7 PM</text>
  <text id="event-venue" x="142" y="1410" font-family="Arial Narrow, Arial" font-size="52" font-weight="700" letter-spacing="4" textLength="650" lengthAdjust="spacingAndGlyphs">ORBIT HALL · DETROIT</text>
</g>
</svg>
"""


def inspect_text_inventory() -> list[str]:
    root = ET.parse(LAYOUT).getroot()
    values = [
        "".join(node.itertext())
        for node in root.iter()
        if node.tag.rsplit("}", 1)[-1] == "text"
    ]
    if values != EXPECTED_TEXT:
        raise ValueError(f"Typography inventory mismatch: {values!r}")
    return values


def render() -> None:
    subprocess.run(
        [
            "magick",
            "-background",
            "none",
            str(LAYOUT),
            "-define",
            "png:exclude-chunks=date,time",
            str(PREVIEW),
        ],
        check=True,
        cwd=OUTPUT_DIR,
    )


def main() -> None:
    if not BACKGROUND.exists():
        raise FileNotFoundError(BACKGROUND)
    LAYOUT.write_text(svg_document(), encoding="utf-8", newline="\n")
    text_inventory = inspect_text_inventory()
    render()

    zone_metrics = {}
    for name, zone in ZONES.items():
        density = zone_edge_density(zone)
        zone_metrics[name] = {
            **zone,
            "blurred_canny_edge_density": round(density, 8),
            "threshold": 0.12,
            "automated_threshold_pass": density <= 0.12,
            "visual_subject_intrusion": "advisory_review_required",
        }

    ratio = contrast_ratio(COLORS["navy"], COLORS["paper"])
    manifest = {
        "record_type": "typography_manifest",
        "schema_version": "1.0.0",
        "experiment_id": "EXP-0008",
        "run_id": "RUN-0008-002",
        "canvas": {"width": WIDTH, "height": HEIGHT},
        "generated_background": {
            "path": "output/text-free-background.png",
            "sha256": sha256(BACKGROUND),
            "byte_size": BACKGROUND.stat().st_size,
            "bitmap_edits": 0,
        },
        "text_inventory": text_inventory,
        "text_node_count": len(text_inventory),
        "unexpected_text_nodes": [],
        "fonts": ["Arial Black", "Arial Narrow"],
        "font_environment": "Installed Windows system fonts resolved by RSVG/ImageMagick",
        "colors": COLORS,
        "contrast": {
            "foreground": COLORS["navy"],
            "background": COLORS["paper"],
            "ratio": round(ratio, 4),
            "minimum_required": 4.5,
            "passes": ratio >= 4.5,
        },
        "protected_zone_metrics": zone_metrics,
        "layout": {
            "path": "output/poster-layout.svg",
            "sha256": sha256(LAYOUT),
            "byte_size": LAYOUT.stat().st_size,
            "editable_text": True,
            "generated_image_external_link": "text-free-background.png",
        },
        "preview": {
            "path": "output/final-poster-preview.png",
            "sha256": sha256(PREVIEW),
            "byte_size": PREVIEW.stat().st_size,
        },
    }
    MANIFEST.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(json.dumps(manifest, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
