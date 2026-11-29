# Derived PNG metadata breaks byte reproducibility

## Symptom

Two executions produce visually identical derived PNGs with the same dimensions and byte sizes, but their SHA-256 hashes differ.

## Detection

Run the derivation twice and hash every output after each complete execution. If primary inputs remain unchanged while only derived PNG hashes move, inspect ancillary PNG metadata such as creation and modification time chunks before assuming pixel nondeterminism.

## Likely cause

Image-processing tools may copy or add time and profile metadata when writing PNGs. The pixel raster can be stable while the encoded file bytes change.

## Mitigation

- Strip nonessential metadata from derived review images.
- Hash outputs only after the producing process exits successfully.
- Execute the complete derivation twice and require byte-identical outputs before recording canonical hashes.
- Keep primary evidence immutable and distinguish derivation failures from source mutations.

## Counterexample

Metadata stripping is inappropriate when profiles or provenance fields are required delivery evidence. In that case, normalize required metadata to explicit values and document the encoding contract.

## Evidence

- `EXP-0010`
- `RUN-0010-001`
- `experiments/EXP-0010-fixed-geometry-product-lighting-material-variant/runs/RUN-0010-001/native/build_comparison.py`
- `experiments/EXP-0010-fixed-geometry-product-lighting-material-variant/runs/RUN-0010-001/output/comparison-manifest.json`
