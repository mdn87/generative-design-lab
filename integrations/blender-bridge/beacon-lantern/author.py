"""Build two states of the Tideglass Beacon Lantern from an empty Blender scene."""

import itertools
import math
from pathlib import Path

import bpy
from mathutils import Vector

OUT = Path(__file__).resolve().parent
for filename in (
    "beacon-lantern.blend",
    "lit.glb",
    "dormant.glb",
    "lit.png",
    "dormant.png",
):
    if (OUT / filename).exists():
        raise FileExistsError(f"Use a fresh output directory: {OUT / filename}")
S = 0.10
TAU = 2 * math.pi
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
pieces = bpy.data.collections.new("Beacon Lantern")
scene.collection.children.link(pieces)


def finish(name, points, faces, material, bevel=0, smooth=False):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(S * c for c in p) for p in points], [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    pieces.objects.link(obj)
    mesh.materials.append(material)
    for poly in mesh.polygons:
        poly.use_smooth = smooth
    if bevel:
        mod = obj.modifiers.new("Machined edge", "BEVEL")
        mod.width = bevel * S
        mod.segments = 3
        mod.limit_method = "ANGLE"
        mod.harden_normals = True
        obj.modifiers.new("Face normals", "WEIGHTED_NORMAL")
    return obj


def metal(name, rgba, metallic, roughness):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*rgba, 1)
    surf = mat.node_tree.nodes.get("Principled BSDF")
    surf.inputs["Base Color"].default_value = (*rgba, 1)
    surf.inputs["Metallic"].default_value = metallic
    surf.inputs["Roughness"].default_value = roughness
    return mat


brass = metal("Hammered bronze", (0.43, 0.188, 0.046), 0.78, 0.30)
gold = metal("Polished brass edges", (0.84, 0.450, 0.130), 0.76, 0.24)
dark = metal("Oil-blued steel", (0.040, 0.086, 0.092), 0.72, 0.32)
patina = metal("Verdigris enamel", (0.026, 0.160, 0.153), 0.45, 0.32)
leather = metal("Waxed leather grip", (0.105, 0.046, 0.022), 0.03, 0.57)
lens = metal("Tideglass lens", (0.12, 0.65, 0.62), 0.19, 0.22)


def ring_shape(name, rings, sides, mat, bevel=0, offset=0):
    verts = [
        (
            r * math.cos(TAU * i / sides + offset),
            r * math.sin(TAU * i / sides + offset),
            z,
        )
        for z, r in rings
        for i in range(sides)
    ]
    faces = [tuple(reversed(range(sides)))]
    for k in range(len(rings) - 1):
        for i in range(sides):
            j = (i + 1) % sides
            faces.append(
                (k * sides + i, k * sides + j, (k + 1) * sides + j, (k + 1) * sides + i)
            )
    faces.append(tuple(range((len(rings) - 1) * sides, len(rings) * sides)))
    return finish(name, verts, faces, mat, bevel)


def tube(name, points, radius, mat, sides=10):
    path = [Vector(p) for p in points]
    verts = []
    previous_axis = None
    for i, p in enumerate(path):
        tangent = (path[min(i + 1, len(path) - 1)] - path[max(0, i - 1)]).normalized()
        seed = previous_axis if previous_axis is not None else Vector((0, 1, 0))
        if abs(seed.dot(tangent)) > 0.94:
            seed = Vector((1, 0, 0)) if abs(tangent.x) < 0.8 else Vector((0, 0, 1))
        across = (seed - tangent * seed.dot(tangent)).normalized()
        previous_axis = across
        up = tangent.cross(across)
        for j in range(sides):
            a = TAU * j / sides
            verts.append(p + radius * (across * math.cos(a) + up * math.sin(a)))
    faces = [tuple(reversed(range(sides)))]
    for i in range(len(path) - 1):
        for j in range(sides):
            k = (j + 1) % sides
            faces.append(
                (i * sides + j, i * sides + k, (i + 1) * sides + k, (i + 1) * sides + j)
            )
    faces.append(tuple(range((len(path) - 1) * sides, len(path) * sides)))
    return finish(name, verts, faces, mat, smooth=True)


def on_ring(r, z, a):
    return (r * math.cos(a), r * math.sin(a), z)


ring_shape(
    "Stepped plinth",
    [(0, 0.44), (0.035, 0.49), (0.075, 0.49), (0.115, 0.42), (0.205, 0.45)],
    12,
    dark,
    0.012,
)
ring_shape(
    "Plinth bright lip",
    [(0.051, 0.493), (0.070, 0.496), (0.083, 0.486)],
    12,
    gold,
    0.005,
)
ring_shape(
    "Flared lower reservoir",
    [
        (0.17, 0.415),
        (0.205, 0.455),
        (0.27, 0.46),
        (0.37, 0.57),
        (0.46, 0.61),
        (0.50, 0.60),
    ],
    12,
    brass,
    0.011,
)
ring_shape(
    "Lower enamel collar",
    [(0.275, 0.472), (0.30, 0.497), (0.327, 0.526)],
    12,
    patina,
    0.006,
)
ring_shape(
    "Lower bezel",
    [(0.43, 0.59), (0.47, 0.635), (0.55, 0.635), (0.59, 0.584)],
    6,
    gold,
    0.014,
)
ring_shape("Lower shadow line", [(0.506, 0.636), (0.527, 0.639)], 6, dark, 0.004)
ring_shape(
    "Six closed lens faces",
    [(0.53, 0.526), (0.68, 0.54), (1.42, 0.654), (1.57, 0.64), (1.66, 0.58)],
    6,
    lens,
    0.016,
)
for i in range(6):
    angle = TAU * i / 6
    tube(
        f"Cast corner post {i + 1}",
        [
            on_ring(r, z, angle)
            for z, r in [
                (0.51, 0.594),
                (0.66, 0.579),
                (1.41, 0.696),
                (1.59, 0.683),
                (1.69, 0.637),
            ]
        ],
        0.045,
        brass,
        10,
    )
    tube(
        f"Post highlight {i + 1}",
        [
            on_ring(r, z, angle)
            for z, r in [(0.60, 0.611), (0.69, 0.617), (1.42, 0.733), (1.58, 0.72)]
        ],
        0.010,
        gold,
        8,
    )
    normal = Vector((math.cos(angle + math.pi / 6), math.sin(angle + math.pi / 6), 0))
    sideways = Vector((-normal.y, normal.x, 0))

    def face_point(x, z, normal=normal, sideways=sideways):
        levels = [(0.60, 0.535), (0.68, 0.54), (1.42, 0.654), (1.57, 0.64)]
        for (za, ra), (zb, rb) in itertools.pairwise(levels):
            if z <= zb:
                r = ra + (rb - ra) * (z - za) / (zb - za)
                break
        return (
            normal * (math.cos(math.pi / 6) * r + 0.017)
            + sideways * x
            + Vector((0, 0, z))
        )

    for sign in (-1, 1):
        arc = [
            (sign * 0.241, 0.69),
            (sign * 0.225, 0.77),
            (sign * 0.13, 0.91),
            (sign * 0.076, 1.04),
            (sign * 0.093, 1.19),
            (sign * 0.197, 1.39),
            (sign * 0.285, 1.52),
        ]
        tube(
            f"Lens guard {i + 1} {sign}",
            [face_point(x, z) for x, z in arc],
            0.017,
            brass,
            8,
        )
    diamond = [(0, 0.87), (0.084, 1.04), (0, 1.24), (-0.084, 1.04), (0, 0.87)]
    tube(
        f"Lozenge {i + 1}",
        [face_point(x, z) + normal * 0.008 for x, z in diamond],
        0.022,
        gold,
        8,
    )

ring_shape(
    "Upper dark lintel", [(1.59, 0.65), (1.657, 0.68), (1.71, 0.65)], 6, dark, 0.012
)
ring_shape(
    "Upper brass eave",
    [(1.65, 0.68), (1.685, 0.730), (1.73, 0.730), (1.75, 0.69)],
    6,
    gold,
    0.010,
)
ring_shape(
    "Enamel pagoda hood",
    [(1.725, 0.697), (1.76, 0.697), (1.94, 0.438), (1.962, 0.432)],
    6,
    patina,
    0.012,
)
for i in range(6):
    a = TAU * i / 6
    tube(
        f"Hood seam {i + 1}",
        [on_ring(0.704, 1.75, a), on_ring(0.448, 1.941, a)],
        0.019,
        gold,
        8,
    )
ring_shape("Chimney shadow", [(1.93, 0.370), (2.075, 0.348)], 12, dark, 0.009)
ring_shape(
    "Chimney bottom lip",
    [(1.938, 0.435), (1.97, 0.446), (1.989, 0.39)],
    12,
    brass,
    0.008,
)
for i in range(12):
    a = TAU * i / 12
    tube(
        f"Vent jamb {i + 1}",
        [on_ring(0.355, 1.977, a), on_ring(0.348, 2.075, a)],
        0.018,
        brass,
        8,
    )
ring_shape(
    "Chimney rain cap",
    [(2.054, 0.34), (2.084, 0.408), (2.115, 0.410), (2.16, 0.306), (2.18, 0.204)],
    12,
    gold,
    0.011,
)
ring_shape(
    "Crown button", [(2.156, 0.147), (2.20, 0.143), (2.25, 0.061)], 12, dark, 0.009
)


def bow(degrees):
    a = math.radians(degrees)
    return Vector((0.672 * math.cos(a), 0, 2.305 + 0.604 * math.sin(a)))


tube(
    "Swing handle",
    [(0.602, 0, 1.829), (0.675, 0, 2.11)]
    + [bow(i) for i in range(0, 181, 5)]
    + [(-0.675, 0, 2.11), (-0.602, 0, 1.829)],
    0.056,
    gold,
    14,
)
tube("Leather top grip", [bow(i) for i in range(52, 129, 2)], 0.070, leather, 14)
for i, a in enumerate(range(54, 128, 8)):
    tube(
        f"Grip winding {i + 1}",
        [bow(a - 1), bow(a + 1)],
        0.076,
        brass if i in (0, 9) else leather,
        14,
    )
for side in (-1, 1):
    tube(
        f"Hinge socket {side}",
        [(side * 0.536, 0, 1.837), (side * 0.66, 0, 1.837)],
        0.102,
        dark,
        16,
    )
    tube(
        f"Hinge brass boss {side}",
        [(side * 0.657, 0, 1.837), (side * 0.691, 0, 1.837)],
        0.080,
        gold,
        16,
    )
    tube(
        f"Hinge pin {side}",
        [(side * 0.688, 0, 1.837), (side * 0.708, 0, 1.837)],
        0.036,
        brass,
        12,
    )


def aim(obj, target):
    obj.rotation_euler = (
        (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()
    )


camera = bpy.data.objects.new(
    "Inventory three-quarter", bpy.data.cameras.new("Inventory camera")
)
scene.collection.objects.link(camera)
camera.location = (0.27, -0.74, 0.349)
aim(camera, (0, 0, 0.145))
camera.data.type = "ORTHO"
camera.data.ortho_scale = 0.339
camera.data.clip_start = 0.005
scene.camera = camera


def area(name, location, watts, width, rgb):
    data = bpy.data.lights.new(name, "AREA")
    data.energy, data.shape, data.size, data.color = watts, "DISK", width, rgb
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    obj.location = location
    aim(obj, (0, 0, 0.14))


area("Warm softbox", (-0.33, -0.42, 0.59), 10, 0.40, (1, 0.84, 0.65))
area("Cool fill", (0.32, -0.30, 0.37), 4, 0.33, (0.63, 0.83, 1))
area("Rim", (0.18, 0.28, 0.46), 11, 0.29, (0.65, 0.91, 1))
world = bpy.data.worlds.new("Studio")
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.35, 0.4, 0.46, 1)
world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.38
scene.world = world
scene.render.engine = "CYCLES"
scene.cycles.samples = 20
scene.cycles.use_denoising = True
scene.render.resolution_x = scene.render.resolution_y = 550
scene.render.resolution_percentage = 100
scene.render.film_transparent = True
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.view_settings.view_transform = "AgX"
bpy.context.preferences.filepaths.save_version = 0

for state, base, emission, strength in [
    ("lit", (0.075, 0.54, 0.47), (0.09, 1, 0.69), 1.7),
    ("dormant", (0.014, 0.10, 0.125), (0.01, 0.14, 0.13), 0.0),
]:
    shader = lens.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*base, 1)
    shader.inputs["Emission Color"].default_value = (*emission, 1)
    shader.inputs["Emission Strength"].default_value = strength
    lens.diffuse_color = (*base, 1)
    bpy.ops.object.select_all(action="DESELECT")
    for obj in pieces.objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = pieces.objects.get("Six closed lens faces")
    bpy.ops.export_scene.gltf(
        filepath=str(OUT / (state + ".glb")),
        use_selection=True,
        export_format="GLB",
        export_apply=True,
    )
    if state == "lit":
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT / "beacon-lantern.blend"))
    scene.render.filepath = str(OUT / (state + ".png"))
    bpy.ops.render.render(write_still=True)
