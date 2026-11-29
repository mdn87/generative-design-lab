"""Regression controls for TableForge's PNG and offline reward-bench observations."""

import importlib.util
from pathlib import Path
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
HAS_PILLOW = importlib.util.find_spec("PIL") is not None
if HAS_PILLOW:
    from PIL import Image
    path = ROOT / "experiments/EXP-0025-tableforge-project-lineage/continuation-04/check_bench.py"
    spec = importlib.util.spec_from_file_location("reward_bench_observer", path)
    bench = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bench)


@unittest.skipUnless(HAS_PILLOW, "Pixel comparison requires Pillow.")
class RewardBenchChecks(unittest.TestCase):
    def test_only_visible_edits_count_toward_the_revision(self):
        with tempfile.TemporaryDirectory() as tmp:
            old, new = Path(tmp)/"old.png", Path(tmp)/"new.png"
            im = Image.new("RGBA",(32,32),(0,0,0,0)); im.save(old)
            im.putpixel((1,1),(220,160,80,0)); im.save(new)
            self.assertEqual(bench.visible_change_count(old,new),0)
            self.assertNotEqual(bench.pixels(old)["pixel_sha256"],bench.pixels(new)["pixel_sha256"])
            im.putpixel((1,1),(220,160,80,255)); im.save(new)
            self.assertEqual(bench.visible_change_count(old,new),1)

    @unittest.skipUnless(HAS_PILLOW and bench.EDGE.is_file() and importlib.util.find_spec("playwright"),
                         "The offline UI control requires Edge and Playwright.")
    def test_names_and_working_exports_are_observed_in_the_browser(self):
        from playwright.sync_api import sync_playwright
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/"art").mkdir()
            links=[]
            for i, rel in enumerate(bench.ART):
                size=int(rel.split("-")[-1][:-4])
                image=Image.new("RGBA",(size,size),(0,0,0,0))
                image.putpixel((2,2),(80+i,100,120,255));image.save(root/rel)
                links.append(f"<a href='{rel}' download><img src='{rel}' alt='Shape {i+1}'></a>")
            button="""<button onclick="let d=document.getElementById('names');d.hidden=!d.hidden;
                this.textContent=d.hidden?'Reveal names':'Hide names'">Reveal names</button>"""
            html="".join(links)+button+"<p id='names' hidden>Heron Seal and Beacon Lantern</p>"
            with sync_playwright() as pw:
                with pw.chromium.launch(executable_path=str(bench.EDGE),headless=True) as browser:
                    (root/"index.html").write_text(html,encoding="utf8")
                    good=bench.inspect_bench(browser,root)
                    self.assertEqual(good["initial_names"],[])
                    self.assertEqual(good["revealed_names"],list(bench.NAMES))
                    self.assertEqual(good["hidden_again_names"],[])
                    self.assertEqual(set(good["visible_export_controls"]),set(bench.ART))
                    self.assertEqual(len(good["thumbnails_at_actual_size"]),2)
                    bad=html.replace("alt='Shape 1'","alt='Heron Seal'").replace(
                        "href='art/seal-32.png'", "href='art/seal-32.png' onclick='event.preventDefault()'")
                    (root/"index.html").write_text(bad,encoding="utf8")
                    result=bench.inspect_bench(browser,root)
                    self.assertIn("Heron Seal",result["initial_names"])
                    self.assertNotIn("art/seal-32.png",result["visible_export_controls"])
