# Reviewing a frozen study

Start the review from the lab checkout with a connected UTP client. These commands work on Windows and macOS. Use `python3` where your Python 3 interpreter has that name.

| Study | Command | What the reviewer records |
| --- | --- | --- |
| First submissions | `python experiments/EXP-0022-remaining-handoff-screen/serve_review.py REVIEW CONTROL` | One choice per pair, an optional retest flag and a reason |
| Films | `python experiments/EXP-0024-independent-video-workflows/serve_review.py REVIEW CONTROL` | Film preference, usability of each submission and which approach to repeat |
| Kits | `python experiments/EXP-0025-tableforge-project-lineage/harness/cli.py review-serve --dir PACKAGE --no-open` | Each technical task for both kits, fitness, interventions and overall preference |

Use the anonymous review directory for `REVIEW` and its separate private records directory for `CONTROL`. A kit `PACKAGE` contains `public/` and `private/`. The kit team’s offline apps and replays are downloadable from the ballot. The frozen field release also includes its illustrated guide.

The command prints the protected review URL and waits for the answers. Add `--once` to print one status and exit. Run the same command again to collect the result. A partially answered study stays open. The first saved choice for each question is final. The source validator must accept the whole ballot before the collector writes `human-review.json` and releases the available method key through UTP. Keep the private directory with the frozen package when moving it.

An existing ballot reopens locally. For a known completed field study whose private copy is elsewhere, the command returns `archived` with its SHA-256. To restore the original bytes, use `--restore-ballot PATH`. The collector checks the digest, freeze and original ballot fields before saving. An appearance-only observation remains separate from a kit’s technical ballot.

For a rehearsal, `review-practice` starts a disposable loopback UTP service. The automated service check uses synthetic submissions and its own registry. Set `UTP_LAB_CLI` to the built UTP `dist/src/cli/main.js` and run `python -m unittest discover -s tests -p test_utp_service_ballots.py`.
