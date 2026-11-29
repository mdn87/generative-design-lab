# Cross-asset rendering-mode drift

## Symptom

Individually plausible assets repeat broad colors or rounded shapes but do not read as one system. Background treatment, abstraction level, dimensionality, gradient use, detail density, or subject representation changes between generations even when the same style language is repeated.

## Detection

Inspect the complete set side by side rather than approving assets independently. Compare semantic color roles, background opacity and color, stroke weight, radius, shadow direction, gradient use, abstraction level, density, safe margins, and prohibited content.

## Likely cause

A text style contract defines a region of plausible outputs rather than one exact rendering system. Changing the subject gives the generator room to reinterpret underspecified visual choices and explicit exclusions may be treated as soft guidance.

## Mitigation

- Freeze one approved asset as a visual family anchor for subsequent subjects.
- Prefer reusable vector primitives, components, or a programmatic token system when exact repetition matters.
- Define measurable set-level invariants such as background opacity, palette roles, stroke range, radius range, shadow direction, and prohibited subject classes.
- Cross-review the pair after every meaningful subject change and preserve failed variants as evidence.

## Counterexample

Rendering-mode variation may be acceptable during exploratory moodboarding when breadth is the objective. Record those outputs as separate directions rather than one production asset family.

## Evidence

- `EXP-0005`
- `RUN-0005-001`
- `RUN-0005-002`
- `EVAL-0005-007`
- `EVAL-0005-008`
- `RUN-0005-003`
- `EVAL-0005-012`

## Follow-up evidence

`RUN-0005-003` held the coordinated-response subject fixed and added `RUN-0005-001` as a visual family anchor. Cross-review found that this materially restored background, palette roles, stroke and radius treatment, shadow, abstraction, density, and overall family coherence compared with text-only `RUN-0005-002`. The mitigation reduced rendering-mode drift but did not guarantee negative constraints: person-like glyphs and tonal gradients remained.
