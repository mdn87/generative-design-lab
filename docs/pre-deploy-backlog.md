# Pre-Deploy Backlog: functionality worth building before renting a GPU

Everything here is buildable without a GPU or money, and each item removes friction or a blocker
from the deploy-day session (`docs/deploy-runbook.md`). The organizing principle is the lab's own
evidence model: a benchmark is only useful if it produces a **scorable, reproducible verdict** —
so the gaps that matter most are the ones between "we have four meshes" and "we have a defensible
comparison." Priorities: **P0** gates a valid verdict, **P1** protects reproducibility and cost
fidelity, **P2** is evaluation ergonomics, **P3** is deferred/video.

Legend: 🟢 build now (no GPU/money) · 🟡 needs a tool install (Blender/slicer) · 🔴 needs the GPU.

## P0 — gates a valid EXP-0017 verdict

| # | Item | Why it gates the verdict | State |
|---|---|---|---|
| P0.1 | **Canonical benchmark input** — one frozen reference image + stated scale target + object | Without a fixed input the four arms are not comparable; improvising it on deploy day confounds model quality with input choice (the exact failure `first-20-experiments.md` #19 warns about) | 🟢 **frozen** (`BM-0002` v0.2.0, 2026-10-09: gryphon cutout + 55.3 mm scale target; used by all 23 benchmark runs on 2026-10-10; human scoring still pending) |
| P0.2 | **3D/mesh rubric** (`rubrics/reconstruction-3d-v1.json`) | The lab had still-image/motion/production/process rubrics but **none for 3D geometry**; C01/C04 human scoring had no rubric to bind to | 🟢 **built** (`RUBRIC-3D-RECON`; added `reconstruction_3d` scope) |
| P0.3 | **Deterministic mesh QA** (`scripts/mesh_qa.py`) | Turns a mesh into the objective half of C01/C02 — poly count, manifold/watertight, component count, bbox vs scale target, UV presence — so scoring is not pure eyeballing | 🟢 **built** (see below) |
| P0.4 | **Benchmark record** (`BM-0002`) for the 3D benchmark | `EXP-0017.benchmark_id` was null; a BM record fixes input + rubric + measured dimensions so a rerun is apples-to-apples (Phase 4 retention loop depends on it) | 🟢 **built** (`BM-0002`, wired to EXP-0017) |

## P1 — reproducibility and cost fidelity

| # | Item | Why | State |
|---|---|---|---|
| P1.1 | **Weight pre-stage helper** (`infra/runpod/prestage_weights.sh`) | `huggingface-cli download` each model to `/vol/hf-cache` before generation so a 48GB pod is not billed idle during a multi-GB download — the single biggest avoidable cost | 🟢 **built** |
| P1.2 | **Image build/push automation** (`infra/build_images.sh`) | Repeatable build of all images with `*_REF` pinned to SHAs and per-image arch; removes hand-typed docker commands and drift on deploy day | 🟢 **built** |
| P1.3 | **Cost reconciliation helper** (`scripts/reconcile_run_cost.py`) | Apportions `stop.sh` session startup/idle across per-run compute estimates into a final `cost.amount`, flips `estimated:false` — closes C03 honestly | 🟢 **built** (tested) |
| P1.4 | **Slicer acceptance check** | Automates C02's slicer gate (import each mesh into PrusaSlicer CLI, record accept/repair) instead of a manual click | 🟡 needs a slicer |

## P2 — evaluation ergonomics

| # | Item | Why | State |
|---|---|---|---|
| P2.1 | **Headless render helper** (Blender/`bpy`) | Produces the "rendered comparison views" the rubric asks for, at fixed camera/lighting, so human scoring is fair across arms | 🟡 needs Blender |
| P2.2 | **Comparison contact-sheet assembler** | Tiles the four arms' renders + their mesh-QA numbers into one review sheet (a Phase-2 roadmap "contact-sheet helper") | 🟢 (from renders) |
| P2.3 | **3D advisory-evaluator request/response** | Extends the existing `integrations/advisory-evaluator/` contract to mesh evidence so a model/rule check can pre-screen before human review (Phase 3) | 🟢 contract only |

## P3 — deferred / video / breadth

| # | Item | Why deferred | State |
|---|---|---|---|
| P3.1 | **Build `gdl-ltx25` + a pinned ComfyUI LTX API workflow** | Video is a separate experiment, not EXP-0017 | 🔴/🟢 mixed |
| P3.2 | **ComfyUI manifest-emitter node** | So ComfyUI runs emit the same manifest natively (today the LTX entrypoint wraps it) | 🟢 |
| P3.3 | **Vast.ai cost-comparison experiment** (RES-0027) | Runs after a clean RunPod baseline exists, per the architecture | 🔴 later |
| P3.4 | **FusionAI parametric-reconstruction handoff** | mesh → Blender/slicer → FusionAI reference is a distinct deliverable from the benchmark | 🟢 design |

## Cross-cutting: finish the images

`gdl-3d-recon` is build-verified. `gdl-hunyuan21` and `gdl-trellis2` still need first builds (expect
the `--no-build-isolation` + pre-installed-backend + transitive-pin class of fixes from
`docker/README.md`). `gdl-ltx25` is P3 (video). These are 🔴-adjacent only in that a *generation*
run needs the GPU; the builds themselves are 🟢.

## Recommended build order (all 🟢, before spending a dollar)

1. **P0.1 benchmark input** — nothing else is meaningful without it.
2. **P0.3 mesh QA** (done) + **P0.2 rubric** — the scoring spine.
3. **P0.4 benchmark record** — wires input + rubric + dimensions to `EXP-0017`.
4. **P1.2 build/push automation** + finish the two 3D images.
5. **P1.1 weight pre-stage** + **P1.3 cost reconciliation** — cost fidelity.
6. Then P2 ergonomics as appetite allows; P3 after the first recorded benchmark.

Doing 1–5 means deploy day is: rent → run four arms → import → score → verdict, with no
tool-building in the middle.
