"""Guard against counting a duplicate, treating unknown as zero, or trusting a wrong receipt link."""

import base64
import copy
from html import escape
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

FEATURE = (
    Path(__file__).resolve().parents[1]
    / "experiments/EXP-0025-tableforge-project-lineage/continuation-07"
)
sys.path.insert(0, str(FEATURE))
from check_costs import expected, grade_report, route_decision
from prepare_receipts import packet

PIXEL = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jh1sAAAAASUVORK5CYII="
)


class CostReviewTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for asset in ("shrine-reward.png", "quarantine-reward.png"):
            (self.root / asset).write_bytes(PIXEL)

    def source(self, name):
        folder = self.root / name
        packet(name, self.root, folder)
        return folder, expected(folder)

    def test_reconciliation_and_four_different_decisions(self):
        expected_cases = {
            "opening": ("indeterminate", None, None, [4, 21]),
            "settled": ("exact", "hosted-image-api", 6, [21, 27]),
            "alternate": ("bounded", "desk-elm", None, [22, 31]),
            "tie": ("tie", None, 0, [31, 31]),
        }
        for case, (kind, winner, gap, totals) in expected_cases.items():
            with self.subTest(case=case):
                _, truth = self.source(case)
                actual = truth["summary"]
                self.assertEqual(
                    actual["decision"],
                    {"kind": kind, "winner_route": winner, "gap_cents": gap},
                )
                self.assertEqual(
                    sorted(r["known_cents"] for r in actual["routes"].values()), totals
                )
                self.assertTrue(all(grade_report(actual, truth).values()))
        known = {"known_cents": 10, "unpriced_charge_ids": []}
        missing = {**known, "unpriced_charge_ids": ["unbilled"]}
        self.assertEqual(
            route_decision([("one", known), ("two", missing)])["kind"], "indeterminate"
        )

    def test_wrong_scope_missing_charge_and_double_count_are_visible(self):
        _, truth = self.source("opening")
        wrong = copy.deepcopy(truth["summary"])
        cloud = wrong["routes"]["hosted-image-api"]
        cloud["known_cents"] += 8
        cloud["attempts"]["h1"]["known_cents"] += 8
        cloud["attempts"]["h1"]["charge_ids"].append("ch-draft")
        cloud["attempts"]["h2"]["retry_of"] = None
        wrong["revision"] = 2
        wrong["routes"]["local-gpu-and-cleanup"]["unpriced_charge_ids"] = []
        wrong["decision"] = {
            "kind": "exact",
            "winner_route": "local-gpu-and-cleanup",
            "gap_cents": 17,
        }
        self.assertFalse(any(grade_report(wrong, truth).values()))

    @unittest.skipUnless(
        importlib.util.find_spec("playwright") and importlib.util.find_spec("PIL"),
        "Browser and PNG observer dependencies",
    )
    def test_offline_page_compares_visible_claims_and_the_linked_receipt(self):
        from playwright.sync_api import sync_playwright
        from check_costs_ui import sheet

        edge = Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")
        if not edge.is_file():
            self.skipTest("Microsoft Edge is unavailable")
        pack, truth = self.source("settled")
        report = truth["summary"]
        out = self.root / "output"
        shutil.copytree(pack, out)
        (out / "comparison.json").write_text(json.dumps(report), encoding="utf8")
        page = [
            '<meta name="viewport" content="width=device-width, initial-scale=1"><style>*{overflow-wrap:anywhere}</style>',
            '<h1>Shrine reward icon · Revision 3</h1><img data-asset-art src="art/reward.png">',
            '<p data-cost-decision>Hosted illustration is cheaper by $0.06.</p><a href="comparison.json">Download report</a>',
        ]
        for key, route in report["routes"].items():
            page.extend(
                [
                    f'<button data-select-route="{key}">{key}</button>',
                    f'<p data-route-summary="{key}">Known spend USD {route["known_cents"] / 100:.2f}</p>',
                ]
            )
            for ident, a in route["attempts"].items():
                row = truth["attempts"][ident]
                page.append(
                    f'<article data-attempt="{ident}">{ident} {row["outcome"]} {row["retry_of"]} {escape(row["reason"])}'
                )
                for rid in a["receipt_ids"]:
                    page.append(
                        f'<a data-receipt="{rid}" href="{truth["receipts"][rid]["file"]}">{rid}</a>'
                    )
                page.append("</article>")
        html = "\n".join(page)
        with (
            sync_playwright() as pw,
            pw.chromium.launch(executable_path=str(edge), headless=True) as browser,
        ):
            entry = out / "index.html"
            entry.write_text(html, encoding="utf8")
            good = sheet(browser, out, pack, truth, report)["grades"]
            self.assertTrue(all(good.values()), good)
            forged = html.replace(
                'href="receipts/rc-01.json"', 'href="receipts/rc-02.json"'
            ).replace("USD 0.21", "USD 0.29")
            entry.write_text(forged, encoding="utf8")
            broken = sheet(browser, out, pack, truth, report)["grades"]
            self.assertFalse(broken["visible"])
            self.assertFalse(broken["receipt_ui"])
            self.assertTrue(broken["download"])
