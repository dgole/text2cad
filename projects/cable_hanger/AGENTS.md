# Cable Hanger

## Description

A wall-mounted bar that cables hang from. It is an L bracket: a flat
mounting plate (adhesive strips against a wall or bench edge) with a shelf
sticking out at 90°. The shelf has a row of keyhole slots open to the
front edge. Push the cable in from the front with the plug above the shelf,
let go, and it drops a little and hangs from its plug. The hole is smaller
than the plug body, so the plug is what holds it; the slot is slightly
narrower than the cable jacket so a cable can't walk forward off the shelf.

Two keyhole sizes repeat along the bar: small for USB-A / USB-C, large for
Ethernet and HDMI. The web between each pair of keyholes carries a
triangular gusset rib down the plate, so the comb between the holes is
also the bracing. Rib height follows a cosine wave along the bar, full
height at both ends and at the centre and short at the quarter points,
with thickness scaling to match. Besides looking the part, it means no
two neighbouring ribs stop on the same layer: if they all did, that
layer line would be where the plate cracks under load.

**Print orientation:** keyhole face down on the bed, plate and ribs rising
from it. Nothing overhangs, the holes come out round, and the shelf's
layers run along the shelf — the direction the cable load pulls on it.
Flip it over to mount (plate below the shelf, ribs underneath). Elephant's
foot lands on the slot mouths, so slot widths are tuned by the coupon
print, not the spec sheet. PLA is fine: loads are grams and nothing flexes.

## Reference

No photos yet. Keyhole sizes come from typical jacket and plug dimensions
and are marked PLACEHOLDER in `config.json`; caliper a USB-C jacket and
plug and an Ethernet jacket before the full bar.

## Build stages

| Stage | What it produces | What to check |
|-------|-----------------|---------------|
| `coupon` | ~50 mm section with plate, ribs sampling the wave (full, thin, full, thin, full), and four keyholes: small hole with two slot widths, large hole with two slot widths | Push real cables in from the front. Which slot lets the jacket through without a fight but doesn't let it slide out? Does a USB-C plug sit on the small hole without slipping through? Does an RJ45 / HDMI plug sit on the large hole? Do the thin fins print cleanly? |
| `bar` | The full-length bar, `bar_pattern` repeated as many times as fits, centred | Overall length against the wall space; cable count. |

Each stage exports to `output/<project_name>_<stage>.stl`.

## Parameters

All parameters live in [`config.json`](config.json) — the single source of
truth shared by all scripts in this project. `config.json` is self-documenting
via its key names and `_key` comments. Do not duplicate parameter values or
detailed key descriptions here.
CLI flags override config values for one-off tweaks.
