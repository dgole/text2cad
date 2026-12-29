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
segment on any other continues the spiral. **The shoulders carry the
fit:** the upper segment's bottom face, printed on the bed, sits flat on
the lower one's shoulder, so the joint closes with no gap, the stack's
height is the segments' heights added up, and each segment is squared to
the one below on a ring the full width of the column. The plug only
centres it: the socket is cut a little larger than the plug, and three
thin pointed crush ribs along the plug squash on first assembly to take
up that play. The socket's mouth is chamfered so a flared first layer
cannot hold the shoulders apart. (The first joint seated on the taper
with a gap under the shoulder; see History.) The segment height is derived in code: the rises between pegs plus
room for the first and last peg's root inside the column.

**Pegs** are cruciform, turned 45 degrees so the cross is an X: the bottle
rides on two fin edges, air gets past the neck through four valleys, and
water runs down the bottom valley to the wall and on down the outside
of the column into the base dish. There are no drain slots: they were
removed (see History). The column is still hollow, which saves plastic
and leaves room for a shock cord. At a 45 degree peg angle the underside prints without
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
own plug in CAD and proves the joint: at the nominal pitch only the
crush ribs' crests overlap, by about the volume they are meant to give
up; a 4 degree twist hits the key; pushing 1 mm past the seat runs into
the shoulder. The coupon runs the same proof. Bed height and footprint are
checked on every printable stage.

Material: PLA. Peg root bending stress with a full wet bottle is about
4 MPa at the 11 mm width; the column carries under 0.1 MPa.

**Folding arms (experiment, `hinge.py`).** The tree stores badly because
arms jut out in every direction. The experiment makes each arm a separate
part on a hinge so it swings up against the column. Two ears on the
column carry a stub axle each, facing each other. The arm's root has
three prongs: a rigid centre tongue that runs back to a heel, and a
spring blade either side of it with a closed hole near its free end.
Pushed down between the ears, the stubs press the blades in toward the
tongue until the holes reach them. Swung down, the heel lands on a flat
stop face and a bottle's weight holds it there. The rule the design
follows: **the spring flexes at right angles to the load.** The blades
are thin side to side and deep top to bottom, so the bottle bends them
the stiff way. The stubs are **reverse-tapered** (the human's idea):
each is a cone, widest at its tip, and the holes widen inward to match,
so a loaded blade sits hooked under the tip and would have to climb the
cone against the load to come off. Hard to slide off matters more than
easy to slide on. It is a cone all round, not a lip on one side, because
the holes turn with the arm. The price is play: a hole has to pass the
wide tip, so an unloaded arm is loose by the lip plus the clearance. The
stubs are set off the pivot by that play, toward where the load bears,
so the loaded arm still lands at the peg angle. A slice off the top of
each tip is the ramp the blades' ends ride down on the way in; the
script checks it is well round from where the load bears. The root
prints wider than the gap between the ears by `hinge_side_preload` a
side (negative clearance, also the human's idea), so seated blades stay
sprung against the ears: no side play, and the spring pushes each blade
out along its stub. The ears stand tall above the stubs so the ears
press the blades in on the way down before the blade ends reach the
stubs. The stubs are longer than the blades are thick: the extra pokes
into the slot and bears on nothing, but it is further a blade has to
travel to come off. The slot width is a number in config, set from the
print in hand, not worked out from the stub length; the script's
stiff-beam estimate says the blade ends reach the tongue before the
holes clear the stubs, and it only reports that. The fork length is
what a bottle needs, not what the strain limit would like. The arm
prints
lying down with its tip turned up, layers along the prongs. **Unsolved:** a sideways push on the arm's tip is carried by
the blades against the ears, and an ear pressing on a blade presses it
off its own stub. The current numbers are the brute-force answer (long
stubs, thick blades, 1.9% strain to assemble); if the print still lets
go, the next idea is a pair of fins on the stop block that sit in the
slots when the arm is down, so the blades cannot move in while it is
loaded and are free again when it is upright. `hinge.py` refuses to build unless the bending stress in the
tongue, the blades and the solid root, measured on slices of the built
solid under `hinge_design_tip_load_n`, stays under 10 MPa, and the stub
stage proves the swing, the stop, the way in and that the seated arm is
captive. Nothing in `tree.py` uses the hinge yet. Putting it there means
re-running the bottle clearance (the pivot stands a bottle 14.5 mm
further out) and checking folded arms against each other up the spiral.
Known and left for a later round: the heel hangs 24 mm below the pivot
when the arm is folded, because the pivot is 14 mm off the stop face;
and the root is 19 mm wide, so a bottle's mouth stops at the front of
the root, 30 mm out from the pivot, leaving 59 mm of arm inside the
bottle. Also open: the play round the stubs (0.8 mm) that the lip costs;
the idea on the table is a stub that leans toward where the load bears
instead of a cone, a plain cylinder sheared over by the lip, which keeps
the hook on the loaded side and cuts the play to the hole's clearance.

**Hook hinge (experiment, `hook.py`).** The first folding-arm coupon,
kept as its own stages to compare in the hand with the fork. A pivot bar
bridges two ears on the column; the arm's root is a hook with a round
seat open on its underside, held on by a spring finger with a barb.
Swung down, a bottle's weight pulls the seat's solid back wall onto the
bar and presses the heel on the stop, so nothing in the load path
depends on the snap. The root is one piece 8.7 mm wide: no slots, no
pins to come off, and a sideways push has nothing to unlatch. Its one
known weakness is the bridge over the seat and the finger's pocket,
which is the arm's only connection to its heel; `hook.py` measures the
bending stress there on slices of the solid and refuses to build over
10 MPa. Its settings are the `hook_*` keys, separate from the fork's,
so nothing done to one moves the other. The script as first printed is
kept in `reference/hinge_hook_v1/`.

**The hook on the tree (`hook_segment`, previews `hook_tree` and
`hook_tree_folded`).** The same column, plug, socket and key as
`segment`, with a hinge in place of each fixed peg and its pivot on the
line the fixed peg's axis took. A hinge needs 21 mm of column below
its pivot for the stop face the heel lands on, and 5.5 above for its
ears; under the stop face there is only the sloped brace it prints on.
The segment is packed as short as that allows: the lowest hinge's stop
face ends on the bottom face, with its brace cut off flat because it
prints on the bed, and the highest hinge's ears end flush with the
shoulder. With eight hinges that makes 110.4 mm of column, which is also the stacking
pitch. The tree is not a uniform spiral: hinges rise 12 mm within a
segment and 26.4 mm across each joint. Closing that further means
either letting the lowest arm's heel rest on the segment below or
making the hinge shorter below its pivot; both were discussed and
neither is built. Any check of
one arm against another has to use the real stack, not n times the
rise. Each `hook_segment` build does that on solids for every pair of
hinges near enough to matter, with arms folded and lowered in every
combination, and checks a hung bottle against the other hinges and the
other bottles. As built: nothing overlaps; the tightest spot is 2.2 mm
between a folded arm and the hinge five up across a joint; an arm
leaning past vertical touches that hinge or the column at about 93.5
degrees, which is its stop; bottles are 15.5 mm apart at their closest.
Where a bottle's mouth rests
on a hinge (taken as the ears' noses, 24 mm out along the arm) is an
estimate until one is tried.

**Open questions.** Bottle dimensions are spec-sheet placeholders. The
upturned tip lifts the point the bottle rests on, so a bottle should hang
a few degrees closer to the peg's angle than a straight peg would hold
it; `bottle_hang_droop_deg` is still the unmeasured placeholder and the
coupon is what measures it. The
assembled fixed-peg preview (six segments of eight, 48 bottles) is 844 mm tall and 450 mm across on a 240 mm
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
| `coupon`       | One peg on a 45 mm stub with the plug and socket           | **Print two first.** They stack with one spiral step between the pegs; the key only goes one way; **the joint closes with no gap all the way round** when pushed down by hand, and how hard that push is; no sideways rattle once seated; it comes apart again; a bottle threads over the upturned tip without forcing, slides down and hangs; note how far below the peg it droops |
| `segment`      | The repeating segment, eight pegs                          | Stacks on a coupon or another segment; eight bottles hang clear of each other and of the next segment's bottles                    |
| `base`         | Drip dish with the first plug and six floor ribs           | Segment seats on it with no gap, not held up by a rib; how much the tree sways from its foot when the top is pushed; water poured in one bay finds its way round through the slots and pours out; stability with a loaded stack                             |
| `base_square`  | The plain drip tray as a 230 mm square: same floor, rim, boss and plug as `base`, four ribs to the corners | Not yet printed. Slide it toward the back-right of the plate so it misses the printer's reserved front-left corner. Corners stayed down on the bed; segment seats with no gap; water poured in one bay gets round through the slots and pours from a corner |
| `base_weighted` | Square slab base with the first plug and channels underneath for stick-on wheel weights | First pass, not printed. The channel ceilings bridged cleanly; a strip of weights drops into a channel and sits below the bottom face; segment seats with no gap; sway and stability against `base` |
| `base_weighted_cover` | Glue-in cover strip for one weight channel; print 12, flat as exported | Drops into a channel mouth, centres itself, sits just below the bottom face; base does not rock on the covers |
| `base_weighted_coupon` | Test piece for the weighted base: a 66 x 63 x 9 mm block of its slab with two real channels 50 mm long, and their two covers, in one file (three pieces) | **Print before `base_weighted`, at the base's settings, no brim.** The channel ceilings bridged without sagging into the channel; the 3 mm strip between the channels printed clean; a cover drops in, centres itself and sits just below the bottom face, not proud; a real weight fits the width and, stuck to the ceiling, leaves the cover free to seat; the block sits flat on a table with covers in |
| `cap`          | Closes the top plug                                        | Seats; looks finished                                                                                                           |
| `hinge_arm`    | Folding arm, prints lying down with its tip up (`hinge.py`) | **Print with `hinge_stub`.** Use a brim. Both slots are open their whole length; the blades are stiff (about 57 N each to press fully in); measure across the root, it should be 19.3 mm |
| `hinge_stub`   | Short column with ears, stub axles and stop face (`hinge.py`) | The pins printed as clean cones, wider at the tip, ramp on top; the gap between the ears should be 18.8 mm as before, 0.5 less than the root. Root goes in upright with a hard push (about 11 kg) or with the blade ends pinched together; **whether the blades whiten or stay bent in afterwards** (they are bent 3.1% to get on); no white marks at the blades' roots afterwards; **no side-to-side wobble at the tip**, and how much in-and-out rattle is left; swings with a little drag and may stay where it is put; lands solid at 45 degrees; **holds when the tip is pushed down and when it is pushed sideways**; where a bottle's mouth comes to rest |
| `hook_arm`     | Hook-root folding arm, prints on its side (`hook.py`)      | **Fits the `hook_stub` already printed.** Print at 100% infill (the human's finding from the prints; the strength check assumes solid sections). **No brim** (it fills the valley between the fin tips and the hook's slit; see Printing). The hook is 8.4 mm wide, 42 layers, in the 9.3 mm gap between the ears (the human's pick on the first full segment, 2026-12-22; 8.8 fitted the coupons but had to be forced into the segment). The arm rests at 55 degrees, not 45. A thin skin between its feet at the tip is part of it; the round pad beyond the tip is a print aid, snap it off. Measure the hook; whether it goes in, turns without wobble, and holds where it is left. Clicks onto the bar upright, a firmer click than before (about 19 N, was 9); **no white line on the top face opposite the slit** after hanging a bottle and leaning on the tip; the heel's point is rounded and still lands flat on the stop |
| `hook_stub`    | Short column with pivot bar, ears and stop face (`hook.py`) | Identical to the first hinge stub printed; no need to reprint                                                                   |
| `hook_segment` | The repeating segment with eight hinges (`hook.py`)        | **Print with an 8 mm brim, "Outer brim only"** (see Printing), and scrape the bottom edge flush before stacking. The lowest hinge grows from the bed at 45 degrees and touches it only along the column, so the part stands on the column's ring alone. Eight arms click on; fold and lower without touching each other; stacks on another segment; where bottles rest       |
| `hook_coupon`  | Design-review coupon: the bottom two hinges of a real segment with its real plug and socket (`hook.py`) | **Print two, with four `hook_arm`, at the Printing settings below.** Joint: closes with no gap all the way round when pushed by hand, how hard the push is, no sideways rattle, only goes on one way, comes apart again. Hinges: the lowest one is flat on the bed with no brace and printed clean; the bar bridged cleanly on both. Arms: click on, 8.8 mm hook in the 9.3 mm gap turns without wobble, lands solid at 45 degrees, folds to the column; no white line opposite the slit after hanging a bottle. Stacked: the arms either side of the joint fold and lower past each other. A real bottle: threads on, where its mouth rests, how it hangs |
| `hook_tree`, `hook_tree_folded` | Previews of the hinged tree, arms lowered or folded | Viewer only                                                                                                                 |
| `tree`         | Preview of `tree_segments` segments on the base, not a print | Viewer only: the spiral runs continuously across joints                                                                      |
| `tree_bottles` | The same with a bottle on every peg                        | Viewer only: packing and overall size                                                                                           |

Each stage exports to `output/bottle_tree_<stage>.stl`.

## Printing

Bambu X1C, 0.4 nozzle, 0.2 mm layers (`print_layer_height`; the arm's
hook width is checked against it). Worked out on 2026-12-20 from the
wall thicknesses in the design plus web reading; the loop counts are
judgement, not test results. No supports on any part.

| Part | Walls | Infill | Top / bottom | Brim | Why |
|------|-------|--------|--------------|------|-----|
| `hook_segment`, `hook_coupon` | 6 | 25% gyroid | 5 / 5 | segment: 8 mm, **outer only**; coupon: none | Six loops make the plug, socket wall and hinge ears solid rings. The segment stands on the column's ring alone (551 mm^2) and one came off the plate without a brim; "Outer brim only" keeps brim out of the socket's mouth, and the bottom edge is scraped flush afterwards because the joint seats on it. The coupons printed fine without. Bambu's "0.20mm Strength" preset is reported to be these numbers. Coupons must match segments or the joint test is of a different part |
| `base`, `base_square` | 4 | 25% gyroid | 8 / 8 | none | 8 + 8 layers make the 3 mm floor solid. Bed 60 to 65 C on textured PEI, aux fan off or under 20%, clean plate, cool on the plate |
| `hook_arm` | 4 | 100% | n/a | **none** | The human's finding; the strength check assumes solid sections. Prints lying down. **No brim, ever:** see the note below. Its own pad under the tip holds that end down; four or more to a plate. One printed alone failed repeatedly before the pad existed |
| `cap` | 3 | 15% | default | none | Carries nothing |

For every part: Arachne wall generator (it is what prints the 0.8 mm
crush ribs and the lattice ribs; look for the crush ribs in the sliced
preview), seam aligned rather than random (keeps it off the plug's
fitting surface), elephant foot compensation left on. Two or three
segments per plate, not six.

Material: PLA throughout is the plan. PETG has the best case for the
arms (steady bending for hours, wet, touched by warm bottles), a
moderate one for segments, weak for the base, none for the cap; the
evidence is forum posts and vendor pages. In PLA, do not hang bottles
hot from a dishwasher. A change of material needs one more coupon and
arm test, because the fits were tuned in PLA.

**No brim on the arms.** An arm touches the bed as a fork: the hook's
flat face plus the two thin fin tips of the cross, with an open valley
between them and the hook's slit and opening cut into its outline. A
brim follows that outline, so it fills the valley, the slit and the
opening and comes out as one sheet welded along both fin tips for the
whole length, which cannot be peeled and changes the part. The human
printed arms that way on this file's advice on 2026-12-21 and they were
ruined; arms printed before that, without a brim, were fine. If an arm
ever lifts, use a small painted brim ear at the tip only, never the
automatic brim.

Hold the filament and these settings constant for every part: the
arm's fit was tuned on parts printed this way, and it moved when the
PLA brand and the wall count changed.

**The full build:** 6 `hook_segment` (about 150 g each), 48 `hook_arm`
plus a few spares (8 g each), 1 base, 1 `cap` (39 g). About 1.6 kg.

**Deadline and plan (human, Tuesday 2026-12-22, 1 pm).** The tree is
a gift; he flies Thursday 2026-12-24 in the morning. The target is at
least four segments (32 bottles) with all their arms plus spares. Six
segments is a stretch goal, printed on the last night, where a failed
print costs nothing. Design work is over apart from the base. As of
this note: one segment and 28 good arms exist; no base or cap yet.

**As built (human, 2026-12-28).** Printed, gifted, "all good". The
design as committed is the design that was given: `hook_segment`,
`hook_arm` (8.4 mm hook, 55 degrees) and `base_square`, unweighted. See
the last History entry. Five segments, no cap; a little wobble at the
top from the joints adding up, not from the base.

**Order of operations**, nothing final until the step before it passes:

1. Two `hook_coupon` and four `hook_arm`, the design review. Done
   2026-12-21: joint good, arm too tight (see History).
2. Arm fit. Done 2026-12-21: arms at 9.2, 9.0 and 8.8 mm printed
   without a brim; the human picked 8.8, now the project's arm
   (`hook_side_clearance` 0.25). The test files are deleted.
3. Stack the two coupons with four arms and hang four real bottles.
   Done 2026-12-21: the human reports the 8.8 mm arms and the coupons
   are fine with bottles on them.
4. One `hook_segment` with eight arms and eight bottles, stacked on a
   coupon. This is the first real test of bottle spacing between close
   neighbours (3, 5 and 8 arms apart).
5. The other five segments in batches of two or three, not six: they
   are 140 mm tall and one late failure would take the plate with it.
   Arms in big batches, about 20 a plate, no brim.
6. The base last; its design is settled while the segments print.

The fixed-peg `coupon` and the `hook_stub` are the old test pieces and
are not part of this.

**Base: the plain square, `base_square`, was the one printed and
gifted (2026-12-22).** It printed cleanly and a segment seats on it.
The three candidates below were never printed, apart from the weighted
base's coupon; they are kept as they stood on 2026-12-21:
- `base_rib_style` "spokes": six straight ribs, the default, builds in
  seconds.
- `base_rib_style` "sunflower": the lattice, a preview the human likes
  and wants kept ("don't throw away the cool lattice base"). Before it
  is printed, lower its hub under the lowest arm, which has 1.0 mm of
  clearance.
- `base_weighted`, its own stage: the pragmatic weighted base, a first
  pass built 2026-12-21 and not yet reviewed by the human. A square
  slab (the human's idea: it stores in a box, and a square as wide as
  the round dish tips no sooner across its flats and later over its
  corners) with a low rim, the same boss and plug with a cone foot, and
  twelve channels on the underside for stick-on wheel weights, in four
  fields of three round a solid middle, each field turned a quarter
  turn. A channel takes a strip of any length, so only the weight's
  width and thickness matter, and both are PLACEHOLDERS in config until
  the human measures his (CKAuto 1/4 oz steel, 240 in a box; similar
  weights are 19 mm wide and 3.2 to 4.1 mm thick, tape unknown). The
  human wanted the weights shut away from anything near food. Printing
  them into sealed cavities with a pause was offered and turned down as
  too risky; he chose simple glued covers. Each channel has its own
  cover strip (`base_weighted_cover`, print 12): the channel mouths are
  chamfered at 45 degrees and the covers' edges match, so a cover drops
  in, centres itself and stops 0.3 mm below the bottom face. One cover
  per field in a shared recess was drawn first and dropped: it would
  lift the lands between channels off the bed. The build seats every
  cover in CAD. 1.73 m of channel, about 108 segments or 765 g if a
  segment is 16 mm long (an estimate). Only 3.1 mm of slab is left above the channels;
  a thicker weight will make the build refuse and the slab has to grow.
  Checked in a scratch script, not in the build: a hinged segment seats
  on its plug the same as on another segment, and the first segment's
  arms swing clear by 4.2 mm, the same as the spokes base. The hinged
  tree previews and `hook_segment`'s arm sweep still use `base`; if
  this base is chosen they have to be pointed at it. Not in the
  baseline yet. The channel ceilings are 20.5 mm bridges, printed
  without support, and only 28% of the footprint touches the bed.

**Arm angle: 55 degrees (2026-12-22).** A rinsed bottle barely drained
at 45. The change is arm-only, `hook_arm_rest_angle_deg`: the hinge
stays as printed and the arm's heel is cut to land on the same patch of
the same stop face. Confirmed by the human on 2026-12-22 with a full segment of
arms and several shapes of bottle: every shape drains and fits beside
every other, the closest pairs with little room to spare. See History.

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
- 2026-12-16: folding arms discussed and a hinge coupon built in
  `hinge.py`. Choices made on the way: the bar is on the column and the
  hook on the arm, because the arm prints flat and its profile is then in
  the strong plane; the mouth is on the arm's underside so the load lands
  on solid wall and never on the snap; the spring finger needed a relief
  pocket behind it to be long enough to flex (1.1% strain); the pivot
  stands 14 mm off the stop face because the arm starts 6 mm behind its
  seat and its root is 7 mm tall. Not yet printed.
- 2026-12-16, later: the hook coupon was printed. It worked, but a white
  stress line showed on the arm's top face opposite the slit, and the
  slit could be closed by hand. Cause: the relief for the spring finger
  was cut up into the only bridge between arm and heel, leaving 2.5 mm,
  about 30 MPa under a bottle. Only the finger had been checked. The
  human also disliked the heel hanging below the ears when folded; that
  is deferred so one thing changes per print. A separate pin was
  discussed and rejected by the human as likely to fall apart. Replaced
  with the three-prong root. A two-blade fork with the heel on the
  blades' tails was built first and dropped before printing: the tails
  swing in further than the holes and would have met each other before
  the holes reached the stubs. The strength check on slices of the solid
  was written first and run on the hook arm, where it reports the
  30 MPa. Printed; see the next entry.
- 2026-12-16, third round: the three-prong coupon was printed and let go
  "at the drop of a hat" under a downward push on the tip. Its stubs stood
  1.6 mm out with a 0.4 mm chamfer all round, leaving under 1 mm of square
  pin in a 2 mm blade that took 10 N to press in. The human asked for one
  more round of the same idea taken to its limit before rethinking it.
  Now: stubs 6 mm across and 3 mm long, square-edged but for a ramp on
  top; blades 3 mm thick on a 25 mm fork, 36 N each and 1.9% strain to
  press in (the limit was raised from 1.5% to 2%); 2.4 mm of pin always
  engaged; ears 5 mm. The wedge on the blade ends and the ramp on the
  stubs are derived in code, so `hinge_fork_lead_in` left the config. A
  rough estimate says a sideways push at the tip of about 1 N levered a
  blade off the first print and about 4 N would do it now; that path is
  not closed, see **Unsolved** above. Not yet printed.
- 2026-12-16, fourth round: before printing the third, the human asked
  for the pins to be reverse-tapered so that load pulls the blades toward
  the ears: harder to slide off matters more than easier to slide on.
  Built as cones 5.4 mm across at the tip and 4.2 mm at the ear (a
  0.6 mm lip, about 11 degrees) with matching conical holes. 5.4 and not
  6 because the wide end of the hole needs plastic under it. A one-sided
  lip was considered and dropped: the hole turns with the arm, so only a
  cone lets it fold. Play in the unloaded arm is 0.74 mm; the pins are
  offset by that so the loaded arm sits at 45 degrees. On the solids, a
  loaded blade pressed in runs into the cone, and the arm has to move
  0.6 mm against the load before a blade can come off. The human then
  spotted that the pins would not print without support: they print
  sideways out of the ears, and a cone wider at its tip has an underside
  whose first layers start in mid-air. The pins' undersides are now a
  plain cylinder, with 45 degree flats up to the cone just below their
  widest line; the lip is whole where the load bears. The stub stage
  checks every layer of a pin for this. Printed; see the next entry.
- 2026-12-16, fifth round: the reverse-taper coupon printed without
  support and "works quite well". The human asked for two things: longer
  pins, and a fork slightly wider than the gap between the ears' inner
  walls so it is always sprung against them. First attempt overreached:
  it held to "a pin no longer than the blade is thick" and the 2% strain
  limit, so the blades went to 4 mm and the fork from 25 to 37 mm, which
  left 47 mm of peg for a bottle. The human rejected it: the point of a
  longer pin is that the blade has further to travel to come off, whether
  or not the extra length sits inside the blade. Redone as asked: fork
  25 mm and blades 3 mm as printed, pins 4 mm (were 3), and
  `hinge_side_clearance` (0.3) replaced by `hinge_side_preload` (0.25).
  Second attempt still widened the slots to 6.3 mm, and the root to
  22.7 mm, because slot width was derived from the pin length; the human
  rejected that too: the print in hand has room to spare and flexes more
  than the script's stiff-beam estimate. Third attempt is the two
  changes alone against the printed part: `hinge_slot_width` is now a
  plain config number (4.65, was 4.10 derived) and the root is 19.3 mm,
  1.1 wider than printed over the same 18.8 mm gap. Two things on the
  stub follow from the longer pin and the preload: the slice on top of
  each pin is 2.2 mm deep (was 1.1), since the blade's wedge covers no
  more than before, and the ears' tops are 4.6 mm above the pins (were
  3) so the ears press the blades in before the pins do. The strain
  limit is raised to 3.5% and the tongue-contact estimate is a printed
  note only. Lesson recorded: when the human asks for named changes,
  change those against the last print and nothing else. Not yet
  printed.
- 2026-12-16, sixth round: the human asked whether the original hook
  had been given up too easily. It had: its one defect (a 2.5 mm bridge
  over the finger's pocket, where it whitened) was never fixed before
  the fork replaced it, and its script had been overwritten without a
  commit. Recovered from session history, proved identical to the
  recovered build, and brought back as `hook.py` with its own `hook_*`
  settings. A strength check on slices of the solid was added and
  reports 32.6 MPa on the as-printed arm. The fix changes three things
  on the arm and nothing on the stub: the pocket behind the finger is
  2.7 mm tall (was 4.5), level with the top of the seat; the bridge over
  it is 4.6 mm (was 2.5), which makes the root 0.3 mm taller; and the
  slit ends in a round. Stress is 9.6 MPa. The costs: the finger is
  6.2 mm long (was 8), so it strains 1.87% going on (was 1.12%; the
  limit went from 1.5% to 2%) and clicks on with about 19 N (was 9),
  and there is 0.7 mm to spare behind the bar when starting the arm on
  (was 1.0). The human then asked for the sharp point at the bottom
  rear of the hook to be smoothed: the underside and the heel flat meet
  at 45 degrees and printed as a knife edge. It now has a 1.5 mm round
  (`hook_heel_tip_radius`), which sets the point back 2.4 mm and takes
  3.6 mm off the bottom of the 8 mm heel flat; the stop's push rises
  from 18 to 21 N because it acts higher. Arm only; the stub is still
  the one printed. Not yet printed.
- 2026-12-16, seventh round: with the fixed hook arm on the printer, the
  human asked for zero side clearance next, and to plan the hinge into
  the tree. Clearance: `hook_side_clearance` is 0 and the hook 9.3 mm
  wide; the gap between the ears is now set from the arm
  (`hook_ear_gap_over_arm`) so the clearance setting only ever changes
  the arm and the printed stub stays valid. The extra width is on the
  hook's upper face as printed, so the arm sits 0.3 mm to one side of
  the hinge's centre. Hyperextension: every stop on the column side
  would sit where the arm starts from when it is put on, so the stop is
  the column itself, as the human pointed out. Tree: a first check of
  folded arms against hinges assumed a uniform 12 mm rise and reported
  a clash with the hinge eight up; that was wrong, because of the longer
  step across each joint, and the real stack has none. `hook_segment`
  and the two previews added; the hinged tree is 863 mm tall lowered and
  884 folded, against 880 for fixed pegs. Found on the way: the lowest
  two drain slots per segment are blocked by the plug below, in the
  fixed-peg segment too. Not yet printed.
- 2026-12-16, eighth round: drain slots removed from the whole project
  at the human's request: they were not doing anything in their current
  form, and the lowest two per segment were blocked by the plug below
  anyway. Only the slots went. Switching them off through the old
  setting would also have shortened both segments, and that put the
  buried peg roots and hinge braces below the bottom face, so the room
  the slots used is kept as two plain settings (`first_peg_extra_room`,
  `hook_first_pivot_height`). Every height, the stacking pitch, the
  bottle spacing and the fold check came out the same as before. The
  shorter segments are there to be had later, about 2 mm on the fixed
  pegs and 4 mm on the hinged one, if the tightest fold gap (1.8 mm)
  survives it.
- 2026-12-16, ninth round: the human reported on the two coupons printed
  earlier: pushed all the way down, the joint still left a gap, and the
  heights did not seem to line up; fine as a design, but not rigorous
  enough for a tall stack. That gap was the design (the taper seated
  1.5 mm before the shoulders) plus whatever the print added, since
  0.1 mm on a diameter moves a taper seat 0.5 mm. The joint is turned
  round: the shoulders meet and set the height, the plug has 0.25 mm of
  clearance and three crush ribs, and the socket's mouth is chamfered.
  `joint_seat_gap` is gone. The clearance, the ribs' 0.15 mm of
  interference and the chamfer are guesses; two coupons are the test.
  The human also asked for the segments as close as this hinge allows
  without redesigning it: the room left from the drain slot (4 mm), the
  seat gap (1.5), the 1 mm margins at both ends (2) and the lowest
  hinge's print brace, cut flat at the bed (4.5). The step across a
  joint went from 38.5 to 26.4 mm and the hinged tree from 863 to
  768 mm. `hook_first_pivot_height` is gone; the first pivot's height
  is derived. The fold and bottle checks pass: tightest fold gap 2.2 mm
  (was 1.8), bottles 15.5 mm apart as before. `hook_arm` and `hook_stub`
  are unchanged. The fixed-peg segment got the new joint and nothing
  else, so its tree is 12 mm shorter; its own spare room
  (`first_peg_extra_room`) was not touched. Not yet printed.
- 2026-12-16, tenth round: `pegs_per_segment` 6 to 8 at the human's
  request, to have fewer joints per bottle. Six was never special; the
  key rib is placed from the count, so any number continues the spiral.
  The hinged segment is 110.4 mm of column and prints 140.4 mm tall;
  the fixed-peg one prints 181.9 mm tall. Height per bottle goes from
  14.4 to 13.8 mm. The checks give the same numbers as at six: tightest
  fold gap 2.2 mm, bottles 15.5 mm apart on hinges and 12.0 on fixed
  pegs. `tree_segments` then went from 8 to 6, the human's choice, to
  keep the tree at 48 bottles: the hinged tree is 739 mm tall with
  arms lowered and 760 folded. Not yet printed.
- 2026-12-16: the human reports that 100% infill is the key to printing
  the arms. Recorded on the `hook_arm` stage. It fits the script: the
  stress check on the hook's bridge measures solid slices, so sparse
  infill would leave the real part weaker than the number it reports.
- 2026-12-16: the three drain notches at the foot of the base's boss
  removed at the human's request. They let water out of the core, and
  with the drain slots gone none gets in; they were cut into the boss
  where it meets the floor, the most loaded spot on the tree. Other
  base ideas discussed and not built: ribs from the boss across the
  floor, a smaller dish with plug-in legs for a wider stance, three
  feet, a pouring lip, ballast.
- 2026-12-16: ribs added to the base at the human's request, across the
  whole tray and bracing the boss. One set does both: six spokes from
  the top of the boss to the rim wall, 11 mm tall at the boss (1 mm
  under its top, so a rib that prints tall cannot hold the first
  segment off the boss) tapering to 6 mm. They cannot be taller than
  the boss because the first segment's lowest hinge is right above it;
  a taller boss is the next step if this is not stiff enough. First
  drawn stopping 5 mm short of the rim so water could get round; the
  human asked for small slots through the ribs instead, so the ribs
  reach the rim and each has three 6 x 2.5 mm slots at floor level: two
  mid-rib and one near the rim, where water gathers when the tray is
  tipped to pour. The ribs sit halfway between the angles the lowest
  arms point at. That matters: a heel swings below its hinge, and with
  a rib directly under the lowest arm the gap would be 1.4 mm; as built
  it is 4.2 mm, the same as with no ribs. `hook_segment` now sweeps the
  first segment's arms against the base on every build. Adds 11 cm^3 of
  plastic. Not yet printed.
- 2026-12-16: a second rib style for the tray, `base_rib_style`
  "sunflower", built as a preview for the human to compare (the default
  is still "spokes"): 8 spiral ribs one way and 13 the other, crossing
  square, laid out from `peg_angle_step_deg`, so it is the trunk's
  spiral flattened onto the tray. Every stretch of rib between two
  crossings has a slot. The human then asked for rounded rib tops, done
  in one place: every tray rib of either style is now made by
  `_rib_along`, a skin through upright sections with rounded top
  corners (`base_rib_top_roundness`, 1 for a full half-round).
  The human also suggested a wider solid centre
  (`base_sunflower_hub_diameter`), which removes the small deep cells
  by the boss. Lessons from getting it to build: (1) filleting the
  fused lattice's top edges crashes the kernel outright; do not try it.
  (2) A boolean join can go wrong silently. It handed back the tray
  with no ribs, and once a tray with the hub hollowed into a pit round
  the boss, still "one valid solid" of about the right volume; the
  human spotted that one in the viewer. `build_base` now requires
  everything that went into the join to be wholly inside what came
  out. The pit came from the hub's top being level with the ribs'
  rounded crowns, which touch it only along a line; the hub now stands
  0.4 mm proud. After any change here, look at the centre in a render. (3) Spirals that end where others cross leave an invalid
  solid, so they are built from inside the boss to past the rim and
  trimmed. (4) `_check_tray_drains` floods the floor and requires one
  connected sheet of water, for both styles. The lattice base weighs
  297 g against 232, takes about 40 s to build against 2, exports a
  26 MB STL, and leaves 1.0 mm under the lowest arm's heel against 4.2.
  Not chosen yet, not printed.
- 2026-12-16, later: the human chose 1.6 mm ribs for the lattice
  (`base_sunflower_rib_thickness`; the straight ribs keep 2.4). At 1.6
  the spirals would not fuse. Tested on 2.4 and 1.6: with smooth-skinned
  ribs, fusing one at a time or all at once, with or without a
  tolerance, each worked at one thickness and failed at the other. With
  straight runs between sections (a ruled skin) and all 21 fused in one
  operation, it was valid at 1.2, 1.6, 2.0 and 2.4 with 24 and 32
  sections. That is how every tray rib is built now, 32 sections per
  spiral. The top's round is now `base_rib_top_roundness`, a fraction,
  so it follows whichever thickness. Lattice base: 284 g, about 85 s to
  build, 22 MB STL.
- 2026-12-20: getting ready for final prints. Three faults found while
  working out print settings, all fixed. (1) The base's plug was bored
  to the column's 20 mm instead of the plug's 12: its wall was 2.75 mm
  at the root and ran out 27.5 mm up a 30 mm plug, on the joint the
  whole tree stands on, since the first base. It now has the same wall
  as a segment's plug, 6.75 to 3.75 mm. (2) In every segment, coupon
  and the base, the step from the 20 mm bore to the plug's 12 mm bore
  was a flat 4 mm ledge printed over air right under the plug's root;
  the bore now narrows at 45 degrees (`_core_cutter`). (3) The arm
  prints on its side, so the hook's width is a height and comes out as
  whole layers: the "zero clearance" 9.3 mm hook was 46.5 layers and
  would have printed 9.2 or 9.4, and the first arm's 8.7 was 43.5.
  `print_layer_height` is now in config and the arm refuses a width
  that is not a whole number of layers. The human also asked for a
  little clearance instead of zero: `hook_side_clearance` 0.05, a
  9.2 mm hook (46 layers) in the unchanged 9.3 gap, so the printed stub
  is still valid. The next size up is 0.15. A Printing section was
  added above. Still open before final parts: the base's rib style is
  not chosen (the sunflower lattice is a preview), the lattice's hub
  leaves 1.0 mm under the lowest arm's heel, and the bottle dimensions
  are placeholders. Not yet printed.
- 2026-12-20, later: the human wants one design-review print of
  coupons in final form at the recommended settings. Neither old
  coupon was: `coupon` carries a fixed peg, and `hook_stub` has no
  joint and predates the packed segment. Added `hook_coupon`, which is
  `hook_segment`'s own code run with two hinges
  (`hook_coupon_hinges`), so nothing on it is a stand-in: 38.4 mm of
  column, 68.4 mm tall, 54 g solid. Two stack and carry the spiral on;
  with four arms in every fold combination nothing overlaps and the
  nearest pair is 4.5 mm apart. Not yet printed.
- 2026-12-21: first print of two `hook_coupon` and `hook_arm` at the
  Printing settings, in a different brand of PLA from the earlier
  prints. **Joint: "feels really good"**, so the shoulder seat, 0.25 mm
  plug clearance, 0.15 mm crush ribs and chamfered mouth stand as they
  are. The ears printed cleanly. **Arm fit: far too tight**, forced in
  with uncomfortable effort, though the model was no tighter than the
  "zero clearance" arm that had been a good friction fit on the old
  stub (both print 9.2 mm in a 9.3 mm gap). The human's cross-test: the
  new arm goes into the old stub reasonably well, so the new ears are
  the tight side. Likely why: six wall loops pack the 4 mm ears solid
  and they print fat, and the new PLA may run rich; the old stub was
  printed at ordinary settings. The human judged about 0.3 mm was
  needed. The hook only moves in 0.2 mm steps, so test arms at 9.0 and
  8.8 mm were built as previews to try on the same coupons; the
  project's arm stays at 9.2 until one is picked. Lesson: 0.05 mm per
  side on paper was never a real clearance, and a fit must be tuned on
  parts printed with the final settings and filament.
- 2026-12-21, later: the human hung a bottle, on the large side of what
  the tree will hold, on a coupon arm (not one of the good-fitting
  arms). It stops at the ears, as modelled, and feels completely sound;
  no worry about the arm. He asked what limits a steeper arm angle,
  since the bottle has a lot of leverage at 45 degrees. Studied in a
  scratch sweep, nothing changed. 45 was chosen so fixed pegs printed
  without support; folding arms print flat, so that reason is gone.
  What steeper costs: (1) bottles hang closer to the trunk and crowd
  each other, so the rise per arm has to grow: 14 mm at 55 degrees,
  18 at 60, 20 at 65, against 12 now, which makes the tree about 850,
  1040 and 1170 mm tall against 740; (2) the heel lands lower, so a
  hinge needs 28, 33 and 40 mm below its pivot against 21, and the step
  across a joint grows to 34, 39 and 46 mm from 26; (3) the hook is
  drawn around 45: at 50 degrees the arm does not build as one solid
  and from 60 the heel's flat is eaten by its round, so any change is
  a new arm and a new coupon round. What it buys: leverage on the hinge
  falls with the cosine, 19% less at 55, 29% at 60, 40% at 65, and the
  loaded tree is narrower.
- 2026-12-21, later still: the brim this file told the human to put on
  the arms ruined them: it came out as a full sheet under the part,
  fused along both fin tips and into the hook's slit and opening, and
  could not be removed. The advice was wrong for this part and had
  never been checked against its footprint (465 mm^2 of contact, a
  fork shape, inside a 109 x 15 outline). Removed everywhere. It also
  muddies the fit test: every arm printed in the new PLA had the brim,
  so how much of the tightness was brim and how much was the ears is
  not known. The cross-test still points at the ears, since the same
  brimmed arm went into the old stub.
- 2026-12-21, arm fit settled: the human printed the three test arms
  without a brim and reported that the smallest, 8.8 mm, is the one to
  use. `hook_side_clearance` is 0.25 (44 layers in the unchanged 9.3 mm
  gap); the built arm is identical to the test file he printed. Only
  the arm changed: segments and coupons already printed stay valid.
  Bending stress at the hook's bridge is 9.5 MPa against the 10 limit
  (was 9.0 at 9.2 mm). The same day a weighted square base was added as
  stages `base_weighted`, `base_weighted_cover` and
  `base_weighted_coupon`; see Printing.
- 2026-12-21, first full segment: it came off the plate part-way up,
  around the second hinge, and was lost. The coupons, which are its
  bottom 38 mm, had printed twice. Measured afterwards: the segment
  touches the bed on the column's ring only, 551 mm^2 inside a 38 mm
  circle, for a part 140 mm tall with eight hinges overhanging at 45
  degrees, each one a chance for the nozzle to clip a curled edge. This
  file had said the lowest hinge sits flat on the bed and that a brim
  would fill the gap between its ears; both wrong, its ears start above
  the bed. The human did not want a coin flip on a three-hour print.
  Five tear-off tabs round the foot were built into `hook_segment` and
  taken out again the same day: the human asked why a brim was being
  avoided, and with the ears off the bed there was no good reason. The
  segment prints with an 8 mm brim set to "Outer brim only", which
  about triples its hold and peels cleaner than fused tabs would. The
  arms still take no brim; that reason was measured. Wash the plate
  with dish soap. Not yet printed this way.
- 2026-12-21, evening: the first segment printed (with the outer brim).
  Then the human hung a rinsed bottle: it barely drains. He had asked
  for a steeper arm earlier and been talked out of it on cost, without
  draining ever being checked. Two things were wrong in the model: the
  bottle does not follow the arm's line (its weight is beyond the tip,
  so it pivots there and sags until its lip catches under the root; the
  5 degree `bottle_hang_droop_deg` is an unmeasured placeholder and the
  human says the real sag is meaningfully more), and the recipient uses
  16 oz swing-top bottles, about 73 x 241 mm, not longnecks. He has no
  swing-top to test with. Spacing on the printed segment, by true
  bottle angle: longnecks 15.5 mm apart at 40 degrees, 7.0 at 50, 1.9
  at 55; swing-tops 10.4 at 40, 6.0 at 45, 1.0 at 50, colliding at 55.
  So about 45 degrees true is the ceiling for swing-tops on this
  segment. First answer was to bend the arm's shaft upward past the
  hook (test arms at 10 and 15 degrees; the human is printing the 10).
  He pressed on the bend's inside corner. Measured, it is lightly
  loaded (2.8 MPa at 10 degrees, under the straight arm's 3.4 there).
  The bend's real fault turned up while making it a setting: a bent arm
  cannot be clicked on where there is column behind it, because the
  root has to be nearly upright to start onto the bar and the bent
  shaft then leans into the column. Replaced by a better arm-only fix,
  `hook_arm_rest_angle_deg`: the arm stays straight and its heel is cut
  so it rests steeper on the same patch of the printed stop face. The
  earlier study had moved `peg_angle_deg`, which moves the hinge too;
  that was the wrong lever. At 55 degrees: one valid solid, same weight
  and bed contact, 7.9 MPa at the hook's bridge (9.5 at 45), 17 N on
  the heel (21), swings free to 90, stops at 55, clicks on upright with
  a full column behind it, folds as before (tightest 2.5 mm to the
  hinge five up), clears the base by 4.0 mm; longnecks 6.9 mm apart
  with the placeholder sag. 60 degrees also builds and passes, with
  longnecks 1.8 mm apart. With the setting at 45 every part is
  unchanged. Not locked in: waiting on the human's drain test of the
  bent 10 degree arm, which has the same 55 degree shaft. When it is,
  `bottle_*` should become the swing-top and `bottle_clearance` has to
  come down from 10, or the segment build will refuse.
- 2026-12-21, night: six arm prints in a row failed (the bent test arm
  alone four times, then the 55 degree arm alone and four at once at
  half speed with the door open). Each time the far end, the tip,
  peeled off the bed about half-way up. Guesses made before the human
  described it were wrong (plate dirt; a hot chamber curling the
  overhangs). Measured: of the arm's 434 mm^2 on the bed, 258 is under
  the hook, 158 along the shaft's two foot lines, and 18 under the last
  20 mm. Same in the arm that printed that morning, so it was always
  marginal. `build_hook_arm` now adds a tear-off pad under the tip's
  end (`hook_arm_tip_pad_diameter` 18, two layers): 681 mm^2 in all.
  Only the exported arm has it; the checks and previews use the bare
  arm. A brim is still wrong for the arm. `hook_arm` in the baseline
  is stale until the arm angle is locked in. Not yet printed.
- 2026-12-21, late night: four 55 degree arms printed with the tip pad
  and stayed down. Two complaints from the human. (1) They have to be
  forced between the ears of the printed segment, "as if there's a
  negative tolerance", though the file's hook is the same 8.8 mm as the
  arm that fitted the coupons that morning (checked: 8.80 through the
  hook zone). Not yet known whether these arms printed thick or the
  segment's ears printed tighter than the coupons'. Either way the
  cure is a thinner hook, so test arms at 8.6 and 8.4 mm were built
  (`..._rest55_8p6_preview.stl`, `..._8p4_...`). The hook cannot be
  narrower than the arm lying on its side, so these also trim the
  arm's feet more (`hook_arm_foot_trim` 0.65 and 0.75) and raise
  `hook_ear_gap_over_arm` to match, which holds the ears' gap at the
  printed 9.3. Locking one in means setting those three keys together.
  (2) Removing a pad from every arm would be a chore: it covered the
  last 9 mm of the tip and left a skin between the feet to cut out.
  Changed: a 0.6 mm skin between the feet over the last 25 mm is now
  part of the arm and stays (`hook_arm_tip_web_length`), and the pad
  sits beyond the tip, joined only at the skin's end, so it snaps off.
  Bed contact 786 mm^2 at 8.6. The skin is inside the outline a bottle
  already passes; the threading check still passes. Not yet printed.
- 2026-12-22: the human printed the 8.6 and 8.4 mm test arms and chose
  8.4. Locked in with the 55 degree rest angle, the tip skin and the
  pad: `hook_arm_rest_angle_deg` 55, `hook_side_clearance` 0.45,
  `hook_arm_foot_trim` 0.75 and `hook_ear_gap_over_arm` 0.9, the last
  two moved together so the ears' gap stays 9.2995 as printed. Only
  `hook_arm` and the two hinged tree previews changed; `hook_segment`,
  `hook_coupon` and `hook_stub` are identical, so printed segments
  stand. The project's arm is the printed 8.4 test arm to within
  0.0005 mm of hook width. 8.2 MPa at the hook's bridge, 17 N on the
  heel. `bottle_clearance` went from 10 to 5: at 55 degrees the
  modelled bottles (still the longneck placeholder with 5 degrees of
  sag) are 6.9 mm apart. The recipient's swing-tops and their real sag
  are not in the model; the table in the entry above is the only check
  of them. Still not reported: whether a bottle drains at 55, and how
  the pad snaps off.
- 2026-12-22, later: **the arm and the spacing are confirmed in the
  hand.** The human printed the locked-in arm in batches of 16: 12 good
  of 16 overnight (the four bad ones did not take the plate with them),
  then 16 of 16. With eight arms on the printed segment "this feels
  like a real thing", and folded it "looks like some sort of wacky
  Klingon spaceship". He bought several differently shaped beer bottles
  and tried them: every shape should drain, and every shape fits beside
  every other; the closest pairs are tight, with just enough headroom.
  His words: "I don't think we could have done any better on the
  spacing." So 55 degrees and the 12 mm rise stand, and nothing about
  the segment changes. 28 good arms and one segment exist. Left to
  print: five segments (or three, for a 32-bottle tree), 20 more arms
  plus spares, a base and the cap. The bottle numbers in config are
  still the longneck placeholder; the real check was his bottles.
- 2026-12-22, afternoon: second segment on the printer. The human asked
  for the plain round base reworked as a square, for the same reason
  the weighted base is square (it stores in a box); the choice for the
  gift is now this or the weighted one, and the weighted one has open
  print questions. Added `base_square`: the round dish's floor, rim,
  boss, plug and rib section, with four ribs from the boss to the
  corners, each with three floor slots. 273 g solid against the dish's
  240. A segment seats on it as on the dish; the first segment's arms
  clear it by 4.0 mm, the same. It is 230 mm on a side, not 240: the
  X1C reserves an 18 x 28 mm patch at the front-left corner of the bed,
  and a 240 mm square cannot be placed to miss it (the round dish never
  reaches a corner). **`base_weighted` is still 240 and has the same
  problem; shrink it before it is ever printed.** The hinged tree
  previews and `hook_segment`'s arm sweep still build against `base`;
  the sweep against the square was run once by hand. Not yet printed.
- 2026-12-28: **printed and gifted.** The human's report: "this is all
  printed and gifted and all good." What is known of the build, from
  the human's messages on 2026-12-22 and 2026-12-23:
  - Second segment "flawlessly printed" on the afternoon of 2026-12-22,
    with the outer brim.
  - `base_square` printed that evening on the settings in Printing (no
    brim, toward the back-right of the plate): "base all looks good.
    Segment seats on it just fine." So the 230 mm square, the plug on
    the base and the no-brim call all held on the first try.
  - A segment was started with an inner brim by mistake. The advice was
    to stop and restart with the outer brim (an inner brim is a small
    disc inside the socket, where the plug below has to go); whether it
    was restarted is not recorded. "Two more segments printed fine
    overnight", which makes four by this file's count.
  - On 2026-12-23 the human asked for the arm and segment settings
    again, so more of both were printed that day.
  The gifted tree (human, 2026-12-28): **five segments, 40 bottles, no
  cap.** It feels "a little bit tippy", and the human is clear that it
  is not the base: it is the small wiggle of every joint adding up by
  the top of the stack. Loaded roughly evenly from the bottom up, or
  just not deliberately lopsided, the human thinks it is fine. No
  weight was added. Nothing in the geometry changed after `7d054bb`.
  So if the tree is ever revisited, the thing to tighten is the play in
  the segment-to-segment joint (it multiplies with height), before any
  weight in the base.
  Still open if the project is picked up again: joint play up the
  stack (above), the cap (never printed), the weighted base (240
  mm, must shrink; rough top over the channels; weight sizes are
  placeholders), the sunflower lattice's hub clearance, the bottle
  numbers in config (longneck placeholders; the recipient uses 16 oz
  swing-tops), and the previews and `hook_segment` sweep that still
  build against the round `base`.
