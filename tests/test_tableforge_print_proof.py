"""Checks for the print proof observer, including a misleading preview with a correct report."""
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest

FEATURE = Path(__file__).resolve().parents[1] / "experiments/EXP-0025-tableforge-project-lineage/continuation-05"
HAS_PIL = importlib.util.find_spec("PIL") is not None
if HAS_PIL:
    from PIL import Image
    sys.path.insert(0, str(FEATURE))
    import check_proof as observer
    from prepare_deliveries import ITEMS, prepare


def make_packs(root):
    source = root / "assets"
    source.mkdir()
    for i, (_, _, size, name) in enumerate(ITEMS):
        Image.new("RGB",(size,size),(25+i*40,44,35)).save(source/name)
    prepare(source,root / "packs")
    return root / "packs"


@unittest.skipUnless(HAS_PIL, "The proof comparison requires Pillow.")
class PrintProofChecks(unittest.TestCase):
    def test_reencoded_and_substituted_art_and_unseen_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            packs = make_packs(Path(tmp))
            clean = observer.expected_rows(packs/"clean")
            incoming = observer.expected_rows(packs/"incoming")
            alternate = observer.expected_rows(packs/"alternate")
            self.assertEqual({r["status"] for r in clean.values()}, {"match"})
            self.assertEqual(incoming["shrine-icon"]["status"], "changed")
            self.assertEqual(incoming["quarantine-thumb"]["status"], "missing")
            self.assertEqual(incoming["shrine-thumb"]["status"], "match")
            self.assertNotEqual((packs/"incoming/approved/shrine-thumb.png").read_bytes(),
                                (packs/"incoming/received/shrine-thumb.png").read_bytes())
            self.assertTrue(set(clean).isdisjoint(alternate))
            self.assertEqual([v["status"] for v in alternate.values()], ["missing","changed","match","match"])

    @unittest.skipUnless(HAS_PIL and observer.EDGE.is_file() and importlib.util.find_spec("playwright"),
                         "The offline UI check requires Edge and Playwright.")
    def test_reads_the_pictures_on_the_page_and_exercises_the_filter(self):
        from playwright.sync_api import sync_playwright
        with tempfile.TemporaryDirectory() as tmp:
            pack = make_packs(Path(tmp))/"incoming"
            expected = observer.expected_rows(pack)
            source = json.loads((pack/"manifest.json").read_bytes())
            rows = []
            for item in source["assets"]:
                key=item["id"]
                status=expected[key]["status"]
                incoming=(f'<img data-side="received" src="{item["received"]}">' if status!="missing" else "Incoming file missing")
                rows.append(f'<section data-asset-id="{key}" data-status="{status}">{item["label"]} {item["size"]} {status} '
                            f'<img data-side="approved" src="{item["approved"]}">{incoming}</section>')
            buttons = """<button onclick="for(const r of document.querySelectorAll('section')) r.hidden=r.dataset.status==='match'">Issues only</button>
            <button onclick="for(const r of document.querySelectorAll('section')) r.hidden=false">Show all</button>"""
            html = buttons + "".join(rows)
            with sync_playwright() as engine, engine.chromium.launch(executable_path=str(observer.EDGE)) as browser:
                entry=pack/"index.html";entry.write_text(html, encoding="utf8")
                observed=observer.observed_sheet(browser,pack,expected)
                self.assertTrue(all(observer.grade_view(observed,expected).values()))
                # One extra display pixel already changes an inventory thumbnail's scale.
                small=next(row for row in observed["rows"] if row["id"]=="shrine-thumb")
                small["images"][0]["display"]=[33,33]
                self.assertFalse(observer.grade_view(observed,expected)["32"])
                # Keep the same IDs and status text while falsely displaying the reference for a changed file.
                entry.write_text(html.replace('src="received/shrine-icon.png"', 'src="approved/shrine-icon.png"')
                                  .replace("r.dataset.status==='match'","false"),encoding="utf8")
                observed=observer.observed_sheet(browser,pack,expected)
                scored=observer.grade_view(observed,expected)
                self.assertTrue(scored["labels"])
                self.assertFalse(scored["96"])
                self.assertFalse(scored["filter"])
                self.assertTrue(scored["32"])
