"""Serve one frozen blind batch and save Matt's ballot on this machine."""
import argparse
import datetime as dt
import hashlib
import json
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

CHOICES = {"A", "B", "tie", "neither", "skip"}


def read(path):
    return json.loads(path.read_bytes())


def validate_ballot(value, manifest):
    if not isinstance(value, dict) or value.get("freeze") != manifest["freeze"]:
        raise ValueError("The review version changed. Reload before saving.")
    ballot = value.get("ballot")
    ids = {c["id"] for c in manifest["cases"]}
    if not isinstance(ballot, dict) or set(ballot) != ids:
        raise ValueError("Choose a judgment or Skip for every available pair.")
    clean = {}
    for key in sorted(ids):
        item = ballot[key]
        if not isinstance(item, dict) or item.get("choice") not in CHOICES:
            raise ValueError("A judgment is missing.")
        again, note = item.get("again"), item.get("note", "")
        if not isinstance(again, bool) or not isinstance(note, str) or len(note) > 1500:
            raise ValueError("Invalid retest selection or note.")
        clean[key] = {"choice": item["choice"], "again": again, "note": note.strip()}
    return clean


class Handler(SimpleHTTPRequestHandler):
    def send_json(self, value, status=200):
        data = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def list_directory(self, path):
        self.send_error(404)

    def saved_state(self):
        folder = self.server.control
        ballot = folder / "human-review.json"
        if not ballot.exists():
            return {"recorded": False}
        state = read(ballot)
        manifest = read(Path(self.directory) / "cases.json")
        if state["freeze"] != manifest["freeze"]:
            raise ValueError("Saved review is for a different batch.")
        # Allocation and usage live outside the directory exposed as static files.
        view = read(folder / "reveal-view.json")
        return {"recorded": True, "ballot": state["ballot"], "cases": view["cases"],
                "accounting_state": view.get("accounting_state", "reconciling")}

    def do_GET(self):
        if urlsplit(self.path).path == "/ballot-status":
            with self.server.ballot_lock:
                self.send_json(self.saved_state())
            return
        super().do_GET()

    def do_POST(self):
        if urlsplit(self.path).path != "/ballot":
            self.send_error(404)
            return
        host = f"127.0.0.1:{self.server.server_port}"
        if self.headers.get("Host") != host or self.headers.get("Origin", "http://" + host) != "http://" + host:
            self.send_error(403)
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= 65536 or self.headers.get_content_type() != "application/json":
                raise ValueError("Expected a small JSON ballot.")
            value = json.loads(self.rfile.read(length))
            manifest = read(Path(self.directory) / "cases.json")
            ballot = validate_ballot(value, manifest)
            with self.server.ballot_lock:
                path = self.server.control / "human-review.json"
                if not path.exists():
                    body = {"freeze": manifest["freeze"], "received_at": dt.datetime.now(dt.timezone.utc).isoformat(),
                            "reviewer": "Matthew Newman", "source": "local blind review", "ballot": ballot}
                    encoded = (json.dumps(body, ensure_ascii=False, indent=2) + "\n").encode("utf8")
                    temp = path.with_name("ballot-" + hashlib.sha256(encoded).hexdigest()[:16] + ".pending")
                    with temp.open("xb") as stream:
                        stream.write(encoded)
                    temp.replace(path)
                elif read(path)["ballot"] != ballot:
                    self.send_json({"error": "A ballot has already been saved. Your first review is preserved."}, 409)
                    return
                self.send_json(self.saved_state())
        except (ValueError, TypeError, KeyError) as exc:
            self.send_json({"error": str(exc)}, 400)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("review_dir", type=Path)
    parser.add_argument("control_dir", type=Path)
    parser.add_argument("--port", type=int, default=0)
    args = parser.parse_args()
    root, private = args.review_dir.resolve(), args.control_dir.resolve()
    assert not private.is_relative_to(root)
    handler = partial(Handler, directory=str(root))
    with ThreadingHTTPServer(("127.0.0.1", args.port), handler) as server:
        server.control = private
        server.ballot_lock = threading.Lock()
        print(f"http://127.0.0.1:{server.server_port}/", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
