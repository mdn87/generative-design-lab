"""Create the shot's conventional motion guide and composite a generated finish."""
import argparse
import hashlib
import json
import math
import subprocess
from pathlib import Path

import cv2
import imageio_ffmpeg
import numpy as np
from PIL import Image


SOURCE_SHA = "d79fce0c7d919ad030791f85550c4f5f639cb89d011ebce455e7922f8824043d"
X, Y, SIZE = 640, 48, 256
PIVOT = (83.0, 216.0)
FPS, COUNT, POSES = 24, 96, 25
LIMITS = {"degrees": (6, 34), "rise": (.55, 1.65), "hold": (.10, .70),
          "return_s": (.70, 1.60), "settle": (0, 3.0), "guidance": (.35, .94)}


def validate(plan):
    if set(plan) != set(LIMITS) | {"reason"} or not isinstance(plan["reason"], str) or not plan["reason"].strip():
        raise ValueError("Plan needs the six numerical controls and an editorial reason.")
    for name, (low, high) in LIMITS.items():
        if type(plan[name]) not in (int, float) or not low <= plan[name] <= high:
            raise ValueError(f"{name} must be between {low} and {high}")
    if .22 + sum(plan[k] for k in ("rise", "hold", "return_s")) > 3.8:
        raise ValueError("Leave at least 0.2 seconds after the return.")


def ease(t):
    t = np.clip(t, 0., 1.)
    return t*t*(3.-2.*t)


def pose(time, plan):
    elapsed = time - .22
    if elapsed <= 0:
        return 0.
    angle = plan["degrees"]
    if elapsed < plan["rise"]:
        return angle * ease(elapsed / plan["rise"])
    elapsed -= plan["rise"]
    if elapsed <= plan["hold"]:
        return angle
    elapsed -= plan["hold"]
    if elapsed < plan["return_s"]:
        portion = elapsed / plan["return_s"]
        return angle * (1.-ease(portion)) - plan["settle"] * math.sin(math.pi * portion)**2 * portion
    return 0.


def rotated(image, angle):
    matrix = cv2.getRotationMatrix2D(PIVOT, -angle, 1.)
    return cv2.warpAffine(image, matrix, (SIZE, SIZE), flags=cv2.INTER_LINEAR,
                          borderMode=cv2.BORDER_REPLICATE)


def layers(source):
    if hashlib.sha256(source.read_bytes()).hexdigest() != SOURCE_SHA:
        raise ValueError("The reference does not match the frozen still.")
    whole = np.array(Image.open(source).convert("RGB"))
    crop = whole[Y:Y + SIZE, X:X + SIZE].copy()
    yy, xx = np.mgrid[:SIZE, :SIZE]
    line = 116.3 - .195 * (yy-48)
    lum = cv2.cvtColor(crop, cv2.COLOR_RGB2GRAY)
    red, blue = crop[:, :, 0].astype(float), crop[:, :, 2].astype(float)
    support = (yy >= 40) & (yy <= 215) & (np.abs(xx-line) < 8) & (red-blue < 22)
    core = (support & (lum < 151)).astype(np.uint8)
    removed = cv2.dilate(core, np.ones((5, 5), np.uint8))
    plate = cv2.inpaint(crop, removed, 5, cv2.INPAINT_TELEA)
    alpha = cv2.GaussianBlur(core.astype(np.float32), (3, 3), .5)
    return whole, crop, plate, alpha


def over(plate, front, alpha):
    coverage = alpha[..., None]
    return np.clip(front*coverage + plate*(1.-coverage), 0, 255).astype(np.uint8)


def guided_frame(crop, plate, alpha, angle):
    return over(plate, rotated(crop, angle), rotated(alpha, angle))


def encode(path, frames):
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    args = [ffmpeg, "-hide_banner", "-loglevel", "error", "-n", "-f", "rawvideo", "-pix_fmt",
            "rgb24", "-s", "1280x720", "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264",
            "-crf", "16", "-preset", "fast", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(path)]
    with subprocess.Popen(args, stdin=subprocess.PIPE) as proc:
        try:
            for frame in frames:
                proc.stdin.write(frame.tobytes())
        finally:
            proc.stdin.close()
        if proc.wait() != 0:
            raise RuntimeError("Encoding the shot failed.")


def build(source, directory, phase):
    plan = json.loads((directory / "plan.json").read_bytes())
    validate(plan)
    whole, crop, plate, alpha = layers(source)
    key_times = np.linspace(0, (COUNT-1)/FPS, POSES)
    angles = [pose(t, plan) for t in key_times]
    if phase == "guide":
        guide = np.stack([guided_frame(crop, plate, alpha, a) for a in angles])
        with (directory / "guide.npz").open("xb") as stream:
            np.savez_compressed(stream, frames=guide)
        textures = None
    else:
        with np.load(directory / "generated.npz") as data:
            generated = data["frames"]
        if generated.shape != (POSES, SIZE, SIZE, 3):
            raise ValueError("Unexpected raw diffusion result.")
        # Align surface samples in the shaft's own coordinates before changing pose.
        # Blending two screen-space frames would create a second shaft in transit.
        textures = [rotated(rgb, -angle) for rgb, angle in zip(generated, angles, strict=True)]

    def frames():
        for i in range(COUNT):
            angle = pose(i/FPS, plan)
            if textures is None:
                patch = guided_frame(crop, plate, alpha, angle)
            else:
                key = i * (POSES-1) / (COUNT-1)
                lo = int(key)
                hi = min(lo+1, POSES-1)
                surface = cv2.addWeighted(textures[lo], 1-(key-lo), textures[hi], key-lo, 0)
                patch = over(plate, rotated(surface, angle), rotated(alpha, angle))
            frame = whole.copy()
            frame[Y:Y+SIZE, X:X+SIZE] = patch
            yield frame

    encode(directory / ("guide.mp4" if phase == "guide" else "shot.mp4"), frames())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=["guide", "finish"])
    parser.add_argument("source", type=Path)
    parser.add_argument("directory", type=Path)
    options = parser.parse_args()
    build(options.source, options.directory, options.phase)
