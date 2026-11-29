#!/usr/bin/env python3
"""Reconcile per-run compute estimates against a pod's total session cost.

Each imported run carries a compute-only cost estimate (rate x generation seconds) from
emit_manifest.py. A rented pod also bills for startup and idle time, captured as the session
total by infra/runpod/stop.sh. This tool apportions that overhead across the session's runs by
generation time, producing an honest final cost per run (C03) and marking it no longer estimated.

Pure `reconcile()` is side-effect free and unit tested. `main()` reads run.json files for an
experiment and, with --apply, writes the reconciled cost back.

Usage:
    python scripts/reconcile_run_cost.py EXP-0017 --session-cost 3.20 --apply
    python scripts/reconcile_run_cost.py EXP-0017 --session-file /vol/runs/session-*.json
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]


def reconcile(run_costs: list[dict[str, Any]], session_cost_usd: float) -> list[dict[str, Any]]:
    """Apportion session overhead across runs by generation duration.

    run_costs: [{"run_id", "amount" (compute estimate or None), "duration_seconds" (or None)}]
    Returns per-run reconciled amounts that sum to session_cost_usd (within rounding).
    Overhead = session_cost - sum(compute estimates); shared out by duration weight. If no run
    has a duration, the overhead is split evenly.
    """
    compute_total = sum((r.get("amount") or 0.0) for r in run_costs)
    overhead = session_cost_usd - compute_total
    durations = [(r.get("duration_seconds") or 0.0) for r in run_costs]
    duration_total = sum(durations)
    n = len(run_costs)

    results: list[dict[str, Any]] = []
    for run, dur in zip(run_costs, durations):
        compute = run.get("amount") or 0.0
        if duration_total > 0:
            share = dur / duration_total
        elif n > 0:
            share = 1.0 / n
        else:
            share = 0.0
        reconciled = round(compute + overhead * share, 4)
        results.append(
            {
                "run_id": run.get("run_id"),
                "compute_estimate": round(compute, 4),
                "overhead_share": round(overhead * share, 4),
                "reconciled_amount": reconciled,
            }
        )
    return results


def _load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _write(path: Path, data: Any) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def find_runs(experiment_id: str) -> list[Path]:
    exp = experiment_id[-4:]
    return sorted((ROOT / "experiments").glob(f"{experiment_id}-*/runs/RUN-{exp}-*/run.json"))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment_id", help="EXP-####")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--session-cost", type=float, help="Total session cost in USD from stop.sh.")
    group.add_argument("--session-file", help="Path to a stop.sh session-*.json (reads session_cost_usd).")
    parser.add_argument("--apply", action="store_true", help="Write reconciled cost back into the run records.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if not re.fullmatch(r"EXP-\d{4}", args.experiment_id):
        raise SystemExit("experiment_id must match EXP-####")
    session_cost = args.session_cost
    if session_cost is None:
        session_cost = float(_load(Path(args.session_file))["session_cost_usd"])

    run_paths = find_runs(args.experiment_id)
    if not run_paths:
        raise SystemExit(f"No runs found for {args.experiment_id}. Import manifests first.")

    records = [(p, _load(p)) for p in run_paths]
    run_costs = [
        {
            "run_id": data["id"],
            "amount": data.get("cost", {}).get("amount"),
            "duration_seconds": data.get("timing", {}).get("duration_seconds"),
        }
        for _, data in records
    ]
    reconciled = reconcile(run_costs, session_cost)

    for (path, data), rec in zip(records, reconciled):
        print(f"{rec['run_id']}: compute ${rec['compute_estimate']} + overhead ${rec['overhead_share']} = ${rec['reconciled_amount']}")
        if args.apply:
            data["cost"]["amount"] = rec["reconciled_amount"]
            data["cost"]["estimated"] = False
            data["cost"]["basis"] = f"reconciled: compute + apportioned session overhead (session ${session_cost})"
            _write(path, data)
    print(f"Session total ${round(session_cost, 4)} across {len(reconciled)} runs" + (" (applied)" if args.apply else " (dry run; use --apply)"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
