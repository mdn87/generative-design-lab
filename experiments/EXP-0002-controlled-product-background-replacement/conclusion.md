# Conclusion: EXP-0002 Controlled Product Background Replacement

Status: Concluded

## Decision

- Human verdict: `useful`
- Both `RUN-0002-001` and `RUN-0002-002` passed
- Decision owner: Matthew Newman
- Date: 2026-08-23
- Confidence: 0.8, documented estimate because no numerical confidence was supplied

## What the evidence showed

Both runs created polished lunar product-ad concepts, retained the visible copy, and preserved the intended product-ad structure. The experiment owner reviewed the PNG outputs, said they look fine, and called both passing.

The advisory AI review applied a stricter geometry threshold and identified changes in wheel construction, body panels, seams, right-side arm geometry, lower-front details, and fin proportions. That disagreement remains recorded in `EVAL-0002-001` and `EVAL-0002-002`; it does not override the human decision.

## Baseline comparison

The source asset is the visual baseline; no conventional background-replacement time was measured. The generated edits provided accepted environmental variety, lighting, typography, and ground contact. No time-savings claim is supported.

## Blocking failures

None according to the human reviewer. The stricter advisory evaluator recorded geometry drift and flattened-output limitations for future use.

## Conditions of use

The reviewer accepted the finished PNG outputs without additional conditions.

## Durable lesson

Preservation-first prompting improved layout restraint, but practical success depends on the human acceptance threshold. Keep stricter geometry observations as advisory evidence instead of silently converting them into final failures.

## Failure knowledge

Product geometry can drift during whole-image background replacement even when the final PNG remains acceptable to the design owner. Check this explicitly when exact product representation matters.

## Technique decision

No technique created yet. One positive human verdict supports a future candidate, but another meaningful input is needed before claiming repeatability.

## Capability update

Do not advance `CAP-0005` or `CAP-0006` yet. `EXP-0002` is positive human evidence for one product, while the capability definitions require broader or measured evidence.

## Next experiment

Apply the same two-run comparison to another supplied input so the lab can test whether the accepted result repeats on a meaningfully different product.
