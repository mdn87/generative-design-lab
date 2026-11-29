# Conclusion: EXP-0007 Deterministic Seamless Pattern and Scale Test

Status: Evaluating

## Outcome

RUN-0007-002 produced an editable wrapped SVG tile and three repeat fields that passed every predeclared automated gate. Three independent advisory reviewers recommended `advance`, and EVAL-0007-004 reconciled every rubric criterion as `pass`. This is advisory evidence only; `human_verdict` remains `null`.

## What the evidence showed

- Pixel comparison found zero horizontal or vertical mismatch at one-repeat offsets for 96, 192, and 256 pixel repeats.
- The largest boundary-gradient ratio was 0.207106 of the corresponding internal 95th-percentile gradient, and reviewers found no visible seam, clipped motif, doubled stroke, boundary color step, or small-scale collapse.
- The SVGs contain 28-30 unique named elements, reusable internal components, explicit horizontal, vertical, and four-corner counterparts, and no embedded raster or external dependency.
- Corrected renders were fully opaque and contained 811-1121 RGBA colors.
- Two executions reproduced all SVG, manifest, metric, and preview hashes byte-identically in 5.5707245 seconds at zero direct cost.

## Baseline comparison

The tracked generator makes edge duplication, validation, rendering, and repeat checks reproducible instead of relying only on visual inspection. No conventional labor baseline was measured, so the experiment does not claim time savings over manual vector pattern construction.

## Blocking failures

No required gate failed in RUN-0007-002. RUN-0007-001 remains a preserved tooling failure: RSVG 2.40.20 ignored SVG2 `href` references and rendered every preview transparent. Its original verifier then reported misleading all-zero seam metrics because it lacked a content sanity check.

## Conditions of use

- Use the 192 pixel repeat when balanced density is the priority.
- Use the 96 pixel repeat only where its dense cadence remains legible.
- Expect quiet corridors and a more obvious orthogonal lattice at 256 pixels.
- Keep the render-sanity check ahead of every image-derived metric and retain `xlink:href` while this renderer remains in the workflow.

## Durable lesson

Validate that rendered content exists before judging rendered quality. For repeating assets, combine explicit periodic construction, pixel-offset comparison, boundary-gradient measurement, and independent visual inspection; none of those checks is sufficient alone.

## Failure knowledge

Added `knowledge/failure-modes/svg-use-reference-renderer-compatibility.md` with symptoms, detection, observed cause, recovery, and exact experiment evidence.

## Technique decision

No technique record was created. Repository policy requires a positive human verdict before a technique can become provisional.

## Capability update

EXP-0007 adds evidence to CAP-0003 and CAP-0006, but neither status changes. The run demonstrates deterministic style and scale control plus an editable vector handoff; it does not test documented reference influence, cleanup of generated material, integration into a production composition, or a measured finishing threshold.

## Next experiment

Place the 192 pixel repeat in one representative screen layout and one print-sized export. Add arbitrary-crop and cross-renderer comparisons, then test an offset or half-drop arrangement only if reducing the visible orthogonal lattice is valuable.
