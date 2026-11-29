# Changelog

## Unreleased

- Added a publication check to the validator: it rejects local user names in paths, raw agent session identifiers, private network addresses, personal mail addresses, unredacted account usage lines and secret-shaped values, and reads an optional local deny-list. See `docs/publication-redactions.md`.
- Prepared the repository for public release: replaced account and machine identifiers with placeholders, left out Hero Forge-derived images and most of the private FusionAI copy, retired `BM-0002`, and added an MIT licence with a third-party notice. See `docs/publication-redactions.md`.
- Added `RES-0030` Kiln as a planned-test method reference for agent self-inspection and revision loops, verified against the repository at commit 9e6dfe0 (npm 1.2.2).
- Added `EXP-0018` comparing a Kiln-informed capture-critique-revise-verify loop against the current FusionAI closed-eval agent procedure on the Halo Stacking Shade candidates, with six predeclared criteria.
- Added draft agent-session capability audit and visual-critique contracts under `integrations/agent-revision-loop/`, unregistered with the validator until EXP-0018 shows which fields matter.

## 0.2.1 - 2026-08-23

- Added non-blocking autonomous continuation through independent advisory cross-review while preserving human final authority.
- Added deterministic advisory-review reconciliation and lifecycle consistency validation.
- Fixed run and resource scaffolds so invalid requests fail before leaving partial records.
- Corrected stale roadmap, capability evidence notes, next actions, and README guidance after the first two experiments.
- Added default protection against accidentally committing local-only experiment binaries.
- Ran `EXP-0003` on difficult object removal and preserved the observed full-frame regeneration failure from both prompt variants.

## 0.2.0 - 2026-08-22

- Added 27 external resource records covering open UI systems, ComfyUI, LTX, hosted and open-weight 3D generation, procedural 3D tools, and rented GPU infrastructure.
- Added six reusable style-direction packs and linked four contrasting directions to `EXP-0001`.
- Added a Reddit community-signal scan with conflicting claims preserved as research rather than conclusions.
- Added schemas, templates, creation helpers, cross-record validation, generated catalogs, and dashboard views for resources and style directions.
- Added explicit external-resource, licensing, reference-capture, and knowledge-promotion boundaries.
- Recorded ShapeCast as a watchlist candidate pending independent due diligence rather than treating its marketing claims as verified adoption criteria.

## 0.1.0 - 2026-08-22

- Seeded the experiment-first repository architecture.
- Added core schemas for experiments, runs, evaluations, techniques, capabilities, benchmarks, rubrics, evidence packets, and process observations.
- Added twelve capability records and a first twenty-experiment curriculum.
- Added `EXP-0001` and draft benchmark `BM-0001` for layout-preserving restyling.
- Added still-image, motion, production-readiness, and process-observation rubrics.
- Added FusionAI, Aire, and generic advisory-evaluator integration contracts.
- Added validation, record creation, progress reporting, deterministic dashboard generation, CI, and tests.
