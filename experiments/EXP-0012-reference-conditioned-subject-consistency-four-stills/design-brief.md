# Design Brief: EXP-0012 Reference-Conditioned Subject Consistency Across Four Stills

## Decision question

Whether a deterministic model sheet is sufficient to keep one synthetic subject recognizable across independently generated views and actions.

## Audience and use

- Audience: concept designer and previsualization team.
- Context: subject exploration before storyboard or motion generation.
- Intended deliverable: four equal-size stills and a review contact sheet.
- Target application or handoff: concept selection, not engineering approval.

## Communication goal

The four images must read as the same Mica rover photographed from different views, not four related rover designs.

## Required structure

- Primary subject: Mica as defined by the editable model sheet.
- Hierarchy: subject first, neutral cyclorama second.
- Required views: hero front-left, strict side, elevated rear, and close low front scan.
- Required delivery: square native image and 1024 x 1024 review export per view.

## Art direction

- Style: grounded cinematic industrial-design concept render.
- Palette: mustard body, black treads/antenna, cyan lens, red triangle, pale blue-gray background.
- Materials: matte painted metal, rubber, smoked lens housing.
- Lighting: large cool upper-left softbox with neutral fill.
- Reference: only the deterministic synthetic Mica model sheet.

## Non-negotiable constraints

- Rights boundary: synthetic assets only.
- Typography: no text or logo.
- Subject fidelity: preserve every visible invariant and add no feature.
- Editing: native evidence plus deterministic square exports/contact sheet; zero semantic retouch.
- Limit: four generations, one per view, with no aesthetic retry loop.

## Conventional baseline

The EXP-0011 shared-canvas sheet is the prior workflow baseline. It preserved identity but coupled all frames to one unequal layout and did not test independent generations.

## Success gates

See C01-C05 in `experiment.json`: identity, declared views, style family, artifacts/exclusions, and evidence integrity.

## Known risks

- The model sheet may be treated as loose inspiration and features may drift.
- Rear and side views may invent ports, lights, or tread geometry.
- Independent images may diverge in realism, body proportions, background, or lens design.
- The service may ignore requested dimensions; preserve native outputs and normalize separately.
