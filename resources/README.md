# External Resource Catalog

This directory tracks external systems that may support design experiments. It does not vendor third-party code, model weights, screenshots, or paid assets.

Each resource has a stable `RES-####` record containing:

- what role it could play
- how it is delivered
- whether it runs locally or through a service
- license and output-rights concerns
- official links and dated verification state
- candidate experiments and known risks

## Resource state

```text
intake -> watchlist -> planned-test -> testing -> tested -> adopted
                                      |             |
                                      v             v
                                   rejected       retired
```

`watchlist` means interesting but not yet selected for a controlled test. `planned-test` means a concrete experiment should use it. Neither status is an endorsement.

## Evidence boundary

```text
resources/   External candidates and dated facts
research/    Community claims, comparisons, and discovery notes
experiments/ What happened under controlled conditions
knowledge/   Durable conclusions promoted from evidence
```

A Reddit recommendation can create an intake or watchlist item. It cannot by itself promote a resource to `tested` or `adopted`.

## Adding a resource

Use `templates/external-resource.template.json` or:

```bash
python scripts/new_resource.py "Resource name" \
  --category generative-image \
  --type hosted-service \
  --url https://example.com/
```

Run `make check` after editing. The generated `CATALOG.md` is rebuilt by `make index`.
