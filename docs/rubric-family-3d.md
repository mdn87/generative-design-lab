# 3D Rubric Family — one skeleton, style-specific meaning

Generative-3D outputs are judged against a **target style**, and "good" means different things
per style. Rather than one rubric or a dozen unrelated ones, the lab uses a **family**: every
style-scoped rubric shares the same criteria skeleton, but what each criterion *measures* and what
a good score *means* shifts with the target. `RUBRIC-3D-RECON` (reconstruction-3d-v1) is the
**faithful/photoreal** instantiation.

## The shared skeleton (criteria IDs reused across styles)

- `geometry-fidelity` — perceptual form/proportion/silhouette match (human).
- `measured-geometry-fidelity` — objective distance to a ground-truth mesh (`mesh_compare.py`).
- `unseen-side-plausibility` — inferred back/underside.
- `component-separation` — intended parts resolved.
- `surface-pbr-uv` — texture / material / UV.
- `manifold-topology` — watertight / manifold / poly budget (`mesh_qa.py`).
- `editability-fabrication` — slicer / remesh / CAD-reference readiness.

Keeping the IDs constant means results are comparable *across* styles and a subject can be run
against more than one target.

## What changes per style (the important part — it's not just thresholds)

The metric attached to a criterion, and whether it even applies, changes with the target:

| Criterion | Faithful / Photoreal | Low-poly | Cel-shade / Stylized |
|---|---|---|---|
| `measured-geometry-fidelity` | **Primary, tight** Chamfer to dense GT | **Loose / silhouette-only** — do NOT penalize intentional simplification; add a poly-budget-adherence check | **Weakest / often N/A** — geometry is deliberately abstracted |
| `geometry-fidelity` (human) | proportions + fine detail | reads correctly at target poly count | reads as the intended stylization |
| `surface-pbr-uv` | realistic PBR channels | clean flat shading, tidy UVs, no baked detail | flat color regions / ramp shading, style adherence dominates |
| `manifold-topology` | clean, printable | **intentional low face count** is the goal, not a defect | clean readable topology |
| `editability-fabrication` | print / high-detail asset | game-ready asset | look-dev asset |

The trap the family exists to avoid: **scoring a correct low-poly or stylized output against a
dense ground truth with a tight Chamfer would mark good work as bad.** Measured-geometry-fidelity
is only a faithful-target metric; for other targets the same criterion is reinterpreted (silhouette
distance, poly-budget adherence) or dropped.

## Input-quality caveat (applies to every style)

All arms in a comparison get the **same** input, so the *ranking between arms is valid regardless
of input cleanliness* — input quality shifts everyone's absolute score together. A ground-truth
mesh is the **grader, never a model input** (the model still infers the whole unseen 3D from one
2D view). A pristine render-from-STL measures the ceiling and removes input↔truth mismatch; a
realistic image tests real-world robustness but adds mismatch. Read measured error as
**relative + rough absolute**, and — if you want the input-sensitivity finding — run both a clean
and a realistic input and report the gap.

## Adding a style variant

1. Copy `reconstruction-3d-v1.json` to `<style>-3d-v1.json`; keep the criteria IDs.
2. Set a distinct `id` (`RUBRIC-3D-LOWPOLY`, `RUBRIC-3D-CEL`, …) and a `scope` value.
3. Rewrite only `score_guidance` / `evidence_guidance` per the table; flip `default_gate` where the
   style changes what's required; mark measured-geometry-fidelity N/A or reinterpret it.
4. Reference the target style on the experiment so scores are never compared across incompatible
   targets by accident.

Build these when a real experiment needs a non-faithful target — not speculatively.
