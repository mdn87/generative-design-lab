# First 20 Practical Experiments

The initial sequence tests useful production capabilities rather than teaching tools in isolation. Each item should use a task whose conventional solution is understood and measurable.

## 1. Layout-preserving restyle

Compare a conventional restyle, prompt-only transformation, reference-controlled transformation, and one targeted refinement. Measure composition fidelity, cleanup, exploration value, and handoff.

Primary capabilities: `CAP-0002`, `CAP-0003`

Seed record: `EXP-0001`

## 2. Object removal and reconstruction

Remove one structurally difficult object. Compare generative fill with conventional retouching. Include repeated patterns, shadows, reflections, or occluded edges so the test exposes real reconstruction limits.

Primary capability: `CAP-0006`

## 3. Canvas extension and reframing

Extend a known design to a different aspect ratio without moving the focal structure or violating type zones. Record where generated continuation reduces or increases compositing work.

Primary capabilities: `CAP-0002`, `CAP-0006`

## 4. Controlled product background replacement

Replace a product background while preserving geometry, edges, reflections, and brand cues. Separate background quality from product fidelity.

Primary capabilities: `CAP-0005`, `CAP-0006`

## 5. Brief-to-supporting brand imagery

Use a synthetic brand brief to generate a small set of supporting images. Test palette, form language, hierarchy, subject selection, and variation across the set.

Primary capabilities: `CAP-0003`, `CAP-0004`

## 6. Consistent icon or spot-illustration set

Generate several related assets with fixed visual rules. Measure line weight, perspective, complexity, negative space, and editability rather than judging one favored icon.

Primary capability: `CAP-0004`

## 7. Seamless pattern and texture generation

Create a repeating pattern or material texture. Test visible seams, scale changes, color control, tiling, and whether generated detail survives production resolution.

Primary capabilities: `CAP-0003`, `CAP-0006`

## 8. Typography-safe poster workflow

Plan the type and hierarchy first, generate only the imagery and atmosphere, then finish typography conventionally. Compare this with any workflow that asks the model to generate the whole poster.

Primary capabilities: `CAP-0002`, `CAP-0007`

## 9. Product visualization from reference or rough CAD

Generate a product view from controlled references or rough geometry. Evaluate silhouette, proportions, camera, materials, lighting, and whether the image can support a real review decision.

Primary capability: `CAP-0005`

## 10. Lighting and material variants with fixed geometry

Hold product form and camera constant while exploring lighting and materials. Test whether the workflow changes the intended variable without redesigning the object.

Primary capability: `CAP-0005`

## 11. Storyboard frame consistency

Create a short sequence of designed stills. Track subject identity, wardrobe or object details, environment, camera logic, color, and narrative continuity.

Primary capabilities: `CAP-0003`, `CAP-0009`

## 12. Subject consistency across four stills

Use one subject or object across changes in pose, crop, or scene. Test whether explicit reference strategies outperform repeated prompt descriptions.

Primary capabilities: `CAP-0003`, `CAP-0009`

## 13. Subtle image-to-video motion

Animate a designed still with restrained motion. Judge whether the method adds useful life without introducing texture drift, geometry changes, or unnecessary camera motion.

Primary capability: `CAP-0008`

## 14. Controlled camera move

Specify one camera path such as a push, orbit, or pan. Freeze start and end compositions and compare trajectory, speed, framing, and subject stability.

Primary capabilities: `CAP-0008`, `CAP-0009`

## 15. Seamless motion loop

Create a short loop from a controlled visual. Measure endpoint mismatch, temporal artifacts, and how much editing is needed to hide the seam.

Primary capabilities: `CAP-0008`, `CAP-0009`

## 16. Controlled transition between designed endpoints

Supply approved start and end frames. Test whether the method preserves both endpoints and produces a meaningful transition rather than an uncontrolled morph.

Primary capabilities: `CAP-0008`, `CAP-0009`

## 17. Cleanup, upscale, and composite pipeline

Take one generated artifact through the actual finishing workflow. Measure masks, edges, upscaling, color, grain, layer reconstruction, retouching, and final integration.

Primary capabilities: `CAP-0006`, `CAP-0010`

## 18. Fixed-budget batch generation and selection

Hold time or spend constant. Compare candidate fan-out, useful-result rate, review burden, and whether more candidates improve decisions or merely move labor into selection.

Primary capability: `CAP-0011`

## 19. Hosted service versus rented GPU

Run the same stable benchmark through a hosted service and a rented NVIDIA GPU workflow. Record setup time, model download or storage burden, generation speed, direct cost, reproducibility, workflow control, and shutdown discipline.

Materialized as `EXP-0017` (the EXP number lags the curriculum number because video items 14–16 were skipped as video-blocked). The first concrete comparison is a four-way 3D benchmark on one input image, object, scale target, and rubric: a hosted quality run (Hi3D `RES-0028` or Meshy `RES-0015`), Hunyuan3D 2.1 (`RES-0020`) on a 48GB GPU, TRELLIS.2 (`RES-0021`) on the same GPU class in a separate container, and SPAR3D (`RES-0029`) as the inexpensive reconstruction baseline. Measure geometry fidelity, unseen-side plausibility, component separation, PBR channels, UV quality, polygon count, manifold state, slicer acceptance, cleanup time, generation time, startup overhead, total rental cost, and reproducibility. LTX is excluded and gets its own video experiment. See `docs/rented-gpu-architecture.md`.

Primary capability: `CAP-0012`

Do this only after a useful benchmark exists. Otherwise infrastructure differences will be confused with design-method differences.

## 20. End-to-end AI-assisted deliverable

Produce one complete representative deliverable. Record every AI contribution, manual intervention, rejected path, rights decision, finishing step, and handoff artifact. Compare the complete workflow to the conventional baseline.

Primary capabilities: `CAP-0001`, `CAP-0006`, `CAP-0010`, `CAP-0011`

## After the first 20

Do not automatically build a larger platform. Review the evidence first:

- Which fields were consistently useful?
- Which data was expensive to capture and never affected a decision?
- Which failures repeated across models?
- Which workflows deserve import adapters?
- Which evaluations can be automated safely?
- Which capabilities are worth retaining through scheduled benchmark reruns?
