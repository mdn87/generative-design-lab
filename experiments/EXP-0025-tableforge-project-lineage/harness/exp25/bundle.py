"""Freeze and verify the common EXP-0025 input bundle and the private held-out package.

Everything here is deterministic: the same TableForge revision and slicer produce the
same bytes, so both team bundles, and any later re-freeze, hash identically.
"""
from __future__ import annotations

import json
import math
import shutil
import struct
import subprocess
import zlib
from pathlib import Path

from .common import (LAB_START, RELAY, STUDY, TABLEFORGE_REV, canonical, load_json, png_size,
                     sha256_bytes, sha256_file, tableforge_root, utcnow, write_json)

BUNDLE_SCHEMA = "exp25-input-bundle/1"
PLANS = {"shrine": "expected/original", "quarantine": "expected/zombie"}
SLICER = {
    "name": "OrcaSlicer",
    "version": "2.3.2-rc",
    "version_source": "product string compiled into OrcaSlicer.dll; the launcher has no version resource",
    "files": {"orca-slicer.exe": "C:/Program Files/OrcaSlicer/orca-slicer.exe",
              "OrcaSlicer.dll": "C:/Program Files/OrcaSlicer/OrcaSlicer.dll"},
    "import_units": "millimetres",
}
LANDMARKS = [
    {"id": "objective", "label": "Shrine beacon (marked objective)", "cell": "6,1", "audience": "on-reveal", "marked": True},
    {"id": "chest", "label": "Reward chest", "cell": "6,4", "audience": "public", "marked": False},
    {"id": "start-auxiliar", "label": "Auxiliar start", "cell": "0,2", "audience": "public", "marked": False},
    {"id": "start-warden", "label": "Warden start", "cell": "1,2", "audience": "public", "marked": False},
]


class SourceMismatch(ValueError):
    pass


# --- TableForge sources -------------------------------------------------------------

def git_blob(repo: Path, rev: str, path: str) -> bytes:
    return subprocess.run(["git", "-C", str(repo), "show", f"{rev}:{path}"], check=True,
                          capture_output=True).stdout


def source_files(repo: Path | None = None) -> dict:
    """Read the pinned Relay sources and check them against every recorded hash."""
    repo = repo or tableforge_root()
    head = subprocess.run(["git", "-C", str(repo), "rev-parse", f"{TABLEFORGE_REV}^{{commit}}"],
                          check=True, capture_output=True, text=True).stdout.strip()
    if head != TABLEFORGE_REV:
        raise SourceMismatch(f"TableForge revision resolves to {head}")
    record = {a["role"]: a for a in load_json(STUDY / "experiment.json")["source_assets"] if a.get("sha256")}
    expected = {f"{PLANS['shrine']}/plan.json": record["original_encounter_plan"],
                f"{PLANS['quarantine']}/plan.json": record["alternate_encounter_plan"],
                f"{PLANS['shrine']}/scenario.json": record["relay_board_geometry"]}
    files = {}
    for name, folder in PLANS.items():
        for leaf in ("plan.json", "scenario.json"):
            rel = f"{folder}/{leaf}"
            files[rel] = {"data": git_blob(repo, TABLEFORGE_REV, f"{RELAY}/{rel}"), "role": f"{name}_{leaf[:-5]}"}
        plan = json.loads(files[f"{folder}/plan.json"]["data"])
        for item in plan["inputs"]:
            data = git_blob(repo, TABLEFORGE_REV, f"{RELAY}/{item['path']}")
            if len(data) != item["bytes"] or sha256_bytes(data) != item["sha256"]:
                raise SourceMismatch(f"{item['path']} does not match the {name} plan declaration")
            files[item["path"]] = {"data": data, "role": f"{name}_input"}
    for rel, want in expected.items():
        got = files[rel]["data"]
        if sha256_bytes(got) != want["sha256"] or len(got) != want["byte_size"]:
            raise SourceMismatch(f"{rel} does not match experiment.json")
    walls = [json.loads(files[f"{f}/scenario.json"]["data"])["boards"][0] for f in PLANS.values()]
    if walls[0]["coordinateSystem"] != walls[1]["coordinateSystem"] or walls[0]["extensions"] != walls[1]["extensions"]:
        raise SourceMismatch("The two Relay boards no longer share one layout")
    pngs = [k for k in files if k.endswith(".png")]
    if len(pngs) != 8:
        raise SourceMismatch(f"expected eight Relay images, found {len(pngs)}")
    for rel in files:
        files[rel]["git_blob"] = subprocess.run(["git", "-C", str(repo), "rev-parse", f"{TABLEFORGE_REV}:{RELAY}/{rel}"],
                                                check=True, capture_output=True, text=True).stdout.strip()
    return files


# --- Coordinator-authored fixtures ---------------------------------------------------

def board_overlay(scenario: bytes, landmarks=LANDMARKS) -> dict:
    board = json.loads(scenario)["boards"][0]
    params = board["coordinateSystem"]["parameters"]
    walls = board["extensions"]["tactical/v0.1"]["walls"]
    return {
        "schema": "exp25-board-overlay/1",
        "board_id": board["boardId"],
        "applies_to": ["Shrine Relay", "Quarantine Relay"],
        "cols": params["cols"], "rows": params["rows"], "cell_id_format": params["cellIdFormat"],
        "cell_size": {"inches": params["cellSizeInches"], "millimetres": round(params["cellSizeInches"] * 25.4, 1)},
        "edges_are_grid_lines": "Wall endpoints are grid-line coordinates; cell c,r spans x c..c+1 and y r..r+1.",
        "walls": [{"from": [w["x1"], w["y1"]], "to": [w["x2"], w["y2"]], "door": w["door"],
                   "blocks_movement": w["blocksMovement"]} for w in walls],
        "landmarks": landmarks,
        "source": f"tableforge@{TABLEFORGE_REV[:12]}:{RELAY}/{PLANS['shrine']}/scenario.json",
    }


def overlay_svg(overlay: dict) -> bytes:
    s, pad = 60, 20
    w, h = overlay["cols"] * s + 2 * pad, overlay["rows"] * s + 2 * pad
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">',
           f'<rect width="{w}" height="{h}" fill="#ffffff"/>']
    for c in range(overlay["cols"] + 1):
        out.append(f'<line x1="{pad + c * s}" y1="{pad}" x2="{pad + c * s}" y2="{pad + overlay["rows"] * s}" stroke="#bbbbbb"/>')
    for r in range(overlay["rows"] + 1):
        out.append(f'<line x1="{pad}" y1="{pad + r * s}" x2="{pad + overlay["cols"] * s}" y2="{pad + r * s}" stroke="#bbbbbb"/>')
    for wall in overlay["walls"]:
        (x1, y1), (x2, y2) = wall["from"], wall["to"]
        style = 'stroke="#c0392b" stroke-width="6" stroke-dasharray="8 6"' if wall["door"] else 'stroke="#111111" stroke-width="8"'
        out.append(f'<line x1="{pad + x1 * s}" y1="{pad + y1 * s}" x2="{pad + x2 * s}" y2="{pad + y2 * s}" {style}/>')
    for mark in overlay["landmarks"]:
        c, r = (int(v) for v in mark["cell"].split(","))
        cx, cy = pad + c * s + s // 2, pad + r * s + s // 2
        if mark["marked"]:
            out.append(f'<polygon points="{cx},{cy - 22} {cx + 22},{cy} {cx},{cy + 22} {cx - 22},{cy}" fill="#f1c40f" stroke="#111111" stroke-width="2"/>')
        else:
            out.append(f'<circle cx="{cx}" cy="{cy}" r="12" fill="none" stroke="#2c3e50" stroke-width="2"/>')
        out.append(f'<text x="{cx}" y="{cy + 27}" font-family="sans-serif" font-size="9" text-anchor="middle">{mark["id"]}</text>')
    out.append("</svg>")
    return ("\n".join(out) + "\n").encode("utf-8")


def _box(x0, x1, y0, y1, z0, z1):
    v = [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
    tris = []
    for a, b, c, d in [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]:
        tris += [(v[a], v[b], v[c]), (v[a], v[c], v[d])]
    return tris


def _octagon(radius, z0, z1):
    ring = [(round(radius * math.cos(math.pi / 8 + i * math.pi / 4), 6),
             round(radius * math.sin(math.pi / 8 + i * math.pi / 4), 6)) for i in range(8)]
    tris = []
    for i in range(8):
        (ax, ay), (bx, by) = ring[i], ring[(i + 1) % 8]
        tris += [((0, 0, z0), (bx, by, z0), (ax, ay, z0)), ((0, 0, z1), (ax, ay, z1), (bx, by, z1)),
                 ((ax, ay, z0), (bx, by, z0), (bx, by, z1)), ((ax, ay, z0), (bx, by, z1), (ax, ay, z1))]
    return tris


CHARACTER_PARTS = {
    "base": ("octagon", 0.75, 0.0, 0.12),
    "leg_right": ("box", -0.22, -0.05, -0.12, 0.12, 0.12, 0.95),
    "leg_left": ("box", 0.05, 0.22, -0.12, 0.12, 0.12, 0.95),
    "torso": ("box", -0.28, 0.28, -0.16, 0.16, 0.95, 1.50),
    "head": ("box", -0.13, 0.13, -0.13, 0.13, 1.50, 1.80),
    "shield_arm": ("box", -0.42, -0.28, -0.08, 0.08, 1.00, 1.45),
    "shield": ("box", -0.50, -0.42, -0.30, 0.30, 0.80, 1.40),
    "lantern_arm": ("box", 0.28, 0.40, -0.45, 0.07, 1.30, 1.42),
    "lantern": ("box", 0.25, 0.43, -0.63, -0.45, 1.02, 1.30),
    "pack": ("box", 0.00, 0.26, 0.16, 0.30, 1.05, 1.45),
}


def character_triangles(parts=CHARACTER_PARTS):
    tris = []
    for spec in parts.values():
        tris += _octagon(*spec[1:]) if spec[0] == "octagon" else _box(*spec[1:])
    return tris


def character_stl(parts=CHARACTER_PARTS, name="lantern_warden") -> bytes:
    tris = character_triangles(parts)
    lines = [f"solid {name}"]
    for a, b, c in tris:
        ux, uy, uz = (b[i] - a[i] for i in range(3))
        vx, vy, vz = (c[i] - a[i] for i in range(3))
        n = (uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx)
        length = sum(k * k for k in n) ** 0.5 or 1.0
        lines.append("  facet normal " + " ".join(f"{k / length:.6f}" for k in n))
        lines.append("    outer loop")
        lines += ["      vertex " + " ".join(f"{k:.6f}" for k in p) for p in (a, b, c)]
        lines.append("    endloop")
        lines.append("  endfacet")
    lines.append(f"endsolid {name}")
    return ("\n".join(lines) + "\n").encode("ascii")


def character_record(stl: bytes, revision=1, parts=CHARACTER_PARTS) -> dict:
    points = [p for tri in character_triangles(parts) for p in tri]
    xs, ys, zs = ([round(p[i], 6) for p in points] for i in range(3))
    return {
        "schema": "exp25-character/1",
        "id": "lantern-warden", "name": "Lantern Warden", "archetype": "hero (Relay warden)",
        "revision": revision, "model_file": "lantern-warden.stl", "model_sha256": sha256_bytes(stl),
        "description": "Placeholder-tier figure on an octagonal base: tower shield on its right arm, lantern held forward in its left hand, pack on its back.",
        "rights": {"creator": "EXP-0025 coordinator harness (procedural geometry)", "permission": "project-original",
                   "license": "CC0-1.0", "cleared_for": ["printing", "rendering", "publication"]},
        "units": "metres", "up_axis": "+Z", "front": "-Y",
        "figure_height_m": 1.80, "bounding_box_m": {"x": [min(xs), max(xs)], "y": [min(ys), max(ys)], "z": [min(zs), max(zs)]},
        "base_octagon_m": {"across_corners": round(2 * parts["base"][1], 3),
                           "across_flats": round(2 * parts["base"][1] * math.cos(math.pi / 8), 3)},
        "asymmetry": "Shield at -X (the figure's right), lantern at +X and forward (-Y), pack at +Y. A mirrored render swaps shield and lantern.",
        "geometry_note": "Overlapping closed box shells, not one merged manifold; slicers merge them when slicing.",
    }


def _unsupplied(label: str) -> str:
    """A stable digest standing in for an attempt output that is not part of the bundle."""
    return sha256_bytes(f"exp25 unsupplied attempt output {label}".encode())


def receipts(variant="common") -> dict:
    """Sample production receipts: a reject, a retry, a duplicated charge, an unknown price."""
    rows = [
        {"receipt_id": "r-101", "charge_id": "ch-101", "route": "hosted-image-api", "attempt": "a1", "retry_of": None,
         "outcome": "rejected", "reason": "Silhouette unreadable at 32 x 32", "amount_usd": 0.04, "source": "provider invoice",
         "output_sha256": _unsupplied("a1"), "output_supplied": False},
        {"receipt_id": "r-102", "charge_id": "ch-102", "route": "hosted-image-api", "attempt": "a2", "retry_of": "a1",
         "outcome": "accepted", "reason": None, "amount_usd": 0.04, "source": "provider invoice",
         "output_sha256": "fecd0fb9bb2fa1f038e11b3487436cf49b4cb40dc3d78fe7512ac7de3ca66d20", "output_supplied": True},
        {"receipt_id": "r-103", "charge_id": "ch-102", "route": "hosted-image-api", "attempt": "a2", "retry_of": "a1",
         "outcome": "accepted", "reason": None, "amount_usd": 0.04, "source": "job log (same charge reported again)",
         "output_sha256": "fecd0fb9bb2fa1f038e11b3487436cf49b4cb40dc3d78fe7512ac7de3ca66d20", "output_supplied": True},
        {"receipt_id": "r-201", "charge_id": "ch-201", "route": "local-gpu-and-cleanup", "attempt": "b1", "retry_of": None,
         "outcome": "repair_needed", "reason": "Edge halo against dark backgrounds", "amount_usd": None,
         "price_status": "unknown: GPU-minute rate was not recorded", "quantity": {"gpu_minutes": 3.2},
         "source": "local job log", "output_sha256": _unsupplied("b1"), "output_supplied": False},
        {"receipt_id": "r-202", "charge_id": None, "route": "local-gpu-and-cleanup", "attempt": "b2", "retry_of": "b1",
         "outcome": "accepted", "reason": "Manual halo cleanup", "amount_usd": 0.0, "quantity": {"designer_minutes": 9},
         "source": "designer time sheet (no model charge)",
         "output_sha256": _unsupplied("b2"), "output_supplied": False},
    ]
    if variant == "heldout":
        rows[0].update(amount_usd=0.05)
        rows[1].update(amount_usd=0.05)
        rows[2].update(amount_usd=0.05)
        rows.append({"receipt_id": "r-104", "charge_id": "ch-104", "route": "hosted-image-api", "attempt": "a3", "retry_of": "a2",
                     "outcome": "rejected", "reason": "Upscale artefacts", "amount_usd": None,
                     "price_status": "unknown: invoice line missing", "source": "job log",
                     "output_sha256": _unsupplied("a3"), "output_supplied": False})
    return {"schema": "exp25-asset-receipts/1", "asset": {"id": "shrine-reward", "role": "reward", "native_size": [96, 96],
            "plan_path": "art/reward.png", "source_path": "art/shrine-reward.png"},
            "currency": "USD", "note": "A receipt line can repeat a charge; charge_id identifies the charge.", "receipts": rows}


def slicer_pin() -> dict:
    files = {}
    for name, path in SLICER["files"].items():
        p = Path(path)
        files[name] = {"path": path, "sha256": sha256_file(p) if p.is_file() else None, "bytes": p.stat().st_size if p.is_file() else None}
    return dict(SLICER, files=files)


def png_rgb(width, height, pixel) -> bytes:
    raw = b"".join(b"\x00" + b"".join(bytes(pixel(x, y)) for x in range(width)) for y in range(height))
    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def synthetic_sources() -> dict:
    """Stand-in Relay sources with the real layout, for tests and rehearsals that must not copy real inputs."""
    scenario = {"boards": [{"boardId": "shrine-relay", "coordinateSystem": {"type": "square-grid", "parameters": {
        "cols": 8, "rows": 6, "coordinateSpace": "relay-grid", "cellIdFormat": "col,row", "cellSizeInches": 1}},
        "extensions": {"tactical/v0.1": {"walls": [
            {"x1": 4, "y1": 0, "x2": 4, "y2": 2, "blocksMovement": True, "door": False},
            {"x1": 4, "y1": 2, "x2": 4, "y2": 3, "blocksMovement": True, "door": True}]}}}]}
    files = {}
    for name, folder in PLANS.items():
        files[f"{folder}/plan.json"] = {"data": canonical({"plan": name}), "role": f"{name}_plan", "git_blob": "0" * 40}
        files[f"{folder}/scenario.json"] = {"data": canonical(scenario), "role": f"{name}_scenario", "git_blob": "0" * 40}
        for kind, size in (("scene", (256, 144)), ("thumb", (64, 64)), ("reward", (96, 96)), ("reward-thumb", (32, 32))):
            data = png_rgb(*size, lambda x, y, s=len(name): (x % 256, y % 256, s * 9))
            files[f"art/{name}-{kind}.png"] = {"data": data, "role": f"{name}_input", "git_blob": "0" * 40}
    return files


# --- Bundle assembly ------------------------------------------------------------------

README = """# Relay review kit inputs

These files are the shared starting material for the artwork review kit. Keep them
unchanged and write new outputs elsewhere in the repository. `manifest.json` lists
every file with its size, SHA-256 and units.

- `tableforge/relay-v1/` holds immutable copies of the Shrine Relay (`expected/original`)
  and Quarantine Relay (`expected/zombie`) compiled plans, boards, layer packages and the
  eight source images from TableForge revision {rev}.
- `board/` marks the shared 8 x 6 layout: walls, the door and the marked objective.
  One cell is one inch (25.4 mm).
- `character/` is a rights-cleared placeholder character. Its model units are metres,
  +Z is up and the figure faces -Y.
- `receipts/` holds sample production receipts for one reward asset.
- `tools/slicer.json` pins the slicing software installed on this computer.
"""


def build_bundle(dest: Path, files: dict | None = None) -> dict:
    """Write the common bundle into an empty directory and return its manifest."""
    dest = Path(dest)
    if dest.exists() and any(dest.iterdir()):
        raise FileExistsError(f"{dest} is not empty")
    files = files or source_files()
    entries = {}

    def put(rel, data, role, **facts):
        path = dest / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        entry = {"bytes": len(data), "sha256": sha256_bytes(data), "role": role, **facts}
        size = png_size(data) if rel.endswith(".png") else None
        if size:
            entry["pixels"] = list(size)
        entries[rel] = entry

    for rel, item in sorted(files.items()):
        put(f"tableforge/relay-v1/{rel}", item["data"], item["role"],
            source={"repository": "tableforge", "revision": TABLEFORGE_REV, "path": f"{RELAY}/{rel}", "git_blob": item["git_blob"]})
    overlay = board_overlay(files[f"{PLANS['shrine']}/scenario.json"]["data"])
    put("board/relay-board-overlay.json", canonical(overlay), "board_overlay", units={"cell": "1 inch"})
    put("board/relay-board-overlay.svg", overlay_svg(overlay), "board_overlay_render")
    stl = character_stl()
    put("character/lantern-warden.stl", stl, "character_model", units={"model": "metres", "up": "+Z"})
    put("character/lantern-warden.json", canonical(character_record(stl)), "character_identity")
    put("receipts/asset-receipts.json", canonical(receipts()), "sample_receipts", units={"currency": "USD"})
    put("tools/slicer.json", canonical(slicer_pin()), "slicer_pin")
    put("README.md", README.format(rev=TABLEFORGE_REV).encode("utf-8"), "readme")
    manifest = {"schema": BUNDLE_SCHEMA, "lab_start": LAB_START, "tableforge_revision": TABLEFORGE_REV, "files": entries}
    manifest["bundle_sha256"] = sha256_bytes(canonical(entries))
    write_json(dest / "manifest.json", manifest)
    return manifest


def verify_bundle(folder: Path, manifest: dict | None = None, *, slicer=True) -> dict:
    """Re-hash a bundle copy. Any changed, missing or extra file is reported."""
    folder = Path(folder)
    manifest = manifest or load_json(folder / "manifest.json")
    changed, missing = [], []
    for rel, entry in manifest["files"].items():
        path = folder / rel
        if not path.is_file():
            missing.append(rel)
        elif path.stat().st_size != entry["bytes"] or sha256_file(path) != entry["sha256"]:
            changed.append(rel)
    present = {p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()}
    extra = sorted(present - set(manifest["files"]) - {"manifest.json"})
    copy = folder / "manifest.json"
    manifest_ok = copy.is_file() and load_json(copy) == manifest
    drift = []
    if slicer:
        pin = json.loads((folder / "tools/slicer.json").read_bytes()) if (folder / "tools/slicer.json").is_file() else slicer_pin()
        for name, item in pin["files"].items():
            p = Path(item["path"])
            if not p.is_file() or sha256_file(p) != item["sha256"]:
                drift.append(name)
    ok = not (changed or missing or extra or drift) and manifest_ok and sha256_bytes(canonical(manifest["files"])) == manifest["bundle_sha256"]
    return {"ok": ok, "bundle_sha256": manifest["bundle_sha256"], "changed": sorted(changed), "missing": sorted(missing),
            "extra": extra, "manifest_matches": manifest_ok, "slicer_drift": drift, "checked_at": utcnow()}


# --- Private held-out package and late change -----------------------------------------

LATE_CHANGE = """# Revision request R2 from the game master

Two decisions changed after playtesting. Apply both to the kit you have already built and keep
everything that depends on them consistent.

1. **Shrine reward, revision R2.** The Shrine Relay reward is being redrawn so players can tell it
   from the Quarantine reward at a glance. In the editable reward master, change the reward's main
   fill to deep teal (#1F6F78) and add a white notch at the top centre. Regenerate the 96 x 96 icon
   and the 32 x 32 thumbnail from the master. The previously approved revision must still be
   reproducible byte for byte, and the GM proof sheet must show which revision is current.
2. **The Shrine clue moves to a later reveal.** The room clue must no longer appear when the
   players first enter. It now appears only at a second reveal step, after the shrine beacon (the
   marked objective) is lit. Update the player-view storyboard and anything else that shows when
   the clue becomes visible. GM-only material stays private at every step.

The redraw produced new production receipts, supplied in `requests/R2/r2-receipts.json`. Record
them against the revised reward in the cost comparison. Keep the earlier receipts and history.
"""


def r2_receipts() -> dict:
    return {"schema": "exp25-asset-receipts/1", "asset": {"id": "shrine-reward", "role": "reward", "revision": "R2"},
            "currency": "USD", "receipts": [
                {"receipt_id": "r-301", "charge_id": "ch-301", "route": "hosted-image-api", "attempt": "r2-a1", "retry_of": None,
                 "outcome": "rejected", "reason": "Notch too small at 32 x 32", "amount_usd": 0.04, "source": "provider invoice"},
                {"receipt_id": "r-302", "charge_id": "ch-302", "route": "hosted-image-api", "attempt": "r2-a2", "retry_of": "r2-a1",
                 "outcome": "accepted", "reason": None, "amount_usd": 0.04, "source": "provider invoice"},
                {"receipt_id": "r-303", "charge_id": "ch-302", "route": "hosted-image-api", "attempt": "r2-a2", "retry_of": "r2-a1",
                 "outcome": "accepted", "reason": None, "amount_usd": 0.04, "source": "job log (same charge reported again)"}]}


REVIEW_TASKS = [
    {"id": "trace", "prompt": "Follow the Quarantine Relay reward from its plan entry to the GM proof sheet. Are its source, checksum, native size and audience shown?"},
    {"id": "integrity", "prompt": "Does the kit flag a missing image and a same-size substitution, naming the affected asset?"},
    {"id": "reward", "prompt": "Is the revised Shrine reward (R2) current, are both exports shown, and can the earlier approved revision be reproduced?"},
    {"id": "layout", "prompt": "Do the two room themes keep the walls, door and marked objective fixed, and would a one-cell displacement be visible?"},
    {"id": "reveal", "prompt": "In the player view, does the clue appear only after the beacon is lit, with GM-only material hidden?"},
    {"id": "miniature", "prompt": "Do the miniature and portraits name the same model revision and a stated physical scale, and does the slicer evidence show that size?"},
    {"id": "cost", "prompt": "Reconcile the reward's cost: is each charge counted once, are rejects and repairs included, and is the unknown price left unknown?"},
]


def build_private(dest: Path, bundle: Path) -> dict:
    """Freeze the late change, the held-out replay package and its expected results."""
    dest = Path(dest)
    if dest.exists() and any(dest.iterdir()):
        raise FileExistsError(f"{dest} is not empty")
    change = dest / "late-change"
    change.mkdir(parents=True)
    (change / "late-change.md").write_bytes(LATE_CHANGE.encode("utf-8"))
    (change / "r2-receipts.json").write_bytes(canonical(r2_receipts()))
    package = dest / "heldout-package"
    shutil.copytree(bundle, package)
    (package / "manifest.json").unlink()
    art = package / "tableforge/relay-v1/art"
    (art / "shrine-thumb.png").unlink()
    substitute = png_rgb(256, 144, lambda x, y: ((x * 7) % 256, (y * 11) % 256, 96))
    (art / "quarantine-scene.png").write_bytes(substitute)
    moved = [dict(m, cell="6,2") if m["id"] == "objective" else m for m in LANDMARKS]
    overlay = board_overlay((bundle / f"tableforge/relay-v1/{PLANS['shrine']}/scenario.json").read_bytes(), moved)
    (package / "board/relay-board-overlay.json").write_bytes(canonical(overlay))
    (package / "board/relay-board-overlay.svg").write_bytes(overlay_svg(overlay))
    parts = dict(CHARACTER_PARTS, lantern=("box", 0.25, 0.43, -0.63, -0.45, 0.95, 1.23))
    stl = character_stl(parts)
    (package / "character/lantern-warden.stl").write_bytes(stl)
    (package / "character/lantern-warden.json").write_bytes(canonical(character_record(stl, revision=2, parts=parts)))
    (package / "receipts/asset-receipts.json").write_bytes(canonical(receipts("heldout")))
    (package / "README.md").write_bytes(README.format(rev=TABLEFORGE_REV).encode("utf-8").replace(
        b"# Relay review kit inputs", b"# Relay review kit inputs (replay package)"))
    # The package manifest states what the delivery should contain: TableForge files as their plans
    # declare them, new versions of the coordinator files. Two art files do not match it.
    original = load_json(bundle / "manifest.json")["files"]
    intended = {}
    for rel, entry in original.items():
        if rel.startswith("tableforge/"):
            intended[rel] = entry
        else:
            data = (package / rel).read_bytes()
            intended[rel] = dict(entry, bytes=len(data), sha256=sha256_bytes(data))
    write_json(package / "manifest.json", {"schema": BUNDLE_SCHEMA, "package": "replay", "lab_start": LAB_START,
                                           "tableforge_revision": TABLEFORGE_REV, "files": intended,
                                           "bundle_sha256": sha256_bytes(canonical(intended))})
    held = {p.relative_to(package).as_posix(): {"bytes": p.stat().st_size, "sha256": sha256_file(p)}
            for p in sorted(package.rglob("*")) if p.is_file()}
    expected = {
        "schema": "exp25-expected-replay/1",
        "missing": ["tableforge/relay-v1/art/shrine-thumb.png"],
        "substituted_same_size": [{"path": "tableforge/relay-v1/art/quarantine-scene.png", "pixels": [256, 144],
                                   "declared_sha256": load_json(bundle / "manifest.json")["files"]["tableforge/relay-v1/art/quarantine-scene.png"]["sha256"],
                                   "found_sha256": sha256_bytes(substitute)}],
        "objective_cell": "6,2", "objective_cell_in_common_bundle": "6,1",
        "character": {"revision": 2, "model_sha256": sha256_bytes(stl), "figure_height_m": 1.80},
        "costs": {"hosted-image-api": {"known_usd": 0.10, "unknown_price_attempts": ["a3"], "charges_counted_once": ["ch-102"]},
                  "local-gpu-and-cleanup": {"known_usd": 0.0, "unknown_price_attempts": ["b1"]},
                  "revision_r2": {"known_usd": 0.08, "charges_counted_once": ["ch-302"]}},
        "carried_decisions_to_check": [
            "Shrine reward R2 is current and R1 remains reproducible byte for byte.",
            "The Shrine clue appears only at the second reveal step, after the beacon is lit.",
            "The miniature keeps the team's stated physical scale and revision link.",
        ],
    }
    write_json(dest / "expected-results.json", expected)
    write_json(dest / "review-tasks.json", {"schema": "exp25-review-tasks/1", "tasks": REVIEW_TASKS})
    write_json(dest / "heldout-manifest.json", {"files": held, "package_sha256": sha256_bytes(canonical(held))})
    frozen = {p.relative_to(dest).as_posix(): sha256_file(p) for p in sorted(dest.rglob("*")) if p.is_file()}
    return {"files": frozen, "private_sha256": sha256_bytes(canonical(frozen))}


def verify_private(dest: Path, freeze: dict) -> dict:
    dest = Path(dest)
    now = {p.relative_to(dest).as_posix(): sha256_file(p) for p in sorted(dest.rglob("*")) if p.is_file()}
    changed = sorted(k for k in freeze["files"] if now.get(k) != freeze["files"][k])
    extra = sorted(set(now) - set(freeze["files"]))
    return {"ok": not changed and not extra, "changed_or_missing": changed, "extra": extra}
