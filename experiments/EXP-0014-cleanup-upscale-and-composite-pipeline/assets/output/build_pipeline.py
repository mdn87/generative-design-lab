#!/usr/bin/env python3
"""Deterministic finishing pipeline for EXP-0014.

Two runs, one changed variable (source masking strategy):
  RUN-0014-001  opaque source on a studio cyclorama -> multi-corner key ->
                trim -> 2x Lanczos upscale -> composite onto brand plate ->
                seeded grain -> final.
  RUN-0014-002  transparent-background source (pre-masked alpha) ->
                trim -> 2x Lanczos upscale -> composite -> seeded grain -> final.

Everything is deterministic (fixed ImageMagick -seed, metadata stripped) so two
executions reproduce byte-identical outputs, which is the repeatability evidence.
Native inputs and PNG outputs are gitignored; this script + the manifest are the
committed, reproducible record.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
IN = HERE.parent / "input"
REF = HERE.parent / "reference"

OPAQUE = IN / "mica-opaque-source.png"
TRANSPARENT = IN / "mica-transparent-source.png"
PLATE_SVG = REF / "brand-plate.svg"

GRAIN_SEED = 11
TYPE_SAFE_ZONE = {"x": 96, "y": 180, "w": 504, "h": 580, "note": "left 40% reserved for headline"}


def run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True)


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def identify(p: Path) -> dict:
    raw = subprocess.run(["magick", "identify", "-format", "%w,%h,%[channels]", str(p)],
                         check=True, stdout=subprocess.PIPE, text=True).stdout
    w, h, ch = raw.split(",", 2)
    return {"width": int(w), "height": int(h), "channels": ch.strip()}


def entry(p: Path, role: str, step: str) -> dict:
    return {"role": role, "path": p.relative_to(HERE.parents[3]).as_posix(), "step": step,
            "sha256": sha(p), "byte_size": p.stat().st_size, **identify(p)}


def grain(src: Path, out: Path) -> None:
    # subtle, deterministic film grain via a seeded gaussian layer in soft-light
    run(["magick", str(src),
         "(", "+clone", "-seed", str(GRAIN_SEED), "-attenuate", "0.28",
         "+noise", "Gaussian", "-colorspace", "Gray", ")",
         "-compose", "softlight", "-composite", "-strip", str(out)])


def composite(plate: Path, subject: Path, out: Path) -> None:
    # subject on the right, headline space on the left
    run(["magick", str(plate),
         "(", str(subject), "-resize", "x760", ")",
         "-gravity", "East", "-geometry", "+110+30", "-compose", "over", "-composite",
         "-strip", str(out)])


def main() -> None:
    artifacts = []

    # 0. render the editable brand plate
    plate = HERE / "plate.png"
    run(["magick", "-background", "none", str(PLATE_SVG), "-strip", str(plate)])
    artifacts.append(entry(plate, "brand-plate", "svg->png render 1600x1000"))

    # --- RUN-0014-001: opaque source, key the studio cyclorama ---
    r1_cut = HERE / "run1-cutout.png"
    run(["magick", str(OPAQUE), "-alpha", "set", "-fuzz", "10%", "-fill", "none",
         "-draw", "alpha 0,0 floodfill",
         "-draw", "alpha %[fx:w-1],0 floodfill",
         "-draw", "alpha 0,%[fx:h-1] floodfill",
         "-draw", "alpha %[fx:w-1],%[fx:h-1] floodfill",
         "-trim", "+repage", "-strip", str(r1_cut)])
    artifacts.append(entry(r1_cut, "run1-cutout", "multi-corner fuzz key + trim (imperfect on gradient bg)"))

    r1_up = HERE / "run1-cutout-2x.png"
    run(["magick", str(r1_cut), "-filter", "Lanczos", "-resize", "200%", "-strip", str(r1_up)])
    artifacts.append(entry(r1_up, "run1-upscaled", "2x Lanczos upscale of the keyed cutout"))

    r1_comp = HERE / "run1-composite.png"
    composite(plate, r1_up, r1_comp)
    r1_final = HERE / "run1-final.png"
    grain(r1_comp, r1_final)
    artifacts.append(entry(r1_final, "run1-final", "composite onto plate + seeded grain"))

    # --- RUN-0014-002: transparent source, no keying needed ---
    r2_up = HERE / "run2-subject-2x.png"
    run(["magick", str(TRANSPARENT), "-trim", "+repage", "-filter", "Lanczos",
         "-resize", "200%", "-strip", str(r2_up)])
    artifacts.append(entry(r2_up, "run2-upscaled", "trim + 2x Lanczos upscale of the pre-masked alpha subject"))

    r2_comp = HERE / "run2-composite.png"
    composite(plate, r2_up, r2_comp)
    r2_final = HERE / "run2-final.png"
    grain(r2_comp, r2_final)
    artifacts.append(entry(r2_final, "run2-final", "composite onto plate + seeded grain"))

    # comparison contact sheet
    sheet = HERE / "comparison-sheet.png"
    run(["magick", "montage",
         str(OPAQUE), str(r1_cut), str(r1_final),
         str(TRANSPARENT), str(r2_up), str(r2_final),
         "-tile", "3x2", "-geometry", "520x400+8+8", "-background", "#20242b",
         "-strip", str(sheet)])
    artifacts.append(entry(sheet, "comparison-sheet", "3x2: [opaque, keyed cutout, final] / [transparent, upscaled, final]"))

    manifest = {
        "record_type": "pipeline_manifest",
        "schema_version": "1.0.0",
        "experiment_id": "EXP-0014",
        "grain_seed": GRAIN_SEED,
        "type_safe_zone": TYPE_SAFE_ZONE,
        "runs": {
            "RUN-0014-001": {"strategy": "opaque-source-keyed", "steps": ["key", "trim", "upscale2x", "composite", "grain"], "manual_masking_required": True},
            "RUN-0014-002": {"strategy": "transparent-source", "steps": ["trim", "upscale2x", "composite", "grain"], "manual_masking_required": False},
        },
        "inputs": {"opaque_source_sha256": sha(OPAQUE), "transparent_source_sha256": sha(TRANSPARENT), "plate_svg_sha256": sha(PLATE_SVG)},
        "artifacts": artifacts,
    }
    (HERE / "pipeline-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"ok": True, "artifacts": len(artifacts), "run1_final": sha(r1_final)[:16], "run2_final": sha(r2_final)[:16]}))


if __name__ == "__main__":
    main()
