# Design Brief: EXP-0011 Storyboard Frame Consistency

## Decision question

Can a single shared-canvas generation create three useful storyboard frames without losing the subject, environment, screen direction, or causal action?

## Audience and use

- Audience: director, designer, and previsualization team.
- Context: early silent-sequence planning before animation or live-action production.
- Intended deliverable: one immutable three-panel storyboard sheet plus deterministic individual frame crops.
- Target application or handoff: concept review and shot-planning discussion.

## Communication goal

Show Mica entering a flooded greenhouse aisle, scanning a damaged floodgate latch, and passing through after the gate opens. The viewer should understand the action without captions.

## Required structure

- Primary subject: Mica, the compact nonhumanoid inspection rover defined in `continuity-contract.json`.
- Hierarchy: rover and gate action first, stable greenhouse context second, water reflections and planters third.
- Fixed sequence: top frame establishes, middle frame inspects, bottom frame resolves.
- Panel separation: three equal horizontal panels stacked top to bottom with clean gutters and no labels.
- Required camera: remain on one side of the aisle and preserve left-to-right screen direction.
- Required canvas: square service-native sheet; deterministic crops inherit the top, middle, and bottom thirds.

## Art direction

- Style terms: grounded cinematic storyboard concept art, restrained brush texture, production-readable shapes.
- Palette: cool blue-gray greenhouse, matte mustard rover, cyan lens/scan, one limited red emergency accent.
- Materials: wet glass, shallow water, overgrown foliage, painted metal, black rubber treads.
- Lighting: coherent blue-hour ambient light with the same red gate accent across all frames.
- Motion behavior: implied action only; no motion blur that obscures identity.
- Reference: the synthetic structured continuity contract is the sole subject, environment, and shot reference.

## Non-negotiable constraints

- Rights, privacy, or client-data boundary: entirely synthetic subject, environment, and story; no client material or third-party reference.
- Typography treatment: no text, label, number, logo, caption, speech balloon, border decoration, or watermark.
- Subject fidelity: preserve every listed Mica invariant in all three frames; no humanization or added feature.
- Environment fidelity: preserve greenhouse, shallow water, planters, floodgate, red strip, and blue-hour palette.
- Editing and file-format needs: immutable native PNG plus deterministic crops and a hashed manifest; zero semantic retouch.
- Time and cost limits: one hosted generation and no aesthetic retry loop.

## Conventional baseline

A conventional storyboard artist would use a model sheet, location plan, thumbnail pass, three separate drawings, and a continuity review. No labor timing or cost baseline was captured, so speed and cost improvement cannot be claimed.

## Success gates

- Mica retains all identity invariants in all three frames.
- Greenhouse landmarks, lighting, and palette remain recognizably continuous.
- The closed-gate approach, latch scan, and open-gate exit read in order without text.
- The camera remains on one side of the axis and Mica travels left to right.
- No duplicated rover, new character, unwanted text, malformed repeated feature, or blocking artifact appears.
- Native sheet and derived crops have recorded dimensions, hashes, opacity, timing, cost availability, and zero-retouch provenance.

## Known risks

- Rover feature count, decal side, body proportions, or tread construction may drift between panels.
- The generator may cross the axis, reverse screen direction, or treat panels as unrelated illustrations.
- Gate state may fail to progress from closed to open, or the scan action may be unclear.
- Panel borders or automatic captions may appear despite exclusions.
- A shared canvas may improve style coherence while reducing individual-frame resolution and downstream editability.
