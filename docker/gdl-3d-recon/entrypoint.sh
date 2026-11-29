#!/usr/bin/env bash
# gdl-3d-recon entrypoint: run SPAR3D or TripoSR, then emit an importable manifest.
#
#   MODEL=spar3d  INPUT=/vol/inputs/mica.png  OUTDIR=/vol/out/spar3d  ./entrypoint.sh
#   MODEL=triposr INPUT=/vol/inputs/mica.png  OUTDIR=/vol/out/triposr FORMAT=glb ./entrypoint.sh
set -euo pipefail

MODEL="${MODEL:-spar3d}"
INPUT="${INPUT:?set INPUT to the reference image path}"
OUTDIR="${OUTDIR:-/vol/out/${MODEL}}"
FORMAT="${FORMAT:-glb}"
mkdir -p "${OUTDIR}"

STARTED="$(date -u +%Y-%m-%dT%H:%M:%SZ)"

case "${MODEL}" in
  spar3d)
    export GDL_MODEL="SPAR3D" GDL_PROVIDER="stability-ai" GDL_RUN_PURPOSE="SPAR3D reconstruction baseline"
    export GDL_MODEL_REVISION="${GDL_MODEL_REVISION:-hf:stabilityai/stable-point-aware-3d}"
    ( cd /opt/spar3d && python run.py "${INPUT}" --output-dir "${OUTDIR}" ${SPAR3D_ARGS:-} )
    ;;
  triposr)
    export GDL_MODEL="TripoSR" GDL_PROVIDER="vast-ai" GDL_RUN_PURPOSE="TripoSR legacy lightweight baseline"
    export GDL_MODEL_REVISION="${GDL_MODEL_REVISION:-hf:stabilityai/TripoSR}"
    ( cd /opt/triposr && python run.py "${INPUT}" --output-dir "${OUTDIR}" --model-save-format "${FORMAT}" ${TRIPOSR_ARGS:-} )
    ;;
  *)
    echo "Unknown MODEL=${MODEL} (expected spar3d|triposr)" >&2; exit 1 ;;
esac

ENDED="$(date -u +%Y-%m-%dT%H:%M:%SZ)"

# Collect outputs (first mesh found) and emit the manifest for lab import.
MESH="$(find "${OUTDIR}" -type f \( -name '*.glb' -o -name '*.obj' \) | head -n1)"
python /opt/emit_manifest.py \
  --input "reference-image=${INPUT}" \
  ${MESH:+--output "mesh-${FORMAT}=${MESH}"} \
  --started "${STARTED}" --ended "${ENDED}" \
  --out "${OUTDIR}/manifest.json"

echo "Done. Import with: python scripts/import_runner_manifest.py ${OUTDIR}/manifest.json"
