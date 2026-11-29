"""Find painted motif area that disappears where an SVG tile is clipped.

Run after the blind judgment. This diagnostic applies to the EXP-0007 tile
structure and its fixed palette. It detects opaque ink opposite bare paper.
"""
import argparse
import copy
import io
import json
import subprocess
from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np
from PIL import Image

SVG = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG)
ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")
TILE = 256
PAD = 64
SCALE = 4
PAPER = np.array([252, 249, 244])


def node_with_id(root, name):
    return next(n for n in root.iter() if n.get("id") == name)


def expanded_render(root):
    doc = copy.deepcopy(root)
    art = node_with_id(doc, "tile-art")
    art.remove(node_with_id(art, "tile-background"))
    side = TILE + PAD * 2
    doc.set("viewBox", f"{-PAD} {-PAD} {side} {side}")
    doc.set("width", str(side * SCALE))
    doc.set("height", str(side * SCALE))
    process = subprocess.run(["magick", "-background", "none", "svg:-", "-depth", "8", "PNG32:-"],
                             input=ET.tostring(doc), check=True, capture_output=True)
    with Image.open(io.BytesIO(process.stdout)) as img:
        return np.array(img.convert("RGBA"))


def find_missing(tile, painted):
    pad = PAD * SCALE
    period = TILE * SCALE
    ry, rx = np.indices(painted.shape[:2])
    x, y = rx - pad, ry - pad
    outside = (x < 0) | (y < 0) | (x >= period) | (y >= period)
    ink = (painted[:, :, 3] >= 240) & (np.max(np.abs(painted[:, :, :3].astype(np.int16) - PAPER), axis=2) >= 18)
    ay, ax = np.where(ink & outside)
    ny, nx = y[ay, ax] % period + pad, x[ay, ax] % period + pad
    counterpart = tile[ny, nx]
    bare = (counterpart[:, 3] <= 4) | (np.max(np.abs(counterpart[:, :3].astype(np.int16) - PAPER), axis=1) <= 3)
    xx, yy = x[ay[bare], ax[bare]], y[ay[bare], ax[bare]]
    if not len(xx):
        return {"unmatched_subpixels": 0, "outside_tile_bounds": None, "sides": []}
    sides = [name for name, hit in [("left", np.any(xx < 0)), ("right", np.any(xx >= period)),
                                     ("top", np.any(yy < 0)), ("bottom", np.any(yy >= period))] if hit]
    return {"unmatched_subpixels": len(xx), "outside_tile_bounds": [float(xx.min()/SCALE), float(yy.min()/SCALE),
            float((xx.max()+1)/SCALE), float((yy.max()+1)/SCALE)], "sides": sides}


def inspect(path):
    root = ET.parse(path).getroot()
    full = expanded_render(root)
    totals = find_missing(full, full)
    interior = node_with_id(root, "interior-rhythm")
    culprits = {}
    if totals["unmatched_subpixels"]:
        for node in interior:
            one = copy.deepcopy(root)
            art = node_with_id(one, "tile-art")
            interior_copy = node_with_id(art, "interior-rhythm")
            for group in list(art):
                if group.get("id") not in {"tile-background", "interior-rhythm"}:
                    art.remove(group)
            for child in list(interior_copy):
                if child.get("id") != node.get("id"):
                    interior_copy.remove(child)
            result = find_missing(full, expanded_render(one))
            if result["unmatched_subpixels"]:
                culprits[node.get("id")] = result
    return {"analysis_scale": SCALE, "padding_in_tile_units": PAD, "unmatched_ink": totals,
            "interior_elements_with_unmatched_ink": culprits}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tile", type=Path)
    parser.add_argument("receipt", type=Path)
    args = parser.parse_args()
    result = inspect(args.tile)
    args.receipt.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(result))
