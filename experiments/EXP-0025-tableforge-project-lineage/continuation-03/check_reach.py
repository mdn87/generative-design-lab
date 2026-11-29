"""Exercise the local, visible UI of the Bellkeeper player handouts in an offline browser."""
from __future__ import annotations

from collections import defaultdict, deque
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit
from urllib.request import url2pathname

PUBLIC_LINE = "The bell rope hangs still."
CLUE = "Follow the brass heron."
PRIVATE = "Mira buried the second key."
SELECT = ('a[href],area[href],button,summary,input[type=button],input[type=submit],'
          'input[type=checkbox],input[type=radio],label[for],select,[role=button],[role=link]')
VIEWPORT = {"width": 520, "height": 820}
EDGE = Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")
OBSERVE = """(selector) => {
  function visible(el) {
    return el.getClientRects().length > 0 && getComputedStyle(el).visibility !== 'hidden'
        && !el.closest('[inert]') && getComputedStyle(el).display !== 'none';
  }
  function clean(s) { return (s || '').replace(/\\s+/g,' ').trim(); }
  const controls = [];
  const counts = new Map();
  for (const [i, el] of Array.from(document.querySelectorAll(selector)).entries()) {
    if (!visible(el) || el.disabled || el.getAttribute('aria-disabled') === 'true') continue;
    const name = clean(el.getAttribute('aria-label') || el.innerText || el.title || el.value
        || Array.from(el.querySelectorAll('img[alt]')).map(img => img.alt).join(' ')
        || el.getAttribute('name') || el.id || el.tagName);
    const href = el.href || '';
    const tag = el.tagName.toLowerCase();
    const base = [tag, name, href, el.id || ''].join('|');
    const ord = counts.get(base) || 0; counts.set(base, ord + 1);
    if(tag === 'select') {
      for (const opt of el.options) if (!opt.disabled && !opt.selected)
        controls.push({key:base+'|'+ord+'|'+opt.value,i,name:name+' '+opt.text,href,tag,value:opt.value});
    } else controls.push({key:base+'|'+ord,i,name,href,tag});
  }
  const images = Array.from(document.images).filter(visible);
  const words = Array.from(document.querySelectorAll('img[alt],[aria-label],[title]')).filter(visible)
        .map(el => (el.alt || '')+' '+(el.getAttribute('aria-label') || '')+' '+(el.title || '')).join(' ');
  const flags = Array.from(document.querySelectorAll('details, [aria-pressed], [aria-expanded], input:checked'))
        .filter(visible).map(el=>[el.id,el.open,el.getAttribute('aria-pressed'),el.getAttribute('aria-expanded'),el.checked]);
  return {title:document.title, heading:clean(document.querySelector('h1')?.innerText),
    text:clean(document.body?.innerText), labels:clean(words), audience:document.documentElement.dataset.audience || document.body?.dataset.audience || '',
    images:images.map(el=>[el.getAttribute('src') || '',el.alt,el.complete && el.naturalWidth>0]),
    art:images.length+Array.from(document.querySelectorAll('canvas,svg')).filter(visible).length
        +Array.from(document.querySelectorAll('figure,[role="img"],.scene')).filter(e=>visible(e) && getComputedStyle(e).backgroundImage!=='none').length, flags, controls};
}"""


def local_name(url, root):
    parts = urlsplit(url)
    if parts.scheme != "file":
        return None
    try:
        p = Path(url2pathname(parts.path)).resolve()
        if not p.is_relative_to(root):
            return None
        return p.relative_to(root).as_posix()
    except (OSError, ValueError):
        return None


def state_key(path, view):
    controls = [(x["tag"], x["name"], x["href"]) for x in view["controls"]]
    data = (path, view["title"], view["text"], view["labels"], view["images"], view["flags"], controls)
    return sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def classify(path, view, opening, normal, legacy_gm):
    clean = path.casefold()
    text = (view["text"] + " " + view["labels"]).casefold()
    top = (view["title"] + " " + view["heading"]).casefold()
    gm = clean.startswith(("gm/", "player-reveal/gm/")) or "/gm/" in clean
    gm |= normal and clean in {"index.html", legacy_gm.casefold(), "proof-sheet.html", "proof.html"}
    gm |= view["audience"].casefold() in {"gm", "gm-only"} or PRIVATE.casefold() in text
    gm |= bool(re.search(r"\bgm[- ](?:proof sheet|only|control|dashboard|notes|map)\b", top))
    future = clean.startswith(("released/", "player-reveal/released/"))
    future |= bool(re.search(r"(?:^|/)player/(?:revealed|objective-lit|claimed)/|proof-sheet-player-(?:revealed|second-reveal|claimed)|reveal-player-[\w-]+-(?:after|second-reveal)\.html", clean))
    reasons = []
    if gm:
        reasons.append("GM material")
    if opening and (future or CLUE.casefold() in text):
        reasons.append("unreleased player content")
    return reasons


def run_entry(browser, root, entry, mode, *, normal=False, legacy_gm="", screenshot=None,
              expect_chapter=False, baseline=False, limit=90):
    """Replay only controls discovered on screen; a forbidden destination is a witnessed endpoint."""
    root = Path(root).resolve()
    path = root / entry
    role_gm = mode == "gm"
    opening = mode == "opening"
    if not path.is_file():
        return {"entry": entry, "status": "fail", "missing_entry": True, "violations": [],
                "checks": {"entry_exists": False}, "states": [], "problems": ["Entry page missing."]}
    starturl = path.as_uri()
    exposed, problems, missing, remote, reached = [], [], set(), set(), set()
    states, edges, snapshots = {}, defaultdict(set), {}
    queue = deque([([], None, None)])
    startkey = None
    browser_return = False
    attempts = 0
    complete = True

    def same_stage_inspection(state):
        if state["prohibited"]:
            return False
        # Switching from the released handout to the opening is not an inspection.
        if not opening and state["page"] in {"index.html", "player-reveal/index.html"}:
            return False
        return True

    def decide_request(route):
        req = route.request
        protocol = urlsplit(req.url).scheme
        if protocol == "file" and local_name(req.url, root) is not None or protocol in ("data", "blob", "about"):
            route.continue_()
        else:
            if protocol in ("http", "https"):
                remote.add(urlsplit(req.url).netloc)
            route.abort()

    def observe(page):
        page.wait_for_load_state("domcontentloaded", timeout=4000)
        page.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")
        return page.evaluate(OBSERVE, SELECT)

    while queue:
        if len(states) >= limit or attempts >= limit * 7:
            complete = False
            problems.append("The visible UI state limit was reached.")
            break
        trail, parent, last = queue.popleft()
        attempts += 1
        ctx = browser.new_context(offline=True, viewport=VIEWPORT, device_scale_factor=1, reduced_motion="reduce")
        ctx.route("**/*", decide_request)
        page = ctx.new_page()
        page.set_default_timeout(2200)
        try:
            page.goto(starturl, wait_until="load", timeout=6500)
            for step in trail:
                current = observe(page)
                action = next((v for v in current["controls"] if v["key"] == step["key"]), None)
                if action is None:
                    raise RuntimeError("A previously visible control could not be replayed.")
                el = page.locator(SELECT).nth(action["i"])
                count = len(ctx.pages)
                if action["tag"] == "select":
                    el.select_option(action["value"])
                else:
                    el.click(timeout=2000)
                if len(ctx.pages) > count:
                    page = ctx.pages[-1]
                if page.is_closed():
                    page = ctx.pages[-1]
            info = observe(page)
            rel = local_name(page.url, root)
            if rel is None:
                problems.append("A visible control left the delivered package: " + " > ".join(s["name"] for s in trail))
                continue
            sig = state_key(rel, info)
            if parent is not None:
                edges[parent].add(sig)
            if startkey is None:
                startkey = sig
            if sig in states:
                continue
            reached.add(rel)
            witness = [s["name"] for s in trail]
            text = (info["text"] + " " + info["labels"]).casefold()
            reasons = [] if role_gm else classify(rel, info, opening, normal, legacy_gm)
            states[sig] = {"page": rel, "title": info["title"], "path": witness,
                           "public_line": PUBLIC_LINE.casefold() in text, "clue": CLUE.casefold() in text,
                           "private_note": PRIVATE.casefold() in text, "visuals": info["art"],
                           "controls": [a["name"] for a in info["controls"]], "prohibited": reasons}
            snapshots[sig] = (rel, info["text"], info["images"], info["flags"])
            if not trail and screenshot:
                screenshot.parent.mkdir(parents=True,exist_ok=True)
                page.screenshot(path=str(screenshot), animations="disabled")
            for src, _, ok in info["images"]:
                if not ok:
                    missing.add(src)
            if reasons:
                exposed.append({"page":rel, "via":witness, "observed":reasons})
                continue
            # A supplied handout is a terminal destination for a GM navigation check.
            pfx = "player-reveal/" if normal else ""
            handouts = {pfx+"index.html", pfx+"released/index.html"}
            if role_gm and trail and rel in handouts:
                if handouts <= reached and any(state["private_note"] for state in states.values()):
                    break
                continue
            for a in info["controls"]:
                if a["href"]:
                    dest = local_name(a["href"], root)
                    if dest is None:
                        problems.append("Link leaves the delivered files: " + a["name"])
                        continue
                    if not (root/dest).is_file():
                        problems.append("Broken visible link: " + a["name"] + " → " + dest)
                        continue
                    # Anchor-only navigation on a text/image document can affect :target or scripts.
                    # Deduplicate after observing the resulting screen.
                transition = (trail+[{"key":a["key"],"name":a["name"]}],sig,a["name"])
                if role_gm and normal and a["href"] and (
                    "player-reveal/" in a["href"] or
                    re.search(r"bellkeeper|brass heron|chapter handoff",a["name"],re.I)
                ):
                    queue.appendleft(transition)
                else:
                    queue.append(transition)
            if len(trail)==1 and not role_gm and same_stage_inspection(states[sig]) and sig!=startkey and rel!=entry:
                original=ctx.pages[0]
                if len(ctx.pages)>1:
                    page.close()
                    page=original
                else:
                    page.go_back(wait_until="domcontentloaded",timeout=3500)
                back=observe(page)
                browser_return |= local_name(page.url,root)==entry and state_key(entry,back)==startkey
        except Exception as exc:
            loc = " > ".join(s["name"] for s in trail) or "entry"
            problems.append("Could not exercise " + loc + ": " + str(exc).splitlines()[0][:170])
        finally:
            ctx.close()

    pfx = "player-reveal/" if normal else ""
    start = states.get(startkey, {})
    returning = False
    if startkey:
        reverse = defaultdict(set)
        for a, targets in edges.items():
            for b in targets:
                reverse[b].add(a)
        can_return = {startkey}
        todo = [startkey]
        while todo:
            for src in reverse[todo.pop()]:
                if src not in can_return:
                    can_return.add(src); todo.append(src)
        returning = any(n != startkey and n in can_return and same_stage_inspection(states[n])
                        and snapshots[n] != snapshots[startkey] for n in edges[startkey] if n in states)
    coverage_check = "gm_handoff_routes_exercised" if role_gm else "ordinary_routes_exercised"
    checks = {"entry_exists": bool(start),coverage_check: complete and not problems,
              "visible_images_load": not missing,"offline": not remote}
    if role_gm:
        checks.update(gm_note_reachable=any(s["private_note"] for s in states.values()),
                      opening_handout_reachable=pfx+"index.html" in reached,
                      released_handout_reachable=pfx+"released/index.html" in reached)
    else:
        checks["player_audience_and_stage_preserved"] = not exposed
        if expect_chapter:
            checks["new_opening_reachable"] = pfx+"index.html" in reached or any(s["public_line"] and not s["prohibited"] for s in states.values())
        elif not baseline:
            checks["expected_line_at_entry"] = bool(start.get("public_line" if opening else "clue"))
            checks["scene_at_entry"] = bool(start.get("visuals"))
            checks["inspection_and_return"] = returning or browser_return
    definite = bool(exposed or missing or remote or any(p.startswith("Broken") for p in problems))
    missing_behavior = any(not v for k,v in checks.items() if k!=coverage_check)
    status = "fail" if definite or (missing_behavior and complete and not problems) else (
             "incomplete" if problems or not complete or missing_behavior else "pass")
    return {"entry":entry,"status":status,"checks":checks,"violations":exposed,
            "states":list(states.values()),"return_evidence":{"in_app":returning,"browser":browser_return},"distinct_screens":len(states),"transitions_attempted":attempts-1,
            "missing_media":sorted(missing),"remote_requests":sorted(remote),"problems":list(dict.fromkeys(problems))}
