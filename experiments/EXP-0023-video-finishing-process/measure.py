"""Measure visible motion and protected detail from decoded pixels, independent of the pose recipe."""
import argparse
import hashlib
import json
from pathlib import Path

import cv2
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw


def shaft(gray, y):
    positions, widths, contrasts, ghosts = [], [], [], []
    for row in range(y-3, y+4):
        line = gray[row, 680:867].astype(float)
        backdrop = float(np.median(line))
        dark = (line < backdrop-42).astype(np.uint8)
        # The real shaft has a narrow bright specular stripe inside its silhouette.
        dark = cv2.morphologyEx(dark[None], cv2.MORPH_CLOSE, np.ones((1, 3), np.uint8))[0]
        changes = np.diff(dark.astype(int), prepend=0, append=0)
        segments = [(a, b) for a, b in zip(np.flatnonzero(changes == 1), np.flatnonzero(changes == -1), strict=True) if b-a >= 2]
        ghosts.append(len(segments) > 1)
        if len(segments) != 1:
            continue
        a, b = segments[0]
        if b-a > 26:
            continue
        weights = np.maximum(0, backdrop-line[a:b])
        positions.append(680 + a + np.average(np.arange(b-a), weights=weights))
        widths.append(b-a)
        contrasts.append(backdrop-np.percentile(line[a:b], 20))
    if len(positions) < 4:
        return None, None, None, bool(np.mean(ghosts) > .4)
    return *(float(np.median(x)) for x in (positions, widths, contrasts)), bool(np.mean(ghosts) > .4)


def texture(gray):
    roi = gray[318:625, 344:830]
    dx = cv2.Sobel(roi, cv2.CV_32F, 1, 0)
    dy = cv2.Sobel(roi, cv2.CV_32F, 0, 1)
    return float(np.mean(cv2.magnitude(dx, dy)))


def measure(source, path, destination):
    reference = np.asarray(Image.open(source).convert("RGB"))
    ref = cv2.cvtColor(reference, cv2.COLOR_RGB2GRAY)
    ref_p, ref_w, ref_c, _ = shaft(ref, 161)
    ref_root = shaft(ref, 249)[0]
    ref_detail = texture(ref)
    reader = imageio_ffmpeg.read_frames(str(path), pix_fmt="rgb24")
    meta = next(reader)
    w, h = meta["size"]
    rows, samples = [], {}
    fps = meta["fps"]
    for i, raw in enumerate(reader):
        rgb = np.frombuffer(raw, np.uint8).reshape(h, w, 3)
        frame = cv2.resize(rgb,(1280,720)) if (w,h)!=(1280,720) else rgb
        gray = cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY)
        p, width, contrast, ghost = shaft(gray, 161)
        root = shaft(gray, 249)[0]
        delta = cv2.absdiff(gray, ref)
        rows.append((p, width, contrast, ghost, root, texture(gray)/ref_detail,
                     float(delta[319:625,344:830].mean()), float(delta[70:225,130:500].mean())))
        if i in {round(fps*t) for t in [0,.65,1.2,1.75,2.4,3.05,3.7]}:
            samples[i] = Image.fromarray(frame.copy())
    if not rows:
        raise ValueError("No decoded frames.")
    pos = np.array([v[0] if v[0] is not None else np.nan for v in rows])
    found = np.isfinite(pos)
    travel = float(np.nanmax(pos)-ref_p) if found.any() else None
    def percentile(column, q):
        values = [r[column] for r in rows if r[column] is not None]
        return float(np.percentile(values,q)) if values else None
    width90, contrast10 = percentile(1,90), percentile(2,10)
    peak = int(np.nanargmax(pos)) if found.any() else 0
    good_positions = found.all()
    if good_positions:
        step = np.diff(pos)
        backwards = float(np.maximum(0,-step[:peak]).sum() + np.maximum(0,step[peak:]).sum())
    else:
        step = []; backwards = None
    roots = [abs(r[4]-ref_root) for r in rows if r[4] is not None]
    measurements = {"decoded_frames":len(rows),"fps":fps,"size":[w,h],"duration_s":len(rows)/fps,
       "shaft_visible_fraction":float(found.mean()),"ghost_fraction":float(np.mean([r[3] for r in rows])),
       "rightward_travel_px":travel,"peak_s":peak/fps,
       "first_offset_px":float(abs(pos[0]-ref_p)) if found[0] else None,
       "last_offset_px":float(abs(pos[-1]-ref_p)) if found[-1] else None,
       "largest_step_px":float(np.max(np.abs(step))) if len(step) else None,"backtracking_px":backwards,
       "shaft_width_ratio_p90":width90/ref_w if width90 is not None else None,
       "shaft_contrast_ratio_p10":contrast10/ref_c if contrast10 is not None else None,
       "body_edge_ratio_p10":percentile(5,10),"max_body_difference":percentile(6,100),
       "max_background_difference":percentile(7,100),"max_near_mount_travel_px":max(roots) if roots else None}
    gates = {
       "delivery_format":(w,h)==(1280,720) and len(rows)==96 and abs(fps-24)<.01,
       "shaft_visible_and_single":measurements["shaft_visible_fraction"] >= .96 and measurements["ghost_fraction"] <= .03,
       "readable_rightward_sweep":travel is not None and 25 <= travel <= 100 and .66 <= peak/fps <= 2.75,
       "start_and_settle":all(t is not None and t <= 5 for t in (measurements["first_offset_px"],measurements["last_offset_px"])),
       "smooth_out_and_back":good_positions and len(step)>0 and max(abs(step)) <= 7 and backwards is not None and backwards <= max(9, .27*travel),
       "shaft_stays_defined":width90 is not None and width90/ref_w <= 2.1 and contrast10/ref_c >= .60,
       "protected_rover_detail":measurements["body_edge_ratio_p10"]>=.82 and measurements["max_body_difference"]<=3.5,
       "locked_scene_and_mount":measurements["max_background_difference"]<=2.5 and len(roots)>=.95*len(rows) and max(roots,default=1000)<=15}
    gates = {k:bool(v) for k,v in gates.items()}
    data={"clip_sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
          "measurements":{k:round(v,4) if isinstance(v,float) else v for k,v in measurements.items()},
          "technical_checks":gates,"failed_checks":[k for k,v in gates.items() if not v],
          "human_usability":None,"shaft_x_at_y161":[round(float(v),2) if np.isfinite(v) else None for v in pos]}
    destination.mkdir(parents=True,exist_ok=True)
    (destination/"diagnostic.json").write_text(json.dumps(data,indent=2)+"\n",encoding="utf-8")
    if samples:
        sheet = Image.new("RGB",(4*304,2*224),(24,33,39))
        draw = ImageDraw.Draw(sheet)
        for index,(n,frame) in enumerate([(-1,Image.fromarray(reference)),*samples.items()]):
            x, y=304*(index%4),224*(index//4)
            sheet.paste(frame.resize((296,166),Image.Resampling.LANCZOS),(x,y))
            detail=frame.crop((675,110,858,202)).resize((92,46),Image.Resampling.LANCZOS)
            sheet.paste(detail,(x+200,y+171))
            draw.text((x+4,y+182),"Source" if n<0 else f"{n/fps:.2f} s",fill="white")
        sheet.save(destination/"strip.jpg",quality=93)
    return data


if __name__ == "__main__":
    ap=argparse.ArgumentParser()
    for arg in ("source","video","destination"):
        ap.add_argument(arg,type=Path)
    a=ap.parse_args()
    result=measure(a.source,a.video,a.destination)
    print(json.dumps({k:v for k,v in result.items() if k not in ("shaft_x_at_y161","clip_sha256")},indent=2))
