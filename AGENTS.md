# Agent Instructions

## Mission

Maintain an evidence-first laboratory for learning which generative AI workflows produce useful design work. Optimize for traceability, reproducibility, honest failure capture, and durable technique extraction.

## Non-negotiable rules

1. **Humans own final judgments.** An automated or AI evaluator may produce advisory findings but may not set `human_verdict`, promote a technique, or advance a capability by itself.
2. **Never overwrite evidence.** Add a new run, evaluation, or superseding note. Do not rewrite a failed run to make it look successful.
3. **Keep source ownership intact.** FusionAI, Aire, ComfyUI, hosted services, and other runners keep ownership of their native records. Import immutable snapshots or references with hashes.
4. **Do not create a canonical prompt library.** Prompts and negative prompts are run evidence. Durable technique records describe principles, constraints, and failure modes.
5. **Do not fabricate measurements.** Use `null`, `unknown`, or a documented estimate when data was not captured.
6. **Do not hide failure.** Preserve alternates, partial outputs, errors, rejected approaches, and the reason for rejection.
7. **Do not commit secrets or sensitive client material.** Redact or use synthetic substitutes. Record external asset locations by manifest when files cannot be committed.
8. **Do not silently change schemas.** Update `schema_version`, migration notes, templates, examples, validator rules, and tests together.

## Record ownership

- The experiment record owns the problem, hypothesis, controls, success criteria, linked capabilities, and final human verdict.
- A run record owns one execution and its model, workflow, parameters, prompt references, costs, timing, and artifacts.
- An evaluation record owns one evaluator's criterion-level observations about one run.
- A technique record owns the durable method extracted from multiple experiments.
- A capability record owns learning state and evidence references.
- A benchmark record owns stable inputs, protocol, rubric, and rerun triggers.
- An external-resource record owns dated facts, links, access and license boundaries, risks, and candidate experiment roles.
- A style-direction record owns a reusable visual contract and reference-capture requirements.

## Promotion gates

A technique may move to:

- `provisional` after at least one concluded experiment with a positive human verdict.
- `reproducible` after successful evidence from at least two experiments or two meaningfully different inputs, with a human confirmation of repeatability.
- `production_useful` only after a production-representative test, a recorded baseline, and explicit human approval.

A capability may move to `demonstrated` only when at least one concluded experiment directly supports its success definition. `retained` requires a later successful review or benchmark rerun.

## Integration boundaries

- Treat FusionAI compiler bundles as source evidence. Preserve candidate, ranking, selected spec, replay result, viewport capture, and failure analysis when available.
- Treat Aire data as process observation or visual-state evidence. Do not relabel it as aesthetic critique without a new, explicit evaluator capability and schema.
- Keep generic design critique behind `integrations/advisory-evaluator/` until a concrete evaluator owns that role.
- No integration writes directly into another repository in the seed phase.

## Required checks

Run before committing:

```bash
make check
```

At minimum:

```bash
python scripts/validate_repo.py
python -m unittest discover -s tests -v
python scripts/build_index.py
```

## Editing conventions

- Use UTF-8 and LF line endings.
- Use ISO 8601 dates.
- Use stable IDs: `EXP-0001`, `RUN-0001-001`, `EVAL-0001-001`, `TECH-0001`, `CAP-0001`, `BM-0001`, `RES-0001`, `SD-0001`, `RUBRIC-*`.
- Use repository-relative paths in records.
- Add new information rather than replacing prior conclusions without a supersession note.
- Keep Markdown concise and operational. Put structured facts in JSON.
- Do not promote vendor claims or community popularity into `knowledge/` without experiment evidence.
- Do not vendor third-party binaries, model weights, screenshots, or paid assets merely to populate the catalog.
