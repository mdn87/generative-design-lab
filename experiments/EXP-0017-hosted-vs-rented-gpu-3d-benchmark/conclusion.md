# Conclusion: EXP-0017 Hosted Service Versus Rented GPU 3D Benchmark

Status: Concluded 2026-10-25

## Decision

- Human verdict: `conditionally_useful`
- Confidence: 0.6
- Decision owner: Matt
- Date: 2026-10-25

Hi3D v3.0 (hosted, web app) is the arm the lab will use for image-to-3D. Matt decided on 2026-10-25 that the
measured comparison and the matched views were enough; the formal RUBRIC-3D-RECON pass and further
third-party trials were dropped because there is no time to visually inspect and trial many services
that do the same thing.

## What the evidence showed

Artifact quality (measured, `evaluations/EXP-0017-report-2026-10-10.html`): chamfer against the
ground-truth STL in a scale-normalized frame after a 24-orientation ICP search, lower is better.

| Subject | Hi3D v3.0 (hosted) | Hunyuan3D 2.1 (rented A100) | SPAR3D (local 4070) | TripoSR (local 4070) |
| --- | --- | --- | --- | --- |
| gryphon | 0.075 | 0.149 | 0.175 | 0.219 |
| explorer | 0.059 | 0.080 | 0.375 | 0.559 |
| paladin | 0.059 | 0.126 | 0.514 | 0.538 |

Hi3D was the only arm that kept the gryphon's wing feather layering and crest as separate relief. Hunyuan3D
and SPAR3D recovered stance and wing spread with softer detail; TripoSR produced a blob-like body, four
bodies and no UVs.

Control: Hi3D offers mode, version, quality tier and texture style; it was driven through the web app by
browser automation because the API returned 30010000 (needs a separately purchased resource package).
Hunyuan3D ran as an eight-job unattended queue from a pinned image on RunPod. Local arms ran as one
`docker run` per input.

Cleanup: Hi3D output is a 2.0M-triangle textured GLB and needs decimation before slicing or editing.
Hunyuan3D's paint stage remeshes to 40k faces; SPAR3D 13-28k; TripoSR 42-111k untextured.

Cost: 65 Hi3D web credits per model (325 for five, no USD rate recorded); RunPod billed $1.26 for the
session, apportioned over RUN-0017-011..018 ($0.07 to $0.39 each); local arms $0 direct. Hi3D generation
was 650-720 s of queue plus generation; Hunyuan3D 101-577 s; SPAR3D 368-1098 s; TripoSR 64-206 s.

Repeatability: the Hunyuan3D packet (image digest, weight revision, seed 42, 50 steps, octree 384) is
recorded in the run records; no repeat run was made (C04, non-required, not met). Hi3D is a hosted service
with no version pin beyond "v3.0".

Handoff: runs RUN-0017-001..023, the measured report, matched views and this conclusion.

## Baseline comparison

The SPAR3D baseline (local RTX 4070, $0 direct) was outperformed by Hi3D by 2.3x to 8.7x on chamfer and by
Hunyuan3D on every subject. The baseline's quality half (`baseline.measured`) stays unscored by a human.

## Blocking failures

- C01 (required, human review): not formally scored. All arms were scored by measurement, not by the
  4-point rubric. Matt accepted the measured comparison instead (2026-10-25).
- C02 (required, hybrid): manifold state, face count and UV presence were recorded for every arm; the
  slicer-acceptance half was not run for any arm.
- C03 (required, measured): met. Timing and direct cost are in every run record; the RunPod statement is
  reconciled into RUN-0017-011..018.
- C04 (not required): not met; no repeat run.

Two required gates were not completed, which is why the verdict is conditional.

## Conditions of use

- Hi3D v3.0 Quality through the web app; budget 65 credits per model.
- Decimate or remesh the 2.0M-triangle output before slicing or editing; run the slicer gate on the first
  production mesh.
- RUN-0017-022/023 (warrior, ranger) used the un-cut reference and have no timing; do not cite them as
  matched comparisons.
- TRELLIS.2 was never evaluated (gated weights); this conclusion says nothing about it.

## Durable lesson

When one arm leads every subject by a factor of two on a measured geometry metric, that measurement is
enough to choose; spend the human rubric budget on arms that are close. Verify a hosted service's API
entitlement separately from its web balance before planning automation.

## Failure knowledge

- Hosted web credits did not cover the API (Hi3D 30010000); automation had to drive the web app.
- Gated Hugging Face weights removed an arm (TRELLIS.2: DINOv3, RMBG-2.0).
- Rented-GPU session overhead exceeded job cost at small scale ($1.26 billed, $0.93 of jobs).
- The first RunPod pod was aborted and still billed.

## Technique decision

- No technique created. Hi3D is a vendor service, not a lab technique; a technique would only be warranted
  for the post-processing (decimation and slicer gate), which has not been built.

## Capability update

None. No capability record cites EXP-0017.

## Next experiment

None scheduled. If wanted: the C02 slicer gate on one Hi3D mesh after decimation (one variable: decimation
target), recorded against backlog P1.4.
