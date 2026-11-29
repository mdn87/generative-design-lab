# Design Tools Community Scan - 2026-08-22

## Useful recurring signals

- Coding-agent users repeatedly recommend giving the agent a fixed component system rather than asking it to invent a coherent UI on every pass.
- Practitioners combine implementation systems such as shadcn/ui with reference catalogs and explicit design-system extraction.
- Holding content and information architecture constant while changing only the style system is a useful comparison pattern for this lab.
- 3D generator comparisons disagree sharply. Some users prefer Tripo, others Meshy, and professional modelers often emphasize topology, UVs, editability, and cleanup over first-look quality.
- LTX reports also conflict. Workflow version and official integration appear capable of changing results enough that comparisons must pin the workflow, nodes, model revision, and quantization.

## Lab interpretation

Community reports are best used to choose variables and failure modes, not winners. The first matched-input 3D comparison should measure:

- silhouette and geometry fidelity
- topology and polycount
- UV and texture usability
- segmentation and rigging usefulness
- repair and cleanup time
- export success into the intended downstream tool
- direct cost and latency

The first LTX comparison should preserve the official workflow as one controlled condition rather than treating all ComfyUI graphs as equivalent.

## Intake outcome

The scan produced or reinforced resource records for:

- UI systems and registries: `RES-0001` through `RES-0010`
- ComfyUI and LTX: `RES-0011` through `RES-0014`
- hosted, local, and open-weight 3D generation: `RES-0015` through `RES-0023`
- procedural 3D references: `RES-0024` and `RES-0025`
- rented compute: `RES-0026` and `RES-0027`

See `threads.json` for individual URLs, claims, counterpoints, and related resource IDs.
