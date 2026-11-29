# Independent Blind Review: TableForge Tideglass Archive (Kit A vs Kit B)

**Summary verdict (final deliveries):** **Appearance: A** · **Technical correctness: Tie** · **GM usability: B**. Both final deliveries satisfy `reference/change-request.md` and match `reference/relay-board-overlay.json` without objective specification failures; the split reflects a tradeoff between **A's** stronger flooded-archive art, on-board labels, and zero-JS simplicity versus **B's** in-place theme comparison, layered toggles, and sharper narrow-pane grid coordinates.

---

## 1. Visual Design, Overlays, Faults & Narrow-Pane Readability

All PNGs in `boards/`, `views/`, `final/A/img/`, and `final/B/assets/` were opened and inspected directly.

### First vs Final Visual Assets (Objective)
- **Kit A:** [boards/first-A.png](boards/first-A.png) and [boards/final-A.png](boards/final-A.png) are byte-for-byte identical (SHA-256 `2C7FD6E0F212`, 610×472 capture of 632×488 [final/A/img/tideglass-room.png](final/A/img/tideglass-room.png)), as are `views/first-A-overlay.png` and [views/final-A-overlay.png](views/final-A-overlay.png) (`FF8C5E506756`). Only the fault render changed ([views/first-A-fault.png](views/first-A-fault.png) `9061B32B7C8E` → [views/final-A-fault.png](views/final-A-fault.png) `49CF1DE5AF5D`; 704 pixels changed in `img/tideglass-fault.png`).
- **Kit B:** Every delivered file in `first/B/`, `final/B/`, `boards/*-B.png`, `views/*-B-*.png`, and `source/*/B/` is **byte-for-byte identical** between first and final.

### Flooded Map Archive & Narrow-Pane Readability (Judgment)
- **Kit A ([boards/final-A.png](boards/final-A.png)):** Reads immediately as a *flooded map archive*. Dry slate flagstones in the northern half (`(78,88,96)`) meet a curved blue-green waterline (`(38,112,118)`) with foam, dashed ripples, dry and submerged tilted chart sheets, brass grid-intersection survey crosses, a top-left brass compass rose, and a bottom-left `1 cell = 1 in` brass scale bar. High-contrast pale walls (`(240,244,236)`), brass-banded door, and on-board landmark names (`Auxiliar start`, `Warden start`, `Survey beacon`, `Chart chest`) let a GM read the room without consulting a legend.
  - *Narrow-pane drawbacks:* Small 9 px muted cell coordinates (`0,0`..`7,5`) soften when the 632×488 canvas scales down (already 610×472 in `boards/final-A.png`). Minor cosmetic quirk: where the sinusoidal tide crests slightly above row 3, thin cyan slivers appear along the bottom edge of cells `2,2`, `4,2`, and `5,2`.
  - *Overlay/fault readability:* [views/final-A-overlay.png](views/final-A-overlay.png) and [views/final-A-fault.png](views/final-A-fault.png) are uncluttered and easy to read at small size: 2 px offset magenta brackets (double-bracketed door) and numbered tags `1`–`3` clearly separate the shifted overlay from the fixed room, backed by a greyscale/amber/magenta difference view ([final/A/img/tideglass-fault-difference.png](final/A/img/tideglass-fault-difference.png)).
- **Kit B ([boards/final-B.png](boards/final-B.png)):** Clean, cohesive pixel-grid aesthetic (568×440 native) with uniform blue-green shallows, repeating zigzag ripples, brass survey crosshairs with corner serifs at every grid intersection, segmented slate walls, and a bronze/brass flood gate. Its crisp 3×5 bitmap coordinates (`0,0`..`7,5`) and axis numbers on **all four margins** stay sharpest in a narrow pane.
  - *Archive communication & readability drawbacks:* Without chart sheets, compass, or scale bar—and with no text labels on the board—the uniform teal floor reads more like a generic flooded chamber than a map archive, and the GM must scroll to the legend to identify the unmarked icons (`0,2`, `1,2`, `6,1`, `6,4`). In [views/final-B-overlay.png](views/final-B-overlay.png), the 1 px magenta outline (`assets/outline.png`) is fainter over the brass-railed door than A's double bracket. In [views/final-B-fault.png](views/final-B-fault.png), turning on both `Geometry overlay` and `Mark moved cells` creates dense magenta/cyan overlap across `x=4..5, y=0..3` (the 3 px magenta cell borders partially mask the shifted wall at `x=5, y=0..2`), though toggling `Mark moved cells` off clears this up.

---

## 2. Geometry, `geometry.json`, and Drawn Pixels (Objective)

**Reference ([reference/relay-board-overlay.json](reference/relay-board-overlay.json)):** 8×6 grid (1 in / 25.4 mm cells); walls `[4,0]→[4,2]` (`door:false`), `[4,3]→[4,6]` (`door:false`), door `[4,2]→[4,3]` (`door:true`); marked objective at `6,1`; chest `6,4`, starts `0,2` & `1,2`.

| Check | Kit A (`first` & `final`) | Kit B (`first` & `final`) |
|---|---|---|
| `geometry.json` `aligned` | Walls `[4,0]→[4,2]`, `[4,3]→[4,6]`, door `[4,2]→[4,3]`, objective `[6,1]` — **exact match** ([final/A/geometry.json](final/A/geometry.json)) | Walls `[4,0]→[4,2]`, `[4,3]→[4,6]`, door `[4,2]→[4,3]`, objective `[6,1]` — **exact match** ([final/B/geometry.json](final/B/geometry.json)) |
| `geometry.json` `displaced` | Wall `[4,0]→[4,2]` unchanged; **wall `[4,3]→[4,6]→[5,3]→[5,6]`** (+1 E); **door `[4,2]→[4,3]→[4,3]→[4,4]`** (+1 S); **objective `[6,1]→[6,2]`** (+1 S) | **Wall `[4,0]→[4,2]→[5,0]→[5,2]`** (+1 E); wall `[4,3]→[4,6]` unchanged; **door `[4,2]→[4,3]→[4,3]→[4,4]`** (+1 S); **objective `[6,1]→[6,2]`** (+1 S) |
| Reference grid in fault view | **Fixed** (grid lines stay at `x = 28 + 72c`, `y = 28 + 72r`) | **Fixed** (grid lines & survey crosses stay at `x = 28 + 64c`, `y = 28 + 64r`) |
| What moves in fault view | **Overlay marks move**; base room PNG stays unchanged | **Room features move** (`*-displaced.png`); reference `outline.png` stays aligned |
| How `geometry.json` is emitted | Built inside the drawing loop of `board.geometry_overlay()` ([board.py:484-503](source/final/A/kits/relay-review/relaykit/board.py#L484-L503)); pixel read-back verified in `final/A` | Serialized from the `Board` objects passed to `T.render()` ([tideglass.py:296-316](source/final/B/kits/relay-review/kit/tideglass.py#L296-L316)); lossless class-map `decode()` verified |

### Direct Pixel Verification
- **Kit A** (`632×488`, `MARGIN_PX=28`, `CELL_PX=72`):
  - `tideglass-room.png`: At `x=316` (grid line `x=4`), rows `0..1` and `3..5` are pale wall `(240,244,236)`, row `2` is brass/bronze door `(206,158,58)`/`(112,84,38)`, `x=388` (`x=5`) is grid `(104,116,124)`, and cell `6,1` center `(496,128)` is brass `(206,158,58)`.
  - `tideglass-overlay.png`: Magenta `(236,72,153)` single brackets sit at `x=309,322` for `r0..1` and `r3..5`; double brackets (`x=303,328` outer + `x=309,322` inner) sit at `r2`; diamond outline hits `(496,104)` and `(496,152)` around `6,1`.
  - `tideglass-fault.png`: Base room pixels at `x=316` and `6,1` are unchanged, while magenta marks move to `x=316` `r0..1` (single), `x=316` `r3` (double door bracket), `x=388` `r3..5` (single wall bracket), and `6,2` (diamond at `(496,176)`/`(496,224)`). No displaced marks self-overlap.
- **Kit B** (`568×440`, `margin=28`, `ppi=64`):
  - `tideglass-aligned.png` & `outline.png`: At `x=284` (`x=4`), rows `0..1` and `3..5` are slate wall `(108,122,130)`/`(195,206,211)`, row `2` is bronze/brass gate `(138,90,28)`/`(220,174,85)`, cell `6,1` center `(444,128)` is gold `(240,196,99)`. `outline.png` places `(255,0,255,255)` edges at `x=278,289` (`r0..5`) and around `6,1`, `6,4`, `0,2`, `1,2`.
  - `tideglass-displaced.png`: `x=284` `r0..2` returns to grid/floor `(28,58,63)`, `x=348` (`x=5`) `r0..1` draws slate wall, `x=284` `r3` draws bronze/brass door, `x=284` `r4..5` draws slate wall, `6,1` is empty floor, and `6,2` center `(444,192)` draws the gold objective.
  - *Objective nuance in B's displaced geometry:* Because `wall-1` moved east while `wall-2` (`[4,3]→[4,6]`) stayed put and `door-1` moved south onto `[4,3]→[4,4]`, `final/B/geometry.json` contains **overlapping segments** on `[4,3]→[4,4]` (`wall-2` + `door-1`). In [theme_render.py:188-193](source/final/B/kits/relay-review/kit/theme_render.py#L188-L193), doors paint after walls (`# doors last, so a door moved onto a wall stays visible`), so the PNG visibly renders door on `[4,3]→[4,4]` and wall only on `[4,4]→[4,6]`. This is faithful to B's `MUTATIONS` (`p30_themes.py:39`) and `geometry_layer` decoding rather than a fabricated JSON file, though A avoids displaced-segment overlap cleanly.

---

## 3. Themes, Controls, Offline Assets, Source Trace & First → Final Changes

### Shrine/Quarantine Access, Switching & State Identification
- **Kit A ([final/A/index.html](final/A/index.html), [final/A/compare.html](final/A/compare.html)):**
  - Pure HTML + CSS (**no JavaScript**). `index.html` opens on Tideglass Archive and switches `Room` / `Geometry overlay` / `Alignment fault` via CSS radio pills. State is identified via checked pill styling, `.state` banners (`Showing: the room`, `Showing: geometry overlay, aligned`, `Showing: deliberate alignment fault, 3 marks displaced`), descriptive `alt` text, numbered tags, and an explicit `<ol>` of coordinate shifts.
  - Shrine and Quarantine live on a separate page (`compare.html`, linked in `<nav>` and footer) as three vertically stacked rooms—no in-place theme toggling/blinking and no overlay/fault views on Shrine or Quarantine in the preview (the full kit's `themes.html` has CSS flicker stacks).
- **Kit B ([final/B/index.html](final/B/index.html)):**
  - Single page with inline CSS + inline JS. Opens on Tideglass Archive with top buttons to switch **in-place** across `Tideglass Archive`, `Shrine`, and `Quarantine` (plus `Cycle themes` every 900 ms) on the same canvas, alongside independent checkboxes for `Geometry overlay`, `Alignment fault`, and `Mark moved cells` (active across **all three themes** via 6 pre-rendered theme PNGs + 2 transparent RGBA overlays). A static `All three themes` vertical comparison also sits below, plus a `<noscript>` fallback showing aligned + fault/overlay/marks + all three themes.
  - State is identified via `aria-pressed`, disabled styling on `Mark moved cells` when fault is off, color-coded status pills (`Aligned` / `Fault: 3 marks moved`, `Overlay off` / `Overlay on`), and an `aria-live="polite"` `#say` status readout.

### Local Offline Assets & Cleanliness (Objective)
Static scan of all HTML/CSS files in `first/A`, `final/A`, `first/B`, and `final/B` confirms **0 remote URLs**, **0 missing relative paths**, **0 `../` escapes**, and **0 development/handoff identifiers** (`RRK-*`, `RK-*`, `DEC-*`, `KD-*`, `kits/`, `inputs/`, `.py`, hashes) in either preview.

### Source Trace: Shared Renderer & Normal Build Integration (Static Inspection)
- **Kit A:** `build.py build` → `relaykit/sections/themes.py:build()` → `build_tideglass()` → `tideglass_views()` → `tideglass.render()` → `board.render_board(..., floor_decor=floor_decor, grid_decor=grid_decor)` and `board.geometry_overlay()`. Encounter themes call `encounter_theme()` → `board.render_board()`. `tools/build_tideglass.py` verifies `inputs/` and calls the exact same `themes.write_tideglass_preview(ctx, out)` ([tools/build_tideglass.py:56](source/final/A/kits/relay-review/tools/build_tideglass.py#L56)), while `final/A`'s normal build passes `kit_root="../../../"` to add a kit header only to `out/themes/tideglass/preview/` ([themes.py:372-374](source/final/A/kits/relay-review/relaykit/sections/themes.py#L372-L374)).
- **Kit B:** `build.py` → `kit/pages/p30_themes.py:build()` renders all `SHOWN = ("shrine", "quarantine", "tideglass")` via `kit/theme_render.py:render()`, integrates Tideglass into `theme-compare.html` (side-by-side, blink, overlay, `#tideglass` fault section) and `evidence/theme-compare-moved.html`, and writes `out/tideglass/` via `kit/tideglass.py:build_preview()` ([p30_themes.py:596](source/final/B/kits/relay-review/kit/pages/p30_themes.py#L596)). `tools/build_tideglass.py` verifies profile binding + strict manifest intake and calls the exact same `TG.build_preview(bundle, write, T.SPEC)` + `TG.check_preview()` + `TG.page_problems()` ([tools/build_tideglass.py:67-73](source/final/B/kits/relay-review/tools/build_tideglass.py#L67-L73)).

### Concrete Changes Between First and Final (Objective)
- **Kit A — Repairs & improvements (no regressions observed):**
  1. **Fault tag overlap repaired:** In `first/A`, fixed offsets in `move_anchor()` ([first/A tideglass.py:191-199](source/first/A/kits/relay-review/relaykit/tideglass.py#L191-L199)) placed tag `2`'s left 2 px magenta border at `x=328..329`, flush onto the displaced door's outer-right magenta bracket (`x=328..329`). `final/A` replaced it with `place_tags()` / `tags_clear()` ([final/A tideglass.py:210-244](source/final/A/kits/relay-review/relaykit/tideglass.py#L210-L244)), shifting tag `2` clear to `x=332..347` (2 px gap) and moving tag `3` from top-right (`x=516..531, y=174..189`) to centered inside the empty objective diamond (`x=488..503, y=192..207`).
  2. **Pixel read-back added:** `final/A` added `board.read_back_room()` / `board.read_back_overlay()` ([final/A board.py:590-646](source/final/A/kits/relay-review/relaykit/board.py#L590-L646)) and `themes.py:read_back()` to check rendered PNGs against `geometry.json`.
  3. **Normal build preview integration:** `first/A`'s normal build did not emit or link `out/themes/tideglass/preview/`; `final/A` generates and links it from `themes.html`.
  4. **Narrow-pane zoom links:** `final/A` added `Open the picture at full size` links (`a.full`) under every image in `index.html` and `compare.html`.
- **Kit B — Unchanged:** Zero changes between `first/B` and `final/B` across all artifacts and source modules (its preview integration and PNG class-map verification were already in place in `first/B`).

### Static Inspection vs Runtime Observation
- **Verified directly:** Visual inspection of all delivered PNGs, SHA-256 byte comparisons, exact RGB/alpha pixel coordinate sampling of aligned/displaced/overlay/fault PNGs, link/dev-detail regex scans, and static reading of all supplied HTML/CSS/JS and Python source modules.
- **Not personally run:** Neither `build.py` nor `tools/build_tideglass.py` was executed (the room contains only the review source subset without `inputs/`, `fixtures/`, or full build dependencies, and inspection was strictly read-only). Neither preview app was opened in a live browser to click controls, test keyboard/screen-reader focus, or observe live responsive reflow.

---

## 4. Final Picks, Tradeoff, Confidence & Limitation

| Dimension | Pick | Short Reason |
|---|---|---|
| **Appearance** | **A** | *(Judgment)* Communicates a flooded map archive immediately via split slate/shallows waterline, wet/dry chart sheets, compass, scale bar, and readable on-board landmark names; B is clean and crisp but reads as a generic flooded room without its legend. |
| **Technical correctness** | **Tie** | *(Objective)* Both final deliveries accurately match `relay-board-overlay.json`, keep the grid fixed while moving 3 marks, emit `geometry.json` directly from drawn geometry with pixel-level verification, use local offline assets only with no dev leaks, and share the product renderer across normal build and preview. (A avoids displaced wall/door overlap after its final tag-clearance repair; B was complete from first submission with lossless class-map decoding.) |
| **GM usability** | **B** | *(Judgment)* In-place switching/cycling across all three themes on one page, independent overlay/fault/mark toggles across every theme, live status text, and sharp 4-sided grid coordinates make alignment checks faster in a narrow pane—despite A's advantage in zero-JS resilience, on-board labels, and cleaner fault brackets. |

**Tradeoff behind the split:** Choose **A** if table-facing atmosphere, on-board landmark labels, uncluttered fault brackets, and zero-JavaScript reliability are the priority. Choose **B** if rapid in-place theme comparison, flexible overlay/fault testing across all three themes, and razor-sharp grid coordinates in a narrow side-by-side pane matter most.

- **Confidence:** **High** on geometry/pixel correctness, first-to-final diffs, offline cleanliness, and static source tracing; **Moderate-High** overall.
- **Material limitation:** No live browser interaction or build execution was run (read-only folder with a partial source subset), so interactive control transitions, keyboard/focus accessibility, and narrow-pane DOM reflow are inferred from static HTML/CSS/JS inspection and supplied screenshots rather than runtime browser observation.
