#!/usr/bin/env python3
"""Compose EXP-0008 typography over the strict protected-zone background."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape, quoteattr


RUN_DIR = Path(__file__).resolve().parents[1]
OUTPUT_DIR = RUN_DIR / "output"
SOURCE_BACKGROUND = OUTPUT_DIR / "strict-zone-background.png"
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


def zone_dark_pixel_fraction(zone: dict[str, int]) -> float:
    """Measure subject-like dark pixels that edge density can miss."""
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
            "-threshold",
            "75%",
            "-negate",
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
  <rect x="56" y="48" width="912" height="416" fill="{COLORS['paper']}" stroke="{COLORS['navy']}" stroke-width="8"/>
  <rect x="78" y="72" width="18" height="324" fill="{COLORS['orange']}"/>
  <rect x="78" y="410" width="868" height="18" fill="{COLORS['orange']}"/>
</g>
<g id="headline-type" fill="{COLORS['navy']}">
  <text id="event-name" x="112" y="258" font-family="Arial Narrow, Arial" font-size="126" font-weight="700" letter-spacing="2">SIGNAL / NOISE</text>
  <text id="event-descriptor" x="124" y="354" font-family="Arial Narrow, Arial" font-size="43" font-weight="700" letter-spacing="5">DESIGN SYSTEMS AFTER DARK</text>
</g>
<g id="details-surface">
  <rect x="56" y="1230" width="912" height="242" fill="{COLORS['paper']}" stroke="{COLORS['navy']}" stroke-width="8"/>
  <circle cx="104" cy="1282" r="14" fill="{COLORS['orange']}"/>
  <circle cx="104" cy="1376" r="14" fill="{COLORS['teal']}"/>
  <rect x="850" y="1268" width="92" height="12" fill="{COLORS['orange']}"/>
  <rect x="850" y="1362" width="92" height="12" fill="{COLORS['teal']}"/>
</g>
<g id="details-type" fill="{COLORS['navy']}">
  <text id="event-time" x="142" y="1312" font-family="Arial Black, Arial" font-size="58" font-weight="900" letter-spacing="3">OCT 17 · 7 PM</text>
  <text id="event-venue" x="142" y="1410" font-family="Arial Narrow, Arial" font-size="52" font-weight="700" letter-spacing="4">ORBIT HALL · DETROIT</text>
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


def inspect_local_image_reference() -> str:
    root = ET.parse(LAYOUT).getroot()
    image_nodes = [node for node in root.iter() if node.tag.rsplit("}", 1)[-1] == "image"]
    if len(image_nodes) != 1:
        raise ValueError(f"Expected one image node, found {len(image_nodes)}")
    hrefs = [
        value
        for key, value in image_nodes[0].attrib.items()
        if key.rsplit("}", 1)[-1] == "href"
    ]
    if hrefs != ["text-free-background.png"]:
        raise ValueError(f"Unsafe or nonlocal image reference: {hrefs!r}")
    if ".." in hrefs[0] or ":" in hrefs[0] or "/" in hrefs[0] or "\\" in hrefs[0]:
        raise ValueError(f"Image reference must be a same-directory basename: {hrefs[0]}")
    return hrefs[0]


def rgba_for_path(path: Path) -> bytes:
    result = subprocess.run(
        ["magick", str(path), "-depth", "8", "rgba:-"],
        check=True,
        stdout=subprocess.PIPE,
    )
    expected = WIDTH * HEIGHT * 4
    if len(result.stdout) != expected:
        raise ValueError(f"Expected {expected} RGBA bytes from {path.name}, got {len(result.stdout)}")
    return result.stdout


def renderer_text_bounds() -> dict[str, dict[str, int | bool]]:
    root = ET.parse(LAYOUT).getroot()
    bounds = {}
    for node in root.iter():
        if node.tag.rsplit("}", 1)[-1] != "text":
            continue
        if "textLength" in node.attrib or "lengthAdjust" in node.attrib:
            raise ValueError(f"Unsupported fitting attribute on {node.attrib.get('id')}")
        attributes = " ".join(
            f"{key}={quoteattr(value)}" for key, value in node.attrib.items()
        )
        document = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" '
            f'viewBox="0 0 {WIDTH} {HEIGHT}"><text {attributes} fill="#000000">'
            f'{escape("".join(node.itertext()))}</text></svg>'
        )
        result = subprocess.run(
            [
                "magick",
                "-background",
                "none",
                "svg:-",
                "-depth",
                "8",
                "rgba:-",
            ],
            input=document.encode("utf-8"),
            check=True,
            stdout=subprocess.PIPE,
        )
        alpha = result.stdout[3::4]
        indices = [index for index, value in enumerate(alpha) if value]
        if not indices:
            raise ValueError(f"Renderer produced no ink for {node.attrib.get('id')}")
        x_values = [index % WIDTH for index in indices]
        y_values = [index // WIDTH for index in indices]
        measured = {
            "x_min": min(x_values),
            "y_min": min(y_values),
            "x_max": max(x_values),
            "y_max": max(y_values),
        }
        zone_name = "headline" if node.attrib["id"] in {"event-name", "event-descriptor"} else "details"
        zone = ZONES[zone_name]
        zone_right = zone["x"] + zone["width"] - 1
        zone_bottom = zone["y"] + zone["height"] - 1
        measured.update(
            {
                "zone": zone_name,
                "left_margin": measured["x_min"] - zone["x"],
                "right_margin": zone_right - measured["x_max"],
                "top_margin": measured["y_min"] - zone["y"],
                "bottom_margin": zone_bottom - measured["y_max"],
            }
        )
        measured["inside_zone"] = all(
            measured[key] >= 0
            for key in ("left_margin", "right_margin", "top_margin", "bottom_margin")
        )
        if not measured["inside_zone"]:
            raise ValueError(f"Rendered text escaped {zone_name} zone: {node.attrib['id']} {measured}")
        bounds[node.attrib["id"]] = measured
    return bounds


def validate_render() -> dict[str, object]:
    preview_rgba = rgba_for_path(PREVIEW)
    background_rgba = rgba_for_path(BACKGROUND)
    opaque_pixels = sum(value == 255 for value in preview_rgba[3::4])
    total_pixels = WIDTH * HEIGHT
    if opaque_pixels != total_pixels:
        raise ValueError(f"Preview is not fully opaque: {opaque_pixels}/{total_pixels}")

    mismatch_pixels = 0
    max_channel_delta = 0
    for y in range(500, 1200):
        row_start = y * WIDTH * 4
        row_end = row_start + WIDTH * 4
        preview_row = preview_rgba[row_start:row_end]
        background_row = background_rgba[row_start:row_end]
        for index in range(0, len(preview_row), 4):
            delta = max(
                abs(preview_row[index + channel] - background_row[index + channel])
                for channel in range(4)
            )
            mismatch_pixels += delta > 0
            max_channel_delta = max(max_channel_delta, delta)
    if mismatch_pixels or max_channel_delta:
        raise ValueError(
            f"Generated-image crop mismatch: pixels={mismatch_pixels}, max_delta={max_channel_delta}"
        )
    return {
        "dimensions": {"width": WIDTH, "height": HEIGHT},
        "opaque_pixels": opaque_pixels,
        "total_pixels": total_pixels,
        "fully_opaque": True,
        "central_crop": {"x": 0, "y": 500, "width": WIDTH, "height": 700},
        "central_crop_mismatch_pixels": mismatch_pixels,
        "central_crop_max_channel_delta": max_channel_delta,
        "text_ink_bounds": renderer_text_bounds(),
    }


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
    if not SOURCE_BACKGROUND.exists():
        raise FileNotFoundError(SOURCE_BACKGROUND)
    source_hash = sha256(SOURCE_BACKGROUND)
    if not BACKGROUND.exists():
        shutil.copyfile(SOURCE_BACKGROUND, BACKGROUND)
    if sha256(BACKGROUND) != source_hash or BACKGROUND.stat().st_size != SOURCE_BACKGROUND.stat().st_size:
        raise ValueError("Background snapshot differs from source evidence")
    LAYOUT.write_text(svg_document(), encoding="utf-8", newline="\n")
    text_inventory = inspect_text_inventory()
    image_href = inspect_local_image_reference()
    render()
    render_validation = validate_render()
    if sha256(BACKGROUND) != source_hash:
        raise ValueError("Background snapshot changed during rendering")

    zone_metrics = {}
    for name, zone in ZONES.items():
        density = zone_edge_density(zone)
        dark_fraction = zone_dark_pixel_fraction(zone)
        zone_metrics[name] = {
            **zone,
            "blurred_canny_edge_density": round(density, 8),
            "edge_density_threshold": 0.12,
            "edge_density_pass": density <= 0.12,
            "dark_pixel_fraction": round(dark_fraction, 8),
            "dark_pixel_fraction_threshold": 0.01,
            "dark_pixel_fraction_pass": dark_fraction <= 0.01,
            "visual_subject_intrusion": "advisory_review_required",
        }
        if density > 0.12:
            raise ValueError(f"{name} zone edge density exceeds threshold: {density}")
        if dark_fraction > 0.01:
            raise ValueError(f"{name} zone contains subject-like dark pixels: {dark_fraction}")

    ratio = contrast_ratio(COLORS["navy"], COLORS["paper"])
    manifest = {
        "record_type": "typography_manifest",
        "schema_version": "1.0.0",
        "experiment_id": "EXP-0008",
        "run_id": "RUN-0008-006",
        "canvas": {"width": WIDTH, "height": HEIGHT},
        "generated_background": {
            "source_path": "experiments/EXP-0008-typography-safe-retro-interface-poster/runs/RUN-0008-006/output/strict-zone-background.png",
            "source_sha256": source_hash,
            "source_byte_size": SOURCE_BACKGROUND.stat().st_size,
            "snapshot_path": "output/text-free-background.png",
            "snapshot_sha256": sha256(BACKGROUND),
            "snapshot_byte_size": BACKGROUND.stat().st_size,
            "source_snapshot_equal": True,
            "bitmap_edits": 0,
        },
        "text_inventory": text_inventory,
        "text_node_count": len(text_inventory),
        "unexpected_text_nodes": [],
        "fonts": ["Arial Narrow", "Arial Black"],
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
            "generated_image_external_link": image_href,
        },
        "preview": {
            "path": "output/final-poster-preview.png",
            "sha256": sha256(PREVIEW),
            "byte_size": PREVIEW.stat().st_size,
        },
        "render_validation": render_validation,
    }
    MANIFEST.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(json.dumps(manifest, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
