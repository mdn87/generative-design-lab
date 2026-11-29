"""Observe the rendered print proof, its real PNGs and both keyboard filters offline."""
from __future__ import annotations

import base64
import hashlib
import io
import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote_to_bytes, urlsplit

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "continuation-04"))
from check_bench import ACTIONS, EDGE, SNAPSHOT, existing_link, file_target, pixels


ROWS = r"""() => {
  const visible = el => {
    const css=getComputedStyle(el), r=el.getBoundingClientRect();
    return (!el.checkVisibility || el.checkVisibility({checkVisibilityCSS:true,checkOpacity:true})) &&
      css.display!=='none' && css.visibility!=='hidden' && r.width>0 && r.height>0;
  };
  const contentSize=(im,dim,edges)=>{
    const s=getComputedStyle(im);
    return parseFloat(s[dim])-(s.boxSizing==='border-box' ? edges.reduce((n,k)=>n+(parseFloat(s[k])||0),0):0);
  };
  const cells=[...document.querySelectorAll('[data-asset-id]')].filter(visible).map(el=>({
    id:el.getAttribute('data-asset-id'), text:el.innerText.replace(/\s+/g,' ').trim(),
    images:[...el.querySelectorAll('img')].filter(visible).map(im=>({
      side:im.getAttribute('data-side'), url:im.currentSrc||im.src,
      ok:im.complete&&im.naturalWidth>0, natural:[im.naturalWidth,im.naturalHeight],
      size:[contentSize(im,'width',['paddingLeft','paddingRight','borderLeftWidth','borderRightWidth']),
            contentSize(im,'height',['paddingTop','paddingBottom','borderTopWidth','borderBottomWidth'])]
    }))
  }));
  return {rows:cells, text:document.body.innerText.replace(/\s+/g,' ').trim(),
          page_width:document.documentElement.scrollWidth,viewport:innerWidth};
}"""

STATUS_WORDS = {
    "match": r"\b(match(?:es|ed)?|identical|unchanged|same pixels|pixel[- ]equal|no change)\b",
    "changed": r"\b(changed|different|mismatch(?:ed)?|substitut(?:ed|ion)|differs|replaced)\b",
    "missing": r"\b(missing|absent|not (?:supplied|received|delivered|provided|found)|no (?:file|image) received)\b",
}


def rgba(raw):
    with Image.open(io.BytesIO(raw)) as im:
        return {"size": list(im.size), "sha256": hashlib.sha256(im.convert("RGBA").tobytes()).hexdigest()}


def expected_rows(pack):
    pack = Path(pack)
    catalog = json.loads((pack / "manifest.json").read_bytes())
    rows = {}
    for item in catalog["assets"]:
        key = item["id"]
        if key in rows:
            raise ValueError(f"Duplicate asset {key}")
        approved = rgba((pack / item["approved"]).read_bytes())
        file = pack / item["received"]
        received = rgba(file.read_bytes()) if file.is_file() else None
        status = "missing" if received is None else "match" if received == approved else "changed"
        rows[key] = {"label": item["label"], "size": item["size"], "approved": approved, "received": received, "status": status}
    return rows


def read_report(path):
    if not path.is_file():
        return {"available": False, "statuses": {}, "duplicates": []}
    try:
        data = json.loads(path.read_bytes())
        statuses, duplicates = {}, []
        for row in data["assets"]:
            key, value = row["id"], row["status"]
            if key in statuses:
                duplicates.append(key)
            statuses[key] = value
        return {"available": True, "statuses": statuses, "duplicates": duplicates}
    except (OSError, TypeError, KeyError, ValueError) as exc:
        return {"available": True, "statuses": {}, "duplicates": [], "error": type(exc).__name__}


def image_pixels(url, root):
    if url.startswith("data:image/"):
        header, _, body = url.partition(",")
        data = base64.b64decode(body) if ";base64" in header else unquote_to_bytes(body)
    else:
        path = file_target(url)
        if not path or not path.is_relative_to(root) or not path.is_file():
            return None
        data = path.read_bytes()
    return rgba(data)


def activate_filter(page, label):
    name = re.compile(r"^\s*"+re.escape(label)+r"(?:\s|$|[(:])", re.I)
    for role in ("button", "radio", "checkbox", "tab", "link", "switch"):
        for control in page.get_by_role(role, name=name).all():
            if control.is_visible() and control.is_enabled():
                if not control.evaluate("e=>e.tabIndex>=0 || !!e.closest('[role=radiogroup],[role=tablist]')"):
                    continue
                control.focus()
                control.press("Space" if role in ("radio", "checkbox", "switch") else "Enter")
                return True
    for select in page.locator("select").all():
        if not select.is_visible() or not select.is_enabled():
            continue
        labels = [s.strip() for s in select.locator("option").all_text_contents()]
        target = next((s for s in labels if name.search(s)), None)
        if target:
            select.focus()
            select.press("Home")
            for _ in range(labels.index(target)):
                select.press("ArrowDown")
            select.press("Enter")
            return True
    return False


def observed_sheet(browser, directory, expected, screenshot=None, width=430):
    root = Path(directory).resolve()
    entry = root / "index.html"
    if not entry.is_file():
        return {"available": False}
    external, outside, errors = set(), set(), []
    with browser.new_context(offline=True, viewport={"width":width, "height":870}, reduced_motion="reduce") as ctx:
        def route_request(route):
            url = route.request.url
            scheme = urlsplit(url).scheme
            if scheme in ("http", "https"):
                external.add(urlsplit(url).netloc)
                route.abort()
            elif scheme == "file" and not file_target(url).is_relative_to(root):
                outside.add(file_target(url).name)
                route.abort()
            else:
                route.continue_()
        ctx.route("**/*", route_request)
        page = ctx.new_page()
        page.set_default_timeout(3200)
        page.on("pageerror", lambda e:errors.append(str(e).splitlines()[0][:160]))
        page.goto(entry.as_uri(), wait_until="load")

        def snapshot():
            page.evaluate("() => new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)))")
            return page.evaluate(ROWS)

        # Exercise the normal scrolling path before grading images marked for lazy loading.
        for row in page.locator("[data-asset-id]").all():
            if row.is_visible():
                row.scroll_into_view_if_needed()
                row.evaluate("""el=>Promise.all([...el.querySelectorAll('img')].map(im=>
                    Promise.race([im.decode().catch(()=>{}),new Promise(done=>setTimeout(done,1200))])))""")
        page.evaluate("()=>scrollTo(0,0)")
        original = snapshot()
        if screenshot:
            page.screenshot(path=str(screenshot), animations="disabled")
        rows = []
        for cell in original["rows"]:
            key = cell["id"]
            rec = {"id":key, "label":False, "size_label":False, "status_label":False, "images":[], "placeholder":False}
            rows.append(rec)
            if key not in expected:
                continue
            ref = expected[key]
            words = " ".join(cell["text"].casefold().split())
            rec["label"] = ref["label"].casefold() in words
            rec["size_label"] = bool(re.search(r"\b"+str(ref["size"])+r"\b", words))
            rec["status_label"] = bool(re.search(STATUS_WORDS[ref["status"]],words))
            rec["placeholder"] = ref["status"] == "missing" and bool(re.search(STATUS_WORDS["missing"],words))
            for index,im in enumerate(cell["images"]):
                source = im["url"]
                try:
                    actual = image_pixels(source,root)
                    if actual is None and source.startswith("blob:") and im["ok"]:
                        # Blob URLs are valid as long as the actual decoded object is local.
                        encoded = page.evaluate("""async url=>{const data=await (await fetch(url)).blob();
                          return await new Promise(done=>{const r=new FileReader();r.onload=()=>done(r.result);r.readAsDataURL(data)})}""",source)
                        actual = image_pixels(encoded,root)
                except (OSError,ValueError):
                    actual = None
                rec["images"].append({"side":im["side"],"loaded":im["ok"],"natural":im["natural"],"display":im["size"],"pixels":actual})
        issues_control = activate_filter(page,"Issues only")
        filtered = snapshot()
        all_control = activate_filter(page,"Show all")
        restored = snapshot()
        return {"available":True,"rows":rows,"initial_ids":[r["id"] for r in original["rows"]],
                "filtered_ids":[r["id"] for r in filtered["rows"]],"restored_ids":[r["id"] for r in restored["rows"]],
                "keyboard_issues":issues_control,"keyboard_all":all_control,
                "empty_message":bool(re.search(r"\b(no\b.{0,45}\b(?:issues?|discrepancies|problems|exceptions|changes)|(?:0|zero)\s+(?:open\s+)?(?:issues?|exceptions|problems)|all\b.{0,40}\b(?:match(?:es|ed)?|clear|approved))\b",filtered["text"],re.I)),
                "narrow_fits":all(s["page_width"]<=s["viewport"]+1 for s in (original,filtered,restored)),
                "external":sorted(external),"outside_files":sorted(outside),"script_errors":errors}


def grade_view(view, expected):
    if not view.get("available"):
        return {}
    ids = set(expected)
    def same(values,want):
        return len(values)==len(want) and set(values)==want
    complete = same(view["initial_ids"],ids)
    outcomes={"labels":complete and all(r["label"] and r["size_label"] and r["status_label"] for r in view["rows"])}
    for size in (32,96):
        passed=complete
        for row in view["rows"]:
            ref=expected.get(row["id"])
            if ref is None or ref["size"]!=size:
                continue
            for side in ("approved","received"):
                samples=[x for x in row["images"] if x["side"]==side]
                if ref[side] is None:
                    passed &= not samples
                    continue
                passed &= (len(samples)==1 and samples[0]["loaded"] and samples[0]["pixels"]==ref[side]
                           and all(v is not None and abs(v-size)<0.5 for v in samples[0]["display"]))
        outcomes[str(size)]=bool(passed)
    absent={k for k,v in expected.items() if v["status"]=="missing"}
    outcomes["missing"]=complete and all(r["placeholder"] and not any(x["side"]=="received" or not x["loaded"] for x in r["images"])
                                        for r in view["rows"] if r["id"] in absent)
    issues={k for k,v in expected.items() if v["status"]!="match"}
    outcomes["filter"]=(view["keyboard_issues"] and view["keyboard_all"] and same(view["filtered_ids"],issues)
                        and same(view["restored_ids"],ids) and (bool(issues) or view["empty_message"]))
    outcomes["offline"]=view["narrow_fits"] and not (view["external"] or view["outside_files"] or view["script_errors"])
    return outcomes
