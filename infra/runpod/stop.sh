#!/usr/bin/env bash
# RunPod pod teardown for the rented-GPU lane. Run before destroying the pod.
# Computes total session cost (startup + idle + generation) so it can be reconciled against
# per-run compute estimates, then reminds you to destroy the pod and keep the volume.
#
#   VOL=/vol bash infra/runpod/stop.sh
set -euo pipefail

VOL="${VOL:-/vol}"
SESSION="${VOL}/runs/.session"
[ -f "${SESSION}" ] || { echo "No ${SESSION}; run start.sh at pod start." >&2; exit 1; }

# shellcheck disable=SC1090
source "${SESSION}"

END_EPOCH="$(date -u +%s)"
END_ISO="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
ELAPSED=$(( END_EPOCH - start_epoch ))
# awk for float math (no bc dependency).
SESSION_COST="$(awk -v r="${rate_usd_hr}" -v s="${ELAPSED}" 'BEGIN{printf "%.4f", r*s/3600.0}')"

SUMMARY="${VOL}/runs/session-${start_epoch}.json"
cat > "${SUMMARY}" <<EOF
{
  "start": "${start_iso}",
  "end": "${END_ISO}",
  "elapsed_seconds": ${ELAPSED},
  "rate_usd_hr": ${rate_usd_hr},
  "session_cost_usd": ${SESSION_COST},
  "gpu": "${gpu}",
  "note": "Total wall-clock cost incl. startup + idle + generation. Reconcile against per-run compute estimates in each manifest, then set GDL_COST_AMOUNT for a final re-emit if needed."
}
EOF

echo "Session ${start_iso} -> ${END_ISO}: ${ELAPSED}s = \$${SESSION_COST} (wrote ${SUMMARY})"
echo "Manifests to import are under ${VOL}/out/*/manifest.json."
echo "Now destroy the GPU pod. Keep the network volume for the next rental."
