# Conclusion: EXP-0003 Object Removal and Reconstruction

Status: Advisory review complete; terminal human verdict intentionally unrecorded

## Authority state

- Human verdict: `null`
- Experiment state: `evaluating`
- Advisory recommendation: `revise` for both runs
- Independent reviewers: three per run, plus deterministic consensus
- Date: 2026-08-23

The operator requested autonomous continuation without human involvement. Advisory consensus therefore removes this experiment from the active execution path but does not conclude it, promote a technique, or advance a capability.

## What the evidence showed

Both runs completely removed the large center jewelry bust and produced visually plausible advertisements at normal viewing size. All three independent reviewers nevertheless found that both edits regenerated protected content across the frame. Consensus evaluations `EVAL-0003-007` and `EVAL-0003-008` recommend revision with nearly identical criterion scores.

The changed content includes canvas dimensions and aspect ratio, M5 machine geometry and scale, remaining jewelry-display placement, chess-piece arrangement, small tabletop objects, and fine details. The preservation-first hierarchy did not materially improve those failures.

## Baseline comparison

The unedited source is the visual baseline. No conventional retouch baseline was produced under the no-human-involvement direction, so no time, cost, or productivity comparison is supported.

## Blocking failures

- `C02` remained partial because the machine was plausibly rendered but not source-faithful.
- `C04` failed as a strict preservation gate because unrelated protected content changed throughout both outputs.
- Exact canvas and crop preservation failed because outputs changed from 680 x 870 to 1119 x 1405 and 1118 x 1407.
- Both outputs are flattened PNGs with no editable mask, clean plate, or layer handoff.

## Conditions of use

The outputs are advisory visual concepts only. They are not evidence of exact localized removal or production retouching.

## Durable lesson

Prompt-level invariants are soft constraints. When unaffected pixels must remain exact, use a hard mask or generate a separate clean plate and composite the preserved source elements conventionally.

## Failure knowledge

Added `knowledge/failure-modes/full-frame-regeneration-during-local-edit.md`.

## Technique decision

No technique is created. The observed failure argues for testing a masked or clean-plate workflow before extracting a positive method.

## Capability update

`CAP-0006` gains advisory evidence from `EXP-0003`, but its status remains unchanged. The experiment contains no measured cleanup, editable composite, concluded human verdict, or production handoff.

## Next experiment

Continue to the queued canvas-extension experiment. Return to exact object removal only with a workflow that exposes a hard mask or separate background plate.
