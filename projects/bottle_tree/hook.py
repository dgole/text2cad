#!/usr/bin/env python3
"""
Bottle Tree — folding-arm hook coupon (experiment)

Description:
    Tests whether the tree's arms can fold up against the column. Two parts:

    hook_arm    A full-length arm as a separate part. It prints lying on its
                side, standing on two fin tips of its X section, so the
                layers run along its length and the whole root profile is in
                the print plane. The root is a hook: a round seat open on the
                arm's underside, with a spring finger and barb on one side of
                the mouth, and a heel behind it.
    hook_stub   A short piece of column with a pivot bar bridging two ears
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
    python hook.py hook_arm
    python hook.py hook_stub
    python hook.py hook_arm --hook-snap-interference 0.5
"""

from __future__ import annotations

import math
import sys
from pathlib import Path
import functools
from typing import List, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import cadquery as cq  # noqa: E402
from cad.cli import load_config, run  # noqa: E402
from cad.geometry import on_build_plate  # noqa: E402
import tree as T  # noqa: E402  - the peg builder and print checks are shared

CFG = load_config(__file__)

STANDOFF = CFG["hook_pivot_standoff"]
STOP_PROUD = CFG["hook_stop_face_proud"]
BAR_DIAMETER = CFG["hook_bar_diameter"]
SEAT_CLEARANCE = CFG["hook_seat_clearance"]
SIDE_CLEARANCE = CFG["hook_side_clearance"]
LAYER_HEIGHT = CFG["print_layer_height"]
EAR_GAP_OVER_ARM = CFG["hook_ear_gap_over_arm"]
COUPON_HINGES = CFG["hook_coupon_hinges"]
EAR_THICKNESS = CFG["hook_ear_thickness"]
EAR_WALL = CFG["hook_ear_wall"]
FINGER_THICKNESS = CFG["hook_snap_finger_thickness"]
SNAP_INTERFERENCE = CFG["hook_snap_interference"]
SLIT_WIDTH = CFG["hook_snap_slit_width"]
RELIEF_HEIGHT = CFG["hook_snap_relief_height"]
TANG_ROOF = CFG["hook_tang_roof"]
TANG_BELOW = CFG["hook_tang_below_pivot"]
HEEL_FACE = CFG["hook_heel_face_length"]
HEEL_TIP_RADIUS = CFG["hook_heel_tip_radius"]
REST_ANGLE = CFG["hook_arm_rest_angle_deg"]
TIP_PAD_DIAMETER = CFG["hook_arm_tip_pad_diameter"]
TIP_PAD_THICKNESS = CFG["hook_arm_tip_pad_thickness"]
TIP_PAD_OVERLAP = CFG["hook_arm_tip_pad_overlap"]
TIP_WEB_LENGTH = CFG["hook_arm_tip_web_length"]
TIP_WEB_THICKNESS = CFG["hook_arm_tip_web_thickness"]
FOOT_TRIM = CFG["hook_arm_foot_trim"]
STUB_HEIGHT = CFG["hook_stub_height"]
STUB_FOOT_DIAMETER = CFG["hook_stub_foot_diameter"]
STUB_FOOT_THICKNESS = CFG["hook_stub_foot_thickness"]
TIP_LOAD = CFG["hinge_design_tip_load_n"]  # a property of the bottle, shared with hinge.py

MAX_SNAP_STRAIN = 0.02      # in the spring finger as the bar goes in. 0.015 on the first print; the fork's blades went on at 0.019 without marking
MAX_BENDING_STRESS = 10.0   # MPa under the design load, held for hours: about a fifth of PLA's strength

# The arm is drawn in its own frame with the pivot at the origin: u along the
# arm toward the tip, v toward the arm's upper side, w along the hinge axis.
# It is built and printed with u, v, w on X, Y, Z.

Point = Tuple[float, float]


# ---------------------------------------------------------------------------
# Derived geometry
# ---------------------------------------------------------------------------

def _peg_thickness() -> float:
    """The arm's extent along the hinge axis: the X section across its fin
    tips, less the trimmed feet it stands on as it prints."""
    reach = (T.PEG_WIDTH / 2 + T.PEG_FIN / 2) / math.sqrt(2)
    return 2 * (reach - FOOT_TRIM)


def _ear_gap() -> float:
    """Clear width between the ears: set from the arm, not from the hook,
    so tightening the hook's fit never moves the ears."""
    return _peg_thickness() + EAR_GAP_OVER_ARM


def _tang_thickness() -> float:
    """Width of the hook along the hinge axis: the gap between the ears
    less the clearance each side. At least the arm's own width; any more
    than that stands above the arm as it lies on the bed, so the hook and
    the arm's feet still share one flat face."""
    width = _ear_gap() - 2 * SIDE_CLEARANCE
    if width < _peg_thickness() - 0.001:
        raise ValueError(
            f"hook_side_clearance {SIDE_CLEARANCE} makes the hook {width:.2f} wide, narrower "
            f"than the arm lying on its side ({_peg_thickness():.2f}); it would not reach the "
            f"bed. hook_ear_gap_over_arm is {EAR_GAP_OVER_ARM}")
    # The arm prints lying on its side, so this width is its height on the
    # bed and can only come out as a whole number of layers.
    layers = width / LAYER_HEIGHT
    if abs(layers - round(layers)) > 0.05:
        below, above = math.floor(layers) * LAYER_HEIGHT, math.ceil(layers) * LAYER_HEIGHT
        gap = _ear_gap()
        raise ValueError(
            f"hook_side_clearance {SIDE_CLEARANCE} makes the hook {width:.2f} wide, which is "
            f"{layers:.2f} layers of {LAYER_HEIGHT}; it would print {below:.1f} or {above:.1f}. "
            f"In the {gap:.2f} gap, the clearances that print as drawn are "
            f"{(gap - above) / 2:.2f} and {(gap - below) / 2:.2f} per side")
    return width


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
    its rest angle the flat lies on the stop face, STANDOFF behind the pivot.
    Which patch of the stop face it lands on is fixed by the hinge, which is
    drawn for the peg angle: the patch does not move when the arm's rest
    angle does, so a steeper arm fits a hinge already printed."""
    hinge = math.radians(T.PEG_ANGLE)
    rest = math.radians(REST_ANGLE)
    if REST_ANGLE < T.PEG_ANGLE - 0.001:
        raise ValueError(f"hook_arm_rest_angle_deg {REST_ANGLE} is below peg_angle_deg "
                         f"{T.PEG_ANGLE}; the heel is only drawn for the same angle or steeper")

    def arm_frame(z_world: float) -> Point:
        return (-STANDOFF * math.cos(rest) + z_world * math.sin(rest),
                STANDOFF * math.sin(rest) + z_world * math.cos(rest))

    z_low = (-TANG_BELOW - STANDOFF * math.sin(hinge)) / math.cos(hinge)
    return arm_frame(z_low), arm_frame(z_low + HEEL_FACE)


def _tail_knee(seat_clearance: float = SEAT_CLEARANCE) -> Point:
    """Where the root's flat underside ends behind the seat. At the peg
    angle the underside runs straight on to the heel; a steeper arm's heel
    sits higher, and the underside slopes up to it from here."""
    return (-(BAR_DIAMETER / 2 + seat_clearance + 2.5), -TANG_BELOW)


def _heel_corner() -> Tuple[Point, Point, Point, float]:
    """The point where the underside meets the heel flat: unit vectors along
    the underside and along the flat, both leading away from the point, the
    underside's normal pointing into the arm, and how much of each face the
    round on the point takes away. The faces meet at a sharp angle, so a
    small radius reaches a long way along each."""
    heel_low, _ = _heel_face()
    knee = _tail_knee()
    rest = math.radians(REST_ANGLE)
    span = math.hypot(knee[0] - heel_low[0], knee[1] - heel_low[1])
    along = ((knee[0] - heel_low[0]) / span, (knee[1] - heel_low[1]) / span)
    flat = (math.sin(rest), math.cos(rest))
    corner = math.acos(along[0] * flat[0] + along[1] * flat[1])
    lost = HEEL_TIP_RADIUS / math.tan(corner / 2)
    if lost > HEEL_FACE - 3.0:
        raise ValueError(
            f"hook_heel_tip_radius {HEEL_TIP_RADIUS} takes {lost:.1f} mm off the heel flat "
            f"(hook_heel_face_length {HEEL_FACE}), leaving under 3 mm to land on the stop")
    return along, (-along[1], along[0]), flat, lost


def _heel_tip_round() -> float:
    return _heel_corner()[3]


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
            f"hook_pivot_standoff is only {STANDOFF}")
    length = RELIEF_HEIGHT + TANG_BELOW
    strain = 1.5 * finger * interference / length ** 2
    if strain > MAX_SNAP_STRAIN:
        raise ValueError(
            f"the spring finger would strain {strain * 100:.1f}% going over the bar "
            f"(limit {MAX_SNAP_STRAIN * 100:.1f}% for PLA); thin hook_snap_finger_thickness ({finger}), cut "
            f"hook_snap_interference ({interference}) or lengthen the finger ({length})")
    width = _tang_thickness()
    force = 3000.0 * width * finger ** 3 * interference / (4 * length ** 3)
    print(f"hook: finger {length:.1f} long strains {strain * 100:.2f}% and presses "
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


TIP_WEB_SHORT = 3.5   # the skin stops this far short of the tip's rounded end


def _tip_line() -> Tuple[Point, Point]:
    """Where the tip turns up, and the unit direction it then runs in."""
    turn = math.radians(T.PEG_UPTURN_ANGLE - REST_ANGLE)
    return (_arm_length() - T.PEG_UPTURN_LENGTH, 0.0), (math.cos(turn), math.sin(turn))


def _tip_web(bottom: float) -> cq.Workplane:
    """The skin between the arm's two feet at its tip end, lying on the bed
    side of the arm (w = bottom). It follows the arm round the upturn."""
    (bend_u, _), (du, dv) = _tip_line()
    reach = (T.PEG_WIDTH / 2 + T.PEG_FIN / 2) / math.sqrt(2)
    # Half the valley's width where the feet meet the bed, plus a little
    # to run into the feet either side.
    half = (reach - FOOT_TRIM) - T.PEG_FIN / math.sqrt(2) + 0.3
    along_tip = T.PEG_UPTURN_LENGTH - TIP_WEB_SHORT
    along_shaft = TIP_WEB_LENGTH - T.PEG_UPTURN_LENGTH
    if along_tip < 2.0 or along_shaft < 2.0:
        raise ValueError(
            f"hook_arm_tip_web_length {TIP_WEB_LENGTH} leaves {along_shaft:.1f} mm of skin on "
            f"the shaft and {along_tip:.1f} on the tip; each needs at least 2")
    shaft = [(bend_u - along_shaft, -half), (bend_u, -half), (bend_u, half),
             (bend_u - along_shaft, half)]
    tip = [(bend_u + dv * half, -du * half),
           (bend_u + du * along_tip + dv * half, dv * along_tip - du * half),
           (bend_u + du * along_tip - dv * half, dv * along_tip + du * half),
           (bend_u - dv * half, du * half)]
    web = cq.Workplane("XY").polyline(shaft).close().extrude(TIP_WEB_THICKNESS)
    web = web.union(cq.Workplane("XY").polyline(tip).close().extrude(TIP_WEB_THICKNESS))
    web = web.union(cq.Workplane("XY").center(bend_u, 0.0).circle(half).extrude(TIP_WEB_THICKNESS))
    return web.translate((0, 0, bottom))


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
    outline = [heel_low]
    if heel_low[1] > -TANG_BELOW + 0.001:
        outline.append(_tail_knee(seat_clearance))
    outline += [
        (forward, -TANG_BELOW),
        (forward, 0.8 * cross_reach),
        (slit_outer + 3.0, hump),
        (-(seat_r + 2.5), hump),
        heel_high,
    ]
    if math.hypot(-(seat_r + 2.5), hump) > STANDOFF - 0.5:
        raise ValueError("the root's upper corner would scrape the stop face as it swings")
    tang = _prism(outline, thickness)

    # Round the point where the underside meets the heel flat.
    if HEEL_TIP_RADIUS > 0:
        along, inward, flat, lost = _heel_corner()
        centre = (heel_low[0] + lost * along[0] + HEEL_TIP_RADIUS * inward[0],
                  heel_low[1] + lost * along[1] + HEEL_TIP_RADIUS * inward[1])
        corner = _prism([
            (heel_low[0] - 0.01 * (along[0] + inward[0]), heel_low[1] - 0.01 * (along[1] + inward[1])),
            (heel_low[0] + lost * along[0] - 0.01 * inward[0],
             heel_low[1] + lost * along[1] - 0.01 * inward[1]),
            centre,
            (heel_low[0] + lost * flat[0], heel_low[1] + lost * flat[1]),
        ], cut)
        corner = corner.cut(cq.Workplane("XY").center(*centre).circle(HEEL_TIP_RADIUS)
                            .extrude(cut + 2).translate((0, 0, -cut / 2 - 1)))
        tang = tang.cut(corner)

    # The hook: a round seat, a mouth through the underside, a relief pocket
    # that frees the finger's inner face above the pivot, and a slit that
    # frees its outer face.
    seat = cq.Workplane("XY").circle(seat_r).extrude(cut).translate((0, 0, -cut / 2))
    mouth = _slab(-seat_r, seat_r, -TANG_BELOW - 1.0, 0.0, cut)
    relief = _slab(0.0, seat_r, 0.0, RELIEF_HEIGHT, cut)
    # The slit ends in a round, not two square corners, under the bridge.
    slit_r = SLIT_WIDTH / 2
    slit = _slab(slit_inner, slit_outer, -TANG_BELOW - 1.0, RELIEF_HEIGHT - slit_r, cut)
    slit = slit.union(cq.Workplane("XY").center((slit_inner + slit_outer) / 2, RELIEF_HEIGHT - slit_r)
                      .circle(slit_r).extrude(cut).translate((0, 0, -cut / 2)))
    tang = tang.cut(seat).cut(mouth).cut(relief).cut(slit)

    # The barb on the finger: a 45 degree lead-in below, and above it a nearly
    # flat face tucked just under the seated bar.
    barb_u = seat_r - barb
    keep_off = BAR_DIAMETER / 2 + 0.12
    if barb_u >= keep_off:
        raise ValueError("the barb does not reach under the bar; raise hook_snap_interference")
    barb_top = -math.sqrt(keep_off ** 2 - barb_u ** 2)
    if -TANG_BELOW + barb >= barb_top - 0.3:
        raise ValueError(
            f"hook_tang_below_pivot {TANG_BELOW} leaves no height for the barb under the bar")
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
                          T.PEG_UPTURN_LENGTH, T.PEG_UPTURN_ANGLE - REST_ANGLE)
           .rotate((0, 0, 0), (1, 0, 0), -90))
    # The hook is centred between the ears; the arm sits to one side of
    # that by half of whatever the hook is wider, so both rest on the bed.
    big = 4 * T.PEG_LENGTH
    aside = -(thickness - _peg_thickness()) / 2
    peg = (peg.translate((0, 0, aside))
           .intersect(cq.Workplane("XY").box(big, big, _peg_thickness()).translate((0, 0, aside))))
    if TIP_WEB_LENGTH > 0:
        peg = peg.union(_tip_web(-thickness / 2))
    needs = T._threading_diameter(peg.rotate((0, 0, 0), (1, 0, 0), 90))
    if needs > T.BOTTLE_BORE_DIAMETER - 2.0:
        raise ValueError(f"the arm needs a {needs:.2f} mm bore; the bottle bore is "
                         f"{T.BOTTLE_BORE_DIAMETER}")
    return tang.union(peg).clean()


def _section(shapes: List[cq.Shape], thickness: float) -> Tuple[float, float, float]:
    """For a thin slice of the arm: second moment of area about the hinge
    axis, distance from the neutral axis to the farthest fibre, and the
    neutral axis's height v."""
    shape = shapes[0] if len(shapes) == 1 else cq.Compound.makeCompound(shapes)
    inertia = cq.Shape.matrixOfInertia(shape)[2][2] / thickness
    centre = cq.Shape.centerOfMass(shape)
    box = shape.BoundingBox()
    return inertia, max(box.ymax - centre.y, centre.y - box.ymin), centre.y


def _check_strength(arm: cq.Workplane) -> None:
    """Bending stress under the design load, hung where the tip turns up,
    with the arm down on its stop, measured on thin slices of the built
    solid from the heel to past the slit. The first print of this hook was
    only checked at its spring finger; the pocket and slit that free the
    finger left a thin bridge over them as the arm's only connection to its
    heel, and that is where it whitened."""
    a = math.radians(REST_ANGLE)
    u_load = _arm_length() - T.PEG_UPTURN_LENGTH
    heel_low, heel_high = _heel_face()
    # The round on the heel's point shortens the flat from below, so the
    # stop's push acts a little higher.
    lost = _heel_tip_round() if HEEL_TIP_RADIUS > 0 else 0.0
    heel_low = (heel_low[0] + lost * math.sin(a), heel_low[1] + lost * math.cos(a))
    heel = ((heel_low[0] + heel_high[0]) / 2, (heel_low[1] + heel_high[1]) / 2)
    heel_lever = -(heel[0] * math.sin(a) + heel[1] * math.cos(a))  # heel below pivot, in world z
    push = TIP_LOAD * u_load * math.cos(a) / heel_lever
    heel_force = (push * math.cos(a), -push * math.sin(a))
    load = (-TIP_LOAD * math.sin(a), -TIP_LOAD * math.cos(a))

    def moment(at: Point, force: Point, u: float, v: float) -> float:
        return abs((at[0] - u) * force[1] - (at[1] - v) * force[0])

    seat_r = BAR_DIAMETER / 2 + SEAT_CLEARANCE
    slit_outer = seat_r + FINGER_THICKNESS + SLIT_WIDTH
    thickness = 0.05
    worst, worst_u, worst_depth = 0.0, 0.0, 0.0
    u = heel[0] + 1.0
    while u <= slit_outer + 12.0:
        piece = arm.intersect(cq.Workplane("XY").box(thickness, 1000, 1000).translate((u, 0, 0)))
        if 0.0 <= u <= slit_outer:
            # The finger hangs from the bridge, cut free in front and behind,
            # and carries none of the bending: measure the bridge alone.
            piece = piece.intersect(cq.Workplane("XY").box(1000, 1000, 1000)
                                    .translate((0, 500 + RELIEF_HEIGHT, 0)))
        solids = piece.solids().vals()
        if solids:
            inertia, fibre, v = _section(solids, thickness)
            if u < -seat_r:
                bending = moment(heel, heel_force, u, v)
            else:
                bending = moment((u_load, 0.0), load, u, v)
            stress = bending * fibre / inertia
            if stress > worst:
                box = (solids[0] if len(solids) == 1 else cq.Compound.makeCompound(solids)).BoundingBox()
                worst, worst_u, worst_depth = stress, u, box.ymax - box.ymin
        u += 0.25
    if worst <= 0:
        raise ValueError("hook: the strength check found nothing to measure")
    print(f"hook: {TIP_LOAD} N at the tip puts {push:.0f} N on the heel; the worst bending "
          f"stress is {worst:.1f} MPa, {worst_u:.1f} mm from the pivot where the arm is "
          f"{worst_depth:.1f} mm deep (limit {MAX_BENDING_STRESS})", file=sys.stderr)
    if worst > MAX_BENDING_STRESS:
        raise ValueError(
            f"hook: {TIP_LOAD} N at the tip bends the arm to {worst:.1f} MPa, {worst_u:.1f} mm "
            f"from the pivot, where it is only {worst_depth:.1f} mm deep; the limit is "
            f"{MAX_BENDING_STRESS}. hook_tang_roof ({TANG_ROOF}) is the bridge over the "
            f"finger's pocket")


def _with_tip_pad(arm: cq.Workplane) -> cq.Workplane:
    """Add the tear-off pad that holds the tip end down on the bed. A print
    aid, added after the arm's own checks: nothing else in this file sees
    it."""
    if TIP_PAD_DIAMETER <= 0:
        return arm
    (bend_u, _), (du, dv) = _tip_line()
    # Centred beyond the end of the tip, reaching back under it by the overlap.
    along = T.PEG_UPTURN_LENGTH - TIP_PAD_OVERLAP + TIP_PAD_DIAMETER / 2
    end = (bend_u + du * along, dv * along)
    bottom = arm.val().BoundingBox().zmin
    pad = (cq.Workplane("XY").center(*end).circle(TIP_PAD_DIAMETER / 2)
           .extrude(TIP_PAD_THICKNESS).translate((0, 0, bottom)))
    out = arm.union(pad).clean()
    if len(out.solids().vals()) != 1 or not out.val().isValid():
        raise ValueError("hook arm: the tip pad did not join the arm as one valid solid")
    return out


def build_hook_arm(
    hook_seat_clearance: float = SEAT_CLEARANCE,
    hook_snap_interference: float = SNAP_INTERFERENCE,
    hook_snap_finger_thickness: float = FINGER_THICKNESS,
) -> cq.Workplane:
    """The folding arm, lying on its side as it prints."""
    _check_hinge(hook_snap_interference, hook_snap_finger_thickness)
    arm = _arm_at_pivot(hook_seat_clearance, hook_snap_interference,
                        hook_snap_finger_thickness)
    _check_strength(arm)
    return T._check_print(on_build_plate(_with_tip_pad(arm)), "hook arm")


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


def _block_bottom() -> float:
    """Bottom of the stop face, as a height relative to the pivot: 2 mm
    below where the heel's lowest point lands."""
    a = math.radians(T.PEG_ANGLE)
    return (-TANG_BELOW - STANDOFF * math.sin(a)) / math.cos(a) - 2.0


def _bracket_parts(pivot_z: float) -> List[cq.Workplane]:
    """What a hinge adds to a column, for a hinge at angle 0 with its pivot
    at pivot_z: two ears, the stop face between them, and the pivot bar.
    All of it runs 4 mm into the column wall."""
    wall_r = T.COLUMN_DIAMETER / 2
    inner = wall_r - 4.0  # how far the bracket is buried in the column wall
    stop_x = wall_r + STOP_PROUD
    pivot_x = wall_r + _pivot_from_wall()
    ear_r = BAR_DIAMETER / 2 + EAR_WALL
    gap = _ear_gap()
    width = gap + 2 * EAR_THICKNESS
    top = pivot_z + ear_r

    # Ears: flat on top, round the bar with a chamfered nose, and braced back
    # to the column at 45 degrees underneath.
    ear = [
        (inner, top),
        (pivot_x, top),
        (pivot_x + ear_r, pivot_z),
        (pivot_x + ear_r, pivot_z - 1.0),
        (inner, pivot_z - 1.0 - (pivot_x + ear_r - inner)),
    ]
    parts = [_plate(ear, EAR_THICKNESS, side * (gap + EAR_THICKNESS) / 2) for side in (1, -1)]

    # Stop face between the ears, chamfered underneath for the same reason.
    block_bottom = pivot_z + _block_bottom()
    parts.append(_plate([
        (inner, top),
        (stop_x, top),
        (stop_x, block_bottom),
        (inner, block_bottom - (stop_x - inner)),
    ], width, 0.0))

    parts.append(cq.Workplane("XZ").center(pivot_x, pivot_z).circle(BAR_DIAMETER / 2)
                 .extrude(width).translate((0, width / 2, 0)))
    return parts


def _stub_solid() -> cq.Workplane:
    wall_r = T.COLUMN_DIAMETER / 2
    pivot_x, pivot_z = _pivot()
    top = pivot_z + BAR_DIAMETER / 2 + EAR_WALL

    if STUB_HEIGHT < top + 0.5:
        raise ValueError(f"hook_stub_height {STUB_HEIGHT} is below the ears' top at {top:.1f}")
    heel_low, _ = _heel_face()
    tail = math.hypot(*heel_low)
    if pivot_z - tail < STUB_FOOT_THICKNESS + 1.0:
        raise ValueError("the folded arm's heel would hit the stub's foot")

    body = cq.Workplane("XY").circle(wall_r).extrude(STUB_HEIGHT)
    body = body.union(cq.Workplane("XY").circle(STUB_FOOT_DIAMETER / 2)
                      .extrude(STUB_FOOT_THICKNESS))
    for part in _bracket_parts(pivot_z):
        body = body.union(part)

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
    down = REST_ANGLE

    def clash(angle: float, dx: float = 0.0, dz: float = 0.0) -> float:
        return T._overlap(stub, _arm_in_stub(arm, angle, dx, dz))

    for angle in (down + 1.0, 55.0, 65.0, 75.0, 85.0, 90.0):
        if angle < down:
            continue
        volume = clash(angle)
        if volume > 0.5:
            raise ValueError(f"hook: the arm fouls the stub by {volume:.1f} mm^3 at {angle} degrees")
    if clash(down - 2.0) < 1.0:
        raise ValueError("hook: nothing stops the arm swinging below the peg angle")
    start = clash(90.0, dx=-(_install_shift() + 0.3))
    if start > 0.5:
        raise ValueError(f"hook: no room to start the upright arm onto the bar ({start:.1f} mm^3)")
    if clash(90.0, dx=-1.5) < 0.5:
        raise ValueError("hook: the barb does not catch the bar when the upright arm is pushed back")
    # The stub is too short to show it, so fold the arm against a column of
    # full height: the upturned tip points in at the column when folded.
    pivot_x, pivot_z = _pivot()
    column = (cq.Workplane("XY").circle(T.COLUMN_DIAMETER / 2).extrude(2 * T.PEG_LENGTH)
              .translate((0, 0, pivot_z)))
    folded = _arm_in_stub(arm, 90.0)
    if T._overlap(column, folded) > 0.5:
        raise ValueError("hook: the folded arm's tip runs into the column")
    box = folded.val().BoundingBox()
    print(f"hook: swings free from {down:.0f} to 90 degrees, stops at {down:.0f}, "
          f"starts onto the bar upright, and the barb catches; folded, the tip clears "
          f"the column by {box.xmin - T.COLUMN_DIAMETER / 2:.1f} mm and the arm's "
          f"outside is {box.xmax:.1f} mm from the axis", file=sys.stderr)


def build_hook_stub() -> cq.Workplane:
    """A short piece of column with the pivot bar, ears and stop face."""
    _check_hinge(SNAP_INTERFERENCE, FINGER_THICKNESS)
    stub = T._check_print(_stub_solid(), "hook stub")
    _check_swing(stub, _arm_at_pivot())
    return stub


# ---------------------------------------------------------------------------
# The hinge on the tree's segment
# ---------------------------------------------------------------------------

def _bracket(pivot_z: float = 0.0) -> cq.Workplane:
    """One hinge's ears, stop face and bar as a single body."""
    parts = _bracket_parts(pivot_z)
    body = parts[0]
    for part in parts[1:]:
        body = body.union(part)
    return body


@functools.lru_cache(maxsize=None)
def _segment_layout(hinges: int = 0) -> Tuple[float, Tuple[Tuple[float, float], ...]]:
    """Column height of a hinged segment, and (angle, pivot height) of each
    of its hinges, packed as short as this hinge allows. `hinges` is how
    many it carries; 0 means the tree's pegs_per_segment. Each pivot keeps
    the tree's rise and step. The lowest hinge's stop face ends on the
    segment's bottom face: what a hinge has below that is only the sloped
    brace it prints on, and the lowest one prints on the bed instead (see
    _hinged_column). The highest hinge's ears end flush with the shoulder."""
    count = hinges or T.PEGS_PER_SEGMENT
    first = -_block_bottom()
    height = first + (count - 1) * T.RISE + _bracket().val().BoundingBox().zmax
    pivots = tuple((k * T.PEG_STEP, first + k * T.RISE) for k in range(count))
    return height, pivots


def _on_tree(body: cq.Workplane, theta_deg: float, z: float) -> cq.Workplane:
    """A body drawn for a hinge at angle 0 with its pivot at height 0, moved
    to the hinge at (theta, z)."""
    return body.translate((0, 0, z)).rotate((0, 0, 0), (0, 0, 1), theta_deg)


def _arm_on_pivot(arm: cq.Workplane, angle_deg: float) -> cq.Workplane:
    """The arm on a hinge at angle 0 with its pivot at height 0."""
    pivot_x = T.COLUMN_DIAMETER / 2 + _pivot_from_wall()
    return (arm.rotate((0, 0, 0), (1, 0, 0), 90)
            .rotate((0, 0, 0), (0, 1, 0), -angle_deg)
            .translate((pivot_x, 0, 0)))


def _hinged_column(hinges: int = 0) -> cq.Workplane:
    """The repeating segment with a hinge in place of each fixed peg: the
    same column, plug, socket and key as tree.py's segment. `hinges` as in
    _segment_layout."""
    height, pivots = _segment_layout(hinges)
    wall_r, core_r = T.COLUMN_DIAMETER / 2, T.CORE_DIAMETER / 2
    advance = T._spiral_advance(len(pivots), T.PEG_STEP)

    body = cq.Workplane("XY").circle(wall_r).extrude(height)
    body = body.union(T._plug(height, advance))
    bracket = _bracket()
    for theta, z in pivots:
        body = body.union(_on_tree(bracket, theta, z))
    # The lowest hinge's brace would hang below the bottom face; it sits on
    # the bed, so that part is simply cut off.
    body = body.cut(cq.Workplane("XY").circle(wall_r + 60).extrude(60).translate((0, 0, -60)))

    total = height + T.PLUG_LENGTH
    core = T._core_cutter(-0.001, height, core_r)
    plug_bore = (cq.Workplane("XY").circle(T.PLUG_BORE_DIAMETER / 2).extrude(total + 2)
                 .translate((0, 0, -1)))
    return body.cut(core).cut(plug_bore).cut(T._socket_cutter()).clean()


def _near(a: cq.Workplane, b: cq.Workplane, margin: float = 3.0) -> bool:
    """Whether two bodies' bounding boxes come within margin of each other:
    a cheap test before an expensive one."""
    p, q = a.val().BoundingBox(), b.val().BoundingBox()
    return not (p.xmin > q.xmax + margin or q.xmin > p.xmax + margin
                or p.ymin > q.ymax + margin or q.ymin > p.ymax + margin
                or p.zmin > q.zmax + margin or q.zmin > p.zmax + margin)


def _mouth_from_pivot() -> float:
    """Where a hung bottle's mouth comes to rest, along the arm from the
    pivot. An estimate until a bottle is tried on a print: its bore passes
    over the hook, and its lip lands about where the ears' noses are."""
    a = math.radians(REST_ANGLE)
    ear_r = BAR_DIAMETER / 2 + EAR_WALL
    return ear_r * max(math.cos(a), math.sin(a))


def _check_tree(pitch: float) -> None:
    """Prove the hinges on the stacked tree, on solids, for every pair of
    hinges close enough to matter: no arm, folded or down, runs into another
    hinge or another arm, folded or down; and hung bottles keep the tree's
    clearance from each other."""
    _, pivots = _segment_layout()
    per = T.PEGS_PER_SEGMENT
    column = (cq.Workplane("XY").circle(T.COLUMN_DIAMETER / 2).extrude(1200)
              .translate((0, 0, -600)))
    bracket = _bracket().cut(column)
    arm = _arm_at_pivot()
    folded, down = _arm_on_pivot(arm, 90.0), _arm_on_pivot(arm, REST_ANGLE)

    def height(k: int) -> float:
        return (k // per) * pitch + pivots[k % per][1]

    # Every distinct (hinges apart, height apart) in the periodic stack.
    reach = folded.val().BoundingBox().zmax - bracket.val().BoundingBox().zmin + 5.0
    offsets = sorted({(n, round(height(i + n) - height(i), 3))
                      for i in range(per) for n in range(1, 4 * per)
                      if height(i + n) - height(i) < reach})
    states = {"folded": folded, "lowered": down}
    tightest = (math.inf, "")
    for n, dz in offsets:
        theta = n * T.PEG_STEP
        upper = {name: _on_tree(body, theta, dz) for name, body in states.items()}
        upper_bracket = _on_tree(bracket, theta, dz)
        pairs = [(f"a {low} arm and the hinge {n} up", states[low], upper_bracket)
                 for low in states]
        pairs += [(f"a {up} arm {n} up and the hinge below it", upper[up], bracket)
                  for up in states]
        pairs += [(f"a {low} arm and a {up} arm {n} up", states[low], upper[up])
                  for low in states for up in states]
        pairs.append((f"a hinge and the hinge {n} up", bracket, upper_bracket))
        for what, a, b in pairs:
            if not _near(a, b):
                continue
            clash = T._overlap(a, b)
            if clash > 0.5:
                raise ValueError(f"hook tree: {what} ({dz:.1f} mm higher) overlap by "
                                 f"{clash:.0f} mm^3")
            if "arm and the hinge" in what or "hinge below" in what:
                room = a.val().distance(b.val())
                if room < tightest[0]:
                    tightest = (room, f"{what}, {dz:.1f} mm higher")

    # Bottles: the tree's own check, with each mouth where the hinge puts it.
    a = math.radians(REST_ANGLE)
    mouth = _pivot_from_wall() / math.cos(a) + _mouth_from_pivot()   # along the arm's line from the wall
    lip = (T.BOTTLE_NECK_DIAMETER / 2) * math.tan(a)                 # where tree.py puts it
    out = (mouth - lip) * math.cos(a)
    up = (mouth - lip) * math.sin(a) - _pivot_from_wall() * math.tan(a)
    roots = [((k * T.PEG_STEP), height(k) + up) for k in range(3 * per)]
    bottles = T._min_bottle_clearance(roots, T.COLUMN_DIAMETER / 2 + out, REST_ANGLE,
                                      T.BOTTLE_DROOP, T.BOTTLE_NECK_DIAMETER,
                                      T.BOTTLE_BODY_DIAMETER, T.BOTTLE_SHOULDER,
                                      T.BOTTLE_LENGTH)
    if bottles < T.BOTTLE_CLEARANCE:
        raise ValueError(f"hook tree: hung bottles would be {bottles:.1f} mm apart but "
                         f"bottle_clearance is {T.BOTTLE_CLEARANCE}")

    # A hung bottle against the other hinges, which stand out from the column.
    bottle = (T._bottle_along_x(T.BOTTLE_NECK_DIAMETER, T.BOTTLE_BODY_DIAMETER,
                                T.BOTTLE_SHOULDER, T.BOTTLE_LENGTH, 0.0)
              .rotate((0, 0, 0), (0, 1, 0), T.BOTTLE_DROOP)
              .rotate((0, 0, 0), (0, 1, 0), -REST_ANGLE)
              .translate((T.COLUMN_DIAMETER / 2 + mouth * math.cos(a), 0,
                          mouth * math.sin(a) - _pivot_from_wall() * math.tan(a))))
    for n, dz in offsets:
        for sign in (1, -1):
            other = _on_tree(bracket, sign * n * T.PEG_STEP, sign * dz)
            if _near(bottle, other, 0.0):
                clash = T._overlap(bottle, other)
                if clash > 0.5:
                    raise ValueError(f"hook tree: a hung bottle runs {clash:.0f} mm^3 into "
                                     f"the hinge {sign * n} away ({sign * dz:.1f} mm)")
    print(f"hook tree: checked {len(offsets)} hinge pairs with arms folded and lowered, "
          f"nothing overlaps; the tightest is {tightest[0]:.1f} mm between {tightest[1]}; "
          f"hung bottles clear every other hinge and are {bottles:.1f} mm apart at their closest "
          f"(mouths {mouth:.1f} mm out along the arm from the wall)", file=sys.stderr)


def _check_base() -> None:
    """Swing an arm on each hinge of the first segment from lowered to
    folded and prove it never touches the base. The heel swings lower than
    the hinge itself, and the lowest hinge sits right on the base's boss."""
    base = T.build_base()
    top = base.val().BoundingBox().zmax
    _, pivots = _segment_layout()
    z_first = T.BASE_FLOOR + T.BASE_BOSS_HEIGHT
    arm = _arm_at_pivot()
    tightest = None
    for theta, z in pivots:
        for angle in range(int(REST_ANGLE), 91, 5):
            posed = _on_tree(_arm_on_pivot(arm, float(angle)), theta, z_first + z)
            if posed.val().BoundingBox().zmin > top + 3.0:
                continue
            clash = T._overlap(posed, base)
            if clash > 0.5:
                raise ValueError(
                    f"hook tree: the arm on the hinge {z:.1f} mm up the first segment "
                    f"overlaps the base by {clash:.1f} mm^3 when raised to {angle} degrees")
            room = posed.val().distance(base.val())
            if tightest is None or room < tightest[0]:
                tightest = (room, z, angle)
    if tightest is not None:
        print(f"hook tree: arms on the first segment swing clear of the base; the nearest is "
              f"{tightest[0]:.1f} mm, on the hinge {tightest[1]:.1f} mm up at "
              f"{tightest[2]} degrees", file=sys.stderr)


def build_hook_segment() -> cq.Workplane:
    """The repeating segment with hinges for folding arms. Prints upright."""
    _check_hinge(SNAP_INTERFERENCE, FINGER_THICKNESS)
    T._check_joint(T.COLUMN_DIAMETER, T.CORE_DIAMETER)
    height, pivots = _segment_layout()
    print(f"hook segment: {height:.1f} mm of column plus {T.PLUG_LENGTH} mm plug, "
          f"{len(pivots)} hinges, {height / len(pivots):.1f} mm per bottle; first pivot at "
          f"{pivots[0][1]:.1f}", file=sys.stderr)
    body = T._check_print(_hinged_column(), "hook segment")
    T._check_stack(body, height, T.PEGS_PER_SEGMENT * T.PEG_STEP, "hook segment")
    _check_tree(T._segment_pitch(height))
    _check_base()
    return body


def build_hook_coupon() -> cq.Workplane:
    """Design-review coupon: a real hinged segment cut down to its lowest
    hook_coupon_hinges hinges. Everything on it is the final part's own
    geometry, made by the same code: the joint at both ends, the lowest
    hinge flat on the bed, the next one on its brace. Print two; they
    stack and carry the spiral on, so the arms either side of the joint
    sit as they will on the tree."""
    _check_hinge(SNAP_INTERFERENCE, FINGER_THICKNESS)
    T._check_joint(T.COLUMN_DIAMETER, T.CORE_DIAMETER)
    height, pivots = _segment_layout(COUPON_HINGES)
    room = height - (T.CORE_DIAMETER - T.PLUG_BORE_DIAMETER) / 2 - T._socket_depth()
    if room < 1.0:
        raise ValueError(
            f"hook_coupon_hinges {COUPON_HINGES} gives a column {height:.1f} mm tall, too "
            f"short by {1.0 - room:.1f} mm for the socket below and the bore's taper above")
    body = T._check_print(_hinged_column(COUPON_HINGES), "hook coupon")
    T._check_stack(body, height, len(pivots) * T.PEG_STEP, "hook coupon")
    print(f"hook coupon: {height:.1f} mm of column plus {T.PLUG_LENGTH} mm plug, "
          f"{len(pivots)} hinges with pivots at "
          f"{', '.join(f'{z:.1f}' for _, z in pivots)}", file=sys.stderr)
    return body


def build_hook_tree(folded: int) -> cq.Workplane:
    """Preview, not a print: hinged segments stacked on the tree's base with
    an arm on every hinge, all lowered or all folded. The parts are gathered,
    not fused, so it builds quickly."""
    height, pivots = _segment_layout()
    pitch = T._segment_pitch(height)
    advance = T.PEGS_PER_SEGMENT * T.PEG_STEP
    z_first = T.BASE_FLOOR + T.BASE_BOSS_HEIGHT
    segment = _hinged_column()
    arm = _arm_on_pivot(_arm_at_pivot(), 90.0 if folded else REST_ANGLE)

    shapes = [T.build_base().val()]
    for j in range(T.TREE_SEGMENTS):
        lift = z_first + j * pitch
        shapes.append(segment.rotate((0, 0, 0), (0, 0, 1), j * advance)
                      .translate((0, 0, lift)).val())
        for theta, z in pivots:
            shapes.append(_on_tree(arm, j * advance + theta, lift + z).val())
    shapes.append(T.build_cap().translate((0, 0, z_first + T.TREE_SEGMENTS * pitch)).val())
    tree = cq.Workplane("XY", obj=cq.Compound.makeCompound(shapes))
    box = tree.val().BoundingBox()
    print(f"hook tree: {box.zmax:.0f} mm tall, "
          f"{max(box.xmax - box.xmin, box.ymax - box.ymin):.0f} mm across, "
          f"{T.TREE_SEGMENTS * T.PEGS_PER_SEGMENT} arms "
          f"{'folded' if folded else 'lowered'}", file=sys.stderr)
    return tree


STAGES = {
    "hook_arm": build_hook_arm,
    "hook_stub": build_hook_stub,
    "hook_segment": build_hook_segment,
    "hook_coupon": build_hook_coupon,
    "hook_tree": functools.partial(build_hook_tree, 0),
    "hook_tree_folded": functools.partial(build_hook_tree, 1),
}

PARAMS = {
    "hook_seat_clearance": (SEAT_CLEARANCE, "Radial clearance of the seat around the bar"),
    "hook_snap_interference": (SNAP_INTERFERENCE, "How far the bar pushes the finger aside"),
    "hook_snap_finger_thickness": (FINGER_THICKNESS, "Thickness of the spring finger"),
}


if __name__ == "__main__":
    run(__file__, STAGES, PARAMS)
