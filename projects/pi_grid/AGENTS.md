# pi_grid

## Description

A desk-standing relief of the decimal digits of pi. The first `grid_size`²
decimals (1 4 1 5 9 ..., no leading 3, no decimal point) sit in a square
grid on a flat plate, read left to right then top to bottom. Each digit's
glyph is extruded straight up from the plate or cut straight down into it
by an amount set by its value: 5 through 9 rise in equal steps to a 9 at
full height, 0 through 4 sink in equal steps to a 0 at full depth, so the
plate top is the midpoint of the scale. The split point is one config
number; setting it to 1 gives the earlier layout where only zeros are
engraved.

The digits are computed at runtime (Machin's formula on the `decimal`
module), so the piece re-plans itself from `grid_size` alone: set it to 12
and you get the first 144 decimals with the plate sized to suit. A height
curve exponent reshapes the value-to-height mapping without touching the
layout, and the font is any family installed on the machine.

**Print orientation:** flat, glyphs up. Every feature is a vertical
extrusion, so there are no overhangs and no supports. Wall mounting is a
later concern (tape or a frame); there is no keyhole and no tilt.

## Reference

None yet. The intended bed is 256 x 256 mm; the default panel uses well
under that.

## Build stages

| Stage | What it produces | What to check |
|-------|-----------------|---------------|
| `ladder` | The digits 0–9 in order on a small plate, each at its own height, the 0 engraved | Stroke width of the chosen font, whether one height step is legible by eye, whether the thin 1 survives handling, whether the engraved 0 reads |
| `panel` | The full grid | Overall proportions, cell spacing, plate margin |

Each stage exports to `output/<project_name>_<stage>.stl`.

Font candidates go into the viewer as `output/pi_grid_ladder_<font>_preview.stl`
built with `--font` / `--font-kind` overrides; delete them once a font is
chosen and locked into config.

## Parameters

All parameters live in [`config.json`](config.json) — the single source of
truth shared by all scripts in this project. `config.json` is self-documenting
via its key names and `_key` comments. Do not duplicate parameter values or
detailed key descriptions here.
CLI flags override config values for one-off tweaks.
