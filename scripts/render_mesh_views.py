"""Render a mesh (GLB/OBJ/STL) to matched comparison views with Blender, headless.

Every arm's output and the ground-truth STL go through the same camera, lights, framing and
material fallback, so the contact sheets compare models rather than render setups.

    "C:/Program Files/Blender Foundation/Blender 4.4/blender.exe" -b -P scripts/render_mesh_views.py -- \
        <mesh> <out_prefix> [--views front,quarter,side,back] [--size 768] [--up Y|-Y|Z|auto] [--yaw deg|auto] [--framing-mm size] [--matte]

Writes <out_prefix>-<view>.png per view (transparent background). Textured GLBs render with their
own materials; STL/OBJ without materials (and --matte) get the same neutral matte as the inputs.
Objects are centered and scaled to the optional shared framing size or their own longest axis. Up axis: GLB is Y-up by spec
(Blender's importer converts it); STL has no convention, so the Hero Forge STLs use --up Y.
"""
import bpy, sys, math, os
from mathutils import Vector, Matrix

argv = sys.argv[sys.argv.index("--") + 1:]
src, prefix = argv[0], argv[1]
opts = {"--views": "quarter,front,side,back", "--size": "768", "--up": "auto", "--matte": None, "--yaw": "auto"}
i = 2
while i < len(argv):
    if argv[i] == "--matte":
        opts["--matte"] = True; i += 1
    else:
        opts[argv[i]] = argv[i + 1]; i += 2
views = opts["--views"].split(",")
size = int(opts["--size"])

bpy.ops.wm.read_factory_settings(use_empty=True)
ext = os.path.splitext(src)[1].lower()
if ext == ".glb" or ext == ".gltf":
    bpy.ops.import_scene.gltf(filepath=src)
elif ext == ".stl":
    try:
        bpy.ops.wm.stl_import(filepath=src)
    except AttributeError:
        bpy.ops.import_mesh.stl(filepath=src)
elif ext == ".obj":
    bpy.ops.wm.obj_import(filepath=src)
else:
    raise SystemExit(f"unsupported: {src}")

meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
if not meshes:
    raise SystemExit("no mesh objects imported")
# Bake every object's world transform into its mesh data (handles glTF parent empties, scaled
# nodes and multi-user mesh data without relying on bpy.ops transform_apply), then join.
for o in meshes:
    if o.data.users > 1:
        o.data = o.data.copy()
    o.data.transform(o.matrix_world)
    o.matrix_world = Matrix.Identity(4)
    o.parent = None
for o in [o for o in bpy.context.scene.objects if o.type != "MESH"]:
    bpy.data.objects.remove(o, do_unlink=True)
bpy.ops.object.select_all(action="DESELECT")
for o in meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
if len(meshes) > 1:
    bpy.ops.object.join()
obj = bpy.context.view_layer.objects.active
assert obj is not None and obj.type == "MESH", "joined object is not a mesh"

up = opts["--up"]
if up == "auto":
    up = "Y" if ext == ".stl" else "Z"
if up == "Y":
    obj.data.transform(Matrix.Rotation(math.radians(90), 4, "X"))
elif up == "-Y":  # mesh stored with -Y up (TripoSR GLBs land upside-down under the Y-up rule)
    obj.data.transform(Matrix.Rotation(math.radians(-90), 4, "X"))
# Yaw about Z so the model's front faces +Y (the camera "front" side). glTF forward is -Z, which
# Blender's importer maps to -Y, so GLBs need 180 by default; Hero Forge STLs already face +Y.
yaw = opts["--yaw"]
yaw = (180.0 if ext in (".glb", ".gltf", ".obj") else 0.0) if yaw == "auto" else float(yaw)
if yaw:
    obj.data.transform(Matrix.Rotation(math.radians(yaw), 4, "Z"))
obj.data.update()

def bbox(o):
    pts = [Vector(v.co) for v in o.data.vertices]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi

lo, hi = bbox(obj)
longest = max(hi - lo)
center = (lo + hi) / 2
obj.data.transform(Matrix.Translation(-center))
framing = float(opts.get("--framing-mm", longest))
if not math.isfinite(framing) or framing <= 0:
    raise ValueError("View framing must have a positive finite size")
obj.data.transform(Matrix.Scale(1.0 / framing, 4))
obj.data.update()
obj.matrix_world = Matrix.Identity(4)
bpy.context.view_layer.update()

has_material = any(ms.material is not None for ms in obj.material_slots)
if opts["--matte"] or not has_material:
    mat = bpy.data.materials.new("matte"); mat.use_nodes = True
    b = mat.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.42, 0.42, 0.45, 1); b.inputs["Roughness"].default_value = 0.85
    obj.data.materials.clear(); obj.data.materials.append(mat)
    bpy.ops.object.shade_smooth()

scene = bpy.context.scene
engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in engines else "BLENDER_EEVEE"
scene.render.film_transparent = True
scene.render.resolution_x = size; scene.render.resolution_y = size; scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"; scene.render.image_settings.color_mode = "RGBA"
scene.view_settings.view_transform = "Standard"

cam_data = bpy.data.cameras.new("cam"); cam_data.type = "ORTHO"; cam_data.ortho_scale = 1.25
cam = bpy.data.objects.new("cam", cam_data); scene.collection.objects.link(cam); scene.camera = cam
world = bpy.data.worlds.new("w"); scene.world = world; world.use_nodes = True
bg = world.node_tree.nodes["Background"]; bg.inputs[0].default_value = (1, 1, 1, 1); bg.inputs[1].default_value = 0.35
for name, loc, energy in (("key", (2, 3, 3), 250), ("fill", (-3, 2, 1.5), 100), ("rim", (0, -3, 2.5), 120)):
    l = bpy.data.lights.new(name, "POINT"); l.energy = energy; l.shadow_soft_size = 0.8
    o = bpy.data.objects.new(name, l); o.location = loc; scene.collection.objects.link(o)

# Front is +Y (Hero Forge convention after the Y-up fix; glTF front is -Z which Blender maps to +Y? no: glTF -Z forward -> Blender +Y). Camera on +Y side looks at the front.
VIEWS = {
    "front":   Vector((0.0, 3.0, 0.35)),
    "quarter": Vector((2.1, 2.1, 0.9)),
    "side":    Vector((3.0, 0.0, 0.35)),
    "back":    Vector((0.0, -3.0, 0.35)),
    "top":     Vector((0.0, 0.001, 3.0)),
}
for v in views:
    cam.location = VIEWS[v]
    cam.rotation_euler = (Vector((0, 0, 0)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = f"{prefix}-{v}.png"
    bpy.ops.render.render(write_still=True)
    print("RENDERED", scene.render.filepath)
print("DONE", src, "faces", len(obj.data.polygons))
