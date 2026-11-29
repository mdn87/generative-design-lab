# Deploy-Day Runbook: EXP-0017 Hosted vs Rented-GPU 3D Benchmark

The single human session that turns the rented-GPU scaffold into recorded evidence. Everything
here is prepared; this is the "run it" procedure. Read `docs/rented-gpu-architecture.md` for the
why and `docs/gpu-compat-matrix.md` for the pins.

Time budget: ~2–4 hours of attended work, most of it the four generation runs. Money boundary:
one RunPod bill (a few GPU-hours across 24GB/48GB pods) plus one hosted-service credit purchase.

## Rental-day quick-run — CURRENT STATE (Aug 2026)

Most preconditions below are already met. The actual state and exact run for the first benchmark:

**Done:** images `ghcr.io/mdn87/gdl-hunyuan21:pinned` + `gdl-trellis2:pinned` pushed **public** ·
RunPod plugin + **MCP connected** (drive provisioning via MCP tools, not the browser) ·
SPAR3D + TripoSR
**already generation-verified locally** on the 4070 (recon arm needs no pod).

**GPU:** the pushed images are **sm_80 only** → rent an **A100** (A6000/L40S would crash). Use
**A100 SXM 80GB** (~$1.39/hr community, MEDIUM stock, CUDA 12.4 — matches the cu124 images); 80GB
fits Hunyuan (29GB) + TRELLIS (24GB) back-to-back. ~1.5hr ⇒ **~$2**.

**Subject:** the Hero Forge **gryphon** — a render as the input (all arms) + `1_Unnamed.stl` as
**ground truth**, so fidelity is *measured* (`scripts/mesh_compare.py`), not just eyeballed. User
provides the render (matte, clean bg, 3/4 front, gryphon-only); freeze input + GT into
`EXP-0017`/`BM-0002` first (P0.1).

**Exact run (I drive via RunPod MCP):**
1. `create-network-volume` (~300GB) · `create-pod` on A100-SXM4-80GB, image
   `ghcr.io/mdn87/gdl-hunyuan21:pinned`, volume at `/vol`, `HF_TOKEN` env — **confirm ~$2 spend first**.
2. Pre-stage weights (`prestage_weights.sh`), run Hunyuan then TRELLIS (swap image) → each emits a manifest.
3. Hosted arm: call the **Hi3D API** with the same input, download the GLB, emit a manifest.
4. `stop-pod` / `delete-pod`, keep the volume.
5. Import all manifests (`import_runner_manifest.py`) → `mesh_qa.py` + `mesh_compare.py` vs the STL →
   score with `RUBRIC-3D-RECON` (incl. measured-geometry-fidelity) → write the `EXP-0017` verdict.

The generic phases below remain the reference; the above is the concrete first run.

## Preconditions (do these before starting the clock)

- [ ] RunPod account with billing; API key in hand (never committed).
- [ ] Hugging Face account with a read token; **licenses accepted** on the gated repos:
      `stabilityai/stable-point-aware-3d` (SPAR3D) and any gated Hunyuan/LTX weights.
- [ ] Hosted arm chosen and funded: Hi3D (`hitem3d.ai`) **or** Meshy — one account with credits.
- [ ] Benchmark input frozen: one reference image + a stated scale target + the rubric. If the
      canonical input does not exist yet, that is a **pre-deploy blocker** — see
      `docs/pre-deploy-backlog.md` (P0). Do not improvise it on deploy day.
- [ ] Container images built and pushed (Phase 1 below can be done days ahead).
- [ ] A local checkout of this repo to run the import adapter + evaluation.

## Region / license gate (check once, up front)

- **`gdl-hunyuan21`**: rent the GPU **outside the EU, UK, and South Korea** — the Tencent
  Community License grants no rights there. Pick a US/APAC-non-KR region for that pod.
- SPAR3D (<$1M rev) and LTX (<$10M rev) community-license thresholds: confirm you are under them.

## Phase 0 — Local pre-flight validation (free, no rental)

Before spending a cent, prove the whole cheap-arm pipeline on any local NVIDIA GPU with **≥12GB**.
The reconstruction models fit: **TripoSR** (~6GB, public weights, no credentials) and **SPAR3D**
(~10.5GB, or `SPAR3D_LOW_VRAM=1`; needs an HF token + accepted Stability license). Hunyuan (29GB),
TRELLIS (24GB), and LTX (24GB+) do not fit locally — those wait for the rented pod.

Verified working on an RTX 4070 (12GB): a bundled example runs end-to-end through the full
evidence chain. TripoSR needs nothing but the GPU and a weight pull:

```bash
docker build -f docker/gdl-3d-recon/Dockerfile -t gdl-3d-recon --build-arg TORCH_CUDA_ARCH_LIST=8.9 .
mkdir -p /tmp/vol/{out,hf-cache}
docker run --rm --gpus all -v /tmp/vol:/vol \
  -e GDL_EXPERIMENT_ID=EXP-0017 -e GDL_GPU_RATE_USD_HR=0 -e GDL_GPU_PROVIDER=local \
  -e MODEL=triposr -e INPUT=/opt/triposr/examples/robot.png -e OUTDIR=/vol/out/triposr -e FORMAT=glb \
  gdl-3d-recon
python scripts/mesh_qa.py /tmp/vol/out/triposr/0/mesh.glb --scale-target-mm 120
# (optional) confirm the emitted manifest imports to a schema-valid run record
```

This proves, for $0: the container runs on a real GPU (not just builds), the weights download and
HF-gating path works, `run.py` emits a mesh in the expected format, `emit_manifest.py` captures real
GPU identity + hashes, and `mesh_qa.py` reports real geometry (TripoSR's output is expectedly
non-watertight / multi-body / no-UV — consistent with its lightweight-baseline label). After this,
deploy day only pays for the arms that cannot fit locally.

## Phase 1 — Build and push images (can be done ahead of deploy day)

Pin each source repo to a commit SHA first (via the `*_REF` env vars), then use the automation:

```bash
# from repo root; builds with per-image arch + pinned refs, pushes with digests
REG=ghcr.io/mdn87 PUSH=1 GDL_SPAR3D_REF=<sha> GDL_HUNYUAN_REF=<sha> GDL_TRELLIS_REF=<sha> \
  ./infra/build_images.sh gdl-3d-recon gdl-hunyuan21 gdl-trellis2
```

`gdl-3d-recon` is already build-verified. Budget time for `gdl-hunyuan21` / `gdl-trellis2` first
builds to surface the same class of dependency fixes documented in `docker/README.md`.
`gdl-ltx25` is video-only and **not** part of this benchmark.

## Phase 2 — One-time RunPod setup

1. Create network volume `gdl-models-and-outputs` (~300GB) — see `infra/runpod/template.json`.
2. Create the templates from `template.json` (console or API). Set `HF_TOKEN` at this step.
3. Pre-stage weights onto the volume so pods do not re-download (saves idle cost):
   ```bash
   HF_TOKEN=... VOL=/vol bash infra/runpod/prestage_weights.sh spar3d hunyuan trellis2
   ```
4. Upload the frozen benchmark input to `/vol/inputs/`.

## Phase 3 — Run the four arms (the benchmark)

Same input, scale target, and rubric for all four. Record the RunPod GPU rate for each pod.

**Arm 1 — SPAR3D baseline (24GB pod):**
```bash
GDL_GPU_RATE_USD_HR=<rate> bash infra/runpod/start.sh          # inside the pod
docker run --gpus all -v /vol:/vol -e HF_TOKEN=$HF_TOKEN \
  -e GDL_EXPERIMENT_ID=EXP-0017 -e GDL_GPU_RATE_USD_HR=<rate> \
  -e MODEL=spar3d -e INPUT=/vol/inputs/<benchmark>.png -e OUTDIR=/vol/out/spar3d \
  $REG/gdl-3d-recon:pinned
bash infra/runpod/stop.sh                                      # writes session cost
```

**Arm 2 — Hosted quality (Hi3D or Meshy):** run the same input through the hosted UI/API.
Download the mesh, then hand-write a manifest from `integrations/gpu-runner/manifest.contract.json`
with `source_system: hosted_service`, the plan/credit cost, and the output hashes.

**Arm 3 — Hunyuan3D 2.1 (48GB pod, non-excluded region):**
```bash
docker run --gpus all -v /vol:/vol -e HF_TOKEN=$HF_TOKEN \
  -e GDL_EXPERIMENT_ID=EXP-0017 -e GDL_GPU_RATE_USD_HR=<rate> \
  -e INPUT=/vol/inputs/<benchmark>.png -e OUTDIR=/vol/out/hunyuan \
  $REG/gdl-hunyuan21:pinned
```

**Arm 4 — TRELLIS.2 (same 48GB pod class as Arm 3, separate container):**
```bash
docker run --gpus all -v /vol:/vol \
  -e GDL_EXPERIMENT_ID=EXP-0017 -e GDL_GPU_RATE_USD_HR=<rate> \
  -e INPUT=/vol/inputs/<benchmark>.png -e OUTDIR=/vol/out/trellis2 \
  $REG/gdl-trellis2:pinned
```

Each container writes `/vol/out/<arm>/manifest.json` with hashes, timing, and auto-estimated cost.

## Phase 4 — Import and evaluate

```bash
# one import per arm; creates experiments/EXP-0017-*/runs/RUN-0017-00N/run.json
for arm in spar3d hunyuan trellis2; do
  python scripts/import_runner_manifest.py /vol/out/$arm/manifest.json
done
python scripts/import_runner_manifest.py /vol/out/hosted/manifest.json
```

Then produce evaluation evidence against `EXP-0017` success criteria C01–C04:

- **Deterministic mesh QA** (poly count, manifold/watertight, components, bbox/scale, UV) with
  `scripts/mesh_qa.py <mesh.glb>` — feeds C01/C02. (Requires `trimesh`.)
- **Slicer acceptance** — import each mesh into a slicer; record pass/repair.
- **Human review** against the 3D rubric (`docs/pre-deploy-backlog.md` P0 if not yet authored).
- Record cost/latency per arm (C03) from the manifests + `stop.sh` session summaries.

Write the verdict into `experiments/EXP-0017-*/experiment.json` (`human_verdict`) and
`conclusion.md`. Run `python scripts/validate_repo.py`.

## Phase 5 — Teardown and cost reconciliation

1. `bash infra/runpod/stop.sh` on each pod (writes `/vol/runs/session-*.json`).
2. **Destroy the GPU pods. Keep the network volume.**
3. Reconcile per-run compute estimates with the session total:
   ```bash
   python scripts/reconcile_run_cost.py EXP-0017 --session-file /vol/runs/session-*.json --apply
   ```
   This apportions startup/idle across runs and marks `cost.estimated: false`.

## Abort / rollback

- A failed arm: keep its manifest and `run.json` with `status: failed` and the error — never
  delete failed evidence (repo rule). Re-run only the failed arm.
- Runaway cost: pods bill until destroyed. If unsure, destroy the pod; the volume + any written
  manifests persist. Nothing here is irreversible except spend already incurred.

## Cost guardrails

- Pre-stage weights so a 48GB pod is not idle during a multi-GB download.
- Run Arm 3 and Arm 4 back-to-back on the **same** 48GB pod to amortize startup.
- Record the actual GPU, region, and rate for every pod — no hard-coded prices anywhere.

## Troubleshooting

- **HF 401/403 on gated weights** (verified locally on SPAR3D): three distinct causes, check all —
  (a) the model's license gate isn't accepted for the token's account; (b) a **fine-grained** token
  lacks the "Read contents of public gated repos you can access" scope (a plain Read token has it);
  (c) `hf_hub_download` reads the token from the cache file `$HF_HOME/token`, so `HF_TOKEN` env alone
  can be ignored — run `huggingface-cli login --token …` (or write `$HF_HOME/token`) on the volume.
- **First build of Hunyuan/TRELLIS fails on a pip extension**: apply the `--no-build-isolation` +
  pre-installed-backend pattern from `docker/README.md`.
- **`custom_rasterizer` path not found (Hunyuan)**: verify the path on the pinned commit
  (`hy3dpaint/custom_rasterizer` vs nested under `packages/`).
- **Region license error mindset**: if serving Hunyuan outputs, keep the pod out of EU/UK/KR.
