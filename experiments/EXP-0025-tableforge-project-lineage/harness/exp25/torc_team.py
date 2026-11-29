"""Keep one TORC project lineage and derive verified capsules for receivers.

Usage (run with the Python on PATH):
  python torc_team.py init   --state-file STATE.json
  python torc_team.py update --state-file STATE.json [--resolutions-file R.json] [--evidence-ref REF ...]
  python torc_team.py carry  --receiver NAME --out CAPSULE.json [--budget CHARS]
  python torc_team.py status
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STORE = HERE / "store"
LINEAGE = "relay-review-kit"
KEYS = ("identity", "self_model", "goals", "commitments", "constraints", "open_work", "uncertainties",
        "artifact_refs", "memory_refs")


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def substrate(substrate_id, label, limit):
    return {"schema_version": 1, "substrate_id": substrate_id, "label": label, "adapter": "manual",
            "capabilities": ["repository_read", "repository_write", "verification_execute"],
            "policy_labels": ["local-workspace"], "context_budget": {"unit": "characters", "limit": limit * 2,
                                                                     "carry_limit": limit},
            "task_affinities": ["implementation"]}


def torc(*args):
    result = subprocess.run(["torc", *args, "--json"], capture_output=True, text=True, encoding="utf-8")
    try:
        value = json.loads(result.stdout)
    except ValueError:
        value = {"ok": False, "detail": result.stderr.strip()[:2000]}
    if result.returncode or not value.get("ok", False):
        sys.exit("torc " + " ".join(args[:2]) + " failed: " + json.dumps(value)[:2000])
    return value


def receipt(entry):
    with (HERE / "receipts.jsonl").open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(dict(entry, at=now()), ensure_ascii=False, sort_keys=True) + "\n")


def checked_state(path):
    state = json.loads(Path(path).read_text(encoding="utf-8"))
    missing = [k for k in KEYS if k not in state]
    if missing:
        sys.exit("The state file needs these keys: " + ", ".join(missing) + ". See README.md.")
    return path


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("init")
    s.add_argument("--state-file", required=True)
    s = sub.add_parser("update")
    s.add_argument("--state-file", required=True)
    s.add_argument("--resolutions-file")
    s.add_argument("--evidence-ref", action="append", default=[])
    s = sub.add_parser("carry")
    s.add_argument("--receiver", required=True)
    s.add_argument("--out", required=True)
    s.add_argument("--budget", type=int, default=24000)
    sub.add_parser("status")
    args = p.parse_args(argv)
    common = ["--state-dir", str(STORE), "--lineage", LINEAGE]
    lead = HERE / "substrates" / "lead.json"
    if args.cmd == "init":
        if (HERE / "activation.json").exists():
            sys.exit("The lineage already exists. Use update.")
        lead.parent.mkdir(exist_ok=True)
        lead.write_text(json.dumps(substrate("lead", "Project lead", 24000), indent=2), encoding="utf-8")
        made = torc("lineage", "create", *common, "--state-file", checked_state(args.state_file), "--substrate-file", str(lead))
        (HERE / "activation.json").write_text(json.dumps(made, indent=2), encoding="utf-8")
        receipt({"op": "init", "revision_id": made["revision_id"], "state_sha256": hashlib.sha256(Path(args.state_file).read_bytes()).hexdigest()})
        print(json.dumps(made, indent=2))
    elif args.cmd == "update":
        activation = json.loads((HERE / "activation.json").read_text(encoding="utf-8"))["activation_id"]
        extra = ["--resolutions-file", args.resolutions_file] if args.resolutions_file else []
        for ref in args.evidence_ref:
            extra += ["--evidence-ref", ref]
        made = torc("lineage", "checkpoint", *common, "--activation", activation, "--state-file",
                    checked_state(args.state_file), *extra)
        receipt({"op": "update", "revision_id": made["revision_id"], "unaccounted": made.get("boundary", {}).get("unaccounted", []),
                 "state_sha256": hashlib.sha256(Path(args.state_file).read_bytes()).hexdigest()})
        print(json.dumps(made, indent=2))
    elif args.cmd == "carry":
        name = "".join(c if c.isalnum() or c in "-_" else "-" for c in args.receiver)[:60] or "receiver"
        target = HERE / "substrates" / f"{name}.json"
        target.parent.mkdir(exist_ok=True)
        target.write_text(json.dumps(substrate(name, args.receiver, args.budget), indent=2), encoding="utf-8")
        carried = torc("lineage", "carry", *common, "--substrate-file", str(target), "--budget-cap", str(args.budget))
        projection = carried["projection"]
        record = projection["integrity"]["canonical_payload_sha256"]
        checked = torc("projection", "capsule", "--state-dir", str(STORE), "--projection", projection["projection_id"],
                       "--record-sha256", record)
        if checked.get("trusted") is not True:
            sys.exit("The capsule was not trusted; nothing was written.")
        data = (json.dumps(checked["capsule"], ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(data)
        entry = {"op": "carry", "receiver": args.receiver, "projection_id": projection["projection_id"],
                 "record_sha256": record, "source_revision_id": carried["source_revision_id"], "trusted": True,
                 "capsule_sha256": hashlib.sha256(data).hexdigest(), "capsule_bytes": len(data), "out": str(out.resolve())}
        receipt(entry)
        print(json.dumps(entry, indent=2))
    else:
        print(json.dumps(torc("lineage", "status", *common), indent=2))


if __name__ == "__main__":
    main()
