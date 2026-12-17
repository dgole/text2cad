#!/usr/bin/env python3
"""
Bottle Tree — folding-arm hinge coupon (experiment)

Description:
    Tests whether the tree's arms can fold up against the column. Two parts:

    hinge_arm   A full-length arm as a separate part. It prints lying on its
                side, standing on two fin tips of its X section, so the
                layers run along its length and the whole root profile is in
                the print plane. The root is a hook: a round seat open on the
                arm's underside, with a spring finger and barb on one side of
                the mouth, and a heel behind it.
    hinge_stub  A short piece of column with a pivot bar bridging two ears
                and a flat stop face below it. Prints upright.

    Hold the arm upright against the stub, mouth facing out, and pull it
    outward onto the bar until it clicks. Swung down to the peg angle the
    heel lands on the stop face; a bottle's weight pulls the seat's solid
    back wall onto the bar and presses the heel on the stop, so nothing in
    the load path depends on the spring finger.

    The stub stage also proves the hinge in CAD before anything is printed:
    the arm swings freely from the peg angle to upright, cannot swing below
    the peg angle, has room behind the bar to be started onto it, and once
    seated is caught by the barb.

Usage:
    python hinge.py hinge_arm
    python hinge.py hinge_stub
    python hinge.py hinge_arm --hinge-snap-interference 0.5
"""

from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import List, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import cadquery as cq  # noqa: E402
from cad.cli import load_config, run  # noqa: E402
from cad.geometry import on_build_plate  # noqa: E402
import tree as T  # noqa: E402  - the peg builder and print checks are shared

CFG = load_config(__file__)

STANDOFF = CFG["hinge_pivot_standoff"]
STOP_PROUD = CFG["hinge_stop_face_proud"]
BAR_DIAMETER = CFG["hinge_bar_diameter"]
SEAT_CLEARANCE = CFG["hinge_seat_clearance"]
SIDE_CLEARANCE = CFG["hinge_side_clearance"]
EAR_THICKNESS = CFG["hinge_ear_thickness"]
EAR_WALL = CFG["hinge_ear_wall"]
FINGER_THICKNESS = CFG["hinge_snap_finger_thickness"]
SNAP_INTERFERENCE = CFG["hinge_snap_interference"]
SLIT_WIDTH = CFG["hinge_snap_slit_width"]
RELIEF_HEIGHT = CFG["hinge_snap_relief_height"]
TANG_ROOF = CFG["hinge_tang_roof"]
TANG_BELOW = CFG["hinge_tang_below_pivot"]
HEEL_FACE = CFG["hinge_heel_face_length"]
FOOT_TRIM = CFG["hinge_arm_foot_trim"]
STUB_HEIGHT = CFG["hinge_stub_height"]
STUB_FOOT_DIAMETER = CFG["hinge_stub_foot_diameter"]
STUB_FOOT_THICKNESS = CFG["hinge_stub_foot_thickness"]

# The arm is drawn in its own frame with the pivot at the origin: u along the
# arm toward the tip, v toward the arm's upper side, w along the hinge axis.
# It is built and printed with u, v, w on X, Y, Z.

Point = Tuple[float, float]


# ---------------------------------------------------------------------------
# Derived geometry
# ---------------------------------------------------------------------------

def _tang_thickness() -> float:
    """Thickness of the arm's root along the hinge axis: the X section's
    extent across its fin tips, less the trimmed feet, so the root and the
    feet share one flat face on the bed."""
    reach = (T.PEG_WIDTH / 2 + T.PEG_FIN / 2) / math.sqrt(2)
    return 2 * (reach - FOOT_TRIM)


def _pivot_from_wall() -> float:
    """Pivot centre out from the column's outer wall."""
    return STOP_PROUD + STANDOFF


def _arm_length() -> float:
    """Arm length along its path from the pivot. The pivot sits on the line
    the fixed peg's axis takes from the wall, so this puts the tip of a
    folding arm where the fixed peg's tip is."""
    return T.PEG_LENGTH - _pivot_from_wall() / math.cos(math.radians(T.PEG_ANGLE))


def _heel_face() -> Tuple[Point, Point]:
    """Bottom and top of the heel flat in the arm frame. With the arm down at
    the peg angle the flat lies on the stop face, STANDOFF behind the pivot."""
    a = math.radians(T.PEG_ANGLE)

    def arm_frame(z_world: float) -> Point:
        return (-STANDOFF * math.cos(a) + z_world * math.sin(a),
                STANDOFF * math.sin(a) + z_world * math.cos(a))

    z_low = (-TANG_BELOW - STANDOFF * math.sin(a)) / math.cos(a)
    return arm_frame(z_low), arm_frame(z_low + HEEL_FACE)


def _hump_height() -> float:
    """Height of the root above the pivot: the relief pocket plus its roof."""
    return RELIEF_HEIGHT + TANG_ROOF


def _install_shift() -> float:
    """How far behind its seated position the arm starts, with the bar just
    outside the mouth."""
    return TANG_BELOW + BAR_DIAMETER / 2


def _check_hinge(interference: float, finger: float) -> None:
    room = STANDOFF - (_hump_height() + _install_shift())
    if room < 0.5:
        raise ValueError(
            f"no room to start the arm onto the bar: the root stands {_hump_height():.1f} "
            f"above the pivot and must start {_install_shift():.1f} behind its seat, but "
            f"hinge_pivot_standoff is only {STANDOFF}")
    length = RELIEF_HEIGHT + TANG_BELOW
    strain = 1.5 * finger * interference / length ** 2
    if strain > 0.015:
        raise ValueError(
            f"the spring finger would strain {strain * 100:.1f}% going over the bar "
            f"(limit 1.5% for PLA); thin hinge_snap_finger_thickness ({finger}), cut "
            f"hinge_snap_interference ({interference}) or lengthen the finger ({length})")
    width = _tang_thickness()
    force = 3000.0 * width * finger ** 3 * interference / (4 * length ** 3)
    print(f"hinge: finger {length:.1f} long strains {strain * 100:.2f}% and presses "
          f"{force:.0f} N on the bar going on; {room:.1f} mm to spare behind the bar",
          file=sys.stderr)


# ---------------------------------------------------------------------------
# Arm
# ---------------------------------------------------------------------------

def _prism(points: List[Point], thickness: float) -> cq.Workplane:
    """A polygon in the arm's u-v plane, extruded symmetrically along w."""
    return (cq.Workplane("XY").polyline(points).close().extrude(thickness)
            .translate((0, 0, -thickness / 2)))


def _slab(u0: float, u1: float, v0: float, v1: float, thickness: float) -> cq.Workplane:
    return _prism([(u0, v0), (u1, v0), (u1, v1), (u0, v1)], thickness)


def _arm_at_pivot(seat_clearance: float = SEAT_CLEARANCE,
                  interference: float = SNAP_INTERFERENCE,
                  finger: float = FINGER_THICKNESS) -> cq.Workplane:
    """The arm in its own frame, pivot at the origin."""
    thickness = _tang_thickness()
    cut = thickness + 2.0
    seat_r = BAR_DIAMETER / 2 + seat_clearance
    barb = interference + 2 * seat_clearance  # mouth = bar diameter - interference
    hump = _hump_height()
    slit_inner = seat_r + finger
    slit_outer = slit_inner + SLIT_WIDTH
    cross_start = slit_outer + 1.0
    forward = cross_start + 6.0
    cross_reach = (T.PEG_WIDTH / 2 + T.PEG_FIN / 2) / math.sqrt(2)

    heel_low, heel_high = _heel_face()
    outline = [
        heel_low,
        (forward, -TANG_BELOW),
        (forward, 0.8 * cross_reach),
        (slit_outer + 3.0, hump),
        (-(seat_r + 2.5), hump),
        heel_high,
    ]
    if math.hypot(-(seat_r + 2.5), hump) > STANDOFF - 0.5:
        raise ValueError("the root's upper corner would scrape the stop face as it swings")
    tang = _prism(outline, thickness)

    # The hook: a round seat, a mouth through the underside, a relief pocket
    # that frees the finger's inner face above the pivot, and a slit that
    # frees its outer face.
    seat = cq.Workplane("XY").circle(seat_r).extrude(cut).translate((0, 0, -cut / 2))
    mouth = _slab(-seat_r, seat_r, -TANG_BELOW - 1.0, 0.0, cut)
    relief = _slab(0.0, seat_r, 0.0, RELIEF_HEIGHT, cut)
    slit = _slab(slit_inner, slit_outer, -TANG_BELOW - 1.0, RELIEF_HEIGHT, cut)
    tang = tang.cut(seat).cut(mouth).cut(relief).cut(slit)

    # The barb on the finger: a 45 degree lead-in below, and above it a nearly
    # flat face tucked just under the seated bar.
    barb_u = seat_r - barb
    keep_off = BAR_DIAMETER / 2 + 0.12
    if barb_u >= keep_off:
        raise ValueError("the barb does not reach under the bar; raise hinge_snap_interference")
    barb_top = -math.sqrt(keep_off ** 2 - barb_u ** 2)
    if -TANG_BELOW + barb >= barb_top - 0.3:
        raise ValueError(
            f"hinge_tang_below_pivot {TANG_BELOW} leaves no height for the barb under the bar")
    tang = tang.union(_prism([
        (seat_r + 0.2, -TANG_BELOW),
        (seat_r, -TANG_BELOW),
        (barb_u, -TANG_BELOW + barb),
        (barb_u, barb_top),
        (seat_r, barb_top + 0.2),
        (seat_r + 0.2, barb_top + 0.2),
    ], thickness))

    # The cruciform arm, turned so its upturned tip bends in the u-v plane,
    # with the fin tips sliced off to the root's thickness.
    peg = (T._peg_along_x(_arm_length(), T.PEG_WIDTH, T.PEG_FIN, cross_start,
                          T.PEG_UPTURN_LENGTH, T.PEG_UPTURN_ANGLE - T.PEG_ANGLE)
           .rotate((0, 0, 0), (1, 0, 0), -90))
    big = 4 * T.PEG_LENGTH
    peg = peg.intersect(cq.Workplane("XY").box(big, big, thickness))
    needs = T._threading_diameter(peg.rotate((0, 0, 0), (1, 0, 0), 90))
    if needs > T.BOTTLE_BORE_DIAMETER - 2.0:
        raise ValueError(f"the arm needs a {needs:.2f} mm bore; the bottle bore is "
                         f"{T.BOTTLE_BORE_DIAMETER}")
    return tang.union(peg).clean()


def build_hinge_arm(
    hinge_seat_clearance: float = SEAT_CLEARANCE,
    hinge_snap_interference: float = SNAP_INTERFERENCE,
    hinge_snap_finger_thickness: float = FINGER_THICKNESS,
) -> cq.Workplane:
    """The folding arm, lying on its side as it prints."""
    _check_hinge(hinge_snap_interference, hinge_snap_finger_thickness)
    arm = _arm_at_pivot(hinge_seat_clearance, hinge_snap_interference,
                        hinge_snap_finger_thickness)
    return T._check_print(on_build_plate(arm), "hinge arm")


# ---------------------------------------------------------------------------
# Stub
# ---------------------------------------------------------------------------

def _plate(points: List[Point], thickness: float, y_centre: float) -> cq.Workplane:
    """A polygon in the stub's X-Z plane, `thickness` wide about y_centre."""
    return (cq.Workplane("XZ").polyline(points).close().extrude(thickness)
            .translate((0, y_centre + thickness / 2, 0)))


def _pivot() -> Point:
    """Pivot centre (x, z) in the stub. Its height is derived: the ears are
    braced down to the column at 45 degrees so they print without supports,
    and that brace has to land above the foot."""
    wall_r = T.COLUMN_DIAMETER / 2
    x = wall_r + _pivot_from_wall()
    ear_r = BAR_DIAMETER / 2 + EAR_WALL
    brace = x + ear_r - (wall_r - 4.0)
    return x, STUB_FOOT_THICKNESS + 0.5 + 1.0 + brace


def _stub_solid() -> cq.Workplane:
    wall_r = T.COLUMN_DIAMETER / 2
    inner = wall_r - 4.0  # how far the bracket is buried in the column wall
    stop_x = wall_r + STOP_PROUD
    pivot_x, pivot_z = _pivot()
    ear_r = BAR_DIAMETER / 2 + EAR_WALL
    gap = _tang_thickness() + 2 * SIDE_CLEARANCE
    width = gap + 2 * EAR_THICKNESS
    top = pivot_z + ear_r

    if STUB_HEIGHT < top + 0.5:
        raise ValueError(f"hinge_stub_height {STUB_HEIGHT} is below the ears' top at {top:.1f}")
    heel_low, _ = _heel_face()
    tail = math.hypot(*heel_low)
    if pivot_z - tail < STUB_FOOT_THICKNESS + 1.0:
        raise ValueError("the folded arm's heel would hit the stub's foot")

    body = cq.Workplane("XY").circle(wall_r).extrude(STUB_HEIGHT)
    body = body.union(cq.Workplane("XY").circle(STUB_FOOT_DIAMETER / 2)
                      .extrude(STUB_FOOT_THICKNESS))

    # Ears: flat on top, round the bar with a chamfered nose, and braced back
    # to the column at 45 degrees underneath.
    ear = [
        (inner, top),
        (pivot_x, top),
        (pivot_x + ear_r, pivot_z),
        (pivot_x + ear_r, pivot_z - 1.0),
        (inner, pivot_z - 1.0 - (pivot_x + ear_r - inner)),
    ]
    for side in (1, -1):
        body = body.union(_plate(ear, EAR_THICKNESS, side * (gap + EAR_THICKNESS) / 2))

    # Stop face between the ears, chamfered underneath for the same reason.
    a = math.radians(T.PEG_ANGLE)
    heel_bottom_z = pivot_z + (-TANG_BELOW - STANDOFF * math.sin(a)) / math.cos(a)
    block_bottom = heel_bottom_z - 2.0
    body = body.union(_plate([
        (inner, top),
        (stop_x, top),
        (stop_x, block_bottom),
        (inner, block_bottom - (stop_x - inner)),
    ], width, 0.0))

    bar = (cq.Workplane("XZ").center(pivot_x, pivot_z).circle(BAR_DIAMETER / 2)
           .extrude(width).translate((0, width / 2, 0)))
    body = body.union(bar)

    core = (cq.Workplane("XY").circle(T.CORE_DIAMETER / 2).extrude(STUB_HEIGHT + 2)
            .translate((0, 0, -1)))
    return body.cut(core).clean()


def _arm_in_stub(arm: cq.Workplane, angle_deg: float, dx: float = 0.0,
                 dz: float = 0.0) -> cq.Workplane:
    """The arm on the stub's pivot at angle_deg above horizontal, optionally
    slid off its seat by (dx, dz)."""
    pivot_x, pivot_z = _pivot()
    return (arm.rotate((0, 0, 0), (1, 0, 0), 90)          # v up, w along the hinge
            .rotate((0, 0, 0), (0, 1, 0), -angle_deg)      # swing up from horizontal
            .translate((pivot_x + dx, 0, pivot_z + dz)))


def _check_swing(stub: cq.Workplane, arm: cq.Workplane) -> None:
    """Prove the hinge on the built solids."""
    down = T.PEG_ANGLE

    def clash(angle: float, dx: float = 0.0, dz: float = 0.0) -> float:
        return T._overlap(stub, _arm_in_stub(arm, angle, dx, dz))

    for angle in (down + 1.0, 55.0, 65.0, 75.0, 85.0, 90.0):
        if angle < down:
            continue
        volume = clash(angle)
        if volume > 0.5:
            raise ValueError(f"hinge: the arm fouls the stub by {volume:.1f} mm^3 at {angle} degrees")
    if clash(down - 2.0) < 1.0:
        raise ValueError("hinge: nothing stops the arm swinging below the peg angle")
    start = clash(90.0, dx=-(_install_shift() + 0.3))
    if start > 0.5:
        raise ValueError(f"hinge: no room to start the upright arm onto the bar ({start:.1f} mm^3)")
    if clash(90.0, dx=-1.5) < 0.5:
        raise ValueError("hinge: the barb does not catch the bar when the upright arm is pushed back")
    # The stub is too short to show it, so fold the arm against a column of
    # full height: the upturned tip points in at the column when folded.
    pivot_x, pivot_z = _pivot()
    column = (cq.Workplane("XY").circle(T.COLUMN_DIAMETER / 2).extrude(2 * T.PEG_LENGTH)
              .translate((0, 0, pivot_z)))
    folded = _arm_in_stub(arm, 90.0)
    if T._overlap(column, folded) > 0.5:
        raise ValueError("hinge: the folded arm's tip runs into the column")
    box = folded.val().BoundingBox()
    print(f"hinge: swings free from {down:.0f} to 90 degrees, stops at {down:.0f}, "
          f"starts onto the bar upright, and the barb catches; folded, the tip clears "
          f"the column by {box.xmin - T.COLUMN_DIAMETER / 2:.1f} mm and the arm's "
          f"outside is {box.xmax:.1f} mm from the axis", file=sys.stderr)


def build_hinge_stub() -> cq.Workplane:
    """A short piece of column with the pivot bar, ears and stop face."""
    _check_hinge(SNAP_INTERFERENCE, FINGER_THICKNESS)
    stub = T._check_print(_stub_solid(), "hinge stub")
    _check_swing(stub, _arm_at_pivot())
    return stub


STAGES = {
    "hinge_arm": build_hinge_arm,
    "hinge_stub": build_hinge_stub,
}

PARAMS = {
    "hinge_seat_clearance": (SEAT_CLEARANCE, "Radial clearance of the seat around the bar"),
    "hinge_snap_interference": (SNAP_INTERFERENCE, "How far the bar pushes the finger aside"),
    "hinge_snap_finger_thickness": (FINGER_THICKNESS, "Thickness of the spring finger"),
}


if __name__ == "__main__":
    run(__file__, STAGES, PARAMS)
