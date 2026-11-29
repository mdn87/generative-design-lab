#!/usr/bin/env python3
"""Measure how close a generated mesh is to a ground-truth mesh.

When a benchmark subject has a known-correct model (e.g. the STL a figure was 3D-printed
from), reconstruction fidelity stops being a human guess and becomes a number. This tool
scale-normalizes both meshes (generated meshes are unitless and arbitrarily posed), aligns
them with ICP from several seed rotations, and reports scale-invariant geometry error:
bidirectional Chamfer distance, Hausdorff (95th pct + max), an F-score at a tolerance, and a
volume ratio. Lower Chamfer / higher F-score = closer to ground truth.

No GPU, no network. Requires trimesh, numpy, scipy (optional-eval-lane deps).

Usage:
    python scripts/mesh_compare.py generated.glb --truth gryphon.stl [--truth-extra base.stl] --out cmp.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _as_mesh(path: Path):
    import trimesh

    loaded = trimesh.load(path, force="mesh")
    if isinstance(loaded, trimesh.Scene):
        loaded = trimesh.util.concatenate(tuple(loaded.geometry.values()))
    return loaded


def _load_truth(paths: list[Path]):
    import trimesh

    meshes = [_as_mesh(p) for p in paths]
    return meshes[0] if len(meshes) == 1 else trimesh.util.concatenate(meshes)


def _normalize_points(points: np.ndarray) -> tuple[np.ndarray, float]:
    """Center at origin and scale so the RMS radius is 1 (scale-invariant)."""
    centered = points - points.mean(axis=0)
    scale = float(np.sqrt((centered ** 2).sum(axis=1).mean()))
    if scale == 0:
        scale = 1.0
    return centered / scale, scale


def _seed_rotations() -> list[np.ndarray]:
    """All 24 axis-aligned proper rotations (the cube rotation group) as 4x4 seeds.

    Generated meshes come back in arbitrary up/front conventions (Y-up vs Z-up, front +Y vs -Z),
    and the first version only tried single-axis quarter turns (10 seeds), which left out every
    composite orientation and let ICP settle in a wrong basin for some subjects.
    """
    import itertools

    seeds: list[np.ndarray] = []
    seen: set[bytes] = set()
    for perm in itertools.permutations(range(3)):
        for signs in itertools.product((1, -1), repeat=3):
            rot = np.zeros((3, 3))
            for row, (col, sgn) in enumerate(zip(perm, signs)):
                rot[row, col] = sgn
            if np.linalg.det(rot) < 0:
                continue  # reflection, not a rotation
            key = rot.round().astype(np.int8).tobytes()
            if key in seen:
                continue
            seen.add(key)
            mat = np.eye(4)
            mat[:3, :3] = rot
            seeds.append(mat)
    assert len(seeds) == 24
    return seeds


def _coarse_cost(points: np.ndarray, truth_tree, seed: np.ndarray) -> float:
    """Mean nearest-neighbour distance after applying a seed rotation (no ICP). Cheap screen."""
    moved = points @ seed[:3, :3].T
    d, _ = truth_tree.query(moved)
    return float(d.mean())


def compare(gen_path: Path, truth_paths: list[Path], samples: int = 40000, fscore_tau: float = 0.02) -> dict[str, Any]:
    """Align a generated mesh to ground truth and return scale-invariant fidelity metrics."""
    import trimesh
    from scipy.spatial import cKDTree

    gen = _as_mesh(gen_path)
    truth = _load_truth(truth_paths)

    rng = np.random.default_rng(0)  # deterministic sampling
    gen_pts = gen.sample(samples)
    truth_pts = truth.sample(samples)

    gen_n, _ = _normalize_points(np.asarray(gen_pts))
    truth_n, _ = _normalize_points(np.asarray(truth_pts))

    # Screen all 24 axis-aligned orientations cheaply on a subsample, then run ICP from the best
    # few; keep the alignment with the lowest cost. (Running ICP from every seed is slow and the
    # losers are obvious before refinement.)
    truth_tree_screen = cKDTree(truth_n)
    sub = gen_n[rng.choice(len(gen_n), size=min(6000, len(gen_n)), replace=False)]
    ranked = sorted(_seed_rotations(), key=lambda sd: _coarse_cost(sub, truth_tree_screen, sd))
    best = None
    for seed in ranked[:6]:
        try:
            matrix, aligned, cost = trimesh.registration.icp(
                gen_n, truth_n, initial=seed, max_iterations=60, reflection=False, scale=True
            )
        except Exception:
            continue
        if best is None or cost < best[0]:
            best = (float(cost), np.asarray(aligned))
    if best is None:
        raise SystemExit("ICP failed on all seeds.")
    aligned = best[1]

    # Bidirectional nearest-neighbour distances in the normalized frame.
    truth_tree = cKDTree(truth_n)
    gen_tree = cKDTree(aligned)
    d_gen_to_truth, _ = truth_tree.query(aligned)
    d_truth_to_gen, _ = gen_tree.query(truth_n)

    chamfer = float(d_gen_to_truth.mean() + d_truth_to_gen.mean())
    hausdorff95 = float(np.percentile(np.concatenate([d_gen_to_truth, d_truth_to_gen]), 95))
    hausdorff_max = float(max(d_gen_to_truth.max(), d_truth_to_gen.max()))
    # F-score: fraction within tau, precision (gen->truth) and recall (truth->gen) harmonic mean.
    precision = float((d_gen_to_truth < fscore_tau).mean())
    recall = float((d_truth_to_gen < fscore_tau).mean())
    fscore = 0.0 if precision + recall == 0 else 2 * precision * recall / (precision + recall)

    gen_vol = float(gen.volume) if gen.is_watertight else None
    truth_vol = float(truth.volume) if truth.is_watertight else None
    vol_ratio = (gen_vol / truth_vol) if (gen_vol and truth_vol) else None

    return {
        "generated": gen_path.name,
        "generated_sha256": sha256_file(gen_path),
        "truth": [p.name for p in truth_paths],
        "samples": samples,
        "fscore_tau": fscore_tau,
        "alignment_cost": round(best[0], 6),
        "chamfer": round(chamfer, 6),
        "hausdorff_p95": round(hausdorff95, 6),
        "hausdorff_max": round(hausdorff_max, 6),
        "fscore": round(fscore, 4),
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "gen_faces": int(len(gen.faces)),
        "truth_faces": int(len(truth.faces)),
        "volume_ratio_gen_over_truth": round(vol_ratio, 4) if vol_ratio else None,
        "note": "Scale-invariant (RMS-normalized). chamfer/hausdorff are unitless; lower=closer, fscore higher=closer.",
    }


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("generated", help="Generated mesh (GLB/OBJ/PLY/STL).")
    p.add_argument("--truth", required=True, action="append", help="Ground-truth mesh; repeat to combine (e.g. figure + base).")
    p.add_argument("--samples", type=int, default=40000)
    p.add_argument("--fscore-tau", type=float, default=0.02)
    p.add_argument("--out")
    return p.parse_args()


def main() -> int:
    args = parse_args()
    report = compare(Path(args.generated), [Path(t) for t in args.truth], args.samples, args.fscore_tau)
    text = json.dumps(report, indent=2) + "\n"
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"Wrote {args.out}")
    else:
        print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
