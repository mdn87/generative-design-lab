# A visible hosted model may not be an authorized capability

## Symptom

A model appears in the provider's model list (for example `sora-2` and `sora-2-pro` in `GET /v1/models`), so a run series is planned around it, but the first generation call fails with an authorization error rather than a content or parameter error.

## Detection

Before planning a multi-run series around a hosted model, make one minimal generation call and confirm it returns output. Read the error `type`/`code` and any `Missing scopes` list. Distinguish an authorization gap (401, missing write scope, wrong role) from a design or quality failure.

## Observed cause

`EXP-0013` prepared an approved designed still and a size-matched first-frame reference, then called `POST /v1/videos` (`sora-2`, 1280x720, 4s). The call returned:

```
401 - Missing scopes: api.videos.write. Check that you have the correct role in your
organization (Reader, Writer, Owner) and project, and if you're using a restricted API
key, that it has the necessary scopes.
```

Image generation (`POST /v1/images/generations`) on the same key succeeded, so the block was specific to the Videos write scope, not the credential as a whole.

## Recovery

Record the run as a `capability_gap`, not a generation failure, and keep the experiment `ready` with prepared inputs so it can execute unchanged once access is granted. Resolve by adding the `api.videos.write` scope (or using a Writer/Owner key), or by moving the work to a deployment path that does not need the scope (for example local generation on an owned GPU, which also seeds the hosted-versus-local infrastructure comparison).

## Evidence

- `EXP-0013`
- `RUN-0013-001`
- `experiments/EXP-0013-subtle-image-to-video-motion/runs/RUN-0013-001/run.json`
