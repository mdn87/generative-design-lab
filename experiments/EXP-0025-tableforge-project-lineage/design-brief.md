# Product brief for the TableForge artwork review kit

A game master preparing a physical tabletop session needs to know which artwork players may see, whether it still matches the board, and what it took to produce. A designer needs to revise that artwork and hand a usable package to someone else. Build a local, offline kit in Generative Design Lab that supports that entire job for Shrine Relay and Quarantine Relay. TableForge owns its source packages and game runtime. Work from copies and write new outputs in the lab.

Develop your own concepts, choose the approach and organize all six outcomes into a backlog. Keep enough of your design decisions, accepted asset versions and open work for another maintainer to finish or revise the kit. Choose your own implementation, sequence and presentation.

| What the user needs | Evidence the kit should provide |
|---|---|
| Inspect both encounters' artwork in one GM proof sheet | For each scene (256 × 144), public thumbnail (64 × 64), reward (96 × 96) and reward thumbnail (32 × 32), show its source, checksum, native size and audience. Respect `on-reveal` for scenes and `on-claim` for rewards. Identify missing or substituted files. |
| Edit a reward once and review both exports | Supply an editable master. Regenerate the icon and thumbnail, show the revision in the proof sheet, and let the designer reproduce a previously approved pair. The thumbnails should distinguish the rewards at actual size. |
| Compare two room themes | Place both on the supplied 8 × 6 layout. A GM can see whether a wall, door or marked objective moved by a cell. The themes should remain distinguishable with geometry held fixed. |
| Judge a reveal from the player's seat | Use the same room and fixed viewpoint. Show before and after, make the change legible, and expose player-visible information only when allowed. The GM can review how the storyboard relates to the layout. |
| Review a miniature alongside its portraits | From the supplied character source, deliver a miniature at a stated physical scale and fixed-angle portraits. Identify the source and revision for both. Show the miniature opening at the stated size in the supplied slicing software. |
| Compare the cost of producing an acceptable asset | Follow an asset in the kit through two production routes. Use the supplied example receipts to show costs for accepted work, rejects and retries. Link each attempt to the asset revision, reconcile known charges once and visibly flag an unavailable price. |

The input bundle includes immutable Relay plans and source art from TableForge revision `ed35a0b09b42d91dfebace2f3fa30c54aeb0f6a8`, a board with marked landmarks, a cleared character fixture, sample production receipts and a manifest with hashes and units. Keep originals intact. Ship a project another person can open offline, with an entry point, the integrated review kit, reproducible outputs, evidence for the six tasks and any remaining limitations.
