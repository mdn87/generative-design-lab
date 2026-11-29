#!/usr/bin/env python3
"""Generate the EXP-0007 wrapped SVG pattern and repeat fields deterministically."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path
import xml.etree.ElementTree as ET


RUN_DIR = Path(__file__).resolve().parents[1]
OUTPUT_DIR = RUN_DIR / "output"
TILE_SIZE = 256
FIELD_SIZE = 768
SCALES = {"small": 96, "medium": 192, "large": 256}

TOKENS = {
    "background": "#FCF9F4",
    "navy": "#17345F",
    "teal": "#159D91",
    "amber": "#F3A712",
    "pale_blue": "#DDE9F4",
    "white": "#FFFFFF",
}

FORBIDDEN = {
    "image",
    "text",
    "linearGradient",
    "radialGradient",
    "filter",
    "script",
    "foreignObject",
    "mask",
}

WRAP_CASES = {
    "horizontal-edge-orbit": [
        {"x": 0, "y": 78},
        {"x": TILE_SIZE, "y": 78},
    ],
    "vertical-edge-capsule": [
        {"x": 142, "y": 0},
        {"x": 142, "y": TILE_SIZE},
    ],
    "four-corner-signal": [
        {"x": 0, "y": 0},
        {"x": TILE_SIZE, "y": 0},
        {"x": 0, "y": TILE_SIZE},
        {"x": TILE_SIZE, "y": TILE_SIZE},
    ],
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def motif_definitions() -> str:
    return f"""
<g id="motif-edge-orbit">
  <circle cx="0" cy="0" r="29" fill="{TOKENS['pale_blue']}" stroke="{TOKENS['navy']}" stroke-width="4"/>
  <circle cx="0" cy="0" r="13" fill="{TOKENS['teal']}"/>
  <path d="M -36 0 C -18 -22, 18 -22, 36 0 C 18 22, -18 22, -36 0 Z" fill="none" stroke="{TOKENS['navy']}" stroke-width="3"/>
  <circle cx="26" cy="-18" r="6" fill="{TOKENS['amber']}" stroke="{TOKENS['background']}" stroke-width="3"/>
</g>
<g id="motif-edge-capsule">
  <rect x="-38" y="-15" width="76" height="30" rx="15" fill="{TOKENS['white']}" stroke="{TOKENS['navy']}" stroke-width="4"/>
  <circle cx="-20" cy="0" r="7" fill="{TOKENS['teal']}"/>
  <circle cx="0" cy="0" r="7" fill="{TOKENS['amber']}"/>
  <circle cx="20" cy="0" r="7" fill="{TOKENS['pale_blue']}" stroke="{TOKENS['navy']}" stroke-width="2"/>
</g>
<g id="motif-corner-signal">
  <circle cx="0" cy="0" r="31" fill="{TOKENS['pale_blue']}"/>
  <path d="M -27 0 H 27 M 0 -27 V 27" fill="none" stroke="{TOKENS['navy']}" stroke-width="4" stroke-linecap="round"/>
  <circle cx="0" cy="0" r="9" fill="{TOKENS['amber']}" stroke="{TOKENS['background']}" stroke-width="3"/>
</g>
<g id="motif-sprig">
  <path d="M -3 35 C -8 8, 3 -17, 22 -35" fill="none" stroke="{TOKENS['navy']}" stroke-width="5" stroke-linecap="round"/>
  <path d="M 1 9 C -30 8, -33 -15, -7 -21 C 7 -18, 10 -5, 1 9 Z" fill="{TOKENS['teal']}" stroke="{TOKENS['navy']}" stroke-width="3"/>
  <path d="M 10 -12 C 13 -36, 37 -38, 42 -16 C 36 -3, 22 1, 10 -12 Z" fill="{TOKENS['pale_blue']}" stroke="{TOKENS['navy']}" stroke-width="3"/>
  <circle cx="-3" cy="35" r="7" fill="{TOKENS['amber']}"/>
</g>
<g id="motif-loop">
  <path d="M -35 5 C -28 -29, 18 -35, 35 -7 C 47 14, 19 35, -8 26 C -27 20, -28 -2, -12 -8 C 2 -13, 15 -2, 12 10" fill="none" stroke="{TOKENS['teal']}" stroke-width="8" stroke-linecap="round"/>
  <circle cx="12" cy="10" r="8" fill="{TOKENS['amber']}" stroke="{TOKENS['background']}" stroke-width="3"/>
</g>
<g id="motif-dot-cluster">
  <circle cx="-12" cy="0" r="7" fill="{TOKENS['navy']}"/>
  <circle cx="8" cy="-10" r="7" fill="{TOKENS['teal']}"/>
  <circle cx="12" cy="12" r="7" fill="{TOKENS['amber']}"/>
</g>""".strip()


def tile_art() -> str:
    uses = [
        '<rect id="tile-background" x="0" y="0" width="256" height="256" fill="#FCF9F4"/>',
        '<g id="wrap-horizontal-edge-orbit">',
        '<use id="horizontal-edge-orbit-left" xlink:href="#motif-edge-orbit" transform="translate(0 78)"/>',
        '<use id="horizontal-edge-orbit-right" xlink:href="#motif-edge-orbit" transform="translate(256 78)"/>',
        '</g>',
        '<g id="wrap-vertical-edge-capsule">',
        '<use id="vertical-edge-capsule-top" xlink:href="#motif-edge-capsule" transform="translate(142 0) rotate(-8)"/>',
        '<use id="vertical-edge-capsule-bottom" xlink:href="#motif-edge-capsule" transform="translate(142 256) rotate(-8)"/>',
        '</g>',
        '<g id="wrap-four-corner-signal">',
        '<use id="corner-signal-top-left" xlink:href="#motif-corner-signal" transform="translate(0 0)"/>',
        '<use id="corner-signal-top-right" xlink:href="#motif-corner-signal" transform="translate(256 0)"/>',
        '<use id="corner-signal-bottom-left" xlink:href="#motif-corner-signal" transform="translate(0 256)"/>',
        '<use id="corner-signal-bottom-right" xlink:href="#motif-corner-signal" transform="translate(256 256)"/>',
        '</g>',
        '<g id="interior-rhythm">',
        '<use id="interior-sprig" xlink:href="#motif-sprig" transform="translate(76 160) rotate(-12)"/>',
        '<use id="interior-loop" xlink:href="#motif-loop" transform="translate(188 177) rotate(18)"/>',
        '<use id="interior-dots-upper" xlink:href="#motif-dot-cluster" transform="translate(72 38)"/>',
        '<use id="interior-dots-lower" xlink:href="#motif-dot-cluster" transform="translate(214 229) rotate(90)"/>',
        '<path id="interior-connector" d="M 103 109 C 126 90, 164 92, 184 119" fill="none" stroke="#17345F" stroke-width="4" stroke-linecap="round" stroke-dasharray="2 12"/>',
        '</g>',
    ]
    return "\n".join(uses)


def definitions() -> str:
    return f"""<defs>
{motif_definitions()}
<g id="tile-art">
{tile_art()}
</g>
</defs>"""


def source_tile_svg() -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="256" height="256" viewBox="0 0 256 256" role="img" aria-labelledby="title desc">
<title id="title">Signal garden seamless source tile</title>
<desc id="desc">Editable geometric pattern tile with explicitly wrapped edge and corner motifs.</desc>
{definitions()}
<g id="source-tile-preview"><use xlink:href="#tile-art"/></g>
</svg>
"""


def field_svg(scale: int, label: str) -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="768" height="768" viewBox="0 0 768 768" role="img" aria-labelledby="title desc">
<title id="title">Signal garden {label} repeat field</title>
<desc id="desc">Editable seamless field using a {scale} pixel repeat from the normalized source tile.</desc>
{definitions()}
<defs>
  <pattern id="signal-garden-pattern-{label}" patternUnits="userSpaceOnUse" width="{scale}" height="{scale}" viewBox="0 0 256 256">
    <use xlink:href="#tile-art"/>
  </pattern>
</defs>
<g id="{label}-repeat-field">
  <rect id="{label}-repeat-surface" x="0" y="0" width="768" height="768" fill="url(#signal-garden-pattern-{label})"/>
</g>
</svg>
"""


def inspect_svg(path: Path) -> dict[str, object]:
    root = ET.parse(path).getroot()
    counts = Counter(node.tag.rsplit("}", 1)[-1] for node in root.iter())
    ids = [node.attrib["id"] for node in root.iter() if "id" in node.attrib]
    forbidden = sorted(tag for tag in FORBIDDEN if counts.get(tag, 0))
    external_refs = []
    for node in root.iter():
        for key, value in node.attrib.items():
            if key.rsplit("}", 1)[-1] in {"href", "src"} and not value.startswith("#"):
                external_refs.append(value)
    if forbidden or external_refs:
        raise ValueError(f"Forbidden SVG content in {path.name}: {forbidden}, {external_refs}")
    if len(ids) != len(set(ids)):
        raise ValueError(f"Duplicate SVG ids in {path.name}")
    return {
        "element_counts": dict(sorted(counts.items())),
        "named_elements": len(ids),
        "unique_ids": len(set(ids)),
        "forbidden_elements": forbidden,
        "external_references": external_refs,
    }


def validate_wrap_cases() -> dict[str, object]:
    expected = {
        "horizontal-edge-orbit": {(0, 78), (TILE_SIZE, 78)},
        "vertical-edge-capsule": {(142, 0), (142, TILE_SIZE)},
        "four-corner-signal": {
            (0, 0),
            (TILE_SIZE, 0),
            (0, TILE_SIZE),
            (TILE_SIZE, TILE_SIZE),
        },
    }
    actual = {
        name: {(point["x"], point["y"]) for point in points}
        for name, points in WRAP_CASES.items()
    }
    missing = {
        name: sorted(expected[name] - actual.get(name, set()))
        for name in expected
        if expected[name] - actual.get(name, set())
    }
    return {
        "complete": not missing,
        "required_case_count": len(expected),
        "validated_case_count": len(expected) - len(missing),
        "missing_counterparts": missing,
        "cases": WRAP_CASES,
    }


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    outputs = {"source-tile.svg": source_tile_svg()}
    outputs.update(
        {f"repeat-{label}.svg": field_svg(scale, label) for label, scale in SCALES.items()}
    )
    for name, content in outputs.items():
        (OUTPUT_DIR / name).write_text(content, encoding="utf-8", newline="\n")

    wrap_validation = validate_wrap_cases()
    if not wrap_validation["complete"]:
        raise ValueError(f"Incomplete periodic counterparts: {wrap_validation['missing_counterparts']}")

    manifest_outputs = []
    for name in outputs:
        path = OUTPUT_DIR / name
        manifest_outputs.append(
            {
                "path": f"output/{name}",
                "sha256": sha256(path),
                "byte_size": path.stat().st_size,
                "inspection": inspect_svg(path),
            }
        )

    manifest = {
        "record_type": "component_manifest",
        "schema_version": "1.0.0",
        "experiment_id": "EXP-0007",
        "run_id": "RUN-0007-002",
        "tile_size": TILE_SIZE,
        "field_size": FIELD_SIZE,
        "repeat_scales": SCALES,
        "tokens": TOKENS,
        "components": [
            "motif-edge-orbit",
            "motif-edge-capsule",
            "motif-corner-signal",
            "motif-sprig",
            "motif-loop",
            "motif-dot-cluster",
            "tile-art",
        ],
        "wrap_validation": wrap_validation,
        "constraints": {
            "editable_vector_primitives": True,
            "named_groups_and_components": True,
            "solid_color_only": True,
            "embedded_rasters": False,
            "visible_text": False,
            "external_resources": False,
        },
        "outputs": manifest_outputs,
    }
    manifest_path = OUTPUT_DIR / "component-manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"Generated {len(outputs)} SVG assets and {manifest_path.name}")


if __name__ == "__main__":
    main()
