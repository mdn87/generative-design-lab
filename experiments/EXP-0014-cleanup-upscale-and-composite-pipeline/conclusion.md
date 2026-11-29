# Conclusion: EXP-0014 Cleanup, Upscale, and Composite Pipeline

Status: Concluded

## Decision

- Human verdict: `conditionally_useful`
- Confidence: 0.85
- Decision owner: Matthew Newman (recorded under a standing "assume approval, but keep cross-reviews" instruction for this autonomous session)
- Date: 2026-08-23

## What the evidence showed

Two finishing runs shared one target composite (Mica on a brand plate with a left-40% type-safe headline zone) and changed only the source-masking strategy. Three independent advisory reviewers per run read the rendered images; consensus was unanimous within each run.

- **RUN-0014-001 (opaque source, keyed): consensus `revise`.** The multi-corner fuzz key of a graduated studio cyclorama is inadequate. It preserved the subject but left a baked-in contact-shadow blob and two dithered background "comet-trail" streaks that composite as visible artifacts on the dark plate, plus edge/antenna fringe. Reviewers measured residue pixels intruding the reserved headline zone (left-40% luma std 18.3 vs 9.1 for the clean run). Gates failed: cleanup-burden 1/4, handoff 2/4.
- **RUN-0014-002 (transparent source): consensus `advance`.** Generating the subject with `background=transparent` handed off a clean native alpha, so the pipeline skipped keying entirely. All gates passed: cleanup-burden 4, repeatability 4, cost-latency 4, handoff 4, policy-license 3, decision-value 4.

Both runs are byte-identical across two executions (deterministic `-seed`, metadata stripped), so the pipeline itself is fully reproducible.

## Baseline comparison

Against a conventional 20-40 minute skilled retouch of a graduated studio render, the transparent-source path reaches a clean, correctly sized, type-safe composite for a few cents of generation and sub-second local finishing, with no manual masking. The keyed path does not beat the baseline: it still needs near-full manual masking and shadow reconstruction.

## Blocking failures

- RUN-0014-001 cleanup-burden (1/4): keying a graduated background leaves shadow/edge residue requiring near-full manual retouch.
- RUN-0014-001 handoff (2/4): residue intrudes into the reserved type-safe headline zone, so the composite cannot enter the pipeline as-is.

## Conditions of use

Useful when the subject is generated with a transparent background (or when manual masking time is budgeted). Not useful when relying on automated keying of a graduated studio backdrop.

## Durable lesson

Where the cutout comes from decides the finishing cost. Requesting a transparent background at generation time removes the entire mask/clean step and yields a reproducible, low-cost composite; keying a graduated studio backdrop after the fact reintroduces the classic matte-line and shadow-residue burden. Choose the source-masking strategy before generating, not after.

## Failure knowledge

Added `knowledge/failure-modes/graduated-background-key-leaves-residue.md`.

## Technique decision

- No formal technique created yet. Candidate direction for a future promotion: "transparent-background generation for zero-cutout compositing," pending a second corroborating experiment and a measured time-vs-baseline comparison.

## Capability update

- CAP-0006 (Asset Cleanup and Compositing): `unseen` -> `learning`. First experiment to actually clean, upscale, and composite generated material into a representative deliverable with a measured quality comparison. Still lacks a stopwatch-measured finishing-time threshold versus the manual baseline.
- CAP-0010 (Production Handoff): `unseen` -> `learning`. Produced a representative, provenance-tracked, reproducible deliverable, but the final is a flattened raster and no editor import/edit/export round trip has been recorded.

## Next experiment

Measure finishing time explicitly against a manual masking baseline, and test a layered/editable handoff (subject + plate as separable layers) rather than a flattened final.
