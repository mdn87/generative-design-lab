# Conclusion: EXP-0015 Fixed-Budget Batch Generation and Selection

Status: Concluded

## Decision

- Human verdict: `conditionally_useful`
- Confidence: 0.8
- Decision owner: Matthew Newman (recorded under a standing "assume approval, but keep cross-reviews" instruction for this autonomous session)
- Date: 2026-08-23

## What the evidence showed

The same badge brief and the same ~$0.13 budget were spent two ways. Three independent advisory reviewers per arm read both contact sheets and scored RUBRIC-PRODUCTION.

- **RUN-0015-001 (Arm A, 12 low-quality candidates, $0.138): consensus `advance`.** Reviewers judged only ~3-4 of 12 fully on-brief; the rest showed identity drift (round wheels instead of tank treads, a squircle instead of a circle, a bulbous body, a 3/4 perspective, doubled antennas). But the batch surfaced a confident, deliverable winner and exposed the model's recurring failure modes. Cleanup 3, cost-latency 3, handoff 3, policy 3, decision-value 3. Repeatability 1 (fail).
- **RUN-0015-002 (Arm B, 3 medium-quality candidates, $0.129): consensus `revise`.** Higher per-candidate polish and line-weight consistency (useful ~2-3 of 3), faster wall time (~40s vs ~238s), but fewer options to choose from lowered decision-value (2) and one candidate showed wheel-like treads. Cleanup 3, cost-latency 3, handoff 3, policy 3. Repeatability 1 (fail).

Both arms produced at least one usable, text-free, circular Mica badge (C01/C05 pass). Both failed the repeatability gate because gpt-image-1 exposes no seed, so neither batch can be regenerated.

## Baseline comparison

A single generation (n=1) offers no selection. Against that trivial reference, both fixed-budget allocations reliably yielded a usable badge; the difference is exploration versus screening labor, not success versus failure.

## Blocking failures

- Repeatability (both arms, 1/4): gpt-image-1 exposes no seed, so a chosen candidate's pixels cannot be regenerated. This is inherent to the hosted tool, not the allocation. It is a real production limitation but does not block a one-off pick.

## Conditions of use

Useful when reproducibility of the exact pixels is not required (you pick once) and a small fixed budget is acceptable. Prefer wide-and-cheap fan-out when you want to explore options and surface failure modes and are willing to screen more candidates; prefer few-and-better when per-candidate polish matters and screening time is scarce.

## Durable lesson

For a flat, forgiving target (icons/badges), a fixed budget spent wide surfaces both a confident winner and the model's failure modes, so "more candidates" adds real decision value up to a point and then mostly adds screening labor; spending the same budget on fewer higher-quality candidates raises per-candidate polish but narrows the choice. Separately: hosted image batches without a seed are not reproducible, so treat the chosen file - not the prompt - as the durable artifact.

## Failure knowledge

Added `knowledge/failure-modes/hosted-image-batch-has-no-seed.md`.

## Technique decision

- No formal technique created. The allocation guidance above is a documented decision heuristic, not a promoted technique.

## Capability update

- CAP-0011 (Evaluation and Experiment Design): `learning` -> `demonstrated`. Its success definition (three concluded experiments with predeclared criteria, independent evidence, and defensible human verdicts) is now met by EXP-0001, EXP-0014, and EXP-0015. Confidence set to 0.6; independence rests on advisory-AI cross-review rather than diverse human panels, which caps confidence.

## Next experiment

Rerun the allocation test on a less forgiving, high-fidelity target (e.g., a photoreal product hero) where low-quality candidates likely collapse, to test whether the wide-cheap advantage inverts.
