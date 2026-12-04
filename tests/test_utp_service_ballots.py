"""Exercise the real CLI, protected HTTP page and original validators against a disposable service."""
import base64
from http.cookiejar import CookieJar
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from urllib.parse import urlencode, urlsplit
from urllib.request import build_opener, HTTPCookieProcessor, ProxyHandler, Request

from test_utp_ballots import ROOT, FILMS, SCREEN, KITS, load

sys.path.insert(0, str(ROOT / "scripts"))
from utp_practice import disposable_client


@unittest.skipUnless(os.environ.get("UTP_LAB_CLI"), "Set UTP_LAB_CLI to a built UTP client to run the private-service fixture.")
class NativeBallotTests(unittest.TestCase):
    def test_existing_commands_send_and_collect_all_three_forms(self):
        pixel = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jFLsAAAAASUVORK5CYII=")
        with disposable_client(ROOT) as client, tempfile.TemporaryDirectory() as folder:
            for study, script in (("screen", SCREEN), ("films", FILMS), ("kits", KITS)):
                with self.subTest(study=study):
                    root = Path(folder) / study
                    public, private = root / "public", root / "private"
                    public.mkdir(parents=True)
                    private.mkdir()
                    (public / "sample.png").write_bytes(pixel)
                    manifest = {"freeze": "disposable-" + study}
                    key = {"A": {"method": "fixture-secret-a"}, "B": {"method": "fixture-secret-b"}}
                    if study == "screen":
                        manifest["cases"] = [{"id": "one", "title": "Tiny image", "instruction": "Inspect the ID and pixels.",
                                              "A": {"image": "sample.png"}, "B": {"image": "sample.png"}}]
                        reveal, values = {"cases": {"one": key}}, ["tie"]
                        args = [str(script), str(public), str(private), "--once"]
                    elif study == "films":
                        for side in "AB":
                            (public / (side + ".mp4")).write_bytes(b"synthetic transport fixture " + side.encode())
                        manifest["teams"] = {s: {"movie": s + ".mp4", "process": ["Cut the sample."]} for s in "AB"}
                        reveal, values = {"teams": key}, ["B", "usable", "needs_revision", "both"]
                        args = [str(script), str(public), str(private), "--once"]
                    else:
                        manifest.update(order=["B", "A"], tasks=[{"id": "t" + str(i), "prompt": f"Trace item {i} to the GM. Was the repair recorded?"} for i in range(7)],
                                        kits={s: {"entry": f"{s}/kit.html"} for s in "AB"})
                        for s in "AB":
                            (public / s).mkdir()
                            (public / s / "kit.html").write_text("<p>Anonymous sample</p>")
                        reveal, values = {"kits": key}, [*(["unclear"] * 7), "fit_with_revisions", *(["pass"] * 7), "fit", "neither"]
                        args = [str(KITS.parents[1] / "cli.py"), "review-serve", "--dir", str(root), "--once", "--no-open"]
                    (public / ("cases.json" if study == "screen" else "manifest.json")).write_text(json.dumps(manifest))
                    (private / ("reveal-view.json" if study == "screen" else "reveal.json")).write_text(json.dumps(reveal))
                    env = dict(client.env, UTP_LAB_CLI=os.environ["UTP_LAB_CLI"])

                    def launch():
                        proc = subprocess.run([sys.executable, *args], cwd=ROOT, env=env, text=True,
                                              encoding="utf-8", capture_output=True, timeout=135)
                        self.assertEqual(proc.returncode, 0, proc.stderr)
                        return json.loads(proc.stdout)

                    active = launch()
                    self.assertEqual(active["cards"], len(values))
                    url = active["url"]
                    self.assertEqual(urlsplit(url).hostname, "127.0.0.1")
                    opener = build_opener(ProxyHandler({}), HTTPCookieProcessor(CookieJar()))
                    with opener.open(url, timeout=12) as page:
                        html = page.read().decode()
                    self.assertNotIn("fixture-secret", html)
                    self.assertNotIn(str(root), html)
                    link = re.search(r'href="([^"]+/evidence/[^"]+)"', html)
                    self.assertIsNotNone(link)
                    origin = "http://" + urlsplit(url).netloc
                    with opener.open(origin + link[1], timeout=12) as evidence:
                        content = evidence.read()
                    if study == "screen":
                        self.assertEqual(content, pixel)
                    elif study == "films":
                        self.assertTrue(content.startswith(b"synthetic transport"))
                        self.assertIn("Play both from the start", html)
                    else:
                        self.assertTrue(content.startswith(b"PK"))
                    fields = {"presentation": re.search(r'name="presentation" value="([^"]+)"', html)[1]}
                    for i, choice in enumerate(values):
                        self.assertIn(f'name="choice-{i}" value="{choice}"', html)
                        fields[f"choice-{i}"] = choice
                    fields["note-0"] = "Fixture note" if study != "kits" else ""
                    if study == "screen":
                        fields["repeat-0"] = "yes"
                    post = Request(url, data=urlencode(fields).encode(), headers={"Origin": origin})
                    with opener.open(post, timeout=15) as response:
                        self.assertEqual(response.status, 200)
                    result = launch()
                    self.assertEqual(result["status"], "sealed")
                    ballot = json.loads((private / "human-review.json").read_bytes())
                    validator = load("native_" + study, script)
                    if study == "screen":
                        self.assertEqual(validator.validate_ballot(ballot, manifest)["one"], {"choice": "tie", "again": True, "note": "Fixture note"})
                    else:
                        checked = validator.checked_vote(dict(ballot["vote"], freeze=manifest["freeze"]), manifest)
                        self.assertEqual(checked["preference"], "B" if study == "films" else "neither")
                    self.assertEqual(len(ballot["utp_revisions"]), len(values))
                    self.assertIn("fixture-secret-a", client("show", result["reveal_review"])["review"]["items"][0]["body"]["notes"])
                    self.assertEqual(launch()["sha256"], result["sha256"])
