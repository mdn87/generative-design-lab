#!/usr/bin/env bash
# gdl-trellis2 entrypoint: image -> 3D (O-Voxel PBR) -> sample.glb, then emit a manifest.
#
#   INPUT=/vol/inputs/mica.png OUTDIR=/vol/out/trellis2 ./entrypoint.sh
# TRELLIS_CMD overrides the generation command for a pinned commit's example script.
set -euo pipefail

INPUT="${INPUT:?set INPUT to the reference image path}"
OUTDIR="${OUTDIR:-/vol/out/trellis2}"
export GDL_RUN_PURPOSE="${GDL_RUN_PURPOSE:-TRELLIS.2 high-quality 3D}"
mkdir -p "${OUTDIR}"

STARTED="$(date -u +%Y-%m-%dT%H:%M:%SZ)"

# One-shot generation via /opt/run_trellis.py (same calls as upstream example.py, but it reads
# INPUT/OUTDIR/SEED instead of hardcoding assets/example_image/T.png). The previous default ran
# example.py itself, which ignores those env vars and would have reconstructed the bundled "T"
# sample (caught 2026-10-09 before the first paid run). TRELLIS_CMD still overrides.
GEN_STATUS=0
( cd /opt/trellis2 && ${TRELLIS_CMD:-python /opt/run_trellis.py} ) || GEN_STATUS=$?

ENDED="$(date -u +%Y-%m-%dT%H:%M:%SZ)"

MESH="$(find "${OUTDIR}" -maxdepth 1 -type f -name 'mesh.glb' | head -n1)"
VIDEO="$(find "${OUTDIR}" -maxdepth 1 -type f -name 'preview.mp4' | head -n1)"
python /opt/emit_manifest.py \
  --input "reference-image=${INPUT}" \
  ${MESH:+--output "mesh-glb=${MESH}"} \
  ${VIDEO:+--output "preview-video=${VIDEO}"} \
  --started "${STARTED}" --ended "${ENDED}" \
  --out "${OUTDIR}/manifest.json"

if [ "${GEN_STATUS}" -ne 0 ]; then
  echo "Generation FAILED (exit ${GEN_STATUS}); see ${OUTDIR}/error.txt. Manifest emitted as evidence." >&2
  exit "${GEN_STATUS}"
fi

echo "Done. Import with: python scripts/import_runner_manifest.py ${OUTDIR}/manifest.json"
