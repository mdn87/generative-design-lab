#!/usr/bin/env python3
"""Assemble the create-pod entrypoint/cmd override for one EXP-0017 rented arm.

Why this exists: the pushed images (ghcr.io/mdn87/gdl-*:pinned) carry the broken first-draft
entrypoints (gradio server / hardcoded example input). Pushing fixed images needs a registry
write the operator must do by hand, so until that happens the pod runs the pinned image with
its entrypoint overridden by a bash script that first writes the fixed runner + entrypoint +
bootstrap from this repo into /opt, then runs the bootstrap. This is a hack with a paper trail:
the manifest records the pinned image digest, and this tool prints the sha256 of every file it
injects so the run record can cite them.

    python infra/runpod/make_pod_cmd.py hunyuan  > .vol/pod-cmd-hunyuan.json
    python infra/runpod/make_pod_cmd.py trellis2 > .vol/pod-cmd-trellis2.json

Output JSON: {"entrypoint": ["/bin/bash","-c"], "cmd": ["<script>"], "injected": {path: sha256}}
Set GDL_BOOTSTRAP_DRY=1 on the pod (or locally) to stop after writing + syntax-checking files.
Source files are normalized to LF on read so a CRLF checkout cannot leak into the pod script.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ARMS = {
    "hunyuan": {
        "runner": ("docker/gdl-hunyuan21/run_hunyuan.py", "/opt/run_hunyuan.py"),
        "entrypoint": ("docker/gdl-hunyuan21/entrypoint.sh", "/opt/entrypoint.sh"),
    },
    "trellis2": {
        "runner": ("docker/gdl-trellis2/run_trellis.py", "/opt/run_trellis.py"),
        "entrypoint": ("docker/gdl-trellis2/entrypoint.sh", "/opt/entrypoint.sh"),
    },
}


def read_lf(path: Path) -> str:
    return path.read_bytes().decode("utf-8").replace("\r\n", "\n").replace("\r", "\n").rstrip("\n")


def heredoc(dest: str, body: str, tag: str) -> str:
    if tag in body:
        raise SystemExit(f"heredoc tag {tag} collides with file content for {dest}")
    return f"cat > {dest} <<'{tag}'\n{body}\n{tag}\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("arm", choices=sorted(ARMS))
    args = ap.parse_args()
    files = dict(ARMS[args.arm])
    files["bootstrap"] = ("infra/runpod/pod_bootstrap.sh", "/opt/pod_bootstrap.sh")
    files["emit"] = ("docker/common/emit_manifest.py", "/opt/emit_manifest.py")

    parts = ["set -u", "echo '=== injecting fixed runner files (make_pod_cmd.py) ==='"]
    injected: dict[str, str] = {}
    for key, (src, dest) in files.items():
        body = read_lf(ROOT / src)
        injected[dest] = hashlib.sha256(body.encode("utf-8") + b"\n").hexdigest()
        parts.append(heredoc(dest, body, f"__GDL_{key.upper()}_EOF__"))
    parts.append("chmod +x /opt/entrypoint.sh /opt/pod_bootstrap.sh")
    parts.append("sha256sum " + " ".join(dest for _, dest in files.values()))
    runner = files["runner"][1]
    parts.append(
        "bash -n /opt/entrypoint.sh && bash -n /opt/pod_bootstrap.sh && python -c \"import ast; [ast.parse(open(p).read()) for p in ['"
        + runner + "','/opt/emit_manifest.py']]; print('injected files parse OK')\" || { echo INJECT_FAILED; sleep infinity; }"
    )
    parts.append('if [ "${GDL_BOOTSTRAP_DRY:-0}" = 1 ]; then echo DRY_RUN_OK; exit 0; fi')
    parts.append(f"export GDL_ARM={args.arm}")
    parts.append("exec /opt/pod_bootstrap.sh")
    script = "\n".join(parts) + "\n"
    out = {"entrypoint": ["/bin/bash", "-c"], "cmd": [script], "injected": injected, "script_bytes": len(script.encode())}
    json.dump(out, sys.stdout, indent=1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
