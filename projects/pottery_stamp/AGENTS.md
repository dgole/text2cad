# pottery_stamp

## Description

A potter's mark stamp: a hand-held body with the maker's mark on one end,
pressed into leather-hard clay to sign a piece. The body and the mark are
independent, so one project serves any potter: change `design` in
`config.json` and nothing else moves.

It is a **set**, not one stamp. Each row of `stamp_set` in `config.json`
is a stamp with its own face size, line width and relief, built by
`stamp.py`, and `holder.py` builds a tray with a pocket for each row. The
present set is three sizes of the raised mark for small, everyday and
large pieces, plus a recessed one that leaves the mark standing proud of
the clay.

**The mark** comes from one of three sources, chosen by `design.source`:

- `text` — any string in any font installed on the machine (by family
  name and regular/bold/italic), or a `.ttf`/`.otf` file by path.
- `svg` — artwork drawn in Inkscape, Illustrator, Figma or by hand. The
  importer in `stamp.py` reads paths (all commands, arcs included), rects,
  circles, ellipses, polygons and nested groups with transforms, as exact
  curves. Every shape must be a closed filled outline; strokes, text and
  `<use>` are ignored, so convert those to paths before exporting. A shape
  inside another shape is a hole in it (even-odd), which is what a drawing
  tool produces for a ring, a letter O, or a dot in a leaf. A path with
  `fill="none"` is read as a centreline instead: a pen line, drawn
  `stroke_width` millimetres wide with round ends whatever size the mark
  is scaled to. Hand-drawn lines cross and touch themselves, which no CAD
  offset survives, so the thickening is done on a 0.02 mm grid: distance
  from each grid point to the nearest line, outline where that equals
  half the width.
- `dxf` — the same, through cadquery's DXF importer.

Whatever the source, the mark is centred and scaled to fill the face inside
`design_margin` (inside the circle on a round face, the square on a square
one), mirrored left-right so the impression reads correctly, and extruded
straight up from the face with sharp edges. `relief_edge_chamfer` can
break those edges on bold fonts and simple artwork, but test prints
preferred them sharp, and scripts and centreline artwork cannot take a
chamfer at all. A true drafted wall was tried and dropped: OCC's tapered
prism fails on ordinary glyph outlines (the G of Futura Bold). `relief_mode` picks whether the mark
stands proud (pressed *into* the clay, the usual stamp) or is sunk into
the face (leaving a raised mark).

**The body** is the face outline extruded to `body_height`, pinched into a
grip waist between `waist_bottom` and `waist_top` with 45-degree
transitions, a chamfered rim at the face, a filleted base, and a vertical
groove up the side on the design's top (+Y) side so the stamp goes into
the clay the right way up. The base carries an engraved copy of the mark
that reads the way the impression will: hold the stamp up and read its
bottom to see what it prints.

**The holder** is an open tray the stamps stand in face down. Face down
is the point: the readable copy of the mark in each base faces up, so a
full tray shows the mark the right way round on every stamp, and the
relief is protected underneath. A pocket swallows only the full-diameter
band below the grip waist, leaving the waist clear to pick the stamp up
by. The stamp rests on its rim on a ledge and a raised mark hangs free in
a well below it; a recessed stamp gets a flat floor. All ledges are at
one height, so the stamps stand level. Pocket positions, sizes and labels
all come from `stamp_set`, so the holder follows the set.

**The quarter-turn lock** makes the tray portable. Each stamp has two
nubs on its side wall near the face, left and right of the mark, and each
pocket wall has two L-shaped slots: a mouth at the front and one at the
back, open at the top, each leading into a run a quarter of the way round
clockwise. Drop the stamp in with its nubs in the mouths, turn it
clockwise to the stop, and it cannot lift out; at the stop the mark is
upright, so the lock is also the orientation key. Three things about its
shape are deliberate:

- *Nubs on the stamp, slots in the tray*, not the other way round. A
  stamp goes in face first, so whatever the tray's feature engages must
  run out to the face end. Slots in the stamp would notch the face rim,
  which shows in the clay on a recessed stamp; nubs set back from the
  face touch nothing.
- *Both bearing faces slope at 45 degrees.* The surface that carries the
  load is an overhang on both parts as printed, the nub's underside and
  the slot's roof. Sloped, both print without support and meet as a cone,
  like a thread flank.
- *The roof ramps down along the turn*, by `lock_ramp_drop`, ending in an
  interference of `lock_preload`, so the last 15 degrees or so clamp the
  stamp onto its ledge like a jar lid. Without that it would rattle and
  could turn itself loose. Because the roof is a cone, the drop shows up
  as a change in XY, which the printer resolves far better than a height.

`lock_preload` and the clearances started as guesses and printed right
first time: see **Printed and finished** below. The two `lock_coupon_*`
stages test them for about 14 g, and are worth reprinting before a full
set whenever those values, the material or the printer change: see the
stages table. `lock_nub_protrusion` 0 turns the lock off: plain
stamps, plain pockets, and a half-round notch at the back of each pocket
that pairs with the stamp's orientation groove as a visual cue.

**Print orientation:** base down, face up, no supports. The waist flares
back out at 45 degrees, the groove is vertical, and the mark is the last
thing printed, so it gets the printer's full XY detail. A 0.4 mm nozzle
resolves strokes down to about 0.8 mm (two perimeters); the chamfer must
stay under half the thinnest stroke or the script refuses it. PLA is fine:
a stamp sees hand pressure for a second at a time.

**Minimum stroke rule of thumb:** at the default 20 mm mark, one unit of a
100-unit SVG viewBox is 0.2 mm. Keep every stroke and gap at 4 units or
more, and prefer bold fonts; hairline serifs vanish in clay.

**Fonts measured on a 25 mm face with a 0.3 mm chamfer** (a two-letter
mark about 18 mm wide): Futura Bold, Rockwell Bold, Gill Sans Bold and Arial Rounded
Bold build cleanly. Baskerville, Georgia, Didot, Optima, Copperplate and
Hoefler Text, all in bold, are refused because their hairlines are thinner
than two chamfers; they need a larger face or a smaller
`relief_edge_chamfer`. American Typewriter Bold passes the chamfer but
fuses into an invalid solid, which the script also refuses.

**Script fonts** all fail the chamfer whatever their weight: OCC cannot
chamfer their intricate outlines. They build as valid solids with sharp
relief edges, so pass `--relief-edge-chamfer 0`. Most are not found by
family name and need `--font-path` to the font file.

Look at the letterforms before picking one. SignPainter and Brush Script
are heavy enough to print but their capitals are plain slanted letters,
not cursive. The faces with real looped cursive capitals (Savoye, Snell
Roundhand, Zapfino) are almost entirely hairline, over 90% of their ink
thinner than 0.8 mm, and will not print as drawn. `design_embolden` is
the fix: it thickens every stroke by a set amount per side. Savoye with
0.3 leaves nothing under 0.4 mm and about 2% under 0.8 mm, and its loops
stay open. Snell Roundhand thickens too, but its L and G overlap into a
tangle.

## Reference

`reference/IMG_20261223_100317.jpg` is the potter's own mark: the
initials LG handwritten in marker as one flowing cursive line, the L's
exit stroke running into the G. No font matches it, so it is traced.

**The mark is a path, not a shape.** The marker's line weight is the pen,
not the design, so `tools/trace_centerline.py` recovers the centreline:
ink mask, skeleton, branches joined straight through crossings, smoothed,
free ends reached out to the ink tips. It writes `artwork/lg_monogram.svg`,
six open unfilled paths in photo pixels, with the drawn width (23 px, 4%
of the mark) as its stroke-width so the file previews like the drawing.
Line width is then chosen in millimetres on the stamp, independent of the
size the mark is scaled to. Run the tool again only when the drawing
changes; `--check-dir renders` writes an overlay of trace against photo
and the same line at three widths. It needs macOS (`sips` decodes the
photo) and lives in `tools/` so `build.py` does not treat it as a part.

**Line weight across the set.** Faithful weight is 4% of the mark's
width, which is too thin to print at stamp sizes, so every stamp draws the
line heavier than she did: about 1.6 times on the small one, easing to 1.2
times on the large. The mark has three enclosed loops and no tight curls,
which is why it prints and stamps so readily; on the small stamp the
tightest loop is about 0.8 mm across, the one place the set is near the
nozzle's limit. The recessed stamp is shallower and wider-lined than the
raised ones, on the reasoning that clay releases from a groove about as
deep as it is wide.

**Test prints (December 2026).** Face coupons in several fonts all
printed and pressed cleanly, script included, with every detail coming
through. Sharp relief edges were judged better than chamfered ones.

**Printed and finished (December 2026).** The whole set was printed in
PLA from the values now in `config.json`, with no changes after the first
print of anything, and given to the potter.

- *Lock coupon:* judged 10 out of 10 with no notes, so
  `holder_pocket_clearance`, `lock_slot_clearance`, `lock_ramp_drop` and
  `lock_preload` are print-proven as they stand. Only the small size was
  printed as a coupon; the medium and large pockets use the same nub and
  slot dimensions and worked in the tray.
- *Stamps and tray:* all four stamps and the tray are reported working
  well. The tray and its quarter-turn lock were the part the human was
  happiest with; keep that design as it is.
- *Well headroom:* the coupon plug carries no mark, so the coupon cannot
  show whether a real mark clears the well. In the model each raised mark
  hangs 0.5 mm above the well floor and 0.5 mm inside the well wall (0.1 mm
  with the stamp pushed fully off-centre). The printed stamps were not
  reported to rub. `holder_well_clearance` sets both gaps at once, and
  the gap around the mark cannot grow without shrinking the ledge the rim
  sits on, so more room underneath would mean splitting it into two keys.

**Idea for a later round:** a 25 mm stamp, between the 20 and the 30,
would probably be a good addition. It is a new row in `stamp_set` plus
its two stages in `STAGES`; the tray grows a pocket to match on its own.
By the set's pattern its `stroke_width` would fall between 0.7 and 1.0.

Two sample marks in `artwork/` exist to exercise the importer
and to show what a mark can look like; the potter's own mark replaces
them. `sample_mark.svg` is a leaf in a ring (circles, a rounded rect,
cubic beziers, a rotated group, three levels of nesting).
`sample_vase.svg` is a vase silhouette with cut-out decoration (H/V lines,
quadratic and smooth-shorthand curves, path arcs, an ellipse, polygons
placed by nested transforms).

## Build stages

| Stage | What it produces | What to check |
|-------|-----------------|---------------|
| `face_<name>` | One per stamp in the set. A thin plate with that stamp's finished face on top: rim chamfer and mark, nothing else | Press it into a slab of clay. Does the line read, do the loops stay open, does it release cleanly? The stamp's `stroke_width` and `face_size` are the two dials. Print `face_small` first: it has the tightest loop |
| `sample_art` | The same plate with the first demo mark, the leaf in a ring. Always builds the bundled file, whatever `design.file` says | Nothing to check on your own mark; it keeps the filled-shape importer under the build check |
| `sample_vase` | The same plate with the second demo mark, the vase. Always builds the bundled file, whatever `design.file` says | Nothing to check on your own mark; it is a second look at what artwork can do, and keeps more of the importer under the build check |
| `stamp_<name>` | One per stamp in the set. The complete stamp | Grip comfort (waist position and depth), that the groove falls under your thumb, and that the base preview reads correctly |
| `lock_coupon_ring` and `lock_coupon_plug` (from `holder.py`) | **Print these before any stamp or the tray whenever the lock values, material or printer have changed.** One tray pocket on its own, cut by the same code as the tray's, and the face end of a stamp: band, nubs, and a stub of waist to turn it by. Sized for the `lock_coupon_stamp` row; `--coupon-stamp medium` builds another size. Print the plug as exported, stub on the bed | Stand the plug nubs-down over the ring with the nubs above the slot mouths. (1) Does it drop to the ledge? If not, `holder_pocket_clearance` or `lock_slot_clearance` is too small. (2) Does it turn freely for most of the quarter turn and then tighten? Tight from the start means the slot roof printed low: raise `lock_ramp_drop`. (3) At the stop, does it hold when the ring is turned over and shaken, and still undo by hand? Falls out or rattles: raise `lock_preload`. Will not reach the stop, or needs pliers to undo: lower it. (4) Did the nubs' sloped undersides and the slot roofs print cleanly without support? (5) The short groove on the plug's side should end up at the back, opposite the mouth it did not come in through |
| `holder` (from `holder.py`) | The tray | Each stamp drops in face down with its nubs in the slot mouths, turns clockwise a quarter turn, tightens over the last few degrees and stops with the mark upright; locked, the tray can be turned over. Too loose or too tight at the stop is `lock_preload`; binding on the way in is `holder_pocket_clearance` or `lock_slot_clearance` |

Each stage exports to `output/<project_name>_<stage>.stl`.

`face_size`, `stroke_width`, `relief_height` and `relief_mode` belong to
each stamp, so their flags default to "the stamp's own" and override it
for one run. Try sizes, fonts and marks without touching config, sending them to a scratch
directory so they don't clutter the viewer:

```bash
python stamp.py face_medium --stroke-width 0.8
python stamp.py face_small --face-size 22
python stamp.py face_medium --design-source text --text "JM" --font Rockwell --font-kind bold
python stamp.py face_medium --design-source text --font-path "/System/Library/Fonts/Supplemental/Savoye LET.ttc" --design-embolden 0.3
python stamp.py stamp_large --face-shape square --relief-mode recessed
```

## Parameters

All parameters live in [`config.json`](config.json) — the single source of
truth shared by all scripts in this project. `config.json` is self-documenting
via its key names and `_key` comments. Do not duplicate parameter values or
detailed key descriptions here.
CLI flags override config values for one-off tweaks.
