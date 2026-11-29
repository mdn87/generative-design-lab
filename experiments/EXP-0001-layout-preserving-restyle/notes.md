# Working Notes: EXP-0001

## Setup log

- 2026-08-22: Experiment seeded. No source assets or model runs have been added.
- 2026-08-22: Selected `sl-006.jpg` as the first source layout. Recorded its immutable hash, dimensions, byte size, and an initial composition map. The source remains local while redistribution clearance is unconfirmed.
- 2026-08-22: Added `sl-006b.jpg` as a secondary portrait transfer input. It will receive only the selected primary method and at most one format-specific correction; it is not part of the initial method comparison.
- 2026-08-22: Froze two local-only style references for a retro-arcade product-launch direction. Recorded hashes and separated transferable palette, lighting, material, and interface properties from protected brands, products, layouts, copy, and artwork.

## Baseline observations

- `manual-baseline.png` was captured as an immutable local candidate: 1672 x 941 PNG, 3034824 bytes, SHA-256 `db4a56e7e26b88463d34fd8109381a216105126ddd0f1ac308c3bd29004a0d7c`.
- The candidate visibly carries the frozen retro-arcade direction and broadly retains the landscape hierarchy. This is an advisory visual observation, not the human verdict.
- 2026-08-22 supersession: The candidate is not a conventional manual baseline. ChatGPT performed most of the work, with 15 active minutes in an AI-assisted ChatGPT and Photoshop workflow, zero revisions, and no retained editable source. It is preserved as `RUN-0001-001`.
- The original landscape graphic now serves only as the visual and layout baseline. No uncontaminated conventional restyle baseline exists, so C04 and manual-time-savings claims remain inconclusive.
- The AI-assisted candidate dimensions differ from the frozen 1024 x 576 comparison size. Preserve the original and derive a separate normalized copy only when needed for evaluation.

## Run observations

- `RUN-0001-001` preserves the initially submitted, uncontrolled ChatGPT-assisted comp and its incomplete provenance.
- `RUN-0001-002` is the first fully captured prompt-only transformation. It used only `sl-006.jpg` as a visual input, with no visual style references, no masks, one output, no post-generation edits, and 33.6 seconds of observed tool-call wall time.
- `RUN-0001-003` adds the two frozen visual style references while keeping the source and target direction fixed. The single output completed in 34.7 seconds of observed tool-call wall time with no masks or post-generation edits.
- `RUN-0001-004` applies the one allowed targeted refinement to `RUN-0001-003`: remove reference-derived arcade characters and restore the source shipwreck subject on the dock display while holding the successful art direction and composition fixed. It completed in 38.7 seconds of observed tool-call wall time with no masks or post-generation edits.
- Advisory evaluations score `RUN-0001-004` as the strongest transfer candidate because it repairs the observed content leakage while preserving intent, hierarchy, and broad composition. Human selection is still required.
- Human selection: the experiment owner judged `RUN-0001-004` acceptable for portrait transfer.
- `RUN-0001-005` applies the selected method and frozen style references to `sl-006b.jpg`. The portrait output completed in 46.0 seconds of observed tool-call wall time and preserved the co-branding, headline, proposition, product, media screen, and date footer, but reference-derived arcade-character motifs reappeared in the background.
- `RUN-0001-006` uses the single allowed portrait correction to remove recognizable sprite leakage and reduce the product toward its source-relative scale while holding the selected art direction and vertical hierarchy fixed. It completed in 43.3 seconds of observed tool-call wall time with no masks or post-generation edits.
- Advisory evaluation finds the corrected portrait useful as a cross-format style transfer but below the strict layout-fidelity threshold because product scale and placement still drift. Human judgment remains authoritative.

## Open questions

- Are `sl-006.jpg` and `sl-006b.jpg` cleared for redistribution, or should the repository retain only their external evidence records?
- Are the two supplied style references cleared for redistribution, or should the repository retain only their external evidence records?
- What exact ChatGPT model, prompt, elapsed time, direct cost, and reference attachment sequence produced `RUN-0001-001`? These remain unknown unless recoverable from the source conversation.
- Which workflow should serve as the first reference-controlled implementation?
- Should the first pass compare a hosted tool and local or rental workflow, or hold deployment constant until the control method is understood?
- Which overlay or image-diff method is useful without pretending that pixel identity is the goal?
