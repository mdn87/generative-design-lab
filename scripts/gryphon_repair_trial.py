"""Run a counterbalanced digital repair comparison on the sealed EXP-0028 gryphon."""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import numpy as np
from blender_job import (
    ANGLES,
    CONFIG,
    SCRIPTS,
    Job,
    checked,
    digest,
    installed,
    load,
    save,
    verified_job,
)
from blender_verify import read_gcode, read_stl
from blender_workflow import rendering
from gryphon_contour_check import native_geometry
from gryphon_mesh_sections import SourceMesh, read_binary_mesh
from gryphon_orca_probe import config_settings, placement, slice_arm
from PIL import Image

SOURCE_SHA = "0e72245784d147c91cd420c39ccfd662f121104496f96c400bedc3871be1bbd6"
PLANS = [{"op": "fill"}] + [
    {"op": "voxel", "voxel_mm": v} for v in (0.20, 0.15, 0.12, 0.25, 0.30, 0.10, 0.35)
]


def shape_metrics(path, baseline):
    geom = read_stl(path)
    points, normals = read_binary_mesh(path)
    counts, _ = SourceMesh(points).topology(normals)
    dims = geom["dimensions_mm"]
    checks = {
        "triangle_budget": 95000 <= geom["triangles"] <= 105000,
        "longest_y": abs(dims[1] - 55.3) <= 0.1 and dims[1] == max(dims),
        "other_extents": all(abs(dims[i] / baseline["dimensions_mm"][i] - 1) <= 0.02 for i in (0, 2)),
        "closed_consistent_mesh": all(
            counts[k] == 0
            for k in (
                "boundary_edges",
                "more_than_two_faces_edges",
                "two_faces_same_direction_edges",
                "degenerate_faces",
            )
        ),
    }
    return {"geometry": geom, "topology": counts, "checks": checks}


def fixed_project(source, destination, target_pose, zmin):
    """Retain Orca's actual STL import and fix the placement in a new 3MF copy."""
    pose, _, _ = placement(source)
    old_r = np.array(pose["source_to_plate_rotation_rows"])
    rot = np.array(target_pose["source_to_plate_rotation_rows"])
    new_t = np.array(target_pose["source_to_plate_translation_mm"])
    new_t[2] = -zmin
    delta = np.linalg.solve(old_r, rot)
    with zipfile.ZipFile(source) as src, zipfile.ZipFile(destination, "x") as dst:
        for member in src.infolist():
            payload = src.read(member.filename)
            if member.filename == "3D/3dmodel.model":
                tree = ET.fromstring(payload)
                (item,) = tree.findall("{*}build/{*}item")
                old = np.fromstring(item.attrib["transform"], sep=" ").reshape(4, 3)
                transform = old @ delta
                transform[3] += new_t - np.asarray(pose["source_to_plate_translation_mm"]) @ delta
                value = " ".join(format(v, ".15g") for v in transform.flat).encode("ascii")
                # Orca's importer expects the original 3MF namespace prefixes.
                payload, count = re.subn(
                    rb'(<item\b[^>]*?\btransform=")[^"]*(")', lambda m, position=value: m[1] + position + m[2], payload
                )
                if count != 1:
                    raise ValueError("Expected one 3MF build-item transform")
            dst.writestr(member, payload)
    actual, _, _ = placement(destination)
    if not pose_matches(actual, rot, new_t):
        raise ValueError("Candidate did not retain the frozen print placement")
    return actual


def pose_matches(pose, rotation, translation):
    return np.allclose(pose["source_to_plate_rotation_rows"], rotation, atol=1e-6, rtol=0) and np.allclose(
        pose["source_to_plate_translation_mm"], translation, atol=0.001, rtol=0
    )


def silhouettes(views, baseline):
    result = {}
    for name in ANGLES:
        with Image.open(views / (name + ".png")) as a, Image.open(baseline / (name + ".png")) as b:
            if a.size != b.size:
                raise ValueError("Fixed camera size changed")
            x, y = [np.asarray(i.getchannel("A")) >= 128 for i in (a, b)]
            if not x.any() or not y.any():
                raise ValueError("A silhouette is empty")
            result[name] = float(np.count_nonzero(x & y) / np.count_nonzero(x | y))
    return result


def verify_slice_settings(baseline, fixed_reference, off, on, repeat):
    # Orca emits these bookkeeping keys when an STL is saved and reopened as 3MF.
    project_metadata = {"upward_compatible_machine", "different_settings_to_system"}

    def changed(a, b):
        return {k for k in set(a) | set(b) if a.get(k) != b.get(k)}

    if (
        changed(baseline, fixed_reference) - project_metadata
        or off != fixed_reference
        or on != repeat
        or changed(off, on) != {"enable_support"}
        or off.get("enable_support") != "0"
        or on.get("enable_support") != "1"
    ):
        raise ValueError("Uncontrolled effective profile change")


def slice_metrics(job, baseline, template, tools, shape):
    profiles = baseline / "profiles"
    slice_arm(job, "import", job.root / "figure.stl", profiles, tools["orca"], arrange=True, supports=False)
    target, _, _ = placement(template)
    fixed = job.root / "fixed.3mf"
    expected = fixed_project(job.root / "import/placement.3mf", fixed, target, shape["geometry"]["min_mm"][2])
    info = {}
    caches = []
    settings = []
    for label in ("off", "on", "repeat-on"):
        slice_arm(job, label, fixed, profiles, tools["orca"], arrange=False, supports=label != "off")
        folder = job.root / label
        pose, _, _ = placement(folder / "placement.3mf")
        if not pose_matches(
            pose, expected["source_to_plate_rotation_rows"], expected["source_to_plate_translation_mm"]
        ):
            raise ValueError(f"Orca moved the candidate in {label}")
        (cache,) = (folder / "cache/1").glob("obj_*.json")
        data = load(cache)
        gcode = folder / "plate_1.gcode"
        measured, _ = read_gcode(gcode)
        settings.append(config_settings(gcode))
        log = (job.root / "logs" / (label + ".log")).read_text(encoding="utf-8", errors="replace").lower()
        info[label] = {
            "model_layers": measured["extruding_layers"],
            "model_moves": measured["positive_xy_moves"],
            "support_layers": len(data["support_layers"]),
            "floating_warning": "has floating regions" in log,
            "profile_sha256": measured["effective_sha256"],
            "cache_sha256": digest(cache),
        }
        if label != "off":
            caches.append(data["layers"])
    verify_slice_settings(
        config_settings(baseline / "submitted/plate_1.gcode"),
        config_settings(template.parent / "plate_1.gcode"),
        *settings,
    )
    first, repeat = caches
    if len(first) != len(repeat) or any(
        abs(a["slice_z"] - b["slice_z"]) > 1e-6 for a, b in zip(first, repeat)
    ):
        raise ValueError("Repeated supported slices used different planes")
    diffs = []
    for a, b in zip(first, repeat):
        diff = native_geometry(a)[0].symmetric_difference(native_geometry(b)[0])
        diffs.append(
            {
                "print_z_mm": a["print_z"],
                "different_area_mm2": diff.area,
                "bead_core_mm2": diff.buffer(-0.2).area,
            }
        )
    save(job.root / "contour-repeat.json", diffs)
    info["repeat_layers_with_bead_width_difference"] = [
        r["print_z_mm"] for r in diffs if r["bead_core_mm2"] > 1e-8
    ]
    return info


def downstream(job, baseline, template, tools, shape):
    rendering(job, tools, {"render_size": 580, "yaw": 180, "size_mm": 55.3})
    iou = silhouettes(job.root / "views", baseline / "views")
    slices = slice_metrics(job, baseline, template, tools, shape)
    checks = {
        "silhouettes": sum(iou.values()) / len(iou) >= 0.95,
        "model_layers": all(
            abs(slices[k]["model_layers"] / 201 - 1) <= 0.03 for k in ("off", "on", "repeat-on")
        ),
        "supported_slice": all(
            slices[k]["support_layers"] > 0 and not slices[k]["floating_warning"] for k in ("on", "repeat-on")
        ),
        "repeat_contours": not slices["repeat_layers_with_bead_width_difference"],
    }
    return {"silhouette_iou": iou, "slices": slices, "checks": checks}


def run_arm(method, output, baseline, template, tools):
    job = Job(output, "gryphon-repair-comparison", 600)
    source = checked(baseline / "figure.stl", SOURCE_SHA)
    original = load(baseline / "qa/geometry.json")["submitted"]
    parent = SCRIPTS / ("gryphon_" + method + "_repair.py")
    backend_env = dict(
        os.environ, BLENDER_PATH=str(tools["blender"]), BLENDER_BRIDGE_PATH=str(tools["bridge"])
    )
    attempts = []
    summary = {"method": method, "attempts": attempts, "passed": False, "source_sha256": SOURCE_SHA}
    try:
        for index, plan in enumerate(PLANS, 1):
            start = time.monotonic()
            label = f"attempt-{index:02d}"
            local = job.root / label
            plan_file = job.root / (label + ".json")
            save(plan_file, plan)
            attempt = {"iteration": index, "plan": plan, "checks": {}}
            attempts.append(attempt)
            try:
                job.run(label, [sys.executable, parent, source, local, plan_file], backend_env)
                shape = shape_metrics(local / "figure.stl", original)
                save(local / "independent-shape.json", shape)
                attempt.update(
                    checks=shape["checks"].copy(),
                    triangles=shape["geometry"]["triangles"],
                    boundary_edges=shape["topology"]["boundary_edges"],
                    nonmanifold_edges=shape["topology"]["more_than_two_faces_edges"],
                )
                if all(attempt["checks"].values()):
                    qa = Job(local / "independent", "repair-evaluation", job.remaining())
                    shutil.copyfile(local / "figure.stl", qa.root / "figure.stl")
                    measured = downstream(qa, baseline, template, tools, shape)
                    save(qa.root / "result.json", measured)
                    attempt["checks"].update(measured["checks"])
                    if all(attempt["checks"].values()):
                        job.run(
                            label + "-replay",
                            [sys.executable, parent, source, local / "fresh-replay", plan_file],
                            backend_env,
                        )
                        replay = read_stl(local / "fresh-replay/figure.stl")
                        attempt["checks"]["fresh_replay"] = (
                            replay["geometry_sha256"] == shape["geometry"]["geometry_sha256"]
                        )
                        save(local / "independent-replay.json", replay)
            except (TimeoutError, subprocess.TimeoutExpired) as error:
                attempt["error"] = str(error)
                attempt["seconds"] = round(time.monotonic() - start, 3)
                summary["stop_reason"] = "600-second arm limit"
                save(job.root / (label + "-result.json"), attempt)
                break
            except (ValueError, RuntimeError, OSError) as error:
                attempt["error"] = str(error)
                save(job.root / (label + "-error.json"), attempt)
                raise
            attempt["seconds"] = round(time.monotonic() - start, 3)
            save(job.root / (label + "-result.json"), attempt)
            print(method, label, attempt.get("checks"), attempt.get("error", ""), flush=True)
            if not attempt.get("error") and attempt["checks"] and all(attempt["checks"].values()):
                summary.update(passed=True, selected=label)
                break
            if time.monotonic() - job.started >= job.limit:
                summary["stop_reason"] = "600-second arm limit"
                break
        checked(source, SOURCE_SHA)
        summary["elapsed_seconds"] = round(time.monotonic() - job.started, 3)
        save(job.root / "result.json", summary)
    except Exception as exc:
        job.finish(exc)
        raise
    job.finish()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path, help="Sealed EXP-0028 Blender arm")
    parser.add_argument("placement", type=Path, help="Frozen control 3MF from the slice diagnosis")
    parser.add_argument("out", type=Path, help="New pair output directory")
    parser.add_argument("--order", choices=("recipe-first", "bridge-first"), required=True)
    args = parser.parse_args()
    root = args.out.resolve()
    baseline = args.baseline.resolve()
    verified_job(baseline)
    checked(baseline / "figure.stl", SOURCE_SHA)
    template = args.placement.resolve(strict=True)
    cfg = load(CONFIG)
    frozen = load(baseline / "freeze.json")["paths"]
    tools = {k: installed(k, v, cfg) for k, v in frozen.items()}
    root.mkdir(parents=True, exist_ok=False)
    methods = ["recipe", "bridge"] if args.order == "recipe-first" else ["bridge", "recipe"]
    save(
        root / "protocol.json",
        {
            "plans": PLANS,
            "order": methods,
            "source": SOURCE_SHA,
            "placement_sha256": digest(template),
            "attempts": 8,
            "arm_limit_seconds": 600,
        },
    )
    for i, method in enumerate(methods, 1):
        run_arm(method, root / f"{i}-{method}", baseline, template, tools)
    save(
        root / "result.json",
        [load(root / f"{i}-{method}/result.json") for i, method in enumerate(methods, 1)],
    )


if __name__ == "__main__":
    main()
