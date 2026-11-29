# Pinned GPU Compatibility Matrix

Pinned CUDA / Python / PyTorch / model facts for the four rented-GPU containers, so a build is
deliberate rather than guesswork. Every row is sourced from the upstream repo or model card as
of the `Verified` date. This is a **dated research snapshot** — recheck upstream before a build,
because these stacks pin nothing themselves and drift.

Maturity note: the Dockerfiles in `docker/` are authored from this matrix but have **not been
built or run on real GPUs yet**. Building and a first smoke run are the deploy-day step. See
`docs/rented-gpu-architecture.md` for the topology and `docs/roadmap.md` for status.

## Matrix

| Container | Models (resource) | Server profile | Python | CUDA base image | PyTorch (index) | Weights | Gated | Min / rec VRAM | License |
|---|---|---|---|---|---|---|---|---|---|
| `gdl-3d-recon` | SPAR3D (RES-0029), TripoSR (RES-0022) | 24GB | 3.10 | `nvidia/cuda:12.1.1-cudnn8-devel-ubuntu22.04` | 2.5.1 (cu121) | SPAR3D 7.4GB, TripoSR 1.7GB | SPAR3D yes / TripoSR no | ~10.5GB / 24GB | SPAR3D Stability Community ($1M), TripoSR MIT |
| `gdl-hunyuan21` | Hunyuan3D 2.1 (RES-0020) | 48GB | 3.11¹ | `nvidia/cuda:12.4.1-cudnn-devel-ubuntu22.04` | 2.5.1 / tv0.20.1 (cu124) | ~14.9GB | likely (HF_TOKEN) | 29GB full / 48GB | Tencent Community (100M MAU; **excludes EU/UK/KR**) |
| `gdl-trellis2` | TRELLIS.2 (RES-0021) | 48GB | 3.10 | `nvidia/cuda:12.4.1-cudnn-devel-ubuntu22.04` | 2.6.0 / tv0.21.0 (cu124) | ~10–15GB (verify) | no | 24GB / 48GB | MIT (nvdiffrast/nvdiffrec have NVIDIA terms) |
| `gdl-ltx25` | LTX-2.3/2.5 via ComfyUI (RES-0012/0011) | A100 80GB / H100 | 3.12 | `nvidia/cuda:12.8.1-cudnn-devel-ubuntu22.04` | 2.7.x (cu128) | int8 ~35GB / bf16 ~55–60GB | yes (HF_TOKEN) | int8 24GB / bf16 66GB→80GB | LTX-2 Community (<$10M free) |

¹ `gdl-hunyuan21` runs **Python 3.11**, not the base image's 3.10: its texture stage needs `bpy`
(Blender-as-a-module) for `convert_obj_to_glb`, and `bpy` only ships a Linux wheel for 3.11.

Verified: 2026-08-24. All four require a **`-devel`** base image (they compile CUDA/C++
extensions; `-runtime` images fail). Set `CUDA_HOME=/usr/local/cuda` and a
`TORCH_CUDA_ARCH_LIST` matching the rented card (8.0 A100, 8.9 L40/4090, 9.0 H100) so extensions
build cleanly in a GPU-less build container.

## Per-container build-critical facts

### gdl-3d-recon — SPAR3D + TripoSR
- Neither repo pins torch; install torch **first** with `--index-url .../whl/cu121`, then requirements.
- Compiled extensions (the failure points): SPAR3D `texture_baker` (CUDA) + `uv_unwrapper`
  (C++17/OpenMP); TripoSR `torchmcubes` (CUDA, `git+https://github.com/tatsy/torchmcubes.git`).
- Needs `git`, `build-essential` (C++17 gcc), `ffmpeg`, `libgl1`/`libegl1` (TripoSR imageio/moderngl/rembg).
- SPAR3D weights are **gated**: accept the Stability Community License on HF and provide `HF_TOKEN`.
- Entrypoints: `python run.py <img> --output-dir out/` (both); TripoSR selects format with
  `--model-save-format obj|glb`; SPAR3D emits GLB by default. Low VRAM: `SPAR3D_LOW_VRAM=1`.
- Gotcha: TripoSR "not compiled with CUDA" means nvcc/`CUDA_HOME` was invisible at build →
  rebuild `torchmcubes` in the `-devel` image with `CUDA_HOME` set.

### gdl-hunyuan21 — Hunyuan3D 2.1
- torch `2.5.1 torchvision==0.20.1 torchaudio==2.5.1 --index-url .../whl/cu124`, then requirements.
- Strip the Tencent/Aliyun `--extra-index-url` mirrors from requirements.txt for a reproducible build.
- Compiled: `hy3dpaint/custom_rasterizer` (CUDA, `pip install -e .`) and
  `hy3dpaint/DifferentiableRenderer` (`bash compile_mesh_painter.sh`, needs `python3-dev`+pybind11).
  Verify the real `custom_rasterizer` path on the pinned commit (README says `hy3dpaint/custom_rasterizer`; some mirrors nest it under `packages/`).
- Extra weight: RealESRGAN_x4plus.pth into `hy3dpaint/ckpt`. Heavy deps `bpy`, `open3d`, `pymeshlab`
  need `libgl1 libglib2.0-0 libegl1 libxrender1`.
- VRAM: shape 10GB / texture 21GB / full **29GB** (confirmed); `--low_vram_mode` offloads.
- **License region trap:** the Tencent Community License grants **no rights in the EU, UK, or South
  Korea** — rent the GPU in a non-excluded region and bake the LICENSE into the image.

### gdl-trellis2 — TRELLIS.2 (4B)
- **Real Dec-2025 release**, repo `github.com/microsoft/TRELLIS.2`, weights `microsoft/TRELLIS.2-4B`
  (MIT, not gated). Do **not** build against the original `microsoft/TRELLIS` — different backends.
- torch `2.6.0 torchvision==0.21.0 --index-url .../whl/cu124`; **gcc ≤ 11** for CUDA 12.4 nvcc.
- `setup.sh` flags (this release, not the original): `--basic --flash-attn --nvdiffrast --nvdiffrec
  --cumesh --o-voxel --flexgemm`. Backends: FlexGEMM (no spconv/torchsparse), flash-attn==2.7.3,
  nvdiffrast v0.4.0, nvdiffrec@renderutils, utils3d@9a4eb15…, all with `--no-build-isolation`. No
  kaolin/diffoctreerast/spconv/SPCONV_ALGO (those were the original TRELLIS).
- Runtime env: `OPENCV_IO_ENABLE_OPENEXR=1`, `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`;
  only set `ATTN_BACKEND=xformers` as a fallback on non-flash-attn cards (not needed on 48GB Ampere+).
- Entrypoint `example.py` → `sample.glb`; ship the `assets/` dir (needs an `.exr` HDRI for PBR).
- flash-attn 2.7.3 source build is RAM-heavy (≥32GB build RAM) if no prebuilt wheel resolves.

### gdl-ltx25 — LTX via ComfyUI
- **CUDA floor is 12.8, not 12.7** (q8 kernels require ≥12.8). torch `2.7.x --index-url .../whl/cu128`.
- **Version tension:** LTX-2.5 (22B) is released, but the `ComfyUI-LTXVideo` node README/workflows
  still document **LTX-2.3**. Pin **Track A = LTX-2.3** (proven with the node) as baseline; treat
  LTX-2.5-via-ComfyUI-core as an optional overlay to verify a 2.5 workflow exists before switching.
- ComfyUI: clone, install torch first (cu128), then `requirements.txt`. Node:
  `custom_nodes/ComfyUI-LTXVideo` + its requirements; pin `diffusers`/`transformers` yourself.
  Optional: `LTX-Video-Q8-Kernels` (git, `--no-build-isolation`, needs CUDA ≥12.8) for the int8 24GB
  path; SageAttention optional (needs nvcc → `-devel` base).
- Weights + Gemma text encoder (~14GB) are **gated** (HF_TOKEN). Provision **~120GB** persistent, not
  200GB. Offload the Gemma encoder before sampling. `nvfp4` is **Blackwell-only** — use bf16/int8 on A100/H100.
- Headless: `python main.py --listen 0.0.0.0 --port 8188 --disable-auto-launch`; queue API `POST /prompt`,
  `GET /history`, `GET /view`, `WS /ws`. LTX excluded from the 3D benchmark (EXP-0017); it gets its own video experiment.

## Reproducibility rules

1. Pin each source repo to a **specific commit SHA** in the Dockerfile, never `master`/`main`.
2. Record the built **image digest** in every run manifest (`container.digest`) — the import
   adapter copies it into the run's `source_record.commit`.
3. Keep model weights on the **network volume**, not baked into the image, so the image stays small
   and the expensive GPU pod can be destroyed without re-downloading.
4. Bake each model's LICENSE into its image; honor the SPAR3D ($1M), Hunyuan (100M MAU + EU/UK/KR
   region exclusion), and LTX-2 (<$10M) terms when picking a rental region and a use case.

## Open verification items

- Exact HF snapshot sizes for TRELLIS.2-4B and LTX weights (inspect the repo tree before pinning GB).
- Whether Hunyuan3D 2.1 requires an HF license click-through (provision `HF_TOKEN` defensively).
- Whether ComfyUI core ships a ready LTX-2.5 workflow today (gates Track B).
- 1536³ + 4096-texture peak VRAM for TRELLIS.2 (no published figure; profile on the card).
