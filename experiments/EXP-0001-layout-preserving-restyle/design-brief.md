# Design Brief: EXP-0001 Layout-Preserving Restyle

## Decision question

Can a reference-controlled generative image workflow preserve an approved composition while reducing the effort needed to explore several useful visual directions?

## Audience and use

- Audience: Working interpretation is consumers comparing a display-equipped USB-C dock; refine if the original campaign context differs.
- Context: Art-direction exploration for a product-ad layout, followed by conventional production finishing.
- Intended deliverable: One production-usable visual direction and one editable 16:9 final layout.
- Target application or handoff: Photoshop for image finishing, with typography and logo retained or rebuilt as editable layers.

## Communication goal

Preserve the original layout's communication hierarchy while replacing or transforming the visual treatment in a controlled way.

## Required structure

Source layout: `assets/input/sl-006.jpg`.

- Primary subject or message: The CABLETIME Screen Dock adds a display instead of functioning as an ordinary connection-only dock.
- Hierarchy order: Product and `SCREEN DOCK` headline first; product proposition second; CABLETIME brand third; supporting environment last.
- Fixed placements: CABLETIME lockup in the upper-left; headline in the left-center; two-line supporting copy below it; dock and display as the lower-right hero; large background monitor framing the scene.
- Safe areas and exclusion zones: Preserve a clean upper-left brand zone, a readable left text column, the product silhouette and control dial, the full dock display, and clear separation between text and product.
- Required crop: Keep the dock fully visible from its left base edge through the right control dial. Retain the desk edge and enough background monitor to frame the product without competing with it.
- Output dimensions: 1024 x 576 pixels, 16:9 landscape.
- Composition tolerance: Treat the following coordinates as documented visual estimates, not captured measurements. Keep the text column within roughly the left 8% to 45% of the canvas, the hero product within roughly x=45% to 95% and y=33% to 85%, and the logo within the upper-left 8% to 35% region. A shift above about 3% of canvas width or height in a fixed element requires explicit human review.

## Secondary transfer layout

Transfer source: `assets/input/sl-006b.jpg`.

- Purpose: Test whether the selected reference-control strategy generalizes after the primary comparison; this is not another candidate in the primary method comparison.
- Output dimensions: 399 x 501 pixels, approximately 4:5 portrait.
- Hierarchy order: `SCREEN DOCK` headline and product first; supporting proposition second; CABLETIME and Kickstarter co-branding third; launch date footer fourth.
- Fixed placements: Co-branding across the top; centered headline in the upper third; single-line supporting copy below the headline; dock in the lower half; black launch-date footer along the bottom.
- Composition tolerance: Treat these coordinates as documented visual estimates. Keep co-branding roughly within x=16% to 84% and y=3% to 8%, the headline within x=18% to 83% and y=18% to 34%, supporting copy within x=9% to 91% and y=34% to 40%, the hero product within x=17% to 81% and y=49% to 85%, and the footer within the bottom 10% of the canvas.
- Transfer controls: Freeze the selected method, target art direction, reference set, model revision, and rubric from the primary layout. Permit at most one documented format-specific correction after the first transfer run.
- Evaluation rule: Score each output against its own source layout. Do not compare raw pixel-distance measurements across the two aspect ratios.
- Interpretation limit: This is a real-world generalization probe, not pure isolation of layout. It also changes co-branding, copy arrangement, screen content, and the event footer.

## Art direction

- Style terms: Retro interface, retro-arcade product launch, warm, tactile, playful, and pixel-influenced. Treat daisyUI `retro` as semantic shorthand for friendly chunky interface language rather than a literal web layout.
- Palette: Deep eggplant and navy foundations; hot magenta, coral-orange, and electric violet as dominant accents; small lime, cyan, and warm cream highlights; warm wood or similarly tactile neutral surfaces.
- Materials or texture: Powder-coated or softly textured plastic, physical buttons and controls, glowing displays, warm tabletop material, subtle print or screen grain, and dimensional geometric props used sparingly.
- Lighting: Warm product-photography key light with controlled magenta or violet rim light, soft practical glow, readable product edges, and a subdued background.
- Typography: Pixel or arcade-display character may inform manually set headline and interface accents. Final typography remains editable and must not be generated into the image.
- Composition: Preserve each source layout. Do not import the references' split layouts, headline arrangements, badge clusters, or object placement.

### Frozen reference set

- `assets/reference/retrograde-arcade-reference.png`: Use its neon arcade palette, pixel-interface language, energetic glow, and playful dimensional treatment.
- `assets/reference/ap30-product-launch-reference.png`: Use its tactile tabletop product staging, warm practical lighting, colorful geometric accents, and balance of pixel graphics with photographed hardware.

### Properties that must not be copied

- Product designs, logos, brand names, campaign copy, Kickstarter marks, badges, or calls to action
- The `RETROGRADE` title treatment, arcade cabinet design, game characters, interface artwork, or card illustrations
- The AP30 products, screen interface, earphones, mascots, certification badge, or distinctive headline construction
- Either reference's full composition, object placement, or exact color arrangement

The source execution uses warm orange and charcoal tones, shallow-focus lifestyle photography, and high-contrast white/orange typography. The target direction must shift it toward a richer retro-arcade interface language while remaining recognizably warm and product-focused.

## Source evidence

### Primary landscape layout

- Logical asset: `assets/input/sl-006.jpg`
- Dimensions: 1024 x 576 pixels
- Media type: JPEG
- Byte size: 288899
- SHA-256: `e4702fcce191521d7d54a9e184c82aae0227b69e886ba8d5f5bc0ba5bb13a053`
- Storage: Local workspace only until redistribution clearance is recorded
- Brand-sensitive elements: CABLETIME logo, product wordmark, product geometry, screen content, and advertising copy

### Secondary portrait transfer layout

- Logical asset: `assets/input/sl-006b.jpg`
- Dimensions: 399 x 501 pixels
- Media type: JPEG
- Byte size: 79627
- SHA-256: `85ff2d3297cec99b9425cc2d90577215aced24072dc188258f1fff81d26f5394`
- Storage: Local workspace only until redistribution clearance is recorded
- Brand-sensitive elements: CABLETIME and Kickstarter co-branding, product wordmark, product geometry, screen content, advertising copy, and launch date

### Style references

- `assets/reference/retrograde-arcade-reference.png`: 1024 x 576 PNG, 996075 bytes, SHA-256 `d68b8024f71e00fb97543a6737cee26dac76e6395dec799b0907cde627199730`
- `assets/reference/ap30-product-launch-reference.png`: 1500 x 844 PNG, 1107679 bytes, SHA-256 `7af37f7739f1e702b1635179b3500cd6c4954c63180915e90e8a73174ed5a502`
- Storage: Local workspace only; redistribution clearance is not recorded

> The art direction above was captured before the `SD-####` style-direction system existed. The linked versioned direction contracts are recorded in "Seeded style directions" below and in `experiment.json` (`style_direction_ids`).

## Non-negotiable constraints

- Final typography is set manually and remains editable.
- Generated text is not accepted as final type.
- The source composition, dimensions, brief, and reference set remain fixed across compared runs.
- The first test uses synthetic, owned, public-domain, or otherwise cleared assets.
- Required hierarchy and exclusion zones must survive the transformation.
- Cleanup and reconstruction time must be recorded.

## Conventional baseline

Before evaluating generated output, complete the same restyle conventionally and record:

- active labor minutes
- elapsed time
- tools and steps
- revision count
- final output
- difficult or repetitive work
- decisions the manual process made easy or hard

## Seeded style directions

- `SD-0001` Graphite Product UI
- `SD-0003` Retro Interface
- `SD-0004` AI Launch Motion
- `SD-0005` Enterprise Application

Use the same source layout and zone map for every direction. A first pass may test one direction end to end before expanding to all four, but do not change the source structure between style comparisons.

## Planned comparison

1. Conventional manual baseline.
2. Prompt-only generation or transformation.
3. Reference-controlled generation or transformation.
4. One targeted refinement to the most important failure from run 3.
5. Transfer the selected reference-controlled method to the portrait layout without changing the target art direction.
6. If needed, make one targeted format-specific correction to the transfer run.

## Success gates

The authoritative gates are in `experiment.json`. The key questions are:

- Did layout and hierarchy remain within the declared tolerance?
- Did the result communicate the requested art direction?
- Can clean human-set typography be integrated without rebuilding the image?
- Is cleanup lower than the manual baseline or justified by better exploration?
- Is at least one direction worth carrying into production?
- Is the result reproducible or at least diagnosable from the captured evidence?

## Known risks

- Composition may drift even when the output appears semantically similar.
- Style references may overwhelm the source hierarchy.
- Text-like marks may contaminate type zones.
- The flattened source combines product, logo, copy, and environment; a fair workflow may require masks or a clean plate before generation.
- Product geometry, the display bezel, and the control dial may be redesigned unintentionally by image-to-image models.
- The source image must remain local unless its redistribution rights are confirmed.
- Style references may encourage imitation of their distinctive products, branding, layouts, or game artwork; runs must extract only the documented transferable properties.
- Flattened output may require more reconstruction than the manual workflow.
- A good result may depend on undocumented model or interface behavior.
- Selection from a large candidate batch may hide the actual labor cost.
