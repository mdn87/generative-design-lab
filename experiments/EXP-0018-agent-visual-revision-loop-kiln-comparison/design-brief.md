# Design Brief: EXP-0018 Kiln-Informed Visual Revision Loop Versus Current Agent Procedure

## Decision question

When an agent revises a CAD spec from viewport evidence, should the step between "I see the
capture" and "I change this parameter" stay procedural prose (the current FusionAI closed-eval
runbook), or become a structured loop with verified image delivery, a written critique, one
bounded revision, and a same-camera comparison? Decide on measured corrections and regressions,
not on how tidy the protocol looks.

## Audience and use

- Audience: the lab operator deciding how agents should run FusionAI repair cycles, and whether
  Kiln's methods are worth borrowing.
- Context: FusionAI's closed-eval loop already defines clean replay, scripted camera, saved visual
  targets, failure classification and repair cycles. Kiln (RES-0030) exposes a comparable loop for
  a different engine with three things FusionAI's runbook lacks: an explicit check that the model
  received the image, a per-iteration critique record, and a durable progress record that survives
  compaction or a new session.
- Intended deliverable: a controlled two-arm comparison on identical inputs, plus two reusable
  draft records (session capability audit, visual critique) in `integrations/agent-revision-loop/`.
- Target application or handoff: if arm B wins, FusionAI's runbook gains a structured
  capture-critique-revise-verify step; the lab gains an audit that any future agent experiment runs
  at session start.

## Communication goal

The reader should be able to see, for the same seeded defects, how many iterations each procedure
spent, which corrections were real, which locked features regressed, and whether the model was
actually looking at the image it claimed to critique.

## Required structure

- Primary subject: the Halo Stacking Shade profiled-fin-48 spec with predeclared seeded defects.
- Hierarchy: valid corrections and caught regressions rank above speed; speed ranks above elegance.
- Fixed placements: same initial spec hash, same defect set, same acceptance manifest, family locks
  and expectation rules, same harness and resolved model within a pair.
- Safe areas and exclusion zones: FusionAI's builder, bridge and Visual Workbench are not modified.
  Kiln is not installed as a CAD engine.
- Required camera: FusionAI's template eval camera for primary captures; secondary top capture as
  in iteration-01. Arm B may add targeted captures but must compare on the same reference camera.
- Required dimensions and duration: per-arm iteration budget and token budget fixed before the run
  and written into notes.md.

## Art direction

- Style terms: faithful to the Halo dossier (equal-thirds silhouette, 1:2 shoulders, 1:1 slab,
  vertical blades trimmed to the envelope). Not a redesign exercise.
- Palette, materials, lighting: Fusion shaded visual style, neutral; appearance is not scored.
- Motion behavior: none.
- References and why: `halo-open-dossier.md` for proportion requirements;
  `halo-stacking-profiled-fin.json` for structural acceptance; `halo-fin-ladder.v1.json` for the
  locks that define a regression.

## Non-negotiable constraints

- Rights, privacy, client-data boundary: Halo evidence is operator-owned; EXIF already stripped.
  No new photos are needed.
- Geometry fidelity: a correction counts only when the human owner confirms it against its
  requirement reference. Agent self-claims are advisory.
- Editing and file-format needs: FusionAI specs stay schema-valid; each revision keeps its parent
  hash. Lab records import FusionAI artifacts as evidence packets, never the other way.
- Time and cost limits: fixed per arm before the run; record actual harness usage, or null.

## Conventional baseline

Arm A is the baseline: an agent following `docs/lessons/closed-eval-loop-runbook.md` as written,
in a fresh session, on the seeded spec. Its decisions are reconstructed from the transcript after
the fact, because the runbook has no per-iteration record.

## Success gates

See `experiment.json` success criteria C01 to C06. Required gates: valid corrections per iteration
(C01), regression preservation (C02), verified image delivery (C03), independent reviewer
agreement (C06). Cost (C04) and resume accuracy (C05) are recorded but not gating.

## Known risks

- The harness drops or flattens MCP images and the agent critiques text it was never shown. The
  audit exists to catch this; if no route verifies, the pair is excluded, not estimated.
- Seeded defects are too easy (structural checks catch them without any image) or too hard
  (neither arm converges). Mix one structural, one visual-only and one printability defect per set.
- Arm B's extra record-keeping consumes tokens that look like inefficiency even when it prevents a
  regression. Report tokens per accepted correction, not tokens per run.
- Order effects between arms. Reverse arm order on the second defect set.
- Fusion runs on the Windows host; this experiment cannot execute from the Mac mirror of either
  repository.
