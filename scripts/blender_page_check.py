"""Check the comparison views and slice plots in an offline Chromium browser."""
import base64
import hashlib
from pathlib import Path

from blender_job import ANGLES, digest, load


def check_page(directory, channel):
    from playwright.sync_api import sync_playwright
    directory = Path(directory).resolve(strict=True)
    page_file = directory/"index.html"
    record = load(directory/"comparison.json")
    if digest(page_file) != record["html"]["sha256"]:
        raise ValueError("HTML does not match the comparison receipt")
    media = {item["element_id"]:item for item in record["media"]}
    external = []
    checked = {}
    with sync_playwright() as runtime:
        browser = runtime.chromium.launch(channel=None if channel=="chromium" else channel)
        context = browser.new_context(offline=True, viewport={"width":1100,"height":820})
        page = context.new_page()
        page.on("request", lambda req: external.append(req.url) if req.url.startswith(("http:","https:","ws:","wss:")) else None)
        page.goto(page_file.as_uri())
        for view in ANGLES:
            page.locator(f'label[for="view-{view}"]').click()
            sizes = []
            for side in ("A","B"):
                element_id = f"img-{side}-{view}"
                element = page.locator("#"+element_id)
                entry = media[element_id]
                actual = element.evaluate("""async img => {await img.decode(); const r = img.getBoundingClientRect();
                                           return [img.naturalWidth, img.naturalHeight, r.width, r.height, img.src];}""")
                pixels = base64.b64decode(actual[4].split(",",1)[1],validate=True)
                if (actual[:2]!=[entry["width"],entry["height"]] or not element.is_visible()
                        or hashlib.sha256(pixels).hexdigest()!=entry["embedded_png_sha256"]):
                    raise ValueError(f"Rendered image failed verification: {element_id}")
                sizes.append(actual[2:4])
                checked[element_id]=actual[:2]
            if sizes[0]!=sizes[1]:
                raise ValueError(f"Unequal display size for {view}")
        for side in ("A","B"):
            element_id = "slice-"+side
            svg = page.locator("#"+element_id)
            paths = svg.locator("path").evaluate_all("nodes => nodes.map(node => node.getAttribute('d'))")
            count = sum(path.count("M") for path in paths)
            if not svg.is_visible() or not count or count!=media[element_id]["segments"]:
                raise ValueError(f"Missing slice segments in {element_id}")
            checked[element_id] = count
        browser.close()
    if external:
        raise ValueError("The comparison attempted external requests")
    return dict(html_sha256=digest(page_file), browser=channel, offline=True, external_requests=0, checked=checked)
