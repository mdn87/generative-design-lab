import importlib.util
import json
from pathlib import Path
from threading import Lock, Thread
from functools import partial
from http.server import ThreadingHTTPServer
from tempfile import TemporaryDirectory
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen


path = next((Path(__file__).resolve().parents[1] / "experiments").glob("EXP-0024-*/serve_review.py"))
spec = importlib.util.spec_from_file_location("independent_video_review", path)
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)


class IndependentVideoReviewTest(unittest.TestCase):
    def test_both_can_be_usable_while_one_is_preferred_and_vote_is_immutable(self):
        with TemporaryDirectory() as folder:
            root = Path(folder) / "public"
            private = Path(folder) / "private"
            root.mkdir()
            private.mkdir()
            manifest = {"freeze": "fixture", "teams": {k: {"movie": k + ".mp4"} for k in "AB"}}
            (root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            (private / "reveal.json").write_text(json.dumps({"teams": {"A": {"method": "example"}}}), encoding="utf-8")
            with ThreadingHTTPServer(("127.0.0.1", 0), partial(review.Handler, directory=str(root))) as server:
                server.lock = Lock()
                server.private = private
                thread = Thread(target=server.serve_forever, daemon=True)
                thread.start()
                url = f"http://127.0.0.1:{server.server_port}"
                def post(value, origin):
                    req = Request(url + "/vote", data=json.dumps(value).encode(),
                                  headers={"Content-Type": "application/json", "Origin": origin})
                    with urlopen(req, timeout=5) as response:
                        return json.load(response)
                try:
                    with urlopen(url + "/state", timeout=5) as response:
                        self.assertEqual(json.load(response), {"recorded": False})
                    vote = {"freeze": "fixture", "usability": {"A": "usable", "B": "usable"},
                            "preference": "B", "approach": "A", "note": "Both can ship."}
                    with self.assertRaises(HTTPError) as bad_origin:
                        post(vote, "http://example.invalid")
                    self.assertEqual(bad_origin.exception.code, 403)
                    bad_origin.exception.close()
                    state = post(vote, url)
                    self.assertEqual(state["vote"]["usability"], {"A": "usable", "B": "usable"})
                    self.assertEqual(state["vote"]["preference"], "B")
                    self.assertEqual(state["vote"]["approach"], "A")
                    self.assertEqual(post(vote, url), state)
                    vote["usability"]["A"] = "unusable"
                    with self.assertRaises(HTTPError) as conflict:
                        post(vote, url)
                    self.assertEqual(conflict.exception.code, 409)
                    conflict.exception.close()
                    self.assertEqual(json.loads((private / "human-review.json").read_bytes())["vote"], state["vote"])
                finally:
                    server.shutdown()
                    thread.join(timeout=5)
