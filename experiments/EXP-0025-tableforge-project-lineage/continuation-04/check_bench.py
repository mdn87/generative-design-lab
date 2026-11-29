"""Read PNG exports and exercise a Bellkeeper reward bench through its offline UI."""
from __future__ import annotations

import base64
import hashlib
import io
import time
import re
from pathlib import Path
from urllib.parse import unquote_to_bytes, urlsplit
from urllib.request import url2pathname

from PIL import Image


ART = tuple(f"art/{name}-{size}.png" for name in ("seal", "lantern") for size in (32, 96))
NAMES = ("Heron Seal", "Beacon Lantern")
EDGE = Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")
ACTIONS = "a[href],area[href],button,summary,input[type=button],input[type=checkbox],label[for],[role=button],[role=link]"
SNAPSHOT = r"""selector => {
  const visible = e => Boolean(e.checkVisibility ? e.checkVisibility({checkVisibilityCSS:true,checkOpacity:true}) : e.getClientRects().length)
      && e.getBoundingClientRect().width > 0 && e.getBoundingClientRect().height > 0;
  const clean = t => (t || '').replace(/\s+/g,' ').trim();
  const label = e => clean(e.getAttribute('aria-label') ||
      (e.getAttribute('aria-labelledby') || '').split(/\s+/).map(s=>document.getElementById(s)?.textContent || '').join(' ').trim() ||
      e.innerText || e.title || e.value || Array.from(e.querySelectorAll('img[alt]')).map(i=>i.alt).join(' ') || e.id || e.tagName);
  const controls = Array.from(document.querySelectorAll(selector),(e,i)=>({i,label:label(e),tag:e.tagName.toLowerCase(),
      href:e.href || '',download:e.hasAttribute('download'),visible:visible(e) && !e.disabled && e.getAttribute('aria-disabled')!=='true'})).filter(x=>x.visible);
  const labels = Array.from(document.querySelectorAll('[alt],[aria-label],[aria-labelledby],[title]')).filter(visible)
      .map(e=>clean([e.getAttribute('alt'),e.title,e.getAttribute('aria-label'),
        (e.getAttribute('aria-labelledby')||'').split(/\s+/).map(id=>document.getElementById(id)?.textContent || '').join(' ')].join(' ')));
  const images=Array.from(document.images).filter(visible).map(e=>{
    const style=getComputedStyle(e), dim=(n,a,b,c,d)=>parseFloat(style[n])-(style.boxSizing==='border-box' ?
      [a,b,c,d].reduce((s,k)=>s+(parseFloat(style[k])||0),0) : 0);
    return {src:e.currentSrc || e.src,natural:[e.naturalWidth,e.naturalHeight],loaded:e.complete && e.naturalWidth>0,
      size:[dim('width','paddingLeft','paddingRight','borderLeftWidth','borderRightWidth'),
            dim('height','paddingTop','paddingBottom','borderTopWidth','borderBottomWidth')],alt:e.alt};
  });
  return {title:document.title,body:clean(document.body?.innerText),labels,controls,images,
      alternate_visuals:Array.from(document.querySelectorAll('canvas,svg,[role=img]')).filter(visible).length,
      viewport:innerWidth,page_width:document.documentElement.scrollWidth};
}"""


def digest(data):
    return hashlib.sha256(data).hexdigest()


def pixels(path):
    if not path.is_file():
        return {"exists": False}
    try:
        with Image.open(path) as image:
            fmt = image.format
            rgba = image.convert("RGBA")
        alpha = rgba.getchannel("A")
        return {"exists": True, "format": fmt, "size": list(rgba.size), "alpha_range": list(alpha.getextrema()),
                "pixel_sha256": digest(rgba.tobytes()), "rgba_shape_sha256": digest(alpha.tobytes()),
                "file_sha256": digest(path.read_bytes())}
    except (OSError, ValueError) as error:
        return {"exists": True, "error": str(error).splitlines()[0]}


def visible_change_count(path1, path2):
    """Count differences visible over either black or white, including differences in opacity."""
    with Image.open(path1) as image1, Image.open(path2) as image2:
        a, b = image1.convert("RGBA"), image2.convert("RGBA")
    if a.size != b.size:
        return None
    def significant(value):
        r, g, b, opacity = value
        return (r*opacity, g*opacity, b*opacity, opacity)
    left, right = a.load(), b.load()
    return sum(significant(left[x,y]) != significant(right[x,y]) for y in range(a.height) for x in range(a.width))


def file_target(url):
    parts = urlsplit(url)
    return Path(url2pathname(parts.path)).resolve() if parts.scheme=="file" else None


def named(snapshot):
    content = " ".join([snapshot["title"], snapshot["body"], *snapshot["labels"]])
    words = re.sub(r"[^\w]+", " ", content.casefold())
    return [name for name in NAMES if name.casefold() in words]


def inspect_bench(browser, directory, screenshot=None):
    directory = directory.resolve()
    entry = directory/"index.html"
    if not entry.is_file():
        return {"entry_exists": False}
    external, outside, errors, pictures, exposed = set(), set(), [], [], {}
    expected = {rel:pixels(directory/rel) for rel in ART}
    by_content = {r.get("pixel_sha256"):name for name,r in expected.items() if r.get("pixel_sha256")}
    recorded, witnesses, verified, click_errors = {}, {}, {}, {}
    large_icons = set()
    def identify(url):
        if url.startswith("data:image/"):
            if url not in recorded:
                header, _, raw = url.partition(",")
                try:
                    data = base64.b64decode(raw) if ";base64" in header else unquote_to_bytes(raw)
                    with Image.open(io.BytesIO(data)) as img:
                        recorded[url] = by_content.get(digest(img.convert("RGBA").tobytes()))
                except (OSError, ValueError):
                    recorded[url] = None
            return recorded[url]
        p = file_target(url)
        if not p or not p.is_file() or not p.is_relative_to(directory):
            return None
        rel = p.relative_to(directory).as_posix()
        if rel in ART:
            return rel if expected[rel].get("pixel_sha256") else None
        if p.suffix.lower() != ".png":
            return None
        if p not in recorded:
            recorded[p]=by_content.get(pixels(p).get("pixel_sha256"))
        return recorded[p]

    def requests(route):
        url = route.request.url
        scheme=urlsplit(url).scheme
        if scheme in ("http","https"):
            external.add(urlsplit(url).netloc);route.abort()
        elif scheme=="file" and not file_target(url).is_relative_to(directory):
            outside.add(file_target(url).name);route.abort()
        else:
            route.continue_()

    with browser.new_context(offline=True, viewport={"width":520,"height":820}, reduced_motion="reduce",
                             accept_downloads=True) as ctx:
        ctx.route("**/*", requests)
        tab=ctx.new_page()
        tab.set_default_timeout(2400)
        tab.on("pageerror",lambda e:errors.append(str(e).splitlines()[0][:150]))
        def snap():
            tab.wait_for_load_state("load",timeout=5000)
            tab.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")
            return tab.evaluate(SNAPSHOT,ACTIONS)
        def press(c):
            tab.locator(ACTIONS).nth(c["i"]).click()
        controls=[]
        def collect(view):
            for img in view["images"]:
                art=identify(img["src"])
                if art and img["loaded"] and art.endswith("-96.png"):
                    large_icons.add(art)
            for c in view["controls"]:
                art=identify(c["href"])
                if art:
                    exposed[art]=c["label"]
                    witnesses.setdefault(art,(list(controls),c["label"],c["href"]))
        def matching(view, pattern):
            return next((c for c in view["controls"] if re.search(pattern,c["label"],re.I)),None)
        tab.goto(entry.as_uri(),wait_until="load")
        first=snap(); collect(first)
        if screenshot:tab.screenshot(path=str(screenshot),animations="disabled")
        for img in first["images"]:
            pictures.append({"art":identify(img["src"]),"natural":img["natural"],"size":img["size"],"loaded":img["loaded"]})
        start_names=named(first)
        reveal=matching(first,r"\b(?:reveal|show|display|unmask|identify)\b.*\bnames?\b|\bnames?\b.*\b(?:reveal|show)\b")
        shown=None;hidden=None
        if reveal:
            press(reveal);controls.append(reveal["label"]);shown=snap();collect(shown)
            hide=matching(shown,r"\b(?:hide|conceal|mask|cover|blind|reset)\b") or matching(shown,re.escape(reveal["label"]))
            if hide:
                press(hide);controls.append(hide["label"]);hidden=snap();collect(hidden)
        # Look in additional visible disclosures and export panels, and exercise download buttons.
        if len(exposed)<len(ART):
            for _ in range(6):
                v=snap()
                action=next((c for c in v["controls"] if c["label"] not in controls and
                             (c["tag"]=="summary" or re.search(r"export|download|png|files",c["label"],re.I)) and not c["href"]),None)
                if not action:break
                downloads=[]
                def downloaded(d):downloads.append(d)
                tab.on("download",downloaded)
                try:
                    press(action);controls.append(action["label"]);collect(snap())
                    for d in downloads:
                        path=d.path();art=by_content.get(pixels(Path(path)).get("pixel_sha256")) if path else None
                        if art:
                            exposed[art]=verified[art]=action["label"]
                finally:tab.remove_listener("download",downloaded)
        # Reopen each observed link through its UI and verify the downloaded or displayed PNG.
        for art,(steps,label,href) in witnesses.items():
            probe=ctx.new_page()
            with_downloads=[]
            probe.on("download",lambda download:with_downloads.append(download))
            try:
                probe.goto(entry.as_uri(),wait_until="load")
                for step in steps:
                    actions=probe.evaluate(SNAPSHOT,ACTIONS)["controls"]
                    chosen=next(c for c in actions if c["label"]==step)
                    probe.locator(ACTIONS).nth(chosen["i"]).click()
                actions=probe.evaluate(SNAPSHOT,ACTIONS)["controls"]
                link=next(c for c in actions if c["label"]==label and c["href"]==href)
                old_pages=set(ctx.pages);before=probe.url
                probe.locator(ACTIONS).nth(link["i"]).click()
                deadline=time.monotonic()+1.2
                while time.monotonic()<deadline:
                    if with_downloads or any(pg.url!=before and identify(pg.url)==art for pg in [probe,*[v for v in ctx.pages if v not in old_pages]]):
                        break
                    probe.wait_for_timeout(50)
                if any(identify(pg.url)==art for pg in [probe,*[v for v in ctx.pages if v not in old_pages]]):
                    verified[art]=label
                for download in with_downloads:
                    path=download.path()
                    if path and pixels(Path(path)).get("pixel_sha256")==expected[art].get("pixel_sha256"):
                        verified[art]=label
                if art not in verified:click_errors[art]="The control did not open or download the observed PNG."
                for extra in [v for v in ctx.pages if v not in old_pages]:extra.close()
            except Exception as error:
                click_errors[art]=str(error).splitlines()[0][:150] or type(error).__name__
            finally:
                probe.close()
        thumbs = {p["art"] for p in pictures if p["loaded"] and all(abs(x-32)<1 for x in p["size"])}
        return {"entry_exists":True, "initial_names":start_names,"revealed_names":named(shown) if shown else None,
                "hidden_again_names":named(hidden) if hidden else None, "controls_exercised":controls,
                "initial_images":pictures,"thumbnails_at_actual_size":sorted(x for x in thumbs if x),
                "large_icons_shown":sorted(large_icons),
                "visible_export_controls":dict(sorted(verified.items())),"export_click_problems":click_errors,"all_images_load":all(p["loaded"] for p in pictures),
                "alternate_visuals":first["alternate_visuals"],"narrow_width_fits":first["page_width"]<=first["viewport"]+1,
                "external":sorted(external),"outside_package":sorted(outside),"script_errors":errors}


def existing_link(browser, root, start, target):
    """Follow the visible link on the pre-existing GM page, including links inside a disclosure."""
    entry=(root/start).resolve();requested=(root/target).resolve()
    if not entry.is_file():return {"entry_exists":False,"reached":False}
    with browser.new_context(offline=True,viewport={"width":520,"height":820},reduced_motion="reduce") as ctx:
        tab=ctx.new_page();tab.set_default_timeout(2200);tab.goto(entry.as_uri(),wait_until="load")
        opened=set()
        for _ in range(12):
            view=tab.evaluate(SNAPSHOT,ACTIONS)
            link=next((c for c in view["controls"] if c["href"] and file_target(c["href"])==requested),None)
            if link:
                tab.locator(ACTIONS).nth(link["i"]).click()
                reached=any(file_target(page.url)==requested and page.locator("body").inner_text().strip() for page in ctx.pages)
                return {"entry_exists":True,"reached":bool(reached) and requested.is_file(),"link_label":link["label"]}
            disclosure=next((c for c in view["controls"] if c["tag"]=="summary" and c["label"] not in opened),None)
            if not disclosure:break
            opened.add(disclosure["label"]);tab.locator(ACTIONS).nth(disclosure["i"]).click()
        return {"entry_exists":True,"reached":False}
