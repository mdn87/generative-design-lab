# Conclusion: EXP-0004 Canvas Extension and Reframing

Status: Advisory cross-review complete; terminal human verdict intentionally unrecorded

## Decision boundary

- Human verdict: `null`
- Advisory consensus: revise both candidates
- Authority: three independent advisory reviewers plus deterministic reconciliation
- Date: 2026-08-23

The evidence is sufficient to continue the curriculum, but advisory reviewers cannot create the experiment's final human verdict, promote a technique, or advance a capability.

## What the evidence showed

Both runs produced coherent 1254 x 1254 advertisements with clean dark backgrounds, clear product-first hierarchy, and readable copy. Neither retained the 1024 x 576 source as an unchanged center band. Both regenerated monitor geometry, stands, screen art, reflections, typography, scale, and placement throughout the frame.

`RUN-0004-002` used explicit immutable-band and vertical-only constraints. Reviewers found its added-space lighting slightly more restrained, but all three agreed that it repeated the same whole-frame regeneration. The preservation-first hypothesis is therefore unsupported on this workflow and input.

## Baseline comparison

The source is the structural baseline. No conventional manual extension was produced because the operator requested no human production involvement. The experiment supports a fidelity and workflow-control comparison only; it cannot support a labor, cost, or productivity claim.

## Blocking failures

- Composition fidelity failed because neither output preserved the authoritative source band.
- Product and typography preservation failed because protected geometry, screen imagery, reflections, text rendering, scale, and placement changed.
- Editability failed because each result is a flattened PNG without a mask, isolated extension layer, editable type, or registered source region.
- The immutable-band instruction did not materially improve source preservation over the general instruction.

## Conditions of use

The results may be useful as loose square-concept exploration when a newly interpreted advertisement is acceptable. They are not source-faithful outpaints and should not be represented as localized canvas extensions.

## Durable lesson

Prompt invariants do not create pixel invariants. When source pixels must remain authoritative, use a tool that can enlarge the canvas while protecting or compositing the source region; evaluate the registered source region before judging the polish of newly generated space.

## Failure knowledge

`knowledge/failure-modes/full-frame-regeneration-during-local-edit.md` now includes EXP-0004 as a second, different edit task showing the same mechanism boundary.

## Technique decision

No technique is created or promoted. The next useful technique candidate requires a hard mask or source-over-clean-plate composite and measured handoff evidence.

## Capability update

`CAP-0002` and `CAP-0006` gain evidence references only. Their statuses and confidence do not advance: no second layout met strict composition gates, and no editable or measured cleanup handoff exists.

## Next experiment

Continue with the queued synthetic brand-imagery set using one v0.2 style-direction contract. Keep reference influence explicit and use advisory cross-review to assess consistency without waiting for a terminal human verdict.
