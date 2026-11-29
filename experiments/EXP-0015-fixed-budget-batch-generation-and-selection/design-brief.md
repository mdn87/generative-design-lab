# Design Brief: EXP-0015 Fixed-Budget Batch Generation and Selection

## Decision question

Given a fixed generation budget for one asset, should the budget buy many cheap candidates or a few better ones - and does adding candidates improve the chosen result or just add selection labor?

## Audience and use

- Audience: anyone allocating a generation budget for a single asset
- Context: producing one app-icon-style badge of the Mica rover
- Intended deliverable: one selected badge, plus the evidence behind the choice
- Target application or handoff: a flat badge/icon asset

## Communication goal

Reach the best usable badge for the money, and learn the general allocation rule.

## Required structure

- Primary subject: the Mica rover as a flat, centered, circular badge
- Hierarchy: subject centered in a solid circle
- Fixed placements: centered, symmetric
- Safe areas and exclusion zones: no text anywhere
- Required crop or camera: n/a (flat illustration)
- Required dimensions: 1024x1024 candidates

## Art direction

- Style terms: bold, clean, vibrant flat-illustration app icon
- Palette: mustard/black/cyan subject on a solid circle
- Materials or texture: flat vector look
- Lighting: n/a (flat)
- References and why each is relevant: shared badge brief used by both arms

## Non-negotiable constraints

- Rights, privacy, or client-data boundary: synthetic unbranded subject
- Typography treatment: no text, no letters
- Geometry or subject fidelity: recognizable Mica (mustard body, cyan lens, treads, antenna, red triangle)
- Editing and file-format needs: preserve full batch as evidence
- Time and cost limits: ~$0.13 per arm, held equal

## Conventional baseline

A single best-effort generation (n=1) gives no choice. The comparison of interest is how a fixed budget is best split across candidates.

## Success gates

C01 usable best pick, C02 useful-result rate, C03 equal budget + cost/latency, C05 no policy/text defects are required; C04 selection burden and C06 allocation recommendation are preferred. Evidence: per-arm contact sheets, per-candidate manifests, and independent production cross-review.

## Known risks

- Cheap candidates may drift in identity (wheel-like treads) or format (squircle vs circle)
- Fewer candidates may miss a standout
- gpt-image-1 exposes no seed, so batches are not reproducible
- More candidates increase selection labor without necessarily raising the ceiling
