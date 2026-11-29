# Working Notes: EXP-0010 Fixed-Geometry Product Lighting and Material Variant

- The source snapshot is byte-identical to RUN-0009-002 and remained unchanged through generation and comparison.
- The hosted edit returned one fully opaque 1254 x 1254 PNG after 23.8 seconds; direct cost, model revision, and seed were not exposed.
- Preliminary derived PNG hashes changed because ImageMagick retained time metadata. One timed rerun was interrupted after rewriting derived files. Neither event changed source or variant bytes.
- Adding `-strip` to every derived PNG write made two consecutive complete comparison builds byte-identical.
- Cross-review split on semantic versus exact geometry: all reviewers accepted identity and inventory, while two rejected source-authoritative contour fidelity.
