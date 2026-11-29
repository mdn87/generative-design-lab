# Evaluation Policy

## Final authority

The human experiment owner makes the final verdict. Other evaluations are advisory evidence.

An automated record must set `advisory_only: true`. It may recommend `advance`, `revise`, `reject`, or `inconclusive`, but it may not set an experiment's `human_verdict` or promote a technique.

## Criterion scale

Use the same basic 0 to 4 scale unless a rubric defines a direct measurement:

| Score | Meaning |
|---:|---|
| 0 | Critical failure. The criterion is not meaningfully satisfied. |
| 1 | Major failure. Extensive repair or a different method is required. |
| 2 | Partial. Some useful material exists, but the criterion is below the target. |
| 3 | Meets the defined production threshold. |
| 4 | Exceeds the threshold in a way that materially improves the workflow. |

Use `null` with verdict `na` when the criterion does not apply. Do not use zero for missing evidence.

## Gates before averages

Do not reduce every evaluation to one composite score during the discovery phase. A workflow can score well aesthetically while failing a non-negotiable gate such as layout fidelity, editability, client-data policy, or cleanup time.

Each experiment identifies:

- required gates
- measured thresholds
- optional preference criteria
- unresolved evidence

## Quality and utility are separate

At minimum, distinguish:

1. **Artifact quality** - Is the output visually or technically good?
2. **Control** - Did it preserve the required design intent and constraints?
3. **Production utility** - Did it improve time, cost, iteration range, or handoff without creating unacceptable risk?
4. **Repeatability** - Can the result be reproduced across inputs and later sessions?

## Advisory AI evaluation

A design evaluator should receive only the context required for the criterion being judged:

- design brief and success criteria
- baseline or approved reference
- generated output
- relevant crop or frame sequence
- known constraints

It should return criterion-level observations with evidence references and confidence. It should not infer hidden production facts such as labor time or file editability from a flattened image.

Risks to monitor:

- evaluator preference for the same model family's visual style
- prompt leakage or being persuaded by the generator's explanation
- reward hacking against a fixed rubric
- false precision from numeric scores
- missed defects at full resolution or over time
- self-reinforcing agreement between generator and evaluator

## Aire observations

Aire may later contribute screen-state, viewport, frame freshness, action outcome, and workflow transition evidence. Those observations are useful for verifying what occurred. They are not automatically aesthetic judgments.

## Calibration

After enough experiments exist, select a small calibration set with human-reviewed examples spanning clear success, partial success, and failure. Re-test advisory evaluators against that set before trusting changes in their scoring behavior.
