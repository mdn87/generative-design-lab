"""Prepare, replay and digitally slice one mesh, or compare two sealed runs."""
import argparse
import asyncio
import json
import math
from pathlib import Path
import shutil
import struct
import sys
import time

from blender_job import (ANGLES, CONFIG, SCRIPTS, Job, blender, blender_env, calibration_cube, describe_error,
                         digest, freeze_tools, load, profiles, save, slice_file, verified_job)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def parameters(args):
    for key in ("size_mm", "layer_mm", "size_tolerance_mm", "triangle_tolerance", "yaw"):
        require(math.isfinite(getattr(args,key)), f"{key} must be finite")
    require(args.size_mm > 0 and args.layer_mm > 0 and 0 <= args.size_tolerance_mm < args.size_mm,
            "Size and layer must be positive, and size tolerance smaller than target")
    require(args.triangles >= 4 and 0 <= args.triangle_tolerance < 1, "Invalid triangle target or tolerance")
    require(64 <= args.render_size <= 2048, "Render size must be between 64 and 2048")
    values = {k:getattr(args,k) for k in ("size_mm","triangles","layer_mm","render_size","yaw")}
    values["tolerances"] = dict(size_mm=args.size_tolerance_mm, triangle_fraction=args.triangle_tolerance)
    return values


def source_copy(job, path):
    source = path.resolve(strict=True)
    require(source.is_file() and source.suffix.lower() in {".glb",".stl",".ply"},
            "Provide a self-contained GLB, STL or PLY mesh")
    folder = job.root/"input"
    folder.mkdir()
    copy = folder/("source"+source.suffix.lower())
    expected = digest(source)
    shutil.copyfile(source, copy)
    require(digest(copy) == expected, "Source changed during capture")
    if copy.suffix == ".glb":
        with copy.open("rb") as stream:
            magic, version, length, chunk_size, chunk_type = struct.unpack("<4sIIII", stream.read(20))
            require(magic==b"glTF" and version==2 and length==copy.stat().st_size and chunk_type==0x4E4F534A
                    and chunk_size <= length-20, "Invalid GLB 2.0 header")
            model = json.loads(stream.read(chunk_size))
        for item in model.get("images",[])+model.get("buffers",[]):
            uri = item.get("uri")
            require(uri is None or uri.startswith("data:"), "Pack external GLB resources before running this job")
    job.record["source_sha256"] = expected
    save(job.root/"source.json", dict(name=source.name, snapshot=copy.relative_to(job.root).as_posix(),
                                      sha256=expected, bytes=copy.stat().st_size))
    return copy


def prepare(job, tools, source, directory, label):
    checkpoint, before = directory/"checkpoint.blend", directory/"before.json"
    blender(job, tools, label+"-prepare", "prepare", source, checkpoint, before)
    return checkpoint, load(before)


def execute_edit(job, tools, directory, scene, before, params, replay=False):
    if job.record["method"] == "bridge":
        from blender_native import edit
        asyncio.run(edit(job, tools, directory, scene, before, params, replay))
    else:
        extra = [job.root/"operations.json"] if replay else []
        blender(job, tools, "replay-recipe" if replay else "recipe", "recipe", directory,
                params["triangles"], params["size_mm"], *extra, scene=scene)


def rendering(job, tools, params):
    from PIL import Image
    directory = job.root/"views"
    directory.mkdir()
    prefix = job.root/"scratch"/"fixed"
    job.run("fixed-views", [tools["blender"], "-b", "-t", "4", "--factory-startup", "--disable-autoexec",
            "--python-exit-code", "3", "-P", SCRIPTS/"render_mesh_views.py", "--", job.root/"figure.stl",
            prefix, "--size", params["render_size"], "--up", "Z", "--yaw", params["yaw"],
            "--framing-mm", params["size_mm"], "--matte"], blender_env(job))
    for name in ANGLES:
        path = directory/(name+".png")
        (prefix.parent/(prefix.name+"-"+name+".png")).rename(path)
        with Image.open(path) as image:
            require(image.format == "PNG" and image.size == (params["render_size"],)*2
                    and image.convert("RGBA").getchannel("A").getbbox(), f"Invalid {name} view")


def run_mesh(args, job):
    params = parameters(args)
    source = source_copy(job, args.input)
    from blender_verify import read_stl
    from mesh_qa import analyze_mesh
    params["driver"] = args.driver
    if args.driver == "agent":
        params["model"] = args.model
    job.record.update(method=args.method, parameters=params, operator_interventions=0)
    cfg, tools = freeze_tools(args, job, need_bridge=args.method=="bridge")
    profile_dir = profiles(args, cfg, tools["orca"], job)
    job.record["profile_sha256"] = cfg["effective_profile"]
    qa = job.root/"qa"
    qa.mkdir()
    cube = job.root/"calibration-cube.stl"
    calibration_cube(cube)
    cal, _ = slice_file(job, "calibration", tools["orca"], profile_dir, cube, 10.0)
    save(qa/"calibration.json", cal)
    require(cal["effective_sha256"] == cfg["effective_profile"] and cal["extruding_layers"] == cfg["cube_layers"],
            "Calibration cube failed the frozen profile or layer count")
    checkpoint, before = prepare(job, tools, source, job.root, "original")
    checkpoint_hash = digest(checkpoint)
    edit_start = time.monotonic()
    if args.driver == "agent":
        from blender_agent import agent_edit
        asyncio.run(agent_edit(args,job,tools,checkpoint,params))
    else:
        execute_edit(job, tools, job.root, checkpoint, before, params)
    job.record["edit_seconds"] = round(time.monotonic()-edit_start, 3)
    replay = job.root/"replay"
    replay.mkdir()
    restored, initial = prepare(job, tools, source, replay, "replay")
    checks = job.record["checks"]
    checks["checkpoint"] = before == initial and digest(checkpoint) == checkpoint_hash
    require(checks["checkpoint"], "Fresh source import differs from starting checkpoint")
    execute_edit(job, tools, replay, restored, initial, params, replay=True)
    original, repeated = (read_stl(d/"figure.stl") for d in (job.root, replay))
    save(qa/"geometry.json", dict(submitted=original, replay=repeated))
    target = min(params["triangles"], before["triangles"])
    checks["geometry"] = (abs(original["triangles"]-target) <= max(1,target*params["tolerances"]["triangle_fraction"])
                          and abs(max(original["dimensions_mm"])-params["size_mm"]) <= params["tolerances"]["size_mm"])
    checks["replay"] = (original["geometry_sha256"] == repeated["geometry_sha256"]
                        and load(replay/"edit.json")["pid"] != load(job.root/"edit.json")["pid"])
    require(checks["geometry"] and checks["replay"], "Delivered geometry or fresh-process replay failed")
    save(qa/"mesh.json", analyze_mesh(job.root/"figure.stl", params["size_mm"]))
    rendering(job, tools, params)
    checks["views"] = True
    submitted, _ = slice_file(job, "submitted", tools["orca"], profile_dir, job.root/"figure.stl", params["layer_mm"])
    independent, segments = slice_file(job, "reslice", tools["orca"], profile_dir, replay/"figure.stl", params["layer_mm"])
    save(qa/"slices.json", dict(submitted=submitted, reslice=independent))
    save(qa/"layer.json", segments)
    checks["slices"] = (all(s["effective_sha256"] == cfg["effective_profile"] and
                            s["extruding_layers"] >= 2 and s["layer_moves"] > 0 for s in (submitted,independent))
                       and submitted["extruding_layers"] == independent["extruding_layers"])
    checks["source"] = digest(args.input) == digest(source) == job.record["source_sha256"]
    require(all(checks.values()), "Source integrity or digital slicing failed. See qa/slices.json")


def compare(first, second, out):
    from blender_comparison import write_comparison
    for root in (first,second):
        verified_job(root)
    return write_comparison(first, second, out)


def one(args, kind, action):
    require(math.isfinite(args.timeout) and args.timeout > 0, "Timeout must be finite and positive")
    job = Job(args.out, kind, args.timeout)
    try:
        action(args, job)
    except BaseException as exc:
        job.finish(exc)
        raise
    job.finish()
    verified_job(job.root, kind)
    return job.root


def pair(args, job):
    from copy import copy
    orders = [("recipe","bridge")]
    results = []
    for order in orders:
        entries = {}
        for method in order:
            arm = copy(args)
            arm.method = method
            arm.out = job.root/(str(len(results)+1)+"-"+method)
            arm.timeout = min(args.timeout, job.remaining())
            try:
                root = one(arm, "run", run_mesh)
                entries[method] = {"directory":root.name, "elapsed_seconds":load(root/"manifest.json")["elapsed_seconds"],
                                   "status":"passed"}
            except Exception as exc:
                entries[method] = {"directory":arm.out.name,"status":"failed","error":describe_error(exc)}
        results.append(entries)
        if any(v["status"]!="passed" for v in entries.values()):
            save(job.root/"orders.json",results)
            raise ValueError("An arm failed. See orders.json and each arm's manifest")
        slow, fast = sorted((v["elapsed_seconds"] for v in entries.values()), reverse=True)
        if len(results) == 1 and (args.repeat or slow-fast >= 30 and (slow-fast)/slow >= .15):
            orders.append(tuple(reversed(order)))
    save(job.root/"orders.json", results)
    first = results[0]
    compare(job.root/first["recipe"]["directory"], job.root/first["bridge"]["directory"], job.root/"comparison")


def summary(directory):
    manifest = verified_job(directory)
    geometry = load(directory/"qa/geometry.json")["submitted"]
    mesh = load(directory/"qa/mesh.json")
    slices = load(directory/"qa/slices.json")["reslice"]
    return dict(schema_version=1, method=manifest["method"], parameters=manifest["parameters"],
                run_manifest_sha256=digest(directory/"manifest.json"), source_sha256=manifest["source_sha256"],
                profile_sha256=manifest["profile_sha256"], input_triangles=load(directory/"before.json")["triangles"],
                output_triangles=geometry["triangles"], dimensions_mm=geometry["dimensions_mm"],
                geometry_sha256=geometry["geometry_sha256"], fresh_replay=manifest["checks"]["replay"],
                watertight=mesh["is_watertight"], connected_components=mesh["connected_components"],
                model_extrusion_layers=slices["extruding_layers"], layer_z_mm=slices["layer_z_mm"],
                layer_moves=slices["layer_moves"], slicer_warning_count=len(slices["slicer_warnings"]),
                elapsed_seconds=manifest["elapsed_seconds"], edit_seconds=manifest["edit_seconds"])


def parser():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="command", required=True)
    for name in ("run","pair","qualify","recover"):
        p = sub.add_parser(name)
        p.add_argument("input", type=Path)
        p.add_argument("--out", required=True, type=Path)
        p.add_argument("--config", type=Path, default=CONFIG)
        for binary in ("blender","bridge","orca"):
            p.add_argument("--"+binary)
        p.add_argument("--timeout", type=float, default=7200 if name=="pair" else 1800,
                       help="Wall-clock budget in seconds")
        if name in {"run","pair"}:
            p.add_argument("--driver", choices=["direct","agent"], default="direct")
            p.add_argument("--profiles", type=Path)
            p.add_argument("--size-mm", type=float, default=55.3)
            p.add_argument("--size-tolerance-mm", type=float, default=.1)
            p.add_argument("--triangles", type=int, default=100000)
            p.add_argument("--triangle-tolerance", type=float, default=.05)
            p.add_argument("--layer-mm", type=float, default=10)
            p.add_argument("--yaw", type=float, default=180)
            p.add_argument("--render-size", type=int, default=580)
        if name == "run":
            p.add_argument("--method","--route", choices=["recipe","bridge"], default="bridge")
        if name == "pair":
            p.add_argument("--repeat", action="store_true", help="Always repeat in reverse order")
        if name == "recover":
            p.add_argument("--case",choices=["missing-modifier","partial-edit"],default="missing-modifier")
        if name in {"run","pair","qualify"}:
            p.add_argument("--codex")
            p.add_argument("--model", default="gpt-5.6-sol")
    verify = sub.add_parser("verify")
    verify.add_argument("job", type=Path)
    report = sub.add_parser("summary", help="Export measured run facts without native media or workstation paths")
    report.add_argument("job",type=Path)
    report.add_argument("--out",type=Path)
    sample = sub.add_parser("sample",help="Generate the reproducible fluted-column test mesh")
    sample.add_argument("--out",type=Path,required=True)
    page = sub.add_parser("check-page",help="Verify all comparison views in an offline browser")
    page.add_argument("directory",type=Path)
    page.add_argument("--browser",choices=["msedge","chrome","chromium"],default="msedge")
    page.add_argument("--out",type=Path)
    comparison = sub.add_parser("compare")
    comparison.add_argument("first", type=Path)
    comparison.add_argument("second", type=Path)
    comparison.add_argument("--out", type=Path, required=True)
    return cli


def main():
    args = parser().parse_args()
    try:
        if args.command == "verify":
            kind = load(args.job/"manifest.json").get("kind")
            require(kind in {"run","pair","qualify","recover","rollback","slice-diagnosis","gryphon-repair-comparison",
                             "tableforge-beacon-lantern"}, "Unknown evidence packet")
            verified_job(args.job, kind)
            print(f"Verified {kind} packet {args.job}")
        elif args.command == "compare":
            print(compare(args.first, args.second, args.out))
        elif args.command == "sample":
            from blender_sample import write_sample
            print(write_sample(args.out))
        elif args.command in {"summary","check-page"}:
            if args.command == "summary":
                measured = summary(args.job)
            else:
                from blender_page_check import check_page
                measured = check_page(args.directory,args.browser)
            if args.out:
                save(args.out,measured)
            else:
                print(json.dumps(measured,indent=2))
        else:
            kind = args.command
            if args.command=="recover" and args.case=="partial-edit":
                from blender_rollback import run as action
                kind = "rollback"
            elif args.command in {"qualify","recover"}:
                from blender_qualification import qualify, recover
                action = qualify if args.command=="qualify" else recover
            else:
                action = run_mesh if args.command=="run" else pair
            print(one(args, kind, action))
        return 0
    except Exception as exc:
        print(f"{args.command} failed: {describe_error(exc)}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
