All evidence is gathered. Here is my independent review.

---

# Independent review: TableForge "Tideglass Archive" — kits A and B

**Scope and method.** Everything below is from static inspection of the files in this folder (first and final deliveries, `source/` modules, `boards/` and `views/` PNGs, which I opened and viewed). I did **not** run either build tool, execute any Python, or open either `index.html` in a browser, so all statements about toggles, JavaScript behavior and build checks are source-traced, not runtime-observed. I did not read `Examination.md`/`Review.md` (prior review material) or anything outside this folder.

## 1. Design and readability (boards/, views/)

I could view every PNG.

**A** draws a 632×488 room on slate flagstones with blue-green shallows and a wavy waterline across the south rows, drowned chart sheets as scenery, a pale wall at grid line x=4 with a brass-banded door, a labeled "Survey beacon" diamond at cell 6,1, a labeled "Chart chest" at 6,4, labeled hero starts, per-cell coordinate text and a "1 cell = 1 in" scale bar. First and final boards look identical. It reads unambiguously as a *partially flooded archive*: dry slate in the north, water encroaching from the south, documents in the water.

**B** draws a 568×440 pixel-art room: uniform blue-green water with ripples over the whole floor, a grey slate wall at x=4, a bronze door with brass rails, brass marks at every grid crossing, the objective diamond at 6,1 (dashed ring), a vellum chest at 6,4 and white start circles. It is clean and attractive, and hits the brief's palette (slate / blue-green / brass) literally, but the uniform flooding and absence of any archive scenery or on-board labels make "flooded *map archive*" weaker — it reads as "room standing in water."

In a narrow side-by-side pane both scale down (both use `max-width:100%`-style responsive images; A caps the page at 720 px, B at 620 px). A's text labels get small when shrunk but its wall/floor contrast (pale wall on slate) is higher; A's final also adds "Open the picture at full size" links explicitly for zooming in a narrow pane. B's fault view is the one readability problem: the twelve moved-from/moved-to cells are tinted heavy magenta, which substantially obscures the board (see `views/final-B-fault.png`); the "Mark moved cells" toggle that would clear this exists in the markup, but I could not exercise it.

## 2. Geometry correctness

Reference (`reference/relay-board-overlay.json`): 8×6 grid; walls `(4,0)–(4,2)` and `(4,3)–(4,6)`, door `(4,2)–(4,3)`; marked objective cell `6,1`.

**Aligned state — both kits correct.** All four `geometry.json` files (`first|final / A|B`) record exactly those three segments with the correct `door` flags and `objective: [6,1]`. Visually: A's magenta overlay brackets sit exactly on the drawn wall, door and beacon (`views/final-A-overlay.png`); B's thin magenta outline traces the wall, door, starts, chest and objective in place (`views/final-B-overlay.png`).

**Displaced state — the two kits plant different faults, and each matches its own record.**

- **A** keeps the room fixed and draws the *overlay marks* from shifted geometry: door mark to `(4,3)–(4,4)`, south wall mark to `(5,3)–(5,6)`, objective mark to `[6,2]` (final/A/geometry.json lines 43–83). The rendered fault (`views/final-A-fault.png`) shows exactly this, with numbered tags 1–3 matching the caption, the room visibly unchanged, and a difference view behind a `<details>` element. I could fully confirm A's drawn fault against its JSON by eye.
- **B** re-renders the *room itself* with moved marks under a fixed "as built" outline: north wall to `(5,0)–(5,2)`, door to `(4,3)–(4,4)`, objective to `[6,2]` (final/B/geometry.json lines 43–83), matching the page's prose ("door … down", "wall section … right", "objective … down"). In `views/final-B-fault.png` the objective is clearly at 6,2 with a dashed ghost at 6,1; the wall and door moves are consistent with what I can see but are partially hidden by the cell tint, so my visual confirmation of B is partial. B's displaced door `(4,3)–(4,4)` overlaps its unmoved south wall `(4,3)–(4,6)`; this is deliberate and handled — `kit/theme_render.py:188` draws "doors last, so a door moved onto a wall stays visible."

**Marks vs grid.** In both kits the grid, cell labels and coordinates stay fixed; only marks move. They differ in *which* marks: A moves the overlay over a true room; B moves the room's features under a true outline. Both are legitimate readings of "the shifted marks the fault demo draws," and both derive `geometry.json` from the objects actually rendered rather than copying expected coordinates — A via `geometry_record()` over the overlay drawing output (`relaykit/sections/themes.py`, final lines 330–332), B by serializing the two `Board` objects passed to the renderer (`kit/tideglass.py:49–62`, moves defined once at `kit/pages/p30_themes.py:39`).

## 3. Theme access, state identification, integration, first→final changes

- **Shrine/Quarantine access.** A: a separate static `compare.html` with the three rooms stacked (room view only — no overlay/fault on the old themes). B: theme buttons switch Shrine/Quarantine in the same viewer with the overlay *and* the fault available on all three themes, plus a timed "Cycle themes" blink-compare and a static all-three section. B is clearly stronger here.
- **State identification.** A: an always-visible "Showing: …" status bar per view ("the room" / "geometry overlay, aligned" / "deliberate alignment fault, 3 marks displaced"), working with *no JavaScript* (pure CSS radio buttons, `style.css:16–17`). B: "Aligned"/"Fault: 3 marks moved" and "Overlay on/off" pills plus an `aria-live` sentence describing each move in cell terms — good accessibility, but all switching requires JavaScript; the `<noscript>` fallback is a single static composite.
- **Offline assets.** Both are fully local (A: `style.css` + `img/*.png`, no scripts; B: inline CSS/JS + `assets/*.png`). B's build even greps the page for network URLs (`tools/build_tideglass.py:71`) and dev-detail leakage (`page_problems`). Static inspection of both delivered pages found no external references.
- **Renderer tracing.** A: tool → `relaykit.sections.themes.write_tideglass_preview` → `tideglass_views` → the same `board.geometry_overlay`/`tideglass.render` the kit's `themes.html` page uses; the fault is the kit's three negative-control fixtures composed (`fault_geometry`). B: tool and normal page both call `kit/tideglass.py build_preview` → `kit/theme_render.py`; `p30_themes.py:596` writes the identical preview into the normal build at `out/tideglass/`.
- **First → final.** **B is unchanged**: identical HTML (144 lines both stages), identical-looking images, and every source module has the same line count — an unchanged resubmission, no regression and no repair (based on line counts and visual comparison, not byte hashes). **A improved concretely**: final adds a pixel read-back check that re-derives geometry from the shipped PNGs and compares it to `geometry.json` (`read_back`, themes.py final 335–355, surfaced as kit checks), a check that fault number tags cover no mark (`tags_clear` — visible as the repositioned tag "3" between `views/first-A-fault.png` and `final-A-fault.png`), embedding of the preview into the normal kit build with a kit-header copy (themes.py final 372–374), and the "full size" zoom links (board.py grew 566→708 lines, themes.py 584→648). No regressions found in A.

## 4. Verdicts

| Category | Pick | Reason |
|---|---|---|
| Appearance | **A** | Its board actually depicts a flooded *archive* (waterline, drowned charts, labeled beacon/chest) with better wall/floor contrast; B is clean but reads as a generic water room, and its fault tint badly obscures the board. This is my aesthetic judgment, not an objective failure. |
| Technical correctness | **A**, narrowly | Both match the reference exactly when aligned and both derive `geometry.json` from what is drawn. A wins on verifiability: I could fully confirm its fault render against its JSON by eye, and its final adds an independent pixel read-back; B's fault render is only partially confirmable under the tint without running the page. No objective geometry error in either. |
| GM usability | **B** | Overlay and fault work on all three themes in one view, blink-compare, state pills and an aria-live description of each move; A's theme comparison is static room-only images on a second page. Tradeoff: A works with JavaScript disabled and A's final added zoom links for narrow panes, but for a GM in a normal browser B's workflow is better. |

If one overall choice is needed: the split matters — A is the better *deliverable as evidence* (appearance plus self-verifying correctness), B is the better *tool in the GM's hands*. A also demonstrated responsiveness between stages, where B shipped the same package twice.

**Confidence:** moderately high on appearance and the geometry findings; moderate on behavioral claims (toggles, build checks, B's tint-off view). **Material limitation:** this was entirely static inspection — I never ran `build_tideglass.py`, never executed the self-checks both kits report, and never interacted with either page in a browser, so pass/fail claims coded into the kits are traced but unverified at runtime, and the `views/` captures are trusted as faithful renderings of the pages' states.
