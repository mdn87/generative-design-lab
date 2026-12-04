"""Job-owned MCP station for an agent editing one prepared mesh."""
import asyncio
from pathlib import Path
import sys
import time
import uuid

from mcp.server.fastmcp import FastMCP
from mcp.types import CallToolResult
from blender_job import Job, load, save
from blender_native import bind, call, client, export, mesh, reduce_steps, scale_steps
from blender_verify import read_stl


class Station(Job):
    def __init__(self, config):
        self.root = config.parent
        data = load(config)
        self.tools = {k:Path(v) for k,v in data["tools"].items()}
        self.limit = data["deadline"]-time.time()
        self.started = time.monotonic()
        self.params = data["parameters"]
        self.pid = data["pid"]
        self.scene = Path(data["scene"])
        self.lock = asyncio.Lock()
        self.before = load(self.root/"before.json")
        self.steps = self.root/"station-steps"
        self.steps.mkdir(exist_ok=True)

    async def once(self, name, action):
        async with self.lock:
            result = self.steps/(name+".json")
            if result.exists():
                return load(result)
            # A lost response after a mutation cannot safely be reissued.
            save(self.steps/(name+"-started.json"), {"operation":name})
            answer = await action()
            save(result,answer)
            return answer

    async def host(self, operation):
        mailbox = self.root/"host"
        save(mailbox/(operation+"-request.json"),dict(operation=operation))
        reply = mailbox/(operation+"-done.json")
        while not reply.exists():
            self.remaining()
            await asyncio.sleep(.15)
        answer = load(reply)
        if not answer["ok"]:
            raise RuntimeError(answer["error"])
        return answer["result"]


def serve(config):
    job = Station(config)
    server = FastMCP("Figure editing")
    if job.pid:
        @server.tool()
        async def inspect_figure() -> str:
            """Inspect the assigned Figure, including its triangle count and world bounds."""
            async with client(job,job.tools,job.pid,readonly=True) as reader:
                await bind(job,reader,job.scene)
                return await mesh(job,reader)

        @server.tool()
        async def reduce_figure() -> dict:
            """Reduce Figure to the job's triangle target and return before and after measurements."""
            async def reduce():
                ratio = min(1.0,job.params["triangles"]/job.before["triangles"])
                async with client(job,job.tools,job.pid) as writer:
                    await bind(job,writer,job.scene)
                    before = await mesh(job,writer)
                    for tool,args in reduce_steps(ratio):
                        await call(job,writer,tool,args)
                    after = await mesh(job,writer)
                    await call(job,writer,"file",dict(action="save_copy",path=str(job.steps/"decimated.blend")))
                    measured = await job.host("measure")
                return dict(ratio=ratio,before=before,after=after,dimensions=measured["dimensions"])
            return await job.once("reduce",reduce)

        @server.tool()
        async def size_figure() -> dict:
            """After reduction, scale Figure uniformly to the requested longest axis in mm."""
            reduced = load(job.steps/"reduce.json")
            async def resize():
                scale = job.params["size_mm"]/max(reduced["dimensions"])
                async with client(job,job.tools,job.pid) as writer:
                    await bind(job,writer,job.scene)
                    for tool,args in scale_steps(scale):
                        await call(job,writer,tool,args)
                    after = await mesh(job,writer)
                return dict(scale=scale,after=after)
            return await job.once("resize",resize)

        @server.tool(structured_output=False)
        async def figure_views() -> CallToolResult:
            """See four views of the sized Figure."""
            load(job.steps/"resize.json")
            async with client(job,job.tools,job.pid,readonly=True) as reader:
                return await call(job,reader,"look",dict(view="angles",targets=["Figure"],
                                  angles=["iso","front","right","back"],size=400,isolate=True),
                                  job.root/"native-views"/uuid.uuid4().hex,raw=True)

        @server.tool()
        async def submit_figure() -> dict:
            """Export only the sized Figure to the job's binary STL."""
            reduced, sized = load(job.steps/"reduce.json"), load(job.steps/"resize.json")
            async def deliver():
                async with client(job,job.tools,job.pid) as writer:
                    await bind(job,writer,job.scene)
                    receipt = await export(job,writer,job.root/"figure.stl")
                ratio,scale = reduced["ratio"],sized["scale"]
                save(job.root/"operations.json",dict(method="bridge",object="Figure",ratio=ratio,scale=scale,
                     steps=reduce_steps(ratio)+scale_steps(scale)+[("export", {"output":"figure.stl"})]))
                save(job.root/"edit.json",dict(pid=job.pid,before=reduced["before"],reduced=reduced["after"],
                                              after=sized["after"]))
                return {"receipt":receipt}
            return await job.once("submit",deliver)
    else:
        @server.tool()
        async def run_recipe() -> dict:
            """Apply the matched Blender decimation, scale and binary STL export to this job."""
            async def run():
                receipt = await job.host("recipe")
                return {k:{n:receipt[k][n] for n in ("object","triangles","dimensions")}
                        for k in ("before","reduced","after")}
            return await job.once("recipe",run)

    @server.tool()
    async def inspect_export() -> dict:
        """Independently read the submitted STL from disk and return its measurements."""
        path = job.root/"figure.stl"
        report = await asyncio.to_thread(read_stl,path)
        data = {k:report[k] for k in ("triangles","dimensions_mm","sha256","geometry_sha256")}
        async with job.lock:
            evidence = job.root/"inspected-export.json"
            if not evidence.exists():
                save(evidence,data)
            elif load(evidence)!=data:
                raise ValueError("Submitted export changed after inspection")
        return data
    server.run()


if __name__ == "__main__":
    serve(Path(sys.argv[1]).resolve(strict=True))
