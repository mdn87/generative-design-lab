# Knowledge Base

This layer stores durable conclusions derived from experiments and verified external research.

- `models/` - Observed capabilities, constraints, versions, licensing implications, and tested behavior.
- `tools/` - Interfaces, nodes, utilities, infrastructure, and operational conclusions.
- `workflows/` - Repeatable multi-step processes that may implement one or more techniques.
- `failure-modes/` - Symptoms, likely causes, detection methods, mitigations, and evidence.
- `decisions/` - Architectural and methodological decisions with rationale.

External candidates do not begin here:

```text
resources/ -> research/ -> experiments/ -> knowledge/
```

A vendor page creates a dated resource fact. A Reddit post creates a community signal. A controlled run creates evidence. Only a stable conclusion belongs in this knowledge layer.

Do not store a canonical prompt library here. Link to experiment runs when a prompt illustrates a finding.

Suggested page metadata:

```yaml
---
title: Example
narrative_type: model-note | tool-note | workflow | failure-mode | decision
status: observed | tested | provisional | stable | needs-verification
applies_to: []
evidence: []
last_verified: 2026-08-22
---
```
