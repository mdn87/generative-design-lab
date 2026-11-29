# Working Notes: EXP-0007 Deterministic Seamless Pattern and Scale Test

- 2026-08-23: RUN-0007-001 produced structurally valid SVGs whose SVG2 `href` references were ignored by ImageMagick's RSVG 2.40.20 delegate. All previews were fully transparent, and the first verifier incorrectly reported all-zero seam metrics.
- 2026-08-23: Added a failing render-sanity assertion before changing generation. The assertion reproduced the problem with `opaque_pixels=0/589824` and `unique_rgba=1`; exact failed hashes and root-cause evidence are preserved in `output/failure-analysis.json`.
- 2026-08-23: RUN-0007-002 changed only internal reference compatibility to `xlink:href` and retained the render-sanity gate. Corrected fields were fully opaque with 811-1121 RGBA colors.
- 2026-08-23: All three corrected fields had zero horizontal and vertical pixel mismatch at one-repeat offsets. Boundary-gradient prominence was at most 0.207106 of the corresponding internal 95th-percentile gradient.
- 2026-08-23: Two corrected executions reproduced identical hashes for the generator outputs, component manifest, metrics, and all four PNG previews. First measured corrected execution took 5.5707245 seconds at zero direct cost.
- 2026-08-23: Three independent advisory reviewers recommended `advance`; reconciled EVAL-0007-004 passed all six rubric criteria with no blocking failures. Reviewers judged 192 pixels best balanced, 96 pixels dense, and 256 pixels clear but spacious.
- 2026-08-23: Cross-review accepted the visible orthogonal lattice as intentional cadence and recorded untested cross-renderer, design-application, arbitrary-crop, UI, and print contexts. Human authority fields remain unchanged.
