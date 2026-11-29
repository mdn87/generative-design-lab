# Conflicting source controls make fidelity untestable

## Symptom

An experiment supplies multiple authoritative-looking control records that disagree about a required feature. A generated result may appear successful, but no outcome can satisfy both instructions and later review cannot determine which contract owned the decision.

## Detection

Before execution, extract required and forbidden features from the structured specification, design brief, prompt, reference image, and success gates. Compare them as a control matrix. Flag any feature that is required in one source and prohibited, omitted, or assigned differently in another.

## Observed cause

In `EXP-0009`, `product-spec.json` requires one horizontal parting line around the enclosure's lower third, while both locked image-generation prompts prohibit additional seams. The success criteria do not score the parting line, so the core geometry comparison remains useful, but parting-line fidelity is untestable and neither visible outcome can establish compliance with the full source contract.

## Recovery

Do not revise completed run evidence. Record the conflict as a limitation, exclude the disputed feature from any pass claim, and resolve ownership before the next run. Prefer one structured source contract that generates or validates downstream prompt constraints so required and forbidden inventories cannot silently diverge.

## Evidence

- `EXP-0009`
- `experiments/EXP-0009-rough-cad-product-visualization-fidelity/assets/reference/product-spec.json`
- `experiments/EXP-0009-rough-cad-product-visualization-fidelity/runs/RUN-0009-001/prompt.txt`
- `experiments/EXP-0009-rough-cad-product-visualization-fidelity/runs/RUN-0009-002/prompt.txt`
- `EVAL-0009-001`
