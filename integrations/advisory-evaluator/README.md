# Advisory Evaluator

This contract is deliberately provider-neutral. A future implementation can use a multimodal model, local vision model, deterministic checker, or hybrid system.

Inputs should be criterion-scoped. Outputs must include observations, evidence references, confidence, and limitations. Every response is advisory and must be normalized into an `evaluation` record before it affects the lab.

The evaluator may not set `human_verdict`, advance capability status, or promote a technique.

## Independent cross-review

Use separate evaluation records for independent reviewers. After at least two advisory reviews exist for the same run and rubric, reconcile them with:

```bash
python scripts/reconcile_advisory_reviews.py RUN-0003-001
```

The reconciler writes another advisory evaluation, uses majority agreement, and records ties as `inconclusive`. It does not modify experiment, technique, benchmark, or capability authority fields.
