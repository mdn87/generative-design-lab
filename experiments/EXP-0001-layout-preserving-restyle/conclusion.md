# Conclusion: EXP-0001 Layout-Preserving Restyle

Status: Concluded

## Decision

- Human verdict: Useful
- Confidence: 0.8, documented estimate from the owner's unequivocal positive judgment rather than a supplied numeric score
- Decision owner: Matthew Newman
- Date: 2026-08-22

The selected workflow is useful for rapid visual exploration and carrying one art direction from landscape to portrait. The owner selected `RUN-0001-004` for transfer and judged the corrected portrait in `RUN-0001-006` to look great.

## Evidence reviewed

- `RUN-0001-002`: Fully captured prompt-only landscape restyle
- `RUN-0001-003`: Reference-controlled landscape restyle
- `RUN-0001-004`: Bounded landscape source-fidelity correction selected by the owner
- `RUN-0001-005`: Portrait transfer
- `RUN-0001-006`: Bounded portrait layout-fidelity correction
- Advisory evaluations `EVAL-0001-001` through `EVAL-0001-005`

## Baseline comparison

The submitted baseline candidate used ChatGPT for most of the work and was reclassified as `RUN-0001-001`. The original layout therefore remains the visual baseline, but no uncontaminated manual-time baseline exists. The experiment cannot support a time-savings claim.

## Blocking failures

- Strict portrait product scale and placement did not clearly meet the predeclared tolerance.
- Outputs are flattened art-direction comps rather than editable production masters.
- Exact model revision, seed, and direct cost were not exposed by the built-in generation tool.

These failures limit production claims but do not overturn the owner's positive visual-exploration verdict.

## Conditions of use

- Use for visual exploration and cross-format style direction.
- Review product geometry and source-layout drift before carrying a result into production.
- Remove reference-specific motifs when they leak into the scene.
- Rebuild precision typography and production layers only when the deliverable requires them.

## Durable lesson

Treat source layout, source-specific product content, and visual style as separate control roles. Visual references improve stylistic coherence but can also leak their objects and motifs. A bounded source-fidelity correction can repair that leakage without restarting art direction.

## Failure knowledge

- Prompt exclusions alone did not reliably prevent recognizable arcade motifs from appearing.
- Cross-format transfer preserved hierarchy and style more reliably than exact product scale and placement.
- Starting generation before measuring a conventional baseline permanently removes an unbiased productivity comparison for that input.

## Technique decision

`TECH-0001` gains positive evidence from this concluded experiment but remains a candidate. A valid measured conventional baseline and explicit technique-promotion approval are still missing.

## Capability update

No linked capability is promoted to `demonstrated` from this experiment. The evidence supports continued practice in controlled composition, reference and style control, and experiment design.

## Next experiment

Run a masked or composited source-locking experiment only if exact product geometry, strict layout tolerance, or editable production handoff becomes the decision question.
