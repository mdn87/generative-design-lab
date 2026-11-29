#!/usr/bin/env bash
# gdl-hunyuan21 entrypoint: shape -> texture/PBR -> textured GLB, then emit a manifest.
#
#   INPUT=/vol/inputs/mica.png OUTDIR=/vol/out/hunyuan ./entrypoint.sh
# Set LOW_VRAM=1 to add --low_vram_mode (sequential offload; needed under ~24GB).
set -euo pipefail

INPUT="${INPUT:?set INPUT to the reference image path}"
OUTDIR="${OUTDIR:-/vol/out/hunyuan}"
export GDL_RUN_PURPOSE="${GDL_RUN_PURPOSE:-Hunyuan3D 2.1 high-quality 3D}"
mkdir -p "${OUTDIR}"

LOW_VRAM_FLAG=""
[ "${LOW_VRAM:-0}" = "1" ] && LOW_VRAM_FLAG="--low_vram_mode"

STARTED="$(date -u +%Y-%m-%dT%H:%M:%SZ)"

# One-shot generation (shape -> PBR paint) via /opt/run_hunyuan.py, which mirrors upstream demo.py.
# The previous default drove gradio_app.py, which only starts a web server and never writes a
# mesh on its own (caught 2026-10-09 before the first paid run). HUNYUAN_CMD still overrides.
# LOW_VRAM=1 is accepted for compatibility but run_hunyuan.py does not need it on an 80GB card.
[ -n "${LOW_VRAM_FLAG}" ] && echo "note: LOW_VRAM requested; run_hunyuan.py runs full precision on 48GB+ cards"
GEN_STATUS=0
( cd /opt/hunyuan3d && ${HUNYUAN_CMD:-python /opt/run_hunyuan.py} ) || GEN_STATUS=$?

ENDED="$(date -u +%Y-%m-%dT%H:%M:%SZ)"

# Prefer the textured mesh; fall back to the shape-only mesh; emit both when present.
TEXTURED="$(find "${OUTDIR}" -maxdepth 1 -type f -name 'textured.glb' | head -n1)"
SHAPE="$(find "${OUTDIR}" -maxdepth 1 -type f -name 'shape.glb' | head -n1)"
python /opt/emit_manifest.py \
  --input "reference-image=${INPUT}" \
  ${TEXTURED:+--output "mesh-glb=${TEXTURED}"} \
  ${SHAPE:+--output "mesh-shape-glb=${SHAPE}"} \
  --started "${STARTED}" --ended "${ENDED}" \
  --out "${OUTDIR}/manifest.json"

if [ "${GEN_STATUS}" -ne 0 ]; then
  echo "Generation FAILED (exit ${GEN_STATUS}); see ${OUTDIR}/error.txt. Manifest emitted as evidence." >&2
  exit "${GEN_STATUS}"
fi

echo "Done. Import with: python scripts/import_runner_manifest.py ${OUTDIR}/manifest.json"
