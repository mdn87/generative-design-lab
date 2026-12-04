"""Trusted headless Blender operations used by blender_workflow.py."""
import hashlib
import json
import os
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Matrix


def write(path, payload):
    with Path(path).open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(payload, stream, indent=2, allow_nan=False)
        stream.write("\n")


def measure():
    obj = bpy.context.scene.objects["Figure"]
    bpy.context.view_layer.update()
    mesh = obj.data
    mesh.calc_loop_triangles()
    points = np.empty((len(mesh.vertices), 3), dtype="<f4")
    faces = np.empty((len(mesh.loop_triangles), 3), dtype="<i4")
    mesh.vertices.foreach_get("co", points.ravel())
    mesh.loop_triangles.foreach_get("vertices", faces.ravel())
    if not len(points) or not len(faces):
        raise ValueError("Figure needs at least one triangle")
    world = np.array(obj.matrix_world)
    coords = points @ world[:3, :3].T + world[:3, 3]
    low, high = coords.min(axis=0), coords.max(axis=0)
    return dict(scene=bpy.context.scene.name, object=obj.name, triangles=len(faces), vertices=len(points),
                minimum=low.tolist(), maximum=high.tolist(), dimensions=(high-low).tolist(),
                world=world.tolist(), vertices_sha256=hashlib.sha256(points).hexdigest(),
                triangles_sha256=hashlib.sha256(faces).hexdigest(),
                modifiers=[(m.name, m.type) for m in obj.modifiers])


def save_blend(path):
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(path), compress=False)


def prepare(source, checkpoint, report):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    importer = {".glb": bpy.ops.import_scene.gltf, ".stl": bpy.ops.wm.stl_import,
                ".ply": bpy.ops.wm.ply_import}[Path(source).suffix.lower()]
    importer(filepath=source)
    scene = bpy.context.scene
    scene.name = "Figure workspace"
    scene.unit_settings.system = "NONE"
    meshes = [o for o in scene.objects if o.type == "MESH"]
    if not meshes:
        raise ValueError("Source contains no mesh")
    # Freeze all transforms before detaching parents, including nested mesh parents.
    transforms = [o.matrix_world.copy() for o in meshes]
    bpy.ops.object.select_all(action="DESELECT")
    for obj, world in zip(meshes, transforms):
        if obj.data.users > 1:
            obj.data = obj.data.copy()
        obj.parent = None
        obj.data.transform(world)
        if world.to_3x3().determinant() < 0:
            obj.data.flip_normals()
        obj.matrix_world = Matrix.Identity(4)
        obj.select_set(True)
    for other in list(scene.objects):
        if other.type != "MESH":
            bpy.data.objects.remove(other, do_unlink=True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    figure = bpy.context.active_object
    figure.name = "Figure"
    # Both routes start with identical triangle topology even for quad-based input.
    if any(len(p.vertices) != 3 for p in figure.data.polygons):
        modifier = figure.modifiers.new("Triangulate input", "TRIANGULATE")
        bpy.ops.object.modifier_apply(modifier=modifier.name)
    write(report, measure())
    save_blend(checkpoint)


def recipe(directory, triangles, size, replay=None):
    directory = Path(directory)
    obj = bpy.context.scene.objects["Figure"]
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    before = measure()
    if replay:
        operations = json.loads(Path(replay).read_bytes())
        ratio = operations["ratio"]
    else:
        ratio = min(1.0, int(triangles) / before["triangles"])
    if ratio < 1:
        modifier = obj.modifiers.new("Reduce", "DECIMATE")
        modifier.ratio = ratio
        modifier.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier=modifier.name)
    reduced = measure()
    scale = operations["scale"] if replay else float(size) / max(reduced["dimensions"])
    obj.scale = (scale,) * 3
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    final = measure()
    bpy.ops.wm.stl_export(filepath=str(directory/"figure.stl"), export_selected_objects=True,
                          global_scale=1.0, ascii_format=False, apply_modifiers=True)
    if not replay:
        write(directory/"operations.json", dict(method="recipe", object=obj.name, ratio=ratio, scale=scale))
    write(directory/"edit.json", dict(pid=os.getpid(), before=before, reduced=reduced, after=final))


def probe_fixture(kind, image, path, report):
    if kind == "decoy":
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.mesh.primitive_cube_add(size=3, location=(11, 7, -2))
        bpy.context.active_object.name = "Figure"
        bpy.context.scene.name = "Reference workspace"
    witness = bpy.data.images.load(image)
    witness.name = "Witness"
    witness.pack()
    witness.filepath = "//witness.png"
    witness.use_fake_user = True
    write(report, measure())
    save_blend(path)


def recipe_recovery(directory):
    directory = Path(directory)
    obj = bpy.context.scene.objects["Figure"]
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    obj.scale = (1.01,)*3
    bpy.context.view_layer.update()
    bpy.ops.wm.stl_export(filepath=str(directory/"bounded.stl"),export_selected_objects=True,
                          global_scale=1.0,ascii_format=False)
    bpy.ops.wm.save_as_mainfile(filepath=str(directory/"before-refusal.blend"),copy=True)
    try:
        status = bpy.ops.object.modifier_apply(modifier="Missing detail")
        refused = "CANCELLED" in status
        detail = sorted(status)
    except RuntimeError as exc:
        detail = str(exc)
        refused = "modifier" in detail.lower()
    write(directory/"refusal.json",dict(refused=refused,detail=detail,pid=os.getpid()))
    bpy.ops.wm.save_as_mainfile(filepath=str(directory/"after-refusal.blend"),copy=True)


def rollback_fixture(kind, destination):
    if kind == "decoy":
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.mesh.primitive_cube_add(size=3, location=(11,7,-2))
        bpy.context.active_object.name = "Figure"
        bpy.context.scene.name = "Reference workspace"
    figure = bpy.context.scene.objects["Figure"]
    if kind == "target":
        modifier = figure.modifiers.new("Recovery displacement","DISPLACE")
        modifier.direction = "X"
        modifier.mid_level = 0
        modifier.strength = max(figure.dimensions)*0.05
    bpy.ops.mesh.primitive_cube_add(size=1,location=(0,0,-3))
    bpy.context.active_object.name = "Companion"
    bpy.ops.object.select_all(action="DESELECT")
    figure.select_set(True)
    bpy.context.view_layer.objects.active = figure
    bpy.context.view_layer.update()
    save_blend(destination)


if __name__ == "__main__":
    command, *args = sys.argv[sys.argv.index("--")+1:]
    if command == "measure":
        write(args[0], measure())
    elif command == "prepare":
        prepare(*args)
    elif command == "recipe":
        recipe(*args)
    elif command == "probe":
        probe_fixture(*args)
    elif command == "recover":
        recipe_recovery(*args)
    elif command == "rollback-fixture":
        rollback_fixture(*args)
    elif command == "recovery-state":
        sys.path.insert(0,str(Path(__file__).resolve().parent))
        from blender_undo_observer import scene_state
        write(args[0],scene_state())
    else:
        raise ValueError(f"Unknown Blender operation {command}")
