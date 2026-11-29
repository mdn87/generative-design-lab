#!/usr/bin/env python3
"""Deterministic assembly of the end-to-end Mica launch hero (EXP-0016).

Combines two AI-generated inputs (a transparent subject and an atmosphere
backdrop) with a conventionally-finished, editable typography/scrim layer into
one 1600x900 deliverable. Metadata stripped so two runs reproduce byte-identical
output. AI inputs and the PNG deliverable are gitignored; this script, the
type-overlay SVG, and the manifest are the committed reproducible record.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
IN = HERE.parent / "input"
REF = HERE.parent / "reference"
ROOT = HERE.parents[3]

BG = IN / "ai-background.png"
SUBJECT = IN / "ai-subject-transparent.png"
TYPE_SVG = REF / "type-overlay.svg"

W, H = 1600, 900


def run(cmd): subprocess.run(cmd, check=True)
def sha(p: Path) -> str: return hashlib.sha256(p.read_bytes()).hexdigest()


def identify(p: Path) -> dict:
    raw = subprocess.run(["magick", "identify", "-format", "%w,%h,%[channels]", str(p)],
                         check=True, stdout=subprocess.PIPE, text=True).stdout
    w, h, ch = raw.split(",", 2)
    return {"width": int(w), "height": int(h), "channels": ch.strip()}


def entry(p: Path, role: str, step: str, origin: str) -> dict:
    return {"role": role, "path": p.relative_to(ROOT).as_posix(), "step": step, "origin": origin,
            "sha256": sha(p), "byte_size": p.stat().st_size, **identify(p)}


def main() -> None:
    artifacts = []

    # 1. backdrop -> 16:9 cover crop
    bg = HERE / "backdrop-1600x900.png"
    run(["magick", str(BG), "-resize", f"{W}x{H}^", "-gravity", "center", "-extent", f"{W}x{H}", "-strip", str(bg)])
    artifacts.append(entry(bg, "backdrop", "cover-crop AI backdrop to 1600x900", "AI (gpt-image-1)"))

    # 2. subject -> trim + scale + soft drop shadow
    sub = HERE / "subject-scaled.png"
    run(["magick", str(SUBJECT), "-trim", "+repage", "-resize", "x700", "-strip", str(sub)])
    sub_sh = HERE / "subject-shadowed.png"
    run(["magick", str(sub),
         "(", "+clone", "-background", "black", "-shadow", "60x16+12+26", ")",
         "+swap", "-background", "none", "-layers", "merge", "+repage", "-strip", str(sub_sh)])
    artifacts.append(entry(sub_sh, "subject", "trim + scale to 700px + soft drop shadow", "AI (gpt-image-1, transparent)"))

    # 3. conventional typography/scrim layer
    typ = HERE / "type-overlay.png"
    run(["magick", "-background", "none", str(TYPE_SVG), "-resize", f"{W}x{H}", "-strip", str(typ)])
    artifacts.append(entry(typ, "type-overlay", "render editable type-overlay.svg", "conventional (vector text)"))

    # 4. composite: backdrop -> shadowed subject (right) -> type/scrim (left)
    step1 = HERE / "_step1.png"
    run(["magick", str(bg), str(sub_sh), "-gravity", "SouthEast", "-geometry", "+80+24", "-compose", "over", "-composite", "-strip", str(step1)])
    final = HERE / "launch-hero-final.png"
    run(["magick", str(step1), str(typ), "-gravity", "NorthWest", "-geometry", "+0+0", "-compose", "over", "-composite", "-strip", str(final)])
    artifacts.append(entry(final, "deliverable", "composite backdrop + subject + type layer", "integrated"))
    step1.unlink()

    manifest = {
        "record_type": "deliverable_manifest",
        "schema_version": "1.0.0",
        "experiment_id": "EXP-0016",
        "canvas": [W, H],
        "type_safe_zone": {"x": 0, "y": 0, "w": 700, "h": 900, "note": "left third reserved for conventional type + scrim"},
        "ai_contribution_ledger": {
            "subject": "AI (gpt-image-1 high, background=transparent) - clean hero subject, no cutout needed",
            "backdrop": "AI (gpt-image-1 medium) - atmosphere; left negative space respected but a conventional scrim was still added for guaranteed legibility",
            "typography": "conventional - editable vector text (type-overlay.svg); NOT AI-generated, because hosted image models are unreliable for text",
            "layout_and_composite": "conventional - deterministic ImageMagick assembly (this script)",
            "grounding_shadow": "conventional - synthetic drop shadow from the subject alpha",
            "color_and_legibility_pass": "conventional - left scrim gradient"
        },
        "inputs": {"backdrop_sha256": sha(BG), "subject_sha256": sha(SUBJECT), "type_svg_sha256": sha(TYPE_SVG)},
        "artifacts": artifacts,
    }
    (HERE / "deliverable-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"ok": True, "final": sha(final)[:16], "artifacts": len(artifacts)}))


if __name__ == "__main__":
    main()
