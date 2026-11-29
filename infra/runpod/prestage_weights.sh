#!/usr/bin/env bash
# Pre-download model weights to the network volume so a rented pod is not billed idle while it
# downloads multi-GB checkpoints at generation time. Run once against the mounted volume (from a
# cheap pod or any box with the volume attached). Gated repos need HF_TOKEN + accepted licenses.
#
#   HF_TOKEN=... VOL=/vol bash infra/runpod/prestage_weights.sh spar3d hunyuan trellis2
#   (no args = the three 3D benchmark models)
set -euo pipefail

VOL="${VOL:-/vol}"
export HF_HOME="${VOL}/hf-cache"
mkdir -p "${HF_HOME}"

command -v huggingface-cli >/dev/null 2>&1 || pip install --no-cache-dir "huggingface_hub[cli]"

# repo id per model key. SPAR3D and (likely) Hunyuan are gated: accept the license on HF first.
declare -A REPO=(
  [spar3d]="stabilityai/stable-point-aware-3d"
  [triposr]="stabilityai/TripoSR"
  [hunyuan]="tencent/Hunyuan3D-2.1"
  [trellis2]="microsoft/TRELLIS.2-4B"
)
declare -A GATED=(
  [spar3d]="yes"
  [triposr]="no"
  [hunyuan]="maybe"
  [trellis2]="no"
)

MODELS=("$@")
[ ${#MODELS[@]} -eq 0 ] && MODELS=(spar3d hunyuan trellis2)

for m in "${MODELS[@]}"; do
  repo="${REPO[$m]:-}"
  [ -n "${repo}" ] || { echo "Unknown model key: ${m}" >&2; exit 1; }
  if [ "${GATED[$m]}" != "no" ] && [ -z "${HF_TOKEN:-}" ]; then
    echo "WARN: ${m} (${repo}) may be gated but HF_TOKEN is unset; download may 401." >&2
  fi
  echo "=== pre-staging ${m} -> ${repo} into ${HF_HOME} ==="
  huggingface-cli download "${repo}" ${HF_TOKEN:+--token "${HF_TOKEN}"} --repo-type model
done

echo "Done. Weights cached under ${HF_HOME}; pods reuse it via HF_HOME."
