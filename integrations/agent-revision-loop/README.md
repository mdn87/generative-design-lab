# Agent Revision Loop

Draft contracts for agents that inspect, critique and revise their own work from visual and
structural evidence. First consumer: `EXP-0018`. Method reference: Kiln (`RES-0030`).

Two records:

- `session-capability-audit.contract.json` - completed once per harness, model and transport
  combination at session start. It establishes whether the model demonstrably receives images and
  by which route, what the harness exposes about compaction and model identity, and whether a
  fresh session can resume from the progress record. No critique from a session counts until its
  audit shows a verified image route.
- `visual-critique.contract.json` - one per capture review. It ties a specific source revision,
  capture and viewport state to findings, a failure class, one bounded proposed correction, and,
  from the second iteration on, a same-camera comparison with regressions listed.

`*.example.json` files are illustrative only. Their values are not measurements.

## Boundaries

- Both records are advisory. They never set `human_verdict`, promote a technique or advance a
  capability.
- The critique is self-review by the acting agent. Independent review stays on the
  `advisory-evaluator/` contract and is reconciled separately. Do not merge the two.
- The protocol is portable across models; the method of delivering an image to a given model is
  not. Record the route actually used, not the route the model is advertised to support.
- Execution systems keep their own records. A FusionAI replay result or a Kiln render receipt is
  referenced by path and hash, not copied into the critique.
- A durable progress record (plain Markdown in the run folder: goal, current revision ref, files
  changed, last validation and render results, unresolved errors, exact next action) accompanies
  every run. It is a convention, not a schema, until EXP-0018 shows which fields matter.

## Promotion path

These are drafts (`schema_version` `0.1.0-draft`) and are not registered with the validator. After
EXP-0018 shows which fields earn their place, promote them together with schemas, templates,
validator rules and tests, per the schema-change rule in `AGENTS.md`.

## Running the capability probes

`scripts/run_revision_audit.py` runs two fresh CLI sessions using the CLI's existing
login. It does not create keys, change global configuration, or edit CAD files.
Specify the requested model and effort explicitly; no fallback model is selected.
Pillow is required for synthetic image fixtures, and the selected CLI must be installed.

```bash
python scripts/run_revision_audit.py --harness codex --model gpt-6-astra --effort max --run-dir experiments/EXP-0018-agent-visual-revision-loop-kiln-comparison/runs/RUN-0018-NNN
python scripts/run_revision_audit.py --harness claude-code --model opus --effort high --run-dir experiments/EXP-0018-agent-visual-revision-loop-kiln-comparison/runs/RUN-0018-NNN
```

Choose a new, unused run directory for every attempt. The default timeout is 300
seconds per session. The runner preserves source copies, prompts, tool evidence,
stdout, stderr, process results, and the progress record. Its process exit alone
does not establish a passing audit; inspect the model's actual observations.

The local MCP probe is the equivalent image-returning tool permitted by the draft
contract. Its image contains a random four-digit code and shape; no answer appears
in tool text or PNG metadata. The file route uses a separate random image. Answer
keys stay outside the model's workspace and are read only during adjudication.
Check that the transcript used the claimed image reader and did not inspect keys.

Codex keeps its read-only sandbox. Invocation-scoped approval applies only to the
five named local probe tools. Its recovery probe reads exactly `PROGRESS.md`
through `probe_read_progress`; Claude uses its native `Read` tool. Record the route
that passed; success through MCP does not establish that shell reading works.

The result-size ladder stops at 128 KiB or the first visible truncation. Report the
largest tested size with all random markers visible and the first truncated size.
This brackets a limit; it does not measure an exact threshold or prove every byte
was available from marker observations alone. Keep raw usage objects, including
cache accounting. A CLI list-price cost estimate is not a billed charge.

The run artifacts are evidence for filling the draft capability-audit contract.
They remain advisory and do not resolve C01-C06 or justify a capability promotion.

## Equal parameter checks for both comparison arms

`scripts/check_revision_parameters.py` reads a hash-pinned family, its pinned
baseline spec, and a candidate. It checks declared family locks, the original
parameter values, and nominal printability bindings. The corrupted candidate
cannot redefine its own expected fin count. Exit 0 means these parameter checks
passed; exit 1 means a check failed; invalid inputs exit 2.

```bash
python scripts/check_revision_parameters.py --family FAMILY.json --family-sha256 FROZEN_HASH --baseline BASELINE.json --candidate REVISION.json
```

The report does not establish buildability, measured wall thickness, topology,
visual success, or printability of actual geometry. Give the identical check and
pinned inputs to both arms alongside FusionAI's native structural report.

Implementation references: [Codex non-interactive output](https://learn.chatgpt.com/docs/non-interactive-mode),
[Codex MCP configuration](https://learn.chatgpt.com/docs/config-file/config-reference),
and the [MCP stdio protocol](https://modelcontextprotocol.io/specification/2025-06-18/basic/transports).
