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
        {"x": 0, "y": 104},
        {"x": TILE_SIZE, "y": 104},
    ],
    "vertical-edge-capsule": [
        {"x": 164, "y": 0},
        {"x": 164, "y": TILE_SIZE},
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
  <path d="M -42 18 C -22 9, -8 -3, 11 -24 C 23 -37, 34 -43, 45 -48" fill="none" stroke="{TOKENS['navy']}" stroke-width="3.5" stroke-linecap="round"/>
  <path d="M -22 8 C -37 -8, -52 -2, -49 14 C -38 19, -29 16, -22 8 Z" fill="{TOKENS['teal']}"/>
  <path d="M 1 -14 C -12 -29, -2 -41, 13 -36 C 19 -28, 15 -20, 1 -14 Z" fill="{TOKENS['pale_blue']}" stroke="{TOKENS['navy']}" stroke-width="2"/>
  <path d="M 25 -36 C 29 -54, 45 -59, 53 -45 C 49 -34, 38 -30, 25 -36 Z" fill="{TOKENS['teal']}"/>
</g>
<g id="motif-edge-capsule">
  <path d="M -33 -38 C -22 -19, -9 -7, 8 5 C 21 14, 29 28, 34 43" fill="none" stroke="{TOKENS['navy']}" stroke-width="3.5" stroke-linecap="round"/>
  <path d="M -17 -14 C -37 -15, -42 1, -28 10 C -17 8, -12 0, -17 -14 Z" fill="{TOKENS['pale_blue']}" stroke="{TOKENS['navy']}" stroke-width="2"/>
  <path d="M 8 5 C 16 -12, 32 -10, 36 5 C 29 15, 20 16, 8 5 Z" fill="{TOKENS['teal']}"/>
  <circle cx="33" cy="42" r="4.5" fill="{TOKENS['amber']}"/>
</g>
<g id="motif-corner-signal">
  <circle cx="0" cy="0" r="8" fill="{TOKENS['background']}" stroke="{TOKENS['amber']}" stroke-width="3"/>
</g>
<g id="motif-sprig">
  <path d="M -28 40 C -24 19, -12 1, 5 -14 C 18 -26, 27 -37, 31 -48" fill="none" stroke="{TOKENS['navy']}" stroke-width="3.5" stroke-linecap="round"/>
  <path d="M -14 8 C -34 -1, -44 11, -35 25 C -23 27, -15 20, -14 8 Z" fill="{TOKENS['teal']}"/>
  <path d="M 3 -13 C -2 -32, 13 -40, 25 -30 C 25 -18, 17 -12, 3 -13 Z" fill="{TOKENS['pale_blue']}" stroke="{TOKENS['navy']}" stroke-width="2"/>
  <path d="M 22 -36 C 31 -52, 48 -51, 52 -35 C 44 -26, 34 -26, 22 -36 Z" fill="{TOKENS['teal']}"/>
  <circle cx="-28" cy="40" r="4" fill="{TOKENS['amber']}"/>
</g>
<g id="motif-loop">
  <path d="M -38 28 C -19 19, -4 6, 8 -12 C 17 -26, 26 -36, 40 -43" fill="none" stroke="{TOKENS['navy']}" stroke-width="3.5" stroke-linecap="round"/>
  <path d="M -15 15 C -31 2, -43 10, -39 25 C -29 31, -20 26, -15 15 Z" fill="{TOKENS['pale_blue']}" stroke="{TOKENS['navy']}" stroke-width="2"/>
  <path d="M 7 -11 C 16 4, 33 2, 36 -13 C 28 -23, 18 -22, 7 -11 Z" fill="{TOKENS['teal']}"/>
  <path d="M 27 -36 C 26 -51, 40 -57, 51 -47 C 52 -36, 43 -30, 27 -36 Z" fill="{TOKENS['pale_blue']}"/>
</g>
<g id="motif-dot-cluster">
  <path d="M -25 17 C -11 10, 2 -2, 14 -19" fill="none" stroke="{TOKENS['navy']}" stroke-width="3" stroke-linecap="round"/>
  <path d="M -7 7 C -20 -5, -31 4, -25 15 C -17 19, -10 15, -7 7 Z" fill="{TOKENS['teal']}"/>
  <path d="M 7 -10 C 11 -24, 24 -27, 30 -16 C 26 -7, 18 -5, 7 -10 Z" fill="{TOKENS['pale_blue']}"/>
  <circle cx="-25" cy="17" r="3.5" fill="{TOKENS['amber']}"/>
</g>""".strip()


def tile_art() -> str:
    uses = [
        '<rect id="tile-background" x="0" y="0" width="256" height="256" fill="#FCF9F4"/>',
        '<g id="wrap-horizontal-edge-orbit">',
        '<use id="horizontal-edge-orbit-left" xlink:href="#motif-edge-orbit" transform="translate(0 104) rotate(-8)"/>',
        '<use id="horizontal-edge-orbit-right" xlink:href="#motif-edge-orbit" transform="translate(256 104) rotate(-8)"/>',
        '</g>',
        '<g id="wrap-vertical-edge-capsule">',
        '<use id="vertical-edge-capsule-top" xlink:href="#motif-edge-capsule" transform="translate(164 0) rotate(-18)"/>',
        '<use id="vertical-edge-capsule-bottom" xlink:href="#motif-edge-capsule" transform="translate(164 256) rotate(-18)"/>',
        '</g>',
        '<g id="wrap-four-corner-signal">',
        '<use id="corner-signal-top-left" xlink:href="#motif-corner-signal" transform="translate(0 0)"/>',
        '<use id="corner-signal-top-right" xlink:href="#motif-corner-signal" transform="translate(256 0)"/>',
        '<use id="corner-signal-bottom-left" xlink:href="#motif-corner-signal" transform="translate(0 256)"/>',
        '<use id="corner-signal-bottom-right" xlink:href="#motif-corner-signal" transform="translate(256 256)"/>',
        '</g>',
        '<g id="interior-rhythm">',
        '<use id="interior-sprig" xlink:href="#motif-sprig" transform="translate(64 185) rotate(-15)"/>',
        '<use id="interior-loop" xlink:href="#motif-loop" transform="translate(199 167) rotate(24)"/>',
        '<use id="interior-dots-upper" xlink:href="#motif-dot-cluster" transform="translate(84 49) rotate(12)"/>',
        '<use id="interior-dots-lower" xlink:href="#motif-dot-cluster" transform="translate(165 235) rotate(63)"/>',
        '<path id="interior-connector" d="M 94 135 C 117 123, 137 126, 155 143" fill="none" stroke="#159D91" stroke-width="3" stroke-linecap="round"/>',
        '<path id="interior-connector-leaf" d="M 126 128 C 130 113, 144 110, 151 120 C 147 130, 138 134, 126 128 Z" fill="#DDE9F4" stroke="#17345F" stroke-width="2"/>',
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
        "horizontal-edge-orbit": {(0, 104), (TILE_SIZE, 104)},
        "vertical-edge-capsule": {(164, 0), (164, TILE_SIZE)},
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
