#!/usr/bin/env python3
"""Print a concise Markdown progress report from repository records."""

from __future__ import annotations

from collections import Counter

from build_index import build_index


def main() -> int:
    data = build_index()
    summary = data["summary"]

    print("# Generative Design Lab Progress\n")
    print(f"- Phase: `{data['lab']['phase']}`")
    print(f"- Experiments: {summary['experiments_concluded']} concluded of {summary['experiments_total']} created")
    print(f"- Manual discovery target: {summary['manual_experiment_target']}")
    print(f"- Runs: {summary['runs_total']}")
    print(f"- Evaluations: {summary['evaluations_total']}")
    print(f"- Production-useful techniques: {summary['techniques_production_useful']}")
    print(f"- Average capability progress: {summary['capability_progress_average']}%\n")

    experiment_statuses = Counter(item["status"] for item in data["experiments"])
    print("## Experiment Status\n")
    for status, count in sorted(experiment_statuses.items()):
        print(f"- {status}: {count}")

    print("\n## Capabilities\n")
    print("| ID | Capability | State | Progress | Next action |")
    print("|---|---|---:|---:|---|")
    for item in data["capabilities"]:
        print(f"| {item['id']} | {item['name']} | {item['status']} | {item['progress']}% | {item['next_action']} |")

    print("\n## Immediate Queue\n")
    shown = 0
    for item in data["curriculum"]:
        if item["status"] in {"ready", "queued"}:
            print(f"{item['sequence']}. **{item['title']}** - {item['question']}")
            shown += 1
            if shown == 5:
                break
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
