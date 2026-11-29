"""Reconcile native Claude transcripts, parent and child, against a private Tuan ledger.

A provider response is identified by its Anthropic ``message.id``. It is counted once no matter
how many transcript lines or files repeat it, so an inherited or resumed history adds nothing,
while every new call counts the input the provider reports for it, cache reads included.
"""
from __future__ import annotations

import json
import sqlite3
import subprocess
from pathlib import Path

from .runtime import projects_root, transcript_files

FIELDS = (("input_tokens", "input_tokens"), ("cache_creation_input_tokens", "cache_write_tokens"),
          ("cache_read_input_tokens", "cache_read_tokens"), ("output_tokens", "output_tokens"))
COUNTERS = tuple(native for native, _ in FIELDS)


def native_calls(path: Path) -> tuple[dict, list]:
    """Responses in one transcript file, keyed by message id, with any counter conflicts."""
    calls, conflicts = {}, []
    for line in Path(path).read_bytes().splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if not isinstance(row, dict) or row.get("type") != "assistant":
            continue
        message = row.get("message") if isinstance(row.get("message"), dict) else {}
        if row.get("isApiErrorMessage") is True or message.get("model") == "<synthetic>":
            continue
        mid, usage = message.get("id"), message.get("usage")
        if not isinstance(mid, str) or not isinstance(usage, dict):
            continue
        entry = {k: int(usage.get(k) or 0) for k in COUNTERS}
        entry.update(model=message.get("model"), session_id=row.get("sessionId"), agent_id=row.get("agentId"),
                     timestamp=row.get("timestamp"), file=Path(path).name)
        if mid in calls:
            if any(calls[mid][k] != entry[k] for k in COUNTERS):
                conflicts.append(mid)
            continue
        calls[mid] = entry
    return calls, conflicts


def native_tree(session_ids, root: Path | None = None) -> dict:
    """Union of parent and child responses for the given sessions, each counted once.

    Parent files are read first, so a response a child inherited (a fork copies the parent's
    in-flight response, sometimes with counters taken before the stream ended) keeps the parent's
    final counters. Such a disagreement is reported as inherited, not as a conflict.
    """
    calls, conflicts, inherited, files, repeated = {}, [], [], [], 0
    for sid in session_ids:
        found = transcript_files(sid, root or projects_root())
        for role, paths in (("parent", found["parent"]), ("child", found["children"])):
            for path in paths:
                got, bad = native_calls(path)
                conflicts += bad
                files.append({"role": role, "path": str(path), "bytes": path.stat().st_size, "responses": len(got)})
                for mid, entry in got.items():
                    if mid in calls:
                        repeated += 1
                        if any(calls[mid][k] != entry[k] for k in COUNTERS):
                            (inherited if calls[mid]["role"] == "parent" and role == "child" else conflicts).append(mid)
                        continue
                    calls[mid] = dict(entry, role=role)
    return {"calls": calls, "conflicts": sorted(set(conflicts)), "inherited_copy_disagreements": sorted(set(inherited)),
            "files": files, "repeated_across_files": repeated}


def tuan_calls(store: Path, session_ids) -> dict:
    """Usage records in a Tuan ledger for the given native sessions, keyed by call id."""
    db = sqlite3.connect((Path(store) / "ledger.sqlite").resolve().as_uri() + "?mode=ro", uri=True)
    try:
        marks = ",".join("?" for _ in session_ids) or "''"
        rows = [json.loads(r[0]) for r in db.execute(
            "select data from records where json_extract(data,'$.record_type')='usage' "
            f"and json_extract(data,'$.identity.session_id') in ({marks})", list(session_ids))]
        acquisitions = db.execute(
            "select count(*) from records where json_extract(data,'$.record_type')='acquisition' "
            f"and json_extract(data,'$.identity.session_id') in ({marks})", list(session_ids)).fetchone()[0]
    finally:
        db.close()
    calls, conflicts, inherited, raw = {}, [], [], 0
    # Parent representations first, as Tuan's accounting@2 gives the parent copy ownership.
    rows.sort(key=lambda r: (r["identity"].get("agent_id") is not None, r["record_id"]))
    for row in rows:
        payload = row["payload"]
        if payload.get("counter_kind") != "delta":
            continue
        raw += 1
        entry = {native: int(payload.get(field) or 0) for native, field in FIELDS}
        entry.update(agent_id=row["identity"].get("agent_id"), session_id=row["identity"].get("session_id"),
                     record_id=row["record_id"])
        mid = payload["call_id"]
        if mid in calls:
            if any(calls[mid][k] != entry[k] for k in COUNTERS):
                parent_first = calls[mid]["agent_id"] is None and entry["agent_id"] is not None
                (inherited if parent_first else conflicts).append(mid)
            continue
        calls[mid] = entry
    return {"calls": calls, "conflicts": sorted(set(conflicts)), "inherited_copy_disagreements": sorted(set(inherited)),
            "raw_usage_records": raw, "acquisitions": acquisitions}


def totals(calls: dict, ids=None) -> dict:
    ids = list(calls) if ids is None else list(ids)
    sums = {k: sum(calls[i][k] for i in ids) for k in COUNTERS}
    sums["total_input_tokens"] = sums["input_tokens"] + sums["cache_creation_input_tokens"] + sums["cache_read_input_tokens"]
    sums["total_tokens"] = sums["total_input_tokens"] + sums["output_tokens"]
    sums["responses"] = len(ids)
    return sums


def reconcile(native: dict, tuan: dict) -> dict:
    n, t = native["calls"], tuan["calls"]
    missing, extra = sorted(set(n) - set(t)), sorted(set(t) - set(n))
    mismatched = sorted(i for i in set(n) & set(t) if any(n[i][k] != t[i][k] for k in COUNTERS))
    by_role = {role: totals(n, {i for i, e in n.items() if e["role"] == role}) for role in ("parent", "child")}
    models = sorted({e["model"] for e in n.values() if e.get("model")})
    ok = not (missing or extra or mismatched or native["conflicts"] or tuan["conflicts"]) and bool(n)
    return {"ok": ok, "native": totals(n), "tuan": totals(t), "by_role": by_role, "models": models,
            "missing_in_tuan": missing, "extra_in_tuan": extra, "counter_mismatch": mismatched,
            "native_conflicts": native["conflicts"], "tuan_conflicts": tuan["conflicts"],
            "inherited_copy_disagreements": sorted(set(native["inherited_copy_disagreements"]) | set(tuan["inherited_copy_disagreements"])),
            "repeated_across_files": native["repeated_across_files"], "tuan_raw_usage_records": tuan["raw_usage_records"],
            "tuan_acquisitions": tuan["acquisitions"], "files": native["files"], "response_ids": sorted(n)}


def drain(store: Path) -> dict:
    result = subprocess.run(["tuan", "drain", "--store", str(store)], capture_output=True, text=True)
    return {"exit": result.returncode, "stdout": result.stdout[-2000:], "stderr": result.stderr[-1000:]}


def recover(store: Path, session_id: str, cwd: Path, root: Path | None = None) -> list:
    """Re-run Tuan acquisition for a session and its children, as a missed hook would have.

    Acquisition is idempotent per byte range, so a repeat adds nothing; the receipts say so.
    """
    found = transcript_files(session_id, root or projects_root())
    receipts = []
    for parent in found["parent"]:
        payloads = [{"session_id": session_id, "transcript_path": str(parent), "cwd": str(cwd), "hook_event_name": "Stop"}]
        for child in parent.with_suffix("").glob("subagents/agent-*.jsonl"):
            payloads.append({"session_id": session_id, "transcript_path": str(parent), "cwd": str(cwd),
                             "hook_event_name": "SubagentStop", "agent_id": child.stem.removeprefix("agent-"),
                             "agent_transcript_path": str(child)})
        for payload in payloads:
            result = subprocess.run(["tuan", "acquire", "--tool", "claude", "--store", str(store), "--byte-limit", "67108864",
                                     "--deadline-ms", "60000", "--lock-wait-ms", "10000"],
                                    input=json.dumps(payload), capture_output=True, text=True)
            receipts.append({"event": payload["hook_event_name"], "agent_id": payload.get("agent_id"),
                             "exit": result.returncode, "stdout": result.stdout[-1500:]})
    return receipts


def lane_ledger(store: Path, session_ids, root: Path | None = None) -> dict:
    return reconcile(native_tree(session_ids, root), tuan_calls(store, session_ids))
