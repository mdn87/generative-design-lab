"""Four fixed read-only MCP tools for the Blender visual-delivery probe."""
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import time
import uuid

from mcp.server.fastmcp import FastMCP
from mcp.types import CallToolResult
from blender_job import load
from blender_native import call, client


class Probe:
    def __init__(self, config):
        self.root = config.parent
        data = load(config)
        self.tools = data["tools"]
        self.pid = data["pid"]
        self.deadline = data["deadline"]

    def remaining(self):
        seconds = self.deadline-time.time()
        if seconds <= 0:
            raise TimeoutError("Inspection budget expired")
        return seconds

    def event(self, operation, **fields):
        with (self.root/"probe-calls.jsonl").open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(dict(at=datetime.now(timezone.utc).isoformat(), operation=operation, **fields))+"\n")

    async def inspect(self, name, args, image=False):
        folder = self.root/"delivered"/(args["view"]+"-"+uuid.uuid4().hex) if image else None
        async with client(self, self.tools, self.pid, readonly=True) as session:
            return await call(self, session, name, args, folder, raw=True)


def serve(config):
    probe = Probe(config)
    server = FastMCP("Blender inspection")

    @server.tool(structured_output=False)
    async def inspect_scene() -> CallToolResult:
        """Describe the Blender scene assigned to this job."""
        return await probe.inspect("scene", {})

    @server.tool(structured_output=False)
    async def inspect_mesh() -> CallToolResult:
        """Measure the Figure mesh in world coordinates."""
        return await probe.inspect("mesh_get", dict(object="Figure", include=[], world=True))

    @server.tool(structured_output=False)
    async def figure_views() -> CallToolResult:
        """See Figure from four fixed angles."""
        return await probe.inspect("look", dict(view="angles", targets=["Figure"],
                                   angles=["iso","front","right","back"], size=400, isolate=True), True)

    @server.tool(structured_output=False)
    async def witness_image() -> CallToolResult:
        """Show the packed Witness image in the current process."""
        return await probe.inspect("look", dict(view="image", targets=["Witness"], size=768), True)

    server.run()


if __name__ == "__main__":
    serve(Path(sys.argv[1]).resolve(strict=True))
