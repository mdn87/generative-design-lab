# Conclusion: EXP-0011 Storyboard Frame Consistency

Status: Evaluating

## Outcome

RUN-0011-001 produced a coherent, cinematic three-frame sheet in one hosted generation. All three advisory reviewers recommend `revise`: the shared canvas preserves subject identity and broad scene continuity unusually well, but it fails the declared screen-direction, equal-panel, no-writing, and strict environment-coverage gates. `human_verdict` remains `null`.

## What the evidence showed

- Mica retains the same mustard trapezoid body, circular cyan lens, two visible tread assemblies, red front-left triangle, folded top-right antenna, materials, proportions, and render style across all three frames.
- The greenhouse, shallow reflective water, planters, steel floodgate, cool blue-hour palette, and broad lighting logic remain recognizable as one location.
- The closed-gate approach, closed-gate latch scan, and open-gate resolution read clearly without captions.
- Mica's lens-defined front faces screen-left in every frame while its position advances screen-right. The scan beam also appears to leave the opposite body edge. The sequence therefore moves the subject across the layout without preserving the requested travel orientation.
- The native sheet contains exactly three panels, but their observed content bounds are 1226 x 476, 1226 x 329, and 1226 x 400 rather than three equal frames.
- The red emergency strips in frames 1 and 3 contain repeated pseudo-glyphs. The tighter middle frame omits the required strip and glass-roof landmark.

## Gate result

- C01: pass. Subject identity and feature inventory remain strong across the sequence.
- C02: partial. The location is coherent, but every declared landmark is not visible in the tighter middle frame.
- C03: pass. The three silent gate states read in the declared order.
- C04: fail. Mica faces left while the action is meant to travel left to right.
- C05: fail. Panel heights are unequal and the emergency strips contain text-like marks; the scan origin is also inconsistent.
- C06: pass. Native and crop dimensions, hashes, opacity, timing, cost availability, crop boxes, and zero-retouch provenance are recorded. Repeated extraction was byte-identical.

## Conditions of use

Use the sheet for mood, subject design, environment direction, and rough discussion of the three gate states. Do not use it as a production storyboard with locked shot dimensions, screen direction, signage, or frame-by-frame handoff.

## Durable lesson

Joint generation can make frames look like one sequence without making their spatial logic correct. Review identity continuity, directional continuity, narrative state, and panel geometry as separate dimensions; a stable character design cannot compensate for a reversed facing direction.

## Failure knowledge

- Added `position-change-is-not-screen-direction-continuity.md`.
- Added `generated-storyboard-panels-are-not-layout-guarantees.md`.

## Technique decision

No technique record was created. The run fails required production gates, and provisional promotion also requires a positive human verdict.

## Capability update

EXP-0011 adds boundary evidence to CAP-0003 and the first pre-motion evidence to CAP-0009. Neither status nor confidence advances. The sequence demonstrates identity/style coherence while exposing unresolved directional and handoff control.

## Next experiment

Create a source-authoritative Mica model sheet and an explicit left-to-right orientation diagram, then generate four separate equal-size stills. Compare subject identity, orientation, environment continuity, exact delivery geometry, and editable assembly against this shared-canvas baseline.
