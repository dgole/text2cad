# pottery_stamp

## Description

A potter's mark stamp: a hand-held body with the maker's mark on one end,
pressed into leather-hard clay to sign a piece. The body and the mark are
independent, so one project serves any potter: change `design` in
`config.json` and nothing else moves.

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

**Current draft:** this mark at `stroke_width` 1.0 on a 30 mm round face.
The mark comes out 19 mm across with the line 1.4 times heavier than she
drew it; faithful weight would be 0.72 mm at this size. Its three loops
are all large (10 to 18 mm² open area), with no tight curls to fill in,
which is why it prints and stamps so readily. Not yet printed.

**Test prints (December 2026).** Face coupons in several fonts all
printed and pressed cleanly, script included, with every detail coming
through. Sharp relief edges were judged better than chamfered ones.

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
| `face` | A thin plate with the finished face on top: rim chamfer and mark, nothing else | Press it into a slab of clay. Does the line read, do the loops stay open, does it release cleanly? `stroke_width` and `face_size` are the two dials |
| `sample_art` | The same plate with the first demo mark, the leaf in a ring. Always builds the bundled file, whatever `design.file` says | Nothing to check on your own mark; it keeps the filled-shape importer under the build check |
| `sample_vase` | The same plate with the second demo mark, the vase. Always builds the bundled file, whatever `design.file` says | Nothing to check on your own mark; it is a second look at what artwork can do, and keeps more of the importer under the build check |
| `stamp` | The complete stamp | Grip comfort (waist position and depth), that the groove falls under your thumb, and that the base preview reads correctly |

Each stage exports to `output/<project_name>_<stage>.stl`.

Try fonts and marks without touching config, sending them to a scratch
directory so they don't clutter the viewer:

```bash
python stamp.py face --text "JM" --font Rockwell --font-kind bold
python stamp.py face --font-path "/System/Library/Fonts/Supplemental/Savoye LET.ttc" --design-embolden 0.3 --relief-edge-chamfer 0
python stamp.py face --stroke-width 0.8
python stamp.py face --design-source text --text "LG" --font Futura --font-kind bold
python stamp.py stamp --face-shape square --face-size 28 --relief-mode recessed
```

## Parameters

All parameters live in [`config.json`](config.json) — the single source of
truth shared by all scripts in this project. `config.json` is self-documenting
via its key names and `_key` comments. Do not duplicate parameter values or
detailed key descriptions here.
CLI flags override config values for one-off tweaks.
