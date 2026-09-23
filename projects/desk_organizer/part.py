#!/usr/bin/env python3
"""
Part: Desk Organizer

Description:
    A minimalist desktop / nightstand organizer shaped as a rectangular prism.
    All features are subtractive — pockets cut from a solid block:
      - TV remote slots (rectangular pockets cut from the top, left side)
      - pen slots (circular holes cut from the top, right side)
      - a weight cavity (enclosed pocket in the bottom half, open only at
        the split face — filled with ballast before the halves are glued)

    For printability the body is split horizontally into two halves joined
    by printed alignment pins (dowel joint):
      - bottom half: weight cavity + pin holes.  Prints flat, split face up.
      - top half: remote & pen pockets + pin holes.  Prints flat, pockets
        up, split face on the build plate.
      - pegs: simple cylinders printed separately, pressed into holes on
        both halves during assembly.

Usage:
    python part.py block          # Solid body only — check overall size
    python part.py pockets        # Body + top pockets (remotes & pens)
    python part.py full           # Complete part (not printable as-is)
    python part.py bottom         # Printable bottom half (weight cavity)
    python part.py top            # Printable top half
    python part.py peg            # Single alignment peg
"""

from __future__ import annotations

import sys
from pathlib import Path

# Add project root to path so we can import cad.*
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import cadquery as cq  # noqa: E402
from cad.cli import load_config, run  # noqa: E402
from cad.geometry import filleted_box, on_build_plate, safe_fillet_radius  # noqa: E402

# ---------------------------------------------------------------------------
# Load config — single source of truth for all parameters
# ---------------------------------------------------------------------------

CFG = load_config(__file__)

# ---------------------------------------------------------------------------
# Parameters from config — all dimensions in mm.
# ---------------------------------------------------------------------------

# Body
BODY_WIDTH = CFG["body"]["width"]
BODY_DEPTH = CFG["body"]["depth"]
BODY_HEIGHT = CFG["body"]["height"]
BODY_WALL = CFG["body"]["wall"]
BODY_FILLET = CFG["body"]["fillet"]

# Remote slots — long
REMOTE_LONG_COUNT = CFG["remote_slots_long"]["count"]
REMOTE_LONG_WIDTH = CFG["remote_slots_long"]["width"]
REMOTE_LONG_DEPTH = CFG["remote_slots_long"]["depth"]
REMOTE_LONG_POCKET_DEPTH = CFG["remote_slots_long"]["pocket_depth"]
REMOTE_LONG_FILLET = CFG["remote_slots_long"]["fillet"]

# Remote slots — short
REMOTE_SHORT_COUNT = CFG["remote_slots_short"]["count"]
REMOTE_SHORT_WIDTH = CFG["remote_slots_short"]["width"]
REMOTE_SHORT_DEPTH = CFG["remote_slots_short"]["depth"]
REMOTE_SHORT_POCKET_DEPTH = CFG["remote_slots_short"]["pocket_depth"]
REMOTE_SHORT_FILLET = CFG["remote_slots_short"]["fillet"]

# Remote layout (shared)
REMOTE_SPACING = CFG["remote_layout"]["spacing"]
REMOTE_OFFSET_X = CFG["remote_layout"]["offset_x"]

# Pen slots (circular top pockets)
PEN_DIAMETER = CFG["pen_slots"]["diameter"]
PEN_POCKET_DEPTH = CFG["pen_slots"]["pocket_depth"]
PEN_POSITIONS = [tuple(p) for p in CFG["pen_slots"]["positions"]]

# Split / alignment pins
SPLIT_Z = CFG["split"]["z"]
PIN_DIAMETER = CFG["split"]["pin_diameter"]
PIN_HEIGHT = CFG["split"]["pin_height"]
PIN_CLEARANCE = CFG["split"]["pin_clearance"]
PIN_INSET_X = CFG["split"]["pin_inset_x"]
PIN_INSET_Y = CFG["split"]["pin_inset_y"]

# Weight cavity (enclosed pocket in the bottom half, open at the split face)
CAVITY_LENGTH = CFG["weight_cavity"]["length"]
CAVITY_WIDTH = CFG["weight_cavity"]["width"]
CAVITY_FLOOR = CFG["weight_cavity"]["floor"]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _pin_positions(width: float, depth: float,
                   inset_x: float, inset_y: float):
    """Return (x, y) positions for 4 alignment pins near the corners."""
    hx = width / 2 - inset_x
    hy = depth / 2 - inset_y
    return [(-hx, -hy), (-hx, hy), (hx, -hy), (hx, hy)]


def _cut_remote_pockets(
    body: cq.Workplane,
    top_z: float,
    remote_long_count: int, remote_long_width: float, remote_long_depth: float,
    remote_long_pocket_depth: float, remote_long_fillet: float,
    remote_short_count: int, remote_short_width: float, remote_short_depth: float,
    remote_short_pocket_depth: float, remote_short_fillet: float,
    remote_spacing: float, remote_offset_x: float,
) -> cq.Workplane:
    """Cut long and short rectangular remote pockets from the top face.

    Long slots are laid out first (leftmost), then short slots to their right.
    The whole group is centered on *remote_offset_x*.
    """
    # Build a list of (width, depth, pocket_depth, fillet) for each slot
    slots = (
        [(remote_long_width, remote_long_depth, remote_long_pocket_depth, remote_long_fillet)] * remote_long_count
        + [(remote_short_width, remote_short_depth, remote_short_pocket_depth, remote_short_fillet)] * remote_short_count
    )
    total_count = len(slots)
    if total_count == 0:
        return body

    # All slots use the same width for X-spacing purposes
    widths = [s[0] for s in slots]
    total_span = sum(widths) + (total_count - 1) * remote_spacing

    # X position of the left edge of the first slot
    cursor_x = remote_offset_x - total_span / 2

    for (sw, sd, spd, sf) in slots:
        rx = cursor_x + sw / 2  # center of this slot
        safe_rf = safe_fillet_radius(sf, sw, sd)
        pocket = (
            cq.Workplane("XY")
            .workplane(offset=top_z)
            .center(rx, 0)
            .rect(sw, sd)
            .extrude(-spd)
        )
        if safe_rf > 0.01:
            pocket = pocket.edges("|Z").fillet(safe_rf)
        body = body.cut(pocket)
        cursor_x += sw + remote_spacing

    return body


def _cut_pen_pockets(
    body: cq.Workplane,
    top_z: float,
    pen_diameter: float,
    pen_pocket_depth: float,
    pen_positions: list,
) -> cq.Workplane:
    """Cut circular pen pockets from the top face at explicit (x, y) positions."""
    for (px, py) in pen_positions:
        pocket = (
            cq.Workplane("XY")
            .workplane(offset=top_z)
            .center(px, py)
            .circle(pen_diameter / 2)
            .extrude(-pen_pocket_depth)
        )
        body = body.cut(pocket)
    return body


def _cut_weight_cavity(
    body: cq.Workplane,
    split_z: float,
    cavity_length: float,
    cavity_width: float,
    cavity_floor: float,
) -> cq.Workplane:
    """Cut the ballast cavity: a rectangular pocket centered in X and Y,
    rising from *cavity_floor* up through the split face at *split_z*.

    Walls are closed on all four sides; the only opening is the split face,
    which the top half covers once glued on.
    """
    overshoot = 1.0
    cavity_height = split_z - cavity_floor
    if cavity_height <= 0:
        raise ValueError(
            f"weight cavity floor ({cavity_floor}) must be below split z ({split_z})"
        )
    cavity = (
        cq.Workplane("XY")
        .box(cavity_length, cavity_width, cavity_height + overshoot,
             centered=(True, True, False))
        .translate((0, 0, cavity_floor))
    )
    return body.cut(cavity)


def _cut_pin_holes(
    body: cq.Workplane,
    face_z: float,
    depth_into_body: float,
    hole_diameter: float,
    width: float, depth: float,
    inset_x: float, inset_y: float,
) -> cq.Workplane:
    """Cut alignment pin holes into a face at *face_z*, going inward."""
    for (px, py) in _pin_positions(width, depth, inset_x, inset_y):
        hole = (
            cq.Workplane("XY")
            .workplane(offset=face_z)
            .center(px, py)
            .circle(hole_diameter / 2)
            .extrude(-depth_into_body)
        )
        body = body.cut(hole)
    return body




# ---------------------------------------------------------------------------
# Build stages — reference / visualization
# ---------------------------------------------------------------------------

def build_body(
    width: float = BODY_WIDTH,
    depth: float = BODY_DEPTH,
    height: float = BODY_HEIGHT,
    fillet: float = BODY_FILLET,
    **_kw,
) -> cq.Workplane:
    """Stage: solid rectangular block — check overall size."""
    return filleted_box(width, depth, height, fillet)


def build_pockets(
    width: float = BODY_WIDTH,
    depth: float = BODY_DEPTH,
    height: float = BODY_HEIGHT,
    fillet: float = BODY_FILLET,
    remote_long_count: int = REMOTE_LONG_COUNT,
    remote_long_width: float = REMOTE_LONG_WIDTH,
    remote_long_depth: float = REMOTE_LONG_DEPTH,
    remote_long_pocket_depth: float = REMOTE_LONG_POCKET_DEPTH,
    remote_long_fillet: float = REMOTE_LONG_FILLET,
    remote_short_count: int = REMOTE_SHORT_COUNT,
    remote_short_width: float = REMOTE_SHORT_WIDTH,
    remote_short_depth: float = REMOTE_SHORT_DEPTH,
    remote_short_pocket_depth: float = REMOTE_SHORT_POCKET_DEPTH,
    remote_short_fillet: float = REMOTE_SHORT_FILLET,
    remote_spacing: float = REMOTE_SPACING,
    remote_offset_x: float = REMOTE_OFFSET_X,
    pen_diameter: float = PEN_DIAMETER,
    pen_pocket_depth: float = PEN_POCKET_DEPTH,
    pen_positions: list = PEN_POSITIONS,
    **_kw,
) -> cq.Workplane:
    """Stage: body with remote & pen pockets cut from the top."""
    body = filleted_box(width, depth, height, fillet)
    body = _cut_remote_pockets(
        body, height,
        remote_long_count, remote_long_width, remote_long_depth,
        remote_long_pocket_depth, remote_long_fillet,
        remote_short_count, remote_short_width, remote_short_depth,
        remote_short_pocket_depth, remote_short_fillet,
        remote_spacing, remote_offset_x,
    )
    body = _cut_pen_pockets(
        body, height,
        pen_diameter, pen_pocket_depth, pen_positions,
    )
    return body


def build_full(
    width: float = BODY_WIDTH,
    depth: float = BODY_DEPTH,
    height: float = BODY_HEIGHT,
    fillet: float = BODY_FILLET,
    remote_long_count: int = REMOTE_LONG_COUNT,
    remote_long_width: float = REMOTE_LONG_WIDTH,
    remote_long_depth: float = REMOTE_LONG_DEPTH,
    remote_long_pocket_depth: float = REMOTE_LONG_POCKET_DEPTH,
    remote_long_fillet: float = REMOTE_LONG_FILLET,
    remote_short_count: int = REMOTE_SHORT_COUNT,
    remote_short_width: float = REMOTE_SHORT_WIDTH,
    remote_short_depth: float = REMOTE_SHORT_DEPTH,
    remote_short_pocket_depth: float = REMOTE_SHORT_POCKET_DEPTH,
    remote_short_fillet: float = REMOTE_SHORT_FILLET,
    remote_spacing: float = REMOTE_SPACING,
    remote_offset_x: float = REMOTE_OFFSET_X,
    pen_diameter: float = PEN_DIAMETER,
    pen_pocket_depth: float = PEN_POCKET_DEPTH,
    pen_positions: list = PEN_POSITIONS,
    split_z: float = SPLIT_Z,
    cavity_length: float = CAVITY_LENGTH,
    cavity_width: float = CAVITY_WIDTH,
    cavity_floor: float = CAVITY_FLOOR,
    **_kw,
) -> cq.Workplane:
    """Stage: complete organizer (reference — not directly printable).

    Includes the weight cavity as a sealed internal void, exactly as the
    glued assembly ends up.
    """
    body = build_pockets(
        width=width, depth=depth, height=height, fillet=fillet,
        remote_long_count=remote_long_count, remote_long_width=remote_long_width,
        remote_long_depth=remote_long_depth, remote_long_pocket_depth=remote_long_pocket_depth,
        remote_long_fillet=remote_long_fillet,
        remote_short_count=remote_short_count, remote_short_width=remote_short_width,
        remote_short_depth=remote_short_depth, remote_short_pocket_depth=remote_short_pocket_depth,
        remote_short_fillet=remote_short_fillet,
        remote_spacing=remote_spacing, remote_offset_x=remote_offset_x,
        pen_diameter=pen_diameter, pen_pocket_depth=pen_pocket_depth,
        pen_positions=pen_positions,
    )
    body = _cut_weight_cavity(
        body, split_z, cavity_length, cavity_width, cavity_floor,
    )
    return body


# ---------------------------------------------------------------------------
# Build stages — printable parts
# ---------------------------------------------------------------------------

def build_bottom(
    width: float = BODY_WIDTH,
    depth: float = BODY_DEPTH,
    fillet: float = BODY_FILLET,
    split_z: float = SPLIT_Z,
    pin_diameter: float = PIN_DIAMETER,
    pin_height: float = PIN_HEIGHT,
    pin_clearance: float = PIN_CLEARANCE,
    pin_inset_x: float = PIN_INSET_X,
    pin_inset_y: float = PIN_INSET_Y,
    cavity_length: float = CAVITY_LENGTH,
    cavity_width: float = CAVITY_WIDTH,
    cavity_floor: float = CAVITY_FLOOR,
    **_kw,
) -> cq.Workplane:
    """
    Printable bottom half — weight cavity + alignment pin holes on the
    split face.

    The cavity is open only at the split face, so the part prints flat
    with that face up — no rotation, no overhangs.  Drop the weights in,
    then glue the top half on.
    """
    body = filleted_box(width, depth, split_z, fillet)

    # Cut the centered weight cavity, open at the split face
    body = _cut_weight_cavity(
        body, split_z, cavity_length, cavity_width, cavity_floor,
    )

    # Cut alignment pin holes on the split face (top, Z = split_z)
    hole_d = pin_diameter + pin_clearance
    pin_half_h = pin_height / 2
    body = _cut_pin_holes(
        body, split_z, pin_half_h, hole_d,
        width, depth, pin_inset_x, pin_inset_y,
    )

    # Already on the build plate with the split face up — print as-is.
    return on_build_plate(body)


def build_top(
    width: float = BODY_WIDTH,
    depth: float = BODY_DEPTH,
    height: float = BODY_HEIGHT,
    fillet: float = BODY_FILLET,
    split_z: float = SPLIT_Z,
    pin_diameter: float = PIN_DIAMETER,
    pin_height: float = PIN_HEIGHT,
    pin_clearance: float = PIN_CLEARANCE,
    pin_inset_x: float = PIN_INSET_X,
    pin_inset_y: float = PIN_INSET_Y,
    remote_long_count: int = REMOTE_LONG_COUNT,
    remote_long_width: float = REMOTE_LONG_WIDTH,
    remote_long_depth: float = REMOTE_LONG_DEPTH,
    remote_long_pocket_depth: float = REMOTE_LONG_POCKET_DEPTH,
    remote_long_fillet: float = REMOTE_LONG_FILLET,
    remote_short_count: int = REMOTE_SHORT_COUNT,
    remote_short_width: float = REMOTE_SHORT_WIDTH,
    remote_short_depth: float = REMOTE_SHORT_DEPTH,
    remote_short_pocket_depth: float = REMOTE_SHORT_POCKET_DEPTH,
    remote_short_fillet: float = REMOTE_SHORT_FILLET,
    remote_spacing: float = REMOTE_SPACING,
    remote_offset_x: float = REMOTE_OFFSET_X,
    pen_diameter: float = PEN_DIAMETER,
    pen_pocket_depth: float = PEN_POCKET_DEPTH,
    pen_positions: list = PEN_POSITIONS,
    **_kw,
) -> cq.Workplane:
    """
    Printable top half — remote & pen pockets + alignment pin holes on
    the split face (bottom).

    Rotated 180° around the X axis so pocket openings face up and the
    split face (with pin holes) is on top.  Print in this orientation.
    """
    top_height = height - split_z
    body = filleted_box(width, depth, top_height, fillet)

    # Cut remote & pen pockets from the top (which is at Z = top_height)
    body = _cut_remote_pockets(
        body, top_height,
        remote_long_count, remote_long_width, remote_long_depth,
        remote_long_pocket_depth, remote_long_fillet,
        remote_short_count, remote_short_width, remote_short_depth,
        remote_short_pocket_depth, remote_short_fillet,
        remote_spacing, remote_offset_x,
    )
    body = _cut_pen_pockets(
        body, top_height,
        pen_diameter, pen_pocket_depth, pen_positions,
    )

    # Cut alignment pin holes on the split face (bottom, Z = 0)
    # Holes go upward from Z=0 into the body.
    hole_d = pin_diameter + pin_clearance
    pin_half_h = pin_height / 2
    for (px, py) in _pin_positions(width, depth, pin_inset_x, pin_inset_y):
        hole = (
            cq.Workplane("XY")
            .center(px, py)
            .circle(hole_d / 2)
            .extrude(pin_half_h)
        )
        body = body.cut(hole)

    # No rotation needed — pockets already open upward, pin holes on
    # the bottom face (build plate side).  Ready to print as-is.

    return body


def build_peg(
    pin_diameter: float = PIN_DIAMETER,
    pin_height: float = PIN_HEIGHT,
    **_kw,
) -> cq.Workplane:
    """
    Single alignment peg — a plain cylinder.

    Print 4 of these.  They press-fit into the holes on both halves.
    """
    return (
        cq.Workplane("XY")
        .circle(pin_diameter / 2)
        .extrude(pin_height)
    )


def build_pen_insert(
    pen_diameter: float = PEN_DIAMETER,
    pen_pocket_depth: float = PEN_POCKET_DEPTH,
    **_kw,
) -> cq.Workplane:
    """
    Cylindrical insert that sits inside a pen pocket.

    - Diameter is 10% smaller than the pen pocket diameter so it drops
      in with a loose fit.
    - Height is half the pen pocket depth.
    """
    insert_diameter = pen_diameter * 0.9
    insert_height = pen_pocket_depth / 2
    return (
        cq.Workplane("XY")
        .circle(insert_diameter / 2)
        .extrude(insert_height)
    )


def build_pen_insert_short(
    pen_diameter: float = PEN_DIAMETER,
    pen_pocket_depth: float = PEN_POCKET_DEPTH,
    **_kw,
) -> cq.Workplane:
    """
    Short cylindrical insert that sits inside a pen pocket.

    - Diameter is 10% smaller than the pen pocket diameter so it drops
      in with a loose fit.
    - Height is a quarter of the pen pocket depth.
    """
    insert_diameter = pen_diameter * 0.9
    insert_height = pen_pocket_depth / 4
    return (
        cq.Workplane("XY")
        .circle(insert_diameter / 2)
        .extrude(insert_height)
    )


# ---------------------------------------------------------------------------
# Stage registry
# ---------------------------------------------------------------------------

STAGES = {
    "block": build_body,
    "pockets": build_pockets,
    "full": build_full,
    "bottom": build_bottom,
    "top": build_top,
    "peg": build_peg,
    "pen_insert": build_pen_insert,
    "pen_insert_short": build_pen_insert_short,
}


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

PARAMS = {
    # Body
    "width": (BODY_WIDTH, "Overall body width (X)"),
    "depth": (BODY_DEPTH, "Overall body depth (Y)"),
    "height": (BODY_HEIGHT, "Overall body height (Z)"),
    "wall": (BODY_WALL, "Shell wall thickness"),
    "fillet": (BODY_FILLET, "Vertical edge fillet radius"),

    # Remote slots — long
    "remote_long_count": (REMOTE_LONG_COUNT, None, int),
    "remote_long_width": REMOTE_LONG_WIDTH,
    "remote_long_depth": REMOTE_LONG_DEPTH,
    "remote_long_pocket_depth": REMOTE_LONG_POCKET_DEPTH,

    # Remote slots — short
    "remote_short_count": (REMOTE_SHORT_COUNT, None, int),
    "remote_short_width": REMOTE_SHORT_WIDTH,
    "remote_short_depth": REMOTE_SHORT_DEPTH,
    "remote_short_pocket_depth": REMOTE_SHORT_POCKET_DEPTH,

    # Remote layout
    "remote_spacing": REMOTE_SPACING,

    # Pen slots
    "pen_diameter": PEN_DIAMETER,
    "pen_pocket_depth": PEN_POCKET_DEPTH,

    # Split / alignment pins
    "split_z": (SPLIT_Z, "Z height where body splits into two halves"),
    "pin_diameter": PIN_DIAMETER,
    "pin_height": PIN_HEIGHT,

    # Weight cavity
    "cavity_length": (CAVITY_LENGTH, "Weight cavity span along X"),
    "cavity_width": (CAVITY_WIDTH, "Weight cavity span along Y"),
    "cavity_floor": (CAVITY_FLOOR, "Solid floor thickness under the cavity (Z)"),
}


if __name__ == "__main__":
    run(__file__, STAGES, PARAMS)
