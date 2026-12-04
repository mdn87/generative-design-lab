"""Compare OrcaSlicer's native model sections on the unchanged EXP-0028 mesh with support off and on.

The release logs one warning for the entire object. This probe independently locates
candidate layers in exported native polygons using the release's sharp-tail predicate.
The first slice fixes the original placement in a 3MF. Both measured slices reload that
same project, so toggling support cannot rotate or move the specimen.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np
import shapely
from blender_job import CONFIG, Job, checked, digest, load, save, verified_job
from blender_verify import STL_PREFIX_BYTES, read_gcode
from shapely.geometry import Polygon

ORCA_SOURCE = (
    "https://github.com/OrcaSlicer/OrcaSlicer/blob/ca1f360b83f989b85c18a63230dec6e19e3063db/src/libslic3r"
)
CACHE_UNITS_PER_MM = 1_000_000


def slice_arm(job, arm, source, profiles, orca, arrange, supports):
    folder = job.root / arm
    folder.mkdir()
    profile_dir = folder / "profiles"
    shutil.copytree(profiles, profile_dir)
    if supports:
        path = profile_dir / "process.json"
        settings = load(path)
        if settings.get("enable_support") != "0":
            raise ValueError("The baseline profile must disable supports")
        settings["enable_support"] = "1"
        path.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
    scratch = job.root / "scratch" / arm
    scratch.mkdir(parents=True)
    cache = folder / "cache"
    cache.mkdir()
    job.run(
        arm,
        [
            orca,
            "--datadir",
            scratch / "settings",
            "--debug",
            "3",
            "--load-settings",
            ";".join(str(profile_dir / f"{kind}.json") for kind in ("machine", "process")),
            "--load-filaments",
            profile_dir / "filament.json",
            "--arrange",
            str(int(arrange)),
            "--export-slicedata",
            cache,
            "--export-3mf",
            "placement.3mf",
            "--slice",
            "0",
            "--outputdir",
            folder,
            source,
        ],
        dict(os.environ, TEMP=str(scratch), TMP=str(scratch), TMPDIR=str(scratch)),
    )


def run_pair(packet, out):
    manifest = verified_job(packet)
    mesh = checked(packet / "figure.stl", manifest["artifacts"]["figure.stl"])
    configuration = load(CONFIG)
    orca = checked(load(packet / "freeze.json")["paths"]["orca"], configuration["sha256"]["orca"])
    checked(orca.parent / configuration["libraries"]["orca"], configuration["sha256"]["orca_library"])
    profiles = packet / "profiles"
    for name, sha in configuration["profile_files"].items():
        checked(profiles / name, sha)
    job = Job(out, "slice-diagnosis", 600)
    try:
        slice_arm(job, "placement", mesh, profiles, orca, arrange=True, supports=False)
        frozen_project = job.root / "placement" / "placement.3mf"
        for arm in ("off", "on"):
            slice_arm(job, arm, frozen_project, profiles, orca, arrange=False, supports=arm == "on")
        result = analyze(mesh, frozen_project, job.root)
        save(job.root / "result.json", result)
        checked(mesh, manifest["artifacts"]["figure.stl"])
        job.record["checks"].update(
            source_unchanged=True,
            fixed_native_placement=True,
            support_only_profile_change=True,
            support_layers_verified=True,
        )
    except Exception as exc:
        job.finish(exc)
        raise
    job.finish()


def config_settings(path):
    contents = path.read_text(encoding="utf-8")
    block = contents.split("; CONFIG_BLOCK_START", 1)[1].split("; CONFIG_BLOCK_END", 1)[0]
    return dict(
        line[2:].split(" = ", 1) for line in block.splitlines() if line.startswith("; ") and " = " in line
    )


def original_triangles(path):
    # Each binary STL record is 12 floats (normal, three corners) and a two-byte attribute.
    with path.open("rb") as stream:
        header = stream.read(STL_PREFIX_BYTES)
        count = int.from_bytes(header[80:84], "little")
        if (
            len(header) != STL_PREFIX_BYTES
            or count <= 0
            or path.stat().st_size != STL_PREFIX_BYTES + 50 * count
        ):
            raise ValueError("Expected a complete, nonempty binary STL")
        record = np.dtype([("normal", "<f4", 3), ("vertices", "<f4", (3, 3)), ("attribute", "<u2")])
        triangles = np.fromfile(stream, dtype=record, count=count)["vertices"].astype(float)
    if not np.isfinite(triangles).all():
        raise ValueError("Nonfinite STL corner")
    return triangles


def placement(path):
    with zipfile.ZipFile(path) as archive:
        scene = ET.fromstring(archive.read("3D/3dmodel.model"))
        (component,) = scene.findall(".//{*}component")
        (item,) = scene.findall(".//{*}item")
        (name,) = [
            key for key in archive.namelist() if key.startswith("3D/Objects/") and key.endswith(".model")
        ]
        mesh = ET.fromstring(archive.read(name))
        meta = ET.fromstring(archive.read("Metadata/model_settings.config"))
        settings = {val.get("key"): val.get("value") for val in meta.findall(".//metadata")}
    source_offset = np.array([float(settings["source_offset_" + axis]) for axis in "xyz"])
    vertices = np.array([[float(point.attrib[k]) for k in "xyz"] for point in mesh.findall(".//{*}vertex")])
    faces = np.array(
        [[int(face.attrib[k]) for k in ("v1", "v2", "v3")] for face in mesh.findall(".//{*}triangle")]
    )
    instance, volume = [
        np.array(list(map(float, node.attrib["transform"].split()))).reshape(4, 3)
        for node in (item, component)
    ]
    rotation = volume[:3] @ instance[:3]
    translation = volume[3] @ instance[:3] + instance[3] - source_offset @ rotation
    world = (vertices @ volume[:3] + volume[3]) @ instance[:3] + instance[3]
    middle = (world.max(axis=0) + world.min(axis=0)) * 0.5
    info = {
        "source_to_plate_rotation_rows": rotation.tolist(),
        "source_to_plate_translation_mm": translation.tolist(),
        "cache_to_plate_xy_mm": middle[:2].tolist(),
        "native_world_min_z_mm": float(world[:, 2].min()),
        "embedded_vertices": len(vertices),
        "embedded_faces": len(faces),
        "project_geometry_sha256": hashlib.sha256(
            vertices.astype("<f8").tobytes() + faces.astype("<i8").tobytes()
        ).hexdigest(),
    }
    return info, vertices + source_offset, faces


def polygons(shape):
    if shape.is_empty:
        return []
    if shape.geom_type == "Polygon":
        return [shape]
    return [p for part in getattr(shape, "geoms", ()) for p in polygons(part)]


def cache_shape(record):
    def path(values):
        return np.asarray(values).reshape(-1, 2) / CACHE_UNITS_PER_MM

    return Polygon(path(record["contour"]), [path(hole) for hole in record["holes"]])


def offset(shape, distance):
    # Orca's polygon offsets default to miter joins with a 3.0 limit.
    return shape.buffer(distance, join_style="mitre", mitre_limit=3)


def extrudable(section, width):
    return section.intersection(offset(offset(section, -width / 2), width))


def floating_candidates(current, previous, width):
    return [
        island
        for island in polygons(current)
        if not offset(island, -0.1 * width).is_empty and not offset(island, 0.1 * width).intersects(previous)
    ]


def study_layers(layers, width, pose):
    previous = None
    candidates = []
    repaired_polygons = 0
    for layer in layers:
        loops = [cache_shape(s) for s in layer["sliced_polygons"]]
        repaired_polygons += sum(not loop.is_valid for loop in loops)
        section = shapely.union_all(
            [part for loop in loops for part in polygons(loop if loop.is_valid else shapely.make_valid(loop))]
        )
        current = extrudable(section, width)
        if previous is not None:
            for island in floating_candidates(current, previous, width):
                center = np.asarray(island.representative_point().coords[0])
                plate = center + pose["cache_to_plate_xy_mm"]
                source = (
                    np.r_[plate, layer["slice_z"]] - pose["source_to_plate_translation_mm"]
                ) @ np.asarray(pose["source_to_plate_rotation_rows"]).T
                candidates.append(
                    {
                        "layer_id": layer["layer_id"],
                        "slice_z_mm": layer["slice_z"],
                        "print_z_mm": layer["print_z"],
                        "representative_cache_xy_mm": center.tolist(),
                        "representative_plate_xy_mm": plate.tolist(),
                        "representative_source_xyz_mm": source.tolist(),
                        "area_mm2": island.area,
                        "distance_to_previous_extrudable_mm": None
                        if previous.is_empty
                        else island.distance(previous),
                        "exterior_cache_xy_mm": list(island.exterior.coords),
                        "holes_cache_xy_mm": [list(ring.coords) for ring in island.interiors],
                    }
                )
        previous = current
    return candidates, repaired_polygons


def analyze(source_stl, frozen_project, directory):
    original, _, _ = placement(frozen_project)
    receipts, configs, poses = {}, {}, {}
    for arm in ("off", "on"):
        folder = directory / arm
        gc = folder / "plate_1.gcode"
        configs[arm] = config_settings(gc)
        pose, vertices, faces = placement(folder / "placement.3mf")
        poses[arm] = pose
        (cache,) = (folder / "cache/1").glob("obj_*.json")
        obj = load(cache)
        warning = [
            line.strip()
            for line in (directory / "logs" / f"{arm}.log")
            .read_text(encoding="utf-8", errors="replace")
            .splitlines()
            if "has floating regions" in line
        ]
        metric, _ = read_gcode(gc)
        receipts[arm] = {
            "profile_sha256": metric["effective_sha256"],
            "cache_sha256": digest(cache),
            "gcode_sha256": digest(gc),
            "placement_sha256": digest(folder / "placement.3mf"),
            "support_layers": len(obj["support_layers"]),
            "layers": len(obj["layers"]),
            "model_extruding_layers": metric["extruding_layers"],
            "float_warnings": warning,
            "cache_file": cache.relative_to(directory).as_posix(),
        }
        if arm == "off":
            source_triangles = original_triangles(source_stl)
            if vertices[faces].shape != source_triangles.shape:
                raise ValueError("Native 3MF did not retain the source triangle count")
            shifted = np.linalg.norm(vertices[faces] - source_triangles, axis=2)
            edges = np.sort(faces[:, [[0, 1], [1, 2], [2, 0]]].reshape(-1, 2), axis=1)
            _, counts = np.unique(edges, axis=0, return_counts=True)
            imported = {
                "max_corresponding_corner_distance_mm": shifted.max(),
                "triangles_with_corner_change_above_1e_5_mm": int(np.any(shifted > 1e-5, axis=1).sum()),
                "boundary_edges": int((counts == 1).sum()),
                "edges_over_two_faces": int((counts > 2).sum()),
            }
            width = float(configs[arm]["line_width"])
            candidates, repaired_polygons = study_layers(obj["layers"], width, pose)
    if (
        poses["off"] != poses["on"]
        or original["project_geometry_sha256"] != poses["off"]["project_geometry_sha256"]
    ):
        raise ValueError("Native project geometry or placement changed between arms")
    diff = {
        key: [configs["off"].get(key), configs["on"].get(key)]
        for key in configs["off"].keys() | configs["on"].keys()
        if configs["off"].get(key) != configs["on"].get(key)
    }
    if diff != {"enable_support": ["0", "1"]}:
        raise ValueError(f"Unexpected effective configuration difference: {diff}")
    if receipts["off"]["support_layers"] != 0 or receipts["on"]["support_layers"] == 0:
        raise ValueError("Support layers do not match the intended treatment")
    return {
        "schema_version": 1,
        "source_stl_sha256": digest(source_stl),
        "input_3mf_sha256": digest(frozen_project),
        "source_import": imported,
        "placement": poses["off"],
        "inputs": receipts,
        "effective_config_diff": diff,
        "polygon_units_per_mm": CACHE_UNITS_PER_MM,
        "extrusion_width_mm": width,
        "warning_source": ORCA_SOURCE + "/PrintObject.cpp#L761-L783",
        "candidate_source": ORCA_SOURCE + "/Support/TreeSupport.cpp#L769-L845",
        "candidate_measurement": "Independent GEOS reconstruction using Orca's native cached polygons. The log has no location. Enabling supports skips the warning check.",
        "geos_version": shapely.geos_version_string,
        "shapely_version": shapely.__version__,
        "invalid_cached_polygons_normalized": repaired_polygons,
        "candidates": candidates,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packet", type=Path, help="Sealed Blender workflow arm")
    parser.add_argument("out", type=Path, help="Fresh native slice diagnostic directory")
    options = parser.parse_args()
    run_pair(options.packet.resolve(), options.out)
