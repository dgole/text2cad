# Door Hook

## Description

An over-the-door J hook for a towel. A U-channel slides down over the top
of the door; the front wall drops below the door top and curls outward
into a hook. The bridge over the door is thin enough that the door still
closes with the hook on it.

The profile is drawn in XY and extruded upward for the width, so it prints
flat with layers running along the J. That puts the hook root, the most
stressed section, in the strong direction.

Showpiece feature: the hook thickness is a cosine ease along the J's arc
length, from the wall thickness at the root to a thinner tip. Change
`hook_tip_thickness` and the whole curve re-plans itself.

## Reference

- No reference photos. Door thickness was measured for the earlier
  platform version of this project and carried over.

## Build stages

| Stage     | What it produces                    | What to check                                   |
|-----------|-------------------------------------|-------------------------------------------------|
| `profile` | 2 mm slice of the full profile      | Channel slides over the door; door still closes |
| `full`    | Complete hook at full width         | Towel fits the throat; nothing flexes           |

## History

- April 2026: started as an over-door platform for a projector.
- September 2026: rethought as a plain towel hook. The door channel
  dimensions survived; everything below the door top was replaced.
- 2026-09-28: `profile` slice printed and fits the door well; door closes
  with it on. Channel and bridge dimensions confirmed.
