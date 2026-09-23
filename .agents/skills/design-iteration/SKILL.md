---
name: design-iteration
description: Changing part geometry with the human in the loop — building variants they can compare in the STL viewer, rendering and numerically checking what you built, and locking a choice into config.json and the build baseline. Use whenever you change an existing project's geometry, compare design options, or respond to a fit report from a test print.
---

# Design iteration

The human designs by looking and printing, not by reading numbers. They pick
between variants by eye in the STL viewer, one parameter at a time, and they
can't judge a change from a single regenerated model. Your job is to give
them things to compare, to check your own geometry before they print it, and
to lock in what they choose without leaving debris behind.

Nothing here is a fixed sequence. These are the capabilities and the loop
that usually works. Follow the conversation.

## Capabilities

**Variants without editing config.** Every entry in a script's `PARAMS` is a
CLI flag, so a candidate is one command. Send it to a scratch directory,
then copy it into `output/` under a name that says what it is, so it shows
up in the viewer beside the current part:

```bash
python projects/mini_rack/rack.py tray_dgx_spark --floor-style waffle -o /tmp/scratch/waffle
cp /tmp/scratch/waffle/mini_rack_tray_dgx_spark.stl \
   projects/mini_rack/output/mini_rack_tray_dgx_spark_waffle_preview.stl
```

If the candidate needs new geometry, add it as a new parameter with a
behaviour-preserving default. The build check then still passes while the
human decides, and the old behaviour stays selectable if they change their
mind later.

**Renders.** `viewer/render.py` (usage in the repo guide) gives you a shaded
PNG with feature edges. Render after any change you can't reason about with
certainty, and look at the picture before reporting. A close-up with
`--focus` and `--zoom` is what makes a 4 mm feature legible.

**Numeric checks.** Renders show shape; fit needs numbers. All of these are
a few lines of cadquery on the built solids:

- *Is it one valid solid?* `len(body.solids().vals()) == 1` and
  `body.val().isValid()`. A feature that landed inside a cut-out shows up as
  a second solid.
- *Does it seat?* Place the mating part where it belongs and intersect:
  `lower.intersect(upper.translate((0, 0, pitch))).val().Volume()` should be
  zero. Then shift the upper part by more than the clearance in each
  direction and confirm the volume becomes non-zero — that proves the
  feature blocks the motion, not just that nothing collides.
- *Does the tray clash with the device?* Model the device as a box at its
  resting position and intersect; the volume should be zero.
- *How tall is it here?* Intersect with a thin vertical probe box and read
  the bounding box. Faster and more trustworthy than eyeballing a render.
- *Weight and height.* `Volume()/1000 * 1.24` is grams at 100% PLA;
  `BoundingBox().zmax` is the print height. Report these when a change moves
  them — the human is printing this, and hours of print time matter.

**Locking in.** Config is the source of truth. Once the human picks, write
the winner into `config.json`, delete the preview copies from `output/`,
rebuild the project's stages, and `python build.py <project> --snapshot`
followed by `--check`. Remove the losing variant's code unless it is cheap
to keep and plausibly wanted back.

## A loop that usually works

1. **Say back what you understood.** A wrong interpretation of "make the lip
   a bit wider" costs a print. One sentence, then build.
2. **Build the candidate(s).** Two or three variants of one parameter beat
   one guess. Keep the current part in the viewer for comparison.
3. **Check before you show.** Single solid, valid, seats, clears the device.
   Render and look. Fix what you find and say what you fixed.
4. **Report what changed and what it costs.** The geometry, the numbers that
   moved (weight, height, clearance), any device or print constraint it
   touches, and what you assumed. Keep numbers in a short table.
5. **Wait for the pick.** Don't lock in a choice the human hasn't made. If
   they describe a problem rather than ask for a change, diagnose it and
   propose options; don't fix it until they choose.
6. **Lock in and clean up.** Config, previews gone, snapshot, check.

## When a test print comes back

The print is the ground truth. Translate the report into a dimension: "it
falls out the back" is a stop height, "it's tight" is a clearance, "it
wobbles" is a joint. Ask for the one measurement that would make the fix
exact (the feet, the port position, the actual width) rather than guessing,
but give a sensible default so the work isn't blocked on the answer.

## What not to do

- Don't rebuild the whole design when one parameter is in question.
- Don't leave `_preview` copies in `output/` after a decision — the viewer
  fills with stale options.
- Don't snapshot the whole repo, and don't stage another project's baseline
  entries (see the repo guide, **Git**).
- Don't report a change as done without having looked at it. If a render or
  a check was skipped, say so.
