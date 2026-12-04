"""Observe a regular two-object modifier application in an isolated Blender process."""
import asyncio
import json
from pathlib import Path
import shutil
import time
import uuid

from blender_job import SCRIPTS, blender, blender_env, digest, freeze_tools, load, save
from blender_native import bind, call, client, export, launch, snapshot


MODIFIER = "Recovery displacement"
OBJECTS = ["Figure","Companion"]
REQUIRED = {"source.json","freeze.json","protocol.json","checkpoint.blend","sessions.json","result.json","events.jsonl",
            "target/open.json","target/closed.json","target/observer.jsonl","target/refusal.json",
            "target/bounded.stl","target/export-before.json","target/export-after.json",
            "decoy/initial.json",
            *(f"{d}/start.blend" for d in ("control","target","decoy","restored")),
            *(f"{d}/{label}.{ext}" for d,label in (("control","before"),("control","applied"),("target","before"),
                                                   ("target","after"),("restored","after"),("decoy","after"))
              for ext in ("blend","json"))}


def read_observations(path):
    records = []
    with path.open("rb") as stream:
        while line := stream.readline():
            row = json.loads(line)
            records.append(dict(row, start_byte=stream.tell()-len(line), end_byte=stream.tell()))
    return records


def window_events(opened, closed, observations):
    # Blender and the coordinator can use different Windows clock sources.
    # The log length is measured by the coordinator on both sides of the call.
    return [o["state"] for o in observations if o.get("event")=="undo_pre"
            and o.get("pid")==opened["pid"] and o.get("file")==opened["file"]
            and o.get("request_id")==opened["request_id"]==closed["request_id"]
            and opened["offset"] <= o["start_byte"] < o["end_byte"] <= closed["offset"]]


def valid_control(before, applied):
    a,b = before["objects"],applied["objects"]
    if set(a)!=set(OBJECTS) or a.keys()!=b.keys() or a["Companion"]!=b["Companion"]:
        return False
    first, changed = a["Figure"], b["Figure"]
    expected = [m for m in first["modifiers"] if m["name"]==MODIFIER and m["type"]=="DISPLACE"]
    allowed = {"modifiers","vertices_sha256"}
    return (len(expected)==1 and changed["modifiers"]==[m for m in first["modifiers"] if m not in expected]
            and first["vertices_sha256"]!=changed["vertices_sha256"]
            and {k:v for k,v in first.items() if k not in allowed}=={k:v for k,v in changed.items() if k not in allowed}
            and {k:v for k,v in before.items() if k!="objects"}=={k:v for k,v in applied.items() if k!="objects"}
            and all(m["name"]!=MODIFIER for m in a["Companion"]["modifiers"]))


def classify(before, applied, after, witnesses):
    if not valid_control(before,applied):
        return None
    # A snapshot of the surviving edit also proves mutation when undo is unavailable.
    if not any(state["objects"]==applied["objects"] for state in [*witnesses,after]):
        return None
    return after==before


def findings(root, source_hash):
    def data(name):
        return load(root/name)
    sessions = data("sessions.json")
    before, applied, after = (data(name+".json") for name in ("target/before","control/applied","target/after"))
    opened, closed = data("target/open.json"), data("target/closed.json")
    log = root/"target/observer.jsonl"
    events = read_observations(log)
    witnesses = window_events(opened,closed,events)
    refusal = data("target/refusal.json")
    with (root/"events.jsonl").open(encoding="utf-8") as log_file:
        native = [event for line in log_file if (event:=json.loads(line)).get("tool")=="modifier"]
    known_error = (refusal["is_error"] is True and f"no modifier named '{MODIFIER}'" in refusal["text"]
                   and len(native)==4 and native[0].get("arguments")==dict(action="apply",objects=["Figure"],name=MODIFIER)
                   and native[1].get("error") is False and native[2].get("arguments")==dict(action="apply",objects=OBJECTS,name=MODIFIER)
                   and native[3].get("error") is True and refusal["text"]=="modifier: "+native[3]["text"])
    measured = classify(before,applied,after,witnesses) if known_error else None
    claim = None
    if "The scene was rolled back." in refusal["text"]:
        claim = True
    elif "Rollback was not possible" in refusal["text"]:
        claim = False
    checkpoint_hash = digest(root/"checkpoint.blend")
    export_before, export_after = data("target/export-before.json"),data("target/export-after.json")
    source = data("source.json")
    checks = dict(
        distinct_sessions=len(sessions)==4 and len(set(sessions.values()))==4 and all(type(v) is int and v>0 for v in sessions.values()),
        window_bound=opened["pid"]==sessions["target"] and opened["tick"]<closed["tick"]
                     and opened["request_id"]==closed["request_id"] and len(opened["request_id"])==32
                     and 0<=opened["offset"]<=closed["offset"]<=log.stat().st_size
                     and any(e["event"]=="loaded" and e["pid"]==opened["pid"] and e["file"]==opened["file"]
                             and e["end_byte"]<=opened["offset"] for e in events),
        identical_starts=before==data("control/before.json") and all(digest(root/d/"start.blend")==checkpoint_hash
                                                                     for d in ("control","target","restored")),
        single_object_control=valid_control(before,applied),
        expected_refusal=known_error,
        mutation_observed=measured is not None,
        independent_checkpoint_restored=data("restored/after.json")==before,
        decoy_unchanged=before!=data("decoy/initial.json")==data("decoy/after.json"),
        external_export_retained=export_before["sha256"]==export_after["sha256"]==digest(root/"target/bounded.stl")
                                 and export_before["geometry_sha256"]==export_after["geometry_sha256"],
        source_intact=source["sha256"]==source_hash==digest(root/source["snapshot"]),
    )
    return dict(checks=checks,automatic_rollback=measured,bridge_reported_rollback=claim,
                pre_undo_mutation_observed=any(s["objects"]==applied["objects"] for s in witnesses) and valid_control(before,applied),
                undo_pre_samples=len(witnesses),post_call_matches_baseline=after==before)


def verify_packet(directory, manifest):
    inventory = manifest["artifacts"]
    if not REQUIRED.issubset(inventory):
        raise ValueError("Incomplete partial-edit recovery evidence")
    snapshot_path = load(directory/"source.json")["snapshot"]
    if snapshot_path not in inventory or not snapshot_path.startswith("input/"):
        raise ValueError("Missing sealed source snapshot")
    result = findings(directory,manifest["source_sha256"])
    if (result!=load(directory/"result.json") or result["checks"]!=manifest["checks"]
            or result["automatic_rollback"] is not manifest.get("automatic_rollback")
            or not all(result["checks"].values())):
        raise ValueError("Partial-edit recovery evidence disagrees with the manifest")


async def trial(job, tools):
    from blender_verify import read_stl
    root = job.root
    control,target,decoy,restored = (root/name for name in ("control","target","decoy","restored"))
    request = {"action":"apply","name":MODIFIER}
    async with client(job,tools) as supervisor:
        decoy_pid = await launch(job,supervisor,decoy/"start.blend")
        control_pid = await launch(job,supervisor,control/"start.blend")
        async with client(job,tools,control_pid) as session:
            await bind(job,session,control/"start.blend")
            await snapshot(job,tools,session,control,"before",measure="recovery-state")
            await call(job,session,"modifier",dict(request,objects=["Figure"]))
            await snapshot(job,tools,session,control,"applied",measure="recovery-state")
        target_pid = await launch(job,supervisor,target/"start.blend")
        async with client(job,tools,target_pid) as session:
            await bind(job,session,target/"start.blend")
            await export(job,session,target/"bounded.stl")
            save(target/"export-before.json",await asyncio.to_thread(read_stl,target/"bounded.stl"))
            await snapshot(job,tools,session,target,"before",measure="recovery-state")
            request_id = uuid.uuid4().hex
            observer = target/"observer.jsonl"
            save(target/"open.json",dict(pid=target_pid,file=str(target/"start.blend"),request_id=request_id,
                                         tick=time.monotonic_ns(),offset=observer.stat().st_size))
            try:
                response = await call(job,session,"modifier",dict(request,objects=OBJECTS))
            except RuntimeError as exc:
                response = str(exc)
                is_error = True
            else:
                is_error = False
            finally:
                save(target/"closed.json",dict(request_id=request_id,tick=time.monotonic_ns(),offset=observer.stat().st_size))
            save(target/"refusal.json",dict(is_error=is_error,text=response))
            await snapshot(job,tools,session,target,"after",measure="recovery-state")
        restored_pid = await launch(job,supervisor,restored/"start.blend")
        async with client(job,tools,restored_pid) as session:
            await bind(job,session,restored/"start.blend")
            await snapshot(job,tools,session,restored,"after",measure="recovery-state")
        async with client(job,tools,decoy_pid) as session:
            await bind(job,session,decoy/"start.blend")
            await snapshot(job,tools,session,decoy,"after",measure="recovery-state")
        save(root/"sessions.json",dict(control=control_pid,target=target_pid,decoy=decoy_pid,restored=restored_pid))
    save(target/"export-after.json",read_stl(target/"bounded.stl"))


def run(args,job):
    from blender_workflow import prepare, source_copy
    source = source_copy(job,args.input)
    _,tools = freeze_tools(args,job,need_orca=False)
    root = job.root
    for d in ("base","target","control","decoy","restored"):
        (root/d).mkdir()
    save(root/"protocol.json",dict(version=1, first_object="Figure",second_object="Companion",modifier=MODIFIER,
         control="Apply the displacement to Figure only. Measure its raw vertex positions and modifier stack.",
         trial="Apply the same named modifier to both objects in one typed call. Companion has no such modifier.",
         observation="Record raw scene state in undo_pre, compare the independent post-call snapshot with baseline, and restore a fresh checkpoint."))
    base,_ = prepare(job,tools,source,root/"base","original")
    blender(job,tools,"target-fixture","rollback-fixture","target",root/"checkpoint.blend",scene=base)
    for name in ("target","control","restored"):
        shutil.copyfile(root/"checkpoint.blend",root/name/"start.blend")
    decoy = root/"decoy"
    blender(job,tools,"decoy-fixture","rollback-fixture","decoy",decoy/"start.blend")
    blender(job,tools,"decoy-initial","recovery-state",decoy/"initial.json",scene=decoy/"start.blend")
    startup = Path(blender_env(job)["BLENDER_USER_SCRIPTS"])/"startup"
    startup.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(SCRIPTS/"blender_undo_observer.py",startup/"blender_undo_observer.py")
    save(startup/"observation.json",{"target":str(root/"target")})
    (root/"target/observer.jsonl").touch(exist_ok=False)
    asyncio.run(trial(job,tools))
    result = findings(root,digest(args.input))
    save(root/"result.json",result)
    job.record.update(checks=result["checks"],automatic_rollback=result["automatic_rollback"])
    failed = [key for key,value in result["checks"].items() if not value]
    if failed:
        raise ValueError("Inconclusive or incomplete recovery observation: "+", ".join(failed))
