#!/usr/bin/env python3
"""One-shot TRELLIS.2 generation: image -> O-Voxel PBR mesh -> GLB.

Headless replacement for upstream ``example.py``, which hardcodes its input image
(``assets/example_image/T.png``) and writes ``sample.glb`` into the working directory.
Same pipeline calls as the pinned example, with INPUT/OUTDIR/SEED/… from the environment.

Env:
  INPUT               reference image path. RGBA with real transparency is used as-is;
                      RGB goes through the pipeline's own background remover.
  OUTDIR              output directory (default /vol/out/trellis2)
  SEED                int, default 42
  DECIMATION_TARGET   GLB face budget, default 1000000 (upstream example value)
  TEXTURE_SIZE        default 4096
  VIDEO               "1" also renders the PBR turntable preview.mp4 (slow); default "0"

Writes: OUTDIR/mesh.glb, OUTDIR/params.json, optional OUTDIR/preview.mp4, and
OUTDIR/error.txt on failure (exit code 1).
"""
from __future__ import annotations

import json
import os
import sys
import time
import traceback
from pathlib import Path

os.environ.setdefault("OPENCV_IO_ENABLE_OPENEXR", "1")
os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")


def main() -> int:
    inp = Path(os.environ["INPUT"])
    outdir = Path(os.environ.get("OUTDIR", "/vol/out/trellis2"))
    outdir.mkdir(parents=True, exist_ok=True)
    seed = int(os.environ.get("SEED", "42"))
    decimation = int(os.environ.get("DECIMATION_TARGET", "1000000"))
    texture_size = int(os.environ.get("TEXTURE_SIZE", "4096"))
    video = os.environ.get("VIDEO", "0") == "1"
    model_path = os.environ.get("TRELLIS_MODEL_PATH", "microsoft/TRELLIS.2-4B")

    params = {
        "model_path": model_path,
        "seed": seed,
        "decimation_target": decimation,
        "texture_size": texture_size,
        "video": video,
        "stages": {},
    }
    (outdir / "params.json").write_text(json.dumps(params, indent=2))

    import torch
    from PIL import Image
    import o_voxel
    from trellis2.pipelines import Trellis2ImageTo3DPipeline

    image = Image.open(inp)
    params["input_mode"] = image.mode
    params["input_had_alpha"] = image.mode == "RGBA" and image.getextrema()[3][0] < 255

    t0 = time.time()
    pipeline = Trellis2ImageTo3DPipeline.from_pretrained(model_path)
    pipeline.cuda()
    params["stages"]["load_seconds"] = round(time.time() - t0, 1)

    t1 = time.time()
    mesh = pipeline.run(image, seed=seed)[0]
    mesh.simplify(16777216)  # nvdiffrast limit, as upstream
    params["stages"]["generate_seconds"] = round(time.time() - t1, 1)
    (outdir / "params.json").write_text(json.dumps(params, indent=2))
    print(f"generation done in {params['stages']['generate_seconds']}s", flush=True)

    if video:
        import cv2
        import imageio
        from trellis2.renderers import EnvMap
        from trellis2.utils import render_utils

        t2 = time.time()
        envmap = EnvMap(
            torch.tensor(
                cv2.cvtColor(cv2.imread("assets/hdri/forest.exr", cv2.IMREAD_UNCHANGED), cv2.COLOR_BGR2RGB),
                dtype=torch.float32,
                device="cuda",
            )
        )
        frames = render_utils.make_pbr_vis_frames(render_utils.render_video(mesh, envmap=envmap))
        imageio.mimsave(str(outdir / "preview.mp4"), frames, fps=15)
        params["stages"]["video_seconds"] = round(time.time() - t2, 1)

    t3 = time.time()
    glb = o_voxel.postprocess.to_glb(
        vertices=mesh.vertices,
        faces=mesh.faces,
        attr_volume=mesh.attrs,
        coords=mesh.coords,
        attr_layout=mesh.layout,
        voxel_size=mesh.voxel_size,
        aabb=[[-0.5, -0.5, -0.5], [0.5, 0.5, 0.5]],
        decimation_target=decimation,
        texture_size=texture_size,
        remesh=True,
        remesh_band=1,
        remesh_project=0,
        verbose=True,
    )
    glb_path = outdir / "mesh.glb"
    glb.export(str(glb_path), extension_webp=True)
    params["stages"]["export_seconds"] = round(time.time() - t3, 1)
    (outdir / "params.json").write_text(json.dumps(params, indent=2))
    print(f"export done: {glb_path} in {params['stages']['export_seconds']}s", flush=True)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:  # noqa: BLE001 - record the failure as evidence, then fail loudly
        outdir = Path(os.environ.get("OUTDIR", "/vol/out/trellis2"))
        outdir.mkdir(parents=True, exist_ok=True)
        (outdir / "error.txt").write_text(traceback.format_exc())
        traceback.print_exc()
        sys.exit(1)
