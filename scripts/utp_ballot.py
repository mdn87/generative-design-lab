"""Collect a frozen study through the shared UTP page and seal the source validator's result."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import webbrowser

from blind_studies import HISTORICAL, MANIFESTS, NAMES, ROOT, make_cards, payload


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def immutable(path, data):
    """Publish complete bytes once, including when multiple collectors finish together."""
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temp = Path(handle.name)
        try:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        except BaseException:
            handle.close()
            temp.unlink(missing_ok=True)
            raise
    try:
        try:
            os.link(temp, path)
        except FileExistsError:
            if path.read_bytes() != data:
                raise ValueError(f"A different {path.name} was already saved.")
    finally:
        temp.unlink(missing_ok=True)


def cli_command():
    override = os.environ.get("UTP_LAB_CLI")
    if override:
        installed = Path(override).resolve(strict=True)
        return ["node", str(installed)] if installed.suffix == ".js" else [str(installed)]
    binary = shutil.which("utp")
    if not binary:
        raise RuntimeError("Install the UTP client and connect this checkout before opening a review.")
    if os.name == "nt" and Path(binary).suffix.lower() == ".cmd":
        # Both the per-user installer and npm's Windows shim invoke this Node entry point.
        roots = [Path(binary).parent]
        if os.environ.get("LOCALAPPDATA"):
            roots.append(Path(os.environ["LOCALAPPDATA"]) / "UTP/client")
        for root in roots:
            main = root / "node_modules/utp/dist/src/cli/main.js"
            if main.is_file():
                return ["node", str(main)]
    return [binary]


class Client:
    def __init__(self, session, cwd=ROOT, env=None, command=None):
        self.cwd = cwd
        self.env = dict(os.environ if env is None else env, UTP_SESSION=session)
        self.env.pop("UTP_PROJECT", None)  # The registered checkout owns the receipt.
        self.command = command or cli_command()

    def __call__(self, verb, *args):
        proc = subprocess.run([*self.command, verb, *map(str, args), "--json"], cwd=self.cwd, env=self.env,
                              capture_output=True, encoding="utf-8", timeout=90)
        try:
            result = json.loads(proc.stdout)
        except ValueError:
            raise RuntimeError(f"utp {verb} returned no JSON (exit {proc.returncode}).") from None
        if proc.returncode or result.get("code") != 0:
            raise RuntimeError(f"utp {verb}: {result.get('message') or result.get('failures') or proc.returncode}")
        return result


def sealed(study, manifest, private, validator, restore=None):
    freeze = manifest["freeze"]
    expected = HISTORICAL.get((study, freeze))
    path = private / "human-review.json"
    if restore is not None or path.exists():
        data = (restore or path).read_bytes()
        record = json.loads(data)
        if record["freeze"] != freeze or (expected and digest(data) != expected):
            raise ValueError("The saved ballot differs from the receipt for this frozen package.")
        if restore and not expected:
            raise ValueError("Only a ballot pinned by a historical receipt may be restored.")
        box = "ballot" if study == "screen" else "vote"
        body = {"freeze": freeze, "ballot": record[box]} if study == "screen" else dict(record[box], freeze=freeze)
        validator(body, manifest)
        if restore:
            immutable(path, data)
        result = {"status": "sealed", "sha256": digest(data), "file": str(path)}
        reveal = private / ("reveal-view.json" if study == "screen" else "reveal.json")
        if reveal.is_file():
            result["reveal"] = str(reveal)
        return result
    if expected:
        return {"status": "archived", "sha256": expected, "message": "This freeze already has a ballot. Its private archive holds the original bytes."}
    return None


def checked_answers(rows, refs, cards, review):
    if [f"{row['id']}@{row['revision']}" for row in rows] != refs or len(cards) != len(refs):
        raise ValueError("The saved review's card revisions differ from the study receipt.")
    answers = {}
    for row, card in zip(rows, cards):
        if row.get("current") is not True or row["review_id"] != review or row["body"].get("id") != card["id"] or row["body"] != card:
            raise ValueError("A study card has changed or belongs to another review.")
        if row["status"] in ("queued", "presented", "hidden", "needs_clarification"):
            continue
        answer = row.get("answer")
        if (row["status"] != "answered" or not answer or answer.get("verified") != "channel"
                or answer.get("channel") not in ("review-page", "terminal-review") or answer.get("custom")
                or answer.get("disposition") or answer.get("value") not in {opt["id"] for opt in card["options"]}):
            raise ValueError("A study result requires an explicit, verified choice for each pinned card.")
        answers[card["id"]] = answer
    return answers


def release_key(study, private, manifest, receipt, utp, session, result):
    # This notice belongs only to reviews collected here. Archived ballots retain their source release.
    key = private / ("reveal-view.json" if study == "screen" else "reveal.json")
    if not key.is_file():
        return result
    sent = private / "utp-reveal.json"
    if sent.exists():
        return dict(result, reveal_review=json.loads(sent.read_bytes())["id"])
    record = json.loads(key.read_bytes())
    if record.get("freeze", manifest["freeze"]) != manifest["freeze"]:
        raise ValueError("The method key belongs to another frozen package.")
    groups = record.get("cases", {}) if study == "screen" else {NAMES[study]: record["teams" if study == "films" else "kits"]}
    lines = []
    for label, pair in groups.items():
        for side in "AB":
            value = pair.get(side) or {}
            method = value.get("method_display") or value.get("method")
            if method:
                total = value.get("total_tokens")
                cost = f"{total:,} tokens" if isinstance(total, int) else "token count unavailable"
                lines.append(f"{label}, {side} — {method} ({cost}).")
    if not lines:
        return result
    notice = {"kind": "notice", "question": "Methods behind the saved comparison",
              "why_now": "All study choices are sealed. The original method key now identifies the submissions.",
              "notes": "\n".join(lines), "stakes": {"reversibility": "easy"}, "level": 0,
              "level_reason": "The reviewer has already saved the ballot."}
    with tempfile.TemporaryDirectory(prefix="lab-key-") as tmp:
        path = Path(tmp) / "notice.json"
        path.write_bytes(encoded(notice))
        answer = utp("ask", path, "--op-id", session + "-key")
        reveal_id = answer["review_id"]
        utp("flush", reveal_id, "--op-id", session + "-release")
    immutable(sent, encoded({"id": reveal_id, "ballot": result["sha256"], "source_review": receipt["id"]}))
    return dict(result, reveal_review=reveal_id)


def review(study, public, private, validator, *, once=False, restore=None, open_browser=False, client=None):
    public, private = Path(public).resolve(), Path(private).resolve()
    if private.is_relative_to(public) or public.is_relative_to(private) or not private.is_dir():
        raise ValueError("Use separate public evidence and private control directories.")
    manifest_bytes = (public / MANIFESTS[study]).read_bytes()
    manifest = json.loads(manifest_bytes)
    existing = sealed(study, manifest, private, validator, restore)
    token = digest(encoded([study, manifest["freeze"]]))[:28]
    session = "lab-ballot-" + token
    saved = private / "utp-review.json"
    if existing:
        if existing["status"] == "sealed" and saved.is_file() and (private / "utp-published.json").is_file():
            receipt = json.loads(saved.read_bytes())
            record = json.loads((private / "human-review.json").read_bytes())
            if record.get("utp_revisions") == receipt["refs"] and receipt["freeze"] == manifest["freeze"]:
                return release_key(study, private, manifest, receipt, client or Client(session), session, existing)
        return existing
    utp = client or Client(session)
    plan_file = private / "utp-plan.json"
    if plan_file.exists():
        issued = json.loads(plan_file.read_bytes())["date"]
    else:
        issued = datetime.now(timezone.utc).date().isoformat()
    with tempfile.TemporaryDirectory(prefix="lab-ballot-") as temp:
        scratch = Path(temp)
        assets = {}

        def attach(label, path):
            if not 0 < path.stat().st_size <= 8 * 1024 * 1024:
                raise ValueError(f"{label} must fit UTP's 8 MiB evidence-file limit.")
            sha = digest(path.read_bytes())
            suffix = path.suffix.lower()
            if suffix not in {".png", ".jpg", ".jpeg", ".webp", ".mp4", ".pdf", ".zip"}:
                raise ValueError(f"Unsupported frozen proof type: {suffix}")
            name = f"proof-{sha[:16]}{suffix}"
            source = f"utp-attachment:{sha}/{name}"
            assets[source] = (path, name)
            return {"claim": label, "kind": "observed", "source": source, "date": issued}

        cards = make_cards(study, manifest, public, scratch, attach)
        intent = {"task_title": NAMES[study], "asked": "Compare the frozen anonymous submissions.",
                  "doing": "Save all study responses to record the ballot and release the method key.",
                  "scope_delta": "none"}
        batch = {"review": {"intent": intent, "requests": cards}}
        plan = {"date": issued, "manifest_sha256": digest(manifest_bytes), "batch_sha256": digest(encoded(batch))}
        immutable(plan_file, encoded(plan))
        batch_path = scratch / "batch.json"
        batch_path.write_bytes(encoded(batch))
        if not saved.exists():
            utp("check", batch_path)
            for source, (path, name) in assets.items():
                neutral = scratch / name
                shutil.copyfile(path, neutral)
                if utp("attach", neutral)["source"] != source:
                    raise ValueError("The uploaded proof differs from the frozen file.")
            staged = utp("stage", batch_path, "--op-id", session)
            refs, review_id = staged["items"], staged["review_id"]
            if not review_id or len(set(refs)) != len(cards) or len(refs) != len(cards):
                raise ValueError("UTP returned an incomplete study receipt.")
            # Validate membership before publishing or writing a local review receipt.
            rows = utp("show", review_id)["review"]["items"]
            checked_answers(rows, refs, cards, review_id)
            immutable(saved, encoded({"freeze": manifest["freeze"], "plan": plan["batch_sha256"], "id": review_id, "refs": refs}))
        receipt = json.loads(saved.read_bytes())
        if receipt["freeze"] != manifest["freeze"] or receipt["plan"] != plan["batch_sha256"]:
            raise ValueError("The saved review belongs to another frozen package.")
        review_id, refs = receipt["id"], receipt["refs"]
        published = private / "utp-published.json"
        if not published.exists():
            prepared = utp("flush", review_id, "--intent", batch_path, "--op-id", session + "-flush")
            if prepared.get("review_id") != review_id:
                raise ValueError("UTP prepared a different review.")
            immutable(published, encoded({"id": review_id}))
    first = True
    while True:
        rows = utp("show", review_id)["review"]["items"]
        answers = checked_answers(rows, refs, cards, review_id)
        if len(answers) == len(cards):
            box = "ballot" if study == "screen" else "vote"
            clean = validator(payload(study, manifest, answers), manifest)
            at = max(datetime.fromisoformat(a["at"].replace("Z", "+00:00")) for a in answers.values())
            if at.tzinfo is None:
                raise ValueError("The saved answer time has no timezone.")
            record = {"freeze": manifest["freeze"], box: clean, "source": "UTP protected review",
                      "received_at": at.astimezone(timezone.utc).isoformat(), "reviewer": "UTP verified reviewer",
                      "utp_revisions": refs}
            immutable(private / "human-review.json", encoded(record))
            return release_key(study, private, manifest, receipt, utp, session, sealed(study, manifest, private, validator))
        if first:
            page = utp("page", review_id)["url"]
            pending = {"status": "waiting", "review": review_id, "answered": len(answers), "cards": len(cards), "url": page}
            if open_browser:
                webbrowser.open(page)
            if once:
                return pending
            print(json.dumps(pending), flush=True)
            first = False
        time.sleep(5)


def add_options(parser):
    parser.add_argument("--once", action="store_true", help="Prepare or collect once and print the current state.")
    parser.add_argument("--restore-ballot", type=Path, help="Restore exact private bytes matching a known sealed receipt.")
    parser.add_argument("--port", type=int, default=0, help=argparse.SUPPRESS)


def command(study, validator):
    parser = argparse.ArgumentParser(description=f"Review {NAMES[study].lower()} on the shared UTP page.")
    parser.add_argument("review", type=Path)
    parser.add_argument("control", type=Path)
    add_options(parser)
    args = parser.parse_args()
    print(json.dumps(review(study, args.review, args.control, validator, once=args.once, restore=args.restore_ballot)))
