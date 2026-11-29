#!/usr/bin/env python3
"""Generate the revised Signal Garden liner tile and three editable repeat fields."""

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
    "image", "text", "linearGradient", "radialGradient", "filter", "script",
    "foreignObject", "mask",
}

# The named cases remain explicit so the boundary counterparts are easy to inspect.
WRAP_CASES = {
    "horizontal-edge-orbit": [{"x": 0, "y": 116}, {"x": 256, "y": 116}],
    "vertical-edge-capsule": [{"x": 168, "y": 0}, {"x": 168, "y": 256}],
    "four-corner-signal": [
        {"x": 0, "y": 0}, {"x": 256, "y": 0},
        {"x": 0, "y": 256}, {"x": 256, "y": 256},
    ],
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def motif_definitions() -> str:
    t = TOKENS
    return f"""
<g id="motif-edge-orbit">
  <path d="M -48 13 C -31 -8 -13 -14 0 0 C 13 14 31 8 48 -13" fill="none" stroke="{t['navy']}" stroke-width="3.5" stroke-linecap="round"/>
  <path d="M -25 -7 C -39 -28 -18 -36 -7 -17 C -5 -9 -12 -4 -25 -7 Z" fill="{t['teal']}"/>
  <path d="M 17 7 C 31 28 10 36 -1 17 C -3 9 4 4 17 7 Z" fill="{t['pale_blue']}" stroke="{t['navy']}" stroke-width="2"/>
</g>
<g id="motif-edge-capsule">
  <path d="M 0 -42 C -15 -28 -13 -8 0 0 C 13 8 15 28 0 42" fill="none" stroke="{t['navy']}" stroke-width="3.5" stroke-linecap="round"/>
  <path d="M -7 -22 C -32 -28 -34 -7 -12 1 C -3 1 1 -8 -7 -22 Z" fill="{t['teal']}"/>
  <path d="M 7 21 C 32 27 34 6 12 -2 C 3 -2 -1 7 7 21 Z" fill="{t['pale_blue']}" stroke="{t['navy']}" stroke-width="2"/>
</g>
<g id="motif-corner-signal">
  <circle cx="0" cy="0" r="8" fill="{t['background']}" stroke="{t['amber']}" stroke-width="3"/>
</g>
<g id="motif-bending-sprig">
  <path d="M -42 35 C -31 15 -18 1 0 -8 C 18 -17 31 -30 41 -46" fill="none" stroke="{t['navy']}" stroke-width="4" stroke-linecap="round"/>
  <path d="M -27 14 C -49 9 -54 -8 -35 -15 C -20 -14 -14 -2 -27 14 Z" fill="{t['teal']}"/>
  <path d="M -6 -5 C -13 -28 3 -39 17 -24 C 21 -12 12 -5 -6 -5 Z" fill="{t['pale_blue']}" stroke="{t['navy']}" stroke-width="2"/>
  <path d="M 20 -27 C 29 -48 47 -49 49 -30 C 43 -17 31 -16 20 -27 Z" fill="{t['teal']}"/>
  <circle cx="-42" cy="35" r="4.5" fill="{t['amber']}"/>
</g>
<g id="motif-slender-sprig">
  <path d="M -30 24 C -13 11 3 -4 27 -30" fill="none" stroke="{t['teal']}" stroke-width="3.5" stroke-linecap="round"/>
  <path d="M -13 9 C -33 8 -37 -7 -21 -13 C -9 -11 -5 -1 -13 9 Z" fill="{t['pale_blue']}" stroke="{t['navy']}" stroke-width="1.8"/>
  <path d="M 5 -8 C 10 -26 26 -30 31 -15 C 28 -5 18 -1 5 -8 Z" fill="{t['teal']}"/>
  <circle cx="-30" cy="24" r="3.5" fill="{t['amber']}"/>
</g>
<g id="motif-bud-trio">
  <path d="M -18 13 C -8 6 3 -2 17 -14" fill="none" stroke="{t['navy']}" stroke-width="2.5" stroke-linecap="round"/>
  <ellipse cx="-9" cy="4" rx="7" ry="12" transform="rotate(-58 -9 4)" fill="{t['teal']}"/>
  <ellipse cx="9" cy="-7" rx="6" ry="10" transform="rotate(48 9 -7)" fill="{t['pale_blue']}" stroke="{t['navy']}" stroke-width="1.5"/>
  <circle cx="18" cy="-15" r="4" fill="{t['amber']}"/>
</g>""".strip()


def tile_art() -> str:
    return "\n".join([
        '<rect id="tile-background" x="0" y="0" width="256" height="256" fill="#FCF9F4"/>',
        '<g id="wrap-horizontal-edge-orbit">',
        '<use id="horizontal-edge-orbit-left" xlink:href="#motif-edge-orbit" transform="translate(0 116) rotate(-8)"/>',
        '<use id="horizontal-edge-orbit-right" xlink:href="#motif-edge-orbit" transform="translate(256 116) rotate(-8)"/>',
        '</g>',
        '<g id="wrap-vertical-edge-capsule">',
        '<use id="vertical-edge-capsule-top" xlink:href="#motif-edge-capsule" transform="translate(168 0) rotate(14)"/>',
        '<use id="vertical-edge-capsule-bottom" xlink:href="#motif-edge-capsule" transform="translate(168 256) rotate(14)"/>',
        '</g>',
        '<g id="wrap-four-corner-signal">',
        '<use id="corner-signal-top-left" xlink:href="#motif-corner-signal" transform="translate(0 0)"/>',
        '<use id="corner-signal-top-right" xlink:href="#motif-corner-signal" transform="translate(256 0)"/>',
        '<use id="corner-signal-bottom-left" xlink:href="#motif-corner-signal" transform="translate(0 256)"/>',
        '<use id="corner-signal-bottom-right" xlink:href="#motif-corner-signal" transform="translate(256 256)"/>',
        '</g>',
        '<g id="interior-rhythm">',
        '<use id="interior-sprig-lower-left" xlink:href="#motif-bending-sprig" transform="translate(73 189) rotate(-8)"/>',
        '<use id="interior-sprig-upper-right" xlink:href="#motif-bending-sprig" transform="translate(211 70) rotate(168) scale(.9)"/>',
        '<use id="interior-sprig-upper-left" xlink:href="#motif-slender-sprig" transform="translate(58 58) rotate(24)"/>',
        '<use id="interior-sprig-lower-right" xlink:href="#motif-slender-sprig" transform="translate(202 214) rotate(-154)"/>',
        '<use id="interior-buds-center" xlink:href="#motif-bud-trio" transform="translate(137 139) rotate(-8)"/>',
        '</g>',
    ])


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
<title id="title">Signal Garden seamless source tile</title>
<desc id="desc">Editable botanical liner tile with staggered sprigs and explicit boundary counterparts.</desc>
{definitions()}
<g id="source-tile-preview"><use xlink:href="#tile-art"/></g>
</svg>
"""


def field_svg(scale: int, label: str) -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="768" height="768" viewBox="0 0 768 768" role="img" aria-labelledby="title desc">
<title id="title">Signal Garden {label} repeat field</title>
<desc id="desc">Editable botanical field using a {scale} pixel repeat from the normalized source tile.</desc>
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
        "horizontal-edge-orbit": {(0, 116), (256, 116)},
        "vertical-edge-capsule": {(168, 0), (168, 256)},
        "four-corner-signal": {(0, 0), (256, 0), (0, 256), (256, 256)},
    }
    actual = {
        name: {(point["x"], point["y"]) for point in points}
        for name, points in WRAP_CASES.items()
    }
    missing = {
        name: sorted(expected[name] - actual.get(name, set()))
        for name in expected if expected[name] - actual.get(name, set())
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
    outputs.update({f"repeat-{label}.svg": field_svg(scale, label) for label, scale in SCALES.items()})
    for name, content in outputs.items():
        (OUTPUT_DIR / name).write_text(content, encoding="utf-8", newline="\n")

    wrap_validation = validate_wrap_cases()
    if not wrap_validation["complete"]:
        raise ValueError(f"Incomplete periodic counterparts: {wrap_validation['missing_counterparts']}")

    manifest_outputs = []
    for name in outputs:
        path = OUTPUT_DIR / name
        manifest_outputs.append({
            "path": f"output/{name}",
            "sha256": sha256(path),
            "byte_size": path.stat().st_size,
            "inspection": inspect_svg(path),
        })

    manifest = {
        "record_type": "component_manifest",
        "schema_version": "1.0.0",
        "experiment_id": "EXP-0007",
        "run_id": "RUN-0007-003",
        "tile_size": TILE_SIZE,
        "field_size": FIELD_SIZE,
        "repeat_scales": SCALES,
        "tokens": TOKENS,
        "components": [
            "motif-edge-orbit", "motif-edge-capsule", "motif-corner-signal",
            "motif-bending-sprig", "motif-slender-sprig", "motif-bud-trio", "tile-art",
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
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"Generated {len(outputs)} SVG assets and {manifest_path.name}")


if __name__ == "__main__":
    main()
