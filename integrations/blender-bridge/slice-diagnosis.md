# Diagnose a floating-region warning on the EXP-0028 gryphon

The reduced gryphon has a 55.300 mm span on Y and a 40.316 mm build height on Z. OrcaSlicer reports floating regions for the object as a whole. The first two reconstructed islands appear on the 0.3 mm section plane, printed at Z 0.4 mm. They cover 12.236 and 1.890 mm² and lie 7.074 and 0.942 mm from the previous printable section. Independent sections of the STL contain both islands. Enabling supports deposited material under both. Orca skips this warning check whenever supports are enabled, so the G-code provides the evidence for actual support.

The open surfaces raised a second question. On the same machine, repeating the same support-off slice of the same 3MF sometimes changed a printable contour. At Z 21.4 mm, one run deposited 2.448 mm of model centerline within a 0.849 mm² patch. The other deposited none. A watertight control built from that cross section reproduced the expected patch. Closing only the two nearby seams added two triangles and had no repeatable effect in four matched trials per condition. The local cause of the inconsistent contour remains unresolved.

## Operating decision

Use the scripted Blender recipe for this gryphon repair. Both routes reached the same canonical geometry on their second attempt. Hole filling left 10,789 boundary edges on the scripted arm. A 0.2 mm voxel remesh followed by decimation produced 100,000 triangles, zero boundary edges and a 55.261 mm longest axis. The mean silhouette overlap with the unrepaired gryphon was 99.23% across four fixed cameras. Fresh Blender replay matched all four times.

| Execution order | Scripted recipe | Typed bridge |
| --- | ---: | ---: |
| Recipe first | 66.9 s | 115.8 s |
| Bridge first | 66.0 s | 95.2 s |

The repaired file yielded 200 model-extruding layers. Supports were still warranted at the original orientation. Independent supported re-slices showed no outline change large enough to hold a 0.4 mm diameter disk. The mesh contains a 12-face closed shell less than 0.1 mm across, fully inside its larger shell. All results are digital. No new human verdict or physical print was recorded.

The bridge took the same number of iterations and required more verified time in both orders. That closes this repair pilot for this job. The earlier human decision authorizing job-local bridge inspection on disposable scenes remains in the EXP-0028 record.

## Reproduce the measurements

Use the Blender integration's Python environment and the pinned workstation programs. Each output argument names a fresh directory or file. The public receipt identifies the source packet, references, profiles, witnesses and measured repair trials. Raw STL, 3MF, G-code and per-layer coordinates stay in the private evidence store. [Validation record](slice-validation.json)

```bash
python scripts/gryphon_orca_probe.py BASELINE DIAG
python scripts/gryphon_mesh_sections.py BASELINE/figure.stl CACHE_JSON --out SECTIONS
python scripts/gryphon_toolpaths.py DIAG/off/plate_1.gcode PATHS_OFF
python scripts/gryphon_toolpaths.py DIAG/on/plate_1.gcode PATHS_ON --control-gcode DIAG/off/plate_1.gcode
```

Here `BASELINE` is a verified Blender workflow arm containing `figure.stl` and its frozen profiles. The Orca probe first imports that STL, then reopens the same placed model in fresh processes with support off and on. Both arms retain the native slice cache, full G-code, effective settings, logs and exported 3MF. Pass the native cache's actual `slice_z` planes to the mesh probe, including the terminal slice where Orca wrote no model extrusion. The cache path is in `result.json` under `inputs.off.cache_file`.

```bash
python scripts/gryphon_contour_check.py --stl BASELINE/figure.stl --placement DIAG/off/placement.3mf --native CACHE_JSON --sections SECTIONS/sections.json.gz --floating DIAG/result.json --wall-mm 0.4 --out contour-check.json
python scripts/gryphon_repair_trial.py BASELINE DIAG/off/placement.3mf PAIR_1 --order recipe-first
python scripts/gryphon_repair_trial.py BASELINE DIAG/off/placement.3mf PAIR_2 --order bridge-first
python scripts/blender_workflow.py verify PAIR_1/1-recipe
```

The contour check measures geometric overlap and records the distance from each inferred join to a native contour. Endpoints are paired by minimum total distance within each directed, unbranched section. This reconstructs a two-dimensional reference and leaves the original STL intact. The 0.4 mm width is the frozen nominal outer-wall width. The native G-code can vary bead widths.

The two repair routes start each candidate from the original STL. Both get the same ordered edit choices, budget, numerical feedback, cameras and independent checks. The comparison records closed topology, size, triangle count, alpha-mask silhouette overlap, supported and unsupported slices, repeated supported contours, and fresh-process replay. A timeout, incomplete verification or failed candidate retains its artifacts. Timing includes verification on this workstation.
