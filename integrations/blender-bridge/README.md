# Blender mesh workflow

Use a disposable Blender session to prepare a static figure for digital slicing. The workflow accepts a self-contained GLB, STL or PLY, reduces the mesh to a triangle budget, uniformly scales it in millimetres and exports a binary STL. It then repeats the edit from the original input in a fresh process, measures both exports and slices them independently. Bake the desired pose into the source mesh when starting from a rig or animation.

EXP-0028 approved this use of the bridge for similar disposable scenes, with an independent checkpoint and export checks. The experiment's AETA intake, Autowork roundtable, timing results and human decision are recorded separately. [Planning evidence](../../experiments/EXP-0028-blender-bridge-gryphon/planning-evidence.json) · [Pilot conclusion](../../experiments/EXP-0028-blender-bridge-gryphon/conclusion.md)

## Run on a workstation

The supplied configuration pins the Windows executables for Blender 4.4.3, OrcaSlicer 2.3.2-rc and rust-blender-mcp v0.2.1, the bridge and slicer DLLs, three Elegoo Neptune 4 / PLA profiles and OrcaSlicer's effective profile digest. The command checks the installed files against that configuration and qualifies the slicer with a 20 mm cube. The fixture produced 100 model-extruding layers at the pinned 0.20 mm profile.

From the repository root, install the coordinator dependencies in a project-local Python 3.11+ environment. Set `BLENDER_PATH`, `BLENDER_BRIDGE_PATH` and `ORCA_SLICER_PATH` to the installed executables or pass `--blender`, `--bridge` and `--orca`. Keep the bridge executable beside its DLL. The workflow resolves the installed slicer profile inheritance. `--profiles DIR` also accepts the three hash-matched flattened profiles. [Pinned configuration](exp0028.json)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r integrations/blender-bridge/requirements.txt
python scripts/blender_workflow.py sample --out .vol/example/source.stl
python scripts/blender_workflow.py qualify .vol/example/source.stl --out .vol/example/inspection
python scripts/blender_workflow.py pair .vol/example/source.stl --triangles 1200 --size-mm 36 --driver agent --out .vol/example/comparison-run
python scripts/blender_workflow.py check-page .vol/example/comparison-run/comparison
python scripts/blender_workflow.py recover .vol/example/source.stl --out .vol/example/recovery
```

The default `direct` driver runs the recipe or typed calls from the coordinator. The `agent` driver and the visual qualification use an authenticated Codex CLI session with a job-specific MCP station. `--model` and `--codex` select the model and executable. The station exposes operations on one figure, an export into the job directory, and an independent STL reader. The desktop coordinator runs long Blender subprocesses and returns their measured results to the station. Job-local Blender processes use explicit PIDs and disable bridge script execution.

The sample generates an asymmetric 4,032-triangle column. For a new input, use a fresh output directory. Target defaults are 100,000 triangles or the input count when lower, a 55.3 mm longest axis, 5% triangle tolerance and 0.1 mm size tolerance. Set `--layer-mm` to a height within the printable geometry. The HTML shows the actual extrusion layer used.

## Commands and evidence

| Command | Evidence |
| --- | --- |
| `run INPUT --method bridge\|recipe --out DIR` | Source snapshot, starting checkpoint, edit receipts, replayed STL, four fixed-scale views, topology report, calibration and two OrcaSlicer outputs. |
| `pair INPUT --out DIR` | Runs both methods sequentially. It repeats in the opposite order when the first complete-job difference reaches both 15% and 30 seconds. `--repeat` always runs both orders. The offline comparison uses the first completed pair. |
| `qualify INPUT --out DIR` | In a target and decoy scene, the model reports a hidden code and shape from image pixels and checks mesh count and bounds. Independent snapshots verify both sessions afterward. |
| `recover INPUT --out DIR` | Both methods scale and export a copy before encountering an absent modifier. A fresh Blender process restores the checkpoint. This default case measures a refusal before the failing call changes the mesh. |
| `recover INPUT --case partial-edit --out DIR` | Tests the bridge's automatic undo during a two-object edit. A separate control shows what applying the first object's modifier changes. The coordinator measures both objects, a neighboring session, the earlier export and a fresh restore. |
| `verify DIR` | Reopens the manifest, checks the required evidence and verifies each inventoried SHA-256 against the files. |
| `summary DIR [--out FILE]` | Exports measured values and hashes suitable for an experiment record without copying private media, native paths or agent transcripts. |
| `compare FIRST SECOND --out DIR` | Verifies both runs and matches their source, slicer profile and full parameters. Produces a private offline A/B page and a separate allocation and hash receipt. |
| `check-page DIR [--out FILE]` | Opens the report offline in Edge, switches all four views, verifies the eight decoded images and both slice plots, and checks for network requests. Use `--browser chrome` or `chromium` for another installed Chromium browser. |

Read `qa/geometry.json` for the independent triangulation and dimensions, `qa/mesh.json` for topology, and `qa/slices.json` for actual extrusion and slicer warnings. Fresh replay must match the canonical triangle digest at 0.001 mm. Camera angle, yaw and framing are shared across comparison arms. The agent's native inspection images and the fixed renders of the exported STL have separate receipts.

Each attempt gets its own directory. A failed job keeps its logs, partial outputs and a failed manifest. An interrupted process can leave an unsealed directory, which `verify` rejects. Retrying uses a new directory. Successful packets include the input and tool hashes. Private packages can contain the complete source geometry, file paths, model transcripts and G-code. Keep them in the local evidence store. The [workstation validation](validation.json) records the digital results and the limits of the checks.

## Automatic undo after a partial edit

The test asks Blender to apply a displacement modifier to Figure and Companion in one call. Figure has the modifier. Companion does not. A job-local observer reads raw geometry and the modifier stacks immediately before Blender undoes the edit. A request ID, process ID, scene file and byte offsets in the event log bind that observation to the failing call. The coordinator independently opens the before and after scenes in Blender and reopens the earlier STL.

The new `rollback` packet records `automatic_rollback` in `result.json`. A value of `true` requires evidence that the first mesh changed and that the measured post-call scene matches its starting state. A value of `false` means a measured change remained or restoration was incomplete. A conclusive observation of either outcome can pass the test if the independent recovery and isolation checks also pass. Missing evidence yields `null` and a failed packet. Existing `recover` packets keep their original meaning. [Measured cases and retained attempts](rollback-validation.json)

## Slicing and repairing the reduced gryphon

The first floating contours begin in air. An independent repeat also found a localized change in model extrusion with the same STL and profile. The scripted recipe and the typed bridge produced the same repaired geometry, and the recipe was faster in both orders. [Diagnosis, repair results and reproduction commands](slice-diagnosis.md)

## Build the TableForge Beacon Lantern

The Tideglass Beacon Lantern is a two-state inventory reward for TableForge’s Quarantine Relay. The [editable authoring script](beacon-lantern/author.py) creates the brass frame, leather handle and six-sided lens in an empty Blender scene.

From a fresh checkout, install the Python requirements listed above and select the pinned Blender and bridge executables with `BLENDER_PATH` and `BLENDER_BRIDGE_PATH`. Both executables and the bridge library are checked against the configuration. This example uses Blender and the bridge only.

```bash
python scripts/tableforge_beacon_lantern.py .vol/beacon-lantern-01
python scripts/blender_workflow.py verify .vol/beacon-lantern-01
```

Choose a new output directory for each attempt. `--blender`, `--bridge` and `--config` can supply explicit paths. Adding `--browser-channel msedge`, `chrome` or `chromium` exercises the offline page at desktop and mobile widths and saves a screenshot. The chosen browser must be installed.

Open the generated `index.html` directly or copy that single file to another machine. It embeds both GLB downloads, the editable Blender scene and Python source, the two renders, 32 px and 96 px icons, a four-view inspection sheet and the export measurements. The builder checks both states against the prototype’s geometry and material fingerprints. A read-only bridge client with script execution disabled inspects the handle and lens in a dedicated Blender process and records the four named views. The output directory also retains the source files, native receipts and artifact hashes. A failed attempt keeps its partial outputs and failure manifest.
