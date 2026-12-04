#!/usr/bin/env python3
"""Portfolio design pilot: EXP-0010 registered-comparison replay plus a project-authored fit coupon.

Prints one ``project-checks/v1`` JSON object. Standard library only; the replay also needs ImageMagick
(``magick``) and the retained PNGs, the mesh_qa cross-check needs ``trimesh``. A missing tool or input
gives ``incomplete``, never ``pass``. Bulk files go to private scratch outside the checkout and MyDocs.
Usage: python scripts/design_review.py [--source-root LAB_CHECKOUT] [--scratch DIR]"""

from __future__ import annotations

import argparse, datetime, hashlib, importlib.util, json, os, re, shutil, struct, subprocess, sys, tempfile, time  # noqa: E401
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "docs" / "fit-specimen.json"
EXP = "experiments/EXP-0010-fixed-geometry-product-lighting-material-variant"
RUN = f"{EXP}/runs/RUN-0010-001"
SOURCE_REL = f"{EXP}/assets/reference/EXP-0009-guided-source.png"
VARIANT_REL = f"{RUN}/output/charcoal-low-key-variant.png"
MANIFEST_REL = f"{RUN}/output/comparison-manifest.json"
BUILDER_REL = f"{RUN}/native/build_comparison.py"
BM0002 = "benchmarks/BM-0002-hosted-vs-rented-3d/benchmark.json"
SCHEMA, PROJECT = "project-checks/v1", "generative-design-lab"
VERDICTS = {"pass", "fail", "incomplete", "human_required"}
VARIANTS = ("conventional", "candidate")
_PATHLIKE = re.compile(
    r"[A-Za-z]:[\\/]|\\\\|/(?:Users|home|tmp|mnt|var|private)/|MyDocs|AppData", re.I
)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def text_sha256(
    path: Path,
) -> str:  # LF-normalised so a CRLF checkout matches the recorded hash
    return hashlib.sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def case(cid: str, verdict: str, expected: str, observed: str, exercised: int) -> dict:
    if verdict not in VERDICTS:
        raise ValueError(f"unknown verdict {verdict!r}")
    exercised = max(0, int(exercised))
    if verdict == "pass" and exercised == 0:
        verdict = "incomplete"  # a pass requires actual execution
    safe = lambda text: (
        "[redacted path-like text]" if _PATHLIKE.search(text) else text[:240]
    )  # noqa: E731
    return {
        "id": cid,
        "verdict": verdict,
        "expected": safe(expected),
        "observed": safe(observed),
        "exercised": exercised,
    }


def _outside_private_tree(path: Path) -> bool:
    path = Path(path).resolve()
    if (
        path == ROOT
        or ROOT in path.parents
        or any(p.lower() in {"mydocs", "onedrive", "dropbox"} for p in path.parts)
    ):
        return False
    return not any(
        (parent / ".git").exists() or (parent / ".stfolder").exists()
        for parent in (path, *path.parents)
    )


def guard_scratch(path: Path) -> Path:
    if not _outside_private_tree(path):
        raise ValueError("scratch must sit outside the lab checkout and MyDocs")
    path = Path(path).resolve()
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    return path


def default_scratch() -> Path:
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    base = Path(tempfile.gettempdir())
    base = base if _outside_private_tree(base) else Path.home() / ".cache"
    return base / "design-review-scratch" / f"{stamp}-{os.getpid()}"


def default_source_root() -> Path:
    env = os.environ.get("DESIGN_LAB_SOURCE_ROOT")
    return (
        Path(env)
        if env
        else Path.home() / "Desktop" / "MyDocs" / "generative-design-lab"
    )


def revision() -> str:
    try:
        out = subprocess.run(
            ["git", "-C", str(ROOT), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
            timeout=30,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    return out if re.fullmatch(r"[0-9a-f]{40,64}", out) else "unknown"


# --- EXP-0010 registered comparison replay -------------------------------------------------
def _replay(found: dict, tracked: dict, scratch: Path, expected: str) -> dict:
    ref, out = scratch / "exp0010" / "reference", scratch / "exp0010" / "output"
    for folder in (ref, out):
        folder.mkdir(parents=True, exist_ok=True)
    spec = importlib.util.spec_from_file_location(
        "exp0010_build_comparison", ROOT / BUILDER_REL
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # tracked builder, every path redirected to scratch
    mod.SOURCE, mod.VARIANT = (
        ref / "EXP-0009-guided-source.png",
        out / "charcoal-low-key-variant.png",
    )
    shutil.copyfile(found["source"], mod.SOURCE)  # originals are only read
    shutil.copyfile(found["variant"], mod.VARIANT)
    mod.SHEET, mod.MANIFEST = (
        out / "registered-side-by-side.png",
        out / "comparison-manifest.json",
    )
    mod.SOURCE_EDGES, mod.VARIANT_EDGES = (
        out / "source-edges.png",
        out / "variant-edges.png",
    )
    mod.EDGE_DIFF, mod.PIXEL_DIFF = (
        out / "edge-difference.png",
        out / "pixel-difference.png",
    )
    started = time.perf_counter()
    try:
        mod.main()
        replayed = json.loads(mod.MANIFEST.read_text(encoding="utf-8"))
    except Exception as exc:  # report the class only; messages can carry paths
        return case(
            "exp0010-registered-replay",
            "fail",
            expected,
            f"replay raised {type(exc).__name__}",
            1,
        )
    seconds = time.perf_counter() - started
    names = sorted(tracked["outputs"])
    same = [
        n
        for n in names
        if replayed.get("outputs", {}).get(n, {}).get("sha256")
        == tracked["outputs"][n]["sha256"]
    ]
    equal = replayed == tracked
    observed = f"{len(same)}/{len(names)} output hashes match; manifest {'identical' if equal else 'differs'}; {seconds:.1f} s"
    if len(same) < len(names):
        observed += "; differing: " + ",".join(sorted(set(names) - set(same)))
    return case(
        "exp0010-registered-replay",
        "pass" if equal and len(same) == 5 else "fail",
        expected,
        observed,
        len(names) + 1,
    )


def exp0010_cases(source_root: Path | None, scratch: Path, bases=None) -> list[dict]:
    bases = [
        Path(b) for b in (bases if bases is not None else [ROOT, source_root]) if b
    ]
    manifest_path = ROOT / MANIFEST_REL
    run = json.loads((ROOT / RUN / "run.json").read_text(encoding="utf-8"))
    recorded = next(
        a["sha256"]
        for a in run["output_assets"]
        if a["role"] == "registered-comparison-manifest"
    )
    before = text_sha256(manifest_path)
    tracked = json.loads(manifest_path.read_text(encoding="utf-8"))
    found = {}
    for key, rel in (("source", SOURCE_REL), ("variant", VARIANT_REL)):
        hit = next((b / rel for b in bases if (b / rel).is_file()), None)
        if hit:
            found[key] = hit
    matched = sum(sha256_file(p) == tracked[k]["sha256"] for k, p in found.items())
    verdict = (
        "fail"
        if matched < len(found)
        else ("pass" if len(found) == 2 else "incomplete")
    )
    cases = [
        case(
            "exp0010-input-hashes",
            verdict,
            "source and variant PNG sha256 equal the tracked manifest",
            f"{matched}/2 inputs matched; {2 - len(found)} not found in worktree or --source-root",
            len(found),
        )
    ]
    expected = (
        "5 derived image hashes and the full manifest reproduce RUN-0010-001 in scratch"
    )
    if verdict != "pass":
        cases.append(
            case(
                "exp0010-registered-replay",
                "incomplete",
                expected,
                "not run: verified inputs unavailable",
                0,
            )
        )
    elif shutil.which("magick") is None:
        cases.append(
            case(
                "exp0010-registered-replay",
                "incomplete",
                expected,
                "ImageMagick is unavailable",
                0,
            )
        )
    else:
        cases.append(_replay(found, tracked, scratch, expected))
    still = sum(sha256_file(p) == tracked[k]["sha256"] for k, p in found.items())
    ro = (
        "pass"
        if verdict == "pass" and still == 2
        else ("fail" if still < matched else "incomplete")
    )
    cases.append(
        case(
            "exp0010-originals-read-only",
            ro,
            "retained originals are byte-identical after the replay",
            f"{still}/{len(found)} located originals still match",
            len(found),
        )
    )
    after = text_sha256(manifest_path)
    ok = before == after == recorded
    cases.append(
        case(
            "exp0010-evidence-preserved",
            "pass" if ok else "fail",
            "tracked comparison manifest matches its run.json sha256 and stays untouched",
            f"tracked manifest sha256 {after[:12]} {'matches' if ok else 'differs from'} the run record",
            2,
        )
    )
    return cases


# --- Project-authored fit coupon -----------------------------------------------------------
def _cross(u, v):
    return (
        u[1] * v[2] - u[2] * v[1],
        u[2] * v[0] - u[0] * v[2],
        u[0] * v[1] - u[1] * v[0],
    )  # noqa: E704


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])  # noqa: E302,E704


def _quad(tris: list, a, b, c, d, normal) -> None:
    """Two triangles, wound so the face normal points along ``normal`` (outward)."""
    if sum(x * y for x, y in zip(_cross(_sub(b, a), _sub(c, a)), normal)) < 0:
        b, d = d, b
    tris += [(a, b, c), (a, c, d)]


def _square(x0: float, y0: float, w: float) -> list:
    return [(x0, y0), (x0 + w, y0), (x0 + w, y0 + w), (x0, y0 + w)]


def _prism(tris: list, outer: list, top: float, inner: list | None = None) -> None:
    """Closed square prism from z=0 to ``top``, optionally with a concentric square through-hole."""
    cx, cy = sum(p[0] for p in outer) / 4, sum(p[1] for p in outer) / 4
    for loop, sign in ((outer, 1), (inner, -1)) if inner else ((outer, 1),):
        for i in range(4):
            p, q = loop[i], loop[(i + 1) % 4]
            normal = (
                sign * ((p[0] + q[0]) / 2 - cx),
                sign * ((p[1] + q[1]) / 2 - cy),
                0.0,
            )
            _quad(tris, (*p, 0.0), (*q, 0.0), (*q, top), (*p, top), normal)
    for z, nz in ((0.0, -1.0), (top, 1.0)):
        if inner:
            for i in range(4):
                j = (i + 1) % 4
                _quad(
                    tris,
                    (*outer[i], z),
                    (*outer[j], z),
                    (*inner[j], z),
                    (*inner[i], z),
                    (0.0, 0.0, nz),
                )
        else:
            _quad(tris, *[(*p, z) for p in outer], (0.0, 0.0, nz))


def build_coupon(spec: dict, variant: str) -> list:
    """Socket plate with a square through-hole plus a separate square peg, laid out on z=0."""
    outer, nominal = spec["socket"]["outer_mm"], spec["peg"]["nominal_mm"]
    hole = nominal + 2 * spec["variants"][variant]["clearance_per_side_mm"]
    tris: list = []
    _prism(
        tris,
        _square(0.0, 0.0, outer),
        spec["socket"]["thickness_mm"],
        _square((outer - hole) / 2, (outer - hole) / 2, hole),
    )
    _prism(
        tris,
        _square(outer + spec["layout_gap_mm"], (outer - nominal) / 2, nominal),
        spec["peg"]["height_mm"],
    )
    return tris


def write_stl(tris: list, path: Path, label: str) -> None:
    """Deterministic binary STL: fixed header, no timestamps."""
    rows = []
    for a, b, c in tris:
        n = _cross(_sub(b, a), _sub(c, a))
        length = sum(x * x for x in n) ** 0.5 or 1.0
        rows.append(struct.pack("<12fH", *(x / length for x in n), *a, *b, *c, 0))
    Path(path).write_bytes(
        label.encode("ascii")[:80].ljust(80, b" ")
        + struct.pack("<I", len(rows))
        + b"".join(rows)
    )


def _label(spec: dict, variant: str) -> str:
    return f"{spec['id']} {variant} project-authored fit coupon"  # noqa: E704


def analyze_stl(path: Path) -> dict:
    """Independent check: re-read STL bytes and measure topology and bodies from positions only."""
    data = Path(path).read_bytes()
    count = struct.unpack_from("<I", data, 80)[0]
    if len(data) != 84 + 50 * count:
        raise ValueError("not a binary STL of the declared size")
    ids: dict = {}
    faces = []
    for i in range(count):
        f = struct.unpack_from("<12f", data, 84 + 50 * i)
        faces.append(
            tuple(ids.setdefault(f[3 + 3 * k : 6 + 3 * k], len(ids)) for k in range(3))
        )
    verts, seen, undirected = list(ids), {}, {}
    for e in (e for a, b, c in faces for e in ((a, b), (b, c), (c, a))):
        seen[e] = seen.get(e, 0) + 1
        undirected[frozenset(e)] = undirected.get(frozenset(e), 0) + 1
    watertight = all(n == 2 for n in undirected.values())
    area2 = lambda f: sum(
        x * x
        for x in _cross(_sub(verts[f[1]], verts[f[0]]), _sub(verts[f[2]], verts[f[0]]))
    )  # noqa: E731
    parent = list(range(len(verts)))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = x = parent[parent[x]]
        return x

    for f in faces:
        for v in f[1:]:
            parent[find(v)] = find(f[0])
    groups: dict = {}
    for f in faces:
        groups.setdefault(find(f[0]), []).append(f)
    bodies = []
    for group in groups.values():
        pts = [verts[v] for v in {v for f in group for v in f}]
        lo, hi = (
            [min(p[k] for p in pts) for k in range(3)],
            [max(p[k] for p in pts) for k in range(3)],
        )
        volume = (
            sum(
                sum(x * y for x, y in zip(verts[a], _cross(verts[b], verts[c])))
                for a, b, c in group
            )
            / 6
        )
        interior = [p for p in pts if lo[0] < p[0] < hi[0] and lo[1] < p[1] < hi[1]]
        bodies.append(
            {
                "min": lo,
                "max": hi,
                "volume": volume,
                "faces": len(group),
                "interior": interior,
            }
        )
    return {
        "faces": len(faces),
        "watertight": watertight,
        "bodies": bodies,
        "degenerate": sum(len(set(f)) < 3 or area2(f) < 1e-12 for f in faces),
        "winding": watertight
        and all(n == 1 and (e[1], e[0]) in seen for e, n in seen.items()),
    }


def measure_coupon(report: dict) -> dict | None:
    sockets = [b for b in report["bodies"] if b["interior"]]
    pegs = [b for b in report["bodies"] if not b["interior"]]
    if len(sockets) != 1 or len(pegs) != 1:
        return None
    s, p = sockets[0], pegs[0]
    hole = [
        max(q[k] for q in s["interior"]) - min(q[k] for q in s["interior"])
        for k in (0, 1)
    ]
    peg = [p["max"][k] - p["min"][k] for k in (0, 1)]
    outer = [s["max"][k] - s["min"][k] for k in (0, 1)]
    return {
        "hole": hole,
        "peg": peg,
        "outer": outer,
        "clearance": [(hole[k] - peg[k]) / 2 for k in (0, 1)],
        "wall": min((outer[k] - hole[k]) / 2 for k in (0, 1)),
        "socket_t": s["max"][2] - s["min"][2],
        "peg_h": p["max"][2] - p["min"][2],
        "socket_volume": s["volume"],
        "peg_volume": p["volume"],
        "z_min": min(s["min"][2], p["min"][2]),
        "extent": [
            max(s["max"][k], p["max"][k]) - min(s["min"][k], p["min"][k])
            for k in range(3)
        ],
    }


def expected_geometry(spec: dict, variant: str) -> dict:
    c, outer, t = (
        spec["variants"][variant]["clearance_per_side_mm"],
        spec["socket"]["outer_mm"],
        spec["socket"]["thickness_mm"],
    )
    nominal, h = spec["peg"]["nominal_mm"], spec["peg"]["height_mm"]
    hole = nominal + 2 * c
    return {
        "clearance": c,
        "hole": hole,
        "peg": nominal,
        "outer": outer,
        "socket_t": t,
        "peg_h": h,
        "socket_volume": (outer**2 - hole**2) * t,
        "peg_volume": nominal**2 * h,
    }


def geometry_case(spec: dict, variant: str, m: dict | None) -> dict:
    e, tol, cid = (
        expected_geometry(spec, variant),
        spec["tolerance_mm"],
        f"fit-{variant}-geometry",
    )
    expected = f"clearance {e['clearance']:.3f} mm/side, peg {e['peg']:.3f}, hole {e['hole']:.3f} mm (+/-{tol} mm)"
    if m is None:
        return case(
            cid,
            "fail",
            expected,
            "could not identify exactly one socket and one peg body",
            1,
        )
    checks = [
        abs(m[k][i] - e[k]) <= tol
        for k in ("clearance", "hole", "peg", "outer")
        for i in (0, 1)
    ]
    checks += [abs(m[k] - e[k]) <= tol for k in ("socket_t", "peg_h")]
    checks += [abs(m[k] - e[k]) <= 1e-4 * e[k] for k in ("socket_volume", "peg_volume")]
    observed = (
        f"clearance {m['clearance'][0]:.4f}/{m['clearance'][1]:.4f} mm, peg {m['peg'][0]:.4f}, "
        f"hole {m['hole'][0]:.4f} mm; {sum(checks)}/{len(checks)} checks"
    )
    return case(cid, "pass" if all(checks) else "fail", expected, observed, len(checks))


def printable_case(spec: dict, reports: dict, measures: dict) -> dict:
    checks = []
    for name, r in reports.items():
        m = measures[name]
        checks += [
            r["watertight"],
            r["winding"],
            r["degenerate"] == 0,
            len(r["bodies"]) == 2,
            all(b["volume"] > 0 for b in r["bodies"]),
            m is not None and abs(m["z_min"]) <= spec["tolerance_mm"],
            m is not None and m["wall"] >= spec["min_wall_mm"],
            m is not None
            and all(x <= lim for x, lim in zip(m["extent"], spec["build_volume_mm"])),
        ]
    wall = min((m["wall"] for m in measures.values() if m), default=0.0)
    return case(
        "fit-printable-mesh",
        "pass" if all(checks) else "fail",
        f"watertight, consistent winding, no degenerate faces, 2 bodies on z=0, wall >= {spec['min_wall_mm']} mm, fits build volume",
        f"{sum(map(bool, checks))}/{len(checks)} checks across {len(reports)} variants; min wall {wall:.2f} mm",
        len(checks),
    )


def mesh_qa_case(paths: dict, volumes: dict) -> dict:
    expected = "scripts/mesh_qa.py agrees: watertight, consistent winding, 2 components, volume within 0.1%"
    if importlib.util.find_spec("trimesh") is None:
        return case(
            "fit-mesh-qa-crosscheck",
            "incomplete",
            expected,
            "not run: trimesh not installed",
            0,
        )
    try:
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        from scripts.mesh_qa import analyze_mesh

        checks = []
        for name, path in paths.items():
            r = analyze_mesh(path)
            checks += [
                r["is_watertight"],
                r["is_winding_consistent"],
                r["connected_components"] == 2,
                r["volume"] is not None
                and abs(r["volume"] - volumes[name]) <= 1e-3 * volumes[name],
            ]
    except Exception as exc:
        return case(
            "fit-mesh-qa-crosscheck",
            "fail",
            expected,
            f"mesh_qa raised {type(exc).__name__}",
            1,
        )
    return case(
        "fit-mesh-qa-crosscheck",
        "pass" if all(checks) else "fail",
        expected,
        f"{sum(map(bool, checks))}/{len(checks)} mesh_qa checks agree",
        len(checks),
    )


def safe_export(src: Path, dest: Path) -> str:
    """Copy via a verified partial file and atomic replace, keeping one ``.prev`` backup."""
    dest = Path(dest).resolve()
    if not _outside_private_tree(dest):
        raise PermissionError(
            "export destination must be outside the lab checkout and MyDocs"
        )
    dest.parent.mkdir(parents=True, exist_ok=True)
    partial = dest.with_name(dest.name + ".partial")
    shutil.copyfile(src, partial)
    digest = sha256_file(partial)
    if digest != sha256_file(src):
        partial.unlink()
        raise OSError("export copy does not match its source")
    if dest.exists():
        os.replace(dest, dest.with_name(dest.name + ".prev"))
    os.replace(partial, dest)
    return digest


def rollback(dest: Path) -> str:
    prev = Path(dest).with_name(Path(dest).name + ".prev")
    if not prev.is_file():
        raise FileNotFoundError("no previous export to restore")
    os.replace(prev, dest)
    return sha256_file(dest)


def fit_cases(spec: dict, scratch: Path, rev: str) -> list[dict]:
    fit = scratch / "fit"
    (fit / "replay").mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    paths = {n: fit / f"{spec['id'].lower()}-{n}.stl" for n in VARIANTS}
    reports, measures = {}, {}
    for n in VARIANTS:
        write_stl(build_coupon(spec, n), paths[n], _label(spec, n))
        reports[n] = analyze_stl(paths[n])
        measures[n] = measure_coupon(reports[n])
    runtime_ms = (time.perf_counter() - started) * 1000
    hashes = {n: sha256_file(p) for n, p in paths.items()}
    volumes = {
        n: expected_geometry(spec, n)["socket_volume"]
        + expected_geometry(spec, n)["peg_volume"]
        for n in VARIANTS
    }
    cases = [geometry_case(spec, n, measures[n]) for n in VARIANTS]
    cases += [printable_case(spec, reports, measures), mesh_qa_case(paths, volumes)]
    record = fit / "provenance.json"
    record.write_text(
        json.dumps(
            {
                "record_type": "fit_specimen_provenance",
                "specimen_id": spec["id"],
                "spec_sha256": text_sha256(SPEC),
                "generator_sha256": text_sha256(Path(__file__)),
                "revision": rev,
                "runtime_ms": round(runtime_ms, 3),
                "variants": {
                    n: {
                        "sha256": hashes[n],
                        "byte_size": paths[n].stat().st_size,
                        "faces": reports[n]["faces"],
                    }
                    for n in VARIANTS
                },
                "cost": {
                    "amount": 0,
                    "currency": "USD",
                    "basis": "Local CPU only; no paid service; energy not metered.",
                },
                "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(
                    timespec="seconds"
                ),
                "human_verdict": None,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    reread = json.loads(record.read_text(encoding="utf-8"))
    prov = [
        reread["variants"][n]["sha256"] == sha256_file(paths[n]) for n in VARIANTS
    ] + [reread["spec_sha256"] == text_sha256(SPEC)]
    cases.append(
        case(
            "fit-runtime-cost-provenance",
            "pass" if all(prov) else "fail",
            "measured runtime, direct cost and a provenance record whose hashes match the outputs",
            f"generate+check {runtime_ms:.1f} ms local CPU; direct cost 0 USD; provenance {text_sha256(record)[:12]}",
            len(prov),
        )
    )
    same = 0
    for n in VARIANTS:
        write_stl(
            build_coupon(spec, n), fit / "replay" / paths[n].name, _label(spec, n)
        )
        same += sha256_file(fit / "replay" / paths[n].name) == hashes[n]
    cases.append(
        case(
            "fit-reproducibility",
            "pass" if same == len(VARIANTS) else "fail",
            "regenerating each variant is byte-identical",
            f"{same}/{len(VARIANTS)} regenerated coupons byte-identical",
            len(VARIANTS),
        )
    )
    target = fit / "export" / "fit-coupon.stl"
    try:
        first, second = (
            safe_export(paths["conventional"], target),
            safe_export(paths["candidate"], target),
        )
        restored = rollback(target)
        try:
            safe_export(paths["conventional"], ROOT / "fit-coupon.stl")
            refused = False
        except PermissionError:
            refused = True
        checks = [
            first == hashes["conventional"],
            second == hashes["candidate"],
            restored == first,
            refused,
        ]
        observed = f"{sum(checks)}/4: export, replace with backup, rollback restores conventional, in-repo export refused"
    except OSError as exc:
        checks, observed = [False], f"export rehearsal raised {type(exc).__name__}"
    cases.append(
        case(
            "fit-safe-export-rollback",
            "pass" if all(checks) else "fail",
            "atomic verified export, candidate replaces conventional, rollback restores it, unsafe target refused",
            observed,
            len(checks),
        )
    )
    return cases


def policy_cases(spec: dict) -> list[dict]:
    exp = json.loads((ROOT / EXP / "experiment.json").read_text(encoding="utf-8"))
    bm = json.loads((ROOT / BM0002).read_text(encoding="utf-8"))
    text = json.dumps(spec).lower()
    rights = [
        spec.get("origin") == "project-authored",
        spec.get("third_party_inputs") == [],
        bool(spec.get("license")),
    ]
    bm_checks = [
        bm.get("status") == "retired",
        not any(t in text for t in ("hero forge", "gryphon", "bm-0002", "exp-0017")),
    ]
    verdicts = [exp.get("human_verdict") is None, spec.get("human_verdict") is None]
    return [
        case(
            "fit-specimen-rights",
            "pass" if all(rights) else "fail",
            "project-authored specimen, licence recorded, no third-party inputs",
            f"{sum(rights)}/3 rights checks",
            len(rights),
        ),
        case(
            "bm0002-rights-restriction",
            "pass" if all(bm_checks) else "fail",
            "BM-0002 stays retired and its restricted inputs are unused",
            f"{sum(bm_checks)}/2 checks; status {bm.get('status')}",
            len(bm_checks),
        ),
        case(
            "lab-human-verdict-null",
            "pass" if all(verdicts) else "fail",
            "EXP-0010 and FIT-0001 human_verdict stay null",
            f"{sum(verdicts)}/2 verdicts null; pilot writes no verdict",
            len(verdicts),
        ),
    ]


def run_checks(source_root=None, scratch=None, bases=None) -> dict:
    source_root = Path(source_root) if source_root else default_source_root()
    scratch = guard_scratch(Path(scratch) if scratch else default_scratch())
    rev, spec, cases = revision(), json.loads(SPEC.read_text(encoding="utf-8")), []
    for group, step in (
        ("exp0010", lambda: exp0010_cases(source_root, scratch, bases)),
        ("policy", lambda: policy_cases(spec)),
        ("fit", lambda: fit_cases(spec, scratch, rev)),
    ):
        try:
            cases += step()
        except Exception as exc:  # keep the report whole and truthful
            cases.append(
                case(
                    f"{group}-error",
                    "fail",
                    "check group completes",
                    f"raised {type(exc).__name__}",
                    1,
                )
            )
    cases += [
        case(
            "fit-physical-fit",
            "human_required",
            "printed conventional and candidate coupons give the intended slip fit",
            "not printed or measured; human_verdict stays null",
            0,
        ),
        case(
            "fit-print-quality-and-taste",
            "human_required",
            "a human accepts print surface quality and visual taste",
            "no automated judgement made",
            0,
        ),
    ]
    return {"schema": SCHEMA, "project": PROJECT, "revision": rev, "cases": cases}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--source-root",
        help="Authoritative lab checkout holding the retained EXP-0010 PNGs (read-only).",
    )
    parser.add_argument(
        "--scratch",
        help="Private scratch directory outside the checkout and MyDocs (default: system temp).",
    )
    args = parser.parse_args(argv)
    try:
        doc = run_checks(args.source_root, args.scratch)
    except ValueError as exc:
        parser.error(str(exc))
    sys.stdout.write(json.dumps(doc, indent=2) + "\n")
    verdicts = {c["verdict"] for c in doc["cases"]}
    if "fail" in verdicts:
        return 1
    return 2 if "incomplete" in verdicts else 0


if __name__ == "__main__":
    raise SystemExit(main())
