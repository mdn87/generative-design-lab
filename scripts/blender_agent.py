"""Launch a disposable Codex session with only a job's named station tools."""
import json
import sys
import asyncio
import time

from blender_job import SCRIPTS, blender, load, save
from run_revision_audit import cli_command


def run_model(args, job, server, config, names, prompt, schema=None):
    workspace = job.root/"scratch"/"agent"
    workspace.mkdir(parents=True)
    settings = ['approval_policy="never"', 'model_reasoning_effort="medium"', "project_doc_max_bytes=0",
                "features.shell_tool=false", "features.multi_agent=false", "features.multi_agent_v2=false",
                'web_search="disabled"', "mcp_servers.station.command="+json.dumps(sys.executable),
                "mcp_servers.station.args="+json.dumps([str(SCRIPTS/server),str(config)]),
                "mcp_servers.station.enabled_tools="+json.dumps(names), "mcp_servers.station.required=true",
                "mcp_servers.station.startup_timeout_sec=75", "mcp_servers.station.tool_timeout_sec=300"]
    settings.extend(f'mcp_servers.station.tools.{n}.approval_mode="approve"' for n in names)
    binary = [args.codex] if args.codex else cli_command("codex")
    command = [*binary,"exec","--ignore-user-config","--skip-git-repo-check","--ephemeral","--sandbox",
               "read-only","--model",args.model,"--json","--color","never","-C",workspace,
               "--output-last-message",job.root/"answer.txt"]
    if schema:
        command.extend(["--output-schema",schema])
    for setting in settings:
        command.extend(["-c",setting])
    job.run("model", [*command,prompt])
    return (job.root/"answer.txt").read_text(encoding="utf-8").strip()


async def agent_edit(args,job,tools,scene,params):
    from blender_native import client, launch, bind

    async def run(pid):
        config = job.root/"station.json"
        allowed = (["inspect_figure","reduce_figure","size_figure","figure_views","submit_figure"]
                   if pid else ["run_recipe"])
        allowed += ["inspect_export"]
        save(config, dict(method=args.method,pid=pid,deadline=time.time()+job.remaining(),parameters=params,
                          tools={k:str(v) for k,v in tools.items()},scene=str(scene),allowed_tools=allowed))
        prompt = (f"Prepare the assigned Figure for digital slicing. Target {params['triangles']} triangles "
                  f"(keep all if the source has fewer) and a {params['size_mm']} mm longest axis. "
                  "Use the assigned tools. Inspect the actual final STL with inspect_export. "
                  "Report its measured size and triangle count, and any concern. ")
        if pid:
            prompt += ("Inspect the original. Reduce, then size Figure, review the four views and submit it for export. "
                       "Each edit returns feedback about the affected object.")
        else:
            prompt += "Run the matched Blender recipe, then inspect its export."
        # Keep long Blender subprocesses on the desktop coordinator. A model tool
        # can request only the one fixed job and reads its eventual result.
        host = job.root/"host"
        host.mkdir()
        task = asyncio.create_task(asyncio.to_thread(run_model,args,job,"blender_edit_tools.py",
                                                     config,allowed,prompt))
        operation = "measure" if pid else "recipe"
        done = host/(operation+"-done.json")
        while not task.done():
            if (host/(operation+"-request.json")).exists() and not done.exists():
                try:
                    if pid:
                        folder = job.root/"station-steps"
                        await asyncio.to_thread(blender,job,tools,"station-measure","measure",folder/"decimated.json",
                                                scene=folder/"decimated.blend")
                        value = load(folder/"decimated.json")
                    else:
                        await asyncio.to_thread(blender,job,tools,"station-recipe","recipe",job.root,
                                                params["triangles"],params["size_mm"],scene=scene)
                        value = load(job.root/"edit.json")
                    response = dict(ok=True,result=value)
                except Exception as exc:
                    response = dict(ok=False,error=str(exc))
                temporary = host/(operation+"-response.tmp")
                save(temporary,response)
                temporary.rename(done)
            await asyncio.wait({task},timeout=.15)
        await task
        if not (job.root/"inspected-export.json").is_file():
            raise ValueError("The agent did not inspect the actual export")
        if pid and not list((job.root/"native-views").glob("*/*")):
            raise ValueError("The agent did not receive the four-angle inspection")

    if args.method == "recipe":
        await run(None)
        return
    async with client(job,tools) as supervisor:
        pid = await launch(job,supervisor,scene)
        async with client(job,tools,pid,readonly=True) as reader:
            await bind(job,reader,scene)
        await run(pid)
