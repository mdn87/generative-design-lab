# Working Notes: EXP-0017 Hosted Service Versus Rented GPU 3D Benchmark

Materializes curriculum item 19 ("Hosted service versus rented GPU") from
`docs/first-20-experiments.md`. The EXP number does not match the curriculum number because
video items 14–16 were skipped as video-blocked.

## Status: proposed, blocked on the operational layer

This is a defined benchmark, not a run one. It cannot execute until:

- The four containers (`gdl-3d-recon`, `gdl-hunyuan21`, `gdl-trellis2` — plus `gdl-ltx25` for
  the separate video experiment) are built and pinned.
- A pinned CUDA / Python / model compatibility matrix exists.
- A RunPod template and persistent network volume are deployed.
- A stable benchmark input image and scale target are fixed.

Full design intent is in `docs/rented-gpu-architecture.md`.

## Arms and hardware

| Seq | Arm | Resource | Server profile |
|---|---|---|---|
| 1 | SPAR3D reconstruction baseline | RES-0029 | 24GB |
| 2 | Hosted quality | RES-0028 (Hi3D) or RES-0015 (Meshy) | hosted |
| 3 | Hunyuan3D 2.1 | RES-0020 | 48GB |
| 4 | TRELLIS.2 | RES-0021 | 48GB (same class as arm 3) |

## Measures

Geometry fidelity, unseen-side plausibility, component separation, PBR channels, UV quality,
polygon count, manifold state, slicer acceptance, cleanup time, generation time, startup
overhead, total rental/service cost, reproducibility.

Each run is recorded as an immutable output packet mapped onto `schemas/run.schema.json`
(model revision, container digest, GPU identity, parameters, timing, cost, logs).

## Reconciliation 2026-10-25

The benchmark ran on 2026-10-10 (23 run records, all `completed`) but this record still said
`proposed`. Corrected without rewriting history:

- `experiment.json`: `status` `proposed` -> `evaluating`; `next_action` now names the pending human
  rubric scoring and slicer gate; `baseline.measured` stays `false` because the quality half is unscored.
- RunPod cost: RunPod's statement for the 2026-10-10 session was $1.26 for both pods (the aborted first
  pod REDACTED-POD-1 plus the Hunyuan3D pod). Apportioned with `scripts/reconcile_run_cost.reconcile`
  across the eight RunPod runs (RUN-0017-011..018) by generation duration; those runs now carry
  `cost.estimated: false`. The script's CLI was not used because it spreads a session across every
  run of the experiment, including the local and hosted ones.
- TripoSR runs RUN-0017-001/002/003/007/008: `generator.provider` corrected from `vast-ai` to
  `stability-ai`; they ran locally on the RTX 4070 and no Vast.ai rental took place.
- Hi3D runs RUN-0017-022/023: `input_assets` records the cutout hashes while the run notes say the
  pre-cutout reference image was what Hi3D received, and `external_location` points at the output
  mesh. Annotated in each run's `notes`; hashes left as imported. Unresolved.
- TRELLIS.2 arm (planned run 4) never ran: the lab's Hugging Face token cannot read the gated
  DINOv3 and RMBG-2.0 repositories.

Still pending: human RUBRIC-3D-RECON scoring (C01, C04), the C02 slicer gate (needs PrusaSlicer
CLI, backlog P1.4), `conclusion.md`, and `human_verdict`.

## Conclusion 2026-10-25

Matt's decision (2026-10-25): use Hi3D; no time to visually inspect and trial more third-party services
that do the same thing. Recorded as `human_verdict` `conditionally_useful` (confidence 0.6), `status`
`concluded`, and `conclusion.md` filled from the measured report. C01 was not formally rubric-scored and
the C02 slicer half was not run; both are stated as the conditions. No new run, no technique created.
