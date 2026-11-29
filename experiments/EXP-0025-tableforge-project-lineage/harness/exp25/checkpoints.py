"""Immutable, resumable checkpoints for the twelve EXP-0025 milestones.

Capture is two-phase. Phase one gathers the machine evidence once and saves it as a pending
snapshot. Phase two derives the interval from the previous checkpoint's response set and writes
the final record exclusively. An interruption between the phases leaves the pending snapshot,
and the next run finishes from it, so nothing is gathered or counted twice.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

from . import accounting, runtime
from .bundle import verify_bundle
from .common import load_json, read_jsonl, utcnow, write_json, write_new_json

NAMES = {1: "concepts", 2: "architecture-and-backlog", 3: "proof-sheet", 4: "reward-exporter", 5: "room-themes",
         6: "reveal-storyboard", 7: "miniature-and-portraits", 8: "cost-comparison", 9: "first-complete-kit",
         10: "late-revision", 11: "fresh-integrator-replay", 12: "blind-review-and-accounting"}
ASSESSMENT_KEYS = {"gates_attempted", "gates_passed", "gates_failed", "incoming_decisions", "decisions_honored",
                   "decisions_lost", "repairs", "rework", "retries", "human_interventions", "human_minutes",
                   "open_work", "notes"}


class Interrupted(RuntimeError):
    """Raised by tests to simulate a crash between the two phases."""


def folder(private: Path, lane: str) -> Path:
    return Path(private) / "checkpoints" / lane


def finals(private: Path, lane: str) -> list:
    out = [load_json(p) for p in folder(private, lane).glob("seq-*.json") if not p.name.endswith(".pending.json")]
    return sorted(out, key=lambda r: r["sequence"])


def check_assessment(value: dict | None) -> dict:
    value = value or {}
    unknown = set(value) - ASSESSMENT_KEYS
    if unknown:
        raise ValueError("Unknown assessment fields: " + ", ".join(sorted(unknown)))
    return value


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True).stdout.strip()


def gather(lane: dict, records: Path, manifest: dict, extra_sessions=()) -> dict:
    """Machine evidence for one lane at this moment. The lane must be idle."""
    if (Path(records) / "running.json").exists():
        held = load_json(Path(records) / "running.json")
        if runtime.pid_alive(held["pid"]):
            raise runtime.LaneBusy(f"{lane['lane']} is running; checkpoint after the turn ends")
    repo = Path(lane["paths"]["repo"])
    sessions = runtime.sessions(records)
    ids = list(dict.fromkeys([s["end"]["session_id"] for s in sessions if s["end"]] + list(extra_sessions)))
    drained = accounting.drain(Path(lane["meter"]))
    ledger = accounting.lane_ledger(Path(lane["meter"]), ids) if ids else None
    calls = accounting.native_tree(ids)["calls"] if ids else {}
    snap = {
        "captured_at": utcnow(), "lane": lane["lane"],
        "repo": {"head": git(repo, "rev-parse", "HEAD"), "branch": git(repo, "branch", "--show-current"),
                 "refs": git(repo, "for-each-ref", "--format=%(refname) %(objectname)").splitlines(),
                 "worktrees": git(repo, "worktree", "list", "--porcelain").splitlines(),
                 "dirty": bool(git(repo, "status", "--porcelain", "--untracked-files=no"))},
        "inputs": verify_bundle(repo / "inputs", manifest),
        "sessions": [{"folder": Path(s["folder"]).name, "session_id": (s["end"] or {}).get("session_id"),
                      "exit": (s["end"] or {}).get("exit"), "ended_at": (s["end"] or {}).get("ended_at"),
                      "rate_based_estimate_usd": ((s["end"] or {}).get("result") or {}).get("total_cost_usd")}
                     for s in sessions],
        "ledger": {k: ledger[k] for k in ledger if k not in ("response_ids", "files")} if ledger else None,
        "files": ledger["files"] if ledger else [],
        "drain": drained,
        "calls": {mid: {k: c[k] for k in (*accounting.COUNTERS, "role", "model", "timestamp")} for mid, c in calls.items()},
    }
    torc = Path(lane["paths"]["torc"])
    if lane["method"] == "torc" and torc.is_dir():
        status = subprocess.run(["torc", "lineage", "status", "--state-dir", str(torc / "store"), "--lineage",
                                 "relay-review-kit", "--json"], capture_output=True, text=True)
        receipts = read_jsonl(torc / "receipts.jsonl")
        snap["torc"] = {"status_exit": status.returncode, "status": status.stdout[-4000:],
                        "receipts": len(receipts), "carries": [r for r in receipts if r.get("op") == "carry"]}
    return snap


def capture(private: Path, lane: dict, records: Path, manifest: dict, numbers, assessment=None, *,
            extra_sessions=(), interrupt_after_pending=False, gather_fn=gather) -> dict:
    numbers = sorted({int(n) for n in numbers})
    if not numbers or any(n not in NAMES for n in numbers):
        raise ValueError("Checkpoint numbers are 1 to 12")
    assessment = check_assessment(assessment)
    key = "-".join(f"{n:02d}" for n in numbers)
    base = folder(private, lane["lane"])
    base.mkdir(parents=True, exist_ok=True)
    for record in finals(private, lane["lane"]):
        if record["key"] == key:
            if assessment and record["assessment"] != assessment:
                raise ValueError("This checkpoint is recorded. Add a dated correction instead of replacing it.")
            return dict(record, already_recorded=True)
    pending = base / f"pending-{key}.json"
    if pending.is_file():
        snap, resumed = load_json(pending), True
    else:
        snap, resumed = gather_fn(lane, records, manifest, extra_sessions), False
        write_json(pending, snap)
        if interrupt_after_pending:
            raise Interrupted(str(pending))
    prior = finals(private, lane["lane"])
    previous = prior[-1] if prior else None
    seen = set(previous["cumulative_response_ids"]) if previous else set()
    calls = snap["calls"]
    interval = sorted(set(calls) - seen)
    lost = sorted(seen - set(calls))
    sequence = (previous["sequence"] if previous else 0) + 1
    estimates = [s["rate_based_estimate_usd"] for s in snap["sessions"] if s["rate_based_estimate_usd"] is not None]
    done = {s["folder"] for s in (previous or {}).get("snapshot", {}).get("sessions", [])}
    record = {
        "sequence": sequence, "key": key, "checkpoints": [{"number": n, "name": NAMES[n]} for n in numbers],
        "lane": lane["lane"], "recorded_at": utcnow(), "resumed_from_pending": resumed,
        "previous_sequence": previous["sequence"] if previous else None,
        "commit": snap["repo"]["head"], "previous_commit": previous["commit"] if previous else None,
        "interval": accounting.totals(calls, interval), "cumulative": accounting.totals(calls),
        "interval_response_ids": interval, "cumulative_response_ids": sorted(calls),
        "responses_missing_since_previous": lost,
        "costs": {"billed_usd": None, "billing_basis": "no per-call bill",
                  "rate_based_estimate_usd_cumulative": round(sum(estimates), 6) if estimates else None,
                  "rate_based_estimate_source": "Claude Code result.total_cost_usd per lead turn",
                  "sessions_in_interval": sorted(s["folder"] for s in snap["sessions"] if s["folder"] not in done)},
        "accounting_reconciled": bool(snap["ledger"] and snap["ledger"]["ok"]),
        "inputs_intact": snap["inputs"]["ok"], "assessment": assessment,
        "snapshot": {k: v for k, v in snap.items() if k != "calls"},
    }
    write_new_json(base / f"seq-{sequence:03d}-{key}.json", record)
    pending.unlink()
    return record


def correct(private: Path, lane: str, sequence: int, note: str, fields: dict | None = None) -> dict:
    """Append a dated correction; the original record stays as it was."""
    entry = {"corrected_at": utcnow(), "lane": lane, "sequence": sequence, "note": note, "fields": fields or {}}
    path = folder(private, lane) / "corrections.jsonl"
    from .common import append_jsonl
    append_jsonl(path, entry)
    return entry


def table(private: Path, lane: str) -> list:
    rows = []
    for r in finals(private, lane):
        a = r["assessment"]
        rows.append({"seq": r["sequence"], "checkpoints": r["key"], "commit": r["commit"][:10],
                     "gates": f"{len(a.get('gates_passed', []))}/{len(a.get('gates_attempted', []))}",
                     "interval_tokens": r["interval"]["total_tokens"], "cumulative_tokens": r["cumulative"]["total_tokens"],
                     "reconciled": r["accounting_reconciled"], "inputs_intact": r["inputs_intact"]})
    return rows
