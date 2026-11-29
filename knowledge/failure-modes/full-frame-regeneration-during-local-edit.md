# Full-frame regeneration during a local edit

## Symptom

The requested object disappears and the result looks coherent, but comparison with the source shows that protected content outside the target region has been redrawn. Canvas dimensions, product geometry, object placement, small details, and texture may change even when the prompt says to modify only one object.

## Detection

Compare source and output at matched scale before judging polish. Check canvas dimensions and aspect ratio first, then landmarks outside the target region: typography, product edges, control layouts, repeated objects, small props, and crop boundaries.

## Likely cause

A whole-image generative editor treats preservation language as semantic guidance rather than an immutable pixel boundary. More detailed invariant lists can improve intent communication without changing that underlying edit mechanism.

## Mitigation

- Use an explicit hard mask when the editor exposes one.
- Generate a separate clean plate, then composite unchanged source objects and typography over it.
- Preserve the source canvas and normalize any generated plate before compositing.
- Reject a localized-edit claim when protected landmarks change, even if the overall result remains attractive.

## Counterexample

Full-frame regeneration may be acceptable for loose concept exploration when only the removed object's absence and overall mood matter. Record that as concept imagery rather than source-faithful retouching.

## Evidence

- `EXP-0003`
- `RUN-0003-001`
- `RUN-0003-002`
- `EVAL-0003-007`
- `EVAL-0003-008`
- `EXP-0004`
- `RUN-0004-001`
- `RUN-0004-002`
- `EVAL-0004-007`
- `EVAL-0004-008`

`EXP-0004` reproduces the failure on canvas extension rather than object removal. Even an explicit immutable-center-band instruction produced a new full-frame advertisement, showing that preservation language alone did not establish a source-authoritative region.

`EXP-0010` reproduces the same mechanism during a product material-and-lighting change. The edit preserved the product's semantic feature inventory and broad camera, but registered review found reconstructed protected contours around the silhouette, display, knob, vents, and USB-C port. A visually consistent product is therefore not evidence of fixed source geometry.

- `EXP-0010`
- `RUN-0010-001`
- `EVAL-0010-004`
