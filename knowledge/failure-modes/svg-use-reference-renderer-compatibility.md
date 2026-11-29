# SVG renderer compatibility can invalidate valid source

## Symptom

An SVG is structurally valid, but a production renderer ignores a layout feature or referenced asset. Output may be fully transparent, omit a linked raster, or clip text that the source declares as fitted. Downstream structure checks and image metrics can then approve source intent while the delivered render is unusable.

## Detection

Check rendered content before quality metrics. Record dimensions, opaque-pixel count, unique RGBA color count, and expected-image regions. Measure the rendered bounds of critical text instead of trusting SVG fitting attributes. For linked rasters, compare an uncovered rendered crop to the source pixels and require a local, resolvable handoff path.

A nominally opaque design with zero opaque pixels, a missing source-image crop, or text beyond its protected zone is a tooling failure even when the SVG parses and contains the intended elements.

## Observed cause

ImageMagick 7.1.2-0 delegated SVG rendering to RSVG 2.40.20 in both observed experiments:

- In `RUN-0007-001`, the delegate ignored SVG2 `href` attributes on `<use>` elements. Changing internal references to `xlink:href` with `xmlns:xlink` rendered the intended artwork.
- In `RUN-0008-002`, the delegate ignored `textLength`, so an exact headline rendered beyond the protected zone and canvas.
- In `RUN-0008-003`, a cross-run relative PNG href did not render even after typography fitting was corrected. An absolute file URI proved the raster itself was valid; a byte-identical same-directory snapshot with a basename-only href corrected the handoff in `RUN-0008-004`.

## Recovery

Preserve failed SVGs, preview hashes, renderer versions, and diagnostic output. Add render-sanity gates before image-derived metrics and critical text-bound checks after rendering. Bundle linked assets at a stable local path and verify their bytes against source evidence. Make the smallest compatibility change required by the declared renderer, then record it as a superseding run rather than rewriting the failed run.

## Evidence

- `EXP-0007`
- `RUN-0007-001`
- `RUN-0007-002`
- `experiments/EXP-0007-deterministic-seamless-pattern-and-scale-test/runs/RUN-0007-001/output/failure-analysis.json`
- `EXP-0008`
- `RUN-0008-002`
- `RUN-0008-003`
- `RUN-0008-004`
- `experiments/EXP-0008-typography-safe-retro-interface-poster/runs/RUN-0008-002/output/failure-analysis.json`
- `experiments/EXP-0008-typography-safe-retro-interface-poster/runs/RUN-0008-003/output/failure-analysis.json`
