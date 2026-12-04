"""Locate raw STL topology errors and section gaps at the Orca model's slicing planes.

Usage: python scripts/gryphon_mesh_sections.py INPUT.stl obj_ID.json --out FRESH_DIR
An Orca G-code file can supply approximate planes for emitted layers if no cache exists.
The input must sit flat on the bed as oriented in its STL. XY stays in STL coordinates.
Python with NumPy and SciPy is required. All coordinates and distances are millimetres.
"""

from __future__ import annotations

import argparse
import gzip
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from mesh_qa import sha256_file
from scipy.optimize import linear_sum_assignment
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial.distance import cdist

STL_RECORD = np.dtype([("normal", "<f4", 3), ("points", "<f4", (3, 3)), ("attribute", "<u2")])


def read_binary_mesh(path):
    data = path.read_bytes()
    count = int.from_bytes(data[80:84], "little")
    if count == 0 or len(data) != 84 + 50 * count:
        raise ValueError("Expected a complete, nonempty binary STL")
    records = np.frombuffer(data, dtype=STL_RECORD, offset=84)
    if not np.isfinite(records["points"]).all() or not np.isfinite(records["normal"]).all():
        raise ValueError("Nonfinite STL coordinate or normal")
    return records["points"].astype(float), records["normal"].astype(float)


def layer_planes(path):
    if path.suffix.lower() == ".json":
        cache = json.loads(path.read_bytes())
        layers = [(float(layer["print_z"]), float(layer["slice_z"])) for layer in cache["layers"]]
    else:
        layers = []
        with path.open(encoding="utf-8-sig") as lines:
            for line in lines:
                if line.startswith(";Z:"):
                    top = float(line[3:])
                    height_line = next(lines, "")
                    if not height_line.startswith(";HEIGHT:"):
                        raise ValueError("Expected an Orca layer height directly after its Z label")
                    layers.append((top, top - float(height_line[8:]) / 2))
    prev_top = 0.0
    for top, mid in layers:
        if not np.isfinite(top) or not prev_top < mid < top:
            raise ValueError("Invalid or non-monotonic Orca model slicing plane")
        prev_top = top
    if not layers:
        raise ValueError("No model slicing planes")
    return layers


class SourceMesh:
    def __init__(self, points):
        self.vertices, indices = np.unique(points.reshape(-1, 3), axis=0, return_inverse=True)
        self.faces = indices.reshape(-1, 3)
        edge_starts = self.faces
        edge_ends = np.roll(self.faces, -1, axis=1)
        directed = np.stack([edge_starts, edge_ends], axis=-1).reshape(-1, 2)
        self.edges, indices, self.incidence = np.unique(
            np.sort(directed, axis=1), axis=0, return_inverse=True, return_counts=True
        )
        self.face_edges = indices.reshape(-1, 3)
        self.balance = np.bincount(indices, np.sign(directed[:, 1] - directed[:, 0]))
        self.z = self.vertices[:, 2]
        face_z = self.z[self.faces]
        self.min_z = face_z.min(axis=1)
        self.max_z = face_z.max(axis=1)

    def topology(self, stored_normals):
        xyz = self.vertices[self.faces]
        face_normals = np.cross(xyz[:, 1] - xyz[:, 0], xyz[:, 2] - xyz[:, 0])
        dot = np.sum(face_normals * stored_normals, axis=1)
        endpoint_edges = {
            "boundary": self.edges[self.incidence == 1],
            "more_than_two_faces": self.edges[self.incidence > 2],
            "two_faces_same_direction": self.edges[(self.incidence == 2) & (self.balance != 0)],
        }
        problems = {
            kind + "_edges_xyz": self.vertices[edges].tolist() for kind, edges in endpoint_edges.items()
        }
        problems["opposed_stored_normal_faces_xyz"] = xyz[dot < 0].tolist()
        graph = coo_matrix(
            (np.ones(len(self.edges), dtype=bool), self.edges.T),
            shape=(len(self.vertices), len(self.vertices)),
        )
        # Faces touching only at one vertex are connected in the above graph. Also
        # quantify connectivity through shared edges, including edges with 3+ faces.
        edge_ids = self.face_edges.ravel()
        order = np.argsort(edge_ids)
        paired = edge_ids[order[:-1]] == edge_ids[order[1:]]
        face_pairs = (order[:-1][paired] // 3, order[1:][paired] // 3)
        graph_faces = coo_matrix(
            (np.ones(len(face_pairs[0]), dtype=bool), face_pairs), shape=(len(xyz), len(xyz))
        )
        groups, labels = connected_components(graph_faces, directed=False)
        components = []
        for group in range(groups):
            block = xyz[labels == group]
            components.append(
                {
                    "faces": len(block),
                    "source_bounds_mm": [block.min((0, 1)).tolist(), block.max((0, 1)).tolist()],
                }
            )
        problems["edge_connected_face_groups"] = sorted(components, key=lambda c: -c["faces"])
        counts = {
            "faces": len(self.faces),
            "vertices": len(self.vertices),
            "vertex_connected_components": int(
                connected_components(graph, directed=False, return_labels=False)
            ),
            "edge_connected_face_components": int(groups),
            "edge_connected_face_counts": [c["faces"] for c in problems["edge_connected_face_groups"]],
            "two_face_edges": int(np.sum(self.incidence == 2)),
            "degenerate_faces": int(np.sum((face_normals == 0).all(axis=1))),
            "opposed_stored_normals": int(np.sum(dot < 0)),
            "zero_stored_normals": int(np.sum((stored_normals == 0).all(axis=1))),
        }
        counts.update({kind + "_edges": len(edges) for kind, edges in endpoint_edges.items()})
        return counts, problems

    def section(self, z):
        # Half-open height intervals assign an exactly horizontal edge to one side.
        active = (self.min_z <= z) & (z < self.max_z)
        faces = self.faces[active]
        at_or_below = self.z[faces] <= z
        after = np.roll(at_or_below, -1, axis=1)
        edges = self.face_edges[active]
        rising = edges[at_or_below & ~after]
        falling = edges[~at_or_below & after]
        crossed = np.unique(np.concatenate((falling, rising)))
        source_nodes = self.edges[crossed]
        a, b = self.vertices[source_nodes[:, 0]], self.vertices[source_nodes[:, 1]]
        t = (z - a[:, 2]) / (b[:, 2] - a[:, 2])
        intersections = a[:, :2] + (b[:, :2] - a[:, :2]) * t[:, None]
        # All edges intersecting exactly at a mesh vertex share that vertex's identity.
        nodes = np.where(
            a[:, 2] == z, -source_nodes[:, 0] - 1, np.where(b[:, 2] == z, -source_nodes[:, 1] - 1, crossed)
        )
        edge_to_node = dict(zip(crossed.tolist(), nodes.tolist()))
        locations = dict(zip(nodes.tolist(), intersections.tolist()))
        segments = [
            (edge_to_node[f], edge_to_node[r])
            for f, r in zip(falling.tolist(), rising.tolist())
            if edge_to_node[f] != edge_to_node[r]
        ]
        paths, branches = trace_segments(segments)
        closed, opened = [], []
        for path in paths:
            (closed if path[0] == path[-1] else opened).append([locations[n] for n in path])
        gaps = minimum_sum_gaps(opened) if not branches else None
        return {
            "closed_paths_xy": closed,
            "open_chains_xy": opened,
            "branch_nodes_xy": [locations[n] for n in branches],
            "gap_pairs": gaps,
        }


def trace_segments(segments):
    """Partition every directed triangle intersection into maximal directed paths."""
    outgoing = defaultdict(list)
    incoming = Counter()
    for i, (start, end) in enumerate(segments):
        outgoing[start].append(i)
        incoming[end] += 1
    nodes = outgoing.keys() | incoming.keys()
    regular = {v for v in nodes if len(outgoing.get(v, ())) == 1 and incoming[v] == 1}
    branches = sorted(v for v in nodes if len(outgoing.get(v, ())) > 1 or incoming[v] > 1)
    seen = set()
    paths = []
    # Walk from endpoints/junctions first. Remaining edges form closed cycles.
    first = [i for i, (start, _) in enumerate(segments) if start not in regular]
    for i in (*first, *range(len(segments))):
        if i in seen:
            continue
        path = [segments[i][0]]
        while i not in seen:
            seen.add(i)
            end = segments[i][1]
            path.append(end)
            if end not in regular:
                break
            i = outgoing[end][0]
        paths.append(path)
    return paths, branches


def minimum_sum_gaps(chains):
    """Pair each chain end once to a start. The inferred joins are measured hypotheses."""
    if not chains:
        return []
    start = [chain[0] for chain in chains]
    end = [chain[-1] for chain in chains]
    distances = cdist(end, start)
    rows, cols = linear_sum_assignment(distances)
    return [
        {"end_chain": int(i), "start_chain": int(j), "distance_mm": float(distances[i, j])}
        for i, j in zip(rows, cols)
    ]


def write_gzip(path, data):
    with gzip.open(path, "xt", encoding="utf-8", compresslevel=6) as stream:
        json.dump(data, stream, separators=(",", ":"), allow_nan=False)


def analyze(stl, plane_input, out):
    points, stored_normals = read_binary_mesh(stl)
    mesh = SourceMesh(points)
    layers = layer_planes(plane_input)
    topology, problems = mesh.topology(stored_normals)
    floor = float(mesh.z.min())
    out.mkdir(parents=True, exist_ok=False)
    write_gzip(out / "topology.json.gz", problems)
    distances = []
    open_layers = branched_layers = 0
    with gzip.open(out / "sections.json.gz", "xt", encoding="utf-8", compresslevel=6) as stream:
        stream.write('{"layers":[')
        for i, (top, mid) in enumerate(layers):
            section = mesh.section(floor + mid)
            if i:
                stream.write(",")
            json.dump(
                {"print_z_mm": top, "plane_z_mm": mid, "source_z_mm": floor + mid, **section},
                stream,
                separators=(",", ":"),
                allow_nan=False,
            )
            open_layers += bool(section["open_chains_xy"])
            branched_layers += bool(section["branch_nodes_xy"])
            distances.extend(gap["distance_mm"] for gap in (section["gap_pairs"] or ()))
        stream.write("]}\n")
    plane_source = "orca_object_cache" if plane_input.suffix.lower() == ".json" else "gcode_midplanes"
    summary = {
        "input_sha256": sha256_file(stl),
        "plane_input_sha256": sha256_file(plane_input),
        "plane_source": plane_source,
        "source_z_min_mm": floor,
        "source_bounds_mm": [mesh.vertices.min(0).tolist(), mesh.vertices.max(0).tolist()],
        "topology": topology,
        "layer_count": len(layers),
        "layers_with_open_chains": open_layers,
        "layers_with_branch_nodes": branched_layers,
        "inferred_gap_count": len(distances),
        "gap_percentiles_mm": {str(p): float(np.percentile(distances, p)) for p in (0, 50, 95, 99, 100)}
        if distances
        else {},
        "frame": "XY in raw STL coordinates; plane_z_mm and print_z_mm are bed-relative.",
        "gap_method": "Within each unbranched plane, pair directed open-chain ends to starts "
        "one-to-one with minimum total XY distance. These joins are inferred and "
        "are not the slicer's toolpaths or a modification of the STL.",
        "normal_scope": "Stored-normal and shared-edge tests detect local disagreements. "
        "An open surface does not enclose a volume that defines global exterior.",
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stl", type=Path)
    parser.add_argument("plane_input", type=Path, help="Orca obj_ID.json or plate.gcode")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(analyze(args.stl, args.plane_input, args.out), indent=2))
