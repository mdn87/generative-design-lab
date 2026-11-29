# Design Brief: EXP-0017 Hosted Service Versus Rented GPU 3D Benchmark

## Decision question

When should a 3D asset come from a hosted service versus open-weight models on a rented
NVIDIA GPU? Separate model quality from infrastructure overhead so the choice is made on
evidence, not vendor marketing.

## Audience and use

- Audience: the lab operator deciding how to produce 3D assets from a single reference image.
- Context: active Phase 1 rented-GPU research; see `docs/rented-gpu-architecture.md`.
- Intended deliverable: a recorded four-way benchmark and a verdict with conditions.
- Target application or handoff: informs later CAD reconstruction, mesh cleanup, and
  fabrication experiments.

## Communication goal

The reader should be able to see, for the same input, how each path trades geometry quality,
editability, cost, and reproducibility.

## Required structure

- Primary subject or message: one fixed reference object, same for all four arms.
- Hierarchy: geometry fidelity and slicer/CAD usability rank above surface prettiness.
- Fixed placements: identical input image, scale target, and rubric across arms.
- Safe areas and exclusion zones: none; this is an infrastructure and geometry comparison.
- Required crop or camera: consistent render angles for side-by-side scoring.
- Required dimensions and duration: static 3D only; no video.

## Art direction

- Style terms: faithful reconstruction of the reference object, not stylization.
- Palette / materials / texture: record PBR channels and UV quality as evidence, not as a goal.
- Lighting: neutral studio render for comparison.
- Motion behavior: none (video is a separate experiment).
- References: the single benchmark input image; keep it fixed so it is a controlled variable.

## The four arms

1. SPAR3D (RES-0029) reconstruction baseline on a 24GB rented GPU (`gdl-3d-recon`).
2. Hosted quality run through Hi3D (RES-0028) or Meshy (RES-0015).
3. Hunyuan3D 2.1 (RES-0020) on a 48GB-class rented GPU (`gdl-hunyuan21`).
4. TRELLIS.2 (RES-0021) on the same 48GB GPU class (`gdl-trellis2`).

LTX is excluded. It gets a separate video experiment using the same lab run format.

## Non-negotiable constraints

- Rights and data boundary: record plan, retention, and license terms for the hosted arm;
  respect the SPAR3D community-license revenue threshold.
- Geometry or subject fidelity: same input, scale target, and rubric for all arms.
- Editing and file-format needs: capture GLB/OBJ/STL, manifold state, and slicer acceptance.
- Time and cost limits: record real startup, generation, and shutdown cost; no hard-coded prices.

## Conventional baseline

The inexpensive reconstruction arm (SPAR3D on 24GB) is the reference the hosted and 48GB
open-weight arms must beat on usable geometry to justify their cost.

## Success gates

See `experiment.json` success_criteria C01–C04: geometry fidelity, editability/slicer
acceptance, cost and latency, and reproducibility.

## Known risks

- Infrastructure overhead (download, startup, idle) confounding model quality if the benchmark
  input is not stable first.
- Fast reconstruction output mistaken for production-ready topology.
- Hosted credit burn and retention terms not captured before spending.
