# Design Brief: EXP-0009 Rough CAD Product Visualization Fidelity

## Decision question

Does a dimensioned rough-CAD image materially improve controlled product visualization over the same written specification without a visual reference?

## Audience and use

- Audience: industrial designers and product-marketing teams evaluating an early enclosure direction.
- Context: synthetic desktop air-quality sensor concept before detailed CAD or production photography.
- Intended deliverable: one square studio visualization suitable for geometry and art-direction discussion, not manufacturing approval.
- Target handoff: screen review and campaign-concept planning; print, engineering, and regulatory uses are excluded.

## Communication goal

The viewer should immediately understand a compact, friendly desktop sensor with an intentional wedge silhouette, one display, one primary control, and a clean warm-material system. The render must clarify the concept without inventing extra product functions.

## Required structure

- Product: synthetic Aster Sense Mini desktop sensor.
- Body: rounded wedge, 160 mm wide by 100 mm deep, 28 mm high at front and 52 mm at rear, 18 mm plan corner radius.
- Feature inventory: one blank 82 x 42 mm smoked display on the left/top; one 24 mm orange knob on the right/top; exactly five centered vertical front vents; one USB-C port on the visible right side near the rear.
- Camera: three-quarter front-right, approximately 50 mm equivalent, 35 degree azimuth, 22 degree elevation, zero roll.
- Framing: full product, centered with clear margin, 1024 x 1024 square.

## Art direction

- Style terms: clean, warm, precise, approachable, production-oriented.
- Materials: matte warm-white polymer shell, blank smoked dark glass, anodized burnt-orange aluminum knob.
- Background: seamless warm light-gray studio sweep.
- Lighting: large upper-left softbox, soft frontal fill, grounded shadow down-right.
- Reference: immutable synthetic product spec and rough-CAD sheet created inside EXP-0009.

## Non-negotiable constraints

- Synthetic geometry only; no client data, third-party product, brand, logo, or proprietary CAD.
- No visible typography, display UI, symbols, icons, labels, certification marks, or watermark.
- No additional buttons, knobs, ports, speakers, vents, seams, cables, hands, people, packaging, or props.
- RUN-0009-001 receives the written contract only. RUN-0009-002 receives identical written constraints plus the rough-CAD preview.
- Do not retouch generated pixels after either run.
- Preserve apparently attractive geometry drift as failure evidence rather than repairing the accepted image.

## Baseline

No conventional CAD-rendering time baseline was captured. RUN-0009-001 is the in-experiment baseline for a text-only generative visualization. Time, cost, and revision comparisons to CAD rendering remain unknown.

## Success gates

The guided run must preserve the rounded wedge silhouette, higher rear, exact display/knob/five-vent/one-port inventory, three-quarter front-right camera, material assignments, blank display, no extra visible feature, full opaque square output, and no post-generation edit. Independent review must prefer it over the text-only baseline for combined geometry, feature, and camera fidelity without a studio-quality regression.

## Known risks

- The model may convert the wedge into a constant-height slab or speaker-like appliance.
- It may add display content, logos, extra buttons, indicator lights, seams, or duplicate ports.
- Vent count and placement may drift even when the overall product looks plausible.
- The requested front-right camera may mirror the product or hide the right-side port.
- Materials may bleed between shell, display, and knob.
- The rough-CAD sheet may be copied as a diagram instead of interpreted as a studio product.
- One successful image does not establish generative repeatability because the hosted service exposes no seed or model revision.
