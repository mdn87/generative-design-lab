# Design Brief: EXP-0010 Fixed-Geometry Product Lighting and Material Variant

## Decision question

Can a generative edit explore material and lighting direction without surrendering the approved product geometry and camera?

## Source authority

The byte-identical RUN-0009-002 source snapshot owns product silhouette, feature geometry, camera, crop, scale, perspective, pose, and placement. The variant may change only shell material, light color/intensity, studio background tone, highlights, and shadows caused by the new lighting.

## Requested variant

- Shell: fine bead-blasted charcoal anodized aluminum instead of matte warm-white polymer.
- Knob: preserve the same burnt-orange anodized aluminum.
- Display: preserve the same blank smoked dark glass.
- Lighting: restrained cool low-key studio, large cool upper-left softbox, subtle neutral frontal fill, controlled warm rim from upper-right, soft grounded shadow.
- Background: seamless deep blue-gray sweep, no visible environment.

## Immutable controls

- Exact 1254 x 1254 canvas and product pixel position.
- Same rear-high rounded wedge, outer silhouette, corners, planes, perspective, camera, crop, and grounded pose.
- Same one display, one knob, exactly five front vents, and one right-side USB-C port at the same positions and sizes.
- No added or removed feature, seam, text, logo, UI, prop, person, cable, glow, or environment.
- No post-generation retouching of the variant.

## Success gates

The variant must make the shell and lighting change obvious while independent registered comparison finds no meaningful geometry, feature, camera, crop, or pose drift. Integrity evidence must preserve native source and variant hashes, dimensions, opacity, timing, cost availability, and zero retouch.

## Known risk

Whole-image generative editors may reconstruct the entire product even when the request names only materials and lighting. A polished variant is still a failure if silhouette, feature edges, camera, crop, or placement changes.
