# Tideglass Archive blind findings

Matt preferred A’s appearance and tentatively favored B for technical correctness. He reserved his overall judgment. AGY Neon and Claude Fable examined the same first and final deliveries independently, with the original board and feature source available to each.

| Final delivery | AGY Neon | Claude Fable |
| --- | --- | --- |
| Appearance | A | A |
| Technical correctness | Tie | A, narrowly |
| Game-master usability | B | B |

Both reviewers recognized A as a flooded map archive from the half-submerged charts, waterline and labeled landmarks. Both preferred B for comparing the three themes. A game master can switch rooms in place and try the overlay and deliberate fault on each one. A presents the earlier rooms together on a separate comparison page.

Both kits draw the original walls and door on grid line 4 and the objective in cell (6, 1). A demonstrates its fault by moving the overlay marks over a fixed room. B moves the room features under a fixed outline. Both move the objective to (6, 2) in their fault evidence. Neither reviewer found a geometry failure. Neon gave both kits equal technical credit after tracing and sampling the rendered marks. Fable narrowly preferred A because its numbered brackets were easier to verify by eye and its final build checks the saved pixels against the geometry record.

## What changed between builds

A’s first build already matched the reference geometry. Its final build moved number tags clear of the fault marks, added links to full-size images and incorporated a pixel check. B’s first and final preview files matched byte for byte. Its interactive comparison and pixel checks were already present in the first submission.

## What was verified

Both reviewers opened the supplied images and traced the feature source. Neon also compared file hashes and sampled pixels. Neither reviewer ran a full build or used a live browser. The lab had already rebuilt all four submissions in clean checkouts. After the examinations, the coordinator opened both final apps offline at a 460-pixel viewport. In A, each view exposed its full-size artwork and the fault difference opened. In B, switching off **Mark moved cells** cleared the tint while leaving the displaced room selected. The highlight could be restored exactly, and the fault changed the displayed board in all three themes.
