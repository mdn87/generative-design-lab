# EXP-0019 conclusion

## Human visual verdicts and end-to-end tokens · November 21, 2026

Matt recorded a visual tie for both gryphon pairs. In pair 02, the left-hand model W6F8BA used TORC and the right-hand model WF776C used the ordinary written handoff. Matt gave his second verdict before the methods were revealed in chat. All four submissions passed the four frozen quality checks. [Pair 01 human review](evidence/pair-01/human-review.json) · [Pair 02 human review](evidence/pair-02/human-review.json)

| Pair | Ordinary handoff | TORC capsule | Fewer tokens with TORC | Reduction |
|---|---:|---:|---:|---:|
| 01 · ordinary started first | W5775E · 3,485,425 | W603E2 · 2,997,223 | 488,202 | 14.01% |
| 02 · TORC started first | WF776C · 3,410,718 | W6F8BA · 3,346,811 | 63,907 | 1.87% |
| **Both pairs** | **6,896,143** | **6,344,034** | **552,109** | **8.01%** |

Totals count input plus output tokens through delivery of the blinded scores. Each method includes its own preparation and half the shared setup, calibration and scoring. The combined percentage uses the summed ordinary-handoff total as its denominator. [Pair 01 accounting](evidence/pair-01/comparison.json) · [Pair 02 accounting](evidence/pair-02/comparison.json)

In pair 02 the TORC worker itself used 283,525 fewer tokens. Rechecking the capsule used 219,618 tokens, leaving an end-to-end saving of 63,907. Only pair 01 cleared the preset 10% threshold, so the gryphon replications stop here. Both pairs used the same source mesh, and the 73.11-second start gap in pair 02 limits conclusions about timing and cache effects. [Paired protocol](protocol.md)

## Pair 01 · November 21, 2026

Two fresh workers completed the gryphon in parallel. The coordinator froze and delivered the two blinded assessments before opening the arm mapping. Both met the offline slicer threshold. Matt had yet to review the pair. [Frozen quality scores](evidence/pair-01/blind-scores.json)

| Blinded measure | W5775E | W603E2 |
|---|---:|---:|
| Quality checks passed | 4/4 | 4/4 |
| Input → output triangles | 2,000,000 → 100,000 | 2,000,000 → 100,000 |
| STL dimensions in mm, X × Y × Z | 42.344 × 55.300 × 40.316 | 42.344 × 55.300 × 40.316 |
| Fresh Blender replay against its own submitted STL | Byte-identical | Byte-identical |
| Layers with model extrusion, submitted / independent re-slice | 201 / 201 | 201 / 201 |
| Mesh or slicer retries / human interventions | 0 / 0 | 0 / 0 |
| G-code analysis retries | 1 | 0 |

Both slicer logs flagged floating regions with supports disabled. Neither logged a mesh repair or supplied a repair count. The workers each reported 200 layers using their own feature checks. Independent inspection found positive XY extrusion on the final layer at 40.2 mm, where OrcaSlicer continued the previous feature without emitting a new type marker. The re-slices used the same 577 settings and produced different exact move counts from the submitted G-code. The four frozen checks cover source and recipe, dimensional and triangle tolerances, geometry replay, and positive model extrusion under the pinned profile. Physical printing was outside the experiment. [Side-by-side image location and recorded settings](evidence/pair-01/comparison.json)

## Reveal and token use

| Tokens or time | W5775E · Ordinary handoff | W603E2 · TORC capsule |
|---|---:|---:|
| Received handoff, UTF-8 bytes | 1,859 | 757 |
| Worker responses | 25 | 14 |
| Worker input, including cached input | 1,012,744 | 441,238 |
| Of which cached | 973,952 | 395,904 |
| Worker output, including reasoning | 14,128 | 9,605 |
| Worker input + output | 1,026,872 | 450,843 |
| Arm-specific preparation | 0 | 87,827 |
| Each arm's half of shared setup, calibration and scoring | 2,458,553 | 2,458,553 |
| **End-to-end tokens** | **3,485,425** | **2,997,223** |
| Worker wall time on the shared workstation | 5 min 40 s | 3 min 51 s |

**TORC used 488,202 fewer tokens, a 14.01% reduction.** Both workers reopened the original ordinary note once. The ordinary worker's first checker missed compact G-code extrusion values such as `E.00544`. It retained that failed attempt and corrected the checker against the same output. The shared brief already supplied the triangle target, scale and slicer task, so this pair cannot attribute the difference to recovering an earlier design decision. [Ordinary run](runs/RUN-0019-001/run.json) · [TORC run](runs/RUN-0019-002/run.json)

Both 20 mm calibration cubes exported G-code with model extrusion on 100 layers. The first pair of token probes exposed a read-only grant. Both corrected probes wrote and read a receipt under the workspace-write grant used for the measured workers. Ordinary Autowork dispatch was ephemeral, so both lanes used native Codex CLI with `gpt-5.6-sol` at medium effort. The controller explicitly acquired each transcript with Tuan. All 97 scoped provider responses across seven sessions reconciled, including the first probes and the controller response that prepared the capsule. Tuan flagged the CLI versions as unlisted. Worker counts matched native terminal totals, and the live coordinator matched its cumulative counter when the blinded evidence reached the chat. Later publication is outside that cutoff. [Coverage, component counts and receipt hashes](evidence/pair-01/comparison.json)

## Decision before the next pair

The 14.01% result clears the 10% threshold for replication. Repeat the gryphon with fresh workers and counterbalance which arm starts first. Keep the brief, source access, profiles and retry accounting fixed. Use the verified workspace-write calibration and preserve both completed attempts. For the later EXP-0006 inheritance test, qualify the producer and fresh editor together and keep the prior glyph decision out of the common brief. Matt's visual review followed this replication decision. [Paired protocol](protocol.md)

## Pair 01 human review · November 21, 2026

Matt judged the two submitted gryphons visually equivalent and recorded a tie. He requested a fresh reverse-order pair. [Human review](evidence/pair-01/human-review.json)

## Pair 02 blinded results · November 21, 2026

The fresh workers received the same assignment and handoff bytes used in pair 01. Both write/read probes passed. Both calibration cubes used the same effective slicer settings and showed positive model extrusion on 100 layers. Native timestamps confirm that the workers started in the opposite order. A controller error while reading the first start event delayed the second launch by 73.11 seconds. The workers still overlapped for 161.61 seconds and each received one measured dispatch.

| Blinded measure | W6F8BA | WF776C |
|---|---:|---:|
| Quality checks passed before accounting | 4/4 | 4/4 |
| Submitted triangles | 100,000 | 100,000 |
| Longest axis | 55.300 mm | 55.300 mm |
| Fresh Blender replay matches submitted triangle geometry at 0.001 mm | Yes | Yes |
| Layers with model extrusion, submitted / independent re-slice | 201 / 201 | 201 / 201 |
| G-code analysis retries | 1 | 1 |
| Mesh or slicer retries / human interventions | 0 / 0 | 0 / 0 |

Both workers corrected a G-code checker that initially missed extrusion values written with a leading decimal point. W6F8BA then reported 200 extruding layers and WF776C reported 201. The independent checker found 201 in both exports. OrcaSlicer flagged floating regions on both models and gave no repair count. The review presents four matched camera angles from the submitted STLs and the same 10 mm layer from each independent re-slice. The physical print outcome is unknown. [Frozen blind scores](evidence/pair-02/blind-scores.json)

Tuan reconciled all 73 in-scope model responses with native counters, including setup, the launch correction and delivery of the blinded quality results. The protocol's token threshold ends further gryphon replications. For a later workload, use the verified start-event reader and retain an independent G-code checker that accepts leading decimals and carries the active feature across layer boundaries. The launch gap limits comparisons of time and cache behavior. Matt's visual judgment was pending when the scores were frozen. The accounting file reveals the methods and the signed result. [Pair 02 accounting](evidence/pair-02/comparison.json)

## Before execution

Proposed. The two gryphon runs, their token measurements and the human verdict are pending.
