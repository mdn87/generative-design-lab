#!/usr/bin/env python3
"""Create a planned run record and evidence folder for an experiment."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def write_json(path: Path, data: Any) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def find_experiment(experiment_id: str) -> Path:
    matches = list((ROOT / "experiments").glob(f"{experiment_id}-*/experiment.json"))
    if len(matches) != 1:
        raise SystemExit(f"Expected one experiment for {experiment_id}, found {len(matches)}.")
    return matches[0]


def validate_changed_variable(sequence: int, changed_variable: str) -> None:
    """Reject an invalid later-run scaffold before creating any files."""
    if sequence > 1 and changed_variable == "initial_conditions":
        raise SystemExit("Runs after the first must name the changed variable.")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment_id", help="EXP-####")
    parser.add_argument("--source-system", default="manual", choices=["manual", "fusionai", "comfyui", "hosted_service", "local_script", "other"])
    parser.add_argument("--provider", default="manual")
    parser.add_argument("--model", default="none")
    parser.add_argument("--model-revision")
    parser.add_argument("--deployment", default="manual", choices=["local", "rental_gpu", "hosted_api", "desktop_app", "manual", "other"])
    parser.add_argument("--workflow", default="Replace with workflow")
    parser.add_argument("--workflow-version")
    parser.add_argument("--changed-variable", default="initial_conditions")
    parser.add_argument("--changed-from")
    parser.add_argument("--changed-to", default="baseline")
    parser.add_argument("--reason", default="")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if not re.fullmatch(r"EXP-\d{4}", args.experiment_id):
        raise SystemExit("experiment_id must match EXP-####")

    experiment_path = find_experiment(args.experiment_id)
    experiment_folder = experiment_path.parent
    run_root = experiment_folder / "runs"
    existing = []
    for path in run_root.glob(f"RUN-{args.experiment_id[-4:]}-*/run.json"):
        match = re.fullmatch(rf"RUN-{args.experiment_id[-4:]}-(\d{{3}})", path.parent.name)
        if match:
            existing.append(int(match.group(1)))
    sequence = max(existing, default=0) + 1
    run_id = f"RUN-{args.experiment_id[-4:]}-{sequence:03d}"
    validate_changed_variable(sequence, args.changed_variable)

    folder = run_root / run_id
    folder.mkdir(parents=True)
    (folder / "native").mkdir()
    (folder / "output").mkdir()
    (folder / "native" / ".gitkeep").write_text("", encoding="utf-8")
    (folder / "output" / ".gitkeep").write_text("", encoding="utf-8")
    prompt_path = folder / "prompt.txt"
    prompt_path.write_text("", encoding="utf-8")

    record = load_json(ROOT / "templates" / "run.template.json")
    record.update({
        "id": run_id,
        "experiment_id": args.experiment_id,
        "iteration": sequence,
        "source_system": args.source_system,
    })
    record["generator"].update({
        "provider": args.provider,
        "model": args.model,
        "model_revision": args.model_revision,
        "deployment": args.deployment,
    })
    record["workflow"].update({
        "name": args.workflow,
        "version": args.workflow_version,
    })
    record["prompt_evidence"].update({
        "prompt_path": f"{folder.relative_to(ROOT).as_posix()}/prompt.txt",
    })
    record["changed_variable"] = {
        "name": args.changed_variable,
        "from": args.changed_from,
        "to": args.changed_to,
        "reason": args.reason,
    }
    write_json(folder / "run.json", record)

    from build_index import main as build_index_main
    build_index_main()

    print(f"Created {folder.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
