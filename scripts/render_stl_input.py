"""Render a ground-truth STL into a clean benchmark input image (Blender, headless).

Gives EXP-0017 extra measured-fidelity subjects: any Hero Forge STL becomes both the input
render and the grader for scripts/mesh_compare.py. Matte neutral material, transparent
background, 3/4 front view, 1024x1280. Hero Forge exports are Y-up and face +Y; the script
stands the model up and shoots from the +Y side. Prints the bounding-box extents in mm so the
scale target can be recorded.

    "C:/Program Files/Blender Foundation/Blender 4.4/blender.exe" -b -P scripts/render_stl_input.py -- in.stl out.png
"""
import bpy, sys, math
from mathutils import Vector
argv = sys.argv[sys.argv.index("--")+1:]
src, dst = argv[0], argv[1]
bpy.ops.wm.read_factory_settings(use_empty=True)
try:
    bpy.ops.wm.stl_import(filepath=src)
except AttributeError:
    bpy.ops.import_mesh.stl(filepath=src)
obj = bpy.context.selected_objects[0]
# center on origin, normalize so longest axis = 1
bb = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
lo = Vector((min(v.x for v in bb), min(v.y for v in bb), min(v.z for v in bb)))
hi = Vector((max(v.x for v in bb), max(v.y for v in bb), max(v.z for v in bb)))
size = hi - lo; longest = max(size)
obj.location = -(lo + hi) / 2 * (1.0 / longest)
obj.scale = (1.0/longest,)*3
# Hero Forge STLs are Y-up: stand them up (Y -> Z)
obj.rotation_euler = (math.radians(90), 0, 0)
bpy.context.view_layer.update()
bb = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
lo = Vector((min(v.x for v in bb), min(v.y for v in bb), min(v.z for v in bb))); hi = Vector((max(v.x for v in bb), max(v.y for v in bb), max(v.z for v in bb)))
obj.location = obj.location - (lo + hi) / 2
bpy.context.view_layer.update()
# matte neutral material
mat = bpy.data.materials.new("matte"); mat.use_nodes = True
bsdf = mat.node_tree.nodes["Principled BSDF"]
bsdf.inputs["Base Color"].default_value = (0.42, 0.42, 0.45, 1); bsdf.inputs["Roughness"].default_value = 0.85
obj.data.materials.append(mat)
bpy.ops.object.shade_smooth()
scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE_NEXT" if hasattr(bpy.types, "SceneEEVEE") and "BLENDER_EEVEE_NEXT" in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items] else "BLENDER_EEVEE"
scene.render.film_transparent = True
scene.render.resolution_x = 1024; scene.render.resolution_y = 1280; scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"; scene.render.image_settings.color_mode = "RGBA"
scene.view_settings.view_transform = "Standard"
# camera: 3/4 front, slightly above
cam_data = bpy.data.cameras.new("cam"); cam_data.lens = 50
cam = bpy.data.objects.new("cam", cam_data); scene.collection.objects.link(cam); scene.camera = cam
cam.location = Vector((1.0, 1.6, 0.55)) * 1.05  # Hero Forge front faces +Y after the Y-up fix
direction = Vector((0, 0, 0)) - cam.location
cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
# three-point-ish lighting
for name, loc, energy in (("key", (2, 3, 3), 300), ("fill", (-3, 2, 1.5), 120), ("rim", (0, -3, 2.5), 150)):
    l = bpy.data.lights.new(name, "POINT"); l.energy = energy; l.shadow_soft_size = 0.8
    o = bpy.data.objects.new(name, l); o.location = loc; scene.collection.objects.link(o)
world = bpy.data.worlds.new("w"); scene.world = world; world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (1, 1, 1, 1); world.node_tree.nodes["Background"].inputs[1].default_value = 0.25
# fit: frame the object
bpy.ops.object.select_all(action="DESELECT"); obj.select_set(True)
bpy.ops.view3d.camera_to_view_selected() if False else None
scene.render.filepath = dst
bpy.ops.render.render(write_still=True)
print("RENDERED", dst, "extents_mm", [round(x,2) for x in size])
