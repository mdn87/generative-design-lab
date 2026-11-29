# Generated storyboard panels are not layout guarantees

## Symptom

A generated contact sheet contains the requested number and order of panels, but panel heights, gutters, crops, or per-frame resolution differ from the declared layout. Decorative strips or interface-like details may also become pseudo-writing.

## Detection

Measure observed panel bounds before extracting frames. Record each crop box, width, height, and hash; do not report a nominal grid from the prompt. Inspect functional light strips, signage-like shapes, borders, and repeated marks at full resolution.

## Likely cause

A raster generator interprets “three equal panels” as a compositional pattern, not a page-layout constraint. It may allocate more area to an establishing shot and less to a close shot while preserving the broad storyboard concept.

## Mitigation

- Generate each frame at the required delivery dimensions, then assemble the contact sheet conventionally.
- Or create a deterministic panel template and composite generated frame plates into fixed masks.
- Keep text, signage, and light strips source-authored when their appearance matters.
- Preserve unequal native output as failure evidence rather than stretching or reframing it silently.

## Counterexample

Unequal panels can be an intentional comics or moodboard device when rhythm matters more than downstream shot geometry. Declare variable panel sizes before generation.

## Evidence

- `EXP-0011`
- `RUN-0011-001`
- `experiments/EXP-0011-storyboard-frame-consistency/runs/RUN-0011-001/output/panel-manifest.json`
- `EVAL-0011-004`
