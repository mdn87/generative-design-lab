"""Build and inspect the two-state Tideglass Beacon Lantern in a fresh directory."""

from __future__ import annotations

import argparse
import asyncio
import base64
import hashlib
import json
import re
import shutil
import struct
from html.parser import HTMLParser
from pathlib import Path

from blender_job import (
    CONFIG,
    Job,
    blender_env,
    describe_error,
    digest,
    freeze_tools,
    load,
    save,
)
from blender_native import bind, call, client, launch
from PIL import Image

EXAMPLE = CONFIG.parent / "beacon-lantern"
STATES = ("lit", "dormant")
ANGLES = ("iso", "front", "right", "back")
INSPECTIONS = (
    ("handle", "Swing handle", 1144, "Polished brass edges"),
    ("lens", "Six closed lens faces", 56, "Tideglass lens"),
)
PACKET_CHECKS = {
    "original_geometry",
    "original_materials",
    "icons",
    "pid_bound_inspection",
    "offline_assets",
}
SCENE_FIELDS = (
    "accessors",
    "bufferViews",
    "buffers",
    "meshes",
    "nodes",
    "scene",
    "scenes",
)
# Exported by the original Blender 4.4.3 prototype. Geometry and material state are independent.
REFERENCE_GEOMETRY = "a83311ec31674f955632e54e1ac5a8f56662f685a578825792519559d45b36c1"
REFERENCE_SCENE = "8a167b41d2bb8e761e1d5aaaf80c58a7caa19812ea179449ceca44325d242a4e"
REFERENCE_MATERIALS = {
    "lit": "c9357a4971b1cac9e48eeda0c504e19aab0d79b0991223621035d3321a6f7cf2",
    "dormant": "9fc046ed5f2625ea8cbca92f7f6a15c0f002c58227546aa31f9107794275558c",
}
MEDIA = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".glb": "model/gltf-binary",
    ".blend": "application/octet-stream",
    ".py": "text/plain",
    ".json": "application/json",
}


def fingerprint(data):
    return hashlib.sha256(
        json.dumps(data, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def read_glb(path):
    raw = path.read_bytes()
    if len(raw) < 28:
        raise ValueError(f"Truncated GLB: {path}")
    magic, version, size, json_size, tag = struct.unpack_from("<4sIII4s", raw)
    end = 20 + json_size
    if (
        (magic, version, size, tag) != (b"glTF", 2, len(raw), b"JSON")
        or end + 8 > size
        or json_size % 4
    ):
        raise ValueError(f"Invalid GLB header: {path}")
    doc = json.loads(raw[20:end])
    binary_size, tag = struct.unpack_from("<I4s", raw, end)
    binary = raw[end + 8 :]
    if tag != b"BIN\0" or binary_size != len(binary) or binary_size % 4:
        raise ValueError(f"Invalid binary geometry chunk: {path}")
    buffers = doc["buffers"]
    if (
        len(buffers) != 1
        or "uri" in buffers[0]
        or not 0 <= binary_size - buffers[0]["byteLength"] <= 3
        or any("uri" in image for image in doc.get("images", []))
    ):
        raise ValueError(f"Expected a single self-contained GLB buffer: {path}")
    return doc, binary


def check_models(root):
    lit, lit_bin = read_glb(root / "lit.glb")
    dormant, dormant_bin = read_glb(root / "dormant.glb")
    geometry = hashlib.sha256(lit_bin).hexdigest()
    scene = {key: lit[key] for key in SCENE_FIELDS}
    if lit_bin != dormant_bin or any(
        dormant[key] != value for key, value in scene.items()
    ):
        raise ValueError("The two exports differ in geometry or node placement")
    if geometry != REFERENCE_GEOMETRY or fingerprint(scene) != REFERENCE_SCENE:
        raise ValueError(
            f"The exported geometry differs from the original Lantern: {geometry}, {fingerprint(scene)}"
        )
    changed = [
        a["name"]
        for a, b in zip(lit["materials"], dormant["materials"], strict=True)
        if a != b
    ]
    materials = {
        state: fingerprint(doc["materials"])
        for state, doc in zip(STATES, (lit, dormant))
    }
    if changed != ["Tideglass lens"] or materials != REFERENCE_MATERIALS:
        raise ValueError(
            "The lanterns must use the original six materials with only the lens changing"
        )
    primitives = [p for mesh in lit["meshes"] for p in mesh["primitives"]]
    counts = [lit["accessors"][p["indices"]]["count"] for p in primitives]
    if any(p.get("mode", 4) != 4 for p in primitives) or any(n % 3 for n in counts):
        raise ValueError("Expected indexed triangle primitives")
    names = [node["name"] for node in lit["nodes"]]
    triangles = sum(counts) // 3
    if len(names) != 80 or len(lit["meshes"]) != 80 or triangles != 11736:
        raise ValueError(
            "The lantern does not match the prototype object and triangle counts"
        )
    return names, {
        "mesh_objects": len(names),
        "triangles": triangles,
        "materials": len(lit["materials"]),
        "changed_materials": changed,
        "material_table_sha256": materials,
        "glb_mesh_tables_and_geometry_bytes_identical": True,
        "binary_payload_sha256": geometry,
        "scene_tables_sha256": fingerprint(scene),
        "glb_sha256": {s: digest(root / f"{s}.glb") for s in STATES},
    }


def framed_bounds(img):
    bounds = img.getchannel("A").point(lambda v: 255 if v >= 128 else 0).getbbox()
    if (
        not bounds
        or min(bounds[0], bounds[1], img.width - bounds[2], img.height - bounds[3]) < 1
    ):
        raise ValueError("The lantern silhouette is empty or clipped")
    return bounds


def icons(root, *, generate):
    result = {}
    for state in STATES:
        with Image.open(root / f"{state}.png") as source:
            if (
                source.format != "PNG"
                or source.mode != "RGBA"
                or source.size != (550, 550)
            ):
                raise ValueError(f"Unexpected render format: {state}")
            framed_bounds(source)
            result[state] = {}
            for size in (32, 96):
                path = root / f"{state}-{size}.png"
                resized = source.resize((size, size), Image.Resampling.LANCZOS)
                if generate:
                    resized.save(path)
                with Image.open(path) as icon:
                    if (
                        icon.format != "PNG"
                        or icon.size != (size, size)
                        or icon.mode != "RGBA"
                        or icon.tobytes() != resized.tobytes()
                    ):
                        raise ValueError(f"Invalid inventory icon: {path.name}")
                    result[state][str(size)] = {
                        "opaque_bounds": list(framed_bounds(icon)),
                        "sha256": digest(path),
                    }
    for size in (32, 96):
        if result["lit"][str(size)]["sha256"] == result["dormant"][str(size)]["sha256"]:
            raise ValueError(f"The two states are indistinguishable at {size} pixels")
    return result


def check_receipts(measured, image):
    for key, name, tris, material in INSPECTIONS:
        receipt = measured.get(key, "")
        if not (
            receipt.startswith(name + ":")
            and f"{tris} tris," in receipt
            and f"materials: {material}" in receipt
        ):
            raise ValueError(f"Unexpected native mesh inspection for {name}: {receipt}")
    if (
        "Orthographic views (iso, front, right, back) of 80 object(s)"
        not in measured.get("view_receipt", "")
    ):
        raise ValueError("The native view receipt is missing the four requested angles")
    with Image.open(image) as sheet:
        if sheet.format != "JPEG" or sheet.size != (812, 856):
            raise ValueError(
                "Expected the four-view contact sheet from the pinned bridge"
            )
        for dx in (0, 406):
            for dy in (0, 428):
                tile = sheet.crop((dx, dy, dx + 406, dy + 428)).convert("L")
                if sum(count > 0 for count in tile.histogram()) < 8:
                    raise ValueError("An inspection view is blank")


async def inspect(job, tools, names):
    model = job.root / "beacon-lantern.blend"
    before = digest(model)
    async with client(job, tools) as supervisor:
        pid = await launch(job, supervisor, model)
        try:
            async with client(job, tools, pid, readonly=True) as reader:
                await bind(job, reader, model)
                measured = {}
                for key, name, _, _ in INSPECTIONS:
                    measured[key] = await call(
                        job,
                        reader,
                        "mesh_get",
                        {"object": name, "include": [], "world": True},
                    )
                measured["view_receipt"] = await call(
                    job,
                    reader,
                    "look",
                    {
                        "view": "angles",
                        "targets": names,
                        "angles": list(ANGLES),
                        "size": 400,
                        "isolate": True,
                    },
                    job.root / "views",
                )
        finally:
            closure = await call(
                job, supervisor, "session", {"action": "close", "pid": pid}
            )
            if closure.strip() != f"Closed pid {pid}":
                raise RuntimeError(
                    "No shutdown receipt for the job-owned Blender process"
                )
    if before != digest(model):
        raise ValueError("The scene changed during read-only inspection")
    (image,) = (job.root / "views").iterdir()
    check_receipts(measured, image)
    return {
        **measured,
        "pid": pid,
        "readonly": True,
        "exec": "off",
        "source_sha256": before,
        "requested_angles": ANGLES,
        "image": image.relative_to(job.root).as_posix(),
        "image_sha256": digest(image),
        "scene_hash_unchanged": True,
        "session_closed": True,
    }


class Assets(HTMLParser):
    def __init__(self):
        super().__init__()
        self.embedded = {}

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        for key in ("src", "href"):
            if key not in values:
                continue
            name = values.get("data-asset") if tag == "img" else values.get("download")
            if not name or name in self.embedded:
                raise ValueError(f"Expected a unique local image or download on {tag}")
            header, sep, payload = values[key].partition(",")
            if not sep or header != f"data:{MEDIA[Path(name).suffix]};base64":
                raise ValueError(f"Expected an embedded asset: {name}")
            self.embedded[name] = hashlib.sha256(
                base64.b64decode(payload, validate=True)
            ).hexdigest()


def page_assets(root):
    paths = {
        name: root / name
        for name in ("author.py", "beacon-lantern.blend", "verification.json")
    }
    for state in STATES:
        for suffix in (".png", "-32.png", "-96.png", ".glb"):
            paths[state + suffix] = root / (state + suffix)
    paths["inspection.jpg"] = root / "views" / "1.jpg"
    return paths


def check_embedded(root, paths):
    page = root / "index.html"
    parsed = Assets()
    parsed.feed(page.read_text(encoding="utf-8"))
    parsed.close()
    expected = {name: digest(path) for name, path in paths.items()}
    if parsed.embedded != expected:
        raise ValueError("Page images and downloads must reproduce every original file")
    return {
        "html_sha256": digest(page),
        "all_assets_embedded": True,
        "embedded_sha256": expected,
    }


def make_page(root):
    paths = page_assets(root)

    def embed(match):
        name = match[1]
        return f"data:{MEDIA[Path(name).suffix]};base64," + base64.b64encode(
            paths[name].read_bytes()
        ).decode("ascii")

    page = root / "index.html"
    template = (EXAMPLE / "kit.html").read_text(encoding="utf-8")
    with page.open("x", encoding="utf-8", newline="\n") as f:
        f.write(re.sub(r"@@([\w.-]+)@@", embed, template))
    return check_embedded(root, paths)


def check_browser(root, channel):
    from playwright.sync_api import sync_playwright

    observed = []
    with sync_playwright() as runtime:
        browser = runtime.chromium.launch(
            channel=None if channel == "chromium" else channel
        )
        for width in (1060, 390):
            context = browser.new_context(
                offline=True, viewport={"width": width, "height": 994}
            )
            page = context.new_page()
            errors, external = [], []
            page.on("pageerror", lambda error, errors=errors: errors.append(str(error)))
            page.on(
                "request",
                lambda req, external=external: (
                    external.append(req.url)
                    if req.url.startswith(("http:", "https:", "ws:", "wss:"))
                    else None
                ),
            )
            page.goto((root / "index.html").as_uri())
            if width == 1060:
                page.screenshot(path=str(root / "preview.png"), full_page=True)
            page.locator("summary").click()
            sizes = page.locator("img").evaluate_all(
                "async imgs => Promise.all(imgs.map(async i => {await i.decode(); return [i.naturalWidth, i.naturalHeight]}))"
            )
            widths = page.evaluate(
                "[document.documentElement.scrollWidth, window.innerWidth]"
            )
            if (
                sorted(sizes)
                != sorted([[550, 550], [32, 32], [96, 96]] * 2 + [[812, 856]])
                or widths[0] > widths[1]
                or external
                or errors
            ):
                raise ValueError(
                    f"Offline browser check failed at {width}px: {sizes}, {widths}, {external}, {errors}"
                )
            observed.append(
                {
                    "viewport": width,
                    "images": len(sizes),
                    "external_requests": external,
                    "errors": errors,
                }
            )
            context.close()
        browser.close()
    return observed


def verify_packet(root, manifest):
    assets = manifest["artifacts"]
    paths = page_assets(root)
    required = {p.relative_to(root).as_posix() for p in paths.values()} | {
        "inspection.json",
        "page-check.json",
        "index.html",
        "freeze.json",
        "events.jsonl",
        "logs/author.log",
        "logs/bridge.log",
    }
    checks = manifest.get("checks", {})
    if not required.issubset(assets) or any(
        checks.get(k) is not True for k in PACKET_CHECKS
    ):
        raise ValueError("Incomplete Beacon Lantern packet")
    _, exports = check_models(root)
    evidence = load(root / "verification.json")
    if (
        any(evidence.get(k) != v for k, v in exports.items())
        or evidence.get("states") != list(STATES)
        or evidence.get("author_sha256") != assets["author.py"]
        or evidence.get("icons") != icons(root, generate=False)
    ):
        raise ValueError(
            "Beacon Lantern model or icon measurements disagree with the files"
        )
    measured = load(root / "inspection.json")
    pid = measured.get("pid")
    if (
        measured != evidence.get("inspection")
        or type(pid) is not int
        or pid <= 0
        or measured.get("readonly") is not True
        or measured.get("exec") != "off"
        or measured.get("scene_hash_unchanged") is not True
        or measured.get("session_closed") is not True
        or measured.get("source_sha256") != assets["beacon-lantern.blend"]
        or measured.get("image") != "views/1.jpg"
        or measured.get("image_sha256") != assets["views/1.jpg"]
        or measured.get("requested_angles") != list(ANGLES)
    ):
        raise ValueError(
            "Beacon Lantern inspection receipt does not match its scene and image"
        )
    with (root / "events.jsonl").open(encoding="utf-8") as f:
        replies = [
            event
            for line in f
            if (event := json.loads(line)).get("operation") == "native-response"
            and event.get("error") is False
        ]
    reads = [e.get("text") for e in replies if e.get("tool") == "mesh_get"]
    views = [e for e in replies if e.get("tool") == "look"]
    if (
        reads != [measured.get("handle"), measured.get("lens")]
        or len(views) != 1
        or views[0].get("text") != measured.get("view_receipt")
        or views[0].get("images")
        != [{"path": "views/1.jpg", "sha256": assets["views/1.jpg"]}]
        or not any(
            e.get("tool") == "session"
            and e.get("text", "").strip() == f"Closed pid {pid}"
            for e in replies
        )
    ):
        raise ValueError(
            "Missing named mesh, four-view or closure receipt from the native Blender session"
        )
    check_receipts(measured, root / "views/1.jpg")
    page = load(root / "page-check.json")
    if any(page.get(k) != v for k, v in check_embedded(root, paths).items()):
        raise ValueError("Beacon Lantern page does not match its embedded-asset record")
    if "offline_browser" in page:
        browsers = [
            {"viewport": w, "images": 7, "external_requests": [], "errors": []}
            for w in (1060, 390)
        ]
        if "preview.png" not in assets or page["offline_browser"] != browsers:
            raise ValueError("Incomplete Beacon Lantern browser check")


def build(args):
    job = Job(args.output, "tableforge-beacon-lantern", 600)
    try:
        _, tools = freeze_tools(args, job, need_bridge=True, need_orca=False)
        source = job.root / "author.py"
        shutil.copyfile(EXAMPLE / "author.py", source)
        job.run(
            "author",
            [
                tools["blender"],
                "-b",
                "--factory-startup",
                "--disable-autoexec",
                "-t",
                "4",
                "--python-exit-code",
                "3",
                "-P",
                source,
            ],
            blender_env(job),
        )
        names, exports = check_models(job.root)
        inventory_icons = icons(job.root, generate=True)
        inspected = asyncio.run(inspect(job, tools, names))
        save(job.root / "inspection.json", inspected)
        save(
            job.root / "verification.json",
            dict(
                author_sha256=digest(source),
                input_meshes=[],
                states=STATES,
                **exports,
                icons=inventory_icons,
                inspection=inspected,
                print_test=False,
                human_verdict=None,
            ),
        )
        proof = make_page(job.root)
        if args.browser_channel:
            proof["offline_browser"] = check_browser(job.root, args.browser_channel)
        save(job.root / "page-check.json", proof)
        job.record["checks"] = dict.fromkeys(sorted(PACKET_CHECKS), True)
    except Exception as exc:
        job.finish(describe_error(exc))
        raise
    job.finish()
    return job.root / "index.html"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "output", type=Path, help="Create the scene and kit in a new directory"
    )
    parser.add_argument("--config", type=Path, default=CONFIG)
    parser.add_argument("--blender")
    parser.add_argument("--bridge")
    parser.add_argument(
        "--browser-channel",
        choices=["chromium", "msedge", "chrome"],
        help="Also verify desktop/mobile layout in this installed browser",
    )
    args = parser.parse_args()
    try:
        print(build(args))
    except Exception as exc:  # noqa: BLE001 - subprocess and MCP failures share this CLI boundary.
        parser.exit(1, describe_error(exc) + "\n")


if __name__ == "__main__":
    main()
