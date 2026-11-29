# Rented-GPU container images

Four per-model images for the rented NVIDIA lane. One model stack per image so a dependency
upgrade in one cannot break another — the monolith-ComfyUI alternative is too fragile (see
`docs/rented-gpu-architecture.md`). Pins and sources are in `docs/gpu-compat-matrix.md`.

| Image | Models | Profile | Base |
|---|---|---|---|
| `gdl-3d-recon` | SPAR3D, TripoSR | 24GB | cuda 12.1.1 devel |
| `gdl-hunyuan21` | Hunyuan3D 2.1 | 48GB | cuda 12.4.1 devel |
| `gdl-trellis2` | TRELLIS.2-4B | 48GB | cuda 12.4.1 devel |
| `gdl-ltx25` | LTX via ComfyUI | A100/H100 | cuda 12.8.1 devel |

## Maturity

- **`gdl-3d-recon` — generation-verified (both arms).** Built (16.9GB) with all CUDA extensions.
  **Both SPAR3D and TripoSR** ran real end-to-end generations on a local RTX 4070 (12GB):
  container-on-GPU → weight pull → `run.py` → GLB → `emit_manifest` (real GPU identity + hashes) →
  import adapter (schema-valid run) → `mesh_qa`. See runbook Phase 0. Getting a real SPAR3D run
  required three fixes beyond the build, each of which would also fail on a rented pod (GPU-less
  build): (1) HF gated auth — a **fine-grained token needs the "Read contents of public gated repos"
  scope**, and `hf_hub_download` reads the token from `$HF_HOME/token`, so write the token there
  (`huggingface-cli login`), not just `HF_TOKEN` env; (2) install `requirements-remesh.txt` — `run.py`
  reads `args.reduction_count_type` which it only registers when the remesh libs are present;
  (3) build `texture_baker` with **`USE_CUDA=1`** or it compiles CPU-only in a GPU-less build and
  `texture_baker_cpp::rasterize` is missing for CUDA at runtime.
- **`gdl-hunyuan21` — build-verified (incl. texture path).** The image builds (21.4GB) on
  **Python 3.11**; `custom_rasterizer` (CUDA) and `mesh_inpaint_processor.so` (mesh painter) compile,
  and the full paint import chain resolves: `from DifferentiableRenderer.mesh_utils import
  convert_obj_to_glb` + `import bpy` (5.0.1) + `torch 2.5.1+cu124`. The image is on Python 3.11
  specifically because `bpy` (required for `convert_obj_to_glb`) only ships a Linux wheel for 3.11.
  **Residual:** `bpy 5.0.1` is newer than Hunyuan's pinned `bpy==4.0` — import-compat is verified,
  but individual `bpy` ops in `convert_obj_to_glb` run only at generation time, so runtime
  API-compat is a deploy-time check (pin `bpy` to a 4.x cp311 wheel if a `bpy.ops` call breaks).
- **`gdl-trellis2` — build-verified.** The image builds (17.1GB); `torch 2.6.0+cu124`,
  `nvdiffrast 0.4.0`, `utils3d`, and `xformers 0.0.29.post3` all import, verified by a hard guard
  that also asserts torch was not moved. Attention backend is **xformers** (`ATTN_BACKEND=xformers`):
  flash-attn 2.7.3 has no wheel for torch2.6/cu124 and its source build needs psutil/torch, so it is
  best-effort and skipped; xformers is TRELLIS.2's supported fallback and works on Ampere+ (A100/48GB).
  Not generation-verified (needs a 48GB GPU + weights). Building it required five fixes the other
  images did not: an `nvidia-smi` build-probe shim (setup.sh refuses to run without it), working
  around `setup.sh` swallowing failures (no `set -e`), explicit `utils3d`/`xformers` installs, and a
  torch constraint so unpinned xformers cannot clobber torch to cu130.
- **`gdl-ltx25` — build-verified** (19.5GB; video / P3, not part of EXP-0017). ComfyUI + the
  ComfyUI-LTXVideo node install and `torch 2.7.1+cu128` stays pinned (a guard asserts it). Two
  no-GPU-at-build caveats: the q8-kernels (int8 path) build probes for a driver and is skipped
  best-effort — the bf16 path (A100/H100 80GB) is unaffected; and ComfyUI's own GPU probe blocks a
  full CPU import smoke, so runtime import is only confirmed on the pod. Not generation-verified.

Every source repo is cloned at a `*_REF` build arg — pin it to a commit SHA before a production
build. Each Dockerfile carries a `NOTE (maturity)` header.

Lesson from the `gdl-3d-recon` smoke that applies to the others: these repos leave torch/CUDA
unpinned and build CUDA extensions, so their installs use `--no-build-isolation` (reuse the image
torch + pinned setuptools; setuptools 81 dropped `pkg_resources`). Under no-isolation the build
backend must be pre-installed (e.g. `scikit-build-core` for `torchmcubes`), and a couple of
transitive deps needed explicit pins (`flet==0.21.2`, `onnxruntime`). Expect the same class of
fixes when first building the other three.

## Build

Build context is the repo root (images `COPY docker/common/emit_manifest.py`):

```bash
docker build -f docker/gdl-3d-recon/Dockerfile -t gdl-3d-recon \
  --build-arg TORCH_CUDA_ARCH_LIST=8.6 .
```

Set `TORCH_CUDA_ARCH_LIST` to the rented card (8.0 A100, 8.6 A6000/A5000, 8.9 L40S/4090, 9.0 H100)
so the CUDA extensions compile in a GPU-less build. Each Dockerfile declares
`ARG TORCH_CUDA_ARCH_LIST` with a per-image default (3d-recon `8.6`, hunyuan21 `8.0`,
ltx25 `8.0;9.0`, trellis2 `8.0`), so omitting `--build-arg` keeps today's behavior and passing it
actually overrides the arch list (before 2026-09 the build-arg was a silent no-op — the value was
hardcoded in the `ENV` block).

## Run

Weights and outputs live on a mounted network volume at `/vol`, never baked into the image, so
the expensive GPU pod can be destroyed without re-downloading:

```bash
docker run --gpus all -v /path/to/netvol:/vol \
  -e HF_TOKEN=... -e GDL_EXPERIMENT_ID=EXP-0017 \
  -e INPUT=/vol/inputs/mica.png -e OUTDIR=/vol/out/spar3d -e MODEL=spar3d \
  gdl-3d-recon
```

Each entrypoint runs its model, then calls `docker/common/emit_manifest.py` to write a
`manifest.json` (the immutable output packet). Import it into the lab with:

```bash
python scripts/import_runner_manifest.py /path/to/netvol/out/spar3d/manifest.json
```

## Licensing reminders (bake the LICENSE into each image)

- **SPAR3D** — Stability Community License, free under $1M annual revenue; attribution required.
- **Hunyuan3D 2.1** — Tencent Community License; **grants no rights in the EU, UK, or South Korea**,
  so rent the GPU in a non-excluded region.
- **TRELLIS.2** — MIT (but bundled nvdiffrast/nvdiffrec carry NVIDIA terms for redistribution).
- **LTX** — LTX-2 Community License, free under $10M annual revenue; weights are gated on HF.
