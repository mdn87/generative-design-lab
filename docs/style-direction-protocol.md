# Style Direction Protocol

## Why directions are records

A direction must survive beyond a single prompt and remain comparable across image models, coding agents, and conventional design work. The record therefore captures a visual system, not a copied implementation.

## Fixed and changeable layers

Every direction declares both:

```text
fixed
  information hierarchy
  content zones
  crop and focal relationships
  required type-safe areas

changeable
  palette
  material and lighting treatment
  component surface language
  density, radius, border, shadow, and motion behavior
```

An experiment is invalid when a style reference silently changes the layout being tested.

## Reference capture

A minimum pack should contain:

- `full-view.png` for overall rhythm and hierarchy
- `components.png` for repeated surface and control patterns
- `typography.png` for scale, density, and contrast relationships
- `provenance.json` listing source URL, capture date, license or terms, and the specific property studied

Capture only what is needed. Do not treat a reference pack as permission to reproduce a branded product.

## EXP-0001 seed directions

The first experiment links four contrasting candidates:

- `SD-0001` Graphite Product UI
- `SD-0003` Retro Interface
- `SD-0004` AI Launch Motion
- `SD-0005` Enterprise Application

The source layout and zone map remain identical across directions. Final typography is reapplied conventionally.
