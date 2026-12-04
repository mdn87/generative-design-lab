"""Run one frozen scripted mesh-repair attempt in isolated Blender processes.

Usage: python scripts/gryphon_recipe_repair.py INPUT.stl FRESH_DIR PLAN_JSON
PLAN_JSON is a JSON object or a path to its JSON file.
"""

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path


def read_plan(value):
    plan = json.loads(value) if value.lstrip().startswith("{") else json.loads(Path(value).read_bytes())
    if plan == {"op": "fill"}:
        return plan
    if isinstance(plan, dict) and set(plan) == {"op", "voxel_mm"} and plan["op"] == "voxel":
        size = plan["voxel_mm"]
        if type(size) in (int, float) and math.isfinite(size) and size > 0:
            return plan
    raise ValueError('Expected {"op":"fill"} or {"op":"voxel","voxel_mm":positive_number}')


def worker(action, directory):
    """Runs inside Blender. Figure measurement and export settings match the lab workflow."""
    import bmesh
    import bpy

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from blender_scene import measure, write

    if action == "neighbor":
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.mesh.primitive_cube_add(size=3, location=(11, 7, -2))
        bpy.context.scene.name = "Reference workspace"
        bpy.context.active_object.name = "Figure"
        write(directory / "neighbor-before.json", {"pid": os.getpid(), "state": measure()})
        deadline = time.monotonic() + 620
        while not (directory / "scratch" / "release-neighbor").exists():
            if time.monotonic() >= deadline:
                raise TimeoutError("Coordinator did not release this reference process")
            time.sleep(0.04)
        write(directory / "neighbor-after.json", {"pid": os.getpid(), "state": measure()})
        return

    plan = json.loads((directory / "plan.json").read_bytes())
    checkpoint = directory / "checkpoint.blend"
    if action != "repair" or Path(bpy.data.filepath).resolve() != checkpoint:
        raise ValueError("Expected the job's fresh checkpoint")
    scene = bpy.context.scene
    if [obj.name for obj in scene.objects] != ["Figure"]:
        raise ValueError("Expected exactly the prepared Figure")
    obj = scene.objects["Figure"]
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    before = measure()
    if before != json.loads((directory / "before.json").read_bytes()):
        raise ValueError("Reopened checkpoint geometry disagrees with preparation")
    actual = []
    if plan["op"] == "voxel":
        modifier = obj.modifiers.new("Voxel repair", "REMESH")
        modifier.mode = "VOXEL"
        modifier.voxel_size = plan["voxel_mm"]
        bpy.ops.object.modifier_apply(modifier=modifier.name)
        actual.append({"op": "remesh", "mode": "VOXEL", "voxel_mm": plan["voxel_mm"]})
    bm = bmesh.new()
    try:
        bm.from_mesh(obj.data)
        if plan["op"] == "fill":
            faces = bmesh.ops.holes_fill(bm, edges=list(bm.edges), sides=0)["faces"]
            actual.append({"op": "fill_holes", "sides": 0, "returned_faces": len(faces)})
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.to_mesh(obj.data)
    finally:
        bm.free()
    obj.data.update()
    actual.append({"op": "recalculate_face_normals"})
    repaired = measure()
    reduced = repaired
    if repaired["triangles"] > 105000:
        ratio = 100000 / repaired["triangles"]
        modifier = obj.modifiers.new("Reduce", "DECIMATE")
        modifier.decimate_type = "COLLAPSE"
        modifier.ratio = ratio
        modifier.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier=modifier.name)
        actual.append(
            {
                "op": "decimate",
                "mode": "COLLAPSE",
                "ratio": ratio,
                "target_triangles": 100000,
            }
        )
        reduced = measure()
    longest = max(reduced["dimensions"])
    if abs(longest - 55.3) > 0.1:
        scale = 55.3 / longest
        obj.scale = (scale,) * 3
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        actual.append({"op": "apply_uniform_scale", "factor": scale, "target_longest_mm": 55.3})
    after = measure()
    result = bpy.ops.wm.stl_export(
        filepath=str(directory / "figure.stl"),
        export_selected_objects=True,
        global_scale=1.0,
        ascii_format=False,
        apply_modifiers=True,
    )
    if "FINISHED" not in result:
        raise ValueError("Blender did not complete the binary STL export")
    actual.append({"op": "export_binary_stl", "object": "Figure", "global_scale": 1.0})
    write(
        directory / "edit.json",
        {
            "method": "recipe",
            "pid": os.getpid(),
            "checkpoint": checkpoint.name,
            "before": before,
            "after_repair": repaired,
            "after_decimation": reduced,
            "after": after,
            "actual_operations": actual,
        },
    )


def run(source, directory, plan):
    from blender_job import CONFIG, Job, blender_env, digest, installed, load, save
    from blender_workflow import prepare, source_copy

    if source.suffix.lower() != ".stl":
        raise ValueError("The repair comparison accepts an STL in millimetres")
    job = Job(directory, "gryphon_recipe_repair", 600)
    root = job.root
    try:
        fallback = (
            Path(os.environ.get("ProgramFiles", "C:/Program Files"))
            / "Blender Foundation/Blender 4.4/blender.exe"
        )
        setting = os.environ.get("BLENDER_EXE") or os.environ.get("BLENDER_PATH") or shutil.which("blender")
        cfg = load(CONFIG)
        program = installed("blender", setting or (fallback if fallback.is_file() else None), cfg)
        save(root / "plan.json", plan)
        job.record.update(method="recipe", blender_sha256=cfg["sha256"]["blender"])
        snapshot = source_copy(job, source)
        checkpoint, _ = prepare(job, {"blender": program}, snapshot, root, "input")
        checkpoint_sha = digest(checkpoint)
        args = [
            str(program),
            "-b",
            "-t",
            "4",
            "--factory-startup",
            "--disable-autoexec",
        ]
        script = ["--python-exit-code", "3", "-P", str(Path(__file__).resolve()), "--"]
        scratch = root / "scratch"
        scratch.mkdir(exist_ok=True)
        neighbor_env = dict(
            blender_env(job),
            BLENDER_USER_CONFIG=str(scratch / "neighbor/config"),
            BLENDER_USER_SCRIPTS=str(scratch / "neighbor/scripts"),
        )
        with (root / "logs/neighbor.log").open("xb") as log:
            neighbor = subprocess.Popen(
                [*args, *script, "neighbor", str(root)],
                cwd=root,
                env=neighbor_env,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
            )
            try:
                while not (root / "neighbor-before.json").exists():
                    if neighbor.poll() is not None:
                        raise RuntimeError(
                            "Reference Blender process did not initialize; see logs/neighbor.log"
                        )
                    job.remaining()
                    time.sleep(0.04)
                job.run(
                    "repair",
                    [*args, checkpoint, *script, "repair", root],
                    blender_env(job),
                )
            finally:
                (scratch / "release-neighbor").touch(exist_ok=False)
                try:
                    neighbor.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    neighbor.kill()
                    neighbor.wait()
            if neighbor.returncode:
                raise RuntimeError(f"Reference Blender exited {neighbor.returncode}; see logs/neighbor.log")
        reference = load(root / "neighbor-before.json")
        edit = load(root / "edit.json")
        output = root / "figure.stl"
        with output.open("rb") as binary:
            binary.seek(80)
            facets = int.from_bytes(binary.read(4), "little")
        expected_input = job.record["source_sha256"]
        checks = {
            "source_unchanged": digest(source) == digest(snapshot) == expected_input,
            "checkpoint_unchanged": digest(checkpoint) == checkpoint_sha,
            "distinct_processes": reference["pid"] == neighbor.pid != edit["pid"],
            "neighbor_unchanged": reference == load(root / "neighbor-after.json"),
            "exported_triangle_count": facets == edit["after"]["triangles"]
            and facets > 0
            and output.stat().st_size == 84 + 50 * facets,
        }
        job.record.update(
            checks=checks,
            checkpoint_sha256=checkpoint_sha,
            output_sha256=digest(output),
            target_pid=edit["pid"],
            neighbor_pid=neighbor.pid,
        )
        if not all(checks.values()):
            raise ValueError(f"Repair receipt failed: {checks}")
    except Exception as error:
        job.finish(error)
        raise
    job.finish()


if __name__ == "__main__":
    if "--" in sys.argv and "bpy" in sys.modules:
        action, path = sys.argv[sys.argv.index("--") + 1 :]
        worker(action, Path(path))
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("input", type=Path)
        parser.add_argument("output", type=Path)
        parser.add_argument("plan", help="JSON object or path to a JSON file")
        args = parser.parse_args()
        run(args.input, args.output, read_plan(args.plan))
