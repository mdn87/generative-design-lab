#!/usr/bin/env python3
"""Create an external-resource record from the seed template."""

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
        raise ValueError("Name does not contain usable letters or numbers.")
    return slug


def next_resource_id() -> str:
    numbers: list[int] = []
    for path in ROOT.glob("resources/*/RES-????-*/resource.json"):
        match = re.match(r"RES-(\d{4})-", path.parent.name)
        if match:
            numbers.append(int(match.group(1)))
    return f"RES-{max(numbers, default=0) + 1:04d}"


def validate_verification(status: str, verification_status: str) -> None:
    """Ensure a requested scaffold can pass repository policy before writing."""
    if status == "planned-test" and verification_status == "unverified":
        raise SystemExit("planned-test resources require --verification-status official-source-checked or experiment-verified")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name")
    parser.add_argument("--category", required=True, help="Folder category such as generative-image.")
    parser.add_argument("--type", required=True, dest="resource_type", help="Resource type such as hosted-service.")
    parser.add_argument("--url", required=True, help="Official starting URL.")
    parser.add_argument("--summary", default="Describe why this resource may matter to design work.")
    parser.add_argument("--status", default="intake", choices=["intake", "watchlist", "planned-test"])
    parser.add_argument(
        "--verification-status",
        default="unverified",
        choices=["unverified", "official-source-checked", "experiment-verified"],
        help="Source verification state. planned-test requires a verified state.",
    )
    parser.add_argument("--local", action="store_true", help="Mark local execution as available.")
    parser.add_argument("--api", action="store_true", help="Mark an API as available.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    validate_verification(args.status, args.verification_status)
    for label, value in (("category", args.category), ("type", args.resource_type)):
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", value):
            raise SystemExit(f"Invalid {label}: {value}")

    resource_id = next_resource_id()
    slug = slugify(args.name)
    folder = ROOT / "resources" / args.category / f"{resource_id}-{slug}"
    if folder.exists():
        raise SystemExit(f"Folder already exists: {folder}")
    folder.mkdir(parents=True)

    record = load_json(ROOT / "templates" / "external-resource.template.json")
    record.update({
        "id": resource_id,
        "name": args.name,
        "category": args.category,
        "resource_type": args.resource_type,
        "status": args.status,
        "summary": args.summary,
    })
    record["access"]["local_execution"] = args.local
    record["access"]["api_available"] = args.api
    record["links"] = [{"label": "Official site", "url": args.url, "kind": "official"}]
    record["verification"]["status"] = args.verification_status
    record["verification"]["last_checked"] = date.today().isoformat()
    write_json(folder / "resource.json", record)

    from build_index import main as build_index_main
    build_index_main()
    print(f"Created {folder.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
