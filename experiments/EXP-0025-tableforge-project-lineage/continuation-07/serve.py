"""Serve the frozen, anonymous TableForge asset production cost apps on this computer."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PRIVATE = ROOT / ".vol/exp25/continuation-07"


class ReviewHandler(SimpleHTTPRequestHandler):
    def list_directory(self, path):
        self.send_error(404)
        return None

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=0)
    args = parser.parse_args()
    public = PRIVATE / "public"
    if not (public / "manifest.json").is_file():
        parser.exit(1, "The local blind review package has not been built.\n")
    handler = partial(ReviewHandler, directory=str(public))
    with ThreadingHTTPServer(("127.0.0.1", args.port), handler) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        (PRIVATE / "coord/preview-url.txt").write_text(url + "\n", encoding="utf-8")
        print(url, flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
