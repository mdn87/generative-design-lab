"""Exercise real image delivery and independent checkpoint recovery in disposable scenes."""
import asyncio
import json
import re
import secrets
import time

from blender_job import blender, digest, freeze_tools, load, save
from blender_native import bind, call, client, export, launch, snapshot
from blender_agent import run_model


def witness(directory, other=None):
    from PIL import Image, ImageDraw, ImageFont
    code = f"{secrets.randbelow(10000):04}"
    if other:
        while code == other["code"]:
            code = f"{secrets.randbelow(10000):04}"
    shapes = {"square","circle","triangle"} - ({other["shape"]} if other else set())
    shape = secrets.choice(sorted(shapes))
    image = Image.new("RGB", (768,320), "white")
    draw = ImageDraw.Draw(image)
    if shape == "square":
        draw.rectangle((38,65,228,255), fill="black")
    elif shape == "circle":
        draw.ellipse((38,65,228,255), fill="black")
    else:
        draw.polygon([(134,52),(22,258),(245,258)], fill="black")
    draw.text((270,160), code, anchor="lm", font=ImageFont.load_default(size=159), fill="black")
    image.save(directory/"witness.png")
    return dict(code=code, shape=shape)


def fixtures(args, job):
    from blender_workflow import source_copy, prepare
    source = source_copy(job, args.input)
    _, tools = freeze_tools(args,job,need_orca=False)
    base, _ = prepare(job, tools, source, job.root, "input")
    expected = {}
    for kind in ("target","decoy"):
        folder = job.root/kind
        folder.mkdir()
        expected[kind] = witness(folder, expected.get("target"))
        blender(job, tools, "prepare-"+kind, "probe", kind, folder/"witness.png",
                folder/"start.blend", folder/"before.json", scene=base)
    save(job.root/"expected.json", expected)
    return tools, expected


def model_inspection(args, job, tools, pid):
    config = job.root/"inspector.json"
    save(config, dict(pid=pid, deadline=time.time()+job.remaining(), tools={k:str(v) for k,v in tools.items()}))
    names = ["inspect_scene","inspect_mesh","figure_views","witness_image"]
    prompt = ("Use each of the four Blender inspection tools. Put only the object name in object. "
              "Copy the world bounds printed by inspect_mesh into six numeric fields: min_x, min_y, "
              "min_z, max_x, max_y, max_z. Put the triangle count in triangles. Describe the four views "
              "in views. Read the four digits and the filled geometric shape from the Witness pixels "
              "and return them in code (string) and shape (circle, square or triangle). Use null for unknowns.")
    schema = job.root/"answer-schema.json"
    props = {k:{"type":["string","null"]} for k in ("object","views","code","shape")}
    props["triangles"] = {"type":["integer","null"]}
    for bound in ("min","max"):
        for axis in "xyz":
            props[f"{bound}_{axis}"] = {"type":["number","null"]}
    save(schema, dict(type="object", properties=props, required=list(props), additionalProperties=False))
    text = run_model(args,job,"blender_probe_tools.py",config,names,prompt,schema)
    found = re.fullmatch(r"(?:```(?:json)?\s*)?(\{.*\})(?:\s*```)?", text, re.S)
    if not found:
        raise ValueError("The model did not return a JSON answer")
    observed = json.loads(found[1])
    for field,bound in (("minimum","min"),("maximum","max")):
        observed[field] = [observed[f"{bound}_{axis}"] for axis in "xyz"]
    return observed


def check_all(job):
    failed = [k for k,v in job.record["checks"].items() if not v]
    if failed:
        raise ValueError("Failed checks: "+", ".join(failed))


async def exercise(args, job, tools, expected, recovery):
    from blender_verify import read_stl
    target, decoy = job.root/"target", job.root/"decoy"
    checks = job.record["checks"]
    async with client(job, tools) as supervisor:
        decoy_pid = await launch(job, supervisor, decoy/"start.blend")
        pid = await launch(job, supervisor, target/"start.blend")
        job.record.update(target_pid=pid, decoy_pid=decoy_pid)
        checks["distinct_sessions"] = pid != decoy_pid
        async with client(job, tools, pid, readonly=True) as reader:
            await bind(job, reader, target/"start.blend")
        async with client(job, tools, decoy_pid, readonly=True) as reader:
            await bind(job, reader, decoy/"start.blend")
        before = load(target/"before.json")
        if recovery:
            async with client(job, tools, pid) as writer:
                await call(job,writer,"object",dict(action="transform",objects=["Figure"],scale=[1.01]*3,relative=True))
                await export(job,writer,target/"bounded.stl")
                external = read_stl(target/"bounded.stl")
                changed = await snapshot(job, tools, writer, target, "before-refusal")
                try:
                    await call(job,writer,"modifier",dict(action="apply",objects=["Figure"],name="Missing detail"))
                except RuntimeError as exc:
                    job.event("expected-refusal", detail=str(exc))
                    checks["refusal_observed"] = "missing detail" in str(exc).lower()
                else:
                    checks["refusal_observed"] = False
                after = await snapshot(job, tools, writer, target, "after-refusal")
                checks["earlier_edit_retained"] = (after == changed and before != changed and
                            all(abs(changed["world"][i][i]-1.01)<1e-5 for i in range(3)))
            fresh = await launch(job, supervisor, target/"start.blend")
            async with client(job, tools, fresh) as restored:
                await bind(job,restored,target/"start.blend")
                checks["checkpoint_restored"] = (fresh!=pid and await snapshot(job,tools,restored,target,"restored")==before)
            checks["external_export_retained"] = digest(target/"bounded.stl") == external["sha256"]
            save(target/"export.json",external)
            job.record.update(restored_pid=fresh, automatic_rollback=None, post_mutation_fault_tested=False)
        else:
            job.record["model"] = args.model
            answer = await asyncio.to_thread(model_inspection,args,job,tools,pid)
            save(job.root/"observed.json", answer)
            checks["identity_and_mesh"] = answer.get("object")=="Figure" and answer.get("triangles")==before["triangles"]
            checks["bounds"] = all(isinstance(answer.get(k),list) and len(answer[k])==3 and
                    all(isinstance(a,(float,int)) and abs(a-b)<=.00101 for a,b in zip(answer[k],before[k]))
                    for k in ("minimum","maximum"))
            checks["visual_witness"] = all(answer.get(k)==v for k,v in expected["target"].items())
            records = [json.loads(l) for l in (job.root/"probe-calls.jsonl").read_text(encoding="utf-8").splitlines()]
            deliveries = [i for r in records if r["operation"]=="native-response" and not r["error"] for i in r["images"]]
            checks["images_delivered"] = (all(any(i["path"].startswith("delivered/"+v+"-") for i in deliveries)
                                         for v in ("angles","image")) and bool(answer.get("views")))
            async with client(job,tools,pid) as inspector:
                checks["target_unchanged"] = await snapshot(job,tools,inspector,target,"observed")==before
        async with client(job,tools,decoy_pid) as inspector:
            checks["decoy_unchanged"] = await snapshot(job,tools,inspector,decoy,"observed")==load(decoy/"before.json")
    checks["source_unchanged"] = digest(args.input)==job.record["source_sha256"]
    check_all(job)


def qualify(args,job):
    tools, expected = fixtures(args,job)
    asyncio.run(exercise(args,job,tools,expected,False))


def recover(args,job):
    from blender_verify import read_stl
    tools, expected = fixtures(args,job)
    job.record["recovery_routes"] = ["bridge","recipe"]
    save(job.root/"fault.json",dict(edit="Scale Figure by 1.01 and export one STL.",
         fault="Apply absent modifier Missing detail.", expected="Refusal retains prior scale and STL.",
         restore="Open the independent starting checkpoint in a fresh process."))
    asyncio.run(exercise(args,job,tools,expected,True))
    recipe = job.root/"recipe"
    recipe.mkdir()
    original = job.root/"target"/"start.blend"
    blender(job,tools,"recipe-fault","recover",recipe,scene=original)
    external = read_stl(recipe/"bounded.stl")
    for label,path in (("before-refusal",recipe/"before-refusal.blend"),("after-refusal",recipe/"after-refusal.blend"),
                       ("restored",original)):
        blender(job,tools,"recipe-"+label,"measure",recipe/(label+".json"),scene=path)
    before = load(recipe/"before-refusal.json")
    checks = job.record["checks"]
    checks["recipe_refusal"] = load(recipe/"refusal.json")["refused"]
    checks["recipe_earlier_edit_retained"] = (before==load(recipe/"after-refusal.json") and
                                         all(abs(before["world"][i][i]-1.01)<1e-5 for i in range(3)))
    checks["recipe_checkpoint_restored"] = load(recipe/"restored.json")==load(job.root/"target"/"before.json")
    checks["recipe_external_export_retained"] = digest(recipe/"bounded.stl")==external["sha256"]
    checks["matched_export"] = external["geometry_sha256"]==load(job.root/"target"/"export.json")["geometry_sha256"]
    save(recipe/"export.json",external)
    check_all(job)
