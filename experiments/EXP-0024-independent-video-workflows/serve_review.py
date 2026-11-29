"""Serve a local two-film review and seal Matt's judgments before the reveal."""
import argparse
from datetime import datetime, timezone
from functools import partial
from hashlib import sha256
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from threading import Lock
from urllib.parse import urlsplit


def read(path):
    return json.loads(path.read_bytes())


def checked_vote(payload, manifest):
    if not isinstance(payload, dict) or payload.get("freeze") != manifest["freeze"]:
        raise ValueError("Reload the review to vote on this version.")
    votes = payload.get("usability")
    if not isinstance(votes, dict) or set(votes) != {"A", "B"}:
        raise ValueError("Judge the usability of each result.")
    if any(v not in ("usable", "needs_revision", "unusable") for v in votes.values()):
        raise ValueError("Choose a usability result for both submissions.")
    if any(votes[k] == "usable" and not manifest["teams"][k].get("movie") for k in votes):
        raise ValueError("A missing movie cannot be marked usable.")
    preference = payload.get("preference")
    if preference not in ("A", "B", "tie", "neither"):
        raise ValueError("Choose a preference, tie or neither.")
    approach = payload.get("approach", "unrated")
    if approach not in ("A", "B", "both", "neither", "unrated"):
        raise ValueError("Choose an available approach or leave it unrated.")
    note = payload.get("note", "")
    if not isinstance(note, str) or len(note) > 2000:
        raise ValueError("The review note must fit in 2,000 characters.")
    return {"usability": votes, "preference": preference, "approach": approach, "note": note.strip()}


class Handler(SimpleHTTPRequestHandler):
    def list_directory(self, path):
        self.send_error(404)

    def reply(self, data, status=200):
        raw = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def state(self):
        ballot = self.server.private / "human-review.json"
        if not ballot.exists():
            return {"recorded": False}
        vote = read(ballot)
        if vote["freeze"] != read(Path(self.directory) / "manifest.json")["freeze"]:
            raise ValueError("The saved ballot belongs to a different review.")
        result = read(self.server.private / "reveal.json")
        return dict(result, recorded=True, vote=vote["vote"])

    def do_GET(self):
        if urlsplit(self.path).path == "/state":
            with self.server.lock:
                self.reply(self.state())
            return
        super().do_GET()

    def do_POST(self):
        if urlsplit(self.path).path != "/vote":
            self.send_error(404)
            return
        expected = f"127.0.0.1:{self.server.server_port}"
        if self.headers.get("Host") != expected or self.headers.get("Origin") != "http://" + expected:
            self.send_error(403)
            return
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 16384 or self.headers.get_content_type() != "application/json":
                raise ValueError("Expected a small JSON ballot.")
            manifest = read(Path(self.directory) / "manifest.json")
            vote = checked_vote(json.loads(self.rfile.read(size)), manifest)
            with self.server.lock:
                ballot = self.server.private / "human-review.json"
                if ballot.exists():
                    if read(ballot)["vote"] != vote:
                        self.reply({"error": "The first saved ballot has already been recorded."}, 409)
                        return
                else:
                    value = {"freeze": manifest["freeze"], "reviewer": "Matthew Newman", "vote": vote,
                             "received_at": datetime.now(timezone.utc).isoformat(), "source": "local blind review"}
                    raw = (json.dumps(value, indent=2, ensure_ascii=False)+"\n").encode()
                    pending = ballot.with_name(sha256(raw).hexdigest()[:20]+".pending")
                    with pending.open("xb") as f:
                        f.write(raw)
                    pending.replace(ballot)
                self.reply(self.state())
        except (ValueError, TypeError, KeyError) as exc:
            self.reply({"error": str(exc)}, 400)


def serve(root, private, port):
    root, private = root.resolve(), private.resolve()
    if private.is_relative_to(root):
        raise ValueError("The private records must be outside the directory served as static media.")
    handler = partial(Handler, directory=str(root))
    with ThreadingHTTPServer(("127.0.0.1", port), handler) as server:
        server.private = private
        server.lock = Lock()
        print(f"http://127.0.0.1:{server.server_port}/", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("review", type=Path)
    p.add_argument("private", type=Path)
    p.add_argument("--port", type=int, default=0)
    args = p.parse_args()
    serve(args.review, args.private, args.port)
