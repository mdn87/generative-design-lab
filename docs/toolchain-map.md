# Toolchain Map

The lab organizes tools by the role they play in evidence production. A product can occupy more than one role, but it does not own the entire loop.

## Visual and UI direction flow

```text
UI systems and registries
RES-0001 through RES-0010
          |
          v
Versioned style contracts
SD-0001 through SD-0006
          |
          v
Fixed-layout experiment
EXP-0001 or a future coded-UI experiment
          |
          v
Human review + advisory critique
          |
          v
Technique or documented failure
```

The implementation library is not the style decision. A style-direction pack extracts operational traits, tokens, motion rules, exclusions, and provenance while leaving the source layout fixed.

## Video flow

```text
LTX model family                 Rented compute
RES-0012                         RES-0026 / RES-0027
       \                           /
        v                         v
        Official ComfyUI integration
        RES-0011 + RES-0013
                    |
                    v
          Optional sequencing layer
                 RES-0014
                    |
                    v
       Run record, outputs, timing, cost
                    |
                    v
    Motion rubric + human production verdict
```

The workflow graph, node versions, model revision, quantization, hardware, and official-versus-community integration are controlled variables. “LTX result” is too broad to be a reproducible condition. On the rented lane LTX runs in its own `gdl-ltx25` container on an A100 80GB or H100 profile, only during video blocks, and is excluded from the 3D benchmark (`EXP-0017`); see `docs/rented-gpu-architecture.md`.

## 3D flow

```text
Hosted candidates                   Local or open-weight candidates
RES-0015, 0016, 0018, 0019, 0028   RES-0017, 0020, 0021, 0022, 0023, 0029
                 \                   /
                  v                 v
             Normalized candidate asset
                        |
          +-------------+-------------+
          |                           |
          v                           v
Blender / Geometry Nodes       FusionAI evidence path
RES-0024                       parametric or fabrication checks
          |                           |
          +-------------+-------------+
                        v
      topology, scale, closure, clearance,
        UV, editability, and export checks
                        |
                        v
          Aire process observation where useful
                        |
                        v
                 human final verdict
```

Hosted candidates (Hi3D `RES-0028`, Meshy, Tripo, Sloyd, Rodin) run through a hosted adapter. Open-weight candidates run in per-model containers on a rented NVIDIA GPU (RunPod `RES-0026`, then Vast.ai `RES-0027` as the cost experiment) rather than one monolithic install: `gdl-3d-recon` (SPAR3D `RES-0029`, TripoSR `RES-0022`), `gdl-hunyuan21` (Hunyuan3D 2.1 `RES-0020`), and `gdl-trellis2` (TRELLIS.2 `RES-0021`). Both paths return the same immutable output packet. The full runner topology, server profiles, and container plan are in `docs/rented-gpu-architecture.md`; the first recorded comparison is `EXP-0017`.

TripoSR (`RES-0022`) and Stable Fast 3D (`RES-0023`) are older lightweight reconstruction baselines, not likely quality winners; SPAR3D (`RES-0029`) is the current inexpensive baseline of choice.

Grasshopper (`RES-0025`) remains a methodology and procedural-geometry reference. It is not required infrastructure for the seed.

For fabrication-oriented work, generation and fabrication validation remain separate layers. A visually convincing mesh does not pass because it resembles the requested object. It must also satisfy the downstream geometry, editability, scale, closure, thickness, clearance, and export requirements defined by the experiment.

## Evidence ownership

| Layer | Owns |
|---|---|
| External resource catalog | Dated facts, access mode, links, license cautions, and test hypotheses |
| Style direction | Reusable visual contract and reference provenance |
| Generator or workflow runtime | Native settings, outputs, errors, and execution metadata |
| FusionAI | Its native compiler, candidate, build, replay, and viewport evidence |
| Aire | External screen-state and bounded-process observation |
| Lab experiment | Comparison design, normalized evidence links, human verdict, and promotion decision |
| Knowledge base | Durable conclusions backed by experiments |

No external product becomes the architecture. The lab can replace a model or service while preserving the question, benchmark, rubric, and evidence history.
