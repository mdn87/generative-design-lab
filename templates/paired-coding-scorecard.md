# Blind scorecard for a paired coding test

Make one copy per reviewer. Record the brief, input version, task and expected behavior before seeing either method or its cost. Use the same input and acceptance check for both kits at both stages. If the input changes, start a new row for that case.

| Task and input | A · first attempt | A · final delivery | B · first attempt | B · final delivery |
| --- | --- | --- | --- | --- |
| [Task, input ID and expected behavior] | [Grade + evidence] | [Grade + evidence] | [Grade + evidence] | [Grade + evidence] |

For a continuation, include a row for a previously passing behavior that the new task exercises. Cite the prior reference and the new evidence in each stage. Record an existing defect at the start so a later fix can be scored as a repair.

Use **Pass**, **Fail**, or **Unclear** for each cell and cite the exact artifact, command result or observation. The **first attempt** is the first recorded execution of that check before any repair. The **final delivery** is the result at the agreed stopping point, including any repair and retest.

- A correct refusal of deliberately bad input can pass the integrity check. Record a later build crash against the build check. Mark a downstream task **Unclear** if the crash prevented anyone from testing it.
- Keep the original failing artifact or error log. If a repair succeeds, link its new artifact in the final column. A failure still present at the stopping point stays a failure. If there was no repair and the same evidence applies, cite it in both columns.
- Record the visual preference and technical fitness separately after reviewing both kits. Keep each reviewer’s grades and the human owner’s judgment attributable to their authors.

## Coordinator accounting after blind judging

For a continuation, keep a private record of each predecessor commit, its own handoff, and what the new worker actually opened. For TORC, also record the original lineage ID, starting revision and payload hash, verified projection record, capsule digest read by the worker, and the ending revision with its verified ancestry. The coordinator can publish this record after blind judging. Start both meters before either worker reads the prior materials.

Capture cumulative Tuan usage and response IDs at the first scored attempt, even if it crashes before producing a deliverable, and again at final delivery. Use the same scope for both lanes. The difference is the spend between those boundaries. If other work ran concurrently, attribute repair tokens only where the receipts support it. Keep shared coordination separate and count each response once. Mark a missing boundary as unknown.

| Lane | Team tokens at first scored attempt | Additional team tokens through final delivery | Final team tokens | Allocated shared tokens | Total tokens |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | | | | | |
| B | | | | | |
