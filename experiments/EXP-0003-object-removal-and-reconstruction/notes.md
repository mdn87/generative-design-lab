# Working Notes: EXP-0003 Object Removal and Reconstruction

## Setup

- 2026-08-23: Selected `sl-003.jpg` and froze SHA-256 `2a10676367a8649fe9831250a9441d7cb8ad0fb31116146a31901d9f3de274b9`.
- 2026-08-23: Selected the large center jewelry bust because it occludes the CNC enclosure and tabletop while touching crowded foreground detail.
- 2026-08-23: Omitted a conventional retouch baseline under the operator's no-human-involvement direction. Productivity claims remain out of scope.

## Run observations

- `RUN-0003-001` removed the target in 44.2 seconds of observed tool-call wall time and produced one 1119 x 1405 PNG.
- `RUN-0003-002` removed the target in 50.6 seconds of observed tool-call wall time and produced one 1118 x 1407 PNG.
- Both outputs changed the source dimensions and slightly changed its aspect ratio, proving that prompt-level invariants did not create a hard edit boundary.
- Both outputs visibly regenerated the CNC machine, remaining jewelry displays, chess-piece arrangement, small tabletop objects, and framing. Independent cross-review must determine whether either candidate passes the predeclared preservation gates.

## Advisory cross-review

- Three independent reviewers evaluated each run against the same full-resolution source and still-image rubric.
- `EVAL-0003-007` reconciles the three `RUN-0003-001` reviews at scores `3,2,3,2,3,1` with recommendation `revise`.
- `EVAL-0003-008` reconciles the three `RUN-0003-002` reviews at scores `3,2,3,2,3,1` with recommendation `revise`.
- Reviewers agreed that neither prompt materially outperformed the other. Target removal passed, but exact preservation and editable handoff did not.
- The experiment moved to `evaluating` with `human_verdict: null`, allowing autonomous continuation without claiming final authority.
