# Conclusion: EXP-0009 Rough CAD Product Visualization Fidelity

Status: Evaluating

## Outcome

RUN-0009-002 produced a polished studio visualization that visibly follows the synthetic rough-CAD wedge, exact feature inventory, camera family, and material contract. Three independent reviewers recommended `advance`, and EVAL-0009-004 reconciled every still-image rubric criterion as `pass`. Two of three reviewers preferred the guided run over the strong text-only baseline for combined controlled fidelity, narrowly satisfying C05. This remains advisory evidence; `human_verdict` is `null`.

## What the evidence showed

- Both runs preserved one blank dark display, one orange knob, exactly five front slots, one right-side USB-C port, complete product framing, material separation, and credible studio lighting.
- The guided run more clearly expresses a low front, higher rear, broad rounded wedge, flatter planes, and proportional feature placement consistent with the CAD sheet.
- The camera-and-material reviewer found no material gain in those dimensions because the baseline already met them. The supported improvement is primarily enclosure geometry and secondarily feature placement.
- All reviewers scored artifact severity 4 out of 4 and found no visible text, logo, display UI, prop, extra function, or material bleed.
- Native hosted outputs are fully opaque 1254 x 1254 PNGs even though the prompts requested 1024 x 1024. Each source remains unchanged and has a separate deterministic fully opaque 1024 x 1024 Lanczos review export.
- Two export executions per run reproduced review-image and manifest hashes byte-identically with zero post-generation semantic or local retouch.

## Baseline comparison

RUN-0009-001 is a strong text-only baseline. It already captures the exact visible inventory, broad front-right camera, materials, hierarchy, and studio quality. RUN-0009-002 is preferable because its enclosure is lower and flatter at the front, more explicitly rear-high, and closer to the CAD's deliberate planar wedge without losing polish.

The comparison does not prove that reference conditioning caused the difference. Each path has one unseeded hosted sample, and no model revision or candidate distribution is available. It also does not establish a cost or labor advantage over conventional CAD rendering.

## Blocking failures

No final guided-run gate received an advisory failure. Two control limitations remain:

- The structured spec requires one lower-third parting line while both prompts prohibit seams. Parting-line fidelity is untestable and excluded from the pass claim.
- A perspective raster cannot prove exact 160 x 100 x 28/52 mm dimensions, 18 mm radii, or 35/22 degree camera angles. Review establishes visual consistency, not engineering accuracy.

The preliminary RUN-0009-001 normalization attempt also raised a Python `false`/`False` typo after writing the derived PNG but before manifest creation. The native source was unchanged, and the tracked correction reproduced final artifacts deterministically.

## Conditions of use

- Use the guided image for early design discussion or campaign-concept planning, not dimensional review, manufacturing, regulatory, or material approval.
- Preserve the editable SVG/spec as source evidence; the generated render is a flattened RGB bitmap and does not inherit CAD editability.
- Keep native 1254 output distinct from the normalized 1024 review export.
- Treat camera and dimension values as requested intent until a projected landmark or calibrated render comparison verifies them.
- Do not generalize from this single pair; repeat paired candidates or seeds when reference-conditioning reliability matters.

## Durable lesson

A rough-CAD reference can improve visible enclosure geometry even when an explicit text contract already produces a strong feature-complete render. The useful question is not whether the guided image looks better in general, but which controlled dimensions improve and which were already saturated. Preserve native output, validate delivery metadata, and separate visual design evidence from engineering proof.

## Failure knowledge

- Added `knowledge/failure-modes/conflicting-specification-and-prompt-controls.md` for required-versus-forbidden source conflicts.
- Added `knowledge/failure-modes/hosted-image-size-request-is-not-an-output-guarantee.md` for requested/native dimension divergence and tracked normalization.

## Technique decision

No technique record was created. Repository policy requires a positive human verdict before provisional promotion.

## Capability update

EXP-0009 adds advisory evidence for CAP-0005 on a second synthetic product, but capability status and confidence remain unchanged. Human confirmation, repeated paired generation, and stronger geometric measurement are still required.

## Next experiment

Resolve the parting-line contract conflict, generate at least three paired text-only and rough-CAD-guided candidates or exposed seeds, and add projected product landmarks or segmentation before comparison. That follow-up should estimate conditioning success frequency and distinguish geometry gains from normal sample variance.
