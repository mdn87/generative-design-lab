# Low edge density does not prove a protected zone is empty

## Symptom

A generated layout passes an edge-density threshold for a planned text zone, but large low-frequency subject shapes still occupy that zone. A conventional type surface can hide the shapes in the final composite while leaving the image-generation control claim unproven.

## Detection

Inspect the generated bitmap before any overlay. Combine edge density with a simple subject-presence measure suited to the art direction, such as dark-pixel fraction against a light paper ground. Review the zone semantically for panels, controls, shadows, arcs, faces, or other prohibited subject matter.

## Observed cause

In `RUN-0008-004`, the details zone edge density was only 0.0138675, below the 0.12 gate, because broad machine panels contain relatively few local edges after blur. EVAL-0008-002 still found the machine, sliders, disks, and controls inside y=1240..1456. The 96%-opaque details surface masked those shapes rather than proving the generated zone was preserved.

`RUN-0008-005` requested a stricter boundary but still measured a 0.206474 dark-pixel fraction across the details zone and 0.967043 in its first 40 rows. `RUN-0008-006` combined the original edge test with a maximum 0.01 dark-pixel fraction and produced zero dark pixels in both protected zones before typography composition.

## Recovery

Preserve the visually attractive but noncompliant generation and its advisory finding. Regenerate or reframe the subject rather than treating an overlay as proof of image-only control. Require the generated bitmap to pass both structural metrics and independent visual inspection before composing conventional type.

## Evidence

- `EXP-0008`
- `RUN-0008-004`
- `EVAL-0008-002`
- `RUN-0008-005`
- `RUN-0008-006`
- `experiments/EXP-0008-typography-safe-retro-interface-poster/runs/RUN-0008-005/output/failure-analysis.json`
