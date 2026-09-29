# Lathe jaw holder

## Description

Wall-mounted holder for midi-lathe chuck jaws. One part: a flat plate with
two rows of 45° zigzag walls. Screwed to the wall through the four corner
holes, the walls become horizontal V-shaped ledges and each jaw of a set
rests in a V (four V cradles = one four-jaw set). Triangular cutouts
lighten the plate wherever the margin rules allow.

This is a parametric rebuild of the reference STL. With reference values in
`config.json` the rebuild matches it to within 0.2 % by volume. The reason
for rebuilding is `ledge_projection` — how far the ledges stick out — which
the reference fixes at 0.9 in and the human wants longer.

Prints flat, plate down, walls up, no supports. The only fillet is on the
underside face of each ledge (a gusset when wall-mounted); the cradle face
is left sharp so a jaw sits flush in the corner.

## Reference

`reference/midi_lathe_jaw_holder_v2.stl` — the original (inch-designed)
part. Everything in `config.json` was measured from it by slicing the mesh.

## Build stages

| Stage | What it produces | What to check |
|-------|-----------------|---------------|
| `cradle` | One V cradle on a minimal plate, full ledge projection | Hang a jaw on it: does it seat in the V, and does the longer ledge hold it without tipping? |
| `holder` | The complete plate with both rows, cutouts and mounting holes | Hole spacing against the wall, jaws in all four cradles |

Each stage exports to `output/lathe_jaw_holder_<stage>.stl`.

Preview variants for the viewer are built with the CLI flag, e.g.
`python holder.py holder --ledge-projection 38.1 -o <scratch>`.

## Parameters

All parameters live in [`config.json`](config.json) — the single source of
truth shared by all scripts in this project. `config.json` is self-documenting
via its key names and `_key` comments. Do not duplicate parameter values or
detailed key descriptions here.
CLI flags override config values for one-off tweaks.
