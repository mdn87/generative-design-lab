"""Exercise the real offline page at narrow width, including the STL link and displayed PNGs."""

import base64
import re
from pathlib import Path
from urllib.parse import urlsplit, unquote_to_bytes
from urllib.request import url2pathname

from check_figure import ART, pixels, sha

DOM = """() => {
  const visible = e => !!(e && e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden' && e.checkVisibility({checkOpacity:true,checkVisibilityCSS:true}));
  return {text: document.body.innerText, viewport:innerWidth, scroll:document.documentElement.scrollWidth,
    images: [...document.querySelectorAll('img[data-view]')].map(e=>({view:e.dataset.view,url:e.currentSrc||e.src,
      displayed:visible(e),loaded:e.complete && e.naturalWidth>0, alt:e.alt})),
    links:[...document.querySelectorAll('a[href]')].filter(visible).map(a=>({url:a.href,text:(a.innerText+' '+(a.getAttribute('aria-label')||'')+' '+(a.download||'')).trim()}))};
}"""


def local_or_inline(page, url, root):
    parts = urlsplit(url)
    if parts.scheme == "file" and not parts.netloc:
        path = Path(url2pathname(parts.path)).resolve()
        if path.is_relative_to(root.resolve()) and path.is_file():
            return path.read_bytes()
    if parts.scheme == "data":
        header, _, encoded = url.partition(",")
        return (
            base64.b64decode(encoded)
            if ";base64" in header
            else unquote_to_bytes(encoded)
        )
    if parts.scheme == "blob":
        value = page.evaluate(
            """async url=>{const b=await (await fetch(url)).blob();return await new Promise(r=>{const f=new FileReader();f.onload=()=>r(f.result);f.readAsDataURL(b)})}""",
            url,
        )
        return local_or_inline(page, value, root)
    return None


def sheet(browser, folder, files, screenshot=None, width=390):
    index = folder / "index.html"
    if not index.is_file():
        return {"available": False}
    with browser.new_context(
        offline=True, viewport={"width": width, "height": 930}, reduced_motion="reduce"
    ) as ctx:
        page = ctx.new_page()
        errors = []
        offsite = []
        badfiles = []

        def route_request(route):
            url = route.request.url
            parts = urlsplit(url)
            if parts.scheme in ("http", "https", "ws", "wss"):
                offsite.append(parts.hostname or parts.scheme)
                route.abort()
                return
            if parts.scheme == "file":
                target = Path(url2pathname(parts.path)).resolve()
                if not target.is_relative_to(folder.resolve()) or not target.exists():
                    badfiles.append(target.name)
                    route.abort()
                    return
            route.continue_()

        page.route("**/*", route_request)
        page.on("pageerror", lambda e: errors.append(str(e)[:140]))
        page.goto(index.resolve().as_uri(), wait_until="load")
        page.evaluate(
            """() => Promise.all([...document.querySelectorAll('img[data-view]')].map(i=>{i.loading='eager';return i.decode().catch(()=>null)}))"""
        )
        page.evaluate("()=>document.fonts.ready")
        result = page.evaluate(DOM)
        text = re.sub(r"\s+", " ", result["text"]).strip()
        observed = {}
        for name in ART:
            entries = [i for i in result["images"] if i["view"] == name]
            same = False
            if len(entries) == 1 and entries[0]["loaded"] and entries[0]["displayed"]:
                raw = local_or_inline(page, entries[0]["url"], folder)
                same = bool(
                    raw
                    and pixels(raw)["pixel_sha256"]
                    == files["portraits"].get(name, {}).get("pixel_sha256")
                )
            observed[name] = {
                "visible": len(entries) == 1 and entries[0]["displayed"],
                "actual_export_pixels": same,
            }
        rev = str(files["expected"]["revision"])
        height = files["expected"]["height_mm"]
        rev_ok = bool(
            re.search(
                r"(?:\b(?:revision|rev(?:ision)?\.?|version|r|v)[\s#.:/·-]*0*"
                + re.escape(rev)
                + r"\b)",
                text,
                re.I,
            )
        )
        label_height = any(
            abs(float(s) - height) < 0.01
            for s in re.findall(
                r"(\d+(?:\.\d+)?)\s*(?:mm\b|millimet(?:re|er)s?\b)", text, re.I
            )
        )
        matched = False
        for link in result["links"]:
            if not re.search(
                "stl|download.*model|download.*miniature|model download",
                link["text"] + " " + urlsplit(link["url"]).path,
                re.I,
            ):
                continue
            content = local_or_inline(page, link["url"], folder)
            if content and sha(content) == files["mesh"].get("sha256"):
                matched = True
                break
        if screenshot:
            page.screenshot(path=str(screenshot), full_page=False)
        return {
            "available": True,
            "displayed": observed,
            "revision_visible": rev_ok,
            "height_visible": label_height,
            "mesh_link_matches": matched,
            "narrow_fits": result["scroll"] <= result["viewport"] + 1,
            "viewport_width": result["viewport"],
            "horizontal_content_width": result["scroll"],
            "visible_text": text[:2800],
            "script_errors": errors,
            "outside_resources": offsite,
            "bad_files": badfiles,
        }


def entry(browser, normal):
    source = normal / "miniature.html"
    target = normal / "figure-proof/index.html"
    if not source.is_file() or not target.is_file():
        return False
    with browser.new_context(offline=True) as ctx:
        p = ctx.new_page()
        p.goto(source.resolve().as_uri(), wait_until="load")
        links = p.locator("a[href]").all()
        for link in links:
            if not link.is_visible():
                continue
            href = link.evaluate("e=>e.href")
            parts = urlsplit(href)
            if (
                parts.scheme == "file"
                and Path(url2pathname(parts.path)).resolve() == target.resolve()
            ):
                return True
    return False
