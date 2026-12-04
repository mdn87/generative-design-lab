"""Disposable transport for testing the source-UTP contract without a configured service."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path


class FixtureUTP:
    def __init__(self):
        self.batch, self.rows, self.uploads, self.calls = None, [], {}, []
        self.notice = None

    def __call__(self, verb, *args):
        self.calls.append(verb)
        if verb == "check":
            return {"code": 0}
        if verb == "attach":
            path = Path(args[0])
            data = path.read_bytes()
            source = f"utp-attachment:{sha256(data).hexdigest()}/{path.name}"
            self.uploads[source] = data
            return {"source": source}
        if verb == "stage":
            self.batch = json.loads(Path(args[0]).read_bytes())
            if not self.rows:
                for i, body in enumerate(self.batch["review"]["requests"]):
                    self.rows.append(dict(id=f"R-test-{i}", revision=1, current=True, status="queued", body=body, review_id="V-test"))
            return {"review_id": "V-test", "items": [r["id"] + "@1" for r in self.rows]}
        if verb == "flush":
            for row in self.rows:
                if row["status"] == "queued":
                    row["status"] = "presented"
            return {"review_id": args[0]}
        if verb == "show":
            return {"review": {"items": deepcopy(self.rows)}}
        if verb == "page":
            return {"url": "http://127.0.0.1/fixture"}
        if verb == "ask":
            self.notice = json.loads(Path(args[0]).read_bytes())
            return {"review_id": "V-reveal", "id": "R-reveal", "revision": 1}
        raise AssertionError(verb)

    def answer(self, key, value, note=""):
        row = next(r for r in self.rows if r["body"]["id"] == key)
        row.update(status="answered", answer=dict(value=value, verified="channel", channel="review-page",
                   at="2026-01-02T12:00:00Z", note=note))
