# Working Notes: EXP-0008 Typography-Safe Retro Interface Poster

## 2026-08-23 — Brief and controls

- Declared one synthetic 1024 x 1536 event poster, exact four-string copy, SD-0003 v0.2.1, and headline/details zones before generation.
- Captured the style-direction snapshot at SHA-256 `1c07ed1344cf9c178e5d6d115550ad2e589e58b396ca2152bfe31b928e5374fa` before linking the live style record.
- The comparison changes only typography ownership: RUN-0008-001 delegates the whole poster to the image model; the separated path delegates imagery only and composes type conventionally.

## 2026-08-23 — Generation

- RUN-0008-001 produced a strong whole-poster bitmap baseline. All requested strings appear visually correct, so editability—not a contrived spelling failure—is the principal baseline limitation.
- RUN-0008-002 produced a text-free retro-interface background at 1024 x 1536. The central machine reaches close to the details zone, so protected-zone success requires measured and advisory review rather than assumption.
- Direct service cost, model revision, and seed were not exposed. The tool reported 48.1 seconds for the whole-poster call and 26.5 seconds for the image-only call.

## 2026-08-23 — Preserved composition failures

- RUN-0008-002 used SVG `textLength` to fit `SIGNAL / NOISE`. RSVG 2.40.20 ignored that fitting instruction and rendered the natural Arial Black line beyond the right canvas edge. The failed SVG, manifest, preview hash, and diagnosis remain evidence.
- RUN-0008-003 removed `textLength` and used measured Arial Narrow geometry. The headline fit, but RSVG did not resolve the cross-run relative PNG reference, producing typography over transparency. The second failed SVG, manifest, preview hash, and diagnosis also remain evidence.
- After two failed implementation attempts, independent production advice recommended a byte-identical same-directory background snapshot, local-basename href, full-opacity gate, untouched-center comparison, rendered text-bound checks, and repeat executions.

## 2026-08-23 — Corrected composition

- RUN-0008-004 copies the generated background byte-for-byte into its output bundle, references only `text-free-background.png`, and performs no bitmap edit.
- The final SVG contains exactly four text nodes and no `textLength` or `lengthAdjust`. Every rendered ink bound is inside its declared zone; the tightest margin is 13 pixels at the headline right edge.
- Navy type on the paper panels measures 11.4273:1 contrast. Headline and details background edge densities are 0.0665885 and 0.0138675 against the 0.12 maximum.
- The 1024 x 1536 preview is fully opaque. Its uncovered center crop has zero RGBA mismatch against the generated background.
- Three complete executions reproduced the SVG, preview, background snapshot, and manifest hashes byte-identically. Composition durations were 2.4172534, 2.5930405, and 2.3419059 seconds.
- The handoff is an SVG plus its same-directory PNG. It still depends on installed Arial Narrow and Arial Black and has not been tested in a browser, design application, print workflow, or different font environment.

## Authority boundary

- Advisory reviewers may compare imagery, typography, protected zones, and production handoff. They cannot set `human_verdict`, advance CAP-0002 or CAP-0007, or create/promote a technique.

## 2026-08-23 — Advisory correction loop

- RUN-0008-004 received two `advance` recommendations and one strict `revise`. All reviewers agreed that the baseline was strong and the separated handoff was editable; the strict reviewer correctly identified that the machine itself still occupied y=1240..1456 and a 96%-opaque panel only masked that semantic failure.
- The passing edge-density metric did not detect large low-frequency machine panels. A new dark-pixel fraction gate now complements edge density and visual review.
- RUN-0008-005 asked for a hard y=1180 subject boundary. The model added more paper but still ended the machine near y=1320. The details zone measured 0.206474 dark-pixel fraction, with 0.967043 in its first 40 rows, so the run remains failed evidence.
- RUN-0008-006 made one generated-image correction: scale and lift the same machine, then regenerate all pixels below y=1180 as paper. The final generated background has a visible paper gap before the details zone and zero dark pixels in both protected zones under the declared 75% luminance test.
- The RUN-0008-006 compositor uses fully opaque conventional type surfaces, preserves the generated background without post-generation edits, and reproduced its SVG, preview, snapshot, and manifest hashes across three executions.
