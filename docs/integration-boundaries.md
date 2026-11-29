# Integration Boundaries

## Generative Design Lab

The lab owns the cross-domain decision record:

- design question and baseline
- experiment controls and success criteria
- normalized references to run artifacts
- independent evaluations
- final human verdict
- technique and capability updates
- benchmark definitions

The lab does not become the execution engine for every tool.

## FusionAI

FusionAI currently owns natural-language compilation into validated Fusion 360 geometry specifications and deterministic replay/build artifacts. Its closed evidence loop already preserves intent, candidates, ranking, selected specifications, viewport evidence, failure analysis, and lessons where available.

The lab imports or references those artifacts as an immutable `evidence_packet`. A FusionAI compiler run can be one run in a broader design experiment, such as comparing AI-generated printable geometry against a conventional CAD baseline.

The lab must not rewrite FusionAI's candidate ranking or build result. It may add an independent production-usefulness evaluation.

## Aire

Aire currently owns external visual supervision, screen-state detection, visual transition history, bounded action requests, and verification. The lab may use an Aire observation packet to establish facts such as:

- the generation completed
- a dialog or error appeared
- a viewport changed after an action
- the expected output was visible at a recorded time
- an automated step was verified against a fresh frame

Aire is not presently the generic design critic. A future evaluator can consume Aire-captured frames, but the evaluator's critique must remain a separate record and capability.

## Generic advisory evaluator

`integrations/advisory-evaluator/` defines a provider-neutral request and response shape. It can later be implemented by a multimodal model, a local vision model, a rule-based checker, or a combination.

The response is always advisory and criterion-scoped. The lab stores it as an evaluation record.

## Kiln and agent self-revision

Kiln (`RES-0030`) is a method reference, not an execution engine for the lab. Its revision loop
(immutable source references, render with structural QA, exact-anchor edits with preservation
reports, per-harness image-delivery and compaction notes, durable progress record) informs the
draft records in `integrations/agent-revision-loop/`. The lab may install Kiln in a scratch
workspace as an image-returning probe for the session capability audit; it does not adopt Kiln
geometry, skills or tool names into FusionAI or the lab.

Agent self-critique records are the acting agent's claims about its own work and stay advisory.
They are separate from the independent advisory evaluator and from the human verdict.

## Other runners

ComfyUI, hosted image and video services, local scripts, rental GPU workflows, and manual Adobe workflows all use the same run contract after normalization. Provider-native exports remain attached as evidence rather than being flattened away.

## Seed-phase transport

Use file-based import first:

```text
external system
  -> immutable export packet
  -> experiments/<id>/runs/<run-id>.json
  -> linked source artifacts or manifest
  -> validation
```

Do not add direct cross-repository writes, background synchronization, or a shared database until manual experiments reveal a concrete need.
