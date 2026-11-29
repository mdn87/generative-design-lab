# Design Brief: EXP-0003 Object Removal and Reconstruction

## Decision question

Can a generative edit remove the large center jewelry bust from `sl-003.jpg` and reconstruct the CNC enclosure and tabletop it occludes without disturbing the rest of the advertisement?

## Target and use

- Edit target: the large center jewelry-display bust and necklace immediately left of the CNC machine.
- Intended use: an autonomous comparison of general and preservation-first removal instructions.
- Source dimensions: 680 x 870 pixels.
- Output: one candidate per instruction, with no post-generation repair.

## Source-authoritative structure

- Preserve the full M5 CNC machine, including its left enclosure, window, controls, screen, labels, proportions, and warm key light.
- Preserve the two smaller jewelry busts, chess pieces, small tabletop objects, headline, supporting copy, footer icons and labels, crop, and reading order.
- Reconstruct only what the target bust hides: a small part of the CNC enclosure and the tabletop beneath and around it.
- Do not reinterpret copy or machine details merely because they are outside the target region.

## Reconstruction requirements

- Continue the machine enclosure with plausible geometry and material boundaries.
- Continue tabletop perspective, wood tone, grain, and illumination.
- Remove the target's contact shadow and replace it with lighting consistent with the newly exposed surfaces.
- Leave no necklace, bust edge, jewelry fragment, replacement prop, smear, repeated patch, or floating shadow.

## Baseline limit

No conventional retouch is performed because the operator requested no human production involvement. The source is the visual baseline, so this experiment supports a reconstruction-quality comparison but no labor, cost, or productivity claim.

## Review protocol

At least two independent advisory reviewers inspect each output against the source at full resolution. A deterministic reconciler aggregates agreement and records ties as inconclusive. The experiment may move to `evaluating` and the curriculum may continue, but no advisory result can create a human verdict or advance a capability.
