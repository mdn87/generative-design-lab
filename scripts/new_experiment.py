#!/usr/bin/env python3
"""Create a new experiment folder from the seed template."""

from __future__ import annotations

import argparse
import json
import re
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def write_json(path: Path, data: Any) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    if not slug:
        raise ValueError("Title does not contain usable letters or numbers.")
    return slug


def next_experiment_id() -> str:
    numbers = []
    for path in ROOT.glob("experiments/EXP-????-*/experiment.json"):
        match = re.match(r"EXP-(\d{4})-", path.parent.name)
        if match:
            numbers.append(int(match.group(1)))
    return f"EXP-{max(numbers, default=0) + 1:04d}"


def capability_exists(capability_id: str) -> bool:
    return any((ROOT / "capabilities").glob(f"{capability_id}-*/capability.json"))


def style_direction_exists(direction_id: str) -> bool:
    return any((ROOT / "style-directions").glob(f"{direction_id}-*/style-direction.json"))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("title", help="Experiment title.")
    parser.add_argument("--slug", help="Folder slug. Generated from title by default.")
    parser.add_argument("--owner", default="Matthew Newman")
    parser.add_argument("--capability", action="append", default=[], help="Linked CAP-#### id. Repeat as needed.")
    parser.add_argument("--style-direction", action="append", default=[], help="Linked SD-#### id. Repeat as needed.")
    parser.add_argument("--benchmark", help="Optional BM-#### id.")
    parser.add_argument("--question", default="What decision should this experiment answer?")
    parser.add_argument("--problem", default="Describe the real design problem.")
    parser.add_argument("--deliverable", default="Describe the intended production artifact or decision.")
    parser.add_argument("--hypothesis", default="State the expected outcome and why.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    for capability_id in args.capability:
        if not re.fullmatch(r"CAP-\d{4}", capability_id) or not capability_exists(capability_id):
            raise SystemExit(f"Unknown capability: {capability_id}")
    for direction_id in args.style_direction:
        if not re.fullmatch(r"SD-\d{4}", direction_id) or not style_direction_exists(direction_id):
            raise SystemExit(f"Unknown style direction: {direction_id}")
    if args.benchmark and not any((ROOT / "benchmarks").glob(f"{args.benchmark}-*/benchmark.json")):
        raise SystemExit(f"Unknown benchmark: {args.benchmark}")

    experiment_id = next_experiment_id()
    slug = args.slug or slugify(args.title)
    folder = ROOT / "experiments" / f"{experiment_id}-{slug}"
    if folder.exists():
        raise SystemExit(f"Folder already exists: {folder}")

    for sub in ["runs", "evaluations", "assets/input", "assets/reference", "assets/output"]:
        directory = folder / sub
        directory.mkdir(parents=True, exist_ok=True)
        (directory / ".gitkeep").write_text("", encoding="utf-8")

    today = date.today().isoformat()
    record = load_json(ROOT / "templates" / "experiment.template.json")
    record.update({
        "id": experiment_id,
        "title": args.title,
        "slug": slug,
        "owner": args.owner,
        "created_at": today,
        "updated_at": today,
        "question": args.question,
        "design_problem": args.problem,
        "intended_deliverable": args.deliverable,
        "hypothesis": args.hypothesis,
        "linked_capability_ids": args.capability,
        "style_direction_ids": args.style_direction,
        "benchmark_id": args.benchmark,
        "conclusion_file": f"experiments/{experiment_id}-{slug}/conclusion.md",
    })
    write_json(folder / "experiment.json", record)

    brief_template = (ROOT / "templates" / "design-brief.template.md").read_text(encoding="utf-8")
    brief = brief_template.replace("EXP-0000", f"{experiment_id} {args.title}")
    (folder / "design-brief.md").write_text(brief, encoding="utf-8", newline="\n")

    conclusion_template = (ROOT / "templates" / "conclusion.template.md").read_text(encoding="utf-8")
    conclusion = conclusion_template.replace("EXP-0000", f"{experiment_id} {args.title}")
    (folder / "conclusion.md").write_text(conclusion, encoding="utf-8", newline="\n")
    (folder / "notes.md").write_text(f"# Working Notes: {experiment_id} {args.title}\n\n", encoding="utf-8", newline="\n")

    lab_path = ROOT / "lab.json"
    lab = load_json(lab_path)
    lab["last_updated"] = today
    write_json(lab_path, lab)

    from build_index import main as build_index_main
    build_index_main()
    print(f"Created {folder.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
