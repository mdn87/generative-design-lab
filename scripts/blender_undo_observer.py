"""Read Blender's raw scene immediately before and after undo in one disposable job."""
import hashlib
import json
import os
from pathlib import Path
import time

import bpy
from bpy.app.handlers import persistent
import numpy as np


def scene_state():
    """Only read original datablocks. An evaluated mesh can look identical on both sides of Apply."""
    scene = bpy.context.scene
    active = bpy.context.view_layer.objects.active
    objects = {}
    for obj in scene.objects:
        modifiers = []
        for mod in obj.modifiers:
            settings = {"name":mod.name,"type":mod.type}
            if mod.type == "DISPLACE":
                settings.update(strength=mod.strength, mid_level=mod.mid_level, direction=mod.direction,
                                space=mod.space, texture=mod.texture.name if mod.texture else None)
            modifiers.append(settings)
        entry = {"type":obj.type, "world":[list(row) for row in obj.matrix_world], "modifiers":modifiers}
        if obj.type == "MESH":
            mesh = obj.data
            mesh.calc_loop_triangles()
            points = np.empty(len(mesh.vertices)*3, dtype="<f4")
            faces = np.empty(len(mesh.loop_triangles)*3, dtype="<i4")
            mesh.vertices.foreach_get("co",points)
            mesh.loop_triangles.foreach_get("vertices",faces)
            entry.update(vertices=len(mesh.vertices),triangles=len(mesh.loop_triangles),
                         vertices_sha256=hashlib.sha256(points).hexdigest(),triangles_sha256=hashlib.sha256(faces).hexdigest())
        objects[obj.name] = entry
    return dict(scene=scene.name,frame=scene.frame_current,units=[scene.unit_settings.system,scene.unit_settings.scale_length],
                active=active.name if active else None,selected=sorted(o.name for o in scene.objects if o.select_get()),
                mode=bpy.context.mode,objects=objects)


def record(event):
    # Preferences and startup scripts are local to the new job. Other Blender
    # processes can see the module but never publish measurements for the target.
    config = Path(__file__).with_name("observation.json")
    if not config.is_file():
        return
    folder = Path(json.loads(config.read_bytes())["target"])
    if not bpy.data.filepath or Path(bpy.data.filepath).resolve() != folder/"start.blend":
        return
    pid = os.getpid()
    item = dict(event=event,pid=pid,file=str(folder/"start.blend"),tick=time.monotonic_ns())
    if event != "loaded":
        marker = folder/"open.json"
        if not marker.is_file() or (folder/"closed.json").exists():
            return
        opened = json.loads(marker.read_bytes())
        if opened["pid"] != pid:
            return
        item["request_id"] = opened["request_id"]
        item["state"] = scene_state()
    with (folder/"observer.jsonl").open("a",encoding="utf-8",newline="\n") as log:
        log.write(json.dumps(item,allow_nan=False)+"\n")


@persistent
def on_load(_unused):
    record("loaded")


@persistent
def before_undo(_unused):
    record("undo_pre")


@persistent
def after_undo(_unused):
    record("undo_post")


def register():
    bpy.app.handlers.load_post.append(on_load)
    bpy.app.handlers.undo_pre.append(before_undo)
    bpy.app.handlers.undo_post.append(after_undo)
