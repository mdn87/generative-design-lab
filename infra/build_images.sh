#!/usr/bin/env bash
# Build (and optionally push) the rented-GPU container images with pinned source refs.
# Repeatable, so deploy day is not hand-typed docker commands. Run from the repo root.
#
#   REG=ghcr.io/mdn87 ./infra/build_images.sh                 # build all, local tags
#   REG=ghcr.io/mdn87 PUSH=1 ./infra/build_images.sh gdl-3d-recon gdl-hunyuan21
#
# Pin source repos to commit SHAs via the *_REF env vars below before a production build.
set -euo pipefail

REG="${REG:-local}"
TAG="${TAG:-pinned}"
PUSH="${PUSH:-0}"
cd "$(dirname "$0")/.."

# Per-image GPU arch (compile target). Override to match the card you will rent.
declare -A ARCH=(
  [gdl-3d-recon]="8.6"
  [gdl-hunyuan21]="8.0"
  [gdl-trellis2]="8.0"
  [gdl-ltx25]="8.0;9.0"
)

# Pin these to commit SHAs for reproducibility (defaults track upstream default branch).
declare -A REFS=(
  [gdl-3d-recon]="--build-arg GDL_SPAR3D_REF=${GDL_SPAR3D_REF:-main} --build-arg GDL_TRIPOSR_REF=${GDL_TRIPOSR_REF:-main}"
  [gdl-hunyuan21]="--build-arg GDL_HUNYUAN_REF=${GDL_HUNYUAN_REF:-main}"
  [gdl-trellis2]="--build-arg GDL_TRELLIS_REF=${GDL_TRELLIS_REF:-main}"
  [gdl-ltx25]="--build-arg GDL_COMFY_REF=${GDL_COMFY_REF:-master} --build-arg GDL_LTXNODE_REF=${GDL_LTXNODE_REF:-master}"
)

IMAGES=("$@")
[ ${#IMAGES[@]} -eq 0 ] && IMAGES=(gdl-3d-recon gdl-hunyuan21 gdl-trellis2 gdl-ltx25)

for img in "${IMAGES[@]}"; do
  [ -f "docker/${img}/Dockerfile" ] || { echo "No Dockerfile for ${img}" >&2; exit 1; }
  ref="${REG}/${img}:${TAG}"
  echo "=== building ${ref} (arch ${ARCH[$img]}) ==="
  DOCKER_BUILDKIT=1 docker build -f "docker/${img}/Dockerfile" -t "${ref}" \
    --build-arg "TORCH_CUDA_ARCH_LIST=${ARCH[$img]}" ${REFS[$img]} .
  if [ "${PUSH}" = "1" ]; then
    echo "=== pushing ${ref} ==="
    docker push "${ref}"
    # Record the digest so run manifests can reference container.digest for reproducibility.
    docker inspect --format '{{index .RepoDigests 0}}' "${ref}" || true
  fi
done

echo "Done. ${#IMAGES[@]} image(s) built${PUSH:+ and pushed}."
