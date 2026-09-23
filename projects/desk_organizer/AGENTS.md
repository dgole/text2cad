# Desk Organizer

## Description

Minimalist desktop / nightstand organizer — a rectangular prism with pockets
cut into it for TV remotes (rectangular from top) and pens (circular from
top). The bottom half holds an enclosed, centered cavity for ballast weights.

For printability the body is split horizontally into two halves joined by
alignment pins (dowel joint). Assembly: print both halves flat, drop the
weights into the bottom half's cavity, press the pegs in, and glue the top
half on — the top half seals the cavity.

## Reference

- Sketch from the human showing front, top, and side views.

## Build stages

| Stage     | What it produces                         | What to check                              |
|-----------|------------------------------------------|--------------------------------------------|
| `block`   | Plain rectangular prism                  | Overall size feels right on the desk       |
| `pockets` | Body + remote & pen pockets on top       | Pocket sizes fit remotes & pens            |
| `full`    | Complete part (sealed cavity inside)     | Reference only — not printable as-is       |
| `bottom`  | Printable bottom half, split face up     | Weights fit the cavity, pin holes visible  |
| `top`     | Printable top half, pockets up           | Pockets open upward, pin holes visible     |
| `peg`     | Single alignment peg                     | Print 4 of these                           |
| `pen_insert`, `pen_insert_short` | Drop-in pen pocket spacers | Loose fit in a pen hole           |

## Parameters

All parameters live in [`config.json`](config.json) — the single source of truth.
CLI flags override config values for one-off tweaks.
