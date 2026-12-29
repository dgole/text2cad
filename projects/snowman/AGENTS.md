# Snowman

## Description

A decorative snowman figurine: three stacked balls, coal-dimple eyes and
buttons, a smile of little stone dimples, a carrot nose, a corncob pipe,
a top hat, a scarf, two stick arms (one waving, one with its hand on its hip), and a
name engraved around the back of the base ball. One script, [`snowman.py`](snowman.py). Front is -Y, back is +Y.

PLA. It carries no load, so there is no reason for PETG.

The name is the templated part: set `name` in `config.json`, or pass
`--name` for a one-off. The letters are as tall as the config allows and
shrink until the name fits the width; a name that would shrink below the
minimum letter height is refused with a message rather than engraved too
small to read. An empty name leaves the back plain.

## Printing

Standing up, on the flat under the base ball, no supports.

One number, `max_overhang_deg`, plans the stack: it slices the flat under
the base ball and sinks each ball into the one below until the seam sits
at that angle, so no ball surface overhangs more than it. What does exceed
it is small by design: the underside of the nose, the roofs of the coal
dimples, and the roofs of the engraved letters. If the nose underside
comes out rough, raise `nose_tilt_up_deg` before reaching for supports. The
nose is a carrot: a revolved outline that swells out from a straight cone
and is nicked by a few uneven rings. The swell is what costs printability,
because a fatter base means a flatter underside next to the face, so
`nose_bulge` and `nose_tilt_up_deg` trade against each other.

The arms obey the same number. Every stick climbs from where the one below
it ends and leans no more than `max_overhang_deg` from vertical, so the
hip arm is a hand-to-elbow stick rising out of the base ball and an
elbow-to-shoulder stick leaning back in. The waving arm is a branch: a
chain of short tapering pieces whose lean and forward swing drift along
its length, with twigs forking off it from a table in the config. Each
piece and each twig is still checked against the limit one by one, so a
pose that would need supports is refused by the script. The branch and its
twigs are thin and their layers run across them, so they are the part that
snaps if the print is dropped; thicken the `waving_arm_*_diameter`,
`twig_*_diameter` and `arm_stick_diameter` values before scaling the model
down.

So does the hat. Its brim is not a flat ledge: the underside is a cone at
`max_overhang_deg` that carries the brim down onto the head. The hat is
pulled down until the crown's wall meets the head, which leaves the brim
close above the eyes; the script refuses a brim whose underside would land
on them. The brim's rim, the crown's top edge and the corner where
the crown stands on the brim are all rounded; the rounding under the rim
only turns from vertical into the cone, so it stays within the limit.

And the scarf. Its roll around the neck is pushed into the groove between
head and torso until the part of its underside that curls under too far is
buried in the torso, and the end of its tail is undercut at
`max_overhang_deg` instead of being a ledge. The tail ends in a fringe:
strands separated by slots cut down to the torso, so the strands are
backed by the ball along their whole length and cannot snap off. Where the
tail comes out from under the roll it is blended in, with a fillet in the
crease and its sides flared into the roll; the flare stops turning at
`max_overhang_deg` for the same reason as everything else. The tail's long
edges and the edges of the fringe strands are rounded. Those fillets are
the only ones in the project made by the CAD kernel rather than built from
primitives, so if a scarf dimension change makes the build fail, try
`scarf_tail_edge_radius` 0 first to see whether the rounding is the cause. The roll sits close under the
mouth; the script refuses a roll thick enough to reach it.

The pipe is the one accessory whose pose was chosen by the printer. A
drooping pipe would start in mid-air at the bottom of its bowl, so the
stem climbs from the corner of the mouth and the bowl stands on its end
with a cone underneath. It replaces one mouth stone, and sits in the
tight space between the mouth corner, the eye and the hat brim: after
changing head, hat or pipe sizes, check it still clears all three.

## Reference

None. It is a snowman.

## Build stages

| Stage | What it produces | What to check |
|-------|-----------------|---------------|
| `name_test` | Curved tile cut from the back of the base ball, with the name | **Print first** (minutes). Letters legible? Deep enough? Roofs of the letters clean? |
| `snowman` | The figurine | Stands without rocking, nose underside, seams between the balls, mouth stones open rather than filled in, arms and twig fingers printed cleanly and not wobbling as they grew, underside of the hat brim, underside of the scarf roll and the end of its tail, fringe slots open rather than fused, pipe stem intact and no stringing between its bowl and the hat brim |

Each stage exports to `output/snowman_<stage>.stl`.

## Not built yet

A hat band, a second scarf tail, a knot and kernel texture on the pipe bowl are absent.
