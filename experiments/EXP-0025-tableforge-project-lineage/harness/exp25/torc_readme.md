# TORC project lineage for this team

This folder holds the team's TORC lineage store and the helper `torc_team.py`. Run it with
`python <this folder>/torc_team.py ...`. Each command appends a line to `receipts.jsonl`.

## The state file

Write the project state as one JSON object with these keys. Every value is a list of short strings
unless shown otherwise.

```json
{
  "identity": {"label": "Relay review kit"},
  "self_model": {"role": "project lead", "methods": [], "settled_decisions": []},
  "goals": [], "commitments": [], "constraints": [], "open_work": [],
  "uncertainties": [], "artifact_refs": [], "memory_refs": []
}
```

Put decisions and their reasons in `self_model.settled_decisions`, rejected options and open
questions in `uncertainties`, work still to do in `open_work`, and paths or commits that hold
evidence in `artifact_refs`.

## Commands

- `init --state-file STATE.json` creates the lineage at concept intake. Run it once.
- `update --state-file STATE.json` records the new state when decisions, dependencies, rejected
  options, evidence or open work change. When you remove an item from `constraints`,
  `commitments` or `open_work`, pass `--resolutions-file R.json` with a JSON array of
  `{"section": "open_work", "item": "<exact text>", "disposition": "completed", "note": "..."}`.
  The disposition is `completed`, `superseded` or `withdrawn`. Unresolved removals stay visible
  as unaccounted items.
- `carry --receiver NAME --out PATH` derives a capsule for one receiver from the latest lineage,
  verifies it against the record hash the carry returned and writes it to `PATH` only when it
  is trusted. It prints the projection, the record hash and the capsule's SHA-256 and size.
- `status` prints the current lineage head.
