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
  tool produces for a ring, a letter O, or a dot in a leaf.
- `dxf` — the same, through cadquery's DXF importer.

Whatever the source, the mark is centred and scaled to fill the face inside
`design_margin` (inside the circle on a round face, the square on a square
one), mirrored left-right so the impression reads correctly, and extruded
straight up from the face with a small chamfer on its outer edges so it
releases from the clay. A true drafted wall was tried and dropped: OCC's
tapered prism fails on ordinary glyph outlines (the G of Futura Bold), so
the chamfer is the release feature. `relief_mode` picks whether the mark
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

## Reference

None yet. The sample artwork in `artwork/sample_mark.svg` exists to
exercise the importer and is meant to be replaced by the potter's own mark.

## Build stages

| Stage | What it produces | What to check |
|-------|-----------------|---------------|
| `face` | A thin plate with the finished face on top: rim chamfer and mark, nothing else | Press it into a slab of clay. Does the mark read? Are the thinnest strokes there? Does it release cleanly, or do you want a bigger `relief_edge_chamfer` or a bolder design? |
| `sample_art` | The same plate with the mark from the SVG file instead of the text | That your artwork imported as you drew it: holes where you expect holes, nothing missing, nothing filled in |
| `stamp` | The complete stamp | Grip comfort (waist position and depth), that the groove falls under your thumb, and that the base preview reads correctly |

Each stage exports to `output/<project_name>_<stage>.stl`.

Try fonts and marks without touching config, sending them to a scratch
directory so they don't clutter the viewer:

```bash
python stamp.py face --text "JM" --font Baskerville --font-kind regular
python stamp.py face --design-source svg --design-file artwork/my_logo.svg
python stamp.py stamp --face-shape square --face-size 28 --relief-mode recessed
```

## Parameters

All parameters live in [`config.json`](config.json) — the single source of
truth shared by all scripts in this project. `config.json` is self-documenting
via its key names and `_key` comments. Do not duplicate parameter values or
detailed key descriptions here.
CLI flags override config values for one-off tweaks.
