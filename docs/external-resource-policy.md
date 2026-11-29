# External Resource Policy

## Purpose

The resource catalog keeps external tools discoverable without allowing vendor claims or community popularity to become lab conclusions.

## What is bundled

The repository bundles metadata, dated research notes, links, risk statements, schemas, and style contracts. Third-party packages, model weights, executable installers, reference screenshots, and paid assets are not copied into the seed.

This avoids four problems:

1. stale vendored copies
2. accidental redistribution
3. hidden license conflicts
4. treating installation as evaluation

## Source hierarchy

Use sources in this order for factual fields:

1. official documentation, repository, model card, or license
2. primary research paper
3. direct testing captured as an experiment
4. community reports as discovery signals only

A community report may contradict an official capability claim, but it remains an observation until reproduced.

## License classifications

Do not collapse these categories:

- permissive open-source code
- copyleft open-source code
- open-weight or source-available models under community terms
- dual or mixed licensing
- proprietary hosted services
- commercial desktop software

For each candidate, separately consider code, model weights, included assets, generated-output rights, input-data handling, and downstream redistribution.

## Verification

Recheck a resource before payment, installation, benchmark use, or production adoption when:

- the last check is stale
- a major version changed
- price or access matters to the decision
- a model license or output-rights claim is material
- the candidate is a new or weakly established vendor

`ShapeCast` remains a watchlist item until its model provenance, installer behavior, hardware requirements, update policy, telemetry, and output-rights terms are independently verified.
