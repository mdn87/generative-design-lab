"""Measure deposited OrcaSlicer toolpaths for the EXP-0028 slice diagnosis."""

import argparse
import gzip
import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

from blender_verify import MODEL_FEATURES, read_gcode

WALL = {"outer wall", "overhang wall", "external perimeter"}
SUPPORT = {
    "support",
    "support interface",
    "support material",
    "support material interface",
    "support transition",
    "support base",
    "support roof",
    "support floor",
}
WORDS = re.compile(r"([A-Z])\s*([-+]?(?:\d*\.\d+|\d+\.?\d*))", re.IGNORECASE)


@dataclass
class Line:
    role: str
    points_mm: list
    runs: list = field(default_factory=list)

    def append(self, end, feature, width):
        if not self.runs or self.runs[-1][1:] != [feature, width]:
            self.runs.append([len(self.points_mm) - 1, feature, width])
        self.points_mm.append(end)

    def beads(self):
        run = 0
        for i, (start, end) in enumerate(zip(self.points_mm, self.points_mm[1:])):
            if run + 1 < len(self.runs) and self.runs[run + 1][0] == i:
                run += 1
            yield (start, end, self.runs[run][2] / 2)


def extract(text):
    """Read labelled, linear, single-object Orca paths. Width tags persist across moves."""
    layers, heights, settings, objects = {}, {}, {}, set()
    xy, e = (0.0, 0.0), 0.0
    relative_xy = relative_e = active = wiping = in_config = False
    z = width = previous = None
    feature = ""
    for raw in text.splitlines():
        row, _, comment = raw.partition(";")
        row, comment = row.strip(), comment.strip()
        if not row:
            if comment == "CONFIG_BLOCK_START":
                in_config = True
            elif comment == "CONFIG_BLOCK_END":
                in_config = False
            elif in_config and "=" in comment:
                key, value = comment.split("=", 1)
                settings[key.strip()] = value.strip()
            elif comment.startswith("Z:"):
                z = float(comment[2:])
                previous = None
            elif comment.startswith("HEIGHT:") and z is not None:
                heights.setdefault(z, float(comment[7:]))
            elif comment.startswith("WIDTH:"):
                width = float(comment[6:])
            elif comment.startswith(("TYPE:", "FEATURE:")):
                feature = comment.split(":", 1)[1].strip().lower()
            elif comment.startswith("WIPE_"):
                wiping = comment.startswith("WIPE_START")
                previous = None
            elif comment.startswith("printing object "):
                active = True
            elif comment.startswith("stop printing object "):
                active = False
                previous = None
            continue
        parts = row.split(maxsplit=1)
        cmd = parts[0].upper()
        args = parts[1] if len(parts) > 1 else ""
        if cmd == "EXCLUDE_OBJECT_START":
            objects.add(args)
            active = True
        elif cmd == "EXCLUDE_OBJECT_END":
            active = False
            previous = None
        elif cmd in ("G90", "G91"):
            relative_xy = cmd == "G91"
        elif cmd in ("M82", "M83"):
            relative_e = cmd == "M83"
        elif cmd in ("G2", "G3", "G02", "G03", "G5", "G20") or re.match(r"N\d+", cmd):
            raise ValueError(f"Unverified G-code encoding for deposition measurement: {cmd}")
        elif cmd in ("G0", "G1", "G00", "G01", "G92", "G28"):
            p = {k.upper(): float(v) for k, v in WORDS.findall(args)}
            if cmd == "G92":
                xy = (p.get("X", xy[0]), p.get("Y", xy[1]))
                e = p.get("E", e)
                continue
            if cmd == "G28":
                axes = set(args.upper().split()) or {"X", "Y", "Z"}
                xy = (0.0 if "X" in axes else xy[0], 0.0 if "Y" in axes else xy[1])
                previous = None
                continue
            if relative_xy:
                end = (xy[0] + p.get("X", 0.0), xy[1] + p.get("Y", 0.0))
            else:
                end = (p.get("X", xy[0]), p.get("Y", xy[1]))
            de = 0.0
            if "E" in p:
                de = p["E"] if relative_xy or relative_e else p["E"] - e
                e += de
            if xy != end:
                role = None
                if feature in SUPPORT:
                    role = "support"
                elif feature in MODEL_FEATURES and active:
                    role = "perimeter" if feature in WALL else "other_model"
                if role is not None and de > 0 and not wiping:
                    if z is None or width is None or not math.isfinite(width) or width <= 0:
                        raise ValueError("Extrusion lacks a measured layer Z or positive width")
                    if previous is None or previous.role != role or previous.points_mm[-1] != xy:
                        previous = Line(role, [xy])
                        layers.setdefault(z, []).append(previous)
                    previous.append(end, feature, width)
                else:
                    previous = None
            elif de < 0:
                previous = None
            xy = end
    if len(objects) > 1 or not any(line.role == "perimeter" for layer in layers.values() for line in layer):
        raise ValueError("A single labelled object with measured outer-wall paths is required")
    return layers, heights, settings


def point_segment_sq(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    length_sq = dx * dx + dy * dy
    t = min(1.0, max(0.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / length_sq)) if length_sq else 0.0
    return (p[0] - a[0] - t * dx) ** 2 + (p[1] - a[1] - t * dy) ** 2


def turn(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def touches(bead, other):
    a, b, radius = bead
    c, d, other_radius = other
    if turn(a, b, c) * turn(a, b, d) < 0 and turn(c, d, a) * turn(c, d, b) < 0:
        return True
    limit = (radius + other_radius) ** 2
    return (
        point_segment_sq(a, c, d) <= limit
        or point_segment_sq(b, c, d) <= limit
        or point_segment_sq(c, a, b) <= limit
        or point_segment_sq(d, a, b) <= limit
    )


def inside(point, vertices):
    x, y = point
    odd = False
    for a, b in zip(vertices, vertices[1:] + [vertices[0]]):
        if (a[1] > y) != (b[1] > y) and x < a[0] + (y - a[1]) * (b[0] - a[0]) / (b[1] - a[1]):
            odd = not odd
    return odd


class Footprint:
    """Grid index of measured XY centerline segments with their labelled half widths."""

    def __init__(self, lines):
        self.cells = defaultdict(list)
        self.beads = []
        for line in lines:
            for bead in line.beads():
                a, b, radius = bead
                idx = len(self.beads)
                self.beads.append(bead)
                for cell in self.cells_in(a, b, radius):
                    self.cells[cell].append(idx)

    @staticmethod
    def cells_in(a, b, radius=0.0):
        for x in range(
            math.floor((min(a[0], b[0]) - radius) / 2),
            math.floor((max(a[0], b[0]) + radius) / 2) + 1,
        ):
            for y in range(
                math.floor((min(a[1], b[1]) - radius) / 2),
                math.floor((max(a[1], b[1]) + radius) / 2) + 1,
            ):
                yield x, y

    def intersects_enclosure(self, line):
        for bead in line.beads():
            indices = {idx for cell in self.cells_in(*bead) for idx in self.cells.get(cell, ())}
            if any(touches(bead, self.beads[i]) for i in indices):
                return True
        # A wider new perimeter may surround last layer's model or a support line.
        # The perimeter alone would miss this vertical projection.
        xs, ys = zip(*line.points_mm)
        indices = {
            idx
            for cell in self.cells_in((min(xs), min(ys)), (max(xs), max(ys)))
            for idx in self.cells.get(cell, ())
        }
        return any(inside(self.beads[i][0], line.points_mm) for i in indices)


def describe_layers(layers, heights, top_gap, model_pitch, first_model_height):
    reports, candidates = [], []
    support = {}
    previous_model_z = previous_model = None
    for z, lines in sorted(layers.items()):
        model_lines = [line for line in lines if line.role != "support"]
        support_lines = [line for line in lines if line.role == "support"]
        if support_lines:
            support[z] = Footprint(support_lines)
        if z not in heights or heights[z] <= 0:
            raise ValueError(f"No layer height at print Z {z}")
        # Orca can insert support-only planes between two model planes. In that
        # case the first HEIGHT at the next model Z describes the global step,
        # while the mesh is still sliced with the fixed process layer height.
        if model_lines:
            height = first_model_height if previous_model_z is None else model_pitch
            if previous_model_z is not None and abs(z - previous_model_z - model_pitch) > 0.002:
                raise ValueError("This diagnostic requires the pinned fixed model layer pitch")
        else:
            height = heights[z]
        bottom = z - height
        previous_adjacent = previous_model_z is not None and abs(previous_model_z - bottom) < 0.002
        counts = Counter()
        for idx, line in enumerate(lines):
            if line.role != "perimeter":
                continue
            gap = math.dist(line.points_mm[0], line.points_mm[-1])
            if len(line.points_mm) < 4 or gap > (line.runs[0][2] + line.runs[-1][2]) / 2:
                counts["open_paths"] += 1
                continue
            area = (
                sum(
                    turn((0, 0), a, b)
                    for a, b in zip(line.points_mm, line.points_mm[1:] + [line.points_mm[0]])
                )
                / 2
            )
            if abs(area) < 1e-9:
                counts["zero_area_paths"] += 1
                continue
            counts["centerline_closed" if gap == 0 else "within_bead_seam"] += 1
            if bottom < 0.002 or (previous_adjacent and previous_model.intersects_enclosure(line)):
                continue
            xs, ys = zip(*line.points_mm)
            support_z = [
                sz
                for sz, foot in support.items()
                if -0.002 <= bottom - sz <= top_gap + 0.002 and sz < z and foot.intersects_enclosure(line)
            ]
            candidates.append(
                {
                    "print_z_mm": z,
                    "path_index": idx,
                    "previous_model_z_mm": previous_model_z,
                    "bounds_xy_mm": [min(xs), min(ys), max(xs), max(ys)],
                    "seam_gap_mm": round(gap, 6),
                    "signed_area_mm2": round(area, 6),
                    "wall_roles": sorted({run[1] for run in line.runs}),
                    "support_z_under_enclosure_mm": support_z,
                }
            )
            counts["no_previous_model_contact"] += 1
        reports.append(
            {
                "print_z_mm": z,
                "layer_step_mm": heights[z],
                "model_height_mm": height if model_lines else None,
                "paths": dict(counts),
                "model_moves": sum(len(line.points_mm) - 1 for line in model_lines),
                "support_moves": sum(len(line.points_mm) - 1 for line in support_lines),
            }
        )
        if model_lines:
            previous_model_z, previous_model = z, Footprint(model_lines)
        support = {sz: foot for sz, foot in support.items() if sz >= z - height - top_gap - 0.002}
    return reports, candidates


def placement(gcode):
    """Read this single-part Orca project's instance transform and bind its G-code."""
    with ZipFile(gcode.with_name("placement.3mf")) as archive:
        expected = archive.read("Metadata/plate_1.gcode.md5").decode().strip().lower()
        if hashlib.md5(gcode.read_bytes(), usedforsecurity=False).hexdigest() != expected:
            raise ValueError("G-code does not match the native 3MF placement")
        document = ElementTree.fromstring(archive.read("3D/3dmodel.model"))
        (item,) = document.findall("{*}build/{*}item")
        (component,) = document.findall(".//{*}component")
        part = next(value for key, value in component.attrib.items() if key.endswith("}path"))
        geometry = hashlib.sha256(archive.read(part.lstrip("/"))).hexdigest()
        transform = tuple(map(float, item.attrib["transform"].split()))
        # The matched pair has an identical component transform and build rotation.
        # Only the in-plane translation may differ.
        return (
            geometry,
            component.get("transform"),
            transform[:9],
            transform[11],
        ), transform[9:11]


def support_witness(control_gcode, supported_gcode, layers, config):
    control_identity, before = placement(control_gcode)
    supported_identity, after = placement(supported_gcode)
    if control_identity != supported_identity:
        raise ValueError("Support comparison requires the same oriented part in both 3MFs")
    dx, dy = (v - u for u, v in zip(before, after))
    control, heights, settings = extract(control_gcode.read_text(encoding="utf-8-sig"))
    if settings["enable_support"] != "0" or config["enable_support"] != "1":
        raise ValueError("Control must be supports off and treatment supports on")
    gap = float(config["support_top_z_distance"])
    pitch = float(settings["layer_height"])
    _, candidates = describe_layers(
        control, heights, gap, pitch, float(settings["initial_layer_print_height"])
    )
    footprints = {
        z: Footprint(line for line in lines if line.role == "support")
        for z, lines in layers.items()
        if any(line.role == "support" for line in lines)
    }
    for item in candidates:
        z = item["print_z_mm"]
        path = control[z][item["path_index"]]
        shifted = Line(path.role, [(x + dx, y + dy) for x, y in path.points_mm], path.runs)
        item["treatment_support_z_mm"] = [
            sz
            for sz, footprint in footprints.items()
            if -0.002 <= z - pitch - sz <= gap + 0.002 and sz < z and footprint.intersects_enclosure(shifted)
        ]
    return {
        "control_gcode_sha256": hashlib.sha256(control_gcode.read_bytes()).hexdigest(),
        "control_xy_to_treatment_shift_mm": [dx, dy],
        "candidates": candidates,
    }


def run(path, output, control=None):
    layers, heights, cfg = extract(path.read_text(encoding="utf-8-sig"))
    baseline, _ = read_gcode(path)
    reports, candidates = describe_layers(
        layers,
        heights,
        float(cfg["support_top_z_distance"]),
        float(cfg["layer_height"]),
        float(cfg["initial_layer_print_height"]),
    )
    if sum(v["model_moves"] for v in reports) != baseline["positive_xy_moves"]:
        raise ValueError("Extracted model extrusion count disagrees with independent G-code reader")
    witness = support_witness(control, path, layers, cfg) if control else None
    output.mkdir(parents=True, exist_ok=False)
    with gzip.open(output / "paths.json.gz", "wt", encoding="utf-8") as f:
        json.dump(
            {
                "units": "mm",
                "frame": "Orca plate XY with print Z from ;Z",
                "runs_encoding": ["first_segment_index", "feature", "width_mm"],
                "layers": [
                    {"print_z_mm": z, "paths": [vars(line) for line in lines]}
                    for z, lines in sorted(layers.items())
                ],
            },
            f,
            separators=(",", ":"),
        )
    summary = {
        "source_sha256": baseline["sha256"],
        "effective_profile_sha256": baseline["effective_sha256"],
        "support_top_z_distance_mm": float(cfg["support_top_z_distance"]),
        "method": "Measured linear centerlines plus labelled bead radii. A candidate is a perimeter with touching seam footprints whose enclosure and beads miss previous-layer model deposition. Overhang-wall can be emitted for either shell. Infill, brim and travel are excluded from candidate contours. Prior model contact includes model infill. Candidate locations are derived from extrusion, not reported warning positions. Support contact is projected XY overlap down to the configured Z gap.",
        "layers": reports,
        "candidates": candidates,
    }
    if witness is not None:
        summary["support_under_control_candidates"] = witness
    (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"{len(reports)} layers, {len(candidates)} candidate toolpaths, {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gcode", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--control-gcode",
        type=Path,
        help="Check support under the control's candidate contours using matching native 3MF placements",
    )
    args = parser.parse_args()
    run(args.gcode, args.output, args.control_gcode)
