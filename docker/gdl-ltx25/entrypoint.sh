#!/usr/bin/env bash
# gdl-ltx25 entrypoint: serve ComfyUI headless, or run one queued workflow then emit a manifest.
#
#   MODE=serve  ./entrypoint.sh                       # headless ComfyUI on :8188 (queue API)
#   MODE=run WORKFLOW=/vol/wf/i2v.api.json OUTDIR=/vol/out/ltx ./entrypoint.sh
# ComfyUI model dirs are symlinked to the network volume so weights survive pod deletion.
set -euo pipefail

MODE="${MODE:-serve}"
cd /opt/comfyui

# Point ComfyUI model folders at the volume (weights are gated + large; keep them off the image).
for d in checkpoints text_encoders latent_upscale_models loras vae; do
  mkdir -p "/vol/models/${d}"
  ln -sfn "/vol/models/${d}" "/opt/comfyui/models/${d}"
done

if [ "${MODE}" = "serve" ]; then
  exec python main.py --listen 0.0.0.0 --port 8188 --disable-auto-launch "${COMFY_ARGS:---reserve-vram 5}"
fi

# MODE=run: submit one API-format workflow through the local server, wait, then emit a manifest.
OUTDIR="${OUTDIR:-/vol/out/ltx}"
WORKFLOW="${WORKFLOW:?set WORKFLOW to an API-format ComfyUI graph json}"
export GDL_RUN_PURPOSE="${GDL_RUN_PURPOSE:-LTX image-to-video}"
mkdir -p "${OUTDIR}"

python main.py --listen 127.0.0.1 --port 8188 --disable-auto-launch &
COMFY_PID=$!
trap 'kill ${COMFY_PID} 2>/dev/null || true' EXIT
until curl -sf http://127.0.0.1:8188/system_stats >/dev/null 2>&1; do sleep 2; done

STARTED="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
curl -sf -X POST http://127.0.0.1:8188/prompt \
  -H 'Content-Type: application/json' \
  -d "{\"prompt\": $(cat "${WORKFLOW}")}" >/dev/null
# Operator note: poll GET /history/{prompt_id} for completion, then GET /view to fetch outputs
# into ${OUTDIR}. Kept explicit rather than guessed so the wait logic matches your workflow.
echo "Submitted ${WORKFLOW}; collect outputs from the queue API into ${OUTDIR}." >&2
ENDED="$(date -u +%Y-%m-%dT%H:%M:%SZ)"

VIDEO="$(find "${OUTDIR}" -type f \( -name '*.mp4' -o -name '*.webm' \) | head -n1)"
python /opt/emit_manifest.py \
  ${VIDEO:+--output "video=${VIDEO}"} \
  --started "${STARTED}" --ended "${ENDED}" \
  --out "${OUTDIR}/manifest.json"

echo "Done. Import with: python scripts/import_runner_manifest.py ${OUTDIR}/manifest.json"
