# Failure Modes

Record failures as reusable diagnostic knowledge rather than burying them in experiment notes.

Suggested categories:

- intent misunderstanding
- composition or geometry drift
- subject and style inconsistency
- generated typography defects
- anatomy or object-structure defects
- temporal flicker, warping, or identity drift
- camera-motion instability
- edge, mask, and compositing artifacts
- upscale hallucination or detail replacement
- workflow reproducibility loss
- metadata, seed, or version loss
- excessive cleanup burden
- cost or latency failure
- licensing, privacy, or policy mismatch

Each page should include symptoms, detection method, likely causes, mitigations, counterexamples, and linked experiment evidence.

Recorded pages:

- [Cross-asset rendering-mode drift](cross-asset-rendering-mode-drift.md)
- [Full-frame regeneration during a local edit](full-frame-regeneration-during-local-edit.md)
- [Product regeneration during background replacement](product-regeneration-during-background-replacement.md)
- [SVG internal references render as blank output](svg-use-reference-renderer-compatibility.md)
- [A visible hosted model may not be an authorized capability](hosted-model-visible-but-write-scope-missing.md)
- [Keying a graduated studio background leaves shadow and edge residue](graduated-background-key-leaves-residue.md)
- [Hosted image batches are not reproducible without a seed](hosted-image-batch-has-no-seed.md)
