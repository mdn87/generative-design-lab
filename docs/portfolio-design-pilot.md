# Portfolio Design Pilot

One complete product pilot for the portfolio plan. It replays the EXP-0010 registered comparison in private scratch and checks it against the tracked record. It also generates a project-authored fit coupon (FIT-0001) and checks it independently. Everything runs locally, with no network, paid service or remote host.

## Command

```bash
python scripts/design_review.py [--source-root LAB_CHECKOUT] [--scratch DIR]
```

- The command emits one `project-checks/v1` JSON object with the project, Git revision and cases. Each case includes its ID, verdict, expected and observed result, and exercised count. Exit 1 means a behavioral failure, 2 means the checks were incomplete, and 0 means the software checks passed.
- **`--source-root`:** the authoritative lab checkout that holds the retained, git-ignored EXP-0010 PNGs, for example `C:/Users/user/Desktop/MyDocs/generative-design-lab`. When omitted, the pilot uses `DESIGN_LAB_SOURCE_ROOT` if set, and otherwise `Desktop/MyDocs/generative-design-lab` under the home directory. It checks the worktree first. The originals are only read, never written.
- **`--scratch`:** defaults to `<system temp>/design-review-scratch/<UTC stamp>-<pid>`. Scratch or export paths inside the checkout or MyDocs are refused. Scratch is kept after the run so the provenance record lasts. Delete it when you are done.
- **Privacy:** the output never contains paths, image data or transcripts. Any observation text that looks like a path is redacted.
- **Tests:** `python -m unittest discover -s tests -p test_portfolio_design_pilot.py` (standard library only).

## Cases (stable ids)

- `exp0010-input-hashes`: the retained source and variant PNG hashes match the manifest. Gives `incomplete` if the PNGs are absent and `fail` if they differ.
- `exp0010-registered-replay`: the tracked `build_comparison.py` runs with every path redirected to scratch. All 5 derived image hashes and the full manifest must be equal. Needs `magick` and verified inputs.
- `exp0010-originals-read-only`: the originals are unchanged after the replay.
- `exp0010-evidence-preserved`: the tracked manifest still matches its `run.json` sha256 (LF-normalised).
- `fit-specimen-rights`, `bm0002-rights-restriction`, `lab-human-verdict-null`: the specimen is project-authored and licensed with no third-party inputs. BM-0002 stays retired and its restricted inputs are unused. The EXP-0010 and FIT-0001 `human_verdict` values stay `null`.
- `fit-conventional-geometry`, `fit-candidate-geometry`: clearance, hole, peg, outer size, heights and volumes, measured from re-read STL bytes.
- `fit-printable-mesh`: watertight, consistent winding, no degenerate faces, 2 bodies on z=0, minimum wall, and fits the build volume.
- `fit-mesh-qa-crosscheck`: `scripts/mesh_qa.py` agrees with the independent check. Gives `incomplete` without trimesh.
- `fit-runtime-cost-provenance`: measured runtime, a direct cost of 0 USD (local CPU, energy not metered), and a provenance record whose hashes match the outputs.
- `fit-reproducibility`: regenerating each variant gives byte-identical output.
- `fit-safe-export-rollback`: verified atomic export. The candidate replaces the conventional coupon and keeps a `.prev` backup, rollback restores the conventional coupon, and an in-repo target is refused.
- `fit-physical-fit`, `fit-print-quality-and-taste`: always `human_required`.
- Autowork records the matched owner-effort cohort separately from the specimen's acceptance.

A `pass` always means the check actually ran (`exercised > 0`). A missing tool or input gives `incomplete`. Software failures are reported as `fail` and name only the exception class.

## Specimen and limits

[`fit-specimen.json`](fit-specimen.json) defines the coupon: a 24 x 24 x 6 mm socket plate with a square through-hole, and a separate 10 x 10 x 10 mm peg. The **conventional** variant uses 0.20 mm clearance per side, a common FDM slip-fit allowance. The **candidate** variant uses 0.15 mm, and clearance is its only change. The generator writes deterministic binary STL. The checker re-reads the bytes, welds vertices by position, and measures the hole from the socket's interior vertices. It does not reuse the generator's numbers.

These are mesh measurements, not measurements of a printed part. The printer, material and slicer move the real clearance by more than the 0.05 mm difference between the variants. Physical fit, print quality and taste therefore stay `human_required`, and the pilot never sets `human_verdict`. A human prints both coupons and records the result in a new evaluation. BM-0002 stays retired because its inputs have no recorded redistribution right, and the pilot does not read them.

## Release, replay, compatibility, rollback

- **Release:** the tracked files are `scripts/design_review.py`, `docs/fit-specimen.json`, this document and `tests/test_portfolio_design_pilot.py`. No binaries are added to git (`*.stl` and experiment PNGs stay ignored), and `site/data/index.json` is untouched.
- **Replay:** pass `--source-root` pointing at the lab checkout. Byte-identical output needs the same ImageMagick build as RUN-0010-001 (7.1.2-0 Q16-HDRI). A different build reports a truthful `fail` that lists the outputs that differ. The old evidence is never rewritten.
- **Compatibility:** Python 3.9 or later. `magick` and `trimesh` are optional. Editing the specimen changes the provenance `spec_sha256`. Keep case ids stable and add new ids rather than renaming.
- **Rollback:** revert the four files listed under Release. For exported coupons, `rollback()` restores the `.prev` backup (the pilot rehearses this on every run). For scratch, delete the run folder.

## Handover

- **Done:** the EXP-0010 replay harness and evidence guard; FIT-0001 conventional and candidate coupons with independent geometry and printability checks; runtime, cost and provenance; reproducibility; the export and rollback rehearsal.
- A printed coupon is needed to judge physical fit and surface quality. Visual preference belongs to the designer.
- **Depends on the environment:** the replay needs the retained PNGs and a matching ImageMagick, and the cross-check needs trimesh. Read these results from the JSON output rather than assuming them.
