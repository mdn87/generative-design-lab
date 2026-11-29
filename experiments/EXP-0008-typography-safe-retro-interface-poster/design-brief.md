# Design Brief: EXP-0008 Typography-Safe Retro Interface Poster

## Decision question

Does an image-only generation plus conventional typography finish produce a more accurate, legible, and editable poster than asking the image model to render the complete poster?

## Audience and use

- Audience: product and design-systems practitioners.
- Context: synthetic evening event promoted through a portrait digital poster.
- Intended deliverable: 1024 x 1536 campaign poster plus editable type layout.
- Target application or handoff: screen campaign placement with future print adaptation possible but not tested here.

## Communication goal

The viewer should immediately read the event name, understand that it concerns design systems after dark, and find the date and venue without decoding the central imagery. The mood should feel warm, tactile, mechanical, playful, and printed.

## Required structure

- Primary imagery: one abstract retro control machine made from dials, switches, signal arcs, punched shapes, and hard offset shadows; no people.
- Hierarchy: event name, descriptor, central machine, then date and venue.
- Headline zone: x=80..944, y=80..480.
- Subject zone: x=120..904, y=460..1240.
- Details zone: x=80..944, y=1240..1456.
- Required dimensions: 1024 x 1536 pixels, portrait.

## Art direction

- Style terms: warm, tactile, printed, mechanical, playful, controlled.
- Palette: warm paper neutral, deep ink navy, burnt orange, mustard, muted teal, and pale blue.
- Materials or texture: restrained screen-print grain and paper tooth; no distress over type-safe zones.
- Lighting: graphic rather than photographic, with hard offset shadows.
- Reference: immutable SD-0003 v0.2.1 snapshot; no third-party layout or image reference.

## Non-negotiable constraints

- Rights boundary: synthetic event and imagery only.
- Exact copy, once each: `SIGNAL / NOISE`; `DESIGN SYSTEMS AFTER DARK`; `OCT 17 · 7 PM`; `ORBIT HALL · DETROIT`.
- RUN-0008-001: the model receives the exact copy and renders the full poster; no text repair.
- RUN-0008-002: the model receives no copy and must render no letters, words, numbers, glyphs, logos, labels, signage, captions, or watermark.
- RUN-0008-002 typography must remain editable SVG text with deterministic placement and recorded fonts.
- Do not retouch generated bitmap pixels after either generation.

## Conventional baseline

No conventional poster-design time baseline was captured. RUN-0008-001 is the experiment's within-run baseline for delegating the complete poster to an image model. Unmeasured labor and cost values remain `null` or unknown.

## Success gates

The separated final must contain the exact four text strings once each, preserve both type zones, meet 4.5:1 declared text contrast, retain a clear hierarchy, use editable SVG text, improve handoff over the flattened baseline, and reproduce deterministically from the same background without bitmap retouching.

## Known risks

- The whole-poster baseline may misspell, omit, duplicate, or invent text.
- The image-only background may still generate text-like marks.
- The central subject may intrude into protected type zones.
- Conventional type surfaces may look pasted on instead of integrated.
- Display typography may lose legibility through novelty or low contrast.
- External raster linkage may make the SVG handoff incomplete if provenance is not recorded.
