# Hosted image size requests may not match native output

## Symptom

An image request declares exact pixel dimensions, but the hosted service returns a different native resolution with the correct aspect ratio. Treating the prompt as evidence of output dimensions creates a false handoff claim.

## Detection

Inspect every returned file before downstream use. Record native width, height, channels, opacity, byte size, and hash independently of requested parameters. Reject or explicitly normalize output when the delivery contract requires a different size.

## Observed cause

Both `RUN-0009-001` and `RUN-0009-002` requested 1024 x 1024 images and received fully opaque 1254 x 1254 PNGs from the built-in hosted image-generation service. The service exposed no native-size selection record or model revision explaining the difference.

## Recovery

Preserve the service-native output unchanged. If exact delivery pixels matter, create a separate deterministic export with a tracked transform, source-integrity check, output hash, and retouch count. Do not relabel the normalized file as the native generation.

## Evidence

- `EXP-0009`
- `RUN-0009-001`
- `RUN-0009-002`
- `experiments/EXP-0009-rough-cad-product-visualization-fidelity/runs/RUN-0009-001/output/output-manifest.json`
- `experiments/EXP-0009-rough-cad-product-visualization-fidelity/runs/RUN-0009-002/output/output-manifest.json`
