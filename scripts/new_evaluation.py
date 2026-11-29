#!/usr/bin/env python3
"""Create an evaluation scaffold for one existing run and rubric."""

from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def write_json(path: Path, data: Any) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def find_run(run_id: str) -> Path:
    patterns = [
        f"experiments/*/runs/{run_id}/run.json",
        f"experiments/*/runs/{run_id}.json",
    ]
    matches = []
    for pattern in patterns:
        matches.extend(ROOT.glob(pattern))
    if len(matches) != 1:
        raise SystemExit(f"Expected one run for {run_id}, found {len(matches)}.")
    return matches[0]


def find_rubric(rubric_id: str) -> tuple[Path, dict[str, Any]]:
    for path in (ROOT / "rubrics").glob("*.json"):
        data = load_json(path)
        if data.get("id") == rubric_id:
            return path, data
    raise SystemExit(f"Unknown rubric: {rubric_id}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id", help="RUN-####-###")
    parser.add_argument("--rubric", default="RUBRIC-STILL-IMAGE")
    parser.add_argument("--evaluator-type", default="human", choices=["human", "advisory_ai", "automated_metric", "aire_observer"])
    parser.add_argument("--name", default="Matthew Newman")
    parser.add_argument("--provider")
    parser.add_argument("--model")
    parser.add_argument("--version")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if not re.fullmatch(r"RUN-\d{4}-\d{3}", args.run_id):
        raise SystemExit("run_id must match RUN-####-###")
    if args.evaluator_type == "aire_observer" and args.rubric != "RUBRIC-PROCESS-OBSERVATION":
        raise SystemExit("Aire observations must use RUBRIC-PROCESS-OBSERVATION.")
    run_path = find_run(args.run_id)
    run = load_json(run_path)
    experiment_id = run["experiment_id"]
    experiment_folder = next((ROOT / "experiments").glob(f"{experiment_id}-*"))
    evaluation_root = experiment_folder / "evaluations"
    existing = []
    for path in evaluation_root.glob(f"EVAL-{experiment_id[-4:]}-*.json"):
        match = re.fullmatch(rf"EVAL-{experiment_id[-4:]}-(\d{{3}})\.json", path.name)
        if match:
            existing.append(int(match.group(1)))
    sequence = max(existing, default=0) + 1
    evaluation_id = f"EVAL-{experiment_id[-4:]}-{sequence:03d}"

    _, rubric = find_rubric(args.rubric)
    record = load_json(ROOT / "templates" / "evaluation.template.json")
    record.update({
        "id": evaluation_id,
        "experiment_id": experiment_id,
        "run_id": args.run_id,
        "rubric_id": rubric["id"],
        "rubric_version": rubric["version"],
        "advisory_only": args.evaluator_type != "human",
        "created_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
    })
    record["evaluator"] = {
        "type": args.evaluator_type,
        "name": args.name,
        "provider": args.provider,
        "model": args.model,
        "version": args.version,
    }
    record["criteria"] = [
        {
            "criterion_id": item["id"],
            "score": None,
            "verdict": "unknown",
            "observations": [],
            "evidence_refs": [],
            "confidence": 0,
        }
        for item in rubric["criteria"]
    ]
    write_json(evaluation_root / f"{evaluation_id}.json", record)

    from build_index import main as build_index_main
    build_index_main()

    print(f"Created {(evaluation_root / f'{evaluation_id}.json').relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
