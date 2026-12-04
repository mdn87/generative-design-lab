"""PID-bound typed Blender calls with independently measured checkpoints."""
import asyncio
import base64
from contextlib import asynccontextmanager
from datetime import timedelta
import re

from blender_job import blender, blender_env, digest, load, save


@asynccontextmanager
async def client(job, tools, pid=None, readonly=False):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    args = ["--blender", str(tools["blender"]), "--exec", "off"]
    if pid is not None:
        args.extend(["--pid", str(pid)])
    if readonly:
        args.append("--read-only")
    params = StdioServerParameters(command=str(tools["bridge"]), args=args+["serve"], env=blender_env(job))
    (job.root/"logs").mkdir(exist_ok=True)
    with (job.root/"logs"/"bridge.log").open("a", encoding="utf-8") as err:
        async with stdio_client(params, errlog=err) as (reader, writer):
            async with ClientSession(reader, writer, read_timeout_seconds=timedelta(seconds=job.remaining())) as sess:
                await sess.initialize()
                yield sess


async def call(job, session, name, args, media=None, raw=False):
    job.event("native-request", tool=name, arguments=args)
    result = await session.call_tool(name, args, read_timeout_seconds=timedelta(seconds=job.remaining()))
    lines = [block.text for block in result.content if block.type == "text"]
    receipt = "\n".join(lines)
    images = []
    if media is not None:
        media.mkdir(parents=True)
        for block in result.content:
            if block.type == "image":
                ext = {"image/png": ".png", "image/jpeg": ".jpg"}[block.mimeType]
                path = media/(str(len(images)+1)+ext)
                path.write_bytes(base64.b64decode(block.data, validate=True))
                images.append({"path": path.relative_to(job.root).as_posix(), "sha256": digest(path)})
    job.event("native-response", tool=name, error=bool(result.isError), text=receipt, images=images)
    if result.isError:
        raise RuntimeError(f"{name}: {receipt}")
    if media is not None and not images:
        raise ValueError(f"No image delivered by {name}")
    return result if raw else receipt


async def launch(job, supervisor, scene):
    reply = await call(job, supervisor, "session", dict(action="launch", headless=True, file=str(scene)))
    match = re.search(r"\bpid (\d+)", reply)
    if not match:
        raise ValueError(f"Missing Blender process ID in {reply}")
    return int(match[1])


def scene_matches(receipt, scene):
    from pathlib import Path
    path = re.search(r"^file (.+)$", receipt, re.MULTILINE)
    if not path:
        return False
    label = path[1].strip()
    return any(Path(value).resolve() == scene.resolve()
               for value in (label,label.removesuffix(" (unsaved changes)")))


async def bind(job, session, scene):
    receipt = await call(job, session, "scene", {})
    if not scene_matches(receipt,scene):
        raise ValueError(f"Blender is not serving {scene.name}")


async def mesh(job, session):
    return await call(job, session, "mesh_get", dict(object="Figure", include=[], world=True))


async def angles(job, session, destination):
    return await call(job, session, "look", dict(view="angles", targets=["Figure"],
                      angles=["iso", "front", "right", "back"], size=400, isolate=True), destination)


async def snapshot(job, tools, session, directory, label, *, measure="measure"):
    path = directory/(label+".blend")
    await call(job, session, "file", dict(action="save_copy", path=str(path)))
    metrics = directory/(label+".json")
    await asyncio.to_thread(blender, job, tools, directory.name+"-"+label, measure, metrics, scene=path)
    return load(metrics)


def reduce_steps(ratio):
    if ratio >= 1:
        return []
    return [("modifier", dict(action="add", objects=["Figure"], type="DECIMATE", name="Reduce",
                              props=dict(decimate_type="COLLAPSE", ratio=ratio, use_collapse_triangulate=True))),
            ("modifier", dict(action="apply", objects=["Figure"], name="Reduce"))]


def scale_steps(scale):
    return [("object", dict(action="transform", objects=["Figure"], scale=[scale]*3, relative=True)),
            ("object", dict(action="apply", objects=["Figure"], options=dict(location=False, rotation=False, scale=True)))]


async def export(job, session, path):
    return await call(job, session, "export", dict(path=str(path), objects=["Figure"], selected=True,
                      options=dict(global_scale=1.0, ascii_format=False)))


async def edit(job, tools, directory, scene, initial, parameters, replay=False):
    async with client(job, tools) as supervisor:
        pid = await launch(job, supervisor, scene)
        async with client(job, tools, pid, readonly=True) as reader:
            await bind(job, reader, scene)
            before = await mesh(job, reader)
            if not re.search(rf"\b{initial['triangles']} tris\b", before):
                raise ValueError("Native inspection disagrees with the input checkpoint")
        async with client(job, tools, pid) as writer:
            await bind(job, writer, scene)
            if replay:
                operations = load(job.root/"operations.json")
                ratio, scale = operations["ratio"], operations["scale"]
            else:
                ratio = min(1.0, parameters["triangles"]/initial["triangles"])
            for name, args in reduce_steps(ratio):
                await call(job, writer, name, args)
            reduced = await mesh(job, writer)
            if not replay:
                measured = await snapshot(job, tools, writer, directory, "decimated")
                scale = parameters["size_mm"]/max(measured["dimensions"])
                save(job.root/"operations.json", dict(method="bridge", object="Figure", ratio=ratio, scale=scale,
                     steps=reduce_steps(ratio)+scale_steps(scale)+[("export", {"output":"figure.stl"})]))
            for name, args in scale_steps(scale):
                await call(job, writer, name, args)
            after = await mesh(job, writer)
            if not replay:
                await angles(job, writer, directory/"native-views")
            await export(job, writer, directory/"figure.stl")
            save(directory/"edit.json", dict(pid=pid, before=before, reduced=reduced, after=after))
