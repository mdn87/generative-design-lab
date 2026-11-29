# Product regeneration during background replacement

## Symptom

A background-edit result looks polished and keeps the product recognizable, but side-by-side inspection shows that the generator has redrawn product-specific geometry, materials, seams, controls, wheel construction, or other identifying details.

This is easy to miss because scene integration, copy, lighting, and overall composition may all look successful.

## Detection

Compare the source and output at the same relative scale. Check silhouette landmarks first, then mechanical junctions, repeated parts, panel lines, fasteners, surface seams, labels, reflections, and contact geometry. Treat a recognizable product as insufficient evidence of a preserved product.

## Likely cause

A whole-image generative edit treats the named product as semantic guidance rather than immutable pixels. Detailed preservation language can reduce compositional drift but does not establish a hard pixel boundary or guarantee feature correspondence.

## Mitigation

- Mask the product and approved typography out of the generative edit.
- Generate a separate background plate, then composite the unchanged source product over it.
- Use conventional edge, shadow, reflection, and color-spill finishing around the preserved product.
- Require side-by-side geometry review before judging scene polish or style.

## Counterexample

Loose concept art may accept a product reinterpretation when the goal is mood exploration rather than accurate representation. Record that as art-direction imagery, not controlled background replacement.

## Evidence

- `EXP-0002`
- `RUN-0002-001`
- `RUN-0002-002`
- `EVAL-0002-001`
- `EVAL-0002-002`
- `EXP-0010`
- `RUN-0010-001`
- `EVAL-0010-004`

`EXP-0010` extends this evidence from background replacement to material and lighting edits. The requested appearance change succeeded and the feature inventory remained recognizable, yet protected product contours were still reconstructed. Use the result for concept direction, not approved-geometry production.
