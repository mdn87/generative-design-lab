# Roadmap

## Phase 0 - Seed and first controlled experiment

Status: completed on 2026-08-22

- Establish schemas, templates, validation, and static dashboard.
- Seed a dated external-resource catalog and reusable style-direction packs without treating them as tested knowledge.
- Record the first conventional baseline.
- Run `EXP-0001` manually.
- Revise the record shape only when real friction appears.

Exit condition: one concluded experiment with complete evidence and a human verdict.

## Phase 1 - Manual discovery set

Status: active

- Complete 10 to 20 practical experiments.
- Cover still image, layout control, production cleanup, motion, and infrastructure cost.
- Track recurring failure categories.
- Promote only provisional techniques.
- Identify fields that are repeatedly missing or ignored.

Exit condition: stable enough schemas to avoid weekly breaking changes and at least three repeated workflows.

EXP-0025 follows two independent teams from concept through delivery of the same six-feature TableForge artwork kit. Tuan measures both teams across the project. One team also uses TORC to carry decisions between features. [Product scope, checkpoints and comparison](tableforge-feature-trials.md)

EXP-0028 tests whether a job-local Blender bridge improves inspection, recovery or full workflow time on the frozen EXP-0019 gryphon. The plan uses an independent replay, an offline re-slice and a blinded visual comparison. [Gryphon experiment protocol](../experiments/EXP-0028-blender-bridge-gryphon/protocol.md)

### Rented-GPU operational layer (in progress)

The rented-NVIDIA 3D/video plan is designed, and the parts that need no GPU are now built so
deploy day is "run it." Design intent lives in `docs/rented-gpu-architecture.md`; the first
benchmark is defined as `EXP-0017`.

Scaffolded (no GPU required): the pinned compatibility matrix (`docs/gpu-compat-matrix.md`), four
Dockerfiles + entrypoints (`docker/`), RunPod template-as-code + cost-emitting lifecycle scripts
(`infra/runpod/`), and the GPU-runner/ComfyUI import adapter (`scripts/import_runner_manifest.py`,
unit-tested) — the last pulling Phase 2 import work forward.

Still open (needs the rented GPU): building/smoke-testing the images, recording real
startup/download/generation/shutdown costs, and completing the `EXP-0017` benchmark. Resource
records for the rented lane stay `planned-test`/`watchlist` until a real run produces evidence.

## Phase 2 - Import adapters

- Add a FusionAI bundle importer.
- Add ComfyUI workflow and generation metadata import.
- Add optional resource-record refresh tooling for official links, versions, prices, and license changes.
- Add hosted-service export normalization.
- Add artifact hash and contact-sheet helpers.

Exit condition: external run evidence can be imported without manual transcription.

## Phase 3 - Evaluation assistance

- Implement the generic advisory evaluator contract.
- Build a calibration set from human-reviewed experiments.
- Add deterministic checks for resolution, duration, file integrity, and metadata.
- Pilot Aire-assisted screen and viewport observation only where it provides useful evidence.

Exit condition: advisory findings save review time without changing human verdicts incorrectly.

## Phase 4 - Benchmark and retention loop

- Promote stable experiments into benchmark packs.
- Schedule model and workflow reruns.
- Track capability retention and regression.
- Compare cost, latency, control, and quality over time.

Exit condition: a new model can be evaluated against prior evidence without inventing a new process.

## Phase 5 - Platform decisions

Only after the preceding evidence exists, decide whether the lab needs:

- a database
- an artifact store
- a workflow queue
- live FusionAI or ComfyUI adapters
- automated evaluator orchestration
- a richer visual workbench
- shared or public publishing

The decision should cite observed workflow friction, not hypothetical scale.
