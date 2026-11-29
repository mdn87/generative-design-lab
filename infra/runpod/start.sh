#!/usr/bin/env bash
# RunPod pod bootstrap for the rented-GPU lane. Run once when a pod starts.
# Records session start + the hourly rate so per-run cost is captured automatically by
# docker/common/emit_manifest.py. Never hard-codes prices: pass the current rate at deploy.
#
#   GDL_GPU_RATE_USD_HR=0.79 VOL=/vol bash infra/runpod/start.sh
set -euo pipefail

VOL="${VOL:-/vol}"
RATE="${GDL_GPU_RATE_USD_HR:?set GDL_GPU_RATE_USD_HR to the current pod rate in USD per hour from the RunPod listing}"

mkdir -p "${VOL}/hf-cache" "${VOL}/inputs" "${VOL}/out" "${VOL}/runs"

START_EPOCH="$(date -u +%s)"
START_ISO="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
GPU_LINE="$(nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader 2>/dev/null | head -n1 || echo 'unknown')"

cat > "${VOL}/runs/.session" <<EOF
start_epoch=${START_EPOCH}
start_iso=${START_ISO}
rate_usd_hr=${RATE}
gpu=${GPU_LINE}
EOF

echo "Session started ${START_ISO} @ \$${RATE}/hr on: ${GPU_LINE}"
echo "Export GDL_GPU_RATE_USD_HR=${RATE} into each container so emit_manifest records compute cost."
echo "Weights + outputs persist on ${VOL}; destroy the pod when done and reattach the volume later."
