"""Capture visible accepted and rejected spend at phone width for a separate receipt review."""

from pathlib import Path


def observe_breakdown(browser, folder, routes, screenshot_dir):
    page_file = Path(folder) / "index.html"
    if not page_file.is_file():
        return {"available": False}
    from check_costs_ui import expand_visible_details, read_visible

    output = {"available": True, "routes": {}}
    screenshot_dir.mkdir(parents=True, exist_ok=True)
    with browser.new_context(
        viewport={"width": 390, "height": 850}, offline=True
    ) as context:
        page = context.new_page()
        page.goto(page_file.resolve().as_uri())
        for route in routes:
            selectors = [
                el
                for el in page.locator(f'[data-select-route="{route}"]').all()
                if el.is_visible()
            ]
            if selectors:
                selectors[0].click()
            expand_visible_details(page)
            text = page.locator("body").inner_text()
            summary = read_visible(page.locator(f'[data-route-summary="{route}"]'))
            rows = page.locator("tr, dl, li, [data-route-summary]").evaluate_all(
                """nodes => nodes.filter(n => n.getBoundingClientRect().width && n.getBoundingClientRect().height)
                   .map(n => n.innerText.trim()).filter(t => /accept|reject/i.test(t) && /[.¢$]/.test(t) && t.length < 950)"""
            )
            output["routes"][route] = {
                "route_selected": bool(selectors),
                "summary_text": summary,
                "visible_outcome_rows": list(dict.fromkeys(rows)),
                "visible_body": text,
            }
            page.screenshot(path=str(screenshot_dir / (route + ".png")), full_page=True)
    return output
