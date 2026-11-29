# Conclusion: EXP-0008 Typography-Safe Retro Interface Poster

Status: Evaluating

## Outcome

RUN-0008-006 produced a text-free generated background with genuinely clear headline and details zones, then combined it with exact editable SVG typography. Three independent advisory reviewers recommended `advance`, and EVAL-0008-007 reconciled every still-image criterion as `pass`. This is advisory evidence only; `human_verdict` remains `null`.

## What the evidence showed

- The final SVG contains the four required strings exactly once, no extra text node, no `textLength` or `lengthAdjust`, and rendered ink bounds inside both declared zones.
- Navy type on the paper surfaces measures 11.4273:1 contrast. The final 1024 x 1536 preview is fully opaque and has no visible generated text artifact.
- Full-resolution review places the complete machine around y=573..1150, leaving uninterrupted generated paper before the details zone at y=1240.
- Both protected zones contain zero pixels below the declared 75% luminance threshold. Their blurred edge densities are 0.0782436 and 0.0971901, below the 0.12 gate.
- The generated background source and handoff snapshot are byte-identical. An uncovered center crop has zero RGBA mismatch, so conventional composition did not alter the visible generated subject.
- Three composition executions reproduced the SVG, PNG preview, background snapshot, and manifest hashes byte-identically. The recorded composition times were 2.4785496, 2.8069151, and 3.0303617 seconds.

## Baseline comparison

RUN-0008-001 is a strong non-straw-man baseline: its visible copy appears correct and its typography feels more organically integrated with the machine. RUN-0008-006 is more sectional and slightly reduces the machine's dominance, but it materially improves revision safety by exposing exact text nodes, coordinates, contrast, rendered bounds, source hashes, and deterministic composition. The evidence supports a control and handoff advantage, not a visible spelling or total-quality victory over the baseline.

No conventional design-time baseline or complete hosted-service cost was captured, so the experiment makes no labor, speed, or cost-savings claim.

## Preserved failures

- RUN-0008-002 used `textLength`; RSVG 2.40.20 ignored it and clipped the headline beyond the canvas.
- RUN-0008-003 corrected headline fitting but lost the generated background because the renderer did not resolve a cross-run relative raster link.
- RUN-0008-004 produced a deterministic two-file handoff, but strict review found machine panels and controls inside the details zone behind a translucent surface. Its low edge density did not detect this semantic intrusion.
- RUN-0008-005 requested a hard subject boundary but still left a 0.206474 dark-pixel fraction across the details zone. Its first 40 rows measured 0.967043.

RUN-0008-006 has no advisory blocking failure. The preserved failures remain part of the experiment rather than being rewritten as success.

## Conditions of use

- Keep the SVG and its same-directory PNG together; moving only the SVG breaks the local image reference.
- Treat zero bitmap edits as zero post-generation retouching. The successful background is itself a disclosed hosted generative image edit derived from RUN-0008-005.
- Retain rendered text-bound checks because Arial Narrow and Arial Black are installed system dependencies and the headline has only 13 pixels of right-zone margin.
- Combine protected-zone visual review with edge and subject-presence metrics. Either metric alone can miss prohibited generated content.
- Do not assume the generated subject reframe is repeatable: the hosted service exposed no seed or exact model revision.

## Durable lesson

Separate generated imagery from exact typography when copy control and revision safety matter, but verify the generated bitmap before overlays. A quiet-zone proxy is not semantic evidence: large low-frequency objects can pass edge metrics and remain visibly present. Preserve corrective generations, then combine independent visual review with renderer-measured text, asset-integrity, and subject-presence gates.

## Failure knowledge

- Expanded `knowledge/failure-modes/svg-use-reference-renderer-compatibility.md` with ignored text fitting and linked-raster failures.
- Added `knowledge/failure-modes/protected-zone-edge-density-misses-semantic-intrusion.md` for the metric blind spot and corrective evidence.

## Technique decision

No technique record was created. Repository policy requires a positive human verdict before a technique can become provisional.

## Capability update

EXP-0008 adds advisory evidence to CAP-0002 and CAP-0007, but neither status nor confidence changes. The result demonstrates one controlled poster composition and one editable typography handoff; human confirmation, a second distinct input, and downstream application import remain untested.

## Next experiment

Repeat the separated workflow on a meaningfully different poster brief and record protected-zone candidate success frequency. Import the SVG-plus-PNG bundle into at least one browser or design application, perform a representative text edit, and use a redistribution-safe font strategy before any production-use claim.
