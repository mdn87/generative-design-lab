# Keying a graduated studio background leaves shadow and edge residue

## Symptom

A generated subject rendered on a smooth graduated studio cyclorama is cut out with an automated color key (fuzz floodfill / select-by-color). The subject survives, but the finished composite shows a baked-in contact-shadow blob, dithered background "comet-trail" streaks, and a matte-line fringe along edges and thin features (antennas, wheels). On a dark plate the residue is obvious and can intrude a reserved type-safe zone.

## Detection

Composite the keyed cutout onto a contrasting (dark) background and inspect the low-alpha edges and the ground-shadow area. Measure luma statistics inside any reserved type zone: residue shows up as elevated standard deviation and blown-out pixels versus a clean cutout. Compare against a subject generated with a transparent background.

## Observed cause

`RUN-0014-001` keyed a gpt-image-1 render on a graduated pale blue-gray cyclorama with a multi-corner fuzz floodfill (fuzz 10%). The gradient varies across the frame, so a single fuzz tolerance cannot flood the whole backdrop: it stops at the soft contact shadow (leaving a shadow island) and leaves semi-transparent gradient pixels as streaks. Three independent advisory reviewers scored cleanup-burden 1/4 and handoff 2/4, with residue intruding the left-40% headline zone (luma std 18.3 vs 9.1 for the clean transparent-source run).

## Recovery

Do not rely on automated keying of a graduated backdrop. Prefer generating the subject with a transparent background (`background=transparent`), which hands off a clean native alpha and removes the mask/clean step entirely (`RUN-0014-002` passed all production gates). If an opaque source is unavoidable, budget manual pen-tool masking and shadow reconstruction, or generate on a flat, single-color backdrop that a key can remove cleanly.

## Evidence

- `EXP-0014`
- `RUN-0014-001` (keyed, failed) vs `RUN-0014-002` (transparent, passed)
- `experiments/EXP-0014-cleanup-upscale-and-composite-pipeline/assets/output/comparison-sheet.png`
- `experiments/EXP-0014-cleanup-upscale-and-composite-pipeline/evaluations/EVAL-0014-007.json`
