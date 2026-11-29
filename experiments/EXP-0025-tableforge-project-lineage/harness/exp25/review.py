"""Package two anonymous kits and serve Matt's blind ballot before any method or cost is revealed.

Adapted from EXP-0024's serve_review.py: the same loopback-only server, origin check, sealed
first ballot and private reveal kept outside the served folder.
"""
from __future__ import annotations

import io
import json
import re
import secrets
import subprocess
import tarfile
from datetime import datetime, timezone
from functools import partial
from hashlib import sha256
from html import escape
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from urllib.parse import quote, urlsplit

PAGE = Path(__file__).resolve().parent / "review.html"
TASK_RESULTS = ("pass", "fail", "unclear")
FITNESS = ("fit", "fit_with_revisions", "not_fit")
PREFERENCES = ("A", "B", "tie", "neither")
EXCLUDE = re.compile(r"(^|/)(\.git|\.claude|\.torc|torc[^/]*|capsules?)(/|$)|(^|/)[^/]*(handoff|transfer)[-_]?receipt[^/]*$", re.I)
TEXT = {".md", ".txt", ".html", ".htm", ".js", ".mjs", ".css", ".json", ".svg", ".csv", ".py", ".yml", ".yaml", ".toml", ".xml"}
NEUTRAL = "project record"
METHOD_WORDS = [r"\bTORC\b", r"\btorc\b", r"\bTorc\b", r"lineage capsule", r"torc[-_ ]claim[-_ ]capsule[-_ ]v1",
                r"\bcapsule\b", r"\bordinary (workflow|team|method|lane)\b"]


def read(path):
    return json.loads(Path(path).read_bytes())


# --- packaging ----------------------------------------------------------------------

def export(repo: Path, commit: str, dest: Path) -> list:
    """Extract a commit's tree (no Git metadata) and return the paths it held."""
    raw = subprocess.run(["git", "-C", str(repo), "archive", "--format=tar", commit], check=True, capture_output=True).stdout
    names = []
    with tarfile.open(fileobj=io.BytesIO(raw)) as tar:
        for member in tar.getmembers():
            if member.isfile():
                names.append(member.name)
                target = dest / member.name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(tar.extractfile(member).read())
    return names


def scrub(folder: Path, forbidden_literals) -> dict:
    """Drop method records and redact method words, lane names and build paths from review copies."""
    removed, edited = [], {}
    literals = sorted({s for s in forbidden_literals if s}, key=len, reverse=True)
    for path in sorted(p for p in folder.rglob("*") if p.is_file()):
        rel = path.relative_to(folder).as_posix()
        if EXCLUDE.search(rel):
            path.unlink()
            removed.append(rel)
            continue
        if path.suffix.lower() not in TEXT or path.stat().st_size > 5_000_000:
            continue
        text = path.read_text(encoding="utf-8", errors="surrogateescape")
        new = text
        for literal in literals:
            for form in {literal, literal.replace("\\", "/"), literal.replace("\\", "\\\\")}:
                new = new.replace(form, "[kit]")
        for pattern in METHOD_WORDS:
            # A neutral phrase either kit could contain; a visible redaction mark would itself hint at the method.
            new = re.sub(pattern, NEUTRAL, new)
        new = re.sub(rf"{NEUTRAL}(\s+{NEUTRAL})+", NEUTRAL, new)
        if new != text:
            path.write_text(new, encoding="utf-8", errors="surrogateescape")
            edited[rel] = text.count("\n") + 1
    for directory in sorted((p for p in folder.rglob("*") if p.is_dir()), key=lambda p: len(p.parts), reverse=True):
        if not any(directory.iterdir()):
            directory.rmdir()
    return {"removed": removed, "redacted_files": sorted(edited)}


def leaks(folder: Path, forbidden_literals) -> list:
    found = []
    words = [re.compile(p) for p in METHOD_WORDS]
    for path in sorted(p for p in folder.rglob("*") if p.is_file()):
        rel = path.relative_to(folder).as_posix()
        if EXCLUDE.search(rel):
            found.append((rel, "excluded path present"))
            continue
        if path.suffix.lower() not in TEXT:
            data = path.read_bytes()
            for literal in forbidden_literals:
                if literal and literal.encode() in data:
                    found.append((rel, "literal in binary"))
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for literal in forbidden_literals:
            if literal and (literal in text or literal.replace("\\", "/") in text):
                found.append((rel, "literal"))
        for word in words:
            if word.search(text):
                found.append((rel, word.pattern))
    return found


def publish_entry(public: Path, prefix: Path, kit: dict, forbidden_literals) -> tuple[str, dict]:
    dest = public / prefix
    dest.mkdir(parents=True)
    export(Path(kit["repo"]), kit["commit"], dest)
    changes = scrub(dest, forbidden_literals)
    found = leaks(dest, forbidden_literals)
    if found:
        raise ValueError(f"Review copy {prefix} still identifies its method or build: {found[:10]}")
    entry = (dest / kit["entry"]).resolve()
    if not entry.is_file() or not entry.is_relative_to(dest.resolve()):
        raise ValueError(f"Entry point {kit['entry']} is missing from review copy {prefix}")
    return entry.relative_to(public.resolve()).as_posix(), changes


def package(out: Path, kits: dict, tasks: list, forbidden_literals, rng=secrets.SystemRandom()) -> dict:
    """kits: {lane: {"repo", "commit", "entry", "label", "reveal"}}. Writes public/ and private/."""
    public, private = Path(out) / "public", Path(out) / "private"
    public.mkdir(parents=True)
    private.mkdir(parents=True)
    freeze = secrets.token_hex(8)
    labels = sorted(k["label"] for k in kits.values())
    if labels != ["A", "B"]:
        raise ValueError("Exactly two kits labelled A and B are required")
    order = labels[:]
    rng.shuffle(order)
    manifest = {"freeze": freeze, "order": order, "tasks": tasks, "kits": {}}
    reveal = {"freeze": freeze, "kits": {}}
    scrubbed = {}
    for lane, kit in kits.items():
        label = kit["label"]
        entry, scrubbed[label] = publish_entry(public, Path(label), kit, forbidden_literals)
        manifest["kits"][label] = {"entry": entry}
        reveal["kits"][label] = dict(kit.get("reveal", {}), lane=lane, commit=kit["commit"])
        if kit.get("replay"):
            replay = kit["replay"]
            url, changes = publish_entry(public, Path("changed") / label, replay, forbidden_literals)
            manifest["kits"][label]["replay_entry"] = url
            scrubbed[label]["replay"] = changes
            reveal["kits"][label]["replay_commit"] = replay["commit"]
    (public / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    previews = []
    for label in order:
        href = escape(quote(manifest["kits"][label]["entry"], safe="/"))
        previews.append(
            f'<article class="kit" data-kit="{label}"><header><h2>Kit {label}</h2>'
            f'<a href="{href}" target="_blank" rel="noopener" aria-label="Open kit {label} full size">Open full size</a>'
            f'</header><iframe src="{href}" title="Kit {label}"></iframe>'
            '<p class="missing" hidden>The fresh developer did not deliver an app for these encounters.</p></article>'
        )
    page = PAGE.read_text(encoding="utf-8").replace("<!-- kit previews -->", "\n".join(previews))
    (public / "index.html").write_bytes(page.encode("utf-8"))
    (private / "reveal.json").write_text(json.dumps(reveal, indent=2), encoding="utf-8")
    (private / "scrub-report.json").write_text(json.dumps(scrubbed, indent=2), encoding="utf-8")
    return {"public": str(public), "private": str(private), "freeze": freeze, "order": order}


# --- ballot -------------------------------------------------------------------------

def checked_vote(payload, manifest):
    if not isinstance(payload, dict) or payload.get("freeze") != manifest["freeze"]:
        raise ValueError("Reload the review to vote on this version.")
    ids = [t["id"] for t in manifest["tasks"]]
    tasks = payload.get("tasks")
    if not isinstance(tasks, dict) or set(tasks) != {"A", "B"}:
        raise ValueError("Record the task results for both kits.")
    for label, results in tasks.items():
        if not isinstance(results, dict) or set(results) != set(ids) or any(v not in TASK_RESULTS for v in results.values()):
            raise ValueError(f"Choose pass, fail or unclear for every task in kit {label}.")
    fitness = payload.get("fitness")
    if not isinstance(fitness, dict) or set(fitness) != {"A", "B"} or any(v not in FITNESS for v in fitness.values()):
        raise ValueError("Judge whether each kit is fit for the intended use.")
    preference = payload.get("preference")
    if preference not in PREFERENCES:
        raise ValueError("Choose A, B, tie or neither.")
    texts = {}
    for key, limit in (("interventions", 2000), ("note", 4000)):
        value = payload.get(key, "")
        if not isinstance(value, str) or len(value) > limit:
            raise ValueError(f"The {key} text must fit in {limit:,} characters.")
        texts[key] = value.strip()
    return {"tasks": tasks, "fitness": fitness, "preference": preference, **texts}


class Handler(SimpleHTTPRequestHandler):
    def list_directory(self, path):
        self.send_error(404)

    def log_message(self, *args):
        pass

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
        return {"recorded": True, "vote": vote["vote"], "reveal": read(self.server.private / "reveal.json")}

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
            if not 0 < size <= 32768 or self.headers.get_content_type() != "application/json":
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
                    value = {"freeze": manifest["freeze"], "reviewer": self.server.reviewer, "vote": vote,
                             "received_at": datetime.now(timezone.utc).isoformat(), "source": "local blind review"}
                    raw = (json.dumps(value, indent=2, ensure_ascii=False) + "\n").encode()
                    pending = ballot.with_name(sha256(raw).hexdigest()[:20] + ".pending")
                    with pending.open("xb") as f:
                        f.write(raw)
                    pending.replace(ballot)
                self.reply(self.state())
        except (ValueError, TypeError, KeyError) as exc:
            self.reply({"error": str(exc)}, 400)


def make_server(public: Path, private: Path, port=0, reviewer="Matthew Newman"):
    public, private = Path(public).resolve(), Path(private).resolve()
    if private.is_relative_to(public):
        raise ValueError("The private records must be outside the directory served to the reviewer.")
    server = ThreadingHTTPServer(("127.0.0.1", port), partial(Handler, directory=str(public)))
    server.private, server.lock, server.reviewer = private, Lock(), reviewer
    return server
