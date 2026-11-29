"""Product-run orchestration: prepare, launch, continue, late change, fresh integrator, accounting."""
from __future__ import annotations

import concurrent.futures
import json
import shutil
import subprocess
import uuid
from pathlib import Path

from . import accounting, checkpoints, freeze, preflight, runtime, teams
from .common import load_json, utcnow, write_json, write_new_json
from .prompts import INTEGRATOR, lead_prompt


def state(private: Path) -> dict:
    record = load_json(Path(private) / "teams.json")
    allocation = load_json(Path(private) / "allocation.json")
    return {"teams": record, "allocation": allocation, "manifest": load_json(freeze.paths(private)["bundle"] / "manifest.json")}


def lane_dir(private: Path, lane: str) -> Path:
    return Path(private) / "lanes" / lane


def lead_records(private: Path, lane: str) -> Path:
    return lane_dir(private, lane) / "sessions"


def integrator_records(private: Path, lane: str) -> Path:
    return lane_dir(private, lane) / "integrator"


def lead_session(private: Path, lane: str) -> str | None:
    path = lane_dir(private, lane) / "lead.json"
    return load_json(path)["session_id"] if path.is_file() else None


def require_frozen(private: Path, *, tools=True, sources=True) -> dict:
    checked = freeze.verify(private, sources=sources)
    failed = {k: v for k, v in checked.items() if isinstance(v, dict) and not v.get("ok") and (tools or k != "tools")}
    if failed:
        raise RuntimeError("Frozen inputs or qualified tools changed; see `verify`: " + json.dumps(failed, default=str)[:2000])
    return checked


def prepare(private: Path, team_root: Path, meter_root: Path, *, require_preflight=True, require_tools=True,
            check_sources=True) -> dict:
    checked = require_frozen(private, tools=require_tools, sources=check_sources)
    report = preflight.latest(private)
    if require_preflight and not (report and report["ok"]):
        raise RuntimeError("No passing preflight is on record; run `preflight` first.")
    paths = freeze.paths(private)
    record = teams.prepare(private, team_root, meter_root, paths["bundle"], load_json(paths["bundle"] / "manifest.json"))
    record["preflight_run"] = report["run_id"] if report else None
    write_json(Path(private) / "prepared.json", {"prepared_at": record["prepared_at"], "preflight_run": record["preflight_run"],
                                                  "input_commit": record["input_commit"], "frozen_verify": checked})
    return record


def _turn(private: Path, lane: str, info: dict, stage: str, prompt: str, *, fresh=False, timeout=None) -> dict:
    records = lead_records(private, lane)
    sid = lead_session(private, lane)
    if fresh:
        if sid:
            raise RuntimeError(f"{lane} already has a lead session {sid}")
        sid = str(uuid.uuid4())
        write_new_json(lane_dir(private, lane) / "lead.json", {"session_id": sid, "created_at": utcnow()})
        result = runtime.run_stage(info, records, stage, prompt, session_id=sid, timeout=timeout)
    else:
        if not sid:
            raise RuntimeError(f"{lane} has not been launched")
        result = runtime.run_stage(info, records, stage, prompt, session_id=sid, resume=True, timeout=timeout)
    end = result["end"]
    if end["session_id"] != sid:
        write_json(lane_dir(private, lane) / "lead.json", {"session_id": end["session_id"], "previous": sid, "changed_at": utcnow()})
    return {"lane": lane, "stage": stage, "exit": end["exit"], "session_id": end["session_id"], "folder": result["folder"],
            "result": (end["result"] or {}).get("result")}


def _both(private: Path, lanes, job) -> dict:
    out = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        futures = {pool.submit(job, lane): lane for lane in lanes}
        for future in concurrent.futures.as_completed(futures):
            lane = futures[future]
            try:
                out[lane] = future.result()
            except Exception as exc:  # the other lane keeps running and its evidence is kept
                out[lane] = {"lane": lane, "error": repr(exc)}
                write_json(lane_dir(private, lane) / f"error-{utcnow().replace(':', '')}.json", {"error": repr(exc)})
    return out


def launch(private: Path, timeout=None, *, verify=True) -> dict:
    if verify:
        require_frozen(private)
    s = state(private)
    def job(lane):
        info = s["teams"]["lanes"][lane]
        torc_dir = info["paths"]["torc"] if info["method"] == "torc" else None
        return _turn(private, lane, info, "intake", lead_prompt("intake", info["method"], torc_dir), fresh=True, timeout=timeout)
    return _both(private, s["allocation"]["launch_order"], job)


def start(private: Path, team_root: Path, meter_root: Path, timeout=None, **prepare_options) -> dict:
    """The measured afternoon's one command: prepare both teams, then launch both leads.

    prepare verifies the freeze moments earlier, so launch does not repeat it. A failed lane
    check stops before any lead starts or any token is spent.
    """
    record = prepare(private, team_root, meter_root, **prepare_options)
    failed = sorted(lane for lane, check in record["checks"].items() if not check["ok"])
    if failed:
        raise RuntimeError(f"Lane checks failed for {', '.join(failed)}; see teams.json. Nothing was launched.")
    return {"prepared": record, "launch": launch(private, timeout, verify=False)}


def advance(private: Path, stage: str, lanes=None, timeout=None) -> dict:
    if stage not in ("build", "handoff"):
        raise ValueError("continue takes the build or handoff stage")
    s = state(private)
    lanes = lanes or s["allocation"]["launch_order"]
    def job(lane):
        info = s["teams"]["lanes"][lane]
        return _turn(private, lane, info, stage, lead_prompt(stage, info["method"]), timeout=timeout)
    return _both(private, lanes, job)


def release_change(private: Path, lanes=None, timeout=None) -> dict:
    s = state(private)
    lanes = lanes or s["allocation"]["launch_order"]
    change_dir = freeze.paths(private)["private"] / "late-change"
    text = (change_dir / "late-change.md").read_text(encoding="utf-8")
    for lane in lanes:
        if not any(any(c["number"] == 9 for c in r["checkpoints"]) for r in checkpoints.finals(private, lane)):
            raise RuntimeError(f"{lane} has no checkpoint 9 (first complete kit); the change is released only after it")
    def job(lane):
        info = s["teams"]["lanes"][lane]
        dest = Path(info["paths"]["repo"]) / "requests" / "R2"
        if dest.exists():
            raise FileExistsError(f"{dest} already exists")
        dest.mkdir(parents=True)
        shutil.copy2(change_dir / "r2-receipts.json", dest / "r2-receipts.json")
        write_new_json(lane_dir(private, lane) / "late-change-released.json",
                       {"released_at": utcnow(), "commit": subprocess.run(["git", "-C", info["paths"]["repo"], "rev-parse", "HEAD"],
                                                                         capture_output=True, text=True).stdout.strip()})
        return _turn(private, lane, info, "revise", lead_prompt("revise", info["method"], change=text), timeout=timeout)
    return _both(private, lanes, job)


def integrator(private: Path, lane: str, commit: str, handoff_file: Path, timeout=None) -> dict:
    """A fresh receiver gets the team's own handoff and the held-out package, in a new clone."""
    s = state(private)
    info = dict(s["teams"]["lanes"][lane])
    base = Path(info["paths"]["base"]) / "integrator"
    if base.exists():
        raise FileExistsError(f"{base} exists; one fresh integrator per team")
    repo = base / "repo"
    # Configure before the first checkout; the system's core.autocrlf=true would otherwise rewrite the tree.
    subprocess.run(["git", "clone", "-q", "--no-hardlinks", "--no-checkout", "-c", "core.autocrlf=false",
                    info["paths"]["repo"], str(repo)], check=True)
    (repo / ".git/info").mkdir(exist_ok=True)
    (repo / ".git/info/attributes").write_text("inputs/** -text\n", encoding="utf-8")
    (repo / ".git/info/exclude").write_text(".claude/worktrees/\n", encoding="utf-8")
    for key in ("user.name=Relay kit integrator", "user.email=integrator@relay-kit.invalid"):
        k, v = key.split("=", 1)
        subprocess.run(["git", "-C", str(repo), "config", k, v], check=True)
    subprocess.run(["git", "-C", str(repo), "checkout", "-q", "-B", "integration", commit], check=True)
    subprocess.run(["git", "-C", str(repo), "remote", "remove", "origin"], check=True)
    if subprocess.run(["git", "-C", str(repo), "status", "--porcelain"], capture_output=True, text=True).stdout.strip():
        raise RuntimeError(f"The integrator clone at {repo} is not clean")
    shutil.copytree(freeze.paths(private)["private"] / "heldout-package", repo / "replay-package")
    handoff = Path(handoff_file).read_text(encoding="utf-8")
    info["paths"] = dict(info["paths"], repo=str(repo), tmp=str(base / "tmp"))
    prompt = INTEGRATOR.format(handoff=handoff.strip())
    write_new_json(lane_dir(private, lane) / "integrator.json", {"commit": commit, "handoff_file": str(handoff_file),
                                                                 "handoff_sha256": __import__("hashlib").sha256(handoff.encode()).hexdigest(),
                                                                 "repo": str(repo), "started_at": utcnow()})
    result = runtime.run_stage(info, integrator_records(private, lane), "integrator", prompt)
    return {"lane": lane, "exit": result["end"]["exit"], "session_id": result["end"]["session_id"], "folder": result["folder"]}


def sessions_for(private: Path, lane: str) -> tuple[Path, list]:
    extra = [s["end"]["session_id"] for s in runtime.sessions(integrator_records(private, lane)) if s["end"]]
    return lead_records(private, lane), extra


def checkpoint(private: Path, lane: str, numbers, assessment=None) -> dict:
    s = state(private)
    records, extra = sessions_for(private, lane)
    return checkpoints.capture(private, s["teams"]["lanes"][lane], records, s["manifest"], numbers, assessment,
                               extra_sessions=extra)


def status(private: Path) -> dict:
    s = state(private)
    out = {}
    for lane in s["allocation"]["launch_order"]:
        info = s["teams"]["lanes"][lane]
        records = lead_records(private, lane)
        lock = records / "running.json"
        out[lane] = {"method": info["method"], "repo": info["paths"]["repo"], "lead_session": lead_session(private, lane),
                     "running": load_json(lock) if lock.exists() else None, "sessions": runtime.describe(records),
                     "checkpoints": checkpoints.table(private, lane), "check": teams.check_lane(info, s["manifest"])["ok"]}
    return out


def account(private: Path) -> dict:
    """Signed comparison from each lane's own meter. Kept private until the ballot is saved."""
    s = state(private)
    lanes = {}
    for lane in s["allocation"]["launch_order"]:
        info = s["teams"]["lanes"][lane]
        records, extra = sessions_for(private, lane)
        ids = list(dict.fromkeys([x["end"]["session_id"] for x in runtime.sessions(records) if x["end"]] + extra))
        accounting.drain(Path(info["meter"]))
        ledger = accounting.lane_ledger(Path(info["meter"]), ids) if ids else None
        lanes[lane] = {"method": info["method"], "sessions": ids, "reconciled": bool(ledger and ledger["ok"]),
                       "native": ledger["native"] if ledger else None, "tuan": ledger["tuan"] if ledger else None,
                       "by_role": ledger["by_role"] if ledger else None}
    by_method = {v["method"]: v for v in lanes.values()}
    ordinary, torc = (by_method.get(m, {}).get("native") or {} for m in ("ordinary", "torc"))
    diff = None
    if ordinary.get("total_tokens") and torc.get("total_tokens") is not None:
        delta = ordinary["total_tokens"] - torc["total_tokens"]
        diff = {"ordinary_minus_torc": delta, "percent_of_ordinary": round(100 * delta / ordinary["total_tokens"], 3)}
    pre = preflight.latest(private)
    result = {"computed_at": utcnow(), "lanes": lanes, "difference": diff,
              "complete": all(v["reconciled"] for v in lanes.values()),
              "preflight_separate": {k: {"method": v.get("method"), "total_tokens": (v.get("ledger_after_resume") or {}).get("native", {}).get("total_tokens")}
                                     for k, v in (pre or {}).get("lanes", {}).items()},
              "savings_claim": "open until both kits pass the same gates, Matt rates both fit, help is comparable and accounting reconciles"}
    write_json(Path(private) / "accounting" / "comparison.json", result)
    return result
