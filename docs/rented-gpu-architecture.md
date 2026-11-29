# Rented NVIDIA and Hosted 3D/Video Architecture

This document defines how the lab plans to run open-weight 3D and video models on rented
NVIDIA GPUs, and how that lane relates to hosted services and to FusionAI. It is design
intent for active Phase 1 research, not a record of proven workflows. Nothing here is
tested until an experiment records real evidence. See `docs/roadmap.md` for phase status
and `docs/toolchain-map.md` for the evidence-ownership view.

## Boundary first

The lab owns the experiment, normalization, cost evidence, evaluations, and verdict. It does
not become the implementation of every model runtime. ComfyUI, rented-GPU scripts, hosted
services, and FusionAI produce immutable export packets that the lab imports. This preserves
the rule in `docs/architecture.md`: no external product becomes the architecture, and the
lab can replace a model or service while keeping the question, benchmark, rubric, and
evidence history.

## Runner topology

The rented lane is not one giant ComfyUI installation containing every model. The dependency
stacks are incompatible enough that a monolith becomes fragile almost immediately. Instead a
single lab job specification fans out to a hosted adapter or a per-model NVIDIA container,
and every path returns the same immutable output packet.

```text
Claude / Codex / Orca
          |
          v
Generative Design Lab job specification
          |
          +---------------- Hosted adapter
          |                 Hi3D / Meshy / Tripo
          |                 RES-0028 / RES-0015 / RES-0016
          |
          +---------------- NVIDIA runner (RunPod, RES-0026)
                            |
                            +-- gdl-3d-recon    SPAR3D / TripoSR      (RES-0029 / RES-0022)
                            |
                            +-- gdl-hunyuan21   Hunyuan3D 2.1         (RES-0020)
                            |
                            +-- gdl-trellis2    TRELLIS.2             (RES-0021)
                            |
                            +-- gdl-ltx25       LTX-2.5 / ComfyUI     (RES-0012 / RES-0011)
          |
          v
Immutable output packet
          |
          +-- GLB / OBJ / STL / video
          +-- input and output hashes
          +-- model commit and weight revision
          +-- container digest
          +-- GPU identity
          +-- generation parameters
          +-- timing and cost
          +-- logs and failures
          |
          v
Blender / slicer / visual evaluation
          |
          v
Optional FusionAI parametric counterpart
          |
          v
Human verdict
```

The output-packet fields above map onto the lab's run record (`schemas/run.schema.json`):
generator model and revision, environment hardware and container, workflow hash, input and
output assets with sha256, timing, cost, errors. The rented lane does not invent a new
evidence format; it fills the existing run contract.

## Container definitions (planned)

Four per-model images, each pinned independently so one model's dependency upgrade cannot
break another. None of these is built or tested yet.

| Container | Models | Server profile | Notes |
|---|---|---|---|
| `gdl-3d-recon` | SPAR3D (RES-0029), TripoSR (RES-0022) | 24GB | Inexpensive reconstruction baseline lane. |
| `gdl-hunyuan21` | Hunyuan3D 2.1 (RES-0020) | 48GB | Full pipeline reaches ~29GB; 24GB forces sequential load or offload. |
| `gdl-trellis2` | TRELLIS.2 (RES-0021) | 48GB | 24GB meets the minimum but leaves little margin for high-res export, PBR, Blender. |
| `gdl-ltx25` | LTX-2.5 (RES-0012) / ComfyUI (RES-0011, RES-0013) | A100 80GB / H100 | Python 3.12 / CUDA 12.7; ~200GB persistent storage. Video blocks only. |

Stable Fast 3D (RES-0023) can be added to `gdl-3d-recon` if a reconstruction sweep wants a
third lightweight point of comparison, but it and TripoSR are older lightweight baselines,
not likely quality winners.

## Server profiles

1. **Reconstruction server (24GB NVIDIA).** SPAR3D, TripoSR, and optionally Stable Fast 3D.
   The inexpensive baseline lane. A smaller GPU can run them, but 24GB leaves room for
   Blender rendering, upscaling, segmentation, or batching without constantly rebuilding the
   environment.

2. **High-quality 3D server (48GB-class NVIDIA).** Hunyuan3D 2.1 and TRELLIS.2 in separate
   containers against the same persistent model-and-output volume. A 24GB card technically
   meets TRELLIS.2's minimum, but leaves little margin for higher-resolution exports, PBR
   processing, Blender, and intermediate allocations. Hunyuan's official complete pipeline
   already reaches about 29GB, so a 24GB card would require sequential loading or offloading.
   A 48GB rental is the more useful experiment.

3. **LTX video server (A100 80GB or H100).** Only during video experiment blocks, with its
   own Python 3.12 / CUDA 12.7 container and roughly 200GB of persistent storage. Renting
   this hardware to run TripoSR or SPAR3D would be wasteful.

## Container vs network volume

The container holds the software environment. The network volume holds model weights, inputs,
run packets, and results. RunPod network volumes survive Pod deletion and can be reattached to
later machines, which prevents each rental session from becoming a lengthy model-download
exercise. This split is why RunPod (RES-0026) is the planned first provider: reusable private
templates plus a persistent volume let the expensive GPU Pod be destroyed while weights and
outputs persist.

Vast.ai (RES-0027) comes afterward as the cost experiment. Marketplace host reliability,
networking, and security tier introduce additional variables, so it is not the place to
establish the baseline workflow.

## FusionAI's actual role

FusionAI is not the RunPod controller or a generic model router. The accepted Visual Workbench
architecture defines it as a local, single-user CAD compiler and evidence browser
(`docs/integration-boundaries.md`). The Workbench reads evidence; it does not control Fusion or
external runtimes.

FusionAI also does not turn arbitrary generated GLBs into clean parametric Fusion models. It
compiles intent into a validated JSON specification, and its deterministic builder creates
Fusion timeline operations. That is fundamentally different from importing a triangulated AI
mesh. A visually impressive mesh and an editable, dimensionally controlled, printable CAD model
are different deliverables.

For a generated asset the practical sequence is:

```text
Hi3D / Hunyuan / TRELLIS mesh
             |
             v
Blender and slicer validation
             |
             +-- retain as a mesh asset
             |
             +-- manually repair / remesh
             |
             +-- use as reference for a FusionAI
                 parametric reconstruction
```

## Operational-layer status

The deterministic, no-GPU, no-money parts are now built so deploy day is "run it," not "finish
building it." What remains is only what genuinely needs a rented GPU and a card on file.

Scaffolded (authored + locally verified, no GPU required):

- **Pinned CUDA / Python / model compatibility matrix** — `docs/gpu-compat-matrix.md`, sourced per model.
- **Four Dockerfiles + entrypoints** — `docker/gdl-3d-recon`, `gdl-hunyuan21`, `gdl-trellis2`,
  `gdl-ltx25`, each authored from the matrix (shell syntax checked; not yet image-built).
- **RunPod template-as-code + lifecycle scripts** — `infra/runpod/template.json`, `start.sh`,
  `stop.sh`; cost is auto-computed from the hourly rate, no hard-coded prices.
- **GPU-runner / ComfyUI import adapter** — `scripts/import_runner_manifest.py` +
  `integrations/gpu-runner/` contract, unit-tested locally (manifest -> schema-valid run record).
  This pulls the Phase 2 import work forward so external runs need no manual transcription.

Partly done:

- **All four container images build locally** and pass import smokes to the no-GPU limit:
  `gdl-3d-recon` (16.8GB), `gdl-hunyuan21` (21.4GB, Python 3.11 for bpy/texture), `gdl-trellis2`
  (17.1GB, xformers backend), `gdl-ltx25` (19.5GB). Every dependency/build fix is committed. See
  `docker/README.md` for the per-image status and residuals.

Still open (needs the rented GPU — the single human checkpoint):

- **Tested Docker images running real generation** — a first generation on real 24GB/48GB/80GB
  hardware with weights. Build-verified is not generation-verified; runtime-only residuals remain
  (Hunyuan bpy 5.0 vs 4.0 op-compat, TRELLIS/LTX GPU-gated components).
- **Recorded startup / download / generation / shutdown costs** — produced automatically by
  `start.sh` + `emit_manifest.py` once a pod runs.
- **Completed hosted-versus-rented 3D benchmark** — `EXP-0017`, which becomes "run the four
  containers and import their manifests" once the images are built.

Resource records stay `planned-test` / `watchlist` until a real run produces evidence. Closing the
remaining three turns RES-0026 and experiment 19 from researched placeholders into built container
images and one recorded benchmark.

## First real rented-GPU experiment

The useful first comparison is one input image, object, scale target, and evaluation rubric
across four 3D arms, defined as `EXP-0017` (curriculum item 19):

- One hosted quality run through Hi3D (RES-0028) or Meshy (RES-0015).
- One Hunyuan3D 2.1 (RES-0020) run on a 48GB NVIDIA instance.
- One TRELLIS.2 (RES-0021) run on the same GPU class in a separate container.
- One SPAR3D (RES-0029) run as the inexpensive reconstruction baseline.

Measure geometry fidelity, unseen-side plausibility, component separation, PBR channels, UV
quality, polygon count, manifold state, slicer acceptance, cleanup time, generation time,
startup overhead, total rental cost, and reproducibility.

LTX is not included in that comparison. It gets a separate video experiment using the same
lab run format.
