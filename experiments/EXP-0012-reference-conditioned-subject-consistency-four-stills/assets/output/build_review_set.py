#!/usr/bin/env python3
"""Build deterministic 1024 review exports and a four-up contact sheet."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
RUNS = [ROOT / "runs" / f"RUN-0012-{number:03d}" for number in range(1, 5)]
CONTACT = ROOT / "assets" / "output" / "four-up-contact-sheet.png"
MANIFEST = ROOT / "assets" / "output" / "review-set-manifest.json"

def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main() -> None:
    records = []
    reviews = []
    for number, run in enumerate(RUNS, start=1):
        native = run / "output" / "native.png"
        review = run / "output" / "review-1024.png"
        native_hash = sha(native)
        subprocess.run(["magick", str(native), "-resize", "1024x1024!", "-strip", str(review)], check=True)
        if sha(native) != native_hash:
            raise ValueError("Native evidence changed")
        reviews.append(review)
        records.append({
            "run_id": f"RUN-0012-{number:03d}",
            "native": {"path": str(native.relative_to(ROOT)).replace("\\", "/"), "sha256": native_hash, "byte_size": native.stat().st_size, "width": 1254, "height": 1254},
            "review": {"path": str(review.relative_to(ROOT)).replace("\\", "/"), "sha256": sha(review), "byte_size": review.stat().st_size, "width": 1024, "height": 1024},
        })
    subprocess.run(
        ["magick", "montage", *map(str, reviews), "-tile", "2x2", "-geometry", "+0+0", "-strip", str(CONTACT)],
        check=True,
    )
    manifest = {
        "record_type": "four_still_review_set_manifest",
        "schema_version": "1.0.0",
        "experiment_id": "EXP-0012",
        "runs": records,
        "contact_sheet": {"path": "assets/output/four-up-contact-sheet.png", "sha256": sha(CONTACT), "byte_size": CONTACT.stat().st_size, "width": 2048, "height": 2048, "order": "row_major"},
        "transform": "Lanczos resize to 1024 square, metadata strip, deterministic 2 x 2 assembly",
        "post_generation_semantic_retouch_operations": 0,
    }
    MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")

if __name__ == "__main__":
    main()
