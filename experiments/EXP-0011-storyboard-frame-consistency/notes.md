# Working Notes: EXP-0011 Storyboard Frame Consistency

- One hosted generation returned a fully opaque 1254 x 1254 three-panel sheet after 43.0 seconds; model revision, seed, and direct cost were not exposed.
- The native sheet remained unchanged and received zero semantic retouch.
- Observed panel bounds are unequal: 1226 x 476, 1226 x 329, and 1226 x 400.
- Two scripted extractions reproduced all crop and manifest hashes byte-identically.
- Advisory review unanimously recommends revision because identity consistency does not resolve reversed subject facing, pseudo-writing, or unequal production geometry.
