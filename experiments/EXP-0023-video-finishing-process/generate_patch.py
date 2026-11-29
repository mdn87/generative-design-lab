"""Denoise a sequence of posed antenna crops with the locally pinned SVD-XT."""
import argparse
import hashlib
import json
import time
from pathlib import Path

import numpy as np
import torch
from diffusers import StableVideoDiffusionPipeline
from PIL import Image


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("model", type=Path)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    directory = args.directory
    with np.load(directory / "guide.npz") as data:
        frames = data["frames"]
    plan = json.loads((directory / "plan.json").read_bytes())
    seed = 231301
    steps = 14
    start = time.monotonic()
    pipe = StableVideoDiffusionPipeline.from_pretrained(
        str(args.model), torch_dtype=torch.float16, variant="fp16", local_files_only=True
    )
    pipe.enable_model_cpu_offload()
    pipe.unet.enable_forward_chunking(chunk_size=1, dim=0)
    height, width = frames.shape[1:3]
    device = pipe._execution_device
    with torch.inference_mode():
        # SVD uses the spatial image encoder of its temporal VAE for each guidance pose.
        pipe.vae.to(dtype=torch.float32)
        latents = []
        for frame in frames:
            rgb = torch.from_numpy(frame.copy()).permute(2, 0, 1)[None].to(device, torch.float32)
            latents.append(pipe.vae.encode(rgb / 127.5 - 1).latent_dist.mode())
        target = torch.cat(latents).unsqueeze(0).to(torch.float16) * pipe.vae.config.scaling_factor
        pipe.vae.to(dtype=torch.float16)
        generator = torch.Generator("cpu").manual_seed(seed)
        noise = torch.randn(target.shape, generator=generator, dtype=torch.float32).to(device, torch.float16)
        def guide_step(pipeline, index, timestep, state):
            next_sigma = pipeline.scheduler.sigmas[index + 1].to(device, torch.float16)
            guided = target + next_sigma * noise
            strength = plan["guidance"]
            state["latents"] = torch.lerp(state["latents"], guided, strength)
            return state

        output = pipe(
            image=Image.fromarray(frames[0]), height=height, width=width, num_frames=len(frames),
            fps=6, motion_bucket_id=55, noise_aug_strength=0.008,
            min_guidance_scale=1.0, max_guidance_scale=2.0, num_inference_steps=steps,
            decode_chunk_size=8, latents=noise, generator=generator, callback_on_step_end=guide_step,
        ).frames[0]
    native = np.stack([np.asarray(frame.convert("RGB")) for frame in output])
    if native.shape != frames.shape or np.array_equal(native[0], native[len(native)//2]):
        raise ValueError("Inference returned a missing or static crop.")
    with (directory / "generated.npz").open("xb") as stream:
        np.savez_compressed(stream, frames=native)
    receipt = {"model": "stabilityai/stable-video-diffusion-img2vid-xt",
               "revision": "9e43909513c6714f1bc78bcb44d96e733cd242aa",
               "seed": seed, "steps": steps, "native_frames": len(frames), "crop": [width, height],
               "decode_chunk": 8, "latent_guide_weight": plan["guidance"], "conditioning_fps": 6,
               "gpu": torch.cuda.get_device_name(), "load_and_inference_seconds": round(time.monotonic()-start, 3),
               "raw_rgb_sha256": hashlib.sha256(native.tobytes()).hexdigest(),
               "guide_rgb_sha256": hashlib.sha256(frames.tobytes()).hexdigest(),
               "mean_absolute_rgb_distance_from_guide": round(float(np.abs(native.astype(float)-frames).mean()), 4)}
    (directory / "inference.json").write_text(json.dumps(receipt, indent=2)+"\n", encoding="utf-8")


if __name__ == "__main__":
    main()
