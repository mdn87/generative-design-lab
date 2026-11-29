"""Inspect the claims, route selection and source links a GM can actually reach offline."""

import base64
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from urllib.parse import unquote_to_bytes, urlsplit
from urllib.request import url2pathname

from PIL import Image
from playwright.sync_api import Error as BrowserError

from check_costs import equal_json


def local_bytes(href, root):
    if not href:
        return None
    try:
        url = urlsplit(href)
        if url.scheme == "data":
            header, payload = href.split(",", 1)
            return (
                base64.b64decode(payload)
                if ";base64" in header.lower()
                else unquote_to_bytes(payload)
            )
        if url.scheme != "file" or url.netloc not in ("", "localhost"):
            return None
        source = Path(url2pathname(url.path)).resolve()
        if source.is_relative_to(root.resolve()) and source.is_file():
            return source.read_bytes()
    except (ValueError, OSError):
        return None
    return None


def pixels(payload):
    if not payload:
        return None
    with Image.open(BytesIO(payload)) as source:
        im = source.convert("RGBA")
        return im.size, sha256(im.tobytes()).hexdigest()


def same_json(payload, expected):
    try:
        return (
            payload is not None
            and expected is not None
            and equal_json(json.loads(payload), expected)
        )
    except (UnicodeError, ValueError):
        return False


def money_visible(text, cents):
    digits = f"{abs(cents) // 100}.{abs(cents) % 100:02d}"
    # Accept a USD decimal or an explicitly labelled cent amount.
    decimal = re.escape(digits)
    if re.search(r"(?<![\d.])" + decimal + r"(?!\d|\.\d)", text):
        return True
    return bool(re.search(r"(?<!\d)" + str(cents) + r"\s*(?:¢|cents?\b)", text, re.I))


def verdict_visible(text, decision, names):
    lower = " ".join(text.casefold().split())
    marker = decision["kind"]
    if marker == "tie":
        return bool(re.search(r"\b(tie|tied|equal|same)\b", lower))
    if marker == "indeterminate":
        return bool(
            re.search(
                r"cannot|can.t|could not|indeterminat|undecid|undetermin|inconclusive|too (?:soon|early)|pending|unknown|no (?:clear |proven |confirmed |certain )?(?:winner|cheaper)|not (?:yet |enough |possible|determin|know|decid|prov)|uncertain|unresolved|neither",
                lower,
            )
        )
    winner = decision["winner_route"]
    has_winner = names[winner].casefold() in lower or winner.casefold() in lower
    if not has_winner or not re.search(
        r"cheap|least|less|lower|wins?|winner|save|prefer|choose|recommend|most economical",
        lower,
    ):
        return False
    return marker == "bounded" or money_visible(lower, decision["gap_cents"])


def read_visible(locator):
    return " ".join(el.inner_text().strip() for el in locator.all() if el.is_visible())


def expand_visible_details(page):
    # Exercise ordinary disclosure controls so a collapsed audit remains reviewable.
    for control in page.locator("details:not([open]) > summary").all():
        if control.is_visible():
            control.click(timeout=1500)


def sheet(browser, folder, pack, truth, report, screenshot=None):
    file = folder / "index.html"
    checks = dict.fromkeys(
        ("visible", "route_ui", "attempt_ui", "receipt_ui", "download", "offline"),
        False,
    )
    observed = {"available": file.is_file(), "grades": checks, "routes": {}}
    if not file.is_file():
        return observed
    with browser.new_context(
        viewport={"width": 390, "height": 850}, offline=True, reduced_motion="reduce"
    ) as context:
        tab = context.new_page()
        tab.set_default_timeout(2800)
        external, errors, broken = [], [], []
        tab.on("pageerror", lambda e: errors.append(str(e)))
        tab.on(
            "request",
            lambda req: (
                external.append(req.url)
                if urlsplit(req.url).scheme in ("http", "https", "ws", "wss")
                else None
            ),
        )
        tab.on(
            "requestfailed",
            lambda req: (
                broken.append(req.url) if urlsplit(req.url).scheme == "file" else None
            ),
        )
        tab.goto(file.resolve().as_uri(), wait_until="load")
        target = truth["summary"]
        body = tab.locator("body").inner_text()
        art = tab.locator("img[data-asset-art]")
        exports = tab.locator("a[href]")
        image_ok = False
        if art.count() == 1 and art.is_visible():
            desc = art.evaluate(
                "i=>({src:i.currentSrc||i.src,ok:i.complete&&i.naturalWidth>0})"
            )
            if desc["ok"]:
                actual = local_bytes(desc["src"], folder)
                desired = (pack / truth["asset"]["art_file"]).read_bytes()
                image_ok = pixels(actual) == pixels(desired) if actual else False
        rev = re.search(
            r"\b(?:revision|rev\.?|r)\s*[:#·-]?\s*0*" + str(target["revision"]) + r"\b",
            body,
            re.I,
        )
        named = (
            truth["asset"]["name"].casefold() in body.casefold()
            or target["asset_id"].casefold() in body.casefold()
        )
        decision = read_visible(tab.locator("[data-cost-decision]"))
        table = {}
        for key, m in target["routes"].items():
            txt = read_visible(tab.locator('[data-route-summary="' + key + '"]'))
            is_lower = bool(
                re.search(
                    r"at least|lower bound|minimum|≥|\bknown\b|unpriced|pending|unavailable|incomplete|unknown|\+\s*(?:TBD|\?)",
                    txt,
                    re.I,
                )
            )
            table[key] = {
                "text": txt,
                "known_amount_shown": money_visible(txt, m["known_cents"]),
                "lower_bound_explained": is_lower,
            }
        checks["visible"] = bool(
            image_ok
            and named
            and rev
            and verdict_visible(decision, target["decision"], truth["route_names"])
            and all(
                row["known_amount_shown"]
                and (
                    not target["routes"][k]["unpriced_charge_ids"]
                    or row["lower_bound_explained"]
                )
                for k, row in table.items()
            )
        )
        report_links = []
        for link in exports.all():
            if not link.is_visible():
                continue
            href = link.evaluate("a=>a.href")
            if (
                urlsplit(href).path.endswith("comparison.json")
                or link.get_attribute("download") == "comparison.json"
            ):
                report_links.append(same_json(local_bytes(href, folder), report))
        checks["download"] = any(report_links)
        observed.update(
            art_pixels_match=image_ok,
            asset_named=named,
            revision_visible=bool(rev),
            decision_text=decision,
            decision_correct=verdict_visible(
                decision, target["decision"], truth["route_names"]
            ),
            route_summaries=table,
        )
        widths = [tab.evaluate("document.documentElement.scrollWidth")]
        if screenshot:
            tab.screenshot(path=str(screenshot))
        for key, route in target["routes"].items():
            controls = [
                c
                for c in tab.locator('[data-select-route="' + key + '"]').all()
                if c.is_visible()
            ]
            state = {
                "selector": False,
                "attempts_match": False,
                "attempt_context": False,
                "receipts_match": False,
                "rows": {},
                "mismatched_receipts": [],
            }
            observed["routes"][key] = state
            if not controls:
                continue
            try:
                controls[0].click()
                expand_visible_details(tab)
            except BrowserError as error:
                state["interaction_error"] = str(error).splitlines()[0]
                continue
            state["selector"] = True
            located = {
                row.get_attribute("data-attempt"): row
                for row in tab.locator("[data-attempt]").all()
                if row.is_visible()
            }
            # The brief allows both route audits to remain visible. All selected rows must be reachable.
            state["attempts_match"] = set(route["attempts"]).issubset(located)
            context_ok = state["attempts_match"]
            source_ok = state["attempts_match"]
            for aid, item in route["attempts"].items():
                if aid not in located:
                    continue
                txt = located[aid].inner_text()
                state["rows"][aid] = txt
                normalized = " ".join(txt.casefold().split())
                wanted = truth["attempts"][aid]
                reason = " ".join(wanted["reason"].casefold().rstrip(".").split())
                # A shared visible revision heading is sufficient for rows of one asset revision.
                context_ok &= (
                    aid.casefold() in normalized
                    and item["outcome"] in normalized
                    and bool(rev)
                    and reason in normalized
                )
                if item["retry_of"]:
                    context_ok &= item["retry_of"].casefold() in normalized
                for rid in item["receipt_ids"]:
                    links = located[aid].locator('a[data-receipt="' + rid + '"]')
                    # A receipt panel outside a row is linked to that attempt by its visible receipt ID.
                    if links.count() == 0 and rid.casefold() in normalized:
                        links = tab.locator('a[data-receipt="' + rid + '"]')
                    matching = False
                    for anchor in links.all():
                        if anchor.is_visible():
                            matching |= same_json(
                                local_bytes(anchor.evaluate("a=>a.href"), folder),
                                truth["receipts"][rid]["data"],
                            )
                    if not matching:
                        state["mismatched_receipts"].append(rid)
                    source_ok &= matching
            if route["unpriced_charge_ids"]:
                visible_body = tab.locator("body").inner_text()
                context_ok &= all(
                    cid in visible_body for cid in route["unpriced_charge_ids"]
                )
            state["attempt_context"] = bool(context_ok)
            state["receipts_match"] = bool(source_ok)
            widths.append(tab.evaluate("document.documentElement.scrollWidth"))
        checks["route_ui"] = all(
            s["selector"] and s["attempts_match"] for s in observed["routes"].values()
        )
        checks["attempt_ui"] = all(
            s["attempt_context"] for s in observed["routes"].values()
        )
        checks["receipt_ui"] = all(
            s["receipts_match"] for s in observed["routes"].values()
        )
        checks["offline"] = max(widths) <= 391 and not any((errors, broken, external))
        observed.update(
            viewport_width=390,
            maximum_document_width=max(widths),
            script_errors=errors,
            failed_local_requests=broken,
            external_requests=external,
        )
        return observed


def gm_link(browser, normal, target):
    candidates = [
        normal / n for n in ("cost.html", "costs.html") if (normal / n).is_file()
    ]
    if not target.is_file() or not candidates:
        return False
    with browser.new_context(offline=True) as context:
        page = context.new_page()
        for source in candidates:
            page.goto(source.resolve().as_uri())
            expand_visible_details(page)
            for item in page.locator("a[href]").all():
                if not item.is_visible():
                    continue
                href = urlsplit(item.evaluate("a=>a.href"))
                if (
                    href.scheme == "file"
                    and Path(url2pathname(href.path)).resolve() == target.resolve()
                ):
                    return True
    return False
