# GPU-runner / ComfyUI import boundary

A rented-GPU container or a ComfyUI graph **owns generation**. After a run it writes one
immutable **manifest** — the "output packet" from `docs/rented-gpu-architecture.md`. The lab
imports that manifest; it never reaches into the runtime, controls it, or edits its outputs.

```text
runner (gdl-3d-recon / gdl-hunyuan21 / gdl-trellis2 / gdl-ltx25 / ComfyUI)
      -> manifest.json  (immutable output packet)
      -> scripts/import_runner_manifest.py
      -> experiments/<EXP>/runs/<RUN>/run.json      (normalized, schema-valid)
         experiments/<EXP>/runs/<RUN>/native/manifest.json   (untouched evidence + sha256)
```

The manifest is a **native/external format**, not a lab record, so it deliberately carries no
`record_type` and is not validated against the lab schemas. The adapter maps it onto
`schemas/run.schema.json` and records the manifest's own sha256 in the run's `source_record`,
so the imported evidence is traceable back to the exact packet.

## Files

- `manifest.contract.json` — the documented manifest shape with field notes.
- `manifest.example.json` — a concrete example (a SPAR3D baseline run for `EXP-0017`).

## Import

```bash
python scripts/import_runner_manifest.py path/to/manifest.json
# optional: --experiment EXP-0017  --iteration 1
```

The experiment id comes from the manifest; `--experiment` overrides it. The run id and
iteration auto-increment within the experiment. Binaries stay out of git: imported assets are
recorded as `external` with sha256 + `external_location`, matching the repo's artifact policy.

## What the runner must fill in

Everything needed to reproduce and cost the run: model + weight revision, container image +
digest, GPU identity, parameters, seed, input/output hashes, timing, cost, and any error. The
`infra/runpod/start.sh` / `stop.sh` scripts emit a compliant manifest automatically so cost and
identity are captured without manual transcription.
