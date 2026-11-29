#!/usr/bin/env python3
"""One-shot Hunyuan3D 2.1 generation: image -> shape GLB -> textured PBR GLB.

Headless replacement for driving ``gradio_app.py`` (which starts a web server and never
produces a file on its own). Mirrors upstream ``demo.py`` at the pinned commit, with
INPUT/OUTDIR/SEED/… taken from the environment so the entrypoint can run it unattended.

Env:
  INPUT               reference image path (RGB or RGBA; RGB gets upstream's rembg)
  OUTDIR              output directory (default /vol/out/hunyuan)
  SEED                int, default 42
  STEPS               shape diffusion steps, default 50
  GUIDANCE            shape guidance scale, default 5.0 (upstream default)
  OCTREE_RESOLUTION   default 384
  TEXTURE             "1" (default) runs the PBR paint stage; "0" = shape only
  PAINT_MAX_VIEWS     6..9, default 6
  PAINT_RESOLUTION    512 or 768, default 512

Writes: OUTDIR/input-rgba.png, OUTDIR/shape.glb, OUTDIR/textured.glb (if TEXTURE=1),
OUTDIR/params.json, and OUTDIR/error.txt on failure (exit code 1).
"""
from __future__ import annotations

import json
import os
import sys
import time
import traceback
from pathlib import Path

# The entrypoint runs this from /opt/hunyuan3d but the file lives in /opt, so sys.path[0] is /opt.
# Upstream's torchvision_fix.py (and the hy3d* packages) resolve against the repo root: add cwd.
sys.path.insert(0, os.getcwd())
sys.path.insert(0, "./hy3dshape")
sys.path.insert(0, "./hy3dpaint")


def main() -> int:
    inp = Path(os.environ["INPUT"])
    outdir = Path(os.environ.get("OUTDIR", "/vol/out/hunyuan"))
    outdir.mkdir(parents=True, exist_ok=True)
    seed = int(os.environ.get("SEED", "42"))
    steps = int(os.environ.get("STEPS", "50"))
    guidance = float(os.environ.get("GUIDANCE", "5.0"))
    octree = int(os.environ.get("OCTREE_RESOLUTION", "384"))
    texture = os.environ.get("TEXTURE", "1") == "1"
    max_views = int(os.environ.get("PAINT_MAX_VIEWS", "6"))
    paint_res = int(os.environ.get("PAINT_RESOLUTION", "512"))
    model_path = os.environ.get("HUNYUAN_MODEL_PATH", "tencent/Hunyuan3D-2.1")

    params = {
        "model_path": model_path,
        "seed": seed,
        "num_inference_steps": steps,
        "guidance_scale": guidance,
        "octree_resolution": octree,
        "texture": texture,
        "paint_max_num_view": max_views,
        "paint_resolution": paint_res,
        "stages": {},
    }
    (outdir / "params.json").write_text(json.dumps(params, indent=2))

    import torch
    from PIL import Image
    from hy3dshape.pipelines import Hunyuan3DDiTFlowMatchingPipeline
    from hy3dshape.rembg import BackgroundRemover

    try:
        from torchvision_fix import apply_fix

        apply_fix()
    except Exception as exc:  # noqa: BLE001
        # Not advisory in practice: without it basicsr/realesrgan fail on torchvision>=0.17
        # (torchvision.transforms.functional_tensor), which kills the paint stage. Fail early.
        raise RuntimeError(f"torchvision_fix not applied ({exc}); paint stage would fail") from exc

    image = Image.open(inp)
    has_alpha = image.mode == "RGBA" and image.getextrema()[3][0] < 255
    if not has_alpha:
        print("input has no alpha; running upstream BackgroundRemover", flush=True)
        image = BackgroundRemover()(image.convert("RGB"))
    else:
        image = image.convert("RGBA")
    rgba_path = outdir / "input-rgba.png"
    image.save(rgba_path)
    params["input_had_alpha"] = has_alpha

    # --- shape -----------------------------------------------------------------------
    t0 = time.time()
    pipe = Hunyuan3DDiTFlowMatchingPipeline.from_pretrained(model_path)
    generator = torch.Generator().manual_seed(seed)
    mesh = pipe(
        image=image,
        num_inference_steps=steps,
        guidance_scale=guidance,
        generator=generator,
        octree_resolution=octree,
    )[0]
    shape_path = outdir / "shape.glb"
    mesh.export(str(shape_path))
    params["stages"]["shape_seconds"] = round(time.time() - t0, 1)
    params["stages"]["shape_faces"] = int(len(mesh.faces))
    (outdir / "params.json").write_text(json.dumps(params, indent=2))
    print(f"shape done: {shape_path} faces={len(mesh.faces)} in {params['stages']['shape_seconds']}s", flush=True)
    del pipe
    torch.cuda.empty_cache()

    if not texture:
        return 0

    # --- paint -----------------------------------------------------------------------
    from textureGenPipeline import Hunyuan3DPaintConfig, Hunyuan3DPaintPipeline

    t1 = time.time()
    conf = Hunyuan3DPaintConfig(max_views, paint_res)
    conf.realesrgan_ckpt_path = "hy3dpaint/ckpt/RealESRGAN_x4plus.pth"
    conf.multiview_cfg_path = "hy3dpaint/cfgs/hunyuan-paint-pbr.yaml"
    conf.custom_pipeline = "hy3dpaint/hunyuanpaintpbr"
    paint = Hunyuan3DPaintPipeline(conf)
    textured_path = outdir / "textured.glb"
    result = paint(mesh_path=str(shape_path), image_path=str(rgba_path), output_mesh_path=str(textured_path))
    params["stages"]["paint_seconds"] = round(time.time() - t1, 1)
    params["stages"]["paint_output"] = str(result)
    (outdir / "params.json").write_text(json.dumps(params, indent=2))
    print(f"paint done: {result} in {params['stages']['paint_seconds']}s", flush=True)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:  # noqa: BLE001 - record the failure as evidence, then fail loudly
        outdir = Path(os.environ.get("OUTDIR", "/vol/out/hunyuan"))
        outdir.mkdir(parents=True, exist_ok=True)
        (outdir / "error.txt").write_text(traceback.format_exc())
        traceback.print_exc()
        sys.exit(1)
