# Style Direction Packs

A style direction is a reusable, versioned visual contract. It is not a complete copied page and it is not a loose mood adjective.

Each `SD-####` folder separates:

- source systems and provenance
- visual traits and explicit exclusions
- fixed layout relationships
- changeable surface treatment
- token and motion guidance
- a minimal reference capture set
- experiments that use the direction

The pack may inform a raster generation experiment, a coded interface experiment, or both. The same source layout should be held fixed while style directions change.

Do not commit third-party screenshots without recording provenance and usage rights. A reference capture should identify the exact property being studied rather than treating a complete design as material to imitate.

Use `templates/style-direction.template.json` or:

```bash
python scripts/new_style_direction.py "Direction name" --resource RES-0001
```

The generated `CATALOG.md` is rebuilt by `make index`.
