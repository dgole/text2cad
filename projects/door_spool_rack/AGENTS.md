# Door Spool Rack

## Description

An over-the-door filament spool holder in two part types. The **anchor**
clips over the top of the door with the same U-channel as `door_hook`
(door channel dimensions carried over, already print-confirmed on that
door). Its front wall ends in a foot that steps forward off the door with
an upright tongue on its end. A **link** starts at its top with a hook, a
small inverted U, that drops over that tongue the same way the anchor
drops over the door. The link lies flat against the door as a plate,
carries one spool on a flat level peg with a stop nub at its tip, and
ends in the same foot and tongue so the next link hangs off it. Print
one anchor and one link per spool.

Every part is a side profile drawn in XY and extruded in Z for the width,
so it prints flat with the layers running along the profile. The foot,
the hook bridge and the peg root are all loaded in the strong direction.

**The joint.** Weight passes hook bridge to tongue top, like a chain of
hooks. Each spool's lever arm tries to pull the top of its link away from
the door and push the bottom in; the hook's tail drops into the slot
behind the tongue and bears on its back face, and the bottom of the link
presses on the door. The tongue is barbed: its head overhangs toward the
door and the tail ends in a toe tucked under it, so a link cannot lift
off (pulling a spool off a peg can't unhook anything). Links slide on and
off sideways along the door, the width of the part, and a detent locates
them: a rib with 45-degree ramps under the hook's bridge clicks into a
groove across the tongue top at mid-width. Pushing a link sideways has to
lift it by the rib height up the ramp, so it takes a push about equal to
the load on that joint. Setting `hook_barb` to 0 gives the plain tongue
that lifts off; `detent_rib_height` 0 removes the detent. All joint
numbers come from one `Joint` class shared by the anchor, links and
coupons.

The rib and groove are the only features that vary along the width, so
the parts are no longer pure extrusions. In the print they are a bump and
a slot on vertical walls at mid-height, nothing on the bed.

**Checks in the script.** The link refuses to build if the spool would
not fit between the hook arm above it and the next link's bridge below
it. The anchor refuses to build if `spool_count` spools would bend its
foot or the top link's hook arm past the PLA creep limit, and if the back
wall's spring preload would. The peg's height on the plate is derived:
the spool hangs centred in that free span.

**How the spool sits on the peg.** The peg is a flat blade as wide as the
part, so a round bore does not rest on the middle of its top edge: it
rests on the blade's two top corners, where the bore circle is only
sqrt(r^2 - (w/2)^2) above the spool's centre (17.9 mm for a 50 mm bore
on a 35 mm blade, not 25). And on a tilted peg the corners at the
spool's outer face are the high ones, so the spool sits higher still by
spool_width times tan(tilt). The script models both. That is why the
peg is level: an 8 degree tilt costs 11 mm of span the link doesn't
have on a 256 mm bed. The nub at the tip retains the spool instead; it
rides up the nub's 45 degree ramp going on and has to be lifted 3 mm to
come off.

**The anchor stage also proves the joint.** It seats a link on its own
tongue in CAD and tries to move it: down, away from the door and (with
the barb) up must all collide; sideways must hit the rib; risen by the
rib height it must slide freely. A joint change that breaks any of these
fails the anchor build.

Material: PLA. Peak sustained stress in the load path is about 6 MPa at
the anchor's foot with five spools.

## Reference

- Door channel measured and printed under `door_hook` (2026-09-28).
- Spool measured 2026-09-30: 200 mm diameter, 50 mm bore, 65 mm wide.

## Build stages

| Stage           | What it produces                                     | What to check                                                    |
|-----------------|------------------------------------------------------|------------------------------------------------------------------|
| `coupon_tongue` | Bottom of a link: plate stub, foot, tongue (12 wide) | **Print first, with `coupon_hook`.** Hook slides onto the tongue sideways and clicks into the middle; hangs; cannot be lifted or pulled off; needs a firm push to slide out |
| `coupon_hook`   | Top of a link: hook and plate stub (12 wide)         | Goes with `coupon_tongue`                                        |
| `anchor`        | The door clip with the tongue at its bottom          | Slides over the door, door closes, first link hangs true         |
| `link`          | One spool link, 249 mm long                          | Spool slides on over the nub and clears the joints above and below with 4 mm each; chain hangs flat against the door |

Each stage exports to `output/door_spool_rack_<stage>.stl`.

## Parameters

All parameters live in [`config.json`](config.json) — the single source of
truth shared by all scripts in this project. `config.json` is self-documenting
via its key names and `_key` comments. Do not duplicate parameter values or
detailed key descriptions here.
CLI flags override config values for one-off tweaks.

## History

- 2026-09-29: project started. First joint was an upward-opening cup on
  the link with a bar from the part above dropped into it. That does not
  hang: the cup floor is under the bar, so the link supports the anchor,
  not the other way round. The human caught it from the drawing. Replaced
  with the tongue-and-hook joint and verified by collision test in CAD.
  Then barbed the tongue so links can't lift off; the foot went from 4 to
  5 mm because the barb moves the tongue further from the door.
- 2026-09-30: barbed coupons printed; they slide on and hang well but
  nothing locates them sideways. Added the rib-and-groove detent, and
  gave the toe and the arm room to rise over the rib. First cut at 0.8 mm
  rib was judged too subtle before printing; raised to 1.5 mm with a
  4 mm crest, head 3.5, tongue 8.5. Coupons printed at both sizes; the
  1.5 mm rib clicks and holds the way the human wanted. Joint locked in.
- 2026-09-30: anchor and first link printed. The spool jammed on the hook
  arm sliding in, by about a centimetre. Causes, found by modelling the
  spool as a ring on the peg and intersecting: the bore is 50 not the 55
  placeholder; the bore sits on the blade's corners, not its top edge
  (7 mm higher than assumed); on the 8 degree peg it sits on the corners
  at the spool's outer face (9 mm higher again); and the next link's
  bridge sits 3.5 mm above the tongue, which the span ignored. Fixes:
  peg levelled with a 3 mm tip nub for retention, seat and bridge
  modelled in the peg placement, pitch 228 to 232, bridge 4 to 3.5, arm
  4 to 5 (it was at the creep limit with five spools; now checked). Link
  is 249 mm, at the bed limit. Not yet reprinted.
