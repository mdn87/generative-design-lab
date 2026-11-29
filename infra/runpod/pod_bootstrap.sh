#!/usr/bin/env bash
# RunPod pod bootstrap for the EXP-0017 rented arms (gdl-hunyuan21 / gdl-trellis2).
#
# On RunPod the pod IS the container (no docker-in-docker), so this script replaces the image
# entrypoint via create-pod's entrypoint/cmd override and does the whole unattended session:
#   1. pull the frozen inputs from a private Hugging Face dataset repo ("shuttle"),
#   2. run the image's own /opt/entrypoint.sh once per input (one manifest per run),
#   3. push /vol/out back to the shuttle repo, then idle so the operator can read logs/terminate.
#
# Required env (set on create-pod): HF_TOKEN, GDL_SHUTTLE_REPO (e.g. redacted-hf-user/gdl-exp0017-shuttle),
#   GDL_ARM (hunyuan|trellis2), and a job list: either GDL_INPUTS (space-separated basenames
#   without .png, e.g. "gryphon warrior ranger", one default run each) or GDL_JOBS, a
#   semicolon-separated matrix of  label:input[:VAR=val,VAR=val]  entries, e.g.
#   "gryphon:gryphon;gryphon-seed7:gryphon:SEED=7;gryphon-hq:gryphon:PAINT_RESOLUTION=768,PAINT_MAX_VIEWS=9"
#   so one paid session runs every queued variant unattended. Plus the usual GDL_* manifest
#   fields (GDL_GPU_RATE_USD_HR,
#   GDL_GPU_PROVIDER=runpod, GDL_INSTANCE_TYPE, GDL_REGION, GDL_IMAGE, GDL_IMAGE_DIGEST,
#   GDL_EXPERIMENT_ID=EXP-0017). Optional: GDL_MAX_SECONDS (default 6000) caps the job loop so a hung
#   job cannot eat the budget; RUNPOD_API_KEY + GDL_IDLE_GRACE (default 600) arm a self-stop after upload.
#
# No network volume: weights go to HF_HOME on the container disk (size it >= 80GB). The pod is
# single-use; outputs survive only through the shuttle upload, so the upload step is verified
# before the DONE marker is printed.
set -uo pipefail
export HF_HOME="${HF_HOME:-/vol/hf-cache}"
VOL=/vol
ARM="${GDL_ARM:?hunyuan|trellis2}"
SHUTTLE="${GDL_SHUTTLE_REPO:?private HF dataset repo id}"
INPUTS="${GDL_INPUTS:-gryphon}"
mkdir -p "${VOL}/inputs" "${VOL}/out/${ARM}" "${HF_HOME}"
START_EPOCH="$(date -u +%s)"
echo "=== bootstrap ${ARM} $(date -u +%FT%TZ) on: $(nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader 2>/dev/null || echo unknown)"

python - <<'PY' || { echo "INPUT DOWNLOAD FAILED"; sleep infinity; }
import os
from huggingface_hub import hf_hub_download
repo = os.environ["GDL_SHUTTLE_REPO"]
jobs = os.environ.get("GDL_JOBS", "")
names = sorted({j.split(":")[1] for j in jobs.split(";") if j.strip()}) if jobs else os.environ.get("GDL_INPUTS", "gryphon").split()
for n in names:
    p = hf_hub_download(repo_id=repo, repo_type="dataset", filename=f"inputs/{n}.png", local_dir="/vol")
    print("input:", p, os.path.getsize(p), "bytes")
PY

# Build the job list: GDL_JOBS matrix wins; otherwise one default job per GDL_INPUTS name.
if [ -n "${GDL_JOBS:-}" ]; then
  JOBLIST="${GDL_JOBS}"
else
  JOBLIST=""; for n in ${INPUTS}; do JOBLIST="${JOBLIST}${n}:${n};"; done
fi
IFS=';' read -ra JOBS <<< "${JOBLIST}"
for job in "${JOBS[@]}"; do
  [ -z "${job// /}" ] && continue
  if [ $(( $(date -u +%s) - START_EPOCH )) -ge "${GDL_MAX_SECONDS:-6000}" ]; then
    echo "=== WALL-CLOCK CAP ${GDL_MAX_SECONDS:-6000}s reached; skipping remaining jobs starting at ${job%%:*}"; break
  fi
  label="${job%%:*}"; rest="${job#*:}"; input="${rest%%:*}"; vars=""
  [ "${rest}" != "${input}" ] && vars="${rest#*:}"
  echo "=== $(date -u +%FT%TZ) RUN ${ARM} ${label} (input=${input} vars=${vars:-defaults})"
  ( set -a; IFS=',' read -ra KV <<< "${vars}"; for kv in "${KV[@]}"; do [ -n "${kv}" ] && export "${kv}"; done; set +a
    INPUT="${VOL}/inputs/${input}.png" OUTDIR="${VOL}/out/${ARM}/${label}" GDL_RUN_PURPOSE="${ARM} ${label}${vars:+ (${vars})}"       /opt/entrypoint.sh ) || echo "=== RUN ${ARM} ${label} FAILED (exit $?), continuing"
done

END_EPOCH="$(date -u +%s)"
echo "{\"arm\":\"${ARM}\",\"start_epoch\":${START_EPOCH},\"end_epoch\":${END_EPOCH},\"elapsed_seconds\":$((END_EPOCH-START_EPOCH)),\"rate_usd_hr\":\"${GDL_GPU_RATE_USD_HR:-}\"}" \
  > "${VOL}/out/${ARM}/session.json"

python - <<'PY' && touch "${VOL}/UPLOADED"
import os
from huggingface_hub import HfApi
api = HfApi()
arm = os.environ["GDL_ARM"]
api.upload_folder(folder_path=f"/vol/out/{arm}", path_in_repo=f"outputs/{arm}", repo_id=os.environ["GDL_SHUTTLE_REPO"], repo_type="dataset")
files = [s.rfilename for s in api.repo_info(os.environ["GDL_SHUTTLE_REPO"], repo_type="dataset").siblings if s.rfilename.startswith(f"outputs/{arm}/")]
print("uploaded:", len(files), "files"); [print("  ", f) for f in files]
PY

if [ -f "${VOL}/UPLOADED" ]; then echo "GDL_ALL_DONE ${ARM}"; else echo "GDL_UPLOAD_FAILED ${ARM}"; fi

# Safety net: if the operator is not watching, stop this pod ourselves after a grace period, but
# only once the outputs are safely uploaded (a failed upload keeps the pod up so logs/outputs
# survive). Needs RUNPOD_API_KEY in the pod env; RUNPOD_POD_ID is injected by the platform.
# "stop" ends GPU billing; with no volume disk a stopped pod costs ~nothing. The operator terminates.
if [ -f "${VOL}/UPLOADED" ] && [ -n "${RUNPOD_API_KEY:-}" ] && [ -n "${RUNPOD_POD_ID:-}" ]; then
  echo "self-stop armed: stopping pod ${RUNPOD_POD_ID} in ${GDL_IDLE_GRACE:-600}s unless terminated first"
  ( wget -qO /usr/local/bin/runpodctl https://github.com/runpod/runpodctl/releases/latest/download/runpodctl-linux-amd64       && chmod +x /usr/local/bin/runpodctl && sleep "${GDL_IDLE_GRACE:-600}" && runpodctl pod stop "${RUNPOD_POD_ID}" ) &
fi
# Idle so logs stay readable and the operator terminates deliberately (billing continues until then).
sleep infinity
