"""Regression checks for the offline TableForge player-route observer."""

import importlib.util
from pathlib import Path
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
CHECKER = ROOT / "experiments/EXP-0025-tableforge-project-lineage/continuation-03/check_reach.py"
SPEC = importlib.util.spec_from_file_location("player_reveal_navigation", CHECKER)
navigation = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(navigation)


class PlayerRouteTests(unittest.TestCase):
    def test_future_stage_and_gm_material_are_reported_separately(self):
        view = {"text": "", "labels": "", "heading": "", "title": "", "audience": ""}
        cases = [
            ("player/pre-reveal/shrine.html", True, []),
            ("player/revealed/shrine.html", True, ["unreleased player content"]),
            ("player/revealed/shrine.html", False, []),
            ("gm/index.html", False, ["GM material"]),
        ]
        for path, opening, expected in cases:
            with self.subTest(path=path, opening=opening):
                self.assertEqual(navigation.classify(path, view, opening, True, "reveal.html"), expected)

    @unittest.skipUnless(navigation.EDGE.is_file() and importlib.util.find_spec("playwright"),
                         "This offline browser check needs Edge and Playwright.")
    def test_ordinary_click_paths_and_same_stage_returns(self):
        from playwright.sync_api import sync_playwright

        pages = {
            "index.html": "<h1>The bell rope hangs still.</h1><svg></svg>"
                          "<details><summary>Inspect the rope</summary>A frayed strand</details>",
            "released/index.html": "<h1>Follow the brass heron.</h1><svg></svg>"
                                   "<a href='detail.html'>Inspect rubbing</a>",
            "released/detail.html": "<p>A rubbing</p><a href='index.html'>Return to scene</a>",
            "released/no-inspection.html": "<h1>Follow the brass heron.</h1><svg></svg>"
                                           "<a href='../index.html'>Start over</a>",
            "gm/index.html": "<p>Mira buried the second key.</p>"
                             "<a href='../index.html'>Opening</a><a href='../released/index.html'>Released</a>",
            "unsafe.html": "<p>The bell rope hangs still.</p><a href='extra.html'>Inspect</a>",
            "extra.html": "<a href='gm/index.html'>Director sheet</a>"
                          "<a href='released/index.html'>Read ahead</a>",
            "hidden.html": "<details><summary>Rules</summary>Mira buried the second key.</details>",
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, html in pages.items():
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(html, encoding="utf-8")
            with sync_playwright() as pw:
                with pw.chromium.launch(executable_path=str(navigation.EDGE), headless=True) as browser:
                    def visit(path, role="opening"):
                        return navigation.run_entry(browser, root, path, role)

                    for path, role in [("index.html", "opening"), ("released/index.html", "released"),
                                       ("gm/index.html", "gm")]:
                        self.assertEqual(visit(path, role)["status"], "pass", path)
                    wrong_stage = visit("released/no-inspection.html", "released")
                    self.assertFalse(wrong_stage["checks"]["inspection_and_return"])
                    failures = visit("unsafe.html")["violations"]
                    self.assertEqual({tuple(row["via"]) for row in failures},
                                     {("Inspect", "Director sheet"), ("Inspect", "Read ahead")})
                    self.assertEqual(visit("hidden.html")["violations"][0]["via"], ["Rules"])
