# Conclusion: EXP-0005 Corporate Utility Supporting Brand Imagery

Status: Advisory cross-review complete; terminal human verdict intentionally unrecorded

## Decision boundary

- Human verdict: `null`
- Advisory consensus: revise the text-only pair and the reference-conditioned follow-up
- Authority: three independent advisory reviewers plus deterministic reconciliation
- Date: 2026-08-23

The evidence is sufficient to continue the curriculum and refine the method. It cannot promote `SD-0002`, advance a capability, or create the experiment's final human verdict.

## What the evidence showed

`RUN-0005-001` successfully communicated service health with clear hierarchy, generous margins, the requested navy/teal/amber/pale-blue palette, rounded modules, and no embedded text or people. Advisory consensus passed intent, composition, hierarchy, and artifact severity, while style control and editability remained partial because of tonal gradients and the flattened raster handoff.

`RUN-0005-002` communicated an amber-to-teal response workflow, but introduced three illustrated people, a transparent background, glossy gradients, heavier dimensional shadows, and greater detail density. These directly contradicted the no-people, warm off-white, flat, and no-decorative-gradient constraints. The result also differed materially from the first asset's abstraction level and rendering mode.

The pair shares broad palette and rounded-card cues, but not enough fixed visual behavior to meet the predeclared asset-family threshold. The hypothesis is unsupported for text-only repetition of this contract.

## Baseline comparison

No previous asset set or manual baseline exists. This first application compares outputs against the frozen SD-0002 contract and synthetic brief, so it supports a style-control finding but no labor, cost, or productivity claim.

## Blocking failures

- The second asset introduced prohibited people instead of abstract team nodes.
- The second asset used transparency instead of the required warm off-white field.
- Gradient, dimensional, density, and abstraction choices drifted between outputs.
- Both outputs are flattened rasters without reusable vector components or semantic color tokens.
- SD-0002 still lacks a completed provenance-backed reference capture; sibling-asset conditioning is evaluated separately in the follow-up note below.

## Conditions of use

The service-health output is useful as a visual starting point for the intended direction. Treat each additional text-only generation as a new candidate requiring set-level review; do not assume prompt repetition preserves the family.

## Durable lesson

A semantic style contract can describe direction but does not by itself lock rendering mode across independent generations. For a coherent asset family, condition later assets on an approved anchor, use reusable vector or component primitives, and test the pair after each subject change.

## Failure knowledge

See `knowledge/failure-modes/cross-asset-rendering-mode-drift.md`.

## Technique decision

No technique is created or promoted. `RUN-0005-003` completed the visual-anchor comparison and produced positive advisory evidence for reduced style drift, but remaining exclusion failures and the absent human verdict prevent promotion. A reusable vector or component system is the next comparison.

## Capability update

`CAP-0003` and `CAP-0004` gain evidence references only. Their statuses and confidence do not advance because the pair missed the family-consistency gate and SD-0002 has no completed reference capture.

## Next experiment (completed follow-up)

`RUN-0005-003` repeated the coordinated-response subject while conditioning on the service-health asset as the family anchor. The brief, generator, palette, square format, output count, and rubric remained fixed; the visual anchor was the changed variable.

## 2026-08-23 follow-up superseding note

Reference conditioning materially improved family control. Compared with text-only `RUN-0005-002`, `RUN-0005-003` restored the opaque warm off-white field, sparse rounded-card construction, navy outline system, restrained shadow language, semantic amber-to-teal sequence, abstraction level, and comparable density. All three independent reviewers judged `RUN-0005-001` and `RUN-0005-003` to read as one family; consensus passed style control at 3 out of 4.

The follow-up still requires revision. Three circular nodes contain recognizable head-and-torso glyphs, violating the no-people constraint, and tonal gradients remain despite the flat/no-decorative-gradient rule. The output is still a flattened PNG, so a durable brand master requires vector or component reconstruction even though the immediate prohibited-content repair is localized.

This supersedes the earlier statement that reference influence was untested for EXP-0005. Sibling-asset reference conditioning is now tested and reduced rendering-mode drift; SD-0002's formal provenance-backed reference capture remains incomplete.

## New next experiment

Reconstruct the two-asset family as reusable vector or code-native components with explicit semantic fills, stroke, radius, shadow, background, and abstract-node tokens. Compare that editable handoff with the reference-conditioned raster for fidelity and finishing effort.
