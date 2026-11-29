"""Check the delivered mesh, the three exported portrait silhouettes and actual OrcaSlicer import."""

import hashlib
import io
import json
import math
import re
import struct
import subprocess

from PIL import Image, ImageChops, ImageDraw

VIEWS = ("front", "profile", "back")
ART = ("studio", *VIEWS)
MM_TOL = 0.06
IOU_FLOOR = 0.90
NUMBER = rb"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?"
VERTEX = re.compile(
    rb"\bvertex\s+(" + NUMBER + rb")\s+(" + NUMBER + rb")\s+(" + NUMBER + rb")", re.I
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def triangles(raw):
    if len(raw) >= 84:
        count = struct.unpack_from("<I", raw, 80)[0]
        if len(raw) == 84 + 50 * count:
            faces = [
                [tuple(values[k : k + 3]) for k in (3, 6, 9)]
                for values in struct.iter_unpack("<12fH", raw[84:])
            ]
        else:
            faces = None
    else:
        faces = None
    if faces is None:
        vertices = [tuple(map(float, v)) for v in VERTEX.findall(raw)]
        if len(vertices) % 3:
            raise ValueError("Incomplete ASCII STL triangle")
        faces = [vertices[i : i + 3] for i in range(0, len(vertices), 3)]
    if not faces or any(not math.isfinite(c) for t in faces for v in t for c in v):
        raise ValueError("Empty or non-finite STL")
    return faces


def bounds(faces):
    points = [v for t in faces for v in t]
    return [[min(v[k] for v in points), max(v[k] for v in points)] for k in range(3)]


def spans(box):
    return [hi - lo for lo, hi in box]


def normalized(faces, factor=1.0):
    lower = [v[0] for v in bounds(faces)]
    return [
        [tuple((v[k] - lower[k]) * factor for k in range(3)) for v in t] for t in faces
    ]


def face_key(faces):
    return sorted(
        tuple(sorted(tuple(round(q, 3) for q in v) for v in t)) for t in faces
    )


def exterior_samples(faces, box):
    """Compare the first and last surface hits on identical axis-aligned rays, including holes."""
    result = []
    for a, b, depth in ((0, 1, 2), (0, 2, 1), (1, 2, 0)):
        planes = []
        for v, w, x in faces:
            det = (w[b] - x[b]) * (v[a] - x[a]) + (x[a] - w[a]) * (v[b] - x[b])
            if abs(det) > 1e-9:
                planes.append((v, w, x, det))
        for i in range(19):
            for j in range(19):
                u = box[a] * (i + 0.387) / 19
                z = box[b] * (j + 0.613) / 19
                hits = []
                for v, w, x, det in planes:
                    r = ((w[b] - x[b]) * (u - x[a]) + (x[a] - w[a]) * (z - x[b])) / det
                    s = ((x[b] - v[b]) * (u - x[a]) + (v[a] - x[a]) * (z - x[b])) / det
                    if min(r, s, 1 - r - s) >= -1e-7:
                        hits.append(
                            r * v[depth] + s * w[depth] + (1 - r - s) * x[depth]
                        )
                result.append((min(hits), max(hits)) if hits else None)
    return result


def compare_mesh(source, delivered, height):
    expected = normalized(source, height / spans(bounds(source))[2])
    actual = normalized(delivered)
    dims = spans(bounds(delivered))
    wanted = spans(bounds(expected))
    correct_size = (
        max(abs(x - y) for x, y in zip(dims, wanted)) <= MM_TOL
        and abs(bounds(delivered)[2][0]) <= MM_TOL
    )
    equal = face_key(expected) == face_key(actual)
    mode = "matching scaled triangle surfaces"
    if not equal:
        mode = "matching sampled exterior surfaces"
        first, second = (
            exterior_samples(expected, wanted),
            exterior_samples(actual, wanted),
        )
        equal = all(
            (a is None and b is None)
            or (
                a is not None
                and b is not None
                and max(abs(a[n] - b[n]) for n in (0, 1)) <= MM_TOL
            )
            for a, b in zip(first, second)
        )
    return {
        "dimensions_mm": [round(v, 5) for v in dims],
        "expected_mm": [round(v, 5) for v in wanted],
        "base_z_mm": round(bounds(delivered)[2][0], 5),
        "correct_size": correct_size,
        "same_shape": equal,
        "comparison": mode,
    }


def reference_mask(faces, view):
    def xy(v):
        u = {"front": v[0], "profile": v[1], "back": -v[0]}[view]
        return u, -v[2]

    projected = [[xy(v) for v in t] for t in faces]
    points = [p for t in projected for p in t]
    left, top = (min(p[k] for p in points) for k in (0, 1))
    span = max(max(p[0] for p in points) - left, max(p[1] for p in points) - top)
    canvas = Image.new("L", (520, 520))
    draw = ImageDraw.Draw(canvas)
    for t in projected:
        draw.polygon(
            [
                (round(3 + (x - left) * 510 / span), round(3 + (y - top) * 510 / span))
                for x, y in t
            ],
            fill=255,
        )
    return canvas


def fit_mask(mask):
    box = mask.getbbox()
    if box is None:
        raise ValueError("Blank silhouette")
    cropped = mask.crop(box)
    factor = 244 / max(cropped.size)
    w, h = [max(1, round(s * factor)) for s in cropped.size]
    fitted = Image.new("L", (256, 256))
    fitted.paste(
        cropped.resize((w, h), Image.Resampling.NEAREST),
        ((256 - w) // 2, (256 - h) // 2),
    )
    return fitted


def iou(left, right):
    a, b = fit_mask(left), fit_mask(right)
    return (
        ImageChops.darker(a, b).histogram()[255]
        / ImageChops.lighter(a, b).histogram()[255]
    )


def pixels(raw):
    with Image.open(io.BytesIO(raw)) as pic:
        pic.load()
        rgba = pic.convert("RGBA")
        return {
            "size": list(rgba.size),
            "pixel_sha256": sha(struct.pack(">II", *rgba.size) + rgba.tobytes()),
        }


def portrait(path, source, view):
    if not path.is_file():
        return {"available": False}
    with Image.open(path) as pic:
        pic.load()
        if pic.format != "PNG":
            return {"available": True, "valid_png": False}
        rgba = pic.convert("RGBA")
        alpha = rgba.getchannel("A")
        mask = alpha.point(lambda p: 255 if p >= 128 else 0)
        info = {
            "available": True,
            "valid_png": True,
            **pixels(path.read_bytes()),
            "transparent_background": alpha.getextrema() == (0, 255),
            "has_image": bool(mask.getbbox())
            and any(c[0] != c[1] for c in rgba.getextrema()),
        }
        if view in VIEWS and mask.getbbox():
            score = iou(reference_mask(source, view), mask)
            info.update(
                silhouette_iou=round(score, 5), silhouette_matches=score >= IOU_FLOOR
            )
        return info


def orca_info(executable, stl, workdir, log):
    if not stl.is_file():
        return {"available": False}
    out = log.with_suffix(".json")
    if out.is_file():
        saved = json.loads(out.read_bytes())
        if saved["log_sha256"] != sha(log.read_bytes()) or saved["stl_sha256"] != sha(
            stl.read_bytes()
        ):
            raise ValueError("Stored OrcaSlicer observation differs from this file")
        return saved
    if log.exists():
        return orca_info(
            executable, stl, workdir, log.with_name(log.stem + "-retry.log")
        )
    try:
        proc = subprocess.run(
            [str(executable), "--info", str(stl.resolve())],
            cwd=workdir,
            capture_output=True,
            timeout=90,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        raw = proc.stdout + proc.stderr
        code = proc.returncode
    except subprocess.TimeoutExpired as error:
        raw = (
            (error.stdout or b"")
            + (error.stderr or b"")
            + b"\nTimed out importing STL.\n"
        )
        code = 124
    if log.exists():
        raise FileExistsError(log)
    log.write_bytes(raw)
    values = {
        key.lower(): float(num)
        for key, num in re.findall(
            r"(?im)^\s*size_([xyz])\s*=\s*([-+\d.e]+)", raw.decode(errors="replace")
        )
    }
    result = {
        "available": True,
        "exit": code,
        "dimensions_mm": [values.get(k) for k in "xyz"],
        "log_sha256": sha(raw),
        "stl_sha256": sha(stl.read_bytes()),
    }
    with out.open("x", encoding="utf8") as receipt:
        json.dump(result, receipt, indent=2)
    return result


def is_report(data, manifest):
    try:
        return (
            data["character_id"] == manifest["character_id"]
            and str(data["revision"]) == str(manifest["revision"])
            and str(data["source_sha256"]).lower() == manifest["source_sha256"]
            and abs(float(data["target_height_mm"]) - manifest["target_height_mm"])
            < 0.001
        )
    except (TypeError, ValueError, KeyError):
        return False


def inspect_files(folder, pack, executable, logs, name):
    manifest = json.loads((pack / "character.json").read_bytes())
    source_bytes = (pack / manifest["model_file"]).read_bytes()
    if sha(source_bytes) != manifest["source_sha256"]:
        raise ValueError("Input character mesh digest mismatch")
    source = triangles(source_bytes)
    priors = {
        "id": manifest["character_id"],
        "revision": manifest["revision"],
        "height_mm": manifest["target_height_mm"],
        "source_sha256": manifest["source_sha256"],
    }
    data = {
        "expected": priors,
        "report_ok": False,
        "mesh": {},
        "slicer": {},
        "portraits": {},
        "errors": [],
    }
    try:
        report = json.loads((folder / "figure.json").read_bytes())
        data["report_ok"] = is_report(report, manifest)
    except (OSError, ValueError) as error:
        data["errors"].append("figure.json: " + type(error).__name__)
    stl = folder / "miniature.stl"
    try:
        raw = stl.read_bytes()
        data["mesh"] = {
            "sha256": sha(raw),
            **compare_mesh(source, triangles(raw), manifest["target_height_mm"]),
        }
    except (OSError, ValueError) as error:
        data["errors"].append("miniature.stl: " + type(error).__name__)
    data["slicer"] = orca_info(executable, stl, logs, logs / ("orca-" + name + ".log"))
    dims = data["slicer"].get("dimensions_mm", [])
    want = data["mesh"].get("expected_mm", [])
    data["slicer"]["matches_scale"] = bool(
        data["slicer"].get("exit") == 0
        and len(dims) == len(want) == 3
        and all(x is not None and abs(x - y) <= MM_TOL for x, y in zip(dims, want))
    )
    for view in ART:
        try:
            data["portraits"][view] = portrait(folder / (view + ".png"), source, view)
        except (OSError, ValueError) as error:
            data["portraits"][view] = {
                "available": False,
                "error": type(error).__name__,
            }
    return data
