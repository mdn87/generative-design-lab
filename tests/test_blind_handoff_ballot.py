import functools
import importlib.util
import json
from pathlib import Path
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

MODULE = Path(__file__).resolve().parents[1] / "experiments/EXP-0022-remaining-handoff-screen/serve_review.py"
spec = importlib.util.spec_from_file_location("handoff_review", MODULE)
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)


class QuietHandler(review.Handler):
    def log_message(self, *args):
        pass


class BlindHandoffBallotTests(unittest.TestCase):
    def test_method_key_opens_only_after_the_first_complete_ballot(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            public, private = root / "public", root / "private"
            public.mkdir()
            private.mkdir()
            (public / "cases.json").write_text(json.dumps({"freeze": "known", "cases": [{"id": "one"}]}))
            (private / "reveal-view.json").write_text(json.dumps({"cases": {"one": {"A": {"method": "example"}}}}))
            handler = functools.partial(QuietHandler, directory=str(public))
            with review.ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
                server.control = private
                server.ballot_lock = threading.Lock()
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                url = f"http://127.0.0.1:{server.server_port}"

                def post(ballot):
                    body = json.dumps({"freeze": "known", "ballot": ballot}).encode()
                    request = urllib.request.Request(url + "/ballot", body, {"Content-Type": "application/json"})
                    with urllib.request.urlopen(request, timeout=5) as response:
                        return json.load(response)

                try:
                    with urllib.request.urlopen(url + "/ballot-status", timeout=5) as response:
                        self.assertEqual(json.load(response), {"recorded": False})
                    with self.assertRaises(urllib.error.HTTPError) as missing:
                        post({})
                    self.assertEqual(missing.exception.code, 400)
                    missing.exception.close()
                    with self.assertRaises(urllib.error.HTTPError) as hidden:
                        urllib.request.urlopen(url + "/reveal-view.json", timeout=5)
                    self.assertEqual(hidden.exception.code, 404)
                    hidden.exception.close()
                    ballot = {"one": {"choice": "tie", "again": True, "note": "Both edits have a seam."}}
                    self.assertEqual(post(ballot)["cases"]["one"]["A"]["method"], "example")
                    self.assertEqual(post(ballot)["ballot"], ballot)
                    ballot["one"]["choice"] = "A"
                    with self.assertRaises(urllib.error.HTTPError) as replacement:
                        post(ballot)
                    self.assertEqual(replacement.exception.code, 409)
                    replacement.exception.close()
                    saved = json.loads((private / "human-review.json").read_bytes())
                    self.assertEqual(saved["ballot"]["one"]["choice"], "tie")
                finally:
                    server.shutdown()
                    thread.join(timeout=5)
