# Generative Design Lab

An evidence-first knowledge base for learning which generative AI methods are actually useful in design production.

The central record is an experiment, not a tutorial and not a prompt. Each experiment preserves the full chain:

```text
design problem
  -> baseline
  -> hypothesis
  -> controlled run
  -> artifact evidence
  -> evaluation
  -> human verdict
  -> reusable technique or documented failure
  -> capability update
```

## What this repository does

The lab connects five kinds of work without merging their responsibilities:

1. **Knowledge base** - Stable techniques, failure modes, model notes, workflow notes, and decisions.
2. **Capability tracker** - Progress measured by demonstrated design capability rather than familiarity with a tool.
3. **Experiment system** - Repeatable tests with baselines, controlled variables, immutable run evidence, and conclusions.
4. **Evaluation layer** - Human review, advisory AI critique, automated metrics, and optional process observations.
5. **External resource catalog** - Dated candidate records, licensing boundaries, community research, and reusable style-direction packs.

The repository is intentionally useful before any platform is built. The first 10 to 20 experiments should be run mostly by hand. Scripts provide structure, validation, indexing, and a local dashboard without dictating the creative workflow.

## What this repository does not do

- It is not a prompt library. Prompts belong to individual run records as reproducibility evidence.
- It does not treat a model's score as truth.
- It does not silently promote a successful image into a reusable technique.
- It does not absorb FusionAI, Aire, ComfyUI, hosted services, or future runners.
- It does not require a database, framework, cloud account, or build system.

## Quick start

```bash
python scripts/validate_repo.py
python scripts/build_index.py
python scripts/progress_report.py
python -m http.server 4174 --directory site
```

Open `http://localhost:4174` after starting the server.

On Windows PowerShell:

```powershell
python .\scripts\validate_repo.py
python .\scripts\build_index.py
python .\scripts\progress_report.py
python -m http.server 4174 --directory site
```

## Start the next experiment

To run a Blender mesh through decimation, fresh replay, independent OrcaSlicer checks and a private visual comparison, use the [Blender mesh workflow](integrations/blender-bridge/README.md).

The original seed experiments are concluded. Use the curriculum and progress report to select the next queued production question. Before generating anything:

1. Add a source layout and target references under the experiment's `assets/` folders.
2. Record the conventional manual baseline.
3. Adjust the success criteria in `experiment.json` if the proposed gates do not match the job.
4. Create each run from `templates/run.template.json` or import an immutable run packet from another system.
5. Evaluate each run with a matching rubric.
6. Write the human conclusion only after reviewing the evidence.

When the operator requests autonomous continuation, independent advisory cross-review may move an experiment to `evaluating` and allow the queue to continue. It may not create a human verdict or promote learning state.

Create the next queued experiment with:

```bash
python scripts/new_experiment.py "Object removal and reconstruction" \
  --capability CAP-0006
```

## Source-of-truth boundaries

| System | Owns | Does not own |
|---|---|---|
| Generative Design Lab | Experiment intent, baselines, normalized evidence links, human verdicts, capability state, technique promotion | Execution details native to another system |
| FusionAI | Its compiler runs, candidates, deterministic Fusion 360 build artifacts, replay evidence | The lab's final design verdict or cross-domain capability record |
| Aire | External visual observation, screen-state evidence, bounded action verification | General aesthetic scoring or final design approval |
| Advisory evaluator | Structured critique and criterion-level observations | Final verdict, technique promotion, or capability status |

Imported records are immutable snapshots with provenance. The lab links to them and normalizes only the fields needed for comparison.

## Record types

- `experiment` - What is being tested and why.
- `run` - One execution with reproducibility metadata and artifacts.
- `evaluation` - One review of one run against one rubric.
- `technique` - A durable, model-agnostic method backed by experiment evidence.
- `capability` - A practical design ability with evidence and retention state.
- `benchmark` - A stable problem and protocol used to compare methods over time.
- `rubric` - Criterion definitions and score anchors.
- `external_resource` - A dated candidate tool, model, library, service, runtime, or infrastructure record.
- `style_direction` - A reusable visual contract linked to source systems and experiments.

Every core JSON record has a corresponding JSON Schema under `schemas/`. `scripts/validate_repo.py` also enforces cross-record rules that JSON Schema cannot express cleanly.

## Repository layout

```text
experiments/      Experiment folders, runs, evaluations, and linked assets
techniques/       Reusable methods promoted from evidence
capabilities/     Training and retention tracker
benchmarks/       Stable rerunnable design problems
rubrics/          Evaluation criteria and score anchors
curriculum/       Ordered practical learning queue
resources/        External tools, models, libraries, services, and license notes
style-directions/ Reusable visual contracts and provenance-ready reference packs
research/         Community signals and other time-sensitive discovery notes
knowledge/        Durable model, tool, workflow, failure, and decision notes
docs/             Operating policy and architecture
integrations/     Import and observation contracts
schemas/          Machine-readable record contracts
templates/        Starting records and human note templates
scripts/          Validation, indexing, creation, and progress tools
site/             Static local dashboard
artifacts/        Shared artifact policy and external evidence manifests
```

## Operating rules

- Define success before a run.
- Record a conventional baseline when the question is production usefulness.
- Change one meaningful variable per iteration when practical.
- Preserve failed and lower-ranked attempts.
- Separate intent failure, generation failure, tooling failure, and production-integration failure.
- Keep model and prompt details in runs. Promote only the durable principle.
- Require a human verdict before concluding an experiment.
- Require repeated evidence before calling a technique reproducible or production-useful.
- Re-run benchmarks when models, workflows, or important constraints change.
- Keep account, machine and credential detail out of records. This repository is public; the validator rejects the common forms, and `docs/publication-redactions.md` lists the rest.

See `resources/CATALOG.md` for the generated external catalog, `style-directions/CATALOG.md` for seeded visual systems, `docs/toolchain-map.md` for how they connect to FusionAI and Aire, and `docs/external-resource-policy.md` for the evidence boundary.

See `docs/operating-model.md` for the complete loop and `docs/first-20-experiments.md` for the initial curriculum.

