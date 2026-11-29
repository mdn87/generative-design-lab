#!/usr/bin/env python3
"""Create a style-direction pack from the seed template."""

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


def next_direction_id() -> str:
    numbers: list[int] = []
    for path in ROOT.glob("style-directions/SD-????-*/style-direction.json"):
        match = re.match(r"SD-(\d{4})-", path.parent.name)
        if match:
            numbers.append(int(match.group(1)))
    return f"SD-{max(numbers, default=0) + 1:04d}"


def resource_exists(resource_id: str) -> bool:
    return any(ROOT.glob(f"resources/*/{resource_id}-*/resource.json"))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name")
    parser.add_argument("--resource", action="append", required=True, help="Source RES-#### id. Repeat as needed.")
    parser.add_argument("--summary", default="Describe the visual system in operational terms.")
    parser.add_argument("--output", action="append", default=["raster-study"], help="Applicable output type.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    for resource_id in args.resource:
        if not re.fullmatch(r"RES-\d{4}", resource_id) or not resource_exists(resource_id):
            raise SystemExit(f"Unknown resource: {resource_id}")

    direction_id = next_direction_id()
    slug = slugify(args.name)
    folder = ROOT / "style-directions" / f"{direction_id}-{slug}"
    if folder.exists():
        raise SystemExit(f"Folder already exists: {folder}")
    (folder / "references").mkdir(parents=True)
    (folder / "tokens").mkdir(parents=True)
    (folder / "references" / ".gitkeep").write_text("", encoding="utf-8")

    record = load_json(ROOT / "templates" / "style-direction.template.json")
    record.update({
        "id": direction_id,
        "name": args.name,
        "slug": slug,
        "summary": args.summary,
        "source_resource_ids": args.resource,
        "applicable_outputs": list(dict.fromkeys(args.output)),
        "last_verified": date.today().isoformat(),
    })
    write_json(folder / "style-direction.json", record)
    (folder / "DESIGN.md").write_text(
        f"# {direction_id} {args.name}\n\n## Intent\n\n{args.summary}\n\n"
        "## Visual traits\n\n- Define before use.\n\n## Avoid\n\n- Define before use.\n\n"
        "## Fixed layout relationships\n\n- Define before use.\n\n## Changeable treatment\n\n- Define before use.\n",
        encoding="utf-8",
        newline="\n",
    )
    (folder / "tokens" / "README.md").write_text(
        "# Tokens\n\nRecord source tokens or a normalized token translation here.\n",
        encoding="utf-8",
        newline="\n",
    )

    from build_index import main as build_index_main
    build_index_main()
    print(f"Created {folder.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
