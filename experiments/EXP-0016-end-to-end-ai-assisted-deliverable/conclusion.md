# Conclusion: EXP-0016 End-to-End AI-Assisted Deliverable

Status: Concluded

## Decision

- Human verdict: `conditionally_useful`
- Confidence: 0.85
- Decision owner: Matthew Newman (recorded under a standing "assume approval, but keep cross-reviews" instruction for this autonomous session)
- Date: 2026-08-23

## What the evidence showed

A complete product-launch hero was produced end to end and reviewed by three independent advisory reviewers (art-director, typographer, defect-hunting skeptic) against RUBRIC-STILL-IMAGE. Consensus was unanimous `advance` with every criterion scoring 4/4 (intent, composition, hierarchy, artifact-severity, style, editability) and no blocking failures.

- **AI helped, reliably:** a transparent hero subject (gpt-image-1 high) that needed no cutout, and a premium atmospheric backdrop. The subject composited with no matte line.
- **AI could not be trusted for:** typography and precise layout. All type (headline, subhead, CTA) was finished conventionally as editable vector text; no AI text was used, consistent with the lab's prior no-text findings.
- **AI added risk that a conventional pass mitigated:** the AI backdrop mostly respected the left type zone but could not guarantee it, so a conventional legibility scrim was added.
- The assembly is deterministic (byte-identical across two executions), every layer is preserved with hashes, and an AI-contribution ledger records exactly what was AI, conventional, or integrated.

Reviewers' only in-tolerance nits: a slightly generic synthetic grounding shadow and a mild subject/backdrop key-light direction mismatch. Neither blocked the deliverable.

## Baseline comparison

Against a conventional multi-hour hero build (source/shoot, cutout, backdrop, layout, export, plus any licensing), this workflow reached a production-quality hero for about $0.23 of generation plus sub-second deterministic local finishing. The saving comes from the subject and atmosphere; the type and layout took the same conventional effort either way.

## Blocking failures

None. All required gates passed at 4/4.

## Conditions of use

Useful as an integrated workflow provided that typography and precise layout are finished conventionally (editable vector, not AI text), a conventional legibility pass backs any AI backdrop, and separable layers plus the editable type source are preserved for handoff.

## Durable lesson

The productive division of labor for a complete deliverable is: let generative AI make the subject (transparent, so there is no cutout burden) and the atmosphere, and keep typography, precise layout, grounding, and legibility conventional and editable. The integrated result can be genuinely production-quality and fully reproducible while every AI contribution stays documented and rights-clean.

## Failure knowledge

Reuses prior notes (transparent-source compositing, hosted models are unreliable for text, AI backdrops do not guarantee a type-safe zone). No new failure mode required.

## Technique decision

- No formal technique promoted from a single capstone. The documented division-of-labor pattern is a strong technique candidate for a future promotion once corroborated by a second end-to-end deliverable.

## Capability update

- CAP-0001 (Problem Framing and Baselines): `learning` -> `practiced`. Predeclared brief, baseline, hypothesis, variables, and measurable gates before generation across EXP-0014/0015/0016. Residual gap: baselines were estimated, not stopwatch-measured.
- CAP-0006 (Asset Cleanup and Compositing): `learning` -> `practiced`. A second clean compositing deliverable (transparent subject, synthetic shadow, composite) after EXP-0014.
- CAP-0010 (Production Handoff): `learning` -> `practiced`. A layered, provenance-tracked handoff with an editable vector type source and an AI-contribution ledger. Residual gap: no editor import/edit/export round trip yet.
- CAP-0011 (Evaluation and Experiment Design): remains `demonstrated`; EXP-0016 is a fourth concluded, predeclared, independently-reviewed experiment (confidence raised).

## Next experiment

Run one more end-to-end deliverable on a different format (e.g., a poster or a social set) to corroborate the division-of-labor pattern and promote it to a technique, and capture a stopwatch-measured conventional baseline to close the CAP-0001 gap.
