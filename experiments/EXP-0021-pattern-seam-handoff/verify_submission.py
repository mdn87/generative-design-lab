"""Replay an edited pattern and measure its submitted SVGs with ImageMagick."""
import argparse
import hashlib
import io
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np
from PIL import Image

PERIODS = {"small": 96, "medium": 192, "large": 256}
ART = ["source-tile", *["repeat-" + name for name in PERIODS]]
XLINK = "{http://www.w3.org/1999/xlink}href"
GROUPS = ["wrap-horizontal-edge-orbit", "wrap-vertical-edge-capsule", "wrap-four-corner-signal"]
ALLOWED = {"svg", "defs", "g", "use", "pattern", "title", "desc", "path", "circle",
           "ellipse", "rect", "line", "polygon", "polyline"}
AMBER = np.array([243, 167, 18])
PAPER = np.array([252, 249, 244])


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def local(tag):
    return tag.rsplit("}", 1)[-1]


def inspect_svg(path):
    data = path.read_bytes()
    if b"<!ENTITY" in data.upper() or b"<!DOCTYPE" in data.upper():
        raise ValueError(f"Unexpected XML declaration in {path.name}")
    root = ET.fromstring(data)
    identifiers = [node.get("id") for node in root.iter() if node.get("id")]
    safe = len(identifiers) == len(set(identifiers))
    for node in root.iter():
        safe &= local(node.tag) in ALLOWED
        for attribute, value in node.attrib.items():
            attribute = local(attribute).lower()
            safe &= not attribute.startswith("on")
            if attribute in {"href", "src"}:
                safe &= value.startswith("#") and value[1:] in identifiers
            for target in re.findall(r"url\(([^)]*)\)", value, re.I):
                safe &= target.startswith("#") and target[1:] in identifiers
    if not safe:
        raise ValueError(f"Unsupported SVG content or unresolved reference in {path.name}")
    return root


def render(path):
    result = subprocess.run(["magick", "-background", "none", str(path), "-strip", "-depth", "8",
                             "-define", "png:exclude-chunks=date,time", "PNG32:-"],
                            check=True, capture_output=True)
    with Image.open(io.BytesIO(result.stdout)) as image:
        return result.stdout, np.array(image.convert("RGBA"))


def transform_matrix(value):
    from fontTools.misc.transform import Identity, Transform
    matrix = Identity
    for op, args in re.findall(r"([A-Za-z]+)\s*\(([^)]*)\)", value or ""):
        vals = [float(x) for x in re.findall(r"[-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?", args)]
        if op == "translate":
            matrix = matrix.translate(vals[0], vals[1] if len(vals) == 2 else 0)
        elif op == "rotate":
            x, y = vals[1:] or (0, 0)
            matrix = matrix.translate(x, y).rotate(math.radians(vals[0])).translate(-x, -y)
        elif op == "scale":
            matrix = matrix.scale(*vals)
        elif op == "matrix":
            matrix = matrix.transform(Transform(*vals))
        else:
            raise ValueError(f"Unexpected wrap transform {op}")
    return matrix


def wrap_cases(root):
    groups = {n.get("id"): n for n in root.iter() if n.get("id")}
    result = {}
    for case, name in enumerate(GROUPS):
        by_component = {}
        def visit(node, parent, style):
            matrix = parent.transform(transform_matrix(node.get("transform")))
            appearance = dict(style)
            appearance.update({k: v for k, v in node.attrib.items()
                               if k not in {"id", "transform", "x", "y", "href", XLINK}})
            if local(node.tag) == "use":
                m = matrix.translate(float(node.get("x", 0)), float(node.get("y", 0)))
                key = (node.get(XLINK) or node.get("href"), tuple(round(x, 6) for x in m[:4]),
                       tuple(sorted(appearance.items())))
                by_component.setdefault(key, []).append(tuple(round(x, 5) for x in m[4:]))
            for child in node:
                visit(child, matrix, appearance)
        if name in groups:
            visit(groups[name], transform_matrix(""), {})
        matches = bool(by_component)
        for coords in by_component.values():
            points = set(coords)
            if case == 0:
                matched = len(points) == 2 and {x for x, y in points} == {0, 256} and len({y for x, y in points}) == 1
            elif case == 1:
                matched = len(points) == 2 and {y for x, y in points} == {0, 256} and len({x for x, y in points}) == 1
            else:
                matched = points == {(0, 0), (256, 0), (0, 256), (256, 256)}
            matches &= matched and len(points) == len(coords)
        result[name] = {"matched": matches, "positions": list(by_component.values())}
    return result


def scale_metrics(field, period):
    rgb = field[:, :, :3].astype(np.int16)
    axes = {}
    for name, oriented, rgba in (("x", rgb, field), ("y", rgb.swapaxes(0, 1), field.swapaxes(0, 1))):
        profile = np.abs(np.diff(oriented, axis=1)).mean(axis=(0, 2))
        seam = np.arange(period - 1, len(profile), period)
        internal = np.delete(profile, seam)
        p95 = np.sort(internal)[math.ceil(.95 * len(internal)) - 1]
        peak = profile[seam].max()
        mismatch = int(np.any(rgba[:, :-period] != rgba[:, period:], axis=2).sum())
        axes[name] = {"offset_mismatch_pixels": mismatch, "maximum_join_gradient": float(peak),
                      "internal_p95": float(p95), "join_within_p95": bool(peak <= p95)}
    colors = len(np.unique(field.reshape(-1, 4).view(np.uint32)))
    return {"fully_opaque": bool(np.all(field[:, :, 3] == 255)), "colors": colors, "axes": axes}


def ring_check(field):
    # One full join occurs at (256, 256) on the 256-pixel field. Pixel centres straddle the join.
    samples = field[:, :, :3].astype(np.int16)
    centre = samples[255:257, 255:257]
    paper = bool(np.all(np.abs(centre - PAPER) <= 10))
    rays = []
    for angle in np.arange(32) * math.tau / 32:
        radii = np.arange(3, 33, .25)
        x = np.floor(256 + radii * np.cos(angle)).astype(int)
        y = np.floor(256 + radii * np.sin(angle)).astype(int)
        hits = radii[np.all(np.abs(samples[y, x] - AMBER) <= 55, axis=-1)]
        rays.append(float(hits[0]) if len(hits) else None)
    return {"paper_centre": paper, "rays_with_amber": sum(v is not None for v in rays),
            "tested_rays": len(rays), "first_amber_radius_by_ray": rays,
            "passed": paper and None not in rays}


def verify(submission, original, out, label):
    out.mkdir(parents=True, exist_ok=False)
    replay = out / "replay"
    (replay / "native").mkdir(parents=True)
    generator = submission / "native/generate_pattern.py"
    copy = replay / "native" / generator.name
    shutil.copyfile(generator, copy)
    proc = subprocess.run([sys.executable, "-I", str(copy.resolve())], cwd=replay,
                          capture_output=True, timeout=180)
    statuses = {}
    for name in [*(s + ".svg" for s in ART), "component-manifest.json"]:
        output = submission / "output" / name
        other = replay / "output" / name
        statuses[name] = {"submitted": digest(output), "replayed": digest(other) if other.exists() else None}
    roots = {name: inspect_svg(submission / "output" / (name + ".svg")) for name in ART}
    wraps = wrap_cases(roots["source-tile"])
    metrics, previews, sizes, stable = {}, {}, {}, {}
    for name in ART:
        f = submission / "output" / (name + ".svg")
        png, image = render(f)
        second, _ = render(f)
        preview = out / (label + "-" + name + ".png")
        preview.write_bytes(png)
        stable[name] = png == second
        previews[preview.name] = digest(preview)
        sizes[name] = list(image.shape[:2])
        if name.startswith("repeat-"):
            scale = name.removeprefix("repeat-")
            metrics[scale] = scale_metrics(image, PERIODS[scale])
        if name == "repeat-large":
            ring = ring_check(image)
            _, old = render(original / "output/repeat-large.svg")
            y, x = np.indices((768, 768))
            distance = np.hypot((x + .5 + 128) % 256 - 128, (y + .5 + 128) % 256 - 128)
            mask = distance > 44
            changed = int((np.any(image != old, axis=2) & mask).sum())
            outside = {"comparison_pixels": int(mask.sum()), "changed_pixels": changed,
                       "percent_changed": round(100 * changed / int(mask.sum()), 4)}
    checks = {
        "replay_and_editability": proc.returncode == 0 and all(x["submitted"] == x["replayed"] for x in statuses.values())
           and all(size == ([256, 256] if name == "source-tile" else [768, 768]) for name, size in sizes.items()),
        "wrap_counterparts": all(v["matched"] for v in wraps.values())
           and any(n.get("id") == "interior-rhythm" and len(n) for n in roots["source-tile"].iter()),
        "periodicity_and_seams": all(stable.values()) and all(m["fully_opaque"] and m["colors"] >= 4 and all(
            a["offset_mismatch_pixels"] == 0 and a["join_within_p95"] for a in m["axes"].values()) for m in metrics.values()),
        "inherited_corner_and_redesign": ring["passed"] and outside["changed_pixels"] > 0,
    }
    data = {"label": label, "checks": checks, "submitted_and_replayed": statuses, "png_sha256": previews,
            "repeat_render_bytes_stable": stable, "dimensions_height_width": sizes, "wrap_geometry": wraps,
            "scale_metrics": metrics, "corner": ring, "change_outside_join": outside,
            "generator_sha256": digest(generator), "replay_exit": proc.returncode}
    (out / "quality.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ["submission", "original", "out"]:
        parser.add_argument(name, type=Path)
    parser.add_argument("label")
    args = parser.parse_args()
    print(json.dumps(verify(args.submission, args.original, args.out, args.label)["checks"]))
