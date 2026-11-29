# Design Brief: EXP-0016 End-to-End AI-Assisted Deliverable

## Decision question

For a complete deliverable, which parts of the workflow should be generative AI and which must stay conventional - and is the integrated result production-quality?

## Audience and use

- Audience: a team deciding how far to trust AI in a real deliverable
- Context: a product-launch hero for the Mica rover
- Intended deliverable: one finished 16:9 hero with headline, subhead, and CTA
- Target application or handoff: web/marketing hero, with editable layers

## Communication goal

Communicate "Mica: autonomous ground scout - preorder" as a premium, confident launch image.

## Required structure

- Primary subject: the Mica rover (AI, transparent), placed right
- Hierarchy: headline -> subject -> subhead/CTA
- Fixed placements: type-safe zone in the left third
- Safe areas and exclusion zones: keep the subject out of the type zone
- Required crop or camera: 16:9 landscape, 1600x900
- Required dimensions: 1600x900

## Art direction

- Style terms: premium, cinematic, dark tech launch hero
- Palette: navy/teal atmosphere, mustard/cyan subject, mustard accents
- Materials or texture: matte body, glass lens, atmospheric haze
- Lighting: dark backdrop with teal rim; subject studio-lit
- References and why each is relevant: the Mica identity established across prior experiments

## Non-negotiable constraints

- Rights, privacy, or client-data boundary: synthetic unbranded subject, original type/layout
- Typography treatment: real editable vector type, finished conventionally (no AI text)
- Geometry or subject fidelity: Mica identity preserved
- Editing and file-format needs: preserve separable layers + hashes; deterministic assembly
- Time and cost limits: a few cents of generation plus local finishing

## Conventional baseline

Source or shoot the product, cut it out, source/build a backdrop, set type, lay out, export - typically a multi-hour designer task plus any photography or licensing.

## Success gates

C01 intent, C02 composition, C03 hierarchy, C04 defects (incl. no garbled AI text), C06 handoff/editability, and C07 documentation are required; C05 style is preferred. Evidence: the finished deliverable, layer manifest, editable type SVG, AI-contribution ledger, and independent still-image cross-review.

## Known risks

- AI backdrops do not reliably reserve a clean type zone (mitigated by a conventional scrim)
- AI text is unreliable, so all type is conventional
- Subject/backdrop lighting mismatch
- Flattened final losing editability (mitigated by preserving layers + editable type source)
