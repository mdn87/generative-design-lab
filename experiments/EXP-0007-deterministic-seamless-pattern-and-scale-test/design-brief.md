# Design Brief: EXP-0007 Deterministic Seamless Pattern and Scale Test

## Decision question

Can explicit periodic motif wrapping produce an editable SVG repeat with no numerical or visible seams at small, medium, and large scales?

## Pattern direction

Create a calm geometric "signal garden" pattern from rounded leaves, orbit dots, capsules, and connecting curves. Use a warm off-white ground, deep navy structure, teal primary motifs, amber accents, and pale-blue supporting marks. The result should feel suitable for a digital-product background or packaging liner without implying a material texture.

## Required wrap cases

- One motif centered on the left edge with an identical counterpart on the right edge.
- One motif centered on the top edge with an identical counterpart on the bottom edge.
- One corner motif duplicated at all four corners.
- At least one uninterrupted interior motif to establish rhythm away from the seams.

## Outputs

- Editable 256 x 256 source tile SVG.
- Three editable 768 x 768 repeated SVG fields at 96, 192, and 256 pixel repeat sizes.
- Deterministic PNG previews for the source tile and all repeated fields.
- Component manifest and numerical metrics covering wrap completeness, element inventory, exact pixel periodicity, seam-gradient prominence, hashes, timing, and cost.

## Construction rules

- The tile uses named groups and reusable definitions built from editable paths, circles, and rounded rectangles.
- Boundary-crossing motifs have explicit periodic counterparts; a repeated field must not rely on hiding an unmatched edge.
- Geometry and color roles scale from one normalized source rather than separate hand-tuned assets.
- No embedded raster, visible text, font, script, filter, mask, or external dependency.

## Acceptance boundary

Automated metrics establish periodic construction and pixel repeatability. Independent advisory review judges visible seams, rhythm, density, scale behavior, and handoff quality. Neither may set `human_verdict` or advance a capability.

## Conventional baseline

The normal vector workflow duplicates motifs across opposite tile edges, previews a repeated field, and repairs discontinuities by eye. This experiment has no measured conventional time baseline, so time, cost, and revision values remain `null` rather than estimated.

## Success gates

The field must repeat with zero RGBA mismatch at each declared period, wrap mappings must be complete, seam gradients must remain below the internal 95th-percentile gradient, the three scales must remain visually coherent, and tracked outputs must reproduce byte-identically.

## Known risks

- Edge clones may be mathematically paired but visually reveal a grid.
- The smallest scale may collapse stroke and gap detail.
- The largest scale may expose sparse or awkward negative space.
- Renderer antialiasing may introduce periodic pixel mismatch even when vector geometry is periodic.
- A technically seamless result may still feel mechanical or lack production-appropriate density.
