#!/usr/bin/env python3
"""Run the hosted Hi3D (Hitem3D) image-to-3D arm through its API and emit a lab manifest.

Flow (docs.hi3d.ai, read 2026-10-10): POST /open-api/v1/auth/token with HTTP Basic
(access key : secret key) -> data.accessToken; POST /open-api/v1/submit-task (multipart) ->
data.task_id; GET /open-api/v1/query-task?task_id=... until data.state in {success, failed};
download data.url (valid one hour) to <outdir>/mesh.glb; then docker/common/emit_manifest.py
writes manifest.json with source_system=hosted_service so import_runner_manifest.py can
ingest it like the GPU arms. Credits are consumed per task by Hi3D; the UI showed 65 per
v3.0 Quality generation and the API docs do not list a price, so record the balance before
and after if you need the exact cost.

    python scripts/hi3d_generate.py <input.png> <outdir> [--model hi3dv3.0] [--resolution 2048quality]
        [--face 2000000] [--pbr 1] [--rmbg 1] [--shading 0.5] [--poll 15] [--timeout 3600] [--auth-only]

Keys come from HI3D_ACCESS_KEY / HI3D_SECRET_KEY (env or .env in the repo root).
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
HOST = "https://api.hitem3d.ai"


def _keys() -> tuple[str, str]:
    env = dict(os.environ)
    envf = ROOT / ".env"
    if envf.exists():
        for line in envf.read_text().splitlines():
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                env.setdefault(k.strip(), v.strip())
    try:
        return env["HI3D_ACCESS_KEY"], env["HI3D_SECRET_KEY"]
    except KeyError as exc:
        raise SystemExit(f"missing {exc} (env or .env)") from None


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def get_token(ak: str, sk: str) -> str:
    basic = base64.b64encode(f"{ak}:{sk}".encode()).decode()
    r = requests.post(f"{HOST}/open-api/v1/auth/token", headers={"Authorization": f"Basic {basic}", "Content-Type": "application/json"}, json={}, timeout=60)
    body = r.json()
    if r.status_code != 200 or str(body.get("code")) != "200":
        raise SystemExit(f"auth failed: HTTP {r.status_code} {json.dumps(body)[:300]}")
    return body["data"]["accessToken"]


def submit(token: str, image: Path, args) -> str:
    data = {
        "request_type": "3", "model": args.model, "resolution": args.resolution, "format": "2",
        "pbr": str(args.pbr), "rmbg": str(args.rmbg), "shading": str(args.shading), "face": str(args.face),
    }
    with image.open("rb") as fh:
        r = requests.post(f"{HOST}/open-api/v1/submit-task", headers={"Authorization": f"Bearer {token}"},
                          files={"images": (image.name, fh, "image/png")}, data=data, timeout=120)
    body = r.json()
    if r.status_code != 200 or str(body.get("code")) != "200":
        raise SystemExit(f"submit failed: HTTP {r.status_code} {json.dumps(body)[:400]}")
    return body["data"]["task_id"]


def poll(token: str, task_id: str, every: int, timeout: int) -> dict:
    t0 = time.time()
    last = None
    while time.time() - t0 < timeout:
        r = requests.get(f"{HOST}/open-api/v1/query-task", params={"task_id": task_id}, headers={"Authorization": f"Bearer {token}"}, timeout=60)
        body = r.json()
        data = body.get("data") or {}
        state = data.get("state")
        if state != last:
            print(f"[{_now()}] task {task_id} state={state} code={body.get('code')} msg={body.get('msg')}", flush=True)
            last = state
        if state == "success":
            return data
        if state == "failed":
            raise SystemExit(f"task failed: {json.dumps(body)[:400]}")
        time.sleep(every)
    raise SystemExit(f"timed out after {timeout}s in state {last}")


def download(url: str, dest: Path) -> None:
    with requests.get(url, stream=True, timeout=600) as r:
        r.raise_for_status()
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("wb") as fh:
            for chunk in r.iter_content(1 << 20):
                fh.write(chunk)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("image"); ap.add_argument("outdir")
    ap.add_argument("--model", default="hi3dv3.0"); ap.add_argument("--resolution", default="2048quality")
    ap.add_argument("--face", type=int, default=2000000); ap.add_argument("--pbr", type=int, default=1)
    ap.add_argument("--rmbg", type=int, default=1); ap.add_argument("--shading", default="0.5")
    ap.add_argument("--poll", type=int, default=15); ap.add_argument("--timeout", type=int, default=3600)
    ap.add_argument("--auth-only", action="store_true", help="only exchange the token and exit (no credits)")
    ap.add_argument("--purpose", default="Hi3D hosted quality arm")
    args = ap.parse_args()

    ak, sk = _keys()
    token = get_token(ak, sk)
    print("auth OK (token obtained)", flush=True)
    if args.auth_only:
        return 0

    image = Path(args.image); outdir = Path(args.outdir); outdir.mkdir(parents=True, exist_ok=True)
    started = _now()
    task_id = submit(token, image, args)
    print(f"[{started}] submitted task {task_id}", flush=True)
    data = poll(token, task_id, args.poll, args.timeout)
    mesh = outdir / "mesh.glb"
    download(data["url"], mesh)
    cover = outdir / "cover.webp"
    if data.get("cover_url"):
        try:
            download(data["cover_url"], cover)
        except Exception as exc:  # noqa: BLE001
            print(f"cover download failed: {exc}")
    ended = _now()
    params = {"task_id": task_id, "content_id": data.get("id"), "model": args.model, "resolution": args.resolution,
              "face": args.face, "pbr": args.pbr, "rmbg": args.rmbg, "shading": args.shading, "request_type": 3,
              "format": "glb", "query_response": data}
    (outdir / "params.json").write_text(json.dumps(params, indent=2))

    env = dict(os.environ)
    env.update({
        "GDL_RUNNER": "hi3d-api", "GDL_SOURCE_SYSTEM": "hosted_service", "GDL_EXPERIMENT_ID": env.get("GDL_EXPERIMENT_ID", "EXP-0017"),
        "GDL_RUN_PURPOSE": args.purpose, "GDL_PROVIDER": "hi3d (hitem3d.ai)", "GDL_MODEL": f"Hi3D {args.model} {args.resolution}",
        "GDL_MODEL_REVISION": f"api:{args.model}/{args.resolution}", "GDL_DEPLOYMENT": "hosted_api", "GDL_GPU_PROVIDER": "hi3d",
        "GDL_INSTANCE_TYPE": "hosted", "GDL_EXTERNAL_LOCATION": str(outdir),
    })
    subprocess.run([sys.executable, str(ROOT / "docker/common/emit_manifest.py"), "--input", f"reference-image={image}",
                    "--output", f"mesh-glb={mesh}", "--started", started, "--ended", ended, "--out", str(outdir / "manifest.json")],
                   check=True, env=env)
    # emit_manifest probes the local nvidia-smi; a hosted run has no local GPU identity.
    mp = outdir / "manifest.json"; man = json.loads(mp.read_text())
    man["gpu"] = {"name": "hosted (Hi3D cloud, hardware undisclosed)", "vram_gb": None, "provider": "hi3d", "instance_type": "hosted", "region": None, "driver": None}
    man["container"] = {"image": None, "digest": None, "cuda": None, "python": None}
    man["parameters"] = {k: v for k, v in params.items() if k != "query_response"}
    mp.write_text(json.dumps(man, indent=2))
    print(f"done: {mesh} ({mesh.stat().st_size} bytes); manifest {mp}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
