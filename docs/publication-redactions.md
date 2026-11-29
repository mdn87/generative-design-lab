# Publication redactions

This repository was prepared for public release on 2026-11-28. The lab's rule
is that evidence is never rewritten to change a result. The edits below remove
account detail, machine detail and third-party material. No measurement,
verdict or conclusion was changed.

The public repository starts from a single commit. The earlier commit
history, the pull requests and the unedited files are kept in a private
archive repository, so links to earlier commits point there and do not
open for other readers.

## Values replaced in place

| What | Replaced with | Where |
| --- | --- | --- |
| Hugging Face user name | `redacted-hf-user` | EXP-0017 run records and manifests, `infra/runpod/` |
| Two RunPod pod identifiers | `REDACTED-POD-1`, `REDACTED-POD-2` | EXP-0017 run records, notes and HTML report, `scripts/build_exp0017_report.py` |
| 17 agent session and thread identifiers | `sha256:` followed by the SHA-256 of the identifier | EXP-0018 session records, EXP-0021 receipts, EXP-0025 review receipts |
| Two account-usage log lines | a `rate_limit_event` line that says it was redacted | EXP-0018 `RUN-0018-002` session records |
| One local network address | `http://redacted-lan-host/health` | EXP-0018 `assets/host-readiness-20261013.json` |
| The Windows user-name folder in local paths | a folder named `user` | EXP-0018 run records, EXP-0025 review receipts |
| The machine-name field, which held the Windows user name | `redacted-machine-name` | EXP-0018 `assets/host-readiness-20261013.json`, run records and capability audits |

## Wording removed

- Statements about how runs were billed. The records still say that no
  per-run bill was available.
- Hosted-service credit balances, free-tier status and download-quota counts.
  The price per generation is kept.
- Notes that account credit was loaded or that API keys were staged.

## Files left out

- Three input images derived from Hero Forge models
  (`benchmark-subject.png`, `explorer-render.png`, `paladin-render.png`) and
  the PDF copy of the EXP-0017 report, which embeds them. No right to
  redistribute them is recorded. Their asset entries are marked `redacted`
  and keep the original hashes.
- Eight of the ten files copied from a private repository under EXP-0018
  `assets/windows-preflight-20261013/pinned-source/`. The two specification
  files that the test suite reads are kept. `import-receipt.json` still lists
  all of the original files with their hashes.
- One launcher script for a private tool, and its README section.

## Benchmark retired

`BM-0002` required its frozen reference image to be committed. With that image
left out, the benchmark is marked `retired`. Its results in EXP-0017 stand.

## Recorded hashes

Run and evidence records pin the SHA-256, and sometimes the byte size, of the
files they cite. Where an edited file was pinned, the recorded hash and size
were updated to the published bytes. Hashes of files that were left out are
unchanged, so they still identify the original files.

## Keeping new records publishable

Everything committed here is public, including run logs written by agents.
`python scripts/validate_repo.py` fails when a file that is tracked, or that is
new and not ignored, contains one of the forms below. CI runs it on every push
and pull request.

| Rule | What it catches | What to do |
| --- | --- | --- |
| user name in a path | A Windows, macOS or Linux home folder, or an agent project-folder name, that holds a name other than `user` | Replace the name with `user` |
| session identifier | A raw identifier under `session_id`, `parent_id`, `thread_id` or `native_session_id` | Replace it with `sha256:` followed by its SHA-256 |
| private network address | An address in the 10.x, 172.16 to 172.31 or 192.168 ranges | Replace the host with a placeholder |
| personal mail address | An address at a consumer mail provider | Remove it or use a no-reply address |
| account usage state | A rate-limit event line in a session log that is not marked redacted | Replace the line with a redacted event |
| secret-shaped value | Common API-token prefixes and private-key blocks | Remove it and rotate the credential |

A finding gives the rule and a line number and never repeats the matched text,
because CI logs are public too.

The check cannot recognise everything. Keep these out by hand:

- user names and resource identifiers on outside services;
- credit balances, quota counts and wording about how runs were billed;
- files copied from private repositories;
- third-party images with no recorded right to redistribute them.

For names the patterns cannot know, list one literal per line in
`.vol/publication-denylist.txt`. That folder is ignored, so the list stays on
your machine. When the file exists the validator also rejects those literals.

After editing a file that another record pins by hash, update the recorded
`sha256` and byte size, then run `python scripts/build_index.py` and the
validator.
