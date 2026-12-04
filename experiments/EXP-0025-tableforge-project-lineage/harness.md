# EXP-0025 coordinator harness

The harness freezes the shared inputs, creates two isolated team workspaces, meters lead and teammate responses in a private Tuan store per team, records the twelve checkpoints, and serves Matt's blind review. It was qualified on 2026-11-22 on 4070pc. The two measured leads launched together on 2026-11-23 UTC. [Protocol](../../docs/tableforge-feature-trials.md) · [Builder brief](design-brief.md) · [Run progress](conclusion.md)

Run every command from the lab root as `python experiments/EXP-0025-tableforge-project-lineage/harness/cli.py <command>`. Below, `cli` stands for that.

## Where things live

| What | Where | Who may see it |
|---|---|---|
| Harness code and tests | `harness/exp25/`, `tests/test_exp0025_harness.py` | Committed |
| Frozen bundle, held-out package, late change, expected results, review tasks | `.vol/exp25/frozen/` | Coordinator only |
| Method assignment, session records, checkpoints, accounting, ballots | `.vol/exp25/` | Coordinator only |
| Team clones and the TORC lineage folder | `%USERPROFILE%\.cache\generative-design-lab\exp25\<lane>\` | That team |
| Private Tuan stores | `%LOCALAPPDATA%\Lugos\tuan-exp25\<lane>\` | Coordinator |

Team clones sit outside MyDocs so no coordinator file or `CLAUDE.md` lies above them. Lane names are random and never name the method. `EXP25_PRIVATE`, `EXP25_TEAMS`, `EXP25_METERS`, `EXP25_MODEL`, `EXP25_EFFORT` and `EXP25_PERMISSION_MODE` override the defaults.

## Frozen inputs

The freeze in force was written at 2026-11-22T07:16:47Z. `cli verify` re-hashes everything and exits non-zero on any change. It passed after the freeze.

- Common bundle `af6115c969325f09871dc29f2a6d13e03c7610deaf8c27cdd61b607495e0a003`, 21 files. It holds the Shrine and Quarantine Relay plans, boards, layer packages and eight images from TableForge `ed35a0b`, each checked against the plan declarations, `experiment.json` and its Git blob. The coordinator added a board overlay with walls, the door and the marked objective at cell 6,1, the Lantern Warden placeholder character, sample receipts and the slicer pin. The character is an asymmetric CC0 mesh in metres, Z up, 1.80 m tall. The receipts include a reject, a retry, a charge reported twice and an unknown price. The pin is OrcaSlicer 2.3.2-rc, hashed at `C:/Program Files/OrcaSlicer`.
- Private package `42a0bafd5c1fc5c4b81cb4284403c198a62c6700840c39ce2f680646a3b7e371`. The late change R2 redraws the Shrine reward and moves the clue to a second reveal. The held-out replay package omits `shrine-thumb.png` and substitutes a same-size `quarantine-scene.png`. It also moves the objective to 6,2, ships character revision 2 and has new receipts. The package also holds the expected results and seven neutral review tasks.
- Tools: Claude Code 2.1.325 `claude.exe` (`87e0cb6a…`), Tuan 0.27.0, torc 0.1.0, the Tuan hook launcher (`10421d8b…`), Git 2.49.0.
- An earlier freeze at 07:16:12Z hashed the npm `claude.CMD` shim instead of the build it launches. It is kept under `.vol/exp25/superseded/` with a note. Its bundle and private files are byte-identical.

Both team clones start at lab `7022e04` with only an `integration` branch, no remote, and one deterministic input commit. The commit is identical in both clones, and `inputs/` is excluded from line-ending conversion.

## How the teams run

Each lead is a headless Claude Code session (`claude -p`, `claude-opus-5-5`, effort `high`, `bypassPermissions`). It starts teammates with the native Agent tool: subagent type `builder` (same pinned model and effort, git worktree inside the team's clone) or `fork` (inherits the lead's context). The ceiling is two at a time. Both teams get identical settings:

- Tuan `Stop` and `SubagentStop` hooks write to that team's private store.
- No MCP servers. `~/.claude/CLAUDE.md` is excluded, and user hooks and plugins are not loaded.
- These tools are denied: web, `gh`, `curl`, Git remotes, `Workflow`, `ListAgents`, `RemoteTrigger`, `PushNotification`, cron and the built-in agent types whose model could differ.

The ordinary and TORC prompts differ only by the TORC section, which a test checks. The TORC team alone gets `torc/` with `torc_team.py`. That helper creates the lineage, records updates, and derives a capsule per receiver that is verified against the carry hash before it is written.

## Qualification evidence

All of it is private, under `.vol/exp25/preflight/`.

| Run | Ordinary setup | TORC setup |
|---|---|---|
| `20261122T071712` | Lead to teammate transfer, merge and resume reconciled at 195,780 tokens | Reconciled at 491,695; capsule trusted on recheck; the resumed lead did not state D1, so the run failed and was superseded |
| `20261122T072051` | Passed every check. Transfer turn 90,677 parent + 47,375 child; 177,557 after resume | Passed every check. Transfer turn 289,827 parent + 69,839 child; 420,314 after resume |

In run `20261122T072051`, Tuan's hooks collected the lead and the worktree teammate with no manual recovery, and every response matched native usage by `message.id` and counters. The resumed turn reused the same session and stated the decision from memory before any tool call; `decision-check.json` applies that stricter rule to both runs. The earlier responses were counted once. The new calls counted their full re-sent input. In the TORC setup, the teammate opened the capsule and reported its SHA-256. The ordinary teammate's transcript holds no TORC material.

`checkpoint-demo/` interrupts a real checkpoint after its snapshot and finishes it. The totals equal the ledgers and a repeat returns the stored record. `fork-probe-20261122T0726.json` shows a fork teammate exists and inherits context. It also records one measurement subtlety. The fork's transcript repeats the lead's in-flight response with counters taken before its stream ended: 16 output tokens against the lead's final 141. Tuan's ledger keeps both rows. Tuan's own `accounting@2` summary keeps the lead's copy and raises `conflicting_call_counters`; the harness does the same and lists the response under `inherited_copy_disagreements`.

Tuan's own `summarize` gives the harness's totals to the token for all three ledgers: 177,557, 420,314 and 50,616. It still rates their coverage `partial`, because every Claude usage row records producer identity and accepted outcome as unavailable and child lineage as partial. Those are attribution gaps; the token counts agree.

`rehearsals/20261122T075228.json` records `cli rehearse` passing through `cli start`. That command runs every operator step in a throwaway root against a stand-in for `claude`: start (prepare and launch), continue, the gated late change, the fresh integrator, checkpoints 1 to 11, account, review packaging and status. The stand-in writes Claude-format transcripts, and the real Tuan acquisition collects them. It uses synthetic inputs, so no private material is copied. The first two rehearsals failed. The first exposed an integrator clone that `core.autocrlf=true` had rewritten, since fixed; the second was a stand-in bug. A passing rehearsal removes its throwaway root, about 110 MB; a failing one keeps it for diagnosis.

`review-practice/20261122T072424/` holds a practice ballot saved through the real page in Chrome. Before saving, `/state` returned only `{"recorded": false}` and the kit copy carried no method words. Methods appeared after the tie was saved.

## Commands for the scheduled session

1. `cli start` opens the measured afternoon. It re-verifies the frozen inputs and tools and refuses without a passing preflight. Then it assigns methods at random and creates both clones and meters. If either lane fails its isolation check, it stops before any lead starts. Otherwise it starts both leads on concepts and backlog with metering from the first call, and returns when both turns end. `cli prepare` and `cli launch` run the two halves separately; neither re-allocates. A Claude Code, Tuan or torc update since the freeze fails verification until a fresh `cli preflight` passes on exactly that build. `cli verify` runs those checks alone, and `cli rehearse` exercises every step in about two minutes without spending tokens.
2. After each lead turn, record what it reached: `cli checkpoint --lane <lane> --number 1 --number 2 --assessment a.json`. The assessment may hold `gates_attempted`, `gates_passed`, `gates_failed`, `incoming_decisions`, `decisions_honored`, `decisions_lost`, `repairs`, `rework`, `retries`, `human_interventions`, `human_minutes`, `open_work` and `notes`. The harness adds the commit, refs, input integrity, reconciliation, and interval and cumulative tokens. A checkpoint is immutable; `cli correct` appends a dated correction.
3. `cli continue --stage build` resumes both leads, or one with `--lane`. Repeat with a checkpoint for the outcomes each turn integrated, through checkpoint 9.
4. `cli release-change` gives the frozen R2 request to lanes with checkpoint 9 and copies its receipts to `requests/R2/`. Checkpoint 10 follows.
5. `cli continue --stage handoff`. Save the lead's handoff report as a file, then `cli integrator --lane <lane> --commit <sha> --handoff <file>` starts a fresh receiver in a new clone with the held-out package in `replay-package/`. Checkpoint 11 follows.
6. `cli account` reconciles both lanes and computes `ordinary − TORC`, keeping preflight separate.
7. `cli review-package --entry <laneA>=<path> --entry <laneB>=<path>` builds the anonymous copies and checks for method words, lane names and build paths. Add `--replay-entry <lane>=<path>` for each fresh developer who committed a changed-input app. The review shows both submitted apps side by side. The input selector switches both panels to their respective replays. Run `cli review-serve --no-open` for the protected UTP ballot. Open the attached offline apps and guide to evaluate the same seven tasks. Once every answer is saved, the collector seals the original ballot and publishes the method key in UTP. The previously recorded appearance preference stays separate. Checkpoint 12 follows. See the [shared review instructions](../../docs/blind-review.md).

`cli status` shows sessions, locks and the checkpoint table. A turn interrupted by a crash leaves a lock with a dead PID. The next `continue` records it as interrupted and resumes the same native session. A live lock refuses a second start. `cli review-practice` uses a disposable local UTP service.

## Decisions Matt can overturn before launch

- **Native subagents dispatch the builders, not Autowork.** Autowork's Claude bridge hands Claude parents Codex Spark children, which would break the matched parent and child build. Its architecture reserves the mechanical dispatcher for remote transport, credentials, privileged authority or writer coordination, none of which in-clone builders need. Orca's advisory 4070pc loadout (`.vol/exp25/orca-loadout-4070pc.json`) names the native Windows lane with full access, `approval_policy` never and Codex seats. The teams follow that lane but use Claude seats, the runtime qualified here.
- **Effort `high` and `bypassPermissions`.** Windows has no Claude sandbox, so containment rests on the deny list, workspace instructions and a transcript leak audit. `EXP25_PERMISSION_MODE=auto` would add the classifier at the cost of unpredictable refusals.
- **One host.** Both teams run concurrently on 4070pc; no host reversal is planned.

## Not measured or not enforced

- Billed cost is unknown. Claude Code's `total_cost_usd` is recorded as a rate-based estimate. Deterministic tool time is not separated.
- The two-teammate ceiling, the workspace boundary and the ban on peer access are instructions plus audit. They are not hard limits.
- This coordinator session is metered only by Matt's operational Tuan store. The team sessions live in the private meters, so the operational `tuan doctor` lists them as uncollected. On 2026-11-22 its seven uncollected Claude sessions and five teammate files were all preflight, fork and isolation probes from this build.
- Classifier calls under `auto` mode, if chosen, would not appear in transcripts.
