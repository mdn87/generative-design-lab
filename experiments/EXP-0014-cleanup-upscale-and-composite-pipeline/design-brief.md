# Design Brief: EXP-0014 Cleanup, Upscale, and Composite Pipeline

## Decision question

For a product-hero deliverable, should the subject be generated on a studio background and cut out, or generated with a transparent background - and does either path hand off cleanly enough to prefer over conventional retouching?

## Audience and use

- Audience: design/production team choosing a finishing workflow
- Context: a marketing product-hero composite with a headline
- Intended deliverable: a 1600x1000 composite of the Mica rover on a brand plate
- Target application or handoff: web/print hero with a reserved headline zone

## Communication goal

The product should sit cleanly on the brand plate with a premium finish and a clear, unobstructed space for a headline.

## Required structure

- Primary subject: the Mica rover, unchanged
- Hierarchy: subject on the right, headline space on the left
- Fixed placements: type-safe zone in the left 40% (x 96..600)
- Safe areas and exclusion zones: keep the subject and its shadow out of the type zone
- Required crop or camera: n/a (finishing only)
- Required dimensions: 1600x1000

## Art direction

- Style terms: premium dark brand plate with a subtle teal glow echoing the lens
- Palette: navy/teal plate, mustard accent bar, mustard/black/cyan subject
- Materials or texture: subtle unified film grain across subject and plate
- Lighting: subject lit by its own render; plate glow placed behind the subject
- References and why each is relevant: the generated Mica artifact is the finishing input

## Non-negotiable constraints

- Rights, privacy, or client-data boundary: synthetic unbranded subject, original plate
- Typography treatment: no baked-in type; a reserved zone only
- Geometry or subject fidelity: subject unchanged by finishing
- Editing and file-format needs: deterministic, reproducible, layered evidence
- Time and cost limits: keep total direct cost to a few cents of generation

## Conventional baseline

Manual pen-tool/select-subject mask of a studio render, edge and shadow cleanup, upscale, composite, color and grain match - typically 20-40 minutes of skilled retouch for a graduated backdrop with a soft contact shadow.

## Success gates

C01 cleanup burden, C02 repeatability, C03 cost/latency, C04 handoff, C05 policy/licensing are required; C06 decision value is preferred. Evidence: source, intermediate layers, final composites, deterministic hashes, and independent production cross-review.

## Known risks

- Keying a graduated studio background leaves shadow/edge residue (high cleanup burden)
- Upscale can soften or hallucinate detail
- Grain mismatch between subject and plate
- The subject or its shadow intruding into the type-safe zone
