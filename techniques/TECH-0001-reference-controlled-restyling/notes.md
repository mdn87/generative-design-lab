# Notes: TECH-0001 Reference-Controlled Restyling

Status: Candidate with positive evidence

## Hypothesis

Separating structural reference control from style reference control should preserve a known composition better than prompt-only restyling, while conventional typography and finishing retain precision.

## Evidence required

- A concluded experiment with a measured conventional baseline.
- At least one positive human verdict before provisional promotion.
- Evidence across two meaningfully different inputs or experiments before reproducible promotion.
- A production-representative handoff and explicit human approval before production-useful promotion.

## Questions to resolve

- Which control methods preserve spatial relationships rather than merely broad semantics?
- How much cleanup is hidden by attractive previews?
- Which model-specific settings are implementation details rather than durable knowledge?
- Can the technique be rerun after a model or interface update without retuning from scratch?

## EXP-0001 evidence

- Human verdict: Useful for visual exploration and cross-format art-direction transfer.
- Visual references improved stylistic coherence but repeatedly leaked recognizable arcade motifs.
- One bounded source-fidelity correction repaired motif leakage and restored source-specific content.
- Landscape-to-portrait transfer preserved hierarchy and style but not strict product scale and placement.
- Promotion remains deferred because no valid measured conventional baseline exists and the owner did not explicitly approve technique promotion.
