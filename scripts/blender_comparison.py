"""Build an offline, blinded A/B comparison report for two frozen Blender runs.

``write_comparison(first_dir, second_dir, output_dir)`` validates two run directories,
randomly allocates them to anonymous sides A and B, and writes a new output directory:

* ``index.html`` - self-contained report (embedded PNG data URIs, inline SVG slices, inline
  CSS, no scripts, no network requests). Fixed view selector: quarter, front, side, back.
  Both layer slices are plotted at one shared scale.
* ``comparison.json`` - local record of the allocation, original manifest hashes, media
  bindings and the final ``index.html`` SHA-256. Nothing here is copied into the HTML.

Each input directory must contain ``manifest.json`` (schema_version 1, status ``passed``)
whose ``artifacts`` map binds ``views/{quarter,front,side,back}.png`` and ``qa/layer.json``
to SHA-256 digests. Existing outputs are never modified; if a run fails after the output
directory is claimed, a ``failure.json`` is left beside any partial files as evidence.
"""

from __future__ import annotations

import base64
import hashlib
import html
import io
import json
import math
import re
import secrets
from pathlib import Path
from typing import Any

from PIL import Image

SCHEMA_VERSION = 1
VIEWS = ("quarter", "front", "side", "back")
VIEW_LABELS = {"quarter": "Quarter", "front": "Front", "side": "Side", "back": "Back"}
VIEW_PATHS = {view: f"views/{view}.png" for view in VIEWS}
LAYER_PATH = "qa/layer.json"
REQUIRED_ARTIFACTS = (*VIEW_PATHS.values(), LAYER_PATH)
PARAMETER_KEYS = ("size_mm", "triangles", "layer_mm", "yaw", "render_size", "tolerances")
SIDES = ("A", "B")
ROLES = ("first", "second")
PLOT_SIZE = 480
PLOT_PAD = 16
PALETTE = ("#1f5fa8", "#c0392b", "#2e8b57", "#8e44ad", "#d35400", "#16808a", "#7f6000", "#555555")
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
_SHA256 = re.compile(r"[0-9a-f]{64}")

__all__ = ["ComparisonError", "write_comparison"]


class ComparisonError(ValueError):
    """Raised when two inputs cannot be compared safely."""


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _is_sha(value: Any) -> bool:
    return isinstance(value, str) and _SHA256.fullmatch(value) is not None


def _finite(value: Any) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(float(value))
    except OverflowError:
        return False


def _check_finite_tree(value: Any, label: str) -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            _check_finite_tree(item, f"{label}.{key}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            _check_finite_tree(item, f"{label}[{index}]")
    elif isinstance(value, (int, float)) and not isinstance(value, bool) and not _finite(value):
        raise ComparisonError(f"{label}: number is not finite")


def _reject_constant(name: str) -> Any:
    raise ComparisonError(f"non-finite JSON constant {name!r}")


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ComparisonError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def _load_json(data: bytes, label: str) -> Any:
    try:
        return json.loads(
            data.decode("utf-8"),
            parse_constant=_reject_constant,
            object_pairs_hook=_unique_object,
        )
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ComparisonError(f"{label}: invalid JSON ({exc})") from exc


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def _check_relpath(rel: Any, label: str) -> str:
    if not isinstance(rel, str) or not rel:
        raise ComparisonError(f"{label}: artifact path must be a non-empty string")
    if "\\" in rel or ":" in rel or "\x00" in rel or rel.startswith("/"):
        raise ComparisonError(f"{label}: artifact path {rel!r} is not a relative POSIX path")
    if any(part in ("", ".", "..") for part in rel.split("/")):
        raise ComparisonError(f"{label}: artifact path {rel!r} is not normalized")
    return rel


def _is_within(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
    except ValueError:
        return False
    return True


def _read_member(root: Path, rel: str, label: str) -> bytes:
    """Read ``rel`` below the resolved ``root``; reject paths or symlinks that escape it."""
    _check_relpath(rel, label)
    candidate = root.joinpath(*rel.split("/"))
    try:
        resolved = candidate.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise ComparisonError(f"{label}: missing {rel}") from exc
    if not _is_within(resolved, root):
        raise ComparisonError(f"{label}: {rel} escapes the input directory")
    if not resolved.is_file():
        raise ComparisonError(f"{label}: {rel} is not a regular file")
    return resolved.read_bytes()


def _verified_member(root: Path, rel: str, expected: str, label: str) -> bytes:
    data = _read_member(root, rel, label)
    if _sha256(data) != expected:
        raise ComparisonError(f"{label}: SHA-256 mismatch for {rel}")
    return data


def _render_dims(value: Any, label: str = "render_size") -> tuple[int, int]:
    if type(value) is int and value > 0:
        return value, value
    if (
        isinstance(value, list)
        and len(value) == 2
        and all(type(item) is int and item > 0 for item in value)
    ):
        return value[0], value[1]
    raise ComparisonError(f"{label}: render_size must be a positive integer or [width, height]")


def _validate_parameters(params: Any, label: str) -> dict[str, Any]:
    if not isinstance(params, dict):
        raise ComparisonError(f"{label}: parameters must be an object")
    missing = [key for key in PARAMETER_KEYS if key not in params]
    if missing:
        raise ComparisonError(f"{label}: parameters missing {', '.join(missing)}")
    _check_finite_tree(params, f"{label} parameters")
    for key in ("size_mm", "layer_mm"):
        if not _finite(params[key]) or params[key] <= 0:
            raise ComparisonError(f"{label}: parameters.{key} must be a positive number")
    if type(params["triangles"]) is not int or params["triangles"] <= 0:
        raise ComparisonError(f"{label}: parameters.triangles must be a positive integer")
    if not _finite(params["yaw"]):
        raise ComparisonError(f"{label}: parameters.yaw must be a finite number")
    _render_dims(params["render_size"], label)
    if not isinstance(params["tolerances"], dict):
        raise ComparisonError(f"{label}: parameters.tolerances must be an object")
    return params


def _clean_png(data: bytes, expected: tuple[int, int], label: str) -> bytes:
    """Decode a PNG, check its size, and re-encode pixels only (drops all metadata chunks)."""
    if not data.startswith(PNG_SIGNATURE):
        raise ComparisonError(f"{label}: not a PNG file")
    try:
        with Image.open(io.BytesIO(data)) as probe:
            if probe.format != "PNG":
                raise ComparisonError(f"{label}: not a PNG file")
            if getattr(probe, "is_animated", False):
                raise ComparisonError(f"{label}: animated PNGs are not supported")
            if probe.size != expected:
                raise ComparisonError(
                    f"{label}: PNG is {probe.size[0]}x{probe.size[1]}, expected {expected[0]}x{expected[1]}"
                )
            probe.verify()
        with Image.open(io.BytesIO(data)) as image:
            image.load()
            rgba = image.convert("RGBA")
    except ComparisonError:
        raise
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError) as exc:
        raise ComparisonError(f"{label}: unreadable PNG ({exc})") from exc
    clean = Image.frombytes("RGBA", rgba.size, rgba.tobytes())
    buffer = io.BytesIO()
    clean.save(buffer, format="PNG", optimize=False, compress_level=9)
    return buffer.getvalue()


def _validate_layer(data: Any, label: str) -> list[tuple[float, float, float, float, str]]:
    if not isinstance(data, list) or not data:
        raise ComparisonError(f"{label}: {LAYER_PATH} must be a non-empty list of paths")
    segments = []
    for index, item in enumerate(data):
        if not isinstance(item, list) or len(item) != 5:
            raise ComparisonError(f"{label}: layer path {index} must be [x0, y0, x1, y1, feature]")
        coords, feature = item[:4], item[4]
        if not all(_finite(value) for value in coords):
            raise ComparisonError(f"{label}: layer path {index} has non-finite coordinates")
        if not isinstance(feature, str) or not feature:
            raise ComparisonError(f"{label}: layer path {index} feature must be a non-empty string")
        segments.append((float(coords[0]), float(coords[1]), float(coords[2]), float(coords[3]), feature))
    return segments


def _load_input(directory: Path, label: str) -> dict[str, Any]:
    try:
        root = Path(directory).resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise ComparisonError(f"{label}: input directory not found") from exc
    if not root.is_dir():
        raise ComparisonError(f"{label}: input is not a directory")
    manifest_bytes = _read_member(root, "manifest.json", label)
    manifest = _load_json(manifest_bytes, f"{label} manifest.json")
    if not isinstance(manifest, dict):
        raise ComparisonError(f"{label}: manifest must be an object")
    version = manifest.get("schema_version")
    if type(version) is not int or version != SCHEMA_VERSION:
        raise ComparisonError(f"{label}: schema_version must be integer {SCHEMA_VERSION}")
    if manifest.get("status") != "passed":
        raise ComparisonError(f"{label}: status must be 'passed'")
    for key in ("source_sha256", "profile_sha256"):
        if not _is_sha(manifest.get(key)):
            raise ComparisonError(f"{label}: {key} must be a lowercase SHA-256 hex digest")
    params = _validate_parameters(manifest.get("parameters"), label)
    artifacts = manifest.get("artifacts")
    if not isinstance(artifacts, dict):
        raise ComparisonError(f"{label}: artifacts must be an object")
    for rel, digest in artifacts.items():
        _check_relpath(rel, label)
        if not _is_sha(digest):
            raise ComparisonError(f"{label}: artifact {rel} digest must be a lowercase SHA-256 hex digest")
    missing = [rel for rel in REQUIRED_ARTIFACTS if rel not in artifacts]
    if missing:
        raise ComparisonError(f"{label}: artifacts missing {', '.join(missing)}")

    dims = _render_dims(params["render_size"], label)
    views = {}
    for view, rel in VIEW_PATHS.items():
        data = _verified_member(root, rel, artifacts[rel], label)
        views[view] = {"source_sha256": artifacts[rel], "png": _clean_png(data, dims, f"{label} {rel}")}
    layer_bytes = _verified_member(root, LAYER_PATH, artifacts[LAYER_PATH], label)
    segments = _validate_layer(_load_json(layer_bytes, f"{label} {LAYER_PATH}"), label)
    measurements = {}
    if manifest.get("kind") == "run":
        def evidence(name):
            rel = f"qa/{name}.json"
            return _load_json(_verified_member(root, rel, artifacts[rel], label), rel)
        geometry = evidence("geometry")["submitted"]
        qa = evidence("mesh")
        slicing = evidence("slices")["reslice"]
        measurements = {
            "Triangles": f"{geometry['triangles']:,}",
            "Dimensions (X × Y × Z)": " × ".join(f"{x:.3f}" for x in geometry["dimensions_mm"])+" mm",
            "Mesh components": str(qa["connected_components"]),
            "Watertight": "Yes" if qa["is_watertight"] else "No",
            "Consistent winding": "Yes" if qa["is_winding_consistent"] else "No",
            "Model extrusion layers": str(slicing["extruding_layers"]),
            "Displayed layer height": f"{slicing['layer_z_mm']:.3f} mm",
            "Model moves in displayed layer": str(slicing["layer_moves"]),
        }
    return {
        "root": root,
        "manifest_sha256": _sha256(manifest_bytes),
        "source_sha256": manifest["source_sha256"],
        "profile_sha256": manifest["profile_sha256"],
        "parameters": params,
        "dims": dims,
        "views": views,
        "measurements": measurements,
        "layer": {"source_sha256": artifacts[LAYER_PATH], "segments": segments},
    }


def _choose_first_is_a() -> bool:
    """Random side allocation; independent of method, job path or input order semantics."""
    return secrets.randbelow(2) == 0


def _plot_frame(segment_sets: list[list[tuple[float, float, float, float, str]]]) -> dict[str, float]:
    xs = [value for segments in segment_sets for seg in segments for value in (seg[0], seg[2])]
    ys = [value for segments in segment_sets for seg in segments for value in (seg[1], seg[3])]
    min_x, max_x, min_y, max_y = min(xs), max(xs), min(ys), max(ys)
    width, height = max_x - min_x, max_y - min_y
    span = max(width, height)
    if not math.isfinite(span):
        raise ComparisonError("layer extent is too large to plot")
    if span <= 0:
        span = 1.0
    avail = PLOT_SIZE - 2 * PLOT_PAD
    scale = avail / span
    return {
        "min_x": min_x,
        "min_y": min_y,
        "max_x": max_x,
        "max_y": max_y,
        "scale_px_per_unit": scale,
        "offset_x": PLOT_PAD + (avail - width * scale) / 2,
        "offset_y": PLOT_PAD + (avail - height * scale) / 2,
    }


def _slice_svg(side: str, segments: list[tuple[float, float, float, float, str]], frame: dict[str, float], features: list[str]) -> str:
    scale = frame["scale_px_per_unit"]

    def px(x: float) -> str:
        return f"{frame['offset_x'] + (x - frame['min_x']) * scale:.2f}"

    def py(y: float) -> str:
        return f"{PLOT_SIZE - (frame['offset_y'] + (y - frame['min_y']) * scale):.2f}"

    paths: dict[str, list[str]] = {feature: [] for feature in features}
    for x0, y0, x1, y1, feature in segments:
        paths[feature].append(f"M{px(x0)} {py(y0)}L{px(x1)} {py(y1)}")
    parts = [
        f'<svg id="slice-{side}" class="slice" viewBox="0 0 {PLOT_SIZE} {PLOT_SIZE}" '
        f'width="{PLOT_SIZE}" height="{PLOT_SIZE}" role="img" aria-label="{side} layer slice">',
        f'<rect class="frame" x="0" y="0" width="{PLOT_SIZE}" height="{PLOT_SIZE}"/>',
    ]
    for index, feature in enumerate(features):
        if paths[feature]:
            parts.append(f'<path class="feature-{index}" d="{"".join(paths[feature])}"/>')
    parts.append("</svg>")
    return "".join(parts)


def _build_html(sides: dict[str, dict[str, Any]], frame: dict[str, float], features: list[str]) -> str:
    esc = html.escape
    shared = sides["A"]
    width, height = shared["dims"]
    css = [
        "body{font-family:Inter,'Segoe UI',sans-serif;max-width:1024px;margin:24px auto;padding:0 16px;background:#f6f6f4;color:#1d1d1d}",
        "h1{font-size:1.8em}h2{font-size:1.1em}code{overflow-wrap:anywhere}",
        "table{border-collapse:collapse;width:100%;background:white}td,th{text-align:left;padding:.5em;border-bottom:1px solid #ddd}",
        "input.view-choice{position:absolute;opacity:0;pointer-events:none}",
        ".selector{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0}",
        ".selector label{border:1px solid #888;border-radius:4px;padding:4px 14px;cursor:pointer}",
        ".panel{display:none}",
        ".pair{display:grid;grid-template-columns:1fr 1fr;gap:16px}",
        "figure{margin:0}figcaption{font-weight:600;margin-bottom:4px}",
        "figure img,figure svg{display:block;width:100%;height:auto;background:#fff;border:1px solid #ccc}",
        ".slice .frame{fill:#fff;stroke:none}",
        ".slice path{fill:none;stroke-width:1.5;stroke-linecap:round;vector-effect:non-scaling-stroke}",
        ".legend span{display:inline-block;margin-right:14px}",
        ".legend i{display:inline-block;width:12px;height:12px;margin-right:4px;vertical-align:middle}",
        "pre{background:#fff;border:1px solid #ccc;padding:8px;overflow:auto}",
    ]
    for view in VIEWS:
        css.append(f"#view-{view}:checked~main #panel-{view}{{display:block}}")
        css.append(f"#view-{view}:checked~nav label[for=view-{view}]{{background:#1d1d1d;color:#fff}}")
        css.append(f"#view-{view}:focus-visible~nav label[for=view-{view}]{{outline:3px solid #286a98}}")
    for index, _ in enumerate(features):
        color = PALETTE[index % len(PALETTE)]
        css.append(f".feature-{index}{{stroke:{color}}}.swatch-{index}{{background:{color}}}")

    lines = [
        "<!DOCTYPE html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; img-src data:; '
        "style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'\">",
        '<meta name="referrer" content="no-referrer">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        "<title>Blender comparison</title>",
        f"<style>{''.join(css)}</style>",
        "</head>",
        "<body>",
        "<h1>Blender comparison</h1>",
        "<p>Two anonymous results for the same source, profile and parameters. "
        "Sides A and B were allocated at random.</p>",
    ]
    for index, view in enumerate(VIEWS):
        checked = " checked" if index == 0 else ""
        lines.append(f'<input class="view-choice" type="radio" name="view" id="view-{view}"{checked}>')
    lines.append(
        '<nav class="selector" aria-label="View">'
        + "".join(f'<label for="view-{view}">{VIEW_LABELS[view]}</label>' for view in VIEWS)
        + "</nav>"
    )
    lines.append('<main id="views">')
    for view in VIEWS:
        lines.append(f'<section class="panel" id="panel-{view}"><h2>{VIEW_LABELS[view]} view</h2><div class="pair">')
        for side in SIDES:
            encoded = base64.b64encode(sides[side]["views"][view]["png"]).decode("ascii")
            lines.append(
                f'<figure><figcaption>{side}</figcaption><img id="img-{side}-{view}" '
                f'src="data:image/png;base64,{encoded}" width="{width}" height="{height}" '
                f'alt="{side} {view} view"></figure>'
            )
        lines.append("</div></section>")
    lines.append("</main>")

    lines.append('<section id="slice"><h2>Layer slice (shared scale)</h2>')
    lines.append(
        f"<p>Scale {frame['scale_px_per_unit']:.4g} px/mm for both sides. The plot spans "
        f"x {frame['min_x']:.3f} to {frame['max_x']:.3f}, y {frame['min_y']:.3f} to {frame['max_y']:.3f} mm.</p>"
    )
    lines.append(
        '<p class="legend">'
        + "".join(f'<span><i class="swatch-{index}"></i>{esc(feature)}</span>' for index, feature in enumerate(features))
        + "</p>"
    )
    lines.append('<div class="pair">')
    for side in SIDES:
        svg = _slice_svg(side, sides[side]["layer"]["segments"], frame, features)
        lines.append(f"<figure><figcaption>{side}</figcaption>{svg}</figure>")
    lines.append("</div></section>")

    if shared["measurements"]:
        lines.append('<section><h2>Independent measurements</h2><table><thead><tr>'
                     '<th>Measurement</th><th>A</th><th>B</th></tr></thead><tbody>')
        for metric in shared["measurements"]:
            cells = "".join(f"<td>{esc(sides[side]['measurements'][metric])}</td>" for side in SIDES)
            lines.append(f'<tr><th scope="row">{esc(metric)}</th>{cells}</tr>')
        lines.append("</tbody></table></section>")

    lines.append('<section id="shared"><h2>Shared inputs</h2>')
    lines.append(f"<p>Source SHA-256: <code>{esc(shared['source_sha256'])}</code><br>")
    lines.append(f"Profile SHA-256: <code>{esc(shared['profile_sha256'])}</code></p>")
    lines.append(f"<pre>{esc(json.dumps(shared['parameters'], indent=2, sort_keys=True))}</pre>")
    lines.append("</section>")
    lines.append("</body>")
    lines.append("</html>")
    return "\n".join(lines) + "\n"


def _write_new(path: Path, data: bytes) -> None:
    with open(path, "xb") as handle:
        handle.write(data)


def _write_failure(output_dir: Path, exc: BaseException) -> None:
    record = {
        "schema_version": SCHEMA_VERSION,
        "status": "failed",
        "error_type": type(exc).__name__,
        "message": str(exc),
    }
    try:
        _write_new(output_dir / "failure.json", (json.dumps(record, indent=2) + "\n").encode("utf-8"))
    except OSError:
        pass


def write_comparison(first_dir: Path, second_dir: Path, output_dir: Path) -> Path:
    """Write a blinded comparison into the new ``output_dir``; return the ``index.html`` path."""
    first_root = Path(first_dir).resolve()
    second_root = Path(second_dir).resolve()
    out = Path(output_dir)
    out_resolved = out.resolve()
    if first_root == second_root:
        raise ComparisonError("first and second inputs must be different directories")
    for root in (first_root, second_root):
        if _is_within(out_resolved, root) or _is_within(root, out_resolved):
            raise ComparisonError("output directory must not overlap an input directory")
    if out.exists() or out.is_symlink():
        raise FileExistsError(f"output directory already exists: {out}")
    out.mkdir(parents=True, exist_ok=False)

    try:
        inputs = {
            "first": _load_input(first_root, "first input"),
            "second": _load_input(second_root, "second input"),
        }
        first, second = inputs["first"], inputs["second"]
        for key in ("source_sha256", "profile_sha256"):
            if first[key] != second[key]:
                raise ComparisonError(f"{key} differs between inputs")
        if _canonical(first["parameters"]) != _canonical(second["parameters"]):
            raise ComparisonError("parameters differ between inputs")

        roles = ROLES if _choose_first_is_a() else tuple(reversed(ROLES))
        allocation = dict(zip(SIDES, roles))
        sides = {side: inputs[role] for side, role in allocation.items()}
        for view in VIEWS:
            sizes = set()
            for side in SIDES:
                with Image.open(io.BytesIO(sides[side]["views"][view]["png"])) as image:
                    sizes.add(image.size)
            if len(sizes) != 1:
                raise ComparisonError(f"{view} images differ in size between sides")

        features = sorted({seg[4] for side in SIDES for seg in sides[side]["layer"]["segments"]})
        frame = _plot_frame([sides[side]["layer"]["segments"] for side in SIDES])
        html_bytes = _build_html(sides, frame, features).encode("utf-8")

        media = []
        width, height = first["dims"]
        for side in SIDES:
            for view in VIEWS:
                entry = sides[side]["views"][view]
                media.append(
                    {
                        "side": side,
                        "kind": "view",
                        "view": view,
                        "element_id": f"img-{side}-{view}",
                        "source_path": VIEW_PATHS[view],
                        "source_sha256": entry["source_sha256"],
                        "embedded_png_sha256": _sha256(entry["png"]),
                        "width": width,
                        "height": height,
                    }
                )
            layer = sides[side]["layer"]
            media.append(
                {
                    "side": side,
                    "kind": "layer",
                    "element_id": f"slice-{side}",
                    "source_path": LAYER_PATH,
                    "source_sha256": layer["source_sha256"],
                    "segments": len(layer["segments"]),
                }
            )

        record = {
            "schema_version": SCHEMA_VERSION,
            "status": "written",
            "allocation": {"method": "secrets.randbelow(2)", "sides": allocation},
            "inputs": {
                role: {
                    "manifest_sha256": inputs[role]["manifest_sha256"],
                    "source_sha256": inputs[role]["source_sha256"],
                    "profile_sha256": inputs[role]["profile_sha256"],
                }
                for role in ROLES
            },
            "shared": {
                "source_sha256": first["source_sha256"],
                "profile_sha256": first["profile_sha256"],
                "parameters": first["parameters"],
            },
            "plot": {"features": features, **frame},
            "media": media,
            "html": {"path": "index.html", "sha256": _sha256(html_bytes)},
        }
        _write_new(out / "index.html", html_bytes)
        _write_new(out / "comparison.json", (json.dumps(record, indent=2) + "\n").encode("utf-8"))
    except Exception as exc:
        _write_failure(out, exc)
        raise
    return out / "index.html"
