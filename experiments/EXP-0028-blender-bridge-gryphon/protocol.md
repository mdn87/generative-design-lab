# EXP-0028 · Blender bridge gryphon comparison

**Decision.** Is it worth keeping a job-local Blender bridge for this mesh-editing workflow? Start with a copied scene and an image returned to the acting agent. A full editing comparison earns its place only when the operator can verify which scene the bridge inspected and what the agent actually saw.

**Planning evidence.** AETA appraised the pinned source. Autowork's roundtable is advisory planning evidence. The baseline performance measurements, candidate executions and human decision belong to this new experiment. [Planning receipts](planning-evidence.json) · [Manual AETA assessment](https://github.com/mdn87/aeta/pull/27)

The first native intake examined typed inspection and execution settings. A second covered process selection, the transaction wrapper, scene snapshots and the image path. It recommended a narrow trial of all three mechanisms. Both native runs ended at `appraisal-stopped` with `needs-operator` for target mapping, confidence 0.50 against a 0.70 continuation threshold, and no target module. The lab is a separate project. Native AETA dispatch would require a legitimately resolved target and its normal approval. A separately authorized lab run should record its actual authority. This plan supplies neither an AETA dispatch nor a human verdict.

## Ownership and materials

| Owner | Deliverable |
|---|---|
| Lab coordinator | Freeze the common work order, versions, workspaces, image route, scoring rules and anonymous allocation. Assign a new run ID to each execution. Bind native evidence to the lab record by SHA-256. |
| Blender runner for each arm | Own the process, scene, operations or recipe, checkpoints, exports, logs and error receipts. Preserve partial artifacts and every attempt. |
| Independent verifier | Reopen actual exports, replay from source, measure geometry, re-slice, render fixed views and generate the review from the frozen outputs. The verifier is separate from the acting agent. |
| Human reviewer | Judge visible quality and, after the reveal, decide whether the measured benefit justifies operating the bridge. FusionAI and Aire have no execution role in this comparison. |

Use the private Hi3D gryphon from RUN-0017-019. Its SHA-256 is `e477200a046e70a418b6af87b533104c09f9013b613252f4e4ea41a3604c7dfe`. EXP-0019 reduced 2,000,000 triangles to 100,000, reached 55.300 mm on the longest axis, replayed successfully, and produced model extrusion on 201 layers. Its successful outputs establish feasibility. Measure the current control from a fresh start. [Common work order](../EXP-0019-torc-handoff-token-usage/design-brief.md) · [Independent checks and profile digest](../EXP-0019-torc-handoff-token-usage/evidence/pair-02/blind-scores.json)

## 1. Freeze the setup

1. Reserve new job directories and record input, scene, candidate executable and native bridge hashes. Pin the upstream source at `3e0b2b330babf77eef2296ee7cc1163be5b2ca4a`. Verify Blender 4.4.3, OrcaSlicer 2.3.2-rc, machine/process/filament profiles, harness, model and effort. The measured pair must share them. [Pinned upstream CLI](https://github.com/EL4CTEO/rust-blender-mcp/blob/3e0b2b330babf77eef2296ee7cc1163be5b2ca4a/crates/server/src/main.rs)
2. Freeze the input orientation, scale and named target object. Prepare independent copies and a second *disposable* Blender scene containing a distinct marker. Record both scene identities, object transforms, mesh fingerprints, and initial file inventories. Keep the original mesh outside writable job directories.
3. Freeze a two-column list of exactly what the control and candidate can access. Record process topology, permitted calls, versioned verifier tools, unavailable functions, equal retry allowances and the shared time limit. Freeze the common brief, cameras, profile and scorer revisions before releasing either arm. Run the pinned slicer and G-code checker on the existing 20 mm calibration cube. Verify the expected 100 extruding layers and effective-profile hash. Record the timestamps and hashes in the private manifest.

## 2. Run the smallest desktop pilot

Start the pinned bridge's job-local `launch` on a prepared copy. Record the launched PID and scene identity. Connect with `--pid <job-pid> --read-only --exec off`. Restrict the acting agent to `scene`, `mesh_get` for counts/bounds, and `look` for named angles. Add a typed inspection operation only when its purpose and arguments are recorded. The supervisor owns launch, files and session selection.

With both disposable scenes open, have the agent identify the intended object, report triangle count and world-space bounds, and describe the views. Use an opaque random code and shape visible only in the returned pixels to test the **actual bridge-to-model image route**. Keep the answer key outside tool text, object names, filenames and the agent's workspace. Record the capture hash, model answer, route and turn. A PNG on disk can independently verify the capture but cannot establish delivery through the bridge. [Lab image-delivery contract](../../integrations/agent-revision-loop/session-capability-audit.contract.json)

**Pass the probe** when the job identity and marker agree, the triangle count agrees exactly, each reported bound agrees with the independent read within one least reported unit after conversion, the model reports both hidden values correctly, and the original, target geometry and decoy retain their pre-probe fingerprints. Record units and rounding before the calls. Preserve the tool list, mismatches and partial images on failure. The smallest useful finding can be that inspection works while typed editing remains untested.

## 3. Compare the normal editing jobs

Run the control first and candidate second, serially on the same available machine. Give each a fresh session, identical brief and access to the same independent validation tools. The control uses the existing scripted Blender route with an executable recipe. The candidate uses the pinned bridge, explicitly targets its copied edit scene, keeps `--exec off`, and uses only the typed operations needed for the work order. Capture each named target and the actual before/after measurements. If an operation is unavailable, preserve the failure and stop that arm. Both arms may use the same trusted external verifier.

For each delivered packet, the verifier runs these checks before seeing the method labels.

| Check | Evidence that passes |
|---|---|
| Source, shape and scale | Input hash matches. Independent measurement of the delivered STL finds 95,000–105,000 triangles and a 55.3 ± 0.1 mm longest axis. Inspect XYZ extents, proportional scale, orientation and fixed views. Record topology and defects with mesh QA. |
| Fresh replay | Start a new Blender process from the original input and the saved recipe or typed operation log. Compare with that arm's submitted STL using the order-independent triangle digest rounded to 0.001 mm. Retain both raw file hashes as well. |
| Digital slice | Submitted G-code and independent re-slice match the frozen effective profile and contain positive XY model extrusion on at least two distinct layers. Preserve warnings, observed repairs, command status and hashes. Use the checker that handles leading decimals and feature types carried across layer boundaries. |
| Visual evidence | Generate quarter, front, side and back views from the delivered STL with identical orientation, camera, framing, lighting and pixel size, plus the same 10 mm layer from each independent re-slice. Keep the bridge's own angle sheet as separate evidence about what the agent could inspect. |

Use the lab's renderer and numerical QA. A reference-shape comparison can supplement the mesh report when the reference and alignment are recorded. Its scale normalization makes the direct millimetre check essential. [Renderer](../../scripts/render_mesh_views.py) · [Mesh QA](../../scripts/mesh_qa.py) · [Geometry comparison](../../scripts/mesh_compare.py)

**Timing.** Start each arm immediately before its first job-specific setup and stop when the independent verifier seals its evidence packet or records terminal failure. Log setup, edits, export, replay, rendering, slicing and verification on the same clock. Record one-time bridge preparation separately and show first-use total including it. Record calls, turns, errors, retries, operator intervention count/minutes and observable tokens. Use `null` for an unavailable measurement. Charge shared calibration once, report it separately, and keep planning and human voting outside both timings.

Charge recovery needed during an ordinary job to its clock. Time the deliberate fault exercise separately. Different observed retry counts are evidence when both arms had equal allowances. An unrecorded intervention, different allowances, an incomplete output or a missing clock endpoint makes the pair ineligible for a speed claim.

Use a 30-minute limit per normal arm, including routine retries. Preserve the clock and the first attempt across retries. A timeout occupies its assigned slot. A speed result requires two passing, comparable pairs. Freeze a practical threshold of **both 15% and 30 seconds** saved per pair, calculated against that pair's control. Repeat with the candidate first in fresh jobs if the first pair meets that bar or shows an independently verified inspection or recovery advantage worth repeating. Record cache and topology differences. Two pairs support a decision about this gryphon on this desktop.

## 4. Verify recovery on separate copies

Restore the same independent checkpoint for both routes. Keep a second disposable session open. Give both arms the same bounded edit and an ordinary typed-operation failure supported by the installed tool. Freeze the expected state and artifact inventory before the attempt. Observe the target by name, inspect numerical changes, retain the tool's receipt and compare the actual post-failure state to the checkpoint.

Report whether the arm detected the wrong state, whether automatic undo succeeded, what the independent checkpoint restored and which external files remained. Credit rollback only after a verified mutation and independently matching restored geometry, transforms and relevant scene state. Inspect exports and renders by file hash and reimport since they can survive scene undo. A pre-mutation refusal measures error reporting. An unavailable post-mutation case leaves rollback untested. Keep the original and decoy checks in every case.

A practical inspection or recovery benefit requires the candidate to identify a verified discrepancy the control missed, or restore the same verified state with at least one fewer human intervention. Repeat that observation on fresh copies before recommending the practice. A faster tool call or a more detailed text receipt alone earns no benefit claim.

## 5. Review the evidence and decide

Use **one private desktop HTML comparison** by default. Generate it from the sealed comparison manifest. Randomize sides independently of execution order and keep the mapping outside the HTML, filenames, alt text and image metadata. Show a shared view selector, equal-size A/B images and a short question about which figure better preserves the crest, feather separation and overall silhouette. Allow either side, a tie, neither usable, or a skipped judgment, plus a reason. Keep the original wording of the vote. If the page only displays images, record the response separately against the page hash and the displayed labels.

For cleared material, a UTP `judge` card can instead carry one equal-layout PNG contact sheet per arm. Generate the card with `utp new judge`, run `utp check`, and submit through the project's protected review at voting time. Save the review/card revision and media hashes. UTP rejects identical previews. Present truly identical outputs locally, preserving their original bytes. The local route also keeps private gryphon imagery on the workstation.

Before presentation, open all five views with networking disabled and check each side, caption and source binding. Seal the ballot before disclosing method names, timing, recommendations or bridge-specific receipts. Broken or missing media require an evidence correction with a new manifest revision. After the reveal, show the edit receipts versus independent measurements, recovery evidence, maintenance burden and paired times. Ask separately whether to keep the baseline, borrow an individual practice, or continue the bridge pilot. The reviewer owns that decision.

The planning rehearsal opened the prior private EXP-0019 comparison in Edge offline. All ten images decoded across its five view choices. A synthetic two-PNG UTP card passed local validation, while the identical-image control produced the expected rejection. A new comparison still needs its own checked pixels, mappings and ballot.

## What to deliver

Create additive run and evaluation records under this experiment. Each attempt gets its own ID, native log/checkpoint/export locations, SHA-256 manifest, timestamps, interruption or retry reason, and verifier results. Keep the private inputs, G-code, captures, transcripts and allocation key local. A public summary can carry redacted references, measurements and hashes. Record an operational limitation even when another stage passes. An adoption decision requires human review of the measured evidence.

| Execution order | Work to deliver when the pilot starts |
|---|---|
| 1. Coordinator | Write a new private `freeze.json` for this experiment. Bind the work order, binaries, profiles, tool matrix, camera settings and budget. Keep the side allocation in a separate sealed file. |
| 2. Runner | Produce the inspection receipt first. For each admitted job return its recipe or typed operation sequence, checkpoint, timestamps, output files and a hash manifest. |
| 3. Verifier | Run the frozen scorers on the submitted copies. The previous private verifier and G-code checker are under `.vol/exp19-pair02/`. Their hashes are in the planning receipts. Adapt input and output locations in the new job directory before use. Emit a scored manifest for every attempt, including incomplete ones. |
| 4. Review coordinator | Generate the local HTML or UTP previews from the scored manifest, verify both sides, save the vote against its exact revision, then release the mapping and paired accounting. |
| 5. Lab maintainer | Record the human decision and the scope it covers. If required evidence is missing or a required gate fails, report the failed stage and leave the comparison without a winner. |
