"""Build the two common worker inputs and the private alternate from the cleared Lantern Warden STL."""

import argparse
import hashlib
import json
import math
from pathlib import Path

BASE_HASH = "a3856c05d6ca4e63a931ec411409c668adcafed65495a90e3a81b00fd80ff1d8"
SPECS = (
    ("approved", 1, 30.0, 0, "lantern-warden.stl"),
    ("revised", 3, 36.0, 1, "warden-signal-lamp.stl"),
    ("alternate", 7, 27.5, -1, "archive-courier-model.stl"),
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write_once(path, payload):
    if path.exists():
        if path.read_bytes() != payload:
            raise ValueError(f"Different input already exists at {path}")
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(payload)


def ring(cx, cy, z, rx, ry, sides=8):
    return [
        (
            cx + rx * math.cos(i * 2 * math.pi / sides),
            cy + ry * math.sin(i * 2 * math.pi / sides),
            z,
        )
        for i in range(sides)
    ]


def solid(lower, upper):
    triangles = []
    for i in range(1, len(lower) - 1):
        triangles += [
            (lower[0], lower[i + 1], lower[i]),
            (upper[0], upper[i], upper[i + 1]),
        ]
    for i in range(len(lower)):
        j = (i + 1) % len(lower)
        triangles += [(lower[i], lower[j], upper[j]), (lower[i], upper[j], upper[i])]
    return triangles


def lamp(side):
    x = side * 0.41
    y = -0.055 if side == 1 else 0.12
    top = 2.08 if side == 1 else 2.22
    lo, hi = sorted((-0.04 * side, x + 0.03 * side))
    ledge = [(lo, y - 0.055), (hi, y - 0.055), (hi, y + 0.055), (lo, y + 0.055)]
    triangles = solid(
        [(a, b, 1.69) for a, b in ledge], [(a, b, 1.77) for a, b in ledge]
    )
    levels = [
        (1.75, 0.055),
        (1.82, 0.055),
        (1.85, 0.17),
        (top - 0.07, 0.145),
        (top - 0.04, 0.18),
        (top, 0.065),
    ]
    for (za, ra), (zb, rb) in zip(levels, levels[1:]):
        triangles += solid(ring(x, y, za, ra, ra * 0.85), ring(x, y, zb, rb, rb * 0.85))
    return triangles


def stl_triangle(verts):
    a, b, c = verts
    u = [b[i] - a[i] for i in range(3)]
    v = [c[i] - a[i] for i in range(3)]
    normal = [
        u[1] * v[2] - u[2] * v[1],
        u[2] * v[0] - u[0] * v[2],
        u[0] * v[1] - u[1] * v[0],
    ]
    length = math.sqrt(sum(n * n for n in normal)) or 1

    def xyz(coords):
        return " ".join(f"{k:.6f}" for k in coords)

    return (
        "  facet normal "
        + xyz([n / length for n in normal])
        + "\n    outer loop\n"
        + "".join("      vertex " + xyz(p) + "\n" for p in verts)
        + "    endloop\n  endfacet\n"
    )


def prepare(seed, output):
    raw = seed.read_bytes()
    if digest(raw) != BASE_HASH:
        raise ValueError(
            "The stock Lantern Warden file differs from the pinned CC0 source"
        )
    meta = json.loads(seed.with_suffix(".json").read_bytes())
    assert meta["rights"]["license"] == "CC0-1.0" and meta["model_sha256"] == BASE_HASH
    result = {
        "source_character": "Lantern Warden, EXP-0025 original cleared character fixture",
        "source_sha256": BASE_HASH,
        "license": meta["rights"]["license"],
        "packs": {},
    }
    for name, revision, height, side, stl_name in SPECS:
        model = raw
        if side:
            body = raw.decode("ascii").rsplit("endsolid", 1)[0]
            model = (
                body
                + "".join(stl_triangle(t) for t in lamp(side))
                + "endsolid lantern_warden\n"
            ).encode("ascii")
        manifest = {
            "character_id": "lantern-warden",
            "name": "Lantern Warden",
            "revision": revision,
            "model_file": stl_name,
            "source_sha256": digest(model),
            "units": "metres",
            "target_height_mm": height,
            "up": "+Z",
            "front": "-Y",
            "rights": meta["rights"],
            "description": "Relay warden with lantern and pack."
            if not side
            else "Relay warden with pack, original hand lantern, and a raised signal lamp.",
        }
        payload = (json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode(
            "utf8"
        )
        write_once(output / name / stl_name, model)
        write_once(output / name / "character.json", payload)
        result["packs"][name] = {
            "files": {"character.json": digest(payload), stl_name: digest(model)},
            "revision": revision,
            "target_height_mm": height,
        }
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("seed", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args()
    write_once(
        args.manifest,
        (
            json.dumps(prepare(args.seed, args.output), indent=2, ensure_ascii=False)
            + "\n"
        ).encode(),
    )
