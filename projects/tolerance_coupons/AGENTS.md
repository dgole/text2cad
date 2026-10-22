# Tolerance coupons

## Description

A suite of small labelled test strips that measure how this printer and
material actually print fits: round pegs in holes (vertical and horizontal
axis), rectangular tabs in slots (with and without a lead-in chamfer),
press fits, minimum walls and gaps, and cantilever snap beams. Print once,
try the mating parts by hand, measure with calipers, and write the results
into [`results.json`](results.json). Every other project in this repo then
designs against those numbers instead of the 0.3–0.5 mm rule of thumb.

Every strip runs along X with its steps at a fixed pitch, a debossed label
under each step, and a title standing on end at the left so the strip is
still identifiable a week later. All labels are the **per-side** nominal
clearance: a hole labelled `+0.3` around a 6 mm peg is 6.6 mm across.

Nothing hangs below Z=0 and nothing needs supports. Print every part as
exported; a brim on the peg and tab pads does no harm.

## Reference

None. The reference is the printer itself. Record which printer, material,
nozzle and layer height each set of results came from in the profile.

## Build stages

| Stage | What it produces | What to check |
|-------|-----------------|---------------|
| `peg_holes` | Strip of 8 vertical through-holes, -0.1 to +0.6 per side | **Print first.** Labels legible? Steps in the right order? Holes round? |
| `peg` | One 6 mm peg on a labelled pad | Goes with `peg_holes`, `peg_holes_horizontal`, `press_holes`. Print two. |
| `peg_holes_horizontal` | Bar with 8 holes whose axis is parallel to the bed | How oval the bridged roof makes them; compare with the vertical strip |
| `press_holes` | Thicker strip, 7 holes from 0.00 to -0.30 per side | Which interference holds a peg, which cracks the strip |
| `tab` | One 8 × 3 mm tab on a labelled pad | Goes with both slot strips |
| `tab_slots` | Strip of 8 through-slots, square mouth | Sliding fit of a rectangular tab |
| `tab_slots_chamfered` | Same slots with a 45° lead-in at each mouth | What the chamfer buys in ease of entry |
| `walls` | 9 free-standing walls, 0.4 to 2.0 mm | Thinnest wall that prints solid and stands straight |
| `gaps` | 9 through-slots, 0.2 to 1.0 mm | Narrowest gap that stays open |
| `snap_beams` | 7 cantilever beams, 0.8 to 2.0 mm thick, identical hook heads | Which thickness clicks in and survives cycling |
| `snap_receiver` | Small plate with one window every beam head fits | Goes with `snap_beams`; test one beam at a time |

Each stage exports to `output/tolerance_coupons_<stage>.stl`.

Print order: `peg_holes` and two `peg` first (about ten minutes). If the
labels read and the steps make sense, print the rest. Ask for material and
nozzle before printing `walls` and `gaps`: their ranges are placeholders
sized for a 0.4 mm nozzle.

## Worksheet

Work through the strips in this order. Each fit series is walked from the
tight end to the loose end and you write down the label of the **first**
step at which the fit reaches each state:

- **won't go** — cannot be started by hand
- **press** — goes in with firm thumb pressure or a tap on the table, and
  stays put when you pull with your fingers
- **slides** — goes in and out by hand with no wobble
- **loose** — rattles, or can be tilted in the hole

Use the peg's pad as the thing you push and pull by. Push a stuck peg back
out from the far side; all holes and slots go right through.

### 1. `peg_holes` + `peg` (vertical holes)

1. Read the labels. If any are unreadable, stop and say so; the rest of the
   suite uses the same text.
2. Calipers on the peg, mid-length, at two angles 90° apart. Write the mean
   as `peg_measured_diameter`. If the two readings differ by more than
   0.05 mm, note it.
3. Inside jaws in the `0.0` hole, top of the strip, at two angles. Write the
   mean as `hole_measured_diameter_at_zero`.
4. Try the peg in each hole from `-0.1` to `+0.6`. Record `first_press`,
   `first_slides`, `first_loose`. Try the second peg in the two holes either
   side of `first_slides` to see if the two pegs agree.

### 2. `peg_holes_horizontal` (horizontal holes)

1. Inside jaws in the `0.0` hole: measure across the bar (width) and up and
   down (height). Write both. The roof of each hole is a bridge and usually
   sags, so height is normally the smaller.
2. Try the peg in each hole from `-0.1` to `+0.6`, pushing straight in from
   the front face. Record the three thresholds. Note in `notes` whether the
   peg had to be forced past a sagging roof rather than a tight wall: it
   feels like a scrape at the top rather than an even grip.

### 3. `press_holes` (interference)

1. Start at `0.00` and work toward `-0.30`. Push the peg in with your thumb.
   If it will not go, stand the pad on the table with the strip on top and
   press down on the strip with the heel of your hand. No hammers.
2. Once it is home, pull it out by the pad with your fingers. Write the
   largest label (least interference) at which it would **not** pull out as
   `first_holds`.
3. Look at the strip around each hole for whitening or a crack, and at the
   peg for shavings. Write the label of the last hole where the peg went
   fully home with no damage as `last_goes_in`. If everything went in
   undamaged, write `-0.30`.

### 4. `tab` + `tab_slots` + `tab_slots_chamfered` (rectangular tabs)

1. Calipers on the tab, mid-length: the wide way (nominal 8) and the thin
   way (nominal 3). Write both.
2. Try the tab in each slot of `tab_slots`, `-0.1` to `+0.6`, wide way
   along the strip's short direction so it matches the slot. Record the
   three thresholds.
3. Repeat on `tab_slots_chamfered`. Record the same three thresholds under
   `tab_slot_chamfered`. In `notes`, say whether the chamfer changed how
   easily the tab *starts* into a slot as opposed to how it *fits* once
   in; that is what a lead-in chamfer is for.

### 5. `walls` (minimum wall)

No calipers needed.

1. Hold the strip up and look along each wall. `min_wall_solid` is the
   label of the thinnest wall that is one continuous wall, no gaps, no
   missing sections at the top.
2. Flick each wall with a fingernail. `min_wall_upright` is the thinnest
   wall that is straight, does not wave, and springs back without folding.

### 6. `gaps` (minimum gap)

1. Hold the strip up to a light. `min_gap_open` is the label of the
   narrowest slot with daylight all the way through.
2. Slide a sheet of printer paper (about 0.1 mm) into each slot from
   `min_gap_open` upward. `min_gap_clean` is the narrowest slot the paper
   passes through freely with no strings or bridged-over spots. If a
   0.2 mm feeler is to hand, use it instead and say so in `notes`.

### 7. `snap_beams` + `snap_receiver` (cantilever snap)

Every beam ends in the same hook head, so any beam fits the one window.
Hold the receiver in one hand by its edges with the window over empty air.

1. For each beam from `0.8` to `2.0`: push its head down through the window
   until it clicks, then pull the spine straight up. `thinnest_clicks` is
   the thinnest beam that gave an audible click and held that pull.
2. To release, push the head sideways from under the plate, toward the
   beam's flat side, and lift.
3. For each beam that clicks, do ten in-and-out cycles. Look at the root
   of the beam where it meets the spine for whitening or a crack.
   `thinnest_survives_10_cycles` is the thinnest beam with none.
4. `thickest_by_hand` is the thickest beam you could push home without a
   tool and without feeling the spine start to twist.

### Recording

Copy the `PLACEHOLDER` profile in `results.json`, name it
`<printer>_<material>_<nozzle>` (for example `mk4_pla_0.4`), fill in the
printer block and every measurement, and delete the placeholder. The
`coupon_geometry` block is what was printed; leave it as it is unless the
coupons were printed from a changed `config.json`, in which case copy the
new values in. It is a record of what the numbers were measured on, not a
live value.

## Using the numbers

A future project reads the profile matching the printer and material it
will be printed on, and states which profile it used in its own
`config.json` (a `fit_profile` key holding the profile name). Read it
inline; promote a loader to `cad/` once a second project needs one:

```python
import json
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent
FITS = json.loads((REPO / "projects/tolerance_coupons/results.json").read_text())
FIT = FITS["profiles"][CFG["fit_profile"]]
```

Every threshold is the first labelled step that reached a state, so the
true transition lies between that step and the one before it. Margins
below are one step.

| You want | Use | Margin |
|----------|-----|--------|
| Sliding fit, round peg, vertical hole | `peg_vertical.first_slides` | +0.1 for anything that must never bind (warp, a long engagement); +0.0 for a short locating peg |
| Sliding fit, round peg, horizontal hole | `peg_horizontal.first_slides` | +0.1. The difference between horizontal and vertical `first_slides` is the ovality allowance; add it to any horizontal hole you cannot test |
| Drop-in or hinge fit that must never grip | `first_loose` of the matching series | none |
| Sliding tab in a slot (mini_rack style joint) | `tab_slot.first_slides`, or `tab_slot_chamfered.first_slides` if the slot mouth has a lead-in | +0.1. If the chamfered strip started one step earlier, put a chamfer on every slot mouth you design |
| Press fit that stays put | Halfway between `press_fit.first_holds` and `press_fit.last_goes_in` | none; if `last_goes_in` is `-0.30`, use `first_holds - 0.05` |
| Locating peg glued in | `peg_vertical.first_press` | none |
| Cantilever snap beam thickness | `snap.thinnest_survives_10_cycles` | +0.2 (one step), never above `thickest_by_hand`; keep length, height and catch depth as recorded in `coupon_geometry`, or scale the deflection with `(catch_depth / length²)` |
| Thinnest wall | `walls.min_wall_upright` | round up to a whole number of nozzle widths for anything load-bearing |
| Narrowest gap something must pass through | `gaps.min_gap_clean` | +0.1 |

Fits scale with size only roughly: small holes shrink more than big ones,
and a 20 mm peg is not a 6 mm peg. Treat a measured clearance as good for
features within a factor of two of the coupon's, and print a one-off
coupon at the real size for anything outside that.

## Parameters

All parameters live in [`config.json`](config.json) — the single source of
truth shared by all scripts in this project. `config.json` is self-documenting
via its key names and `_key` comments. Do not duplicate parameter values or
detailed key descriptions here.
CLI flags override config values for one-off tweaks.
