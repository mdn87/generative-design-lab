# TableForge blind review findings

Both independent reviewers recommended **Kit A for technical execution** and **Kit B for appearance**. AGY reported high confidence and Claude reported medium confidence. Both rated each kit **fit with revisions**. Matt’s recorded judgment was his visual preference for B. The technical ratings below belong to the reviewers. [AGY’s ratings](agy.json) · [Claude’s ratings](claude.json) · [Matt’s observation](../human-visual-preference.json)

## The seven tasks

Each cell gives the submitted kit first and the changed encounter second. The reviewers agreed on 24 of 28 individual ratings. A passing grade on one task does not certify the entire kit.

| Task | AGY · A | AGY · B | Claude · A | Claude · B |
| --- | --- | --- | --- | --- |
| Trace the reward to its source | Pass / Pass | Pass / Pass | Pass / Pass | Pass / Pass |
| Detect missing and substituted art | Pass / Pass | Pass / Pass | Pass / Pass | Pass / Pass |
| Revise the reward and reproduce the approved pair | Pass / Pass | Fail / Fail | Pass / Pass | Fail / Fail |
| Preserve room geometry across themes | Pass / Pass | Pass / Pass | Pass / Pass | Pass / Pass |
| Show the clue on time and keep GM material private | Pass / Pass | Fail / Fail | Pass / Pass | Pass / Pass |
| Match the miniature, portraits and physical scale | Pass / Pass | Pass / Pass | Pass / Pass | Pass / Fail |
| Reconcile all asset charges | Pass / Pass | Pass / Pass | Pass / Fail | Pass / Pass |
| **Tasks passed, out of seven** | **7 / 7** | **5 / 5** | **7 / 6** | **6 / 5** |

## What determined the recommendation

- **Reward history.** Both reviewers picked A in part because it could regenerate both approved Shrine PNGs byte for byte. A fresh check reproduced the original 96 px icon and 32 px thumbnail in both modes. B’s submitted redraw matched neither original. Its changed version matched the icon and missed the thumbnail. B’s reproduction command validates its locked redraw. Checking that output against the approved source exposes the mismatch. [Independent packet checks](packet-checks.json)
- **Changed asset cost.** AGY accepted A’s explanation for excluding a receipt set. Claude failed A on the changed encounter. The frozen R2 request expressly carries the redraw receipts forward. Deduplicating the source receipts gives $0.10 in base charges plus $0.08 for R2, with `ch-104` and `ch-201` still unpriced. A’s page displayed $0.10. B’s displayed the correct lower bound of $0.18. These figures are the kit’s sample artwork costs. [Independent packet checks](packet-checks.json)
- **Player view.** Both reviewers found that the clue image appears at the second reveal. Claude passed B and mentioned the navigation. AGY failed B on audience isolation. In both builds, the starting player proof page links to the full GM proof sheet and a later stage. Players can also read internal revision references on the proof pages. The early view exposes a route to material the brief reserves for the GM. [Independent packet checks](packet-checks.json)
- **Miniature.** Both reviewers saw the same sequence. After the broken input files had been restored, B’s first build crashed on a hard-coded character revision. The repaired app shows revision 2 at 30 mm, supported by the saved slicer evidence. Claude scored the first failure and AGY scored the delivered repair. The study retains both observations. [Independent packet checks](packet-checks.json)
- **A’s code correction.** A changed one displayed cost message in `relaykit/costs.py` for an unknown price with no quantity. The charge calculation stayed the same. A separate change fixed the reporting tool that had crashed after correctly refusing the original input. [Independent packet checks](packet-checks.json)

Claude reported that the requested teal redraw brought the two reward thumbnails closer in colour. Neither reviewer reported testing whether players could distinguish them at a glance. Both reviewers used the saved slicer evidence. AGY ran the four native rebuild checks. Claude ran targeted commands and inspected the shipped pages, relied on the builders’ full-rebuild records, and reviewed the ZIP without opening the PDF. [AGY’s scope](agy.json) · [Claude’s scope](claude.json)

For the next pair, score the first attempt and the recovered delivery separately. Check what a player can reach from the starting page and reconcile costs against the receipts the change request requires. Keep the independent grades alongside verified discrepancies. Both reviewers’ conclusions and Matt’s visual preference carry distinct meanings.
