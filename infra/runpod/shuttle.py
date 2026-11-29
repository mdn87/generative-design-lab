#!/usr/bin/env python3
"""Move benchmark inputs to, and run outputs from, a rented pod via a private HF dataset repo.

The RunPod MCP lane cannot transfer files, and the lab's GPU images ship no sshd, so a private
Hugging Face dataset repo is the shuttle: the operator uploads the frozen inputs before the pod
starts, infra/runpod/pod_bootstrap.sh pulls them on the pod and pushes /vol/out back, and the
operator downloads the outputs locally after the pod is terminated. Requires HF_TOKEN with write
access to the repo's namespace (read from the environment or .env).

    python infra/runpod/shuttle.py upload-inputs  --repo redacted-hf-user/gdl-exp0017-shuttle \
        gryphon=experiments/EXP-0017-hosted-vs-rented-gpu-3d-benchmark/assets/input/benchmark-subject.png \
        warrior=experiments/EXP-0017-hosted-vs-rented-gpu-3d-benchmark/assets/input/warrior-lowpoly.png
    python infra/runpod/shuttle.py download-outputs --repo redacted-hf-user/gdl-exp0017-shuttle --arm hunyuan --dest .vol/out
    python infra/runpod/shuttle.py list --repo redacted-hf-user/gdl-exp0017-shuttle
"""
from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path


def _token() -> str:
    tok = os.environ.get("HF_TOKEN")
    if not tok and Path(".env").exists():
        for line in Path(".env").read_text().splitlines():
            if line.startswith("HF_TOKEN="):
                tok = line.split("=", 1)[1].strip()
    if not tok:
        raise SystemExit("HF_TOKEN not set (env or .env)")
    return tok


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    up = sub.add_parser("upload-inputs"); up.add_argument("--repo", required=True); up.add_argument("items", nargs="*", help="name=path (default: the three EXP-0017 inputs)")
    dl = sub.add_parser("download-outputs"); dl.add_argument("--repo", required=True); dl.add_argument("--arm", required=True); dl.add_argument("--dest", default=".vol/out")
    ls = sub.add_parser("list"); ls.add_argument("--repo", required=True)
    args = ap.parse_args()

    from huggingface_hub import HfApi, snapshot_download

    api = HfApi(token=_token())
    if args.cmd == "upload-inputs":
        api.create_repo(repo_id=args.repo, repo_type="dataset", private=True, exist_ok=True)
        exp = "experiments/EXP-0017-hosted-vs-rented-gpu-3d-benchmark/assets/input"
        items = args.items or [f"gryphon={exp}/benchmark-subject.png", f"warrior={exp}/warrior-lowpoly.png", f"ranger={exp}/ranger-lowpoly.png", f"explorer={exp}/explorer-render.png", f"paladin={exp}/paladin-render.png"]
        for item in items:
            name, path = item.split("=", 1)
            p = Path(path)
            api.upload_file(path_or_fileobj=str(p), path_in_repo=f"inputs/{name}.png", repo_id=args.repo, repo_type="dataset")
            print(f"uploaded inputs/{name}.png  sha256={_sha(p)}  {p.stat().st_size} bytes")
    elif args.cmd == "download-outputs":
        local = snapshot_download(repo_id=args.repo, repo_type="dataset", allow_patterns=[f"outputs/{args.arm}/*", f"outputs/{args.arm}/**"], local_dir=args.dest, token=_token())
        print("downloaded to", local)
        for p in sorted(Path(local, "outputs", args.arm).rglob("*")):
            if p.is_file():
                print(f"  {p.relative_to(local)}  {p.stat().st_size} bytes  sha256={_sha(p)}")
    else:
        info = api.repo_info(args.repo, repo_type="dataset", files_metadata=True)
        print("private:", info.private)
        for s in info.siblings:
            print(f"  {s.rfilename}  {s.size} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
