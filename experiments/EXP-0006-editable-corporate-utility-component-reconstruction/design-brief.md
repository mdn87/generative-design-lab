# Design Brief: EXP-0006 Editable Corporate Utility Component Reconstruction

## Decision question

Can one deterministic SVG component system reconstruct the EXP-0005 service-health and coordinated-response family while eliminating prohibited people and gradients and producing a genuinely editable handoff?

## Baseline

- Visual anchor: `RUN-0005-001` service-health raster.
- Strongest coordinated-response raster: `RUN-0005-003`.
- Known baseline strengths: coherent palette, rounded-card language, hierarchy, spacing, and family resemblance.
- Known baseline failures: person-like node glyphs, tonal gradients, flattened PNG delivery, and no reusable semantic components.

## Required component system

- One Python standard-library generator and one shared semantic token set.
- Two 1254 x 1254 SVG outputs: service health and coordinated response.
- Named groups and editable SVG primitives with no embedded raster, visible text, gradients, filters, scripts, masks, or external resources.
- Solid warm off-white background; deep navy outlines; teal success; amber attention; pale-blue support surfaces; medium radii; comfortable spacing; simple offset shadows.
- Nonhuman team nodes made from abstract circles and dots only.
- A machine-readable manifest listing tokens, components, outputs, exclusions, and validation results.

## Comparison boundary

The code-native outputs need not pixel-trace the generated rasters. They must preserve the two communication subjects and the successful family-level visual logic while improving exclusion control, structural editability, reproducibility, and handoff.

## Review protocol

Render both SVGs to PNG for visual cross-review, inspect the SVG source and element inventory, and rerun the generator to prove identical hashes. Advisory review may record production-readiness evidence but cannot set `human_verdict`, promote the style direction or a technique, or advance a capability.
