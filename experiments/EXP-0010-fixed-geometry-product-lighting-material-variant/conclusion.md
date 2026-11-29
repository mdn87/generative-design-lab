# Conclusion: EXP-0010 Fixed-Geometry Product Lighting and Material Variant

Status: Evaluating

## Outcome

RUN-0010-001 produced a polished charcoal-metal, cool low-key variant from the accepted EXP-0009 source. The advisory consensus recommends `revise`: the image succeeds as concept-direction evidence, but it does not demonstrate a source-authoritative fixed-geometry edit. `human_verdict` remains `null`.

## What the evidence showed

- All reviewers found one blank smoked display, one orange knob, exactly five front vents, one right-side USB-C port, the broad rear-high wedge, the front-right camera family, and the intended hierarchy.
- The shell clearly changed from warm-white polymer to charcoal metal, and the studio changed from warm high-key to restrained cool low-key. The orange knob and blank display retained their identities.
- Two reviewers found thin but meaningful reconstruction around protected silhouette and feature contours. One reviewer accepted the semantic geometry because no macro feature moved or disappeared.
- The shell's visible grain is coarser and more organic than a tightly controlled industrial bead-blast.
- The source and variant are fully opaque 1254 x 1254 PNGs. Their hashes remained unchanged, and the variant received zero post-generation retouch.

## Gate result

- C01: not demonstrated for source-authoritative geometry. Macro silhouette, camera, crop, and pose remain coherent, but registered contour evidence shows reconstruction.
- C02: partially demonstrated. Inventory and apparent placement pass; exact protected feature-edge preservation does not.
- C03: pass. The requested material and lighting direction is clear, with minor texture-control reservations.
- C04: pass. No text, logo, UI, new function, prop, or major visible artifact was introduced.
- C05: pass after evidence repair. Source, variant, dimensions, opacity, hashes, timing availability, cost availability, and zero-retouch provenance are recorded.

## Evidence integrity recovery

Preliminary comparison builds preserved ImageMagick PNG time metadata, so derived hashes changed between executions even though the source and variant did not. One timed diagnostic rerun was also interrupted. The comparison script now strips derived metadata; two complete executions reproduced all derived PNGs and the manifest byte-identically. The failed preliminary behavior remains recorded in the run notes.

## Conditions of use

Use the result for early art-direction discussion, mood selection, or campaign concept review where semantic product consistency is sufficient. Do not use it as an approved-geometry render, engineering reference, dimensional review, material approval, or a source-faithful production derivative.

## Durable lesson

Detailed preservation language can keep identity, inventory, and broad camera stable without making a whole-image edit source-authoritative. When product geometry is approved, hold it outside the generator with a hard mask, separate plate, compositing workflow, or editable 3D relighting path.

## Failure knowledge

- Extended `full-frame-regeneration-during-local-edit.md` with EXP-0010 contour evidence.
- Extended `product-regeneration-during-background-replacement.md` to cover material-and-lighting edits.
- Added `derived-png-metadata-breaks-byte-reproducibility.md` for time-metadata hash drift and deterministic export controls.

## Technique decision

No technique record was created. Repository policy requires a positive human verdict before provisional promotion.

## Capability update

EXP-0010 adds advisory boundary evidence to CAP-0005, but status and confidence remain unchanged. It supports concept-level art-direction variation while failing to establish exact geometry control.

## Next experiment

Repeat this same appearance change with the product pixels held source-authoritative through hard masks or compositing. Compare protected contour pixels, contact shadow integration, correction effort, and downstream editability against RUN-0010-001.
