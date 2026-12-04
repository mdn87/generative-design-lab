"""Compare source STL cross-sections with Orca's exported polygons in their native frame."""

from __future__ import annotations

import argparse
import gzip
import json
from pathlib import Path

from blender_job import digest, save


def registration(stl, project):
    """Orca centers the rotated object's bounding box before storing slice polygons."""
    import numpy as np
    from gryphon_orca_probe import original_triangles, placement

    info, _, _ = placement(project)
    linear = np.array(info["source_to_plate_rotation_rows"])
    if (
        not np.allclose(linear[2], [0, 0, 1])
        or not np.allclose(linear[:, 2], [0, 0, 1])
        or not np.allclose(linear @ linear.T, np.eye(3))
        or np.linalg.det(linear) < 0
    ):
        raise ValueError("Expected a rigid build-plate yaw with unchanged Z")
    translation = np.array(info["source_to_plate_translation_mm"])
    if abs(original_triangles(stl)[:, :, 2].min() + translation[2]) > 0.0001:
        raise ValueError("Source does not register to the model's build height")
    plate = np.array(info["cache_to_plate_xy_mm"])
    return linear[:2, :2], plate - translation[:2], plate


def completed_rings(section):
    """Reconstruct directed rings for measurement only. Keep every inferred join visible."""
    import numpy as np

    chains = section["open_chains_xy"]
    pairs = section["gap_pairs"]
    links = {p["end_chain"]: p["start_chain"] for p in pairs}
    indices = set(range(len(chains)))
    if (
        section["branch_nodes_xy"]
        or len(pairs) != len(chains)
        or set(links) != indices
        or set(links.values()) != indices
    ):
        raise ValueError("Ambiguous source chains cannot be joined into rings")
    rings = [np.asarray(r) for r in section["closed_paths_xy"]]
    if any(len(r) < 4 or not np.allclose(r[0], r[-1], rtol=0, atol=1e-8) for r in rings):
        raise ValueError("An input ring is open or lacks three edges")
    while indices:
        i = min(indices)
        fragments = []
        while i in indices:
            indices.remove(i)
            fragments.append(chains[i])
            i = links[i]
        rings.append(np.vstack([*fragments, fragments[0][0]]))
    return rings


def polygonal(geom):
    """Keep areal pieces from an even-odd fill; degenerate lines have zero area."""
    import shapely as sh

    if geom.is_empty or geom.area == 0:
        return sh.Polygon()
    if geom.geom_type in ("Polygon", "MultiPolygon"):
        return geom
    return sh.union_all([polygonal(part) for part in geom.geoms])


def native_geometry(layer):
    import numpy as np
    import shapely as sh

    def coords(values):
        return np.asarray(values).reshape(-1, 2) / 1e6

    rings = [
        sh.Polygon(coords(p["contour"]), [coords(h) for h in p["holes"]]) for p in layer["sliced_polygons"]
    ]
    invalid = sum(not r.is_valid for r in rings)
    return polygonal(sh.union_all([sh.make_valid(r) if not r.is_valid else r for r in rings])), invalid


def source_geometry(section, rotation, center):
    import shapely as sh

    shape = sh.Polygon()
    invalid = 0
    for ring in completed_rings(section):
        coords = ring @ rotation - center
        if len(coords) < 4:
            continue
        poly = sh.Polygon(coords)
        if not poly.is_valid:
            invalid += 1
            poly = polygonal(sh.make_valid(poly))
        shape = shape.symmetric_difference(poly)
    return polygonal(shape), invalid


def compare_layer(section, layer, rotation, center, line_width):
    import numpy as np
    import shapely as sh

    if (
        abs(section["plane_z_mm"] - layer["slice_z"]) > 1e-5
        or abs(section["print_z_mm"] - layer["print_z"]) > 1e-5
    ):
        raise ValueError("Source measurement belongs to a different native plane")
    source, invalid_source = source_geometry(section, rotation, center)
    native, invalid_native = native_geometry(layer)
    delta = source.symmetric_difference(native)
    core = delta.buffer(-line_width / 2)
    joins = []
    chains = section["open_chains_xy"]
    for link in section["gap_pairs"]:
        ends = np.array([chains[link["end_chain"]][-1], chains[link["start_chain"]][0]])
        mid = ends.mean(axis=0) @ rotation - center
        gap = float(np.linalg.norm(ends[0] - ends[1]))
        if abs(gap - link["distance_mm"]) > 1e-5:
            raise ValueError("Section gap does not match its endpoints")
        distance = None if native.is_empty else float(sh.Point(mid).distance(native.boundary))
        joins.append(
            {
                "raw_midpoint_xy": ends.mean(axis=0).tolist(),
                "cache_xy": mid.tolist(),
                "gap_mm": gap,
                "native_boundary_distance_mm": distance,
            }
        )
    return {
        "layer_id": layer["layer_id"],
        "slice_z_mm": layer["slice_z"],
        "print_z_mm": layer["print_z"],
        "height_mm": layer["height"],
        "native_islands": len(layer["sliced_polygons"]),
        "source_area_mm2": source.area,
        "native_area_mm2": native.area,
        "intersection_mm2": source.intersection(native).area,
        "difference_mm2": delta.area,
        "bead_core_mm2": core.area,
        "invalid_source_loops": invalid_source,
        "invalid_native_polygons": invalid_native,
        "joins": joins,
    }


def check_floating(candidates, sections, rotation, center):
    """Validate each derived Orca island directly against this and the previous raw section."""
    from functools import lru_cache

    import shapely as sh

    @lru_cache(maxsize=8)
    def source(index):
        return source_geometry(sections[index], rotation, center)[0]

    observations = []
    for c in candidates:
        index = c["layer_id"]
        if not 0 < index < len(sections) or abs(sections[index]["plane_z_mm"] - c["slice_z_mm"]) > 1e-5:
            raise ValueError("Floating candidate is on a different plane")
        island = sh.Polygon(c["exterior_cache_xy_mm"], c["holes_cache_xy_mm"])
        if not island.is_valid:
            island = polygonal(sh.make_valid(island))
        if island.area <= 0:
            raise ValueError("Floating candidate has no material")
        outline = source(index)
        previous = source(index - 1)
        observations.append(
            {
                "layer_id": index,
                "print_z_mm": c["print_z_mm"],
                "area_mm2": island.area,
                "plate_xy_mm": c["representative_plate_xy_mm"],
                "covered_by_source_fraction": island.intersection(outline).area / island.area,
                "distance_to_previous_source_mm": None if previous.is_empty else island.distance(previous),
                "distance_to_previous_extrudable_mm": c["distance_to_previous_extrudable_mm"],
            }
        )
    return observations


def compare(args):
    from importlib.metadata import version

    import numpy as np

    if not np.isfinite(args.wall_mm) or args.wall_mm <= 0:
        raise ValueError("Provide a positive, finite nominal wall width")
    mesh_summary = json.loads((args.sections.parent / "summary.json").read_bytes())
    source_sha = digest(args.stl)
    if source_sha != mesh_summary["input_sha256"]:
        raise ValueError("Sections belong to another STL")
    rotation, center, plate = registration(args.stl, args.placement)
    with gzip.open(args.sections, "rt", encoding="utf-8") as f:
        sections = json.load(f)["layers"]
    cache = json.loads(args.native.read_bytes())["layers"]
    if not sections or len(sections) != len(cache):
        raise ValueError("Need raw cross-sections for every native slice, including unprinted slices")
    rows = [compare_layer(s, l, rotation, center, args.wall_mm) for s, l in zip(sections, cache)]
    i = sum(r["height_mm"] * r["intersection_mm2"] for r in rows)
    d = sum(r["height_mm"] * r["difference_mm2"] for r in rows)
    if i + d <= 0:
        raise ValueError("Empty slice comparison")
    result = {
        "schema_version": 1,
        "input_sha256": source_sha,
        "native_sha256": digest(args.native),
        "placement_sha256": digest(args.placement),
        "sections_sha256": digest(args.sections),
        "wall_width_mm": args.wall_mm,
        "numpy": version("numpy"),
        "shapely": version("shapely"),
        "raw_xy_rotation": rotation.tolist(),
        "rotated_bounds_center_xy": center.tolist(),
        "cache_to_plate_translation_xy": plate.tolist(),
        "layers": len(rows),
        "area_weighted_iou": i / (i + d),
        "differing_volume_mm3": d,
        "bead_width_difference_layers": [r["layer_id"] for r in rows if r["bead_core_mm2"] > 1e-8],
        "per_layer": rows,
    }
    if args.floating:
        probe = json.loads(args.floating.read_bytes())
        if (
            probe["source_stl_sha256"] != source_sha
            or probe["inputs"]["off"]["cache_sha256"] != result["native_sha256"]
        ):
            raise ValueError("Floating candidates belong to another source or native slice")
        result["floating_observations"] = check_floating(probe["candidates"], sections, rotation, center)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("stl", "placement", "native", "sections", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument(
        "--wall-mm", type=float, required=True, help="Nominal outer-wall width in the frozen profile"
    )
    parser.add_argument("--floating", type=Path, help="Orca probe report for this support-off cache")
    args = parser.parse_args()
    save(args.out, compare(args))


if __name__ == "__main__":
    main()
