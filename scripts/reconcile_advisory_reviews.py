#!/usr/bin/env python3
"""Aggregate independent advisory evaluations for one run.

The output is another advisory evaluation. It never writes a human verdict,
promotes a technique, or advances a capability.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CONSENSUS_NAME = "Advisory cross-review consensus"


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def write_json(path: Path, data: dict[str, Any]) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def majority(values: list[str], fallback: str) -> tuple[str, float]:
    if not values:
        return fallback, 0.0
    value, count = Counter(values).most_common(1)[0]
    agreement = count / len(values)
    if count <= len(values) / 2:
        return fallback, agreement
    return value, agreement


def build_consensus(evaluations: list[dict[str, Any]], evaluation_id: str) -> dict[str, Any]:
    if len(evaluations) < 2:
        raise ValueError("At least two independent advisory evaluations are required.")

    run_ids = {item["run_id"] for item in evaluations}
    rubric_ids = {item["rubric_id"] for item in evaluations}
    if len(run_ids) != 1 or len(rubric_ids) != 1:
        raise ValueError("Consensus inputs must evaluate the same run and rubric.")
    reviewer_ids = {
        (
            item.get("evaluator", {}).get("name"),
            item.get("evaluator", {}).get("provider"),
            item.get("evaluator", {}).get("model"),
        )
        for item in evaluations
    }
    if len(reviewer_ids) != len(evaluations):
        raise ValueError("Consensus inputs must come from distinct advisory reviewers.")

    source_ids = [item["id"] for item in evaluations]
    criteria_ids = list(dict.fromkeys(
        criterion["criterion_id"]
        for evaluation in evaluations
        for criterion in evaluation.get("criteria", [])
    ))
    criteria: list[dict[str, Any]] = []
    for criterion_id in criteria_ids:
        source_criteria = [
            criterion
            for evaluation in evaluations
            for criterion in evaluation.get("criteria", [])
            if criterion.get("criterion_id") == criterion_id
        ]
        scores = [item["score"] for item in source_criteria if isinstance(item.get("score"), int)]
        verdicts = [item["verdict"] for item in source_criteria if item.get("verdict")]
        verdict, agreement = majority(verdicts, "partial" if scores else "unknown")
        confidences = [float(item.get("confidence", 0)) for item in source_criteria]
        evidence_refs = list(dict.fromkeys(
            ref for item in source_criteria for ref in item.get("evidence_refs", [])
        ))
        criteria.append({
            "criterion_id": criterion_id,
            "score": int(median(scores) + 0.5) if scores else None,
            "verdict": verdict,
            "observations": [
                f"Cross-review inputs {', '.join(source_ids)} reported verdicts {verdicts}"
                + (f" and scores {scores}." if scores else ".")
            ],
            "evidence_refs": evidence_refs,
            "confidence": round(mean(confidences) * agreement, 2) if confidences else 0,
        })

    recommendations = [item["overall"]["recommendation"] for item in evaluations]
    recommendation, overall_agreement = majority(recommendations, "inconclusive")
    overall_confidences = [float(item["overall"].get("confidence", 0)) for item in evaluations]
    blocking_failures = list(dict.fromkeys(
        failure
        for item in evaluations
        for failure in item.get("overall", {}).get("blocking_failures", [])
    ))
    source_evidence = list(dict.fromkeys(
        ref for item in evaluations for ref in item.get("source_evidence", [])
    ))
    first = evaluations[0]
    return {
        "record_type": "evaluation",
        "schema_version": "1.0.0",
        "id": evaluation_id,
        "experiment_id": first["experiment_id"],
        "run_id": first["run_id"],
        "rubric_id": first["rubric_id"],
        "rubric_version": first["rubric_version"],
        "evaluator": {
            "type": "advisory_ai",
            "name": CONSENSUS_NAME,
            "provider": "codex-team",
            "model": "deterministic review aggregation",
            "version": "1.0.0",
        },
        "advisory_only": True,
        "criteria": criteria,
        "overall": {
            "recommendation": recommendation,
            "confidence": round(mean(overall_confidences) * overall_agreement, 2),
            "summary": f"Aggregated independent advisory reviews {', '.join(source_ids)}. This is not a human verdict.",
            "blocking_failures": blocking_failures,
        },
        "limitations": [
            "Agreement among advisory reviewers does not replace human final authority.",
            "The aggregation preserves majority agreement and reports ties as inconclusive.",
        ],
        "source_evidence": source_evidence,
        "created_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id", help="RUN-####-###")
    parser.add_argument("--rubric", default="RUBRIC-STILL-IMAGE")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--supersede", action="store_true", help="Write a new consensus after additional source reviews.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if not re.fullmatch(r"RUN-\d{4}-\d{3}", args.run_id):
        raise SystemExit("run_id must match RUN-####-###")
    experiment_id = f"EXP-{args.run_id.split('-')[1]}"
    experiment_folder = next(ROOT.glob(f"experiments/{experiment_id}-*"), None)
    if experiment_folder is None:
        raise SystemExit(f"Unknown experiment: {experiment_id}")
    evaluation_root = experiment_folder / "evaluations"
    candidates = []
    existing_numbers = []
    existing_consensus = []
    for path in sorted(evaluation_root.glob(f"EVAL-{experiment_id[-4:]}-*.json")):
        match = re.fullmatch(rf"EVAL-{experiment_id[-4:]}-(\d{{3}})\.json", path.name)
        if match:
            existing_numbers.append(int(match.group(1)))
        data = load_json(path)
        if (
            data.get("run_id") == args.run_id
            and data.get("rubric_id") == args.rubric
            and data.get("evaluator", {}).get("name") == CONSENSUS_NAME
        ):
            existing_consensus.append(data.get("id"))
        if (
            data.get("run_id") == args.run_id
            and data.get("rubric_id") == args.rubric
            and data.get("evaluator", {}).get("type") == "advisory_ai"
            and data.get("advisory_only") is True
            and data.get("evaluator", {}).get("name") != CONSENSUS_NAME
        ):
            candidates.append(data)
    if existing_consensus and not args.supersede:
        raise SystemExit(
            f"Consensus already exists for {args.run_id}: {', '.join(existing_consensus)}. "
            "Use --supersede only after adding independent source reviews."
        )
    evaluation_id = f"EVAL-{experiment_id[-4:]}-{max(existing_numbers, default=0) + 1:03d}"
    try:
        record = build_consensus(candidates, evaluation_id)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    if args.dry_run:
        print(json.dumps(record, indent=2, ensure_ascii=False))
        return 0
    output = evaluation_root / f"{evaluation_id}.json"
    write_json(output, record)
    from build_index import main as build_index_main
    build_index_main()
    print(f"Created {output.relative_to(ROOT)} from {len(candidates)} advisory reviews")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
