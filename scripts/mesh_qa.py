#!/usr/bin/env python3
"""Deterministic mesh quality check for imported 3D benchmark outputs.

Given a mesh file (GLB/OBJ/STL/PLY), report the objective geometry facts that back the
EXP-0017 success criteria: polygon count, manifold/watertight state, connected components,
bounding-box dimensions versus a scale target, and whether UVs / textures are present. This
is the automated half of scoring; a human still judges fidelity and unseen-side plausibility.

No GPU and no network: runs locally against files pulled from the rented-GPU network volume.
Requires ``trimesh`` (an optional evaluation-lane dependency, not part of the core lab env).

Usage:
    python scripts/mesh_qa.py /vol/out/spar3d/mica.glb --scale-target-mm 120 --out qa.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _concat(scene_or_mesh: Any) -> Any:
    """Return a single Trimesh from a loaded scene or mesh."""
    import trimesh

    if isinstance(scene_or_mesh, trimesh.Scene):
        if not scene_or_mesh.geometry:
            raise ValueError("Scene contains no geometry.")
        return trimesh.util.concatenate(tuple(scene_or_mesh.geometry.values()))
    return scene_or_mesh


def _has_uv(scene_or_mesh: Any) -> bool:
    import trimesh

    meshes = (
        scene_or_mesh.geometry.values()
        if isinstance(scene_or_mesh, trimesh.Scene)
        else [scene_or_mesh]
    )
    for mesh in meshes:
        visual = getattr(mesh, "visual", None)
        uv = getattr(visual, "uv", None)
        if uv is not None and len(uv) > 0:
            return True
    return False


def _has_texture(scene_or_mesh: Any) -> bool:
    import trimesh

    meshes = (
        scene_or_mesh.geometry.values()
        if isinstance(scene_or_mesh, trimesh.Scene)
        else [scene_or_mesh]
    )
    for mesh in meshes:
        visual = getattr(mesh, "visual", None)
        material = getattr(visual, "material", None)
        if material is not None:
            return True
    return False


def analyze_mesh(path: str | Path, scale_target_mm: float | None = None) -> dict[str, Any]:
    """Pure analysis: load a mesh file and return objective QA facts. No side effects."""
    import trimesh

    path = Path(path)
    loaded = trimesh.load(path, force="scene")
    mesh = _concat(loaded)
    # Textured exports (GLB/OBJ with UVs) duplicate vertices along UV seams, which makes every
    # UV island look like a separate body and breaks watertightness. Topology is judged on the
    # position-welded mesh; UV/material facts are still read from `loaded` below.
    mesh = mesh.copy()
    mesh.merge_vertices(merge_tex=True, merge_norm=True)

    extents = [round(float(v), 4) for v in mesh.extents]  # x, y, z bounding-box size
    body_count = int(mesh.body_count) if hasattr(mesh, "body_count") else len(mesh.split(only_watertight=False))

    result: dict[str, Any] = {
        "file": path.name,
        "format": path.suffix.lower().lstrip("."),
        "sha256": sha256_file(path),
        "byte_size": path.stat().st_size,
        "vertex_count": int(len(mesh.vertices)),
        "face_count": int(len(mesh.faces)),
        "connected_components": body_count,
        "is_watertight": bool(mesh.is_watertight),
        "is_winding_consistent": bool(mesh.is_winding_consistent),
        "euler_number": int(mesh.euler_number),
        "bbox_extents": extents,
        "bbox_longest_axis": round(float(max(mesh.extents)), 4),
        "volume": round(float(mesh.volume), 6) if mesh.is_watertight else None,
        "area": round(float(mesh.area), 6),
        "has_uv": _has_uv(loaded),
        "has_texture_or_material": _has_texture(loaded),
        "duplicate_faces": int(len(mesh.faces) - len(mesh.unique_faces())) if hasattr(mesh, "unique_faces") else None,
        "degenerate_faces": int((~mesh.nondegenerate_faces()).sum()) if hasattr(mesh, "nondegenerate_faces") else None,
    }

    # Objective flags backing EXP-0017 C01/C02. Human review still owns fidelity (C01 score).
    flags: list[str] = []
    if not result["is_watertight"]:
        flags.append("not-watertight: needs repair before slicing")
    if not result["is_winding_consistent"]:
        flags.append("inconsistent-winding: normals may be flipped")
    if result["connected_components"] > 1:
        flags.append(f"multi-body: {result['connected_components']} components (check intended separation)")
    if not result["has_uv"]:
        flags.append("no-uv: texturing/PBR evidence weak")
    if scale_target_mm is not None:
        longest = result["bbox_longest_axis"]
        result["scale_target_mm"] = scale_target_mm
        # Meshes are unitless; report the scale factor to hit the target on the longest axis.
        if longest > 0:
            result["scale_factor_to_target"] = round(scale_target_mm / longest, 6)
    result["flags"] = flags
    result["slicer_ready_geometry"] = result["is_watertight"] and result["is_winding_consistent"]
    return result


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mesh", help="Path to a GLB/OBJ/STL/PLY mesh.")
    parser.add_argument("--scale-target-mm", type=float, help="Intended longest-axis size in mm.")
    parser.add_argument("--out", help="Write the QA report JSON here (else print to stdout).")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    report = analyze_mesh(args.mesh, args.scale_target_mm)
    text = json.dumps(report, indent=2) + "\n"
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"Wrote {args.out}")
    else:
        print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
