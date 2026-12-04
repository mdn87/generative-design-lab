#!/usr/bin/env python3
"""Independent verification readers for Blender pilot deliveries (EXP-0028).

The verifier reopens the actual exported files instead of trusting the acting agent's
receipts:

* ``read_stl`` measures a binary STL and computes the order-independent canonical
  triangle digest used by EXP-0019 and EXP-0028. Each XYZ coordinate in millimetres is
  rounded to 0.001 mm with ties-to-even, the three vertices of every triangle are sorted,
  the triangles are sorted as signed XYZ tuples, and the packed little-endian signed
  int64 coordinates are hashed with SHA-256.
* ``read_gcode`` reads OrcaSlicer G-code. It hashes the effective profile (every
  CONFIG_BLOCK setting, sorted by key, as compact UTF-8 JSON). It counts positive XY
  model extrusion per layer and returns the toolpath segments of one layer for rendering.

Python stdlib only. No network.

Usage:
    python scripts/blender_verify.py stl delivered.stl
    python scripts/blender_verify.py gcode plate.gcode --layer-mm 10 --segments-out layer.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import struct
import sys
from pathlib import Path
from typing import Any, Iterable, Sequence

STL_HEADER_BYTES = 80
STL_PREFIX_BYTES = 84
STL_RECORD = struct.Struct("<12fH")
CANONICAL_TRIANGLE = struct.Struct("<9q")
INT64_MIN = -(2**63)
INT64_MAX = 2**63 - 1

# Positive extrusion alone also describes supports, priming and custom moves.
MODEL_FEATURES = {"inner wall", "outer wall", "overhang wall", "bridge", "external bridge",
                  "internal bridge", "gap infill", "gap fill", "internal solid infill", "solid infill",
                  "sparse infill", "bottom surface", "top surface", "ironing", "perimeter",
                  "external perimeter", "infill"}
LAYER_MATCH_TOLERANCE_MM = 1e-4

_WORD_RE = re.compile(r"([A-Za-z])\s*([-+]?(?:\d+(?:\.\d*)?|\.\d+))")
_COMMAND_RE = re.compile(r"^([GMT])\s*(\d+(?:\.\d+)?)", re.IGNORECASE)
_FEATURE_RE = re.compile(r"^;\s*(?:TYPE|FEATURE)\s*:\s*(.*?)\s*$", re.IGNORECASE)
_OBJECT_STOP_RE = re.compile(r"^;\s*stop\s+printing\s+object\b", re.IGNORECASE)
_OBJECT_START_RE = re.compile(r"^;\s*(?:start\s+)?printing\s+object\b", re.IGNORECASE)
_CONFIG_LINE_RE = re.compile(r"^;\s*([^=]*?)\s*=(.*)$")


class StlError(ValueError):
    """The file is not a complete, finite binary STL."""


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# --------------------------------------------------------------------------- STL


def quantize_mm(value: float) -> int:
    """Round a millimetre coordinate to integer micrometres (0.001 mm), ties-to-even."""
    if not math.isfinite(value):
        raise StlError(f"nonfinite coordinate {value!r}")
    quantized = round(float(value) * 1000.0)  # Python round() is ties-to-even
    if not INT64_MIN <= quantized <= INT64_MAX:
        raise StlError(f"coordinate {value!r} exceeds the signed int64 micrometre range")
    return quantized


def canonical_geometry_sha256(triangles: Iterable[Sequence[Sequence[float]]]) -> str:
    """Order-independent triangle digest shared with EXP-0019 / EXP-0028."""
    canonical: list[tuple[int, ...]] = []
    for index, triangle in enumerate(triangles):
        if len(triangle) != 3 or any(len(vertex) != 3 for vertex in triangle):
            raise StlError(f"triangle {index} does not have three XYZ vertices")
        vertices = sorted(tuple(quantize_mm(c) for c in vertex) for vertex in triangle)
        canonical.append(tuple(c for vertex in vertices for c in vertex))
    canonical.sort()
    digest = hashlib.sha256()
    pack = CANONICAL_TRIANGLE.pack
    for row in canonical:
        digest.update(pack(*row))
    return digest.hexdigest()


def _looks_ascii_stl(data: bytes) -> bool:
    return data.lstrip()[:5].lower() == b"solid"


def read_stl(path: str | Path) -> dict[str, Any]:
    """Measure a binary STL (millimetres) and fingerprint its geometry.

    Raises ``StlError`` for ASCII, truncated, padded, empty or nonfinite files.
    """
    path = Path(path)
    data = path.read_bytes()
    if len(data) < STL_PREFIX_BYTES:
        if _looks_ascii_stl(data):
            raise StlError(f"{path}: ASCII STL is not supported; binary STL is required")
        raise StlError(f"{path}: truncated; {len(data)} bytes is shorter than the 84-byte binary STL prefix")
    (count,) = struct.unpack_from("<I", data, STL_HEADER_BYTES)
    expected = STL_PREFIX_BYTES + count * STL_RECORD.size
    if len(data) != expected:
        if _looks_ascii_stl(data):
            raise StlError(f"{path}: ASCII STL is not supported; binary STL is required")
        if len(data) < expected:
            raise StlError(f"{path}: truncated; {count} triangles need {expected} bytes, found {len(data)}")
        raise StlError(f"{path}: corrupt; {len(data) - expected} unexpected bytes after {count} triangles")
    if count == 0:
        raise StlError(f"{path}: contains no triangles")

    lo = [math.inf] * 3
    hi = [-math.inf] * 3
    triangles: list[tuple[tuple[float, ...], ...]] = []
    for index, record in enumerate(STL_RECORD.iter_unpack(memoryview(data)[STL_PREFIX_BYTES:])):
        coords = record[3:12]
        for value in coords:
            if not math.isfinite(value):
                raise StlError(f"{path}: triangle {index} has a nonfinite vertex coordinate")
        triangle = (coords[0:3], coords[3:6], coords[6:9])
        for vertex in triangle:
            for axis in range(3):
                if vertex[axis] < lo[axis]:
                    lo[axis] = vertex[axis]
                if vertex[axis] > hi[axis]:
                    hi[axis] = vertex[axis]
        triangles.append(triangle)

    dimensions = [round(hi[axis] - lo[axis], 6) for axis in range(3)]
    return {
        "path": str(path),
        "sha256": sha256_bytes(data),
        "bytes": len(data),
        "triangles": count,
        "min_mm": [round(v, 6) for v in lo],
        "max_mm": [round(v, 6) for v in hi],
        "dimensions_mm": dimensions,
        "longest_axis_mm": max(dimensions),
        "geometry_sha256": canonical_geometry_sha256(triangles),
    }


# ------------------------------------------------------------------------ G-code


def effective_profile_sha256(settings: dict[str, str]) -> str:
    """Hash CONFIG_BLOCK settings sorted by key as compact UTF-8 JSON (EXP-0019)."""
    payload = json.dumps(settings, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return sha256_bytes(payload.encode("utf-8"))


def is_model_feature(feature: str | None) -> bool:
    return bool(feature and feature.lower() in MODEL_FEATURES)


def _parse_words(code: str) -> dict[str, float]:
    params: dict[str, float] = {}
    for letter, number in _WORD_RE.findall(code):
        params[letter.upper()] = float(number)
    return params


def read_gcode(path: str | Path, layer_mm: float = 10.0) -> tuple[dict[str, Any], list[list[Any]]]:
    """Analyse OrcaSlicer G-code.

    Returns ``(report, segments)``. Only moves with a positive extrusion delta and a
    nonzero XY displacement inside a model feature count. Support, custom/priming,
    skirt, brim, tower and wipe moves are excluded. When object labels are present,
    model extrusion must be inside a labelled object. Feature and object state carry
    across layer boundaries. ``segments`` holds ``[x0, y0, x1, y1, feature]`` for the
    first extruding layer at or above ``layer_mm``.
    """
    path = Path(path)
    data = path.read_bytes()
    text = data.decode("utf-8", errors="replace")
    warnings: list[str] = []
    if "�" in text:
        warnings.append("non-UTF-8 bytes were replaced while decoding")

    settings: dict[str, str] = {}
    config_blocks = 0
    in_config = False

    pos = {"X": 0.0, "Y": 0.0, "Z": 0.0}
    e_pos = 0.0
    relative_xyz = False
    relative_e = False
    feature: str | None = None
    in_object = False
    labels_seen = re.search(r"^(?:;\s*(?:start\s+)?printing object\b|EXCLUDE_OBJECT_START\b)",
                            text, re.I|re.M) is not None
    in_wipe = False
    layer_height = None

    layer_counts: dict[float, int] = {}
    layer_segments: dict[float, list[list[Any]]] = {}
    feature_moves: dict[str, int] = {}
    excluded = 0
    filament = 0.0

    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue

        if line.startswith(";"):
            body = line[1:].strip()
            upper = body.upper()
            if upper == "CONFIG_BLOCK_START":
                if in_config:
                    warnings.append("nested CONFIG_BLOCK_START")
                in_config = True
                config_blocks += 1
                continue
            if upper == "CONFIG_BLOCK_END":
                if not in_config:
                    warnings.append("CONFIG_BLOCK_END without CONFIG_BLOCK_START")
                in_config = False
                continue
            if not in_config and upper.startswith("Z:"):
                layer_height = float(body.split(":",1)[1])
                continue
            if in_config:
                match = _CONFIG_LINE_RE.match(line)
                if not match or not match.group(1):
                    warnings.append(f"malformed CONFIG_BLOCK line: {line[:80]}")
                    continue
                key, value = match.group(1), match.group(2).strip()
                if key in settings and settings[key] != value:
                    warnings.append(f"duplicate CONFIG_BLOCK key with a different value: {key}")
                settings[key] = value
                continue
            match = _FEATURE_RE.match(line)
            if match:
                feature = match.group(1)
                continue
            if upper.startswith("WIPE_START"):
                in_wipe = True
            elif upper.startswith("WIPE_END"):
                in_wipe = False
            elif _OBJECT_STOP_RE.match(line):
                labels_seen, in_object = True, False
            elif _OBJECT_START_RE.match(line):
                labels_seen, in_object = True, True
            continue

        code = line.split(";", 1)[0].split("*", 1)[0].strip()
        if code[:1] in ("N", "n"):
            code = re.sub(r"^[Nn]\s*\d+\s*", "", code)
        upper_code = code.upper()
        if upper_code.startswith("EXCLUDE_OBJECT_START"):
            labels_seen, in_object = True, True
            continue
        if upper_code.startswith("EXCLUDE_OBJECT_END"):
            labels_seen, in_object = True, False
            continue
        command_match = _COMMAND_RE.match(code)
        if not command_match:
            continue
        number = float(command_match.group(2))
        command = command_match.group(1).upper() + (str(int(number)) if number.is_integer() else command_match.group(2))
        params = _parse_words(code[command_match.end():])

        if command in ("G0", "G1", "G2", "G3"):
            new = dict(pos)
            for axis in ("X", "Y", "Z"):
                if axis in params:
                    new[axis] = pos[axis] + params[axis] if relative_xyz else params[axis]
            delta_e = 0.0
            if "E" in params:
                if relative_xyz or relative_e:
                    delta_e = params["E"]
                    e_pos += delta_e
                else:
                    delta_e = params["E"] - e_pos
                    e_pos = params["E"]
            moved_xy = math.hypot(new["X"] - pos["X"], new["Y"] - pos["Y"]) > 0.0
            if delta_e > 0.0 and moved_xy:
                if is_model_feature(feature) and not in_wipe and (in_object or not labels_seen):
                    z_key = round(layer_height if layer_height is not None else new["Z"], 6)
                    layer_counts[z_key] = layer_counts.get(z_key, 0) + 1
                    layer_segments.setdefault(z_key, []).append([pos["X"], pos["Y"], new["X"], new["Y"], feature])
                    feature_moves[feature] = feature_moves.get(feature, 0) + 1
                    filament += delta_e
                else:
                    excluded += 1
            pos = new
        elif command == "G28":
            axes = [axis for axis in ("X", "Y", "Z") if axis in params] or ["X", "Y", "Z"]
            for axis in axes:
                pos[axis] = 0.0
        elif command == "G92":
            for axis in ("X", "Y", "Z"):
                if axis in params:
                    pos[axis] = params[axis]
            if "E" in params:
                e_pos = params["E"]
        elif command == "G90":
            relative_xyz = False
        elif command == "G91":
            relative_xyz = True
        elif command == "M82":
            relative_e = False
        elif command == "M83":
            relative_e = True
        elif command == "G20":
            raise ValueError("This workstation verifies millimetre G-code only")

    if in_config:
        warnings.append("unterminated CONFIG_BLOCK")
    if config_blocks > 1:
        warnings.append(f"{config_blocks} CONFIG_BLOCKs found; settings were merged")
    if not settings:
        warnings.append("no CONFIG_BLOCK settings found; effective_sha256 is null")
    if not layer_counts:
        warnings.append("no positive XY model extrusion found")

    selected = [z for z in sorted(layer_counts) if z >= layer_mm - LAYER_MATCH_TOLERANCE_MM]
    layer_z = selected[0] if selected else None
    if layer_counts and layer_z is None:
        warnings.append(f"no extruding layer at or above {layer_mm} mm")
    segments = layer_segments.get(layer_z, []) if layer_z is not None else []

    report = {
        "path": str(path),
        "sha256": sha256_bytes(data),
        "bytes": len(data),
        "effective_sha256": effective_profile_sha256(settings) if settings else None,
        "settings_count": len(settings),
        "extruding_layers": len(layer_counts),
        "positive_xy_moves": sum(layer_counts.values()),
        "positive_filament_mm": round(filament, 4),
        "layer_mm": layer_mm,
        "layer_z_mm": layer_z,
        "layer_moves": len(segments),
        "feature_moves": dict(sorted(feature_moves.items())),
        "excluded_positive_xy_moves": excluded,
        "warnings": warnings,
    }
    return report, segments


# --------------------------------------------------------------------------- CLI


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="kind", required=True)
    stl = sub.add_parser("stl", help="measure and fingerprint a binary STL")
    stl.add_argument("path", type=Path)
    gcode = sub.add_parser("gcode", help="analyse OrcaSlicer G-code")
    gcode.add_argument("path", type=Path)
    gcode.add_argument("--layer-mm", type=float, default=10.0)
    gcode.add_argument("--segments-out", type=Path, help="write the selected layer's segments as JSON")
    for sp in (stl, gcode):
        sp.add_argument("--out", type=Path, help="write the report JSON here instead of stdout")
    args = parser.parse_args(argv)

    try:
        if args.kind == "stl":
            report = read_stl(args.path)
        else:
            report, segments = read_gcode(args.path, layer_mm=args.layer_mm)
            if args.segments_out:
                args.segments_out.write_text(json.dumps(segments) + "\n", encoding="utf-8")
    except (OSError, StlError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    rendered = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    if args.out:
        args.out.write_text(rendered, encoding="utf-8")
    else:
        sys.stdout.write(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
