# Design Brief: EXP-0013 Subtle Image-to-Video Motion

## Decision question

Should generative image-to-video be used to add life to an approved designed still, or does it introduce more risk (drift, warping, unwanted camera motion) than a static hero or a hand-keyframed animation?

## Audience and use

- Audience: design/production team evaluating motion methods
- Context: a landing-page hero or short social loop from an approved product still
- Intended deliverable: 2-3 short reference-conditioned motion clips plus frame evidence
- Target application or handoff: MP4 for web/social, reviewed as extracted frames

## Communication goal

The rover should feel quietly alive and premium without any sense that the product design changed or that the camera wandered.

## Required structure

- Primary subject or message: the Mica rover, unchanged from the designed still
- Hierarchy: cyan lens first, then mustard body, then treads/antenna/red triangle
- Fixed placements: subject centered, same scale as the still
- Safe areas and exclusion zones: no new text or objects entering frame
- Required crop or camera: locked-off for the primary clip
- Required dimensions and duration: 1280x720, ~4 seconds

## Art direction

- Style terms: grounded cinematic industrial-design concept render
- Palette: mustard, black, cyan, red accent, pale blue-gray cyclorama
- Materials or texture: matte body, rubber treads, cyan glass lens
- Lighting: cool upper-left softbox key, neutral fill, soft grounded shadow
- Motion behavior: restrained idle only (lens glow, faint antenna sway, slow dust)
- References and why each is relevant: the approved designed still is the first-frame reference

## Non-negotiable constraints

- Rights, privacy, or client-data boundary: synthetic subject only, no real people/faces (also required by the Sora content policy)
- Typography treatment: no text anywhere
- Geometry or subject fidelity: Mica invariants preserved every frame
- Editing and file-format needs: native MP4 preserved, deterministic frame evidence
- Time and cost limits: sora-2 720p billed per second; keep clips short

## Conventional baseline

A static hero has no motion. The conventional motion alternative is a hand-keyframed After Effects pass on the still (masking, puppet/parallax, light wiggle), which takes meaningful setup time for even subtle idle motion and does not invent new pixels.

## Success gates

C01 motion intent, C02 temporal consistency, C03 identity/geometry, C04 camera control, C05 defects, C07 repeatability are required; C06 production format is preferred. Evidence: prompts, native MP4, ordered extracted frames, and independent motion cross-review.

## Known risks

- Texture/boiling drift on the mustard body and tread lugs
- Antenna or lens reconstruction across frames
- Unrequested camera push/parallax despite a locked-off request
- The model adding text, wheels, or a second object mid-clip

## Execution status

BLOCKED before first render: sora-2 returned HTTP 401 (missing `api.videos.write` scope on the current key). Image generation on the same key works. The designed still and 1280x720 first-frame reference are prepared; clips can be generated once video is authorized, or reproduced locally on the RTX 4070 (Stable Video Diffusion / AnimateDiff).
