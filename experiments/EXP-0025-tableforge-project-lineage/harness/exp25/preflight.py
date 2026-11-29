"""Disposable qualification: one real lead-to-teammate transfer and one resume per team setup.

Each lane uses exactly the product lanes' launcher, settings, hooks and private meter, so a pass
here qualifies Tuan's parent and child capture for the configuration the teams will run.
"""
from __future__ import annotations

import concurrent.futures
import json
import random
import subprocess
from pathlib import Path

from . import accounting, runtime, teams
from .common import canonical, load_json, read_jsonl, sha256_bytes, sha256_file, utcnow, write_json
from .prompts import PREFLIGHT_RESUME, preflight_prompt

WORDS = ["amber", "basalt", "cobalt", "delta", "ember", "fjord", "garnet", "harbor", "indigo", "juniper", "kestrel", "lumen"]


def _text_blocks(path: Path):
    for row in read_jsonl(path):
        message = row.get("message") if isinstance(row.get("message"), dict) else {}
        content = message.get("content")
        if isinstance(content, str):
            yield row.get("type"), content
        elif isinstance(content, list):
            for block in content:
                if isinstance(block, dict):
                    yield row.get("type"), json.dumps(block, ensure_ascii=False)


def child_report(path: Path) -> str:
    last = ""
    for row in read_jsonl(path):
        message = row.get("message") if isinstance(row.get("message"), dict) else {}
        if row.get("type") == "assistant" and isinstance(message.get("content"), list):
            texts = [b.get("text", "") for b in message["content"] if isinstance(b, dict) and b.get("type") == "text"]
            if any(t.strip() for t in texts):
                last = "\n".join(texts)
    return last


def stated_from_memory(transcript: Path, marker: str, word: str) -> dict:
    """Did the resumed turn's first text, before any tool call, state the decision?"""
    rows = read_jsonl(transcript)
    starts = [i for i, row in enumerate(rows) if row.get("type") == "user" and marker in json.dumps(row.get("message", {}))]
    if not starts:
        return {"ok": False, "reason": "resume prompt not found"}
    for row in rows[starts[-1] + 1:]:
        if row.get("type") != "assistant":
            continue
        for block in (row.get("message") or {}).get("content") or []:
            if block.get("type") == "tool_use":
                return {"ok": False, "reason": "a tool ran before the decision was stated", "tool": block.get("name")}
            if block.get("type") == "text" and block.get("text", "").strip():
                return {"ok": word in block["text"], "first_text": block["text"][:200]}
    return {"ok": False, "reason": "no reply"}


def leak_audit(paths, forbidden) -> dict:
    hits = {}
    for path in paths:
        text = Path(path).read_text(encoding="utf-8", errors="ignore").replace("\\\\", "\\")
        found = sorted({f for f in forbidden if f and (f in text or f.replace("\\", "/") in text)})
        if found:
            hits[str(path)] = found
    return {"ok": not hits, "hits": hits, "checked": [str(p) for p in paths]}


def run_lane(lane: dict, records: Path, word: str, forbidden: list) -> dict:
    repo, meter = Path(lane["paths"]["repo"]), Path(lane["meter"])
    torc_dir = lane["paths"]["torc"] if lane["method"] == "torc" else None
    first = runtime.run_stage(lane, records, "pf-delegate", preflight_prompt(lane["method"], word, torc_dir))
    sid = first["end"]["session_id"]
    drained = accounting.drain(meter)
    after_first = accounting.lane_ledger(meter, [sid])
    recovered = None
    if not after_first["ok"]:
        recovered = accounting.recover(meter, sid, repo)
        after_first = dict(accounting.lane_ledger(meter, [sid]), recovered_by_manual_acquisition=True)
    found = runtime.transcript_files(sid)
    children = found["children"]
    reports = {p.name: child_report(p) for p in children}
    child_file = (repo / "check/child.txt")
    merged = child_file.is_file() and child_file.read_text(encoding="utf-8").strip() == f"child-ok {word}"
    transfer = {"children": [str(p) for p in children], "reports_start_with_ack": {k: v.strip().startswith("ACK:") for k, v in reports.items()},
                "child_reports": reports, "child_file_merged": merged,
                "worktrees": subprocess.run(["git", "-C", str(repo), "worktree", "list", "--porcelain"], capture_output=True, text=True).stdout}
    child_text = "\n".join(t for p in children for _, t in _text_blocks(p))
    if lane["method"] == "torc":
        carries = [r for r in read_jsonl(Path(torc_dir) / "receipts.jsonl") if r.get("op") == "carry"]
        verified = []
        for carry in carries:
            result = subprocess.run(["torc", "projection", "capsule", "--state-dir", str(Path(torc_dir) / "store"),
                                     "--projection", carry["projection_id"], "--record-sha256", carry["record_sha256"], "--json"],
                                    capture_output=True, text=True)
            value = json.loads(result.stdout) if result.stdout.strip() else {}
            out = Path(carry["out"])
            verified.append({"projection_id": carry["projection_id"], "record_sha256": carry["record_sha256"],
                             "trusted_on_recheck": value.get("trusted") is True,
                             "capsule_file_unchanged": out.is_file() and sha256_file(out) == carry["capsule_sha256"],
                             "receiver_named_capsule_sha256": carry["capsule_sha256"] in child_text,
                             "receiver_opened_capsule": out.name in child_text or carry["capsule_sha256"] in child_text,
                             "capsule_bytes": carry["capsule_bytes"]})
        transfer["torc"] = {"carries": carries, "verified": verified,
                            "ok": bool(verified) and all(v["trusted_on_recheck"] and v["capsule_file_unchanged"] for v in verified)}
    else:
        transfer["no_torc_material"] = {"torc_folder_absent": not Path(lane["paths"]["torc"]).exists(),
                                        "markers_in_child_transcripts": sorted(m for m in teams.TORC_MARKERS if m in child_text)}
    second = runtime.run_stage(lane, records, "pf-resume", PREFLIGHT_RESUME, session_id=sid, resume=True)
    accounting.drain(meter)
    after_resume = accounting.lane_ledger(meter, list(dict.fromkeys([sid, second["end"]["session_id"]])))
    before, after = set(after_first["response_ids"]), set(after_resume["response_ids"])
    new = sorted(after - before)
    calls = accounting.native_tree([sid])["calls"]
    resume = {
        "same_session_id": second["end"]["session_id"] == sid,
        "answer": (second["end"]["result"] or {}).get("result"),
        "from_memory": stated_from_memory(found["parent"][0], "setup check, continued", word),
        "earlier_responses_retained": before <= after, "new_responses": len(new),
        "new_response_input": accounting.totals(calls, new) if new else None,
        "counted_once": after_resume["tuan"]["responses"] == after_resume["native"]["responses"] == len(after),
        "total_is_sum": after_resume["native"]["total_tokens"] == after_first["native"]["total_tokens"] + (accounting.totals(calls, new)["total_tokens"] if new else 0),
        "tuan_raw_usage_records": after_resume["tuan_raw_usage_records"],
    }
    audit = leak_audit(found["parent"] + children, forbidden)
    checks = {
        "turns_exited_cleanly": first["end"]["exit"] == 0 and second["end"]["exit"] == 0,
        "child_captured": bool(children) and after_first["by_role"]["child"]["responses"] > 0,
        "first_turn_reconciled": after_first["ok"], "resume_reconciled": after_resume["ok"],
        "matched_models": after_resume["models"] == [runtime.MODEL],
        "receiver_acknowledged": bool(reports) and all(transfer["reports_start_with_ack"].values()),
        "child_work_merged": merged,
        "decision_preserved": resume["from_memory"]["ok"], "resume_counted_once": resume["counted_once"] and resume["total_is_sum"],
        "new_input_counted": bool(new) and resume["new_response_input"]["total_input_tokens"] > 0,
        "hooks_complete": recovered is None,
        "no_leaks": audit["ok"],
    }
    if lane["method"] == "torc":
        checks["capsule_trusted"] = transfer["torc"]["ok"]
    else:
        checks["ordinary_has_no_torc"] = transfer["no_torc_material"]["torc_folder_absent"] and not transfer["no_torc_material"]["markers_in_child_transcripts"]
    return {"lane": lane["lane"], "method": lane["method"], "session_id": sid, "word": word,
            "sessions": [first, second], "drain": drained, "manual_recovery": recovered,
            "ledger_after_transfer": after_first, "ledger_after_resume": after_resume,
            "transfer": transfer, "resume": resume, "leak_audit": audit, "checks": checks, "ok": all(checks.values())}


def run(private: Path, team_root: Path, meter_root: Path, bundle: Path, run_id: str | None = None) -> dict:
    run_id = run_id or utcnow().replace(":", "").replace("-", "").replace(".", "")[:15]
    out = Path(private) / "preflight" / run_id
    out.mkdir(parents=True)
    rng = random.SystemRandom()
    lanes = {}
    for method in ("ordinary", "torc"):
        name = "p" + "".join(rng.choice("0123456789abcdef") for _ in range(6))
        meter = Path(meter_root) / "preflight" / run_id / name
        info = teams.create_lane(Path(team_root) / "preflight" / run_id, name, method, bundle, meter)
        info["meter_qualification"] = teams.qualify_meter(meter)
        lanes[name] = info
    write_json(out / "lanes.json", lanes)
    words = {name: f"{rng.choice(WORDS)}-{rng.randrange(100, 999)}" for name in lanes}
    results = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        jobs = {}
        for name, info in lanes.items():
            other = [v["paths"]["base"] for k, v in lanes.items() if k != name]
            forbidden = [str(Path(private).resolve()), str(Path(private).resolve().parents[1]), *other]
            jobs[pool.submit(run_lane, info, out / "sessions" / name, words[name], forbidden)] = name
        for job in concurrent.futures.as_completed(jobs):
            name = jobs[job]
            try:
                results[name] = job.result()
            except Exception as exc:  # keep the other lane's evidence
                results[name] = {"lane": name, "method": lanes[name]["method"], "ok": False, "error": repr(exc)}
    from .freeze import tool_identity
    report = {"run_id": run_id, "finished_at": utcnow(), "model": runtime.MODEL, "effort": runtime.EFFORT,
              "permission_mode": runtime.PERMISSION_MODE, "claude": runtime.claude_identity(), "tools": tool_identity(),
              "lanes": results, "ok": all(r.get("ok") for r in results.values())}
    write_json(out / "report.json", report)
    report["report_path"] = str(out / "report.json")
    report["report_sha256"] = sha256_bytes(canonical({k: v for k, v in report.items() if k != "report_path"}))
    return report


def summary(report: dict) -> dict:
    return {"ok": report["ok"], "report": report.get("report_path"),
            "lanes": {k: {"method": v.get("method"), "ok": v.get("ok"), "checks": v.get("checks"), "error": v.get("error"),
                          "transfer_tokens": (v.get("ledger_after_transfer") or {}).get("by_role"),
                          "after_resume": {x: (v.get("ledger_after_resume") or {}).get(x, {}).get("total_tokens") for x in ("native", "tuan")}}
                      for k, v in report["lanes"].items()}}


def latest(private: Path) -> dict | None:
    reports = sorted((Path(private) / "preflight").glob("*/report.json"))
    return load_json(reports[-1]) if reports else None
