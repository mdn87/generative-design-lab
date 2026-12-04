"""Private on-disk job evidence, pinned desktop tools and OrcaSlicer calibration."""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import time


SCRIPTS = Path(__file__).resolve().parent
CONFIG = SCRIPTS.parent / "integrations/blender-bridge/exp0028.json"
ANGLES = ("quarter", "front", "side", "back")
REQUIRED = {"source.json", "checkpoint.blend", "before.json", "edit.json", "figure.stl",
            "replay/checkpoint.blend", "replay/before.json", "replay/edit.json", "replay/figure.stl",
            "qa/geometry.json", "qa/layer.json", "qa/mesh.json", "operations.json",
            "submitted/plate_1.gcode", "reslice/plate_1.gcode", "qa/slices.json",
            "qa/calibration.json", "freeze.json", *(f"views/{v}.png" for v in ANGLES)}
CHECKS = {"source", "checkpoint", "geometry", "replay", "slices", "views"}


def utc():
    return datetime.now(timezone.utc).isoformat()


def describe_error(error):
    if isinstance(error, BaseExceptionGroup):
        return " | ".join(describe_error(item) for item in error.exceptions)
    return str(error) or type(error).__name__


def digest(path):
    hasher = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            hasher.update(block)
    return hasher.hexdigest()


def load(path):
    return json.loads(Path(path).read_bytes())


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")


class Job:
    def __init__(self, root, kind, limit):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=False)
        self.started = time.monotonic()
        self.limit = limit
        self.record = dict(schema_version=1, kind=kind, started_at=utc(), checks={})

    def remaining(self):
        seconds = self.limit - (time.monotonic() - self.started)
        if seconds <= 0:
            raise TimeoutError(f"Job exceeded {self.limit} seconds")
        return seconds

    def event(self, operation, **fields):
        with (self.root/"events.jsonl").open("a", encoding="utf-8", newline="\n") as stream:
            stream.write(json.dumps(dict(at=utc(), elapsed=round(time.monotonic()-self.started, 3),
                                         operation=operation, **fields), ensure_ascii=False)+"\n")

    def run(self, label, args, env=None):
        args = list(map(str, args))
        self.event(label, argv=args)
        log = self.root/"logs"/(label+".log")
        log.parent.mkdir(exist_ok=True)
        with log.open("xb") as stdout:
            res = subprocess.run(args, cwd=self.root, stdin=subprocess.DEVNULL, stdout=stdout, stderr=subprocess.STDOUT,
                                 env=env, timeout=self.remaining(), check=False)
        self.event(label+"-exit", returncode=res.returncode)
        if res.returncode:
            raise RuntimeError(f"{label} exited {res.returncode}. See {log.relative_to(self.root)}")

    def finish(self, error=None):
        # Service caches and preferences are transient. Seal every other native output and receipt.
        ignored = {"scratch"}
        inventory = {p.relative_to(self.root).as_posix(): digest(p) for p in sorted(self.root.rglob("*"))
                     if p.is_file() and not p.is_symlink() and not ignored.intersection(p.relative_to(self.root).parts)}
        self.record.update(status="failed" if error else "passed", artifacts=inventory,
                           ended_at=utc(), elapsed_seconds=round(time.monotonic()-self.started, 3))
        if error:
            self.record["error"] = describe_error(error)
        save(self.root/"manifest.json", self.record)


def verified_job(directory, kind="run"):
    directory = Path(directory).resolve(strict=True)
    receipt = directory/"manifest.json"
    if receipt.is_symlink():
        raise ValueError("The manifest must be local to its job")
    data = load(receipt)
    if type(data.get("schema_version")) is not int or data["schema_version"] != 1 or data.get("kind") != kind or data.get("status") != "passed":
        raise ValueError("This job has no passing sealed manifest")
    assets = data.get("artifacts")
    if not isinstance(assets, dict) or not assets:
        raise ValueError("Empty evidence inventory")
    for rel, expected in assets.items():
        part = Path(rel)
        if part.is_absolute() or part.drive or not part.parts or ".." in part.parts or "\\" in rel or part.as_posix()!=rel:
            raise ValueError(f"Invalid evidence path {rel!r}")
        path = directory/part
        if path.resolve(strict=True) != path or not path.is_file() or digest(path) != expected:
            raise ValueError(f"Evidence changed: {rel}")
    if kind == "run" and (not REQUIRED.issubset(assets) or not CHECKS.issubset(data.get("checks", {}))
                          or not all(v is True for v in data["checks"].values())):
        raise ValueError("Incomplete verified run")
    if kind in {"qualify", "recover"}:
        common = {"distinct_sessions","decoy_unchanged","source_unchanged"}
        required = ({"visual_witness","images_delivered","target_unchanged","bounds","identity_and_mesh"}
                    if kind=="qualify" else {"refusal_observed","earlier_edit_retained","checkpoint_restored",
                                            "external_export_retained"})
        if not (common|required).issubset(data["checks"]) or not all(v is True for v in data["checks"].values()):
            raise ValueError(f"Incomplete {kind} checks")
    if kind == "pair" and not {"orders.json","comparison/comparison.json","comparison/index.html"}.issubset(assets):
        raise ValueError("Incomplete pair")
    if kind == "rollback":
        from blender_rollback import verify_packet
        verify_packet(directory,data)
    if kind == "tableforge-beacon-lantern":
        from tableforge_beacon_lantern import verify_packet
        verify_packet(directory, data)
    if kind in {"slice-diagnosis", "gryphon-repair-comparison"}:
        verify_gryphon_study(directory, kind, assets)
    if kind == "run":
        source = load(directory/"source.json")
        frozen = load(directory/"freeze.json")["configuration"]
        if (assets.get(source["snapshot"]) != source.get("sha256") or data.get("source_sha256") != source["sha256"]
                or data.get("profile_sha256") != frozen["effective_profile"]):
            raise ValueError("Manifest does not match the source or slicer configuration")
    return data


def verify_gryphon_study(directory, kind, assets):
    if "result.json" not in assets:
        raise ValueError("Missing slice study result")
    result = load(directory / "result.json")
    if kind == "slice-diagnosis":
        for arm in ("off", "on"):
            metrics = result["inputs"][arm]
            if (metrics["gcode_sha256"] != assets.get(f"{arm}/plate_1.gcode")
                    or metrics["placement_sha256"] != assets.get(f"{arm}/placement.3mf")
                    or metrics["cache_sha256"] != assets.get(metrics["cache_file"])):
                raise ValueError("Native section or toolpath evidence does not match the report")
        return
    attempts = result.get("attempts", [])
    if not attempts or not isinstance(result.get("passed"), bool):
        raise ValueError("Missing repair outcomes")
    for i, attempt in enumerate(attempts, 1):
        rel = f"attempt-{i:02d}-result.json"
        if rel not in assets or load(directory / rel) != attempt:
            raise ValueError("Repair iteration does not match its independent record")
    if result["passed"]:
        selected = f"attempt-{len(attempts):02d}"
        required = {f"{selected}/{f}" for f in ("figure.stl", "independent-shape.json", "independent/result.json",
                                                "independent-replay.json", "fresh-replay/figure.stl")}
        if result.get("selected") != selected or not required.issubset(assets):
            raise ValueError("Missing selected repair and replay")
        shape = load(directory / selected / "independent-shape.json")["geometry"]
        replay = load(directory / selected / "independent-replay.json")
        if (shape["sha256"] != assets[f"{selected}/figure.stl"] or replay["sha256"] != assets[f"{selected}/fresh-replay/figure.stl"]
                or replay["geometry_sha256"] != shape["geometry_sha256"] or attempts[-1]["checks"].get("fresh_replay") is not True):
            raise ValueError("Selected repair failed to match its fresh replay")


def checked(path, expected):
    path = Path(path).resolve(strict=True)
    if digest(path) != expected:
        raise ValueError(f"SHA-256 mismatch for {path.name}")
    return path


def blender_env(job):
    base = job.root/"scratch"/"blender"
    return dict(os.environ, BLENDER_USER_CONFIG=str(base/"config"), BLENDER_USER_SCRIPTS=str(base/"scripts"))


def blender(job, tools, label, command, *arguments, scene=None):
    argv = [tools["blender"], "-b", "-t", "4", "--factory-startup", "--disable-autoexec"]
    if scene is not None:
        argv.append(scene)
    job.run(label, [*argv, "--python-exit-code", "3", "-P", SCRIPTS/"blender_scene.py",
                    "--", command, *arguments], blender_env(job))


def installed(name, value, cfg):
    names = {"bridge": "rust-blender-mcp", "blender": "blender", "orca": "orca-slicer"}
    variables = {"bridge": "BLENDER_BRIDGE_PATH", "blender": "BLENDER_PATH", "orca": "ORCA_SLICER_PATH"}
    selected = value or os.environ.get(variables[name]) or shutil.which(names[name])
    if not selected:
        raise ValueError(f"Provide --{name} or set {variables[name]}")
    return checked(selected, cfg["sha256"][name])


def freeze_tools(args, job, need_bridge=True, need_orca=True):
    cfg = load(args.config)
    names = ["blender"] + (["bridge"] if need_bridge else []) + (["orca"] if need_orca else [])
    tools = {n: installed(n, getattr(args,n), cfg) for n in names}
    for n, filename in cfg["libraries"].items():
        if n in tools:
            checked(tools[n].parent/filename, cfg["sha256"][n+"_library"])
    packages = {}
    for name in ("mcp","Pillow","numpy","trimesh","scipy"):
        try:
            packages[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            packages[name] = None
    source_files = [*SCRIPTS.glob("blender_*.py"), SCRIPTS/"render_mesh_views.py", SCRIPTS/"mesh_qa.py",
                    SCRIPTS/"run_revision_audit.py"]
    snapshot = {"configuration_sha256": digest(args.config), "paths": {k:str(v) for k,v in tools.items()},
                "configuration": cfg, "packages": packages, "scripts": {p.name:digest(p) for p in sorted(source_files)}}
    save(job.root/"freeze.json", snapshot)
    return cfg, tools


def profiles(args, cfg, orca, job):
    destination = job.root/"profiles"
    destination.mkdir()
    kinds = ("machine", "process", "filament")
    if args.profiles:
        for name in kinds:
            filename = name+".json"
            shutil.copyfile(checked(Path(args.profiles)/filename, cfg["profile_files"][filename]), destination/filename)
    else:
        vendor = orca.parent/"resources/profiles"/cfg["profiles"]["vendor"]
        catalogue = {}
        for path in vendor.rglob("*.json"):
            value = load(path)
            if value.get("type") in kinds and value.get("name"):
                catalogue[(value["type"], value["name"])] = value
        for kind in kinds:
            name = cfg["profiles"][kind]
            chain = []
            seen = set()
            while name:
                if name in seen or (kind,name) not in catalogue:
                    raise ValueError(f"Missing or cyclic {kind} profile: {name}")
                seen.add(name)
                layer = catalogue[kind,name]
                chain.append(layer)
                name = layer.get("inherits")
            effective = {}
            for layer in reversed(chain):
                effective.update(layer)
            effective.pop("inherits", None)
            save(destination/(kind+".json"), effective)
    for filename, expected in cfg["profile_files"].items():
        checked(destination/filename, expected)
    return destination


def calibration_cube(path):
    vertices = [(0,0,0),(20,0,0),(20,20,0),(0,20,0),(0,0,20),(20,0,20),(20,20,20),(0,20,20)]
    faces = [(0,2,1),(0,3,2),(4,5,6),(4,6,7),(0,1,5),(0,5,4),
             (1,2,6),(1,6,5),(2,3,7),(2,7,6),(3,0,4),(3,4,7)]
    with path.open("xb") as f:
        f.write(b"20 mm calibration cube".ljust(80,b"\0") + struct.pack("<I",len(faces)))
        for a,b,c in faces:
            xyz = vertices[a] + vertices[b] + vertices[c]
            f.write(struct.pack("<12fH",0,0,0,*xyz,0))


def slice_file(job, label, orca, profile_dir, mesh, layer):
    from blender_verify import read_gcode
    scratch = job.root/"scratch"/label
    scratch.mkdir(parents=True)
    output = job.root/label
    output.mkdir()
    env = dict(os.environ, TEMP=str(scratch), TMP=str(scratch), TMPDIR=str(scratch))
    argv = [orca, "--datadir", scratch/"settings", "--debug", "3", "--load-settings",
            ";".join(str(profile_dir/(p+".json")) for p in ("machine","process")),
            "--load-filaments", profile_dir/"filament.json", "--arrange", "1", "--slice", "0",
            "--outputdir", output, mesh]
    job.run(label, argv, env)
    report, segments = read_gcode(output/"plate_1.gcode", layer)
    log = job.root/"logs"/(label+".log")
    with log.open(encoding="utf-8-sig", errors="replace") as f:
        warnings = [line.strip() for line in f if "[warning]" in line.lower() or "slicing warnings:" in line.lower()]
    report["slicer_warnings"] = warnings
    return report, segments
