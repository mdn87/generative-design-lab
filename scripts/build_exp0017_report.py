#!/usr/bin/env python3
"""Build the EXP-0017 results report (HTML -> PDF via headless Chrome).

Inputs (all local, produced by the benchmark runs):
  .vol/report/metrics.json            per-mesh QA + ground-truth comparison (rescore_all)
  .vol/report/renders/<label>-<view>.png   matched views from scripts/render_mesh_views.py
  .vol/out/<arm>/<label>/manifest.json     run manifests (timing, cost, GPU)
  experiments/EXP-0017-.../assets/input/*  frozen inputs
Outputs:
  <out>.html next to the PDF, plus a `report-assets/` folder of resized images.

    python scripts/build_exp0017_report.py --out experiments/EXP-0017-hosted-vs-rented-gpu-3d-benchmark/evaluations/EXP-0017-report-2026-10-10.pdf
"""
from __future__ import annotations

import argparse
import datetime as dt
import glob
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
EXP = ROOT / "experiments/EXP-0017-hosted-vs-rented-gpu-3d-benchmark"
RENDERS = ROOT / ".vol/report/renders"
CHROME = "C:/Program Files/Google/Chrome/Application/chrome.exe"

ARMS = [("hi3d", "Hi3D v3.0 (hosted)"), ("hunyuan", "Hunyuan3D 2.1 (rented A100)"), ("spar3d", "SPAR3D (local 4070)"), ("triposr", "TripoSR (local 4070)")]
ARM_COLOR = {"hi3d": "#2a78d6", "hunyuan": "#eb6834", "spar3d": "#1baf7a", "triposr": "#eda100"}  # validated categorical slots 1-4
SUBJECTS = [
    ("gryphon", "Gryphon (frozen BM-0002 subject)", "benchmark-subject.png", "gt-gryphon", 55.3, "Hero Forge render, rembg cutout (base removed)"),
    ("explorer", "Explorer (GT-rendered)", "explorer-render.png", "gt-explorer", 40.02, "Rendered from its own Hero Forge STL"),
    ("paladin", "Paladin (GT-rendered)", "paladin-render.png", "gt-paladin", 40.2, "Rendered from its own Hero Forge STL"),
    ("warrior", "Warrior (FusionAI character, no GT)", "warrior-lowpoly.png", None, 55.3, "AI concept art, rembg cutout"),
    ("ranger", "Ranger (FusionAI character, no GT)", "ranger-lowpoly.png", None, 55.3, "AI concept art, rembg cutout"),
]
VIEWS = ["front", "quarter", "side", "back"]


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def fmt(x, nd=3, dash="—"):
    return dash if x is None else (f"{x:.{nd}f}" if isinstance(x, float) else str(x))


def load_manifest(arm: str, label: str) -> dict | None:
    cands = {
        "hunyuan": ROOT / f".vol/out/outputs/hunyuan/{label}/manifest.json",
        "hi3d": ROOT / f".vol/out/hi3d/{label}/manifest.json",
    }.get(arm, ROOT / f".vol/out/{arm}/{label}/manifest.json")
    return json.loads(cands.read_text()) if cands.exists() else None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--no-pdf", action="store_true")
    args = ap.parse_args()
    out_pdf = Path(args.out).resolve()
    out_html = out_pdf.with_suffix(".html")
    assets = out_pdf.parent / "report-assets"
    assets.mkdir(parents=True, exist_ok=True)

    metrics = {(r["arm"], r["label"]): r for r in json.loads((ROOT / ".vol/report/metrics.json").read_text())}
    today = dt.date.today().isoformat()

    def img(src: Path, name: str, width: int = 420) -> str | None:
        """Copy a resized copy into report-assets; return relative path or None if missing."""
        if not src.exists():
            return None
        dst = assets / name
        im = Image.open(src).convert("RGBA")
        if im.width > width:
            im = im.resize((width, int(im.height * width / im.width)), Image.LANCZOS)
        bg = Image.new("RGBA", im.size, (255, 255, 255, 255)); bg.alpha_composite(im)
        bg.convert("RGB").save(dst.with_suffix(".jpg"), quality=86, optimize=True)
        return f"report-assets/{dst.with_suffix('.jpg').name}"

    def render(label: str, view: str, w: int = 420):
        return img(RENDERS / f"{label}-{view}.png", f"{label}-{view}.png", w)

    # ---------------------------------------------------------------- chart
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    gt_subjects = [s for s in SUBJECTS if s[3]]
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.4), dpi=170)
    for ax, key, title, better in ((axes[0], "chamfer", "Chamfer distance (normalized, lower is better)", "lower"), (axes[1], "fscore", "F-score @ 0.02 (higher is better)", "higher")):
        n_arms = len(ARMS); width = 0.8 / n_arms
        for i, (arm, arm_label) in enumerate(ARMS):
            xs, ys = [], []
            for j, s in enumerate(gt_subjects):
                r = metrics.get((arm, s[0]))
                v = r and r.get(key)
                if v is not None:
                    xs.append(j + (i - (n_arms - 1) / 2) * width); ys.append(v)
            bars = ax.bar(xs, ys, width * 0.92, color=ARM_COLOR[arm], label=arm_label, linewidth=0)
            for b, v in zip(bars, ys):
                ax.text(b.get_x() + b.get_width() / 2, b.get_height(), f"{v:.2f}", ha="center", va="bottom", fontsize=6.5, color="#52514e")
        ax.set_xticks(range(len(gt_subjects))); ax.set_xticklabels([s[0] for s in gt_subjects], fontsize=8)
        ax.set_title(title, fontsize=9, loc="left", color="#0b0b0b"); ax.tick_params(axis="y", labelsize=7, colors="#52514e")
        for sp in ("top", "right"): ax.spines[sp].set_visible(False)
        ax.spines["left"].set_color("#d9d8d4"); ax.spines["bottom"].set_color("#d9d8d4"); ax.grid(axis="y", color="#ecebe7", linewidth=0.6); ax.set_axisbelow(True)
        ax.set_facecolor("#fcfcfb")
    axes[0].legend(fontsize=7, frameon=False, ncol=2, loc="upper right")
    fig.patch.set_facecolor("#fcfcfb"); fig.tight_layout()
    chart_path = assets / "fidelity-chart.png"; fig.savefig(chart_path, facecolor="#fcfcfb"); plt.close(fig)

    # ---------------------------------------------------------------- data gathering
    headline_rows = []
    for s in gt_subjects:
        row = {"subject": s[0]}
        for arm, _ in ARMS:
            r = metrics.get((arm, s[0])); row[arm] = r and r.get("chamfer")
        headline_rows.append(row)

    runs = []  # per run table
    for arm, arm_label in ARMS:
        labels = [s[0] for s in SUBJECTS] + (["gryphon-seed7", "gryphon-hq", "gryphon-shape"] if arm == "hunyuan" else [])
        for label in labels:
            m = load_manifest(arm, label); r = metrics.get((arm, label))
            if not m and not r:
                continue
            runs.append({"arm": arm, "arm_label": arm_label, "label": label, "m": m, "r": r})

    css = """
    @page { size: A4; margin: 12mm 12mm 14mm 12mm; }
    body { font-family: 'Segoe UI', Arial, sans-serif; font-size: 9.6pt; color: #0b0b0b; background: #fff; margin: 0; }
    h1 { font-size: 20pt; margin: 0 0 2mm; } h2 { font-size: 13.5pt; margin: 6mm 0 2mm; border-bottom: 1px solid #d9d8d4; padding-bottom: 1mm; page-break-after: avoid; }
    h3 { font-size: 10.5pt; margin: 4mm 0 1.5mm; page-break-after: avoid; }
    p, li { line-height: 1.35; } .muted { color: #52514e; } .small { font-size: 8.2pt; }
    table { border-collapse: collapse; width: 100%; margin: 2mm 0; page-break-inside: avoid; }
    th, td { border-bottom: 1px solid #e6e5e1; padding: 1.3mm 1.8mm; text-align: left; vertical-align: top; font-size: 8.6pt; }
    th { background: #f4f3f0; font-weight: 600; } td.num, th.num { text-align: right; font-variant-numeric: tabular-nums; }
    .page { page-break-before: always; } .nobreak { page-break-inside: avoid; }
    .grid { display: grid; gap: 1.6mm; } .grid img { width: 100%; display: block; border: 1px solid #ecebe7; background: #fff; }
    .cap { font-size: 7.8pt; color: #52514e; text-align: center; margin-top: 0.6mm; }
    .cell { page-break-inside: avoid; } .swatch { display: inline-block; width: 9px; height: 9px; border-radius: 2px; margin-right: 4px; vertical-align: -1px; }
    .pending { display: flex; align-items: center; justify-content: center; aspect-ratio: 1; border: 1px dashed #c9c8c3; color: #8a8984; font-size: 8pt; text-align: center; padding: 2mm; }
    .kpi { display: grid; grid-template-columns: repeat(4, 1fr); gap: 2mm; margin: 3mm 0; } .kpi div { border: 1px solid #e6e5e1; padding: 2mm 2.5mm; } .kpi b { font-size: 14pt; display: block; }
    .callout { border-left: 3px solid #eb6834; background: #fbf7f4; padding: 2mm 3mm; margin: 2mm 0; }
    """

    H: list[str] = []
    w = H.append
    w(f"<!doctype html><html><head><meta charset='utf-8'><title>EXP-0017 results</title><style>{css}</style></head><body>")

    # ---------------------------------------------------------------- cover
    w("<h1>EXP-0017 · Hosted service vs rented GPU vs local baselines for image-to-3D</h1>")
    w(f"<p class='muted'>Generative Design Lab · benchmark BM-0002 v0.2.0 · report built {today} · runs RUN-0017-001…023 (Hi3D hosted arm = 019…023)</p>")
    w("<p><b>Question.</b> For the same reference image and scale target, how do a hosted 3D service (Hi3D), open-weight models on a rented NVIDIA A100 (Hunyuan3D 2.1), and cheap local reconstruction baselines (SPAR3D, TripoSR on an RTX 4070) compare on geometry fidelity, mesh usability, cost and reproducibility?</p>")
    hun_cost = sum((load_manifest("hunyuan", l) or {}).get("cost", {}).get("amount") or 0 for l in ["gryphon", "warrior", "ranger", "explorer", "paladin", "gryphon-seed7", "gryphon-hq", "gryphon-shape"])
    w("<div class='kpi'>")
    w("<div><span class='muted small'>Subjects</span><b>5</b><span class='small'>3 with ground-truth STLs</span></div>")
    w("<div><span class='muted small'>Runs scored</span><b>%d</b><span class='small'>4 arms, matched views + measured fidelity</span></div>" % len([r for r in runs if r["r"]]))
    w("<div><span class='muted small'>Rented GPU compute</span><b>$%.2f</b><span class='small'>8 Hunyuan jobs on one A100 (31 min @ $1.79/h); RunPod billed $1.26 total incl. the aborted first attempt</span></div>" % hun_cost)
    w("<div><span class='muted small'>Hosted credits</span><b>65 / model</b><span class='small'>Hi3D v3.0 Quality, web app; 5 models = 325 credits</span></div>")
    w("</div>")

    w("<h3>Headline: measured geometry fidelity (chamfer vs ground-truth STL, lower is better)</h3>")
    w("<table><tr><th>Subject</th>" + "".join(f"<th class='num'><span class='swatch' style='background:{ARM_COLOR[a]}'></span>{l}</th>" for a, l in ARMS) + "</tr>")
    for row in headline_rows:
        vals = [(a, row[a]) for a, _ in ARMS if row[a] is not None]
        best = min(vals, key=lambda t: t[1])[0] if vals else None
        w(f"<tr><td>{row['subject']}</td>" + "".join(f"<td class='num'>{'<b>' if a == best else ''}{fmt(row[a])}{'</b>' if a == best else ''}</td>" for a, _ in ARMS) + "</tr>")
    w("</table>")
    w(f"<img src='report-assets/{chart_path.name}' style='width:100%;margin:1mm 0 2mm'>")
    w("<div class='callout small'><b>Read the numbers with these caveats.</b> Chamfer is computed in a scale-normalized frame after a 24-orientation ICP search; it rewards faithful proportions and penalizes missing or invented volume, and it says nothing about texture. The gryphon input lost its display base to background removal, so its GT is the figure only; explorer and paladin keep their bases in both input and GT. TripoSR and the Hunyuan shape stage have no UVs, which is expected for those stages. Human rubric scoring (RUBRIC-3D-RECON) and the slicer gate have not been run yet; this report is the measured half of the verdict.</div>")

    # ---------------------------------------------------------------- setup
    w("<h2 class='page'>1. Benchmark setup</h2>")
    w("<h3>Frozen inputs</h3><div class='grid' style='grid-template-columns: repeat(5, 1fr)'>")
    for key, title, fname, gt, scale, note in SUBJECTS:
        p = EXP / "assets/input" / fname; src = img(p, f"input-{key}.png", 360)
        w(f"<div class='cell'><img src='{src}'><div class='cap'><b>{key}</b> · {note}<br>scale target {scale} mm · sha256 {sha(p)[:12]}…</div></div>")
    w("</div>")
    w("<p class='small muted'>All arms received the identical RGBA cutout per subject (same bytes, same sha256). Hi3D warrior and ranger were generated on 2026-10-09 during the FusionAI character trials from the un-cut RGB art of the same reference; Hi3D does its own background removal, so the silhouette is equivalent but not byte-identical.</p>")
    w("<h3>Arms</h3><table><tr><th>Arm</th><th>Model / revision</th><th>Where it ran</th><th>How it was driven</th><th>Output</th></tr>")
    w("<tr><td><span class='swatch' style='background:#2a78d6'></span>Hi3D</td><td>hi3d v3.0, Quality, “Geometry + Stylized Texture”, Private</td><td>Hosted (hi3d.ai)</td><td>Web app (the API requires a separately purchased resource package)</td><td>Textured GLB, 2.0M triangles</td></tr>")
    w("<tr><td><span class='swatch' style='background:#eb6834'></span>Hunyuan3D 2.1</td><td>tencent/Hunyuan3D-2.1 (shape dit-v2-1 + PBR paint), seed 42, 50 steps, octree 384; paint 512 px / 6 views (hq: 768 px / 9 views)</td><td>RunPod secure, NVIDIA A100 80GB PCIe, US-MO-1, $1.79/h, host CUDA 13.0, driver 580.159.04</td><td>Image ghcr.io/mdn87/gdl-hunyuan21:pinned (sha256 6d6b14ff…) with the fixed one-shot runner injected at pod create; 8-job unattended queue</td><td>Textured PBR GLB (40k faces after paint-stage remesh) + raw shape GLB (0.4–0.8M faces)</td></tr>")
    w("<tr><td><span class='swatch' style='background:#1baf7a'></span>SPAR3D</td><td>stabilityai/stable-point-aware-3d, defaults, --low-vram-mode</td><td>Local RTX 4070 12GB (gdl-3d-recon image)</td><td>docker run per input</td><td>Textured GLB, 13–28k faces</td></tr>")
    w("<tr><td><span class='swatch' style='background:#eda100'></span>TripoSR</td><td>stabilityai/TripoSR, defaults</td><td>Local RTX 4070 12GB (gdl-3d-recon image)</td><td>docker run per input</td><td>Untextured GLB, 42–111k faces</td></tr>")
    w("</table>")
    w("<h3>Ground truth and scoring</h3><p class='small'>Ground truth: the Hero Forge STL each subject was rendered from (gryphon figure 571,988 faces; explorer and paladin single-mesh exports with base). <b>mesh_qa</b> reports faces, connected bodies, watertightness and UV presence after welding UV-split vertices by position. <b>mesh_compare</b> samples 40k points on each mesh, RMS-normalizes both, screens all 24 axis-aligned orientations, refines the best six with scaled ICP, and reports bidirectional chamfer, 95th-percentile Hausdorff and F-score at τ = 0.02. Renders: same orthographic camera, lights and framing for every mesh (scripts/render_mesh_views.py); untextured meshes get a neutral matte.</p>")

    # ---------------------------------------------------------------- per subject
    for key, title, fname, gt_label, scale, note in SUBJECTS:
        w(f"<h2 class='page'>2. {title}</h2>")
        w("<div class='grid' style='grid-template-columns: repeat(6, 1fr)'>")
        w(f"<div class='cell'><img src='{img(EXP / 'assets/input' / fname, f'input-{key}.png', 360)}'><div class='cap'>Input</div></div>")
        if gt_label:
            w(f"<div class='cell'><img src='{render(gt_label, 'front')}'><div class='cap'>Ground truth (front)</div></div>")
        else:
            w("<div class='cell'><div class='pending'>no ground truth<br>(concept art subject)</div><div class='cap'>&nbsp;</div></div>")
        for arm, arm_label in ARMS:
            src = render(f"{arm}-{key}", "front")
            w(f"<div class='cell'>{'<img src=%r>' % src if src else '<div class=pending>Hi3D run pending</div>'}<div class='cap'><span class='swatch' style='background:{ARM_COLOR[arm]}'></span>{arm_label.split(' (')[0]} · front</div></div>")
        w("</div>")
        for view in ("quarter", "side", "back"):
            w("<div class='grid' style='grid-template-columns: repeat(6, 1fr); margin-top:1.2mm'>")
            w("<div class='cell'></div>")
            if gt_label:
                w(f"<div class='cell'><img src='{render(gt_label, view)}'><div class='cap'>GT · {view}</div></div>")
            else:
                w("<div class='cell'></div>")
            for arm, arm_label in ARMS:
                src = render(f"{arm}-{key}", view)
                w(f"<div class='cell'>{'<img src=%r>' % src if src else '<div class=pending>pending</div>'}<div class='cap'>{arm_label.split(' (')[0]} · {view}</div></div>")
            w("</div>")
        # metrics table
        w("<table style='margin-top:3mm'><tr><th>Arm</th><th class='num'>Faces</th><th class='num'>Bodies</th><th>Watertight</th><th>UV / material</th>"
          + ("<th class='num'>Chamfer ↓</th><th class='num'>F-score ↑</th><th class='num'>HD95 ↓</th>" if gt_label else "")
          + "<th class='num'>Gen. time</th><th class='num'>Direct cost</th></tr>")
        for arm, arm_label in ARMS:
            r = metrics.get((arm, key)); m = load_manifest(arm, key)
            if not r and not m:
                w(f"<tr><td><span class='swatch' style='background:{ARM_COLOR[arm]}'></span>{arm_label}</td><td colspan='9' class='muted'>pending</td></tr>"); continue
            dur = m and m.get("timing", {}).get("duration_seconds"); cost = m and m.get("cost", {})
            cost_s = "—"
            if cost:
                cost_s = f"${cost.get('amount'):.3f}" if cost.get("amount") not in (None, 0) else ("65 credits" if arm == "hi3d" else "$0 (local)")
            w(f"<tr><td><span class='swatch' style='background:{ARM_COLOR[arm]}'></span>{arm_label}</td><td class='num'>{fmt(r and r['faces'])}</td><td class='num'>{fmt(r and r['components'])}</td><td>{'yes' if r and r['watertight'] else 'no'}</td><td>{('uv' if r and r['has_uv'] else 'no uv')}{' + material' if r and r['has_material'] else ''}</td>"
              + (f"<td class='num'>{fmt(r and r['chamfer'], 4)}</td><td class='num'>{fmt(r and r['fscore'])}</td><td class='num'>{fmt(r and r['hausdorff_p95'])}</td>" if gt_label else "")
              + f"<td class='num'>{fmt(dur and round(dur), 0) if dur else '—'}{' s' if dur else ''}</td><td class='num'>{cost_s}</td></tr>")
        w("</table>")
        notes = {
            "gryphon": "Hi3D is closest to the ground truth by a factor of two (chamfer 0.075 vs 0.149 for Hunyuan) and is the only arm that keeps the wing feather layering and the crest as separate relief. Hunyuan and SPAR3D recover the stance and wing spread with softer detail; TripoSR produces a smoother, blob-like body and loses the crest. The GT render is the figure only (base removed by rembg on the input).",
            "explorer": "Hi3D is closest again (chamfer 0.059, HD95 0.062) and is the only arm that keeps the open book as two readable pages and the torch flame as a separate volume. Hunyuan is the best of the open-weight arms (chamfer 0.080) and the only one that fully reads the raised torch; SPAR3D and TripoSR reproduce the base disc but soften the torch and book into the body.",
            "paladin": "Hi3D posts the best fidelity of the whole benchmark (chamfer 0.059, HD95 0.059, a hair ahead of its own explorer result) with crisp helmet wings, shield rim and base texture. Hunyuan keeps sword and shield as separate readable volumes at a quarter of Hi3D's error budget headroom; TripoSR fuses the shield into the body. All arms keep the base disc.",
            "warrior": "SPAR3D's output faces away from the input camera (rendered with a 180° yaw correction so it reads front-on). No GT, so only mesh QA and visual comparison apply.",
            "ranger": "Hunyuan generated a large flat ground plane under the figure, which dominates the normalized bounding box and would need manual removal before use. Both local baselines fuse the cloak into a single shell.",
        }
        w(f"<p class='small'><b>Observations.</b> {notes[key]}</p>")

    # ---------------------------------------------------------------- gryphon variants
    w("<h2 class='page'>3. Hunyuan3D variants on the gryphon: reproducibility, seed, paint quality</h2>")
    w("<div class='grid' style='grid-template-columns: repeat(4, 1fr)'>")
    for lab, cap in (("hunyuan-gryphon", "seed 42, paint 512 px / 6 views (default)"), ("hunyuan-gryphon-seed7", "seed 7, default paint"), ("hunyuan-gryphon-hq", "seed 42, paint 768 px / 9 views"), ("hunyuan-gryphon-shape", "seed 42, shape stage only (raw 426k faces)")):
        w(f"<div class='cell'><img src='{render(lab, 'quarter')}'><div class='cap'>{cap}</div></div>")
    w("</div>")
    w("<table><tr><th>Variant</th><th class='num'>Faces</th><th>Watertight</th><th class='num'>Chamfer ↓</th><th class='num'>F-score ↑</th><th class='num'>HD95 ↓</th><th class='num'>Shape</th><th class='num'>Paint</th><th class='num'>Cost</th></tr>")
    for lab in ("gryphon", "gryphon-seed7", "gryphon-hq", "gryphon-shape"):
        r = metrics.get(("hunyuan", lab)); m = load_manifest("hunyuan", lab) or {}
        pj = ROOT / f".vol/out/outputs/hunyuan/{lab}/params.json"; p = json.loads(pj.read_text()) if pj.exists() else {}
        st = p.get("stages", {})
        w(f"<tr><td>{lab}</td><td class='num'>{fmt(r and r['faces'])}</td><td>{'yes' if r and r['watertight'] else 'no'}</td><td class='num'>{fmt(r and r['chamfer'], 4)}</td><td class='num'>{fmt(r and r['fscore'])}</td><td class='num'>{fmt(r and r['hausdorff_p95'])}</td><td class='num'>{fmt(st.get('shape_seconds'), 0)} s</td><td class='num'>{fmt(st.get('paint_seconds'), 0)}{' s' if st.get('paint_seconds') else ''}</td><td class='num'>${(m.get('cost') or {}).get('amount', 0):.3f}</td></tr>")
    w("</table>")
    w("<p class='small'><b>Reproducibility (C04).</b> The seed-42 shape GLB is byte-identical across three separate runs on the pod (default, hq and shape-only jobs all produced sha256 fae4ccb9…), and the first, aborted pod produced the same 426,422-face count. Shape generation is deterministic for a fixed seed on this hardware. <b>Seed sensitivity.</b> Seed 7 produced a visibly different and measurably worse mesh (chamfer 0.49 vs 0.15, 3 bodies instead of 1): one seed is not a benchmark, and a production pipeline should sample several seeds and select. <b>Paint quality.</b> 768 px / 9 views cost 24 s more paint time (122 s vs 99 s) for no measurable geometry change, as expected since paint does not move vertices; the texture difference is a visual-review item.</p>")

    # ---------------------------------------------------------------- cost & timing
    w("<h2 class='page'>4. Cost, timing and operations</h2>")
    w("<table><tr><th>Arm</th><th>Run</th><th>Hardware</th><th class='num'>Duration</th><th class='num'>Direct cost</th><th>Status</th></tr>")
    for run in runs:
        m = run["m"]
        if not m:
            w(f"<tr><td>{run['arm_label']}</td><td>{run['label']}</td><td colspan='4' class='muted'>no manifest</td></tr>"); continue
        g = m.get("gpu", {}); dur = m.get("timing", {}).get("duration_seconds"); c = m.get("cost", {})
        cost_s = f"${c.get('amount'):.3f}" if c.get("amount") else ("65 credits" if run["arm"] == "hi3d" else "$0")
        w(f"<tr><td><span class='swatch' style='background:{ARM_COLOR[run['arm']]}'></span>{run['arm_label']}</td><td>{run['label']}</td><td>{g.get('name') or 'hosted'}{(' · ' + g['provider']) if g.get('provider') else ''}</td><td class='num'>{(str(round(dur)) + ' s') if dur else '—'}</td><td class='num'>{cost_s}</td><td>{m.get('status')}</td></tr>")
    w("</table>")
    w("<p class='small'><b>Rented-GPU session.</b> Pod REDACTED-POD-2: created 05:12:39Z, image pull ~1 min (layers cached on the host from the aborted attempt), first job 05:13:37Z, all eight jobs and the upload done 05:43:50Z, terminated by the operator. Bootstrap wall-clock 1,860 s ⇒ $0.92 at $1.79/h; first-run weight downloads (shape ckpt, paint pipeline, DINOv2) cost ~2.5 min of that. Steady state is ~3 min per textured model (≈ $0.09). The aborted first pod (REDACTED-POD-1, 8.5 min, ≈ $0.25) died in the paint stage; RunPod's statement for the two pods totals $1.26, in line with the $1.17 estimate because upstream's torchvision shim was not on the runner's import path; fixed and re-verified before relaunch. <b>Local arms</b> cost electricity only: TripoSR ≈ 1 min and SPAR3D ≈ 6 min per model on the 4070 including weight loads. <b>Hi3D</b> charges 65 credits per v3.0 Quality generation and took roughly 8–10 minutes per model in the web app; its API needs a separate paid resource package (submit-task returned code 30010000, insufficient balance).</p>")

    # ---------------------------------------------------------------- method notes
    w("<h2>5. Method notes, fixes made during the run, and caveats</h2><ul class='small'>")
    w("<li><b>Entrypoints.</b> The pinned Hunyuan and TRELLIS images shipped entrypoints that could not have produced a mesh (a Gradio server; an example script with a hard-coded input). Replaced with one-shot runners before any paid run; TRELLIS was not run because its pipeline loads two gated Hugging Face repos (DINOv3, RMBG-2.0) the lab token could not read at run time.</li>")
    w("<li><b>mesh_qa.</b> Textured exports duplicate vertices at UV seams; the first QA pass counted each UV island as a body (SPAR3D gryphon: 433 bodies). Vertices are now welded by position before topology checks. Every arm that emits UVs was affected.</li>")
    w("<li><b>mesh_compare.</b> The first alignment tried only 10 single-axis seed rotations and settled in a wrong basin for several meshes (Hunyuan gryphon read 0.51; it is 0.15). The 24-orientation screen fixed it. Treat any chamfer quoted before this fix as invalid.</li>")
    w("<li><b>Orientation.</b> Generated meshes come back in the input camera's frame, not a canonical one. Renders apply per-arm conventions (TripoSR −Y up with 90° yaw; SPAR3D warrior and ranger yawed 180°) so that “front” means “as seen from the input camera”. Tilted TripoSR figures reflect the model, not the renderer.</li>")
    w("<li><b>Hi3D settings.</b> Web-app “Geometry + Stylized Texture” is not necessarily the API's default PBR path; the five Hi3D models in this report share the web-app setting. Gryphon, explorer and paladin were generated during this report's build; warrior and ranger reuse the 2026-10-09 FusionAI outputs.</li>")
    w("<li><b>Not yet done.</b> Human scoring against RUBRIC-3D-RECON (C01), slicer import gate (C02), cost reconciliation against the RunPod invoice (C03 is currently per-second estimates from the catalog rate), TRELLIS.2 arm, Meshy arm.</li>")
    w("</ul>")
    w("<h2>6. What the measured half says so far</h2><ul>")
    w("<li><b>Hunyuan3D 2.1 on a rented A100 is the strongest geometry per dollar:</b> second on every GT subject, watertight 40k-face PBR meshes that are usable as-is, about $0.09 and 3 minutes per model once the pod is warm, scriptable end to end, and deterministic for a fixed seed. Its failure modes are seed variance and occasional invented geometry (the ranger's ground plane).</li>")
    w("<li><b>SPAR3D is a credible free baseline</b> (watertight, textured, 0.17 on the gryphon) but degrades on the two rendered figures; <b>TripoSR</b> is fast but untextured and loses fine structure.</li>")
    w("<li><b>Hi3D is the fidelity ceiling in this set:</b> best measured geometry on every GT subject (roughly half Hunyuan's chamfer on the gryphon and paladin, a quarter lower on the explorer), 2M-triangle watertight single-body meshes, and the most faithful textures by eye. The price is 65 credits and about 10 minutes per model, a 47–61 MB mesh that needs decimation before any downstream use, and a web-only flow unless an API resource package is bought.</li>")
    w("<li><b>Infrastructure overhead dominated the first session</b> (two latent entrypoint bugs, one import-path bug, one line-ending bug), which is exactly the confound EXP-0017 was designed to separate from model quality. The second session was clean.</li>")
    w("</ul>")
    w(f"<p class='small muted'>Generated by scripts/build_exp0017_report.py on {today}. Source records: experiments/EXP-0017-hosted-vs-rented-gpu-3d-benchmark/runs/, benchmarks/BM-0002-hosted-vs-rented-3d/benchmark.json. Raw meshes and renders are kept outside git under .vol/.</p>")
    w("</body></html>")

    out_html.write_text("\n".join(H), encoding="utf-8")
    print("wrote", out_html)
    if args.no_pdf:
        return 0
    cmd = [CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={out_pdf}", out_html.as_uri()]
    subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    print("wrote", out_pdf, out_pdf.stat().st_size, "bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
