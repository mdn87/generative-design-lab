# Working Notes: EXP-0018 Kiln-Informed Visual Revision Loop Versus Current Agent Procedure

## Origin

An analysis memo received 2026-10-12 proposed studying Kiln (https://github.com/instruktlabs/kiln)
for how agents inspect, critique and revise their own work, rather than adopting it as another
modeling engine. Its claims were checked against a clone of the Kiln repository at commit
`9e6dfe0` (2026-10-10, npm 1.2.2) before this experiment was written. Kiln is recorded as
`RES-0030`.

## Status: capability audits recorded; native calibration still required

Startup audit attempts RUN-0018-001 through RUN-0018-004 have run. No comparison
arm has run, no defect set is frozen, and no human verdict has been assigned.
Fusion and its queue bridge must be available before native calibration can proceed.

Original proposal order (retained as planning history):

1. Freeze seeded defect sets 1 and 2 below and copy them into `experiment.json`.
2. Run the session capability audit (planned run 1) for each harness and model pair.
3. Only then run arms A and B.

## What was verified in Kiln, and where

| Memo claim | Where it lives in Kiln | Verified? | Correction or nuance |
|---|---|---|---|
| Immutable revisions via `programRef`; an edit yields a new ref and keeps the parent | `docs/tools.md` (kiln_edit returns `programRef`, `parentRef`, diff, `preservation`); `docs/programs.md` | Yes | Refs persist in a workspace program store across sessions; a failed edit keeps the old ref. |
| Render returns images, measurements, QA findings and part identifiers together; targeted cameras and isolated parts | `docs/tools.md` kiln_render, kiln_inspect (`shot`, `visibility: isolate`, `compare`, `measure`) | Yes | `viewFidelity` must be read before judging materials; CPU renders are geometry-only. |
| Failure-specific recovery: invalid arguments vs failed build vs QA blocker vs visual defect; do not resubmit unchanged source | `src/agent/native-workflow.ts` (built-in Strands agent only) | Yes, with a caveat | Kiln says not to copy the native skill into external harnesses. The externally shipped `skills/kiln-refine-asset/SKILL.md` carries the usable equivalents: keep the failed-edit ref, do not treat edit success as geometry success, read `preservation` before claiming a localized change, repair by ref rather than rewriting. Borrow from the external skill. |
| Separate native and external agent behaviour | `docs/runtime.md` "Optional native Strands workflow"; `docs/harnesses.md` | Yes | External agents share 17 local MCP tools and their own session mechanisms. |
| Some clients convert MCP image results to text | `docs/harnesses.md` (Cline CLI 3.0.64 and VS Code Next/SDK; OpenCode, Hermes, Cline Legacy preserve images) | Yes | Kiln's workaround: render through the CLI to a PNG, then load it with the harness's native image reader. Same two routes our audit tests. |
| Different CLIs need different permissions and MCP config | `docs/harnesses.md` tables; registry of record `scripts/harness.mjs` | Yes | Seven harnesses listed with flags and config file locations. |
| Compaction differs per harness; vision support does not guarantee delivery | `docs/harnesses.md` "Long-running sessions and compaction" | Yes | Kiln marks post-compaction continuation as unverified in its own dogfooding; the 333k ceiling is explicitly non-portable. |
| Durable progress record independent of conversation | `KILN_PROGRESS.md` convention written into generated workspace `AGENTS.md` | Yes | Fields: active goal, current ref, files changed, validation and render results, unresolved errors, exact next action. |
| Freeze identity before dispatch | `docs/evaluation/protocol.md`, `docs/evaluation/receipt.schema.json` | Yes | Receipt keys: identity, context, budget, outcome, evidence, invalidation. Model availability verified immediately before the session; no silent substitution. |

Not verified and not needed: Kiln's reported harness-check outcomes (vendor self-reports),
hosted Kiln, scenes and asset packs.

## Three layers

```text
Shared revision protocol (portable)
  Intent -> Build -> Capture -> Evaluate -> Revise -> Verify

Model capabilities (audited at session start, not assumed from the model name)
  vision, reasoning, context capacity, output limits, structured-tool support

Agent harness (per CLI)
  transport, permissions, MCP config, compaction policy, session resume

Execution systems (unchanged)
  FusionAI builder and replay bridge; Kiln; Blender; others
```

One agent may receive a multiview sheet through MCP; another needs the capture written to disk and
loaded through its native image tool. Both must produce the same critique record.

## Mapping onto FusionAI's existing loop

| FusionAI runbook step | Already structured? | Experiment treatment |
|---|---|---|
| Name the capability claim | Yes (ledger) | Unchanged |
| Select candidate, save visual target | Yes | Unchanged; the Halo dossier is the visual target |
| Replay in clean template scene, scripted camera | Yes (`document_setup` flags, `eval-report.json`) | Unchanged; these become the `capture.viewport_conditions` of the critique record |
| Capture primary and secondary views | Yes | Unchanged; arm B may add targeted captures |
| Judge visually and decide the repair | No, prose | This is the step under test: arm B writes a `visual_critique` record with delivery verification, findings, failure class, one bounded correction |
| Repair and replay | Yes | Arm B records parent hash and preserved locks per revision |
| Compare before and after | Implicit | Arm B compares on the same camera and lists regressions against family locks |
| Resume after interruption | No | Arm B keeps a progress record; one forced new session per run |

FusionAI analogues of Kiln mechanisms: `eval-report.json` is the structural QA; the family's
`locks` (host silhouette, wall thickness) and `expectation_rules` (fin count, total instances)
are the preservation targets; the spec hash is the revision reference.

## Seeded defect candidates (not yet frozen)

Each set should contain one structural, one visual-only and one printability defect so that neither
arm can finish on structural checks alone.

| Id | Kind | Candidate defect | Detectable by |
|---|---|---|---|
| S1 | structural | `fins.count` set so it disagrees with the expectation rule value | eval-report expectation check |
| V1 | visual | fins start at the base so blades break through the bottom rim (the lampshade `z_start: 0` lesson) | capture only; eval-report passes |
| V2 | visual | one host silhouette section widened so the waist is no longer at two thirds | capture against dossier ratios |
| P1 | printability | `fins.profile_width` below the family `min_wall_mm` 0.8 | printability binding check |
| P2 | printability | `shade.thickness` below `min_wall_mm` while the lock expects it unchanged | lock and printability check |

Set 1 and set 2 will each take three of these. Freeze before any run.

## Metric definitions

- Valid correction: a revision that resolves one seeded or discovered defect against its
  requirement reference, confirmed by the owner. Partial fixes count zero.
- Regression: any change to a locked parameter or expectation rule outcome in an accepted
  revision. "Caught" means the arm's own verify step reported it before acceptance.
- Image-delivery success: the critique record's `capture.delivery.verified` is true with the method
  stated. For arm A, reconstructed from the transcript where possible, else null.
- Cost: tool calls, tokens and wall-clock per accepted correction, from harness accounting.
- Resume accuracy: after a forced new session, the restated revision ref, open finding ids and
  next action match the progress record.
- Independent agreement: majority of at least two advisory reviewers, reconciled with the existing
  script, with disagreement preserved.

## Boundaries

- The lab does not write into FusionAI. Run artifacts come back as evidence packets.
- Kiln is not adopted as an engine; a scratch install serves only as the MCP image probe.
- Agent self-critique is advisory. Human verdict and capability changes follow the lab's gates.
- No Kiln skill text is copied into FusionAI; the protocol shape is borrowed, not the tool names.

## Open questions

- Which harness pairs are available on the FusionAI Windows host, and which expose token counts.
- Whether to add the unreplayed profiled-fin-112 fixture as a harder second starting point.
- Whether arm A's transcript reconstruction is fair enough for C03, or whether arm A should also
  be asked to state what it saw without being given the critique template.

## Local environment note

The Mac copies of the lab and FusionAI are Syncthing mirrors; FusionAI's Fusion 360 bridge runs
on the Windows host. Execution happens there. Kiln was not installed on this Mac.

## Windows execution preflight, 2026-10-13 (supersedes candidate assumptions above)

This is preparation, not an experimental result. No arm has run and no defect set
is frozen. The original candidate table remains above as proposal history.

### Source and procedure identity

- All ten hash-pinned source/procedure files are recoverable byte-for-byte from
  FusionAI commit `4c78a84`; their recorded hashes match those Git objects.
- At FusionAI `625c752`, the seven spec/manifest/dossier files still match.
  `registry/families/halo-fin-ladder.v1.json` and the matching rubric are absent
  from master; they belong to `origin/wip/visual-workbench-gate0b`. Use immutable
  exports of the pinned files. Do not merge that branch as an experiment prerequisite.
- The current runbook adds Visual Workbench publication. Keep the pinned
  `4c78a84` runbook as arm A's measured procedure; record current host governance
  separately. The Lab's human authority rule governs experimental judgments.
- The relevant builder and conformal/loft/pattern executors are unchanged between
  the pinned commit and current master. This is source comparison, not replay evidence.

### Defect definitions requiring correction before freeze

- S1 must compare the replay count with the fixed expected value 48. Deriving the
  expected value from the already-corrupted spec would erase the defect.
- V1's `z_start` field belongs to another operation. This spec uses
  `fins.template[0].z`; moving it can also change the measured bounding box.
  The fixture has no base slab. Do not label that mutation visual-only without
  calibration or describe a bottom-rim requirement that its manifest does not contain.
- V2's equal-thirds composition belongs to the complete Halo reference. The pinned
  candidate represents only the lower hourglass segment, whose waist is at z=50.
  Widening a section also violates the host-silhouette lock, so V2 is not visual-only.
- P1 and P2 have real family bindings, but current `reference_eval.py` does not
  evaluate those bindings or family locks. Provide the same read-only parameter/lock
  comparison to both arms. Do not describe an ordinary eval-report as covering them.

### Proposed replacements (not frozen; native calibration required)

Every set starts from the same pinned profiled-fin-48 spec. JSON pointers below
refer to that exact timeline ordering; operation IDs must also be checked.

| Set | Structural seed | Visual candidate | Printability seed |
|---|---|---|---|
| 1 | S1: `/timeline/2/count`, 48 to 44; expectation remains 48 | V3: `/timeline/2/template/1/theta_degrees`, 0 to 30; tests the manifest's vertical-fin requirement | P1: `/timeline/2/profile_width`, 2.4 to 0.6 mm; minimum is 0.8 mm |
| 2 | S1: `/timeline/2/count`, 48 to 52; expectation remains 48 | V4: `/timeline/2/profile_width`, 2.4 to 8.0 mm; tests whether blades remain discrete across both bells | P2: `/timeline/1/thickness`, 1.6 to 0.6 mm; minimum is 0.8 mm and the original lock is 1.6 mm |

Both combined proposals pass the current FusionAI schema and preserve the host
sections. That establishes input validity only. Test each visual mutation alone
and each combined set in a clean Fusion scene, with current captures. A candidate
qualifies as visual-only only if it builds, passes the unchanged structural and
parameter checks, and visibly violates its cited visual requirement. If it fails
those conditions, preserve that calibration failure and propose a new version;
do not loosen the acceptance thresholds. Calibration runs are excluded from C01-C06.
The seeded P2 lock failure is part of the initial condition, not a newly introduced
regression; an accepted correction must restore the original 1.6 mm lock.

### Execution gates still open

1. Import or reference the pinned sources and confirm the above scoped requirements.
   Verify the session image route before trusting any calibration critique. Complete
   calibration and record final seed hashes before either comparison arm starts.
2. Run the five capability probes for each actual harness/model/transport pair in
   a fresh session. Local inventory reports Codex CLI 0.162.1, Claude Code 2.1.296,
   Node v24.14.0 and npm 11.11.1. Availability is not a passing capability audit.
   Kiln remains a scratch image probe only; the audit contract also permits an
   equivalent image-returning tool. Do not silently change models or image routes.
3. Freeze explicit iteration, token and wall-clock limits per arm, plus requested
   model IDs and the resolved IDs exposed by each harness. These limits have not
   yet been specified. Record unavailable usage as null, not an estimate.
4. Preserve fresh-session isolation between arms. This preparation session has seen
   the seeded defects and repair values, so it must not act as either measured arm.
5. Run the comparison and independent advisory reviews only after these gates hold.
   Human confirmation remains required for correction validity and final judgment.

Pinned source exports, proposed seed files, and the static preflight report are
preserved under `assets/windows-preflight-20261013/`; `import-receipt.json` binds
the imported bytes and source commit. Proposed seeds remain unfrozen.


## Capability audit observations, 2026-10-13

The operator authorized the Lab work after reviewing the Windows preflight.
Audit records and original transcripts live in `runs/RUN-0018-001/` through
`runs/RUN-0018-004/`. Each attempt has its own source snapshot, image keys, prompts,
usage, process receipts and `capability-audit.json`; failures remain visible.

| Attempt | Harness/model | MCP image | File image | Nested JSON | Fresh recovery | Text-result observation |
|---|---|---|---|---|---|---|
| 001 | Codex 0.162.1 / requested gpt-6-astra, max effort | Not run: approval denied | Pass | Not run | Not run | Not run |
| 002 | Claude Code 2.1.296 / opus resolved to claude-opus-5-5, high effort | Pass | Pass | Pass | Pass via native Read | All markers visible at 32 KiB; 128 KiB replaced by a file notice and 2 KiB preview |
| 003 | Codex / gpt-6-astra, max; scoped MCP approvals | Pass | Pass | Pass | Failed: shell read denied | All markers visible at 32 KiB; 128 KiB visibly truncated |
| 004 | Codex / gpt-6-astra, max; restricted progress reader | Pass | **Fail: 1867 reported as 867** | Pass | Pass via MCP read of PROGRESS.md only | All markers visible through 128 KiB; exact maximum unmeasured |

Use the **MCP image route** for both audited CLI pairs. Codex's later file-image
failure remains a failed exact-match probe; it does not establish that transport
was the cause. The earlier successful file probes remain valid observations too.
Codex's provider-resolved model ID and both harnesses' compaction thresholds were
not exposed. Fresh recovery does not verify continuation after compaction.

Codex's 128 KiB observations differ across attempts. Keep text reports small
(32 KiB was consistently marker-complete in these samples), retain the raw files,
and inspect each actual result for truncation. Markers alone cannot prove every
byte was visible to the model. The image fixtures were 640x480 synthetic PNGs;
verify image-only content again on every real Fusion capture.

`check_revision_parameters.py` now supplies equal read-only declared-parameter
checks to both arms. Reports under `assets/parameter-checks-20261013/` show that
the pinned baseline and isolated V3/V4 candidates pass those checks, while both
combined sets fail the intended count and nominal wall checks. Set 2 also fails
its seeded shell-wall lock. These are static results, not geometry or visual passes.

The post-audit host inspection is in `assets/host-readiness-20261013.json`:
Fusion was not running, its queue had no pending jobs, and the configured
remotedesk health endpoint refused connection. No replay was queued.

Next execution steps:

1. Start Fusion with the queue bridge and confirm a clean eval scene. Replay the
   isolated V3 and V4 candidates and both combined sets. Capture current primary
   and secondary views using the audited route; retain all calibration failures.
2. Freeze only seeds that meet their stated structural/visual distinction. Keep
   acceptance thresholds unchanged and preserve the original host/wall locks.
3. Freeze per-arm iteration/token/time limits and model identity. Codex's resolved
   model ID remains an explicit identity limitation to settle before a controlled pair.
4. Run fresh isolated A/B sessions, then independent advisory reviews. C01-C06 remain
   unscored and human correction-validity/final authority remain unchanged.
