# Conclusion: EXP-0013 Subtle Image-to-Video Motion

Status: Ready but blocked (not concluded)

## Decision

- Human verdict: `null` (no run evidence yet)
- Confidence: n/a
- Decision owner: Matthew Newman
- Date: n/a

## What the evidence showed

No motion evidence exists yet. The experiment is fully designed and the inputs are prepared: an approved text-free designed still (gpt-image-1, medium, 1536x1024) and a deterministic 1280x720 first-frame reference. The single generation attempt returned HTTP 401 - the OpenAI key is missing the `api.videos.write` scope, so the Videos API (Sora) is not authorized. Image generation on the same key succeeds.

## Baseline comparison

Not available - the generative motion runs could not execute. The static designed still is preserved as the baseline artifact.

## Blocking failures

Not a design or generation-quality failure. This is a tooling/authorization gap (`capability_gap`): sora-2 write access is not enabled on the current credential.

## Conditions of use

n/a until motion clips are generated.

## Durable lesson

Model access is a capability, not a given: listing a model (`sora-2` appears in `/v1/models`) does not mean the key is scoped to use it. Verify write scopes before planning a run series around a model.

## Failure knowledge

Add to `knowledge/failure-modes/`: "hosted video generation blocked by missing API write scope" - the model is visible but `POST /v1/videos` returns 401 `api.videos.write`.

## Technique decision

- No technique created (no evidence).

## Capability update

None. CAP-0008 (image-to-video motion) remains `unseen`; this experiment records the prepared design and the access blocker only.

## Next experiment

Unblock video (grant `api.videos.write` or use a Writer/Owner key) and run the three planned motion scopes, or set up local generative video on the RTX 4070 and run the same clips there - which would also seed CAP-0012 (local vs hosted inference, EXP-0019).
