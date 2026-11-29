# Position change is not screen-direction continuity

## Symptom

A storyboard subject occupies progressively farther-right positions, so the sequence initially reads as left-to-right travel, but its front-facing landmark points left in every frame. The layout advances while the subject visibly moves backward or contradicts its action.

## Detection

Define an unambiguous front landmark before generation. Inspect subject facing separately from frame position, motion cues, interaction direction, and camera-axis placement. For an interaction frame, verify which body feature emits or receives the action.

## Likely cause

The generator satisfies narrative progression by changing composition while treating facing direction as a weaker appearance detail. Joint generation can stabilize the subject design and still repeat the wrong orientation consistently.

## Mitigation

- Supply an orientation model sheet or diagram with the front landmark labeled in source evidence.
- Use a scene plan that fixes camera side, subject heading, and interaction direction per frame.
- Generate or assemble frames at equal size and reject a shot when the facing landmark contradicts travel.
- For production, keep the subject as a source-authoritative layer or use editable 3D geometry.

## Counterexample

A character may intentionally face backward while retreating, reversing, or observing a threat. Record that action explicitly; do not infer it from positional change.

## Evidence

- `EXP-0011`
- `RUN-0011-001`
- `EVAL-0011-002`
- `EVAL-0011-004`
