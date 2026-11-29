# Operating Model

## 0. Intake external candidates

When a library, model, service, workflow, or community recommendation appears relevant, create or update a `RES-####` record before treating it as knowledge. Record official links, access model, license class, verification date, candidate use, and known risks.

Community discussion belongs under `research/` with counterpoints. It can suggest a comparison but cannot determine adoption. A recurring visual language may also create an `SD-####` style-direction pack that an experiment can apply while holding layout constant.

## 1. Frame a production question

Start with a design task whose conventional solution is understood. Phrase the experiment as a decision question, not as a request to make something attractive.

Good:

> Can a reference-controlled image workflow preserve this approved composition while reducing the time needed to explore three art directions?

Weak:

> Can this model make a cool poster?

## 2. Record the baseline

For production-usefulness questions, record how the task is done without the tested generative method:

- tools and steps
- active labor time
- elapsed time
- revision burden
- quality standard
- known pain points

Unknown values remain `null` until measured. Do not invent a baseline after seeing the AI result.

## 3. Define success before running

Use criterion-level gates. Visual appeal alone is insufficient. Typical dimensions include:

- intent match
- composition or geometry fidelity
- brand consistency
- defect severity
- editability
- cleanup time
- repeatability
- cost and latency
- licensing or data-policy fit
- handoff readiness

Do not force all dimensions into one universal score. A failed gate can outweigh a high aesthetic score.

## 4. Plan controlled runs

The early default is one meaningful changed variable per iteration. Preserve constants such as source asset, target dimensions, rubric, evaluator, and budget when comparing methods.

A practical first sequence is:

1. conventional baseline
2. minimal or prompt-only method
3. controlled or reference-assisted method
4. one targeted refinement based on the prior failure

Multiple candidates from one generation call are siblings within one run unless their settings differ materially.

## 5. Capture run evidence

A run is not complete because a final image exists. Capture enough to reproduce and diagnose it:

- model and revision
- provider or local checkpoint
- workflow and version
- prompts and input assets by path and hash
- parameters and seed when exposed
- output assets, rejected alternates, and errors
- time and cost
- hardware or rental instance
- manual interventions and cleanup

## 6. Evaluate independently

Use separate records for separate evaluators. An AI evaluator may identify artifacts, compare visible structure, or draft observations. It cannot issue the final verdict.

When evaluators disagree, preserve the disagreement. Do not average it away without analysis.

## 7. Classify the failure correctly

Use the narrowest useful category:

- `intent` - The workflow misunderstood the requested design.
- `control` - It understood the goal but could not preserve required structure.
- `generation` - The generated content has visible defects or incoherence.
- `temporal` - Motion drifts, flickers, warps, or fails continuity.
- `tooling` - The pipeline failed, crashed, or lost metadata.
- `production_integration` - The artifact is hard to edit, composite, hand off, license, or reproduce.
- `capability_gap` - The method cannot represent the required feature.
- `cost_latency` - The result is technically acceptable but operationally uneconomic.
- `unknown` - Evidence is insufficient.

## 8. Make the human conclusion

The experiment owner records one of:

- `useful`
- `conditionally_useful`
- `not_useful`
- `inconclusive`

The conclusion should state what changed the decision, which constraints matter, and what should be tested next. Attractive output alone is not a sufficient conclusion.

### Non-blocking autonomous continuation

When the operator requests autonomous work or no human reviewer is available, do not turn the missing verdict into a workflow stop. Obtain at least two independent advisory evaluations, reconcile their agreement, leave the experiment in `evaluating` with `human_verdict: null`, and continue with the next safe queued experiment.

This continuation rule removes human review from the critical path without inventing human approval. An evaluating experiment may contribute observed failures and candidate evidence, but it cannot promote a technique, advance a capability, activate a benchmark, or count as concluded.

## 9. Promote durable knowledge

A successful run may create a technique candidate. It does not immediately create a production rule.

Technique progression:

```text
candidate -> provisional -> reproducible -> production_useful
                                      \
                                       -> retired
```

Keep model-specific settings under implementation variants. Put the durable idea in `model_agnostic_principle`.

## 10. Update capability and retention state

Capability progression:

```text
unseen -> learning -> practiced -> demonstrated -> retained
                                      |
                                      v
                                  regressing
```

A capability is demonstrated by evidence, not by reading documentation. A retained capability has later evidence showing it can still be performed.

## 11. Turn stable experiments into benchmarks

Promote an experiment to a benchmark when its inputs, protocol, and rubric can be rerun fairly. Rerun when:

- a major model or checkpoint changes
- a workflow gains a meaningful control mechanism
- cost changes enough to alter the decision
- a previous failure mode claims to be fixed
- the technique reaches its scheduled review date
