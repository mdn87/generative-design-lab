#!/usr/bin/env python3
"""Generate the EXP-0006 Corporate Utility SVG family deterministically."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from xml.etree import ElementTree

CANVAS = 1254
TOKENS = {
    "canvas": "#FCF9F4",
    "surface": "#FFFFFF",
    "navy": "#123269",
    "teal": "#16A497",
    "amber": "#FFAB16",
    "pale_blue": "#E8F0F9",
    "muted_blue": "#B9CBE1",
    "shadow": "#DCE7F3",
}
GEOMETRY = {
    "card_radius": 56,
    "card_stroke": 7,
    "component_stroke": 7,
    "shadow_offset_x": 14,
    "shadow_offset_y": 16,
    "safe_margin": 72,
}
FORBIDDEN_ELEMENTS = {
    "text",
    "image",
    "linearGradient",
    "radialGradient",
    "filter",
    "script",
    "foreignObject",
    "mask",
    "pattern",
}
OUTPUT_DIR = Path(__file__).resolve().parents[1] / "output"


def attrs(**values: object) -> str:
    return " ".join(f'{key.replace("_", "-")}="{value}"' for key, value in values.items())


def rect(x: int, y: int, width: int, height: int, *, fill: str, radius: int = 0,
         stroke: str | None = None, stroke_width: int | None = None, element_id: str | None = None) -> str:
    values: dict[str, object] = {"x": x, "y": y, "width": width, "height": height, "fill": fill}
    if radius:
        values.update({"rx": radius, "ry": radius})
    if stroke:
        values.update({"stroke": stroke, "stroke_width": stroke_width or GEOMETRY["component_stroke"]})
    if element_id:
        values["id"] = element_id
    return f"<rect {attrs(**values)}/>"


def circle(cx: int, cy: int, radius: int, *, fill: str, stroke: str | None = None,
           stroke_width: int | None = None, element_id: str | None = None) -> str:
    values: dict[str, object] = {"cx": cx, "cy": cy, "r": radius, "fill": fill}
    if stroke:
        values.update({"stroke": stroke, "stroke_width": stroke_width or GEOMETRY["component_stroke"]})
    if element_id:
        values["id"] = element_id
    return f"<circle {attrs(**values)}/>"


def path(d: str, *, stroke: str, stroke_width: int, fill: str = "none",
         linecap: str = "round", linejoin: str = "round", element_id: str | None = None,
         dasharray: str | None = None) -> str:
    values: dict[str, object] = {
        "d": d,
        "fill": fill,
        "stroke": stroke,
        "stroke_width": stroke_width,
        "stroke_linecap": linecap,
        "stroke_linejoin": linejoin,
    }
    if element_id:
        values["id"] = element_id
    if dasharray:
        values["stroke_dasharray"] = dasharray
    return f"<path {attrs(**values)}/>"


def group(element_id: str, *children: str) -> str:
    return f'<g id="{element_id}">\n' + "\n".join(children) + "\n</g>"


def card_shell(element_id: str, x: int, y: int, width: int, height: int) -> str:
    return group(
        element_id,
        rect(
            x + GEOMETRY["shadow_offset_x"],
            y + GEOMETRY["shadow_offset_y"],
            width,
            height,
            fill=TOKENS["shadow"],
            radius=GEOMETRY["card_radius"],
            element_id=f"{element_id}-shadow",
        ),
        rect(
            x,
            y,
            width,
            height,
            fill=TOKENS["surface"],
            radius=GEOMETRY["card_radius"],
            stroke=TOKENS["navy"],
            stroke_width=GEOMETRY["card_stroke"],
            element_id=f"{element_id}-surface",
        ),
    )


def check_mark(cx: int, cy: int, scale: int = 1) -> str:
    return path(
        f"M {cx - 24 * scale} {cy} L {cx - 5 * scale} {cy + 19 * scale} "
        f"L {cx + 30 * scale} {cy - 25 * scale}",
        stroke=TOKENS["surface"],
        stroke_width=12 * scale,
        element_id=f"check-{cx}-{cy}",
    )


def attention_mark(cx: int, cy: int) -> str:
    return group(
        f"attention-mark-{cx}-{cy}",
        path(f"M {cx} {cy - 30} L {cx} {cy + 10}", stroke=TOKENS["surface"], stroke_width=12),
        circle(cx, cy + 34, 7, fill=TOKENS["surface"]),
    )


def status_ring(cx: int, cy: int, state: str) -> str:
    color = TOKENS["teal"] if state == "success" else TOKENS["amber"]
    mark = check_mark(cx, cy) if state == "success" else attention_mark(cx, cy)
    return group(
        f"status-{state}-{cx}-{cy}",
        circle(cx, cy, 64, fill=color),
        circle(cx, cy, 42, fill=TOKENS["surface"]),
        circle(cx, cy, 36, fill=color),
        mark,
    )


def placeholder_bars(x: int, y: int, state: str) -> str:
    color = TOKENS["teal"] if state == "success" else TOKENS["amber"]
    return group(
        f"placeholder-bars-{x}-{y}",
        rect(x, y, 195, 20, fill=color, radius=10),
        rect(x, y + 49, 160, 16, fill=TOKENS["muted_blue"], radius=8),
        circle(x + 11, y + 93, 10, fill=TOKENS["muted_blue"]),
        rect(x + 35, y + 85, 92, 16, fill=TOKENS["muted_blue"], radius=8),
    )


def state_track(x: int, y: int, state: str) -> str:
    color = TOKENS["teal"] if state == "success" else TOKENS["amber"]
    nodes = []
    for index in range(3):
        cy = y + index * 43
        nodes.append(circle(x, cy, 13, fill=color if (state == "success" or index == 0) else TOKENS["pale_blue"],
                            stroke=TOKENS["navy"], stroke_width=5))
        if index < 2:
            nodes.append(path(f"M {x} {cy + 13} L {x} {cy + 30}", stroke=TOKENS["navy"], stroke_width=5))
    return group(
        f"state-track-{x}-{y}",
        rect(x - 43, y - 35, 86, 118, fill=TOKENS["pale_blue"], radius=22),
        *nodes,
    )


def status_card(element_id: str, x: int, y: int, width: int, height: int, state: str) -> str:
    cy = y + height // 2
    return group(
        element_id,
        card_shell(f"{element_id}-shell", x, y, width, height),
        status_ring(x + 96, cy, state),
        placeholder_bars(x + 190, y + 52, state),
        state_track(x + width - 72, y + 58, state),
    )


def abstract_team_node(element_id: str, cx: int, cy: int) -> str:
    """A shared team badge: two independent sources converge on one destination."""
    convergence_glyph = group(
        f"{element_id}-convergence-glyph",
        path(
            f"M {cx - 15} {cy - 23} C {cx} {cy - 23} {cx + 2} {cy - 7} {cx + 13} {cy - 4}",
            stroke=TOKENS["navy"],
            stroke_width=6,
            element_id=f"{element_id}-connector-upper",
        ),
        path(
            f"M {cx - 15} {cy + 23} C {cx} {cy + 23} {cx + 2} {cy + 7} {cx + 13} {cy + 4}",
            stroke=TOKENS["navy"],
            stroke_width=6,
            element_id=f"{element_id}-connector-lower",
        ),
        circle(
            cx - 27,
            cy - 23,
            12,
            fill=TOKENS["teal"],
            element_id=f"{element_id}-source-upper",
        ),
        circle(
            cx - 27,
            cy + 23,
            12,
            fill=TOKENS["teal"],
            element_id=f"{element_id}-source-lower",
        ),
        circle(
            cx + 29,
            cy,
            17,
            fill=TOKENS["surface"],
            stroke=TOKENS["teal"],
            stroke_width=7,
            element_id=f"{element_id}-destination",
        ),
    )
    return group(
        element_id,
        circle(cx + 12, cy + 14, 76, fill=TOKENS["shadow"], element_id=f"{element_id}-shadow"),
        circle(
            cx,
            cy,
            76,
            fill=TOKENS["surface"],
            stroke=TOKENS["navy"],
            stroke_width=7,
            element_id=f"{element_id}-surface",
        ),
        convergence_glyph,
    )


def svg_document(title: str, description: str, body: str) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{CANVAS}" height="{CANVAS}" '
        f'viewBox="0 0 {CANVAS} {CANVAS}" role="img" aria-labelledby="title desc">\n'
        f"<title id=\"title\">{title}</title>\n"
        f"<desc id=\"desc\">{description}</desc>\n"
        f'<g id="canvas">{rect(0, 0, CANVAS, CANVAS, fill=TOKENS["canvas"])}</g>\n'
        f"{body}\n"
        "</svg>\n"
    )


def service_health_svg() -> str:
    pulse = group(
        "central-pulse",
        circle(627 + 12, 438 + 14, 126, fill=TOKENS["shadow"]),
        circle(627, 438, 126, fill=TOKENS["pale_blue"], stroke=TOKENS["navy"], stroke_width=7),
        path("M 492 438 L 558 438 L 579 405 L 608 476 L 642 358 L 674 492 L 705 414 L 726 438 L 762 438",
             stroke=TOKENS["navy"], stroke_width=10, element_id="pulse-signal"),
    )
    body = group(
        "service-health-asset",
        status_card("service-card-top", 310, 70, 634, 190, "success"),
        path("M 627 260 L 627 312", stroke=TOKENS["navy"], stroke_width=7, element_id="top-connector"),
        pulse,
        path("M 627 564 L 627 624", stroke=TOKENS["navy"], stroke_width=7, element_id="middle-connector"),
        status_card("service-card-attention", 310, 624, 634, 190, "attention"),
        path("M 627 814 L 627 868", stroke=TOKENS["navy"], stroke_width=7, element_id="bottom-connector"),
        status_card("service-card-bottom", 310, 868, 634, 190, "success"),
    )
    return svg_document(
        "Northstar Relay service health illustration",
        "Three system status cards connected through a central pulse, with two success states and one attention state.",
        body,
    )


def coordinated_response_svg() -> str:
    connectors = group(
        "team-connectors",
        path(
            "M 248 590 C 400 590 520 632 682 650",
            stroke=TOKENS["navy"],
            stroke_width=6,
            dasharray="5 16",
            element_id="team-connector-left",
        ),
        path(
            "M 1006 460 C 900 472 824 565 716 640",
            stroke=TOKENS["navy"],
            stroke_width=6,
            dasharray="5 16",
            element_id="team-connector-upper-right",
        ),
        path(
            "M 1006 720 C 900 720 824 674 716 658",
            stroke=TOKENS["navy"],
            stroke_width=6,
            dasharray="5 16",
            element_id="team-connector-lower-right",
        ),
    )
    transition = group(
        "resolution-transition",
        path(
            "M 627 322 C 627 430 770 492 700 650 C 650 764 627 826 627 932",
            stroke=TOKENS["pale_blue"],
            stroke_width=25,
            element_id="resolution-flow-underlay",
        ),
        path(
            "M 627 322 C 627 430 770 492 700 650 C 650 764 627 826 627 932",
            stroke=TOKENS["navy"],
            stroke_width=9,
            element_id="resolution-flow",
        ),
        circle(627, 322, 14, fill=TOKENS["teal"], element_id="attention-flow-terminal"),
        circle(
            700,
            650,
            20,
            fill=TOKENS["surface"],
            stroke=TOKENS["teal"],
            stroke_width=8,
            element_id="team-handoff-terminal",
        ),
        path(
            "M 601 902 L 627 932 L 653 902",
            stroke=TOKENS["navy"],
            stroke_width=9,
            element_id="resolution-arrow",
        ),
    )
    body = group(
        "coordinated-response-asset",
        status_card("response-card-attention", 302, 92, 650, 230, "attention"),
        connectors,
        transition,
        abstract_team_node("team-node-left", 172, 590),
        abstract_team_node("team-node-upper-right", 1082, 460),
        abstract_team_node("team-node-lower-right", 1082, 720),
        status_card("response-card-success", 302, 932, 650, 230, "success"),
    )
    return svg_document(
        "Northstar Relay coordinated response illustration",
        "An attention workflow connects three abstract team nodes and resolves through a directional path into a success workflow.",
        body,
    )


def validate_svg(svg_text: str) -> dict[str, object]:
    root = ElementTree.fromstring(svg_text)
    element_counts: dict[str, int] = {}
    forbidden_found: list[str] = []
    external_references: list[str] = []
    for node in root.iter():
        local_name = node.tag.rsplit("}", 1)[-1]
        element_counts[local_name] = element_counts.get(local_name, 0) + 1
        if local_name in FORBIDDEN_ELEMENTS:
            forbidden_found.append(local_name)
        for name, value in node.attrib.items():
            if name.rsplit("}", 1)[-1] in {"href", "src"} and not value.startswith("#"):
                external_references.append(value)
    if forbidden_found or external_references:
        raise ValueError(f"Forbidden SVG content: elements={forbidden_found}, refs={external_references}")
    return {
        "element_counts": dict(sorted(element_counts.items())),
        "forbidden_elements_found": forbidden_found,
        "external_references_found": external_references,
    }


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def main() -> int:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    assets = {
        "service-health.svg": service_health_svg(),
        "coordinated-response.svg": coordinated_response_svg(),
    }
    validations: dict[str, object] = {}
    for filename, svg_text in assets.items():
        validations[filename] = validate_svg(svg_text)
        (OUTPUT_DIR / filename).write_text(svg_text, encoding="utf-8", newline="\n")

    manifest = {
        "schema_version": "1.0.0",
        "generator": "native/generate_assets.py",
        "canvas": {"width": CANVAS, "height": CANVAS, "view_box": [0, 0, CANVAS, CANVAS]},
        "tokens": TOKENS,
        "geometry": GEOMETRY,
        "components": [
            "card_shell",
            "status_ring",
            "placeholder_bars",
            "state_track",
            "status_card",
            "abstract_team_node",
        ],
        "assets": {filename: {"sha256": sha256_text(svg_text)} for filename, svg_text in assets.items()},
        "constraints": {
            "solid_fills_only": True,
            "visible_text": False,
            "people": False,
            "embedded_rasters": False,
            "external_resources": False,
        },
        "validation": validations,
    }
    (OUTPUT_DIR / "component-manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"Generated {len(assets)} SVG assets and component-manifest.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
