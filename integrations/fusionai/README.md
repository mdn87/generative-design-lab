# FusionAI Integration

FusionAI can contribute one run's source evidence to a lab experiment.

Useful source artifacts may include:

- original prompt or sketch
- `intent.json`
- concept prompt and optional concept image
- candidate specifications
- ranking rationale
- selected specification
- replay result
- viewport capture
- failure analysis and lessons
- source commit and artifact hashes

The lab stores a normalized run record plus an immutable evidence packet. It may evaluate production utility independently, but it does not rewrite FusionAI's native result.

The first adapter should be an explicit import command, not live synchronization.
