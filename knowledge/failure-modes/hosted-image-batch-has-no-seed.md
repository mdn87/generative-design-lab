# Hosted image batches are not reproducible without a seed

## Symptom

A batch of candidates is generated from one prompt to pick the best. A chosen candidate later needs to be regenerated (for a variant, a larger size, or an audit), but re-running the identical prompt produces entirely different images. The specific winning result cannot be recovered from the prompt alone.

## Detection

Check whether the generation API exposes and honors a seed parameter. For `gpt-image-1` via `POST /v1/images/generations` there is no seed input, so every call is independently random. Confirm by generating twice with the same prompt and comparing hashes - they will differ.

## Observed cause

`EXP-0015` generated two fixed-budget batches (12 low, 3 medium) from one badge brief. `gpt-image-1` exposes no seed, so both batches are non-deterministic. Three independent advisory reviewers per arm scored the repeatability gate 1/4 for both arms; deterministic consensus confirmed repeatability failure while cleanup, cost, handoff, and policy passed.

## Recovery

Treat the selected file - not the prompt - as the durable artifact: save it, hash it, and record its provenance immediately, because it cannot be regenerated. If exact-pixel reproducibility is a hard requirement (variants, audits, retention benchmarks), use a generation path that exposes a seed - typically a local model (for example Stable Diffusion / SDXL on an owned GPU with a fixed seed and sampler), which is one motivation for the hosted-versus-local comparison in CAP-0012.

## Evidence

- `EXP-0015`
- `RUN-0015-001`, `RUN-0015-002`
- `experiments/EXP-0015-fixed-budget-batch-generation-and-selection/evaluations/EVAL-0015-007.json`
- `experiments/EXP-0015-fixed-budget-batch-generation-and-selection/evaluations/EVAL-0015-008.json`
