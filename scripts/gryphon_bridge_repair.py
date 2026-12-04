"""Apply one declared gryphon mesh repair using a PID-bound Blender bridge session.

BLENDER_PATH and BLENDER_BRIDGE_PATH select the pinned executables. Every attempt
starts from the supplied STL. The private output includes a checkpoint, exported
STL, native calls, independent measurements and the neighboring-scene check.
"""

from __future__ import annotations

import argparse
import asyncio
import math
from contextlib import AsyncExitStack
from pathlib import Path

from blender_job import (
    CONFIG,
    Job,
    blender,
    describe_error,
    digest,
    freeze_tools,
    load,
    save,
)
from blender_native import (
    bind,
    call,
    client,
    export,
    launch,
    mesh,
    reduce_steps,
    scale_steps,
    snapshot,
)
from blender_verify import read_stl
from blender_workflow import prepare, source_copy


def repair_steps(plan):
    if plan == {"op": "fill"}:
        arguments = {"op": "fill_holes"}
    elif isinstance(plan, dict) and set(plan) == {"op", "voxel_mm"} and plan["op"] == "voxel":
        width = plan["voxel_mm"]
        if type(width) not in (int, float) or not math.isfinite(width) or width <= 0:
            raise ValueError("voxel_mm must be a positive finite number")
        arguments = {"op": "remesh", "voxel_size": width}
    else:
        raise ValueError("Choose a fill plan or a voxel plan with voxel_mm")
    return [
        ("mesh_edit", {"objects": ["Figure"], **arguments}),
        ("mesh_edit", {"objects": ["Figure"], "op": "normals"}),
    ]


async def repair(job, tools, plan, checkpoint, neighbor):
    root = job.root
    target_dir = checkpoint.parent
    released = []
    records = []

    async with client(job, tools) as supervisor, AsyncExitStack() as owned:

        async def close_owned(pid):
            receipt = await call(job, supervisor, "session", {"action": "close", "pid": pid})
            if receipt.strip() != f"Closed pid {pid}":
                raise RuntimeError(f"No closure receipt for owned Blender {pid}: {receipt}")
            released.append(pid)

        neighbor_pid = await launch(job, supervisor, neighbor)
        owned.push_async_callback(close_owned, neighbor_pid)
        pid = await launch(job, supervisor, checkpoint)
        owned.push_async_callback(close_owned, pid)
        if pid == neighbor_pid:
            raise RuntimeError("The repair and neighboring sessions must be distinct")
        save(root / "sessions.json", {"target_pid": pid, "neighbor_pid": neighbor_pid, "exec": "off"})
        async with client(job, tools, neighbor_pid, readonly=True) as neighbor_reader:
            await bind(job, neighbor_reader, neighbor)
        async with client(job, tools, pid) as writer:
            await bind(job, writer, checkpoint)
            before = await mesh(job, writer)

            async def apply_all(steps):
                for tool, arguments in steps:
                    reply = await call(job, writer, tool, arguments)
                    records.append({"tool": tool, "arguments": arguments, "receipt": reply})

            await apply_all(repair_steps(plan))
            repaired = await snapshot(job, tools, writer, target_dir, "repaired")
            sized = repaired
            if repaired["triangles"] > 105_000:
                await apply_all(reduce_steps(100_000 / repaired["triangles"]))
                sized = await snapshot(job, tools, writer, target_dir, "reduced")
            longest = max(sized["dimensions"])
            if longest <= 0 or not math.isfinite(longest):
                raise ValueError("Repair has no measurable longest dimension")
            if abs(longest - 55.3) > 0.1:
                await apply_all(scale_steps(55.3 / longest))
            after = await mesh(job, writer)
            await export(job, writer, root / "figure.stl")
            save(
                root / "operations.json",
                {
                    "method": "typed PID-bound bridge",
                    "plan": plan,
                    "target_pid": pid,
                    "before": before,
                    "after": after,
                    "steps": records,
                    "before_size_correction_mm": longest,
                    "triangles_after_repair": repaired["triangles"],
                },
            )
        # Saving a copy is a typed file operation. Measure that copy with independent Blender.
        async with client(job, tools, neighbor_pid) as neighbor_writer:
            await bind(job, neighbor_writer, neighbor)
            after_neighbor = await snapshot(
                job, tools, neighbor_writer, neighbor.parent, "after", measure="recovery-state"
            )
    if sorted(released) != sorted([pid, neighbor_pid]):
        raise RuntimeError("Missing owned Blender shutdown receipt")
    return after_neighbor, released


def run(args, job):
    plan = load(args.plan)
    repair_steps(plan)
    save(job.root / "plan.json", plan)
    if args.input.suffix.lower() != ".stl":
        raise ValueError("The repair comparison takes a binary STL")
    saved = source_copy(job, args.input)
    _, tools = freeze_tools(args, job, need_bridge=True, need_orca=False)
    target = job.root / "target"
    target.mkdir()
    neighbor_dir = job.root / "neighbor"
    neighbor_dir.mkdir()
    checkpoint, original = prepare(job, tools, saved, target, "target")
    checkpoint_hash = digest(checkpoint)
    neighbor = neighbor_dir / "reference.blend"
    blender(job, tools, "neighbor-prepare", "rollback-fixture", "decoy", neighbor)
    blender(job, tools, "neighbor-inspect", "recovery-state", neighbor_dir / "before.json", scene=neighbor)
    neighbor_hash = digest(neighbor)
    after_neighbor, released = asyncio.run(repair(job, tools, plan, checkpoint, neighbor))
    blender(job, tools, "checkpoint-verify", "measure", target / "restored.json", scene=checkpoint)
    exported = read_stl(job.root / "figure.stl")
    checks = {
        "source_unchanged": digest(saved) == digest(args.input) == job.record["source_sha256"],
        "checkpoint_unchanged": digest(checkpoint) == checkpoint_hash
        and load(target / "restored.json") == original,
        "neighbor_unchanged": digest(neighbor) == neighbor_hash
        and load(neighbor_dir / "before.json") == after_neighbor,
        "export_readable": exported["triangles"] > 0,
        "owned_sessions_closed": len(released) == 2,
    }
    job.record["checks"] = checks
    save(
        job.root / "result.json",
        {
            "source_sha256": job.record["source_sha256"],
            "plan": plan,
            "checkpoint_sha256": checkpoint_hash,
            "neighbor_sha256": neighbor_hash,
            "helper_sha256": digest(__file__),
            "closed_pids": released,
            "checks": checks,
            "export": exported,
        },
    )
    if not all(checks.values()):
        raise RuntimeError(f"Repair verification failed: {checks}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--blender")
    parser.add_argument("--bridge")
    parser.add_argument("--config", type=Path, default=CONFIG)
    args = parser.parse_args()
    job = Job(args.out, "gryphon-bridge-repair", 600)
    try:
        run(args, job)
    except Exception as exc:  # noqa: BLE001 - retain any native failure in the job manifest at the CLI boundary.
        detail = describe_error(exc)
        job.finish(detail)
        parser.exit(1, detail + "\n")
    job.finish()


if __name__ == "__main__":
    main()
