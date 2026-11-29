# Working Notes: EXP-0009 Rough CAD Product Visualization Fidelity

## 2026-08-23 — Preflight and source evidence

- Locked a synthetic Aster Sense Mini product specification and editable four-view rough-CAD sheet before image generation.
- Both prompts share geometry, feature, camera, material, lighting, and exclusion constraints. Only RUN-0009-002 receives the rough-CAD preview.

## 2026-08-23 — Native output normalization

- The hosted service returned 1254 x 1254 images despite the declared 1024 x 1024 request. Originals remain unchanged as service-native evidence; each run adds a tracked deterministic Lanczos review export at 1024 x 1024.
- The first RUN-0009-001 normalization attempt wrote the derived PNG and then raised `NameError: name 'false' is not defined` before writing its manifest. The source hash remained unchanged. The tracked correction uses Python `False` in both normalizers and reruns from the preserved originals.

## 2026-08-23 — Generation observations before cross-review

- RUN-0009-001 is a strong text-only baseline rather than a straw man. It visibly includes one blank dark display, one orange knob, exactly five front slots, one right-side USB-C port, warm-white shell material, and credible studio lighting.
- RUN-0009-002 visibly preserves the same inventory and more closely follows the rough-CAD target's broad front face, explicit rear-high wedge, straighter controlled side plane, and display/knob placement. The product remains fully visible with top, front, and right faces.
- Both images are single samples from an unseeded hosted service. Advisory comparison must distinguish a reference-conditioning effect from ordinary sample variance and cannot establish repeatability.

## 2026-08-23 — Cross-review

- EVAL-0009-001 and EVAL-0009-003 prefer RUN-0009-002 for the clearer rear-high rounded wedge, flatter controlled planes, restrained front-right camera, and modestly tighter feature placement.
- EVAL-0009-002 finds no material camera or material improvement because both samples already meet those gates. It still recommends `advance` on guided-run quality.
- The 2-of-3 comparative preference gate passes narrowly. All three reviewers recommend `advance`; EVAL-0009-004 reconciles every rubric criterion as `pass`.
- Reviewers identified a source-control conflict: the product spec requires a lower-third parting line while both prompts forbid seams. That feature is excluded from the pass claim and must be resolved before another run.
- Advisory consensus does not set `human_verdict`, advance CAP-0005, or promote a technique.
