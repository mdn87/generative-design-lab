# RunPod deployment (the human step)

Everything else in this scaffold is deploy-ready. This is the one place a human with a RunPod
account and money is required. The design keeps that involvement to a single session: paste a key,
create a volume + templates once, run, import. See `docs/rented-gpu-architecture.md`.

## What is pinned here vs. what you do at deploy

- `template.json` — template-as-code: the four images, the shared network volume, mount path,
  ports, env, and recommended GPU types per server profile. **Pinned intent, not yet applied.**
- `start.sh` / `stop.sh` — pod lifecycle. `start.sh` records the session start and the current
  `$/hr` so `emit_manifest.py` auto-computes per-run compute cost; `stop.sh` computes the full
  wall-clock session cost for reconciliation. **No prices are hard-coded** — pass the live rate.

## One-time deploy sequence

1. Create the network volume `gdl-models-and-outputs` (~300GB) in the RunPod console.
2. Create the four templates from `template.json` (console or RunPod API). Set `HF_TOKEN` and any
   secrets **at deploy** — never commit them.
3. Build + push the images (`docker/README.md`), pinning each `*_REF` to a commit SHA.
4. Start a pod for a profile, then inside it:
   ```bash
   GDL_GPU_RATE_USD_HR=<listing rate> bash infra/runpod/start.sh
   # run a container entrypoint (e.g. MODEL=spar3d INPUT=/vol/inputs/mica.png ...)
   bash infra/runpod/stop.sh
   ```
5. Destroy the GPU pod; keep the volume. Import the evidence:
   ```bash
   python scripts/import_runner_manifest.py /vol/out/spar3d/manifest.json
   ```

## Region reminder

For `gdl-hunyuan21`, rent **outside the EU / UK / South Korea** — the Tencent Community License
grants no rights there. `template.json` carries the constraint on that template.

## Security

Keys and tokens are set at deploy time in the RunPod environment, never committed here. `HF_TOKEN`
placeholders in `template.json` are literal `<secret: ...>` markers, not values.
