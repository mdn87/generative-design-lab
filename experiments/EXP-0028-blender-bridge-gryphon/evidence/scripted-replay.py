"""Existing Collapse recipe adapted to the frozen joined source scene and specified outputs."""
import json, sys
from pathlib import Path
import bpy

root, label, triangles, target = sys.argv[sys.argv.index("--")+1:]
root=Path(root)
obj=bpy.data.objects["Gryphon"]
bpy.ops.object.select_all(action="DESELECT")
obj.select_set(True)
bpy.context.view_layer.objects.active=obj
def measure():
    bpy.context.view_layer.update();obj.data.calc_loop_triangles()
    return dict(triangles=len(obj.data.loop_triangles),dimensions=list(obj.dimensions),scale=list(obj.scale))
initial=measure()
tri=obj.modifiers.new("Triangulate before decimation","TRIANGULATE")
bpy.ops.object.modifier_apply(modifier=tri.name)
mod=obj.modifiers.new("Collapse to target","DECIMATE")
mod.decimate_type="COLLAPSE"
mod.ratio=min(1.0,int(triangles)/measure()["triangles"])
mod.use_collapse_triangulate=True
bpy.ops.object.modifier_apply(modifier=mod.name)
post=measure()
factor=float(target)/max(post["dimensions"])
obj.scale=tuple(v*factor for v in obj.scale)
bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
final=measure()
bpy.ops.wm.stl_export(filepath=str(root/"figure.stl"),export_selected_objects=True,global_scale=1.0,ascii_format=False,apply_modifiers=True)
(root/"edit-receipt.json").write_text(json.dumps(dict(object=obj.name,initial=initial,decimated=post,final=final,factor=factor)),encoding="utf-8")
