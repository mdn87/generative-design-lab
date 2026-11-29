#!/usr/bin/env python3
"""Render EXP-0007 assets and measure pixel periodicity and seam prominence."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import subprocess


RUN_DIR = Path(__file__).resolve().parents[1]
OUTPUT_DIR = RUN_DIR / "output"
FIELD_SIZE = 768
SCALES = {"small": 96, "medium": 192, "large": 256}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def run_magick(*args: str) -> None:
    subprocess.run(["magick", *args], check=True)


def render_preview(svg_path: Path, png_path: Path) -> None:
    run_magick(
        "-background",
        "none",
        str(svg_path),
        "-define",
        "png:exclude-chunks=date,time",
        str(png_path),
    )


def render_rgba(svg_path: Path, width: int, height: int) -> bytes:
    result = subprocess.run(
        [
            "magick",
            "-background",
            "none",
            str(svg_path),
            "-resize",
            f"{width}x{height}!",
            "-depth",
            "8",
            "rgba:-",
        ],
        check=True,
        stdout=subprocess.PIPE,
    )
    expected = width * height * 4
    if len(result.stdout) != expected:
        raise ValueError(
            f"Expected {expected} RGBA bytes from {svg_path.name}, got {len(result.stdout)}"
        )
    return result.stdout


def assert_render_has_content(data: bytes, svg_path: Path) -> dict[str, int]:
    pixels = len(data) // 4
    opaque_pixels = sum(data[index + 3] > 0 for index in range(0, len(data), 4))
    unique_rgba = len({data[index : index + 4] for index in range(0, len(data), 4)})
    if opaque_pixels != pixels or unique_rgba < 4:
        raise ValueError(
            f"Render sanity failed for {svg_path.name}: "
            f"opaque_pixels={opaque_pixels}/{pixels}, unique_rgba={unique_rgba}"
        )
    return {"opaque_pixels": opaque_pixels, "unique_rgba_colors": unique_rgba}


def pixel_diff(data: bytes, first: int, second: int) -> int:
    return max(abs(data[first + channel] - data[second + channel]) for channel in range(4))


def periodicity(data: bytes, size: int, repeat: int) -> dict[str, int]:
    horizontal_mismatch_pixels = 0
    vertical_mismatch_pixels = 0
    horizontal_max_channel_delta = 0
    vertical_max_channel_delta = 0
    for y in range(size):
        row = y * size
        for x in range(size - repeat):
            first = (row + x) * 4
            second = (row + x + repeat) * 4
            delta = pixel_diff(data, first, second)
            horizontal_max_channel_delta = max(horizontal_max_channel_delta, delta)
            horizontal_mismatch_pixels += delta > 0
    for y in range(size - repeat):
        first_row = y * size
        second_row = (y + repeat) * size
        for x in range(size):
            first = (first_row + x) * 4
            second = (second_row + x) * 4
            delta = pixel_diff(data, first, second)
            vertical_max_channel_delta = max(vertical_max_channel_delta, delta)
            vertical_mismatch_pixels += delta > 0
    return {
        "horizontal_mismatch_pixels": horizontal_mismatch_pixels,
        "horizontal_max_channel_delta": horizontal_max_channel_delta,
        "vertical_mismatch_pixels": vertical_mismatch_pixels,
        "vertical_max_channel_delta": vertical_max_channel_delta,
    }


def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    index = math.ceil(fraction * len(ordered)) - 1
    return ordered[max(0, min(index, len(ordered) - 1))]


def adjacent_gradient(data: bytes, a: int, b: int) -> float:
    return sum(abs(data[a + channel] - data[b + channel]) for channel in range(3)) / 3


def seam_prominence(data: bytes, size: int, repeat: int) -> dict[str, float | bool]:
    vertical_profiles = []
    for x in range(size - 1):
        total = 0.0
        for y in range(size):
            left = (y * size + x) * 4
            right = left + 4
            total += adjacent_gradient(data, left, right)
        vertical_profiles.append(total / size)

    horizontal_profiles = []
    for y in range(size - 1):
        total = 0.0
        first_row = y * size
        second_row = (y + 1) * size
        for x in range(size):
            upper = (first_row + x) * 4
            lower = (second_row + x) * 4
            total += adjacent_gradient(data, upper, lower)
        horizontal_profiles.append(total / size)

    vertical_seam_indices = [x - 1 for x in range(repeat, size, repeat)]
    horizontal_seam_indices = [y - 1 for y in range(repeat, size, repeat)]
    vertical_internal = [
        value for index, value in enumerate(vertical_profiles) if index not in vertical_seam_indices
    ]
    horizontal_internal = [
        value for index, value in enumerate(horizontal_profiles) if index not in horizontal_seam_indices
    ]
    vertical_seam_max = max(vertical_profiles[index] for index in vertical_seam_indices)
    horizontal_seam_max = max(horizontal_profiles[index] for index in horizontal_seam_indices)
    vertical_internal_p95 = percentile(vertical_internal, 0.95)
    horizontal_internal_p95 = percentile(horizontal_internal, 0.95)
    return {
        "vertical_seam_gradient_max": round(vertical_seam_max, 6),
        "vertical_internal_gradient_p95": round(vertical_internal_p95, 6),
        "vertical_seam_to_p95_ratio": round(
            vertical_seam_max / vertical_internal_p95 if vertical_internal_p95 else 0.0, 6
        ),
        "horizontal_seam_gradient_max": round(horizontal_seam_max, 6),
        "horizontal_internal_gradient_p95": round(horizontal_internal_p95, 6),
        "horizontal_seam_to_p95_ratio": round(
            horizontal_seam_max / horizontal_internal_p95 if horizontal_internal_p95 else 0.0, 6
        ),
        "passes_predeclared_threshold": (
            vertical_seam_max <= vertical_internal_p95
            and horizontal_seam_max <= horizontal_internal_p95
        ),
    }


def file_record(path: Path) -> dict[str, str | int]:
    return {
        "path": f"output/{path.name}",
        "sha256": sha256(path),
        "byte_size": path.stat().st_size,
    }


def main() -> None:
    preview_pairs = [("source-tile.svg", "source-tile-preview.png")]
    preview_pairs.extend(
        (f"repeat-{label}.svg", f"repeat-{label}-preview.png") for label in SCALES
    )
    for svg_name, png_name in preview_pairs:
        render_preview(OUTPUT_DIR / svg_name, OUTPUT_DIR / png_name)

    scale_metrics = {}
    for label, repeat in SCALES.items():
        svg_path = OUTPUT_DIR / f"repeat-{label}.svg"
        rgba = render_rgba(svg_path, FIELD_SIZE, FIELD_SIZE)
        render_sanity = assert_render_has_content(rgba, svg_path)
        repeat_metrics = periodicity(rgba, FIELD_SIZE, repeat)
        repeat_metrics.update(seam_prominence(rgba, FIELD_SIZE, repeat))
        repeat_metrics.update(render_sanity)
        repeat_metrics["repeat_size_pixels"] = repeat
        repeat_metrics["exact_periodicity_pass"] = (
            repeat_metrics["horizontal_mismatch_pixels"] == 0
            and repeat_metrics["vertical_mismatch_pixels"] == 0
        )
        scale_metrics[label] = repeat_metrics

    manifest = json.loads((OUTPUT_DIR / "component-manifest.json").read_text(encoding="utf-8"))
    tracked_assets = [OUTPUT_DIR / "source-tile.svg"]
    tracked_assets.extend(OUTPUT_DIR / f"repeat-{label}.svg" for label in SCALES)
    tracked_assets.append(OUTPUT_DIR / "component-manifest.json")
    preview_assets = [OUTPUT_DIR / pair[1] for pair in preview_pairs]
    metrics = {
        "record_type": "pattern_metrics",
        "schema_version": "1.0.0",
        "experiment_id": "EXP-0007",
        "run_id": "RUN-0007-002",
        "renderer": "ImageMagick",
        "field_size_pixels": FIELD_SIZE,
        "wrap_validation": manifest["wrap_validation"],
        "scale_metrics": scale_metrics,
        "all_exact_periodicity_pass": all(
            values["exact_periodicity_pass"] for values in scale_metrics.values()
        ),
        "all_seam_prominence_pass": all(
            values["passes_predeclared_threshold"] for values in scale_metrics.values()
        ),
        "tracked_assets": [file_record(path) for path in tracked_assets],
        "preview_assets": [file_record(path) for path in preview_assets],
    }
    metrics_path = OUTPUT_DIR / "metrics.json"
    metrics_path.write_text(
        json.dumps(metrics, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(json.dumps({"scale_metrics": scale_metrics}, indent=2))
    print(f"Wrote {metrics_path.name} and {len(preview_assets)} deterministic previews")


if __name__ == "__main__":
    main()
