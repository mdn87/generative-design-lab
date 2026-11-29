"""Rehearse every operator command in a throwaway root with a stand-in for `claude`.

The stand-in writes Claude-format transcripts and calls the real Tuan hook launcher, so
prepare, launch, checkpoint, continue, the late change, the fresh integrator, accounting and
review packaging all run for real. No model is called and the product lanes are untouched.
"""
from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

from . import bundle, freeze, review, run
from .common import load_json, utcnow, write_json

STAND_IN = r'''
import json, os, subprocess, sys, uuid, pathlib, datetime
args = sys.argv[1:]
if "--version" in args:
    print("0.0.0 (rehearsal stand-in)"); sys.exit(0)
sid = args[args.index("--session-id") + 1] if "--session-id" in args else args[args.index("--resume") + 1]
prompt = sys.stdin.buffer.read().decode("utf-8")
cwd = pathlib.Path.cwd()
root = pathlib.Path(os.environ["TUAN_CLAUDE_PROJECTS"]) / ("".join(c if c.isalnum() else "-" for c in str(cwd)))
root.mkdir(parents=True, exist_ok=True)
path = root / (sid + ".jsonl")
now = datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z")
turn = str(uuid.uuid4())
base = {"sessionId": sid, "cwd": str(cwd), "version": "2.1.325", "timestamp": now, "promptId": turn, "isSidechain": False}
user = dict(base, type="user", uuid=str(uuid.uuid4()), message={"role": "user", "content": prompt[:200]})
reply = dict(base, type="assistant", uuid=str(uuid.uuid4()), parentUuid=user["uuid"], requestId="req_" + uuid.uuid4().hex,
             message={"id": "msg_" + uuid.uuid4().hex, "type": "message", "role": "assistant", "model": "claude-opus-5-5",
                      "content": [{"type": "text", "text": "rehearsal"}], "stop_reason": "end_turn",
                      "usage": {"input_tokens": 3, "cache_creation_input_tokens": 100, "cache_read_input_tokens": 1000, "output_tokens": 20}})
with path.open("a", encoding="utf-8") as f:
    f.write(json.dumps(user) + "\n" + json.dumps(reply) + "\n")
def git(*a): subprocess.run(["git", *a], check=True, capture_output=True)
if "Stage: build" in prompt or "Stage: late product revision" in prompt:
    (cwd / "kit").mkdir(exist_ok=True)
    (cwd / "kit/index.html").write_text("<!doctype html><title>Kit</title><p>Rehearsal kit " + now + "</p>\n", encoding="utf-8")
    git("add", "kit"); git("commit", "-q", "-m", "rehearsal: kit")
if prompt.startswith("You are a fresh integrator"):
    (cwd / "replay").mkdir(exist_ok=True)
    (cwd / "replay/REPORT.md").write_text("ACK: rehearsal " + now + "\n", encoding="utf-8")
    git("add", "replay"); git("commit", "-q", "-m", "rehearsal: replay")
hook = json.dumps({"session_id": sid, "transcript_path": str(path), "cwd": str(cwd), "hook_event_name": "Stop"})
subprocess.run(["tuan", "acquire", "--tool", "claude", "--store", os.environ["TUAN_STORE"]], input=hook, text=True, capture_output=True)
print(json.dumps({"type": "system", "subtype": "init", "session_id": sid, "model": "claude-opus-5-5", "tools": [], "mcp_servers": []}))
print(json.dumps({"type": "result", "subtype": "success", "session_id": sid, "num_turns": 1, "result": "rehearsal ok",
                  "total_cost_usd": 0.0, "usage": {}}))
'''


def remove_tree(root: Path) -> None:
    """Remove a throwaway tree. Git marks object files read-only, which Windows refuses to delete."""
    def retry(func, path, *_):
        os.chmod(path, stat.S_IWRITE)
        func(path)
    if sys.version_info >= (3, 12):
        shutil.rmtree(root, onexc=retry)
    else:
        shutil.rmtree(root, onerror=retry)


def rehearse(source_private: Path, root: Path, *, remove_on_pass: bool = False) -> dict:
    """source_private only receives the rehearsal summary; no real frozen material is copied.

    With remove_on_pass, a passing rehearsal deletes its throwaway root; a failing one keeps it.
    """
    root = Path(root)
    private, teams_root, meters, projects = root / "private", root / "teams", root / "meters", root / "projects"
    paths = freeze.paths(private)
    manifest = bundle.build_bundle(paths["bundle"], bundle.synthetic_sources())
    frozen_private = bundle.build_private(paths["private"], paths["bundle"])
    write_json(paths["record"], {"frozen_at": utcnow(), "rehearsal": True, "bundle_sha256": manifest["bundle_sha256"],
                                 "private": frozen_private, "tools": freeze.tool_identity()})
    write_json(private / "preflight/rehearsal/report.json", {"run_id": "rehearsal", "ok": True, "lanes": {}})
    stand_in = root / "stand-in"
    stand_in.mkdir()
    (stand_in / "fake_claude.py").write_text(STAND_IN, encoding="utf-8")
    launcher = stand_in / ("claude.cmd" if os.name == "nt" else "claude")
    if os.name == "nt":
        launcher.write_text(f'@"{sys.executable}" "{stand_in / "fake_claude.py"}" %*\r\n', encoding="utf-8")
    else:
        launcher.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{stand_in / "fake_claude.py"}" "$@"\n', encoding="utf-8")
        launcher.chmod(0o755)
    saved = {k: os.environ.get(k) for k in ("EXP25_CLAUDE", "TUAN_CLAUDE_PROJECTS")}
    os.environ.update(EXP25_CLAUDE=str(launcher), TUAN_CLAUDE_PROJECTS=str(projects))
    steps = {}
    try:
        started = run.start(private, teams_root, meters, require_tools=False, check_sources=False)
        steps["prepare"] = {k: started["prepared"][k] for k in ("input_commit", "prepared_at")}
        lanes = load_json(private / "allocation.json")["launch_order"]
        steps["launch"] = started["launch"]
        steps["checkpoint_1_2"] = {lane: run.checkpoint(private, lane, [1, 2], {"notes": "rehearsal"})["accounting_reconciled"] for lane in lanes}
        steps["continue_build"] = run.advance(private, "build")
        try:
            run.release_change(private)
            steps["release_refused_before_9"] = False
        except RuntimeError:
            steps["release_refused_before_9"] = True
        steps["checkpoint_3_to_9"] = {lane: run.checkpoint(private, lane, [3, 4, 5, 6, 7, 8, 9], {"notes": "rehearsal"})["interval"]["responses"] for lane in lanes}
        steps["release_change"] = run.release_change(private)
        steps["checkpoint_10"] = {lane: run.checkpoint(private, lane, [10])["accounting_reconciled"] for lane in lanes}
        steps["continue_handoff"] = run.advance(private, "handoff")
        handoff = root / "handoff.txt"
        handoff.write_text("Rehearsal handoff: open kit/index.html.", encoding="utf-8")
        state = run.state(private)
        steps["integrator"] = {}
        for lane in lanes:
            repo = state["teams"]["lanes"][lane]["paths"]["repo"]
            head = subprocess.run(["git", "-C", repo, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
            steps["integrator"][lane] = run.integrator(private, lane, head, handoff)["exit"]
        steps["checkpoint_11"] = {lane: run.checkpoint(private, lane, [11]) for lane in lanes}
        steps["checkpoint_11"] = {lane: {"reconciled": r["accounting_reconciled"], "cumulative_responses": r["cumulative"]["responses"]}
                                  for lane, r in steps["checkpoint_11"].items()}
        steps["account"] = {k: v for k, v in run.account(private).items() if k in ("complete", "difference")}
        kits = {}
        for lane in lanes:
            info = state["teams"]["lanes"][lane]
            head = subprocess.run(["git", "-C", info["paths"]["repo"], "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
            kits[lane] = {"repo": info["paths"]["repo"], "commit": head, "entry": "kit/index.html",
                          "label": state["allocation"]["lanes"][lane]["review_label"], "reveal": {"method": info["method"]}}
        forbidden = [str(private), str(teams_root), str(meters), *lanes]
        packaged = review.package(private / "review" / "rehearsal", kits, load_json(private / "frozen/private/review-tasks.json")["tasks"], forbidden)
        steps["review_package"] = {"order": packaged["order"], "public": packaged["public"]}
        steps["status"] = {lane: {"checkpoints": len(v["checkpoints"]), "check": v["check"]} for lane, v in run.status(private).items()}
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    ok = (steps["release_refused_before_9"] and all(steps["checkpoint_1_2"].values()) and all(v == 0 for v in steps["integrator"].values())
          and all(v["reconciled"] for v in steps["checkpoint_11"].values()) and steps["account"]["complete"]
          and all(v["check"] for v in steps["status"].values()))
    result = {"rehearsed_at": utcnow(), "root": str(root), "ok": ok, "steps": steps}
    if ok and remove_on_pass:
        try:
            remove_tree(root)
            result["root_removed"] = True
        except OSError as exc:
            result.update(root_removed=False, root_remove_error=repr(exc))
    write_json(Path(source_private) / "rehearsals" / (utcnow().replace(":", "").replace("-", "")[:15] + ".json"), result)
    return result
