# Bottle Tree

## Description

A homebrew bottle drying tree: rinsed bottles hang neck-down on pegs
around a central pole. Instead of the usual stack of nine-peg discs, the
pegs sit on a **phyllotaxis spiral**, one peg per node, each rotated by
the golden angle from the one below and a fixed rise higher. That is how
a plant spaces leaves on a stem, and it is the same packing problem: no
peg ever shadows another, the stagger between "tiers" comes free, and the
clearance check shows it packs bottles about 12 mm of pole apart against
20 mm or more for a plain 9-per-turn helix.

The pole is one **segment** printed N times. A segment is a hollow column
with `pegs_per_segment` pegs, a tapered plug on top and a matching socket
underneath. The plug carries a key rib, the socket a slot, and the rib sits
at `pegs_per_segment × peg_angle_step_deg` from the slot, so stacking any
segment on any other continues the spiral. The taper seats like a lathe
centre: it self-centres, takes up print slop, and the socket is cut deeper
than the plug so the taper, not the shoulder, carries the fit. A tall
stack therefore stands straight instead of accumulating a wobble at every
joint. The segment height is derived in code: the rises between pegs plus
room for the first and last peg's root and drain slot inside the column.

**Pegs** are cruciform, turned 45 degrees so the cross is an X: the bottle
rides on two fin edges, air gets past the neck through four valleys, and
water runs down the bottom valley to the wall. A drain slot through the
wall right under each root takes it into the hollow core; the core drains
through the plug bores into the base dish, which has notches at the foot
of its boss. At a 45 degree peg angle the underside prints without
supports, so everything prints upright as exported.

The end of each peg **turns up** like a coat hook, straight up from a
bend. The tip is the same cruciform section as the rest of the peg: the X
is symmetric about the plane it bends in, so the two legs are cut on the
plane bisecting the bend and meet fin to fin, a mitre. It is vertical, so
it prints with no overhang. The hook is what the bottle's inner shoulder
rests on. It costs room in the neck: seen end-on the peg is now the X
with the tip standing above it, and the bottle has to pass over both. The
script measures the smallest bore that view fits in, on the built solid,
and refuses to build if it leaves less than 1 mm per side in the bottle
bore. That check is why the pegs are 11 mm wide rather than the 13 mm a
straight peg allowed, and why the tip is 11.5 mm rather than a full half
inch.

**Checks in the script.** Every segment build runs the bottle clearance
check on a three-segment stack with bottles modelled as capsules (neck
then body) hung `bottle_hang_droop_deg` below the pegs, and refuses to
build below `bottle_clearance`. It then seats a copy of the part on its
own plug in CAD and proves the joint: nothing overlaps at the nominal
pitch, a 4 degree twist hits the key, pushing 1 mm past the seat binds
the taper. The coupon runs the same proof. Bed height and footprint are
checked on every printable stage.

Material: PLA. Peg root bending stress with a full wet bottle is about
4 MPa at the 11 mm width; the column carries under 0.1 MPa.

**Open questions.** Bottle dimensions are spec-sheet placeholders. The
upturned tip lifts the point the bottle rests on, so a bottle should hang
a few degrees closer to the peg's angle than a straight peg would hold
it; `bottle_hang_droop_deg` is still the unmeasured placeholder and the
coupon is what measures it. The
assembled 48-bottle preview is 880 mm tall and 450 mm across on a 240 mm
dish, which is at the bed limit; if it feels tippy with bottles on, the
base wants ballast or three printed legs. Stretch goals discussed and not
built: a shock cord through the core (tent-pole storage), a lazy-susan
base, and a recess in the cap for a squirt-rinser.

## Reference

None yet. Bottle numbers in `config.json` are marked PLACEHOLDER; measure
a real bottle (length, body diameter, lip outside diameter, mouth bore,
distance from mouth to full body diameter) before the segment print.

## Build stages

| Stage          | What it produces                                          | What to check                                                                                                                   |
|----------------|-----------------------------------------------------------|---------------------------------------------------------------------------------------------------------------------------------|
| `coupon`       | One peg on a 45 mm stub with the plug and socket           | **Print two first.** They stack with one spiral step between the pegs; the key only goes one way; the taper seats firmly with a visible gap under the shoulder; a bottle threads over the upturned tip without forcing, slides down and hangs; note how far below the peg it droops |
| `segment`      | The repeating segment, six pegs                            | Stacks on a coupon or another segment; six bottles hang clear of each other and of the next segment's bottles                    |
| `base`         | Drip dish with the first plug                              | Segment seats on it; water poured in the core comes out the notches; stability with a loaded stack                             |
| `cap`          | Closes the top plug                                        | Seats; looks finished                                                                                                           |
| `tree`         | Preview of `tree_segments` segments on the base, not a print | Viewer only: the spiral runs continuously across joints                                                                      |
| `tree_bottles` | The same with a bottle on every peg                        | Viewer only: packing and overall size                                                                                           |

Each stage exports to `output/bottle_tree_<stage>.stl`.

## Parameters

All parameters live in [`config.json`](config.json) — the single source of
truth shared by all scripts in this project. `config.json` is self-documenting
via its key names and `_key` comments. Do not duplicate parameter values or
detailed key descriptions here.
CLI flags override config values for one-off tweaks.

## History

- 2026-10-22: project started. Packing study before any geometry: with the
  placeholder bottle at 45 degrees the golden-angle spiral clears at 12 mm
  of rise per bottle while a 40 degree helix needs more than 20 mm, since
  neighbours 40 degrees apart sit at nearly the same height. First cut of
  the preview stacked segments at height minus the seat gap; the taper
  seats with the faces the seat gap apart, so the pitch is height plus the
  gap. Fixed, and the stacking proof added so it cannot recur.
- 2026-11-26: pegs given an upturned tip at the human's request. First
  cut was a 6 mm round finger, half an inch straight up; on the 13 mm peg
  that needed a 16.3 mm bore against a 17.5 mm bottle mouth, so the peg
  went to 11 mm. The human then asked for the cross to carry round the
  bend instead of a finger. Replaced with a mitred cruciform tip and the
  finger code removed. A full cross is fatter than the finger, so half an
  inch needs 16.0 mm; the tip is 11.5 mm (15.18 mm). The threading check
  now measures the tessellated solid instead of using a formula, which
  agreed with the formula to 0.01 mm on the shapes both cover.
  `peg_length` now means the length along the path including the tip.
  Not yet printed.
