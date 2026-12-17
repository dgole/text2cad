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
and leaves room for a shock cord, and the base still has notches at the
foot of its boss. At a 45 degree peg angle the underside prints without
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
| `base`         | Drip dish with the first plug                              | Segment seats on it; water poured in the core comes out the notches; stability with a loaded stack                             |
| `cap`          | Closes the top plug                                        | Seats; looks finished                                                                                                           |
| `hinge_arm`    | Folding arm, prints lying down with its tip up (`hinge.py`) | **Print with `hinge_stub`.** Use a brim. Both slots are open their whole length; the blades are stiff (about 57 N each to press fully in); measure across the root, it should be 19.3 mm |
| `hinge_stub`   | Short column with ears, stub axles and stop face (`hinge.py`) | The pins printed as clean cones, wider at the tip, ramp on top; the gap between the ears should be 18.8 mm as before, 0.5 less than the root. Root goes in upright with a hard push (about 11 kg) or with the blade ends pinched together; **whether the blades whiten or stay bent in afterwards** (they are bent 3.1% to get on); no white marks at the blades' roots afterwards; **no side-to-side wobble at the tip**, and how much in-and-out rattle is left; swings with a little drag and may stay where it is put; lands solid at 45 degrees; **holds when the tip is pushed down and when it is pushed sideways**; where a bottle's mouth comes to rest |
| `hook_arm`     | Hook-root folding arm, prints on its side (`hook.py`)      | **Fits the `hook_stub` already printed.** Print at 100% infill (the human's finding from the prints; the strength check assumes solid sections). Use a brim. The hook is 9.3 mm wide, the same as the gap between the ears: whether it goes in, turns, and holds where it is left. Clicks onto the bar upright, a firmer click than before (about 19 N, was 9); **no white line on the top face opposite the slit** after hanging a bottle and leaning on the tip; the heel's point is rounded and still lands flat on the stop |
| `hook_stub`    | Short column with pivot bar, ears and stop face (`hook.py`) | Identical to the first hinge stub printed; no need to reprint                                                                   |
| `hook_segment` | The repeating segment with eight hinges (`hook.py`)        | Not yet printed. The lowest hinge is flat on the bed, with no brace under it. Eight arms click on; fold and lower without touching each other; stacks on another segment; where bottles rest       |
| `hook_tree`, `hook_tree_folded` | Previews of the hinged tree, arms lowered or folded | Viewer only                                                                                                                 |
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
