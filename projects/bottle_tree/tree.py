#!/usr/bin/env python3
"""
Bottle Tree — homebrew bottle drying tree from identical stacking segments

Description:
    A pole of hollow column segments, each carrying cruciform pegs on a
    phyllotaxis spiral (every peg rotated by the golden angle from the one
    below and a fixed rise higher). Rinsed bottles hang neck-down on the pegs.
    A tapered, keyed plug on top of each segment seats in the bottom of the
    next and carries the spiral's rotation across the joint, so one segment
    print repeated N times gives a continuous spiral. Water runs down the
    valleys of the cruciform pegs and the outside of the column into the
    base dish.

    Every printable stage prints upright on its bottom face with nothing
    below Z=0. At a 45 degree peg angle nothing needs supports.

Usage:
    python tree.py coupon        # one peg on a short stub with the joint; print two
    python tree.py segment       # the repeating segment
    python tree.py base          # drip dish with the first plug
    python tree.py base_square   # the plain drip tray as a square
    python tree.py base_weighted # square slab base with channels for wheel weights
    python tree.py base_weighted_cover  # glue-in cover for one of its channels; print 12
    python tree.py base_weighted_coupon # small test of two channels and their covers
    python tree.py cap           # closes the last socket
    python tree.py tree          # preview: segments stacked on the base (not a print)
    python tree.py tree_bottles  # the same with bottles hung on every peg
    python tree.py segment --rise-per-peg 11
"""

from __future__ import annotations

import functools
import itertools
import math
import sys
from pathlib import Path
from typing import List, Sequence, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import cadquery as cq  # noqa: E402
from cad.cli import load_config, run  # noqa: E402

# ---------------------------------------------------------------------------
# Config — single source of truth for all parts in this project
# ---------------------------------------------------------------------------

CFG = load_config(__file__)

BOTTLE_LENGTH = CFG["bottle_length"]
BOTTLE_BODY_DIAMETER = CFG["bottle_body_diameter"]
BOTTLE_NECK_DIAMETER = CFG["bottle_neck_diameter"]
BOTTLE_BORE_DIAMETER = CFG["bottle_bore_diameter"]
BOTTLE_SHOULDER = CFG["bottle_shoulder_from_mouth"]
BOTTLE_DROOP = CFG["bottle_hang_droop_deg"]
BOTTLE_CLEARANCE = CFG["bottle_clearance"]

COLUMN_DIAMETER = CFG["column_diameter"]
CORE_DIAMETER = CFG["core_diameter"]

PEG_LENGTH = CFG["peg_length"]
PEG_WIDTH = CFG["peg_width"]
PEG_FIN = CFG["peg_fin_thickness"]
PEG_ANGLE = CFG["peg_angle_deg"]
PEG_UPTURN_LENGTH = CFG["peg_tip_upturn_length"]
PEG_UPTURN_ANGLE = CFG["peg_tip_upturn_angle_deg"]
PEG_STEP = CFG["peg_angle_step_deg"]
PEGS_PER_SEGMENT = CFG["pegs_per_segment"]
PEG_ROOT_MARGIN = CFG["peg_root_margin"]
FIRST_PEG_ROOM = CFG["first_peg_extra_room"]
RISE = CFG["rise_per_peg"]

PLUG_LENGTH = CFG["plug_length"]
PLUG_BASE_DIAMETER = CFG["plug_base_diameter"]
PLUG_TIP_DIAMETER = CFG["plug_tip_diameter"]
PLUG_BORE_DIAMETER = CFG["plug_bore_diameter"]
PLUG_CLEARANCE = CFG["joint_plug_clearance"]
CRUSH_RIBS = CFG["joint_crush_rib_count"]
CRUSH_RIB_WIDTH = CFG["joint_crush_rib_width"]
CRUSH_RIB_INTERFERENCE = CFG["joint_crush_rib_interference"]
MOUTH_CHAMFER = CFG["joint_socket_mouth_chamfer"]
SOCKET_EXTRA = CFG["socket_extra_depth"]
KEY_WIDTH = CFG["key_width"]
KEY_HEIGHT = CFG["key_height"]
KEY_CLEARANCE = CFG["key_clearance"]

BASE_DIAMETER = CFG["base_diameter"]
BASE_FLOOR = CFG["base_floor_thickness"]
BASE_RIM_HEIGHT = CFG["base_rim_height"]
BASE_RIM_WALL = CFG["base_rim_wall"]
BASE_BOSS_HEIGHT = CFG["base_boss_height"]
BASE_RIB_STYLE = CFG["base_rib_style"]
SUNFLOWER_SPIRALS = CFG["base_sunflower_spirals"]
SUNFLOWER_RIB_THICKNESS = CFG["base_sunflower_rib_thickness"]
SUNFLOWER_HUB_DIAMETER = CFG["base_sunflower_hub_diameter"]
BASE_RIBS = CFG["base_rib_count"]
BASE_RIB_THICKNESS = CFG["base_rib_thickness"]
BASE_RIB_TOP_ROUNDNESS = CFG["base_rib_top_roundness"]
BASE_RIB_BELOW_BOSS = CFG["base_rib_top_below_boss"]
BASE_RIB_RIM_HEIGHT = CFG["base_rib_height_at_rim"]
BASE_RIB_SLOT_WIDTH = CFG["base_rib_slot_width"]
BASE_RIB_SLOT_HEIGHT = CFG["base_rib_slot_height"]
BASE_RIB_SLOTS = CFG["base_rib_slot_positions"]

SQUARE_SIDE = CFG["base_square_side"]
SQUARE_CORNER = CFG["base_square_corner_radius"]
SQUARE_RIB_SLOTS = CFG["base_square_rib_slot_positions"]
WEIGHTED_SIDE = CFG["weighted_base_side"]
WEIGHTED_CORNER = CFG["weighted_base_corner_radius"]
WEIGHTED_SLAB = CFG["weighted_base_slab_thickness"]
WEIGHTED_RIM_HEIGHT = CFG["weighted_base_rim_height"]
WEIGHTED_FOOT = CFG["weighted_base_foot"]
WEIGHT_WIDTH = CFG["weighted_base_weight_width"]
WEIGHT_THICKNESS = CFG["weighted_base_weight_thickness"]
WEIGHT_CHANNEL_CLEARANCE = CFG["weighted_base_channel_clearance"]
WEIGHT_HEADROOM = CFG["weighted_base_weight_headroom"]
WEIGHT_COVER = CFG["weighted_base_cover_thickness"]
WEIGHT_COVER_SET_BACK = CFG["weighted_base_cover_set_back"]
WEIGHT_CHANNELS = CFG["weighted_base_channels_per_field"]
WEIGHT_COUPON_LENGTH = CFG["weighted_base_coupon_channel_length"]
WEIGHT_LAND = CFG["weighted_base_land"]
WEIGHT_EDGE_MARGIN = CFG["weighted_base_edge_margin"]

CAP_DOME = CFG["cap_dome_height"]
COUPON_HEIGHT = CFG["coupon_height"]
TREE_SEGMENTS = CFG["tree_segments"]

# Printer facts, not design choices: Bambu X1C with room for a brim.
BED_HEIGHT = 250.0
BED_FOOTPRINT = 250.0

# The key slot sits here in every socket (local angle). The plug's rib sits
# at this plus the spiral's advance over one segment, so stacking continues it.
SLOT_ANGLE = 180.0

Vec3 = Tuple[float, float, float]


# ---------------------------------------------------------------------------
# Derived geometry
# ---------------------------------------------------------------------------

def _root_half_height(peg_width: float, peg_angle: float) -> float:
    """Half the vertical extent of a peg where it meets the column's outer wall."""
    return (peg_width / 2) / math.cos(math.radians(peg_angle))


def _first_peg_height(peg_width: float, peg_angle: float, margin: float) -> float:
    """Height of the lowest peg axis at the outer wall: its root, the extra
    room the buried part of the root needs below it, and the margin."""
    return _root_half_height(peg_width, peg_angle) + FIRST_PEG_ROOM + margin


def _segment_height(pegs: int, rise: float, peg_width: float, peg_angle: float,
                    margin: float) -> float:
    z0 = _first_peg_height(peg_width, peg_angle, margin)
    return z0 + (pegs - 1) * rise + _root_half_height(peg_width, peg_angle) + margin


def _socket_depth(plug_length: float = PLUG_LENGTH, extra: float = SOCKET_EXTRA) -> float:
    return plug_length + extra


def _segment_pitch(height: float) -> float:
    """Face-to-face distance between stacked parts. The upper part's bottom
    face rests on the lower part's shoulder, so this is the height itself."""
    return height


def _taper_slope() -> float:
    """Radial shrink of the plug per mm of height."""
    return (PLUG_BASE_DIAMETER - PLUG_TIP_DIAMETER) / 2 / PLUG_LENGTH


def _check_joint(column_diameter: float, core_diameter: float) -> None:
    socket_mouth_r = PLUG_BASE_DIAMETER / 2 + PLUG_CLEARANCE
    seat = column_diameter / 2 - socket_mouth_r - MOUTH_CHAMFER
    if seat < 3.0:
        raise ValueError(
            f"the shoulders meet on a ring only {seat:.2f} mm wide; column "
            f"{column_diameter} against plug {PLUG_BASE_DIAMETER} plus "
            f"joint_socket_mouth_chamfer {MOUTH_CHAMFER}")
    if CRUSH_RIBS and CRUSH_RIB_INTERFERENCE <= 0:
        raise ValueError("joint_crush_rib_interference must be above 0, or the ribs "
                         "do not reach the socket wall")
    socket_wall = column_diameter / 2 - socket_mouth_r - KEY_HEIGHT - KEY_CLEARANCE
    if socket_wall < 3.0:
        raise ValueError(
            f"socket wall behind the key slot is {socket_wall:.2f} mm; column "
            f"{column_diameter} is too thin for a {PLUG_BASE_DIAMETER} plug")
    plug_wall = PLUG_TIP_DIAMETER / 2 - PLUG_BORE_DIAMETER / 2
    if plug_wall < 2.5:
        raise ValueError(f"plug wall at the tip is {plug_wall:.2f} mm")
    socket_bottom_r = socket_mouth_r - _socket_depth() * _taper_slope()
    if socket_bottom_r > core_diameter / 2:
        raise ValueError(
            f"socket bottom radius {socket_bottom_r:.2f} exceeds the core radius "
            f"{core_diameter / 2}; the socket must flare out of the core, not step in")


def _threading_diameter(peg: cq.Workplane) -> float:
    """Smallest round bore the peg passes through with the bottle held in line
    with the straight part: the minimal circle around the peg seen end-on,
    measured on the solid itself. `peg` is as built by _peg_along_x, straight
    part along +X and bent in the XZ plane, so the circle's centre lies on
    y=0 and its height is the only unknown."""
    vertices, _ = peg.val().tessellate(0.01, 0.05)
    points = [(v.y, v.z) for v in vertices]

    def radius(c: float) -> float:
        return max(math.hypot(y, z - c) for y, z in points)

    lo, hi = min(z for _, z in points), max(z for _, z in points)
    for _ in range(100):
        m1, m2 = lo + (hi - lo) / 3, hi - (hi - lo) / 3
        if radius(m1) < radius(m2):
            hi = m2
        else:
            lo = m1
    return 2 * radius((lo + hi) / 2)


def _check_peg(peg_width: float, fin: float, bore: float, peg_angle: float,
               peg_length: float, upturn_length: float) -> None:
    if 0 < upturn_length < peg_width / 2:
        raise ValueError(
            f"peg_tip_upturn_length {upturn_length} is shorter than the rounded "
            f"end of a {peg_width} mm peg; use 0 for a straight peg")
    if upturn_length > 0 and PEG_UPTURN_ANGLE <= peg_angle:
        raise ValueError(
            f"peg_tip_upturn_angle_deg {PEG_UPTURN_ANGLE} must exceed "
            f"peg_angle_deg {peg_angle} for the tip to turn up")
    needs = _threading_diameter(_peg_along_x(peg_length, peg_width, fin, 0.0, upturn_length,
                                             PEG_UPTURN_ANGLE - peg_angle))
    if needs > bore - 2.0:
        raise ValueError(
            f"the peg needs a {needs:.2f} mm bore to slide through, which leaves "
            f"less than 1 mm per side in the {bore} mm bottle bore; narrow "
            f"peg_width ({peg_width}) or shorten peg_tip_upturn_length ({upturn_length})")
    if upturn_length > 0:
        mouth = (BOTTLE_NECK_DIAMETER / 2) * math.tan(math.radians(peg_angle))
        inside = peg_length - upturn_length - mouth
        print(f"peg: threads a {needs:.2f} mm bore (bottle bore {bore}); the bend "
              f"sits {inside:.0f} mm inside the mouth of a seated bottle",
              file=sys.stderr)
    if peg_angle < 45.0:
        print(f"note: peg angle {peg_angle} < 45: the peg undersides need supports",
              file=sys.stderr)


# ---------------------------------------------------------------------------
# Bottle clearance check — capsules on the real stacked layout
# ---------------------------------------------------------------------------

def _segment_distance(p0: Vec3, p1: Vec3, q0: Vec3, q1: Vec3) -> float:
    """Shortest distance between two line segments."""
    d1 = tuple(p1[i] - p0[i] for i in range(3))
    d2 = tuple(q1[i] - q0[i] for i in range(3))
    r = tuple(p0[i] - q0[i] for i in range(3))

    def dot(a, b):
        return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]

    a, e, f = dot(d1, d1), dot(d2, d2), dot(d2, r)
    c, b = dot(d1, r), dot(d1, d2)
    denom = a * e - b * b
    s = (b * f - c * e) / denom if denom > 1e-12 else 0.0
    s = min(max(s, 0.0), 1.0)
    t = (b * s + f) / e
    if t < 0.0:
        t, s = 0.0, min(max(-c / a, 0.0), 1.0)
    elif t > 1.0:
        t, s = 1.0, min(max((b - c) / a, 0.0), 1.0)
    cp = tuple(p0[i] + d1[i] * s for i in range(3))
    cq_ = tuple(q0[i] + d2[i] * t for i in range(3))
    return math.dist(cp, cq_)


def _peg_layout(segments: int, pegs: int, rise: float, z0: float,
                height: float, step: float) -> List[Tuple[float, float]]:
    """(angle_deg, z) of every peg root at the outer wall in a stack."""
    out = []
    for j in range(segments):
        for k in range(pegs):
            n = j * pegs + k
            out.append((n * step, j * height + z0 + k * rise))
    return out


def _bottle_axis(theta_deg: float, z_root: float, wall_r: float, peg_angle: float,
                 droop: float, neck_r: float, shoulder: float, length: float
                 ) -> Tuple[Vec3, Vec3, Vec3]:
    """Mouth, shoulder and bottom points of a bottle hung on the peg at
    (theta, z_root). The top of the lip touches the column, which puts the
    mouth centre neck_r * tan(angle) out along the peg; from there the bottle
    hangs droop degrees below the peg."""
    a = math.radians(peg_angle)
    b = math.radians(peg_angle - droop)
    th = math.radians(theta_deg)
    s0 = neck_r * math.tan(a)
    mouth_x = wall_r + s0 * math.cos(a)
    mouth_z = z_root + s0 * math.sin(a)

    def point(s: float) -> Vec3:
        x = mouth_x + s * math.cos(b)
        z = mouth_z + s * math.sin(b)
        return (x * math.cos(th), x * math.sin(th), z)

    return point(0.0), point(shoulder), point(length)


def _min_bottle_clearance(roots: Sequence[Tuple[float, float]], wall_r: float,
                          peg_angle: float, droop: float, neck_d: float,
                          body_d: float, shoulder: float, length: float) -> float:
    """Smallest gap between any two hung bottles, modelled as a neck capsule
    from mouth to shoulder and a body capsule from shoulder to bottom.
    Negative means they touch."""
    neck_r, body_r = neck_d / 2, body_d / 2
    bottles = [_bottle_axis(th, z, wall_r, peg_angle, droop, neck_r, shoulder, length)
               for th, z in roots]
    worst = math.inf
    for (m1, s1, t1), (m2, s2, t2) in itertools.combinations(bottles, 2):
        if abs(m1[2] - m2[2]) > 2 * length:
            continue
        worst = min(
            worst,
            _segment_distance(s1, t1, s2, t2) - 2 * body_r,
            _segment_distance(s1, t1, m2, s2) - body_r - neck_r,
            _segment_distance(m1, s1, s2, t2) - body_r - neck_r,
            _segment_distance(m1, s1, m2, s2) - 2 * neck_r,
        )
    return worst


def _check_bottles(pegs: int, rise: float, step: float, peg_angle: float,
                   peg_width: float, column_diameter: float, clearance: float) -> float:
    z0 = _first_peg_height(peg_width, peg_angle, PEG_ROOT_MARGIN)
    height = _segment_height(pegs, rise, peg_width, peg_angle, PEG_ROOT_MARGIN)
    # Three segments see every neighbour relationship the periodic stack has.
    roots = _peg_layout(3, pegs, rise, z0, _segment_pitch(height), step)
    gap = _min_bottle_clearance(roots, column_diameter / 2, peg_angle, BOTTLE_DROOP,
                                BOTTLE_NECK_DIAMETER, BOTTLE_BODY_DIAMETER,
                                BOTTLE_SHOULDER, BOTTLE_LENGTH)
    print(f"bottle clearance: {gap:.1f} mm between the closest two hung bottles "
          f"(rise {rise}, step {step}, angle {peg_angle})", file=sys.stderr)
    if gap < clearance:
        raise ValueError(
            f"bottles would be {gap:.1f} mm apart but bottle_clearance is "
            f"{clearance}; raise rise_per_peg or change peg_angle_step_deg")
    return gap


# ---------------------------------------------------------------------------
# Primitives
# ---------------------------------------------------------------------------

def _frustum(r_bottom: float, r_top: float, height: float, z: float = 0.0) -> cq.Workplane:
    solid = cq.Solid.makeCone(r_bottom, r_top, height, cq.Vector(0, 0, z), cq.Vector(0, 0, 1))
    return cq.Workplane("XY", obj=solid)


def _radial_box(r0: float, r1: float, width: float, z0: float, z1: float,
                angle_deg: float) -> cq.Workplane:
    """Box from radius r0 to r1 along the direction angle_deg, `width` wide
    tangentially, between heights z0 and z1."""
    box = (cq.Workplane("XY")
           .box(r1 - r0, width, z1 - z0, centered=(False, True, False))
           .translate((r0, 0, z0)))
    return box.rotate((0, 0, 0), (0, 0, 1), angle_deg)


def _place_on_peg(body: cq.Workplane, theta_deg: float, z_root: float, wall_r: float,
                  peg_angle: float) -> cq.Workplane:
    """Take a body built along +X with its axis through the origin, tilt it up
    by the peg angle, put the origin on the column's outer wall at height
    z_root, and swing it round to theta."""
    body = body.rotate((0, 0, 0), (0, 1, 0), -peg_angle)
    body = body.translate((wall_r, 0, z_root))
    return body.rotate((0, 0, 0), (0, 0, 1), theta_deg)


def _cross_along_x(x0: float, x1: float, width: float, fin: float,
                   round_end: bool) -> cq.Workplane:
    """Cruciform bar along +X from x0 to x1, turned 45 degrees about its axis
    so the cross is an X. With round_end the far end is rounded off."""
    span = x1 - x0
    vertical = cq.Workplane("XY").box(span, fin, width, centered=(False, True, True))
    horizontal = cq.Workplane("XY").box(span, width, fin, centered=(False, True, True))
    cross = vertical.union(horizontal).translate((x0, 0, 0))
    if round_end:
        r = width / 2
        capsule = (cq.Workplane("YZ").workplane(offset=x0)
                   .circle(r + 0.5).extrude(x1 - r - x0)
                   .union(cq.Workplane("XY").sphere(r).translate((x1 - r, 0, 0))))
        cross = cross.intersect(capsule)
    return cross.rotate((0, 0, 0), (1, 0, 0), 45)


def _peg_along_x(length: float, width: float, fin: float, start: float,
                 upturn_length: float, bend_deg: float) -> cq.Workplane:
    """Cruciform peg along +X from x=start (negative: buried in the wall),
    an X in section so one valley faces straight down (water runs along it) and the
    bottle rides on two fin edges. `length` is measured along the peg's
    path: the last upturn_length of it is the same cross bent bend_deg
    toward +Z. The X is symmetric about the plane it bends in, so the two
    legs are cut on the plane bisecting the bend and meet fin to fin, a
    mitre. The far end is rounded either way."""
    if upturn_length <= 0:
        return _cross_along_x(start, length, width, fin, True)

    bend_x = length - upturn_length
    over = width  # each leg runs past the bend so the mitre has material to cut
    main = _cross_along_x(start, bend_x + over, width, fin, False)
    tip = (_cross_along_x(-over, upturn_length, width, fin, True)
           .rotate((0, 0, 0), (0, 1, 0), -bend_deg)
           .translate((bend_x, 0, 0)))

    big = 4 * (width + upturn_length)

    def tip_side(shift: float) -> cq.Workplane:
        """Everything beyond the bisecting plane, on the tip's side of it."""
        return (cq.Workplane("XY").box(big, big, big, centered=(False, True, True))
                .translate((shift, 0, 0))
                .rotate((0, 0, 0), (0, 1, 0), -bend_deg / 2)
                .translate((bend_x, 0, 0)))

    # The main leg keeps a hair past the plane so the union has overlap to fuse.
    return main.cut(tip_side(0.01)).union(tip.intersect(tip_side(0.0))).clean()


def _bottle_along_x(neck_d: float, body_d: float, shoulder: float, length: float,
                    offset: float) -> cq.Workplane:
    """A hung bottle for the preview: neck cylinder then body cylinder, mouth
    at x=offset along the peg axis."""
    neck = cq.Workplane("YZ").workplane(offset=offset).circle(neck_d / 2).extrude(shoulder)
    body = (cq.Workplane("YZ").workplane(offset=offset + shoulder)
            .circle(body_d / 2).extrude(length - shoulder))
    return neck.union(body)


# ---------------------------------------------------------------------------
# Joint
# ---------------------------------------------------------------------------

def _plug(z_base: float, key_angle_deg: float) -> cq.Workplane:
    """Tapered plug with its key rib, base at z_base, bore left to the caller."""
    r0, r1 = PLUG_BASE_DIAMETER / 2, PLUG_TIP_DIAMETER / 2
    plug = _frustum(r0, r1, PLUG_LENGTH, z_base)
    rib = _radial_box(PLUG_BORE_DIAMETER / 2 + 0.5, r0 + KEY_HEIGHT + 1, KEY_WIDTH,
                      z_base, z_base + PLUG_LENGTH - 1.0, key_angle_deg)
    rib = rib.intersect(_frustum(r0 + KEY_HEIGHT, r1 + KEY_HEIGHT, PLUG_LENGTH, z_base))
    plug = plug.union(rib)
    for k in range(CRUSH_RIBS):
        plug = plug.union(_crush_rib(z_base, key_angle_deg + (k + 0.5) * 360.0 / CRUSH_RIBS))
    return plug


CRUSH_RIB_STOP = 4.0   # the ribs end this far below the plug's tip
CRUSH_RIB_RAMP = 6.0   # and rise to full height over this length, as a lead-in


def _crush_rib_height() -> float:
    return PLUG_CLEARANCE + CRUSH_RIB_INTERFERENCE


def _crush_rib(z_base: float, angle_deg: float) -> cq.Workplane:
    """One pointed rib lying along the plug's taper: a triangle in section,
    so only its crest has to squash."""
    slope = _taper_slope()
    r0 = PLUG_BASE_DIAMETER / 2
    h, w, embed = _crush_rib_height(), CRUSH_RIB_WIDTH, 0.5
    root = w / 2 * (h + embed) / h
    rib = (cq.Workplane("XY").polyline([(-embed, -root), (-embed, root), (h, 0)]).close()
           .extrude(PLUG_LENGTH + 2).translate((0, 0, -1))
           .rotate((0, 0, 0), (0, 1, 0), -math.degrees(math.atan(slope)))
           .translate((r0, 0, z_base)))
    z_full = PLUG_LENGTH - CRUSH_RIB_STOP - CRUSH_RIB_RAMP
    z_end = PLUG_LENGTH - CRUSH_RIB_STOP
    keep = (cq.Workplane("XZ").polyline([
        (0, 0), (r0 + h + 0.05, 0), (r0 - z_full * slope + h + 0.05, z_full),
        (r0 - z_end * slope, z_end), (0, z_end)]).close()
        .revolve(360, (0, 0, 0), (0, 1, 0)).translate((0, 0, z_base)))
    return rib.intersect(keep).rotate((0, 0, 0), (0, 0, 1), angle_deg)


def _crush_volume() -> float:
    """Plastic the crush ribs have to give up when a joint closes: the tips
    of the triangles that stand past the socket wall."""
    h, i = _crush_rib_height(), CRUSH_RIB_INTERFERENCE
    tip = 0.5 * i * (CRUSH_RIB_WIDTH * i / h)
    return CRUSH_RIBS * tip * (PLUG_LENGTH - CRUSH_RIB_STOP - CRUSH_RIB_RAMP / 2)


def _socket_cutter(slot_angle_deg: float = SLOT_ANGLE) -> cq.Workplane:
    """Tapered socket plus key slot, to cut from the bottom face at z=0. The
    socket surface is the plug surface moved outward by joint_plug_clearance,
    so the plug cannot wedge before the shoulders meet. The mouth is
    chamfered, and the slot's mouth relieved, so the first layer's flare
    stays clear of the plug's root."""
    slope = _taper_slope()
    depth = _socket_depth()
    r_mouth = PLUG_BASE_DIAMETER / 2 + PLUG_CLEARANCE
    r_bottom = r_mouth - depth * slope
    socket = _frustum(r_mouth + 0.0, r_bottom, depth, -0.001).union(
        cq.Workplane("XY").circle(r_mouth + MOUTH_CHAMFER).extrude(1.0).translate((0, 0, -1.0)))
    socket = socket.union(_frustum(r_mouth + MOUTH_CHAMFER, r_mouth, MOUTH_CHAMFER, -0.001))
    kc = KEY_CLEARANCE
    socket = socket.union(_radial_box(0.0, r_mouth + KEY_HEIGHT + kc + 0.5, KEY_WIDTH + 2 * kc + 1.0,
                                      -1.0, MOUTH_CHAMFER, slot_angle_deg))
    slot = _radial_box(0.0, r_mouth + KEY_HEIGHT + kc + 1, KEY_WIDTH + 2 * kc,
                       -1.0, depth, slot_angle_deg)
    slot = slot.intersect(_frustum(r_mouth + KEY_HEIGHT + kc + slope,
                                   r_bottom + KEY_HEIGHT + kc, depth + 1.0, -1.0))
    return socket.union(slot)


def _spiral_advance(pegs: int, step: float) -> float:
    """Rotation the spiral makes over one segment: where the plug's rib goes."""
    return (SLOT_ANGLE + pegs * step) % 360.0


# ---------------------------------------------------------------------------
# Column with pegs — shared by the coupon and the segment
# ---------------------------------------------------------------------------

def _core_cutter(z_bottom: float, z_top: float, core_r: float) -> cq.Workplane:
    """The column's bore from z_bottom up to z_top, where a plug begins. The
    plug's bore is narrower, and a flat step between the two would be a
    ledge printed over thin air right under the plug's root, so the bore
    narrows to it at 45 degrees instead."""
    bore_r = PLUG_BORE_DIAMETER / 2
    cone = core_r - bore_r
    if cone <= 0:
        return (cq.Workplane("XY").circle(core_r).extrude(z_top - z_bottom)
                .translate((0, 0, z_bottom)))
    straight = z_top - cone - z_bottom
    if straight < 1.0:
        raise ValueError(
            f"the bore needs {cone:.1f} mm to narrow from {2 * core_r} to the plug's "
            f"{PLUG_BORE_DIAMETER} at 45 degrees, and there is only {z_top - z_bottom:.1f}")
    return (cq.Workplane("XY").circle(core_r).extrude(straight).translate((0, 0, z_bottom))
            .union(_frustum(core_r, bore_r, cone, z_top - cone)))


def _column_with_pegs(height: float, roots: Sequence[Tuple[float, float]],
                      column_diameter: float, core_diameter: float,
                      peg_length: float, peg_width: float, peg_fin: float,
                      peg_angle: float, upturn_length: float,
                      key_angle_deg: float) -> cq.Workplane:
    wall_r = column_diameter / 2
    core_r = core_diameter / 2

    body = cq.Workplane("XY").circle(wall_r).extrude(height)
    body = body.union(_plug(height, key_angle_deg))

    # Pegs start a little inside the core so they fuse through the full wall;
    # the bore and socket cuts below trim them back.
    start = -(wall_r - (core_r - 1.0)) / math.cos(math.radians(peg_angle))
    peg = _peg_along_x(peg_length, peg_width, peg_fin, start, upturn_length,
                       PEG_UPTURN_ANGLE - peg_angle)
    for theta, z in roots:
        body = body.union(_place_on_peg(peg, theta, z, wall_r, peg_angle))

    total = height + PLUG_LENGTH
    core = _core_cutter(-0.001, height, core_r)
    plug_bore = cq.Workplane("XY").circle(PLUG_BORE_DIAMETER / 2).extrude(total + 2).translate((0, 0, -1))
    body = body.cut(core).cut(plug_bore)
    body = body.cut(_socket_cutter())
    return body


def _check_print(body: cq.Workplane, what: str) -> cq.Workplane:
    bb = body.val().BoundingBox()
    if bb.zmin < -0.01:
        raise ValueError(f"{what} hangs {-bb.zmin:.2f} mm below the build plate")
    if bb.zmax > BED_HEIGHT:
        raise ValueError(f"{what} is {bb.zmax:.1f} mm tall; the bed allows {BED_HEIGHT}")
    footprint = max(bb.xmax - bb.xmin, bb.ymax - bb.ymin)
    if footprint > BED_FOOTPRINT:
        raise ValueError(f"{what} is {footprint:.1f} mm across; the bed allows {BED_FOOTPRINT}")
    if len(body.solids().vals()) != 1 or not body.val().isValid():
        raise ValueError(f"{what} is not a single valid solid")
    return body


def _overlap(a: cq.Workplane, b: cq.Workplane) -> float:
    return a.intersect(b).val().Volume()


def _check_stack(part: cq.Workplane, height: float, advance_deg: float, what: str) -> None:
    """Seat a copy of the part on its own plug and prove the joint in CAD: at
    the nominal pitch and rotation only the crush ribs' crests overlap;
    twisted a few degrees the key hits the slot wall; pushed deeper the
    shoulders stop it."""
    pitch = _segment_pitch(height)

    def seated(dz: float, twist: float) -> cq.Workplane:
        return (part.rotate((0, 0, 0), (0, 0, 1), advance_deg + twist)
                .translate((0, 0, pitch + dz)))

    clash = _overlap(part, seated(0.0, 0.0))
    crush = _crush_volume()
    if clash > 1.0 + crush:
        raise ValueError(f"{what}: a stacked copy overlaps itself by {clash:.1f} mm^3; "
                         f"the crush ribs account for only {crush:.1f}")
    if CRUSH_RIBS and clash < 0.3 * crush:
        raise ValueError(f"{what}: the crush ribs overlap the socket by {clash:.2f} mm^3, "
                         f"expected about {crush:.1f}; they do not reach its wall")
    for twist in (4.0, -4.0):
        if _overlap(part, seated(0.0, twist)) < 1.0:
            raise ValueError(f"{what}: the key does not stop a {twist} degree twist")
    if _overlap(part, seated(-1.0, 0.0)) < 1.0:
        raise ValueError(f"{what}: nothing stops it when pushed 1 mm past its seat")
    print(f"{what}: stacks at {pitch:.1f} mm pitch with the shoulders meeting; the key holds "
          f"the angle and {CRUSH_RIBS} crush ribs give up {clash:.1f} mm^3", file=sys.stderr)


# ---------------------------------------------------------------------------
# Stages
# ---------------------------------------------------------------------------

def build_segment(
    pegs_per_segment: int = PEGS_PER_SEGMENT,
    rise_per_peg: float = RISE,
    peg_angle_step_deg: float = PEG_STEP,
    peg_angle_deg: float = PEG_ANGLE,
    peg_length: float = PEG_LENGTH,
    peg_width: float = PEG_WIDTH,
    peg_fin_thickness: float = PEG_FIN,
    peg_tip_upturn_length: float = PEG_UPTURN_LENGTH,
    column_diameter: float = COLUMN_DIAMETER,
    core_diameter: float = CORE_DIAMETER,
    bottle_clearance: float = BOTTLE_CLEARANCE,
) -> cq.Workplane:
    """The repeating segment: a column with pegs_per_segment pegs on the
    spiral, a keyed tapered plug on top and the matching socket underneath."""
    _check_joint(column_diameter, core_diameter)
    _check_peg(peg_width, peg_fin_thickness, BOTTLE_BORE_DIAMETER, peg_angle_deg,
               peg_length, peg_tip_upturn_length)
    _check_bottles(pegs_per_segment, rise_per_peg, peg_angle_step_deg, peg_angle_deg,
                   peg_width, column_diameter, bottle_clearance)

    z0 = _first_peg_height(peg_width, peg_angle_deg, PEG_ROOT_MARGIN)
    height = _segment_height(pegs_per_segment, rise_per_peg, peg_width, peg_angle_deg,
                             PEG_ROOT_MARGIN)
    roots = _peg_layout(1, pegs_per_segment, rise_per_peg, z0, height, peg_angle_step_deg)
    print(f"segment: {height:.1f} mm of column plus {PLUG_LENGTH} mm plug, "
          f"{pegs_per_segment} pegs, {height / pegs_per_segment:.1f} mm per bottle",
          file=sys.stderr)
    advance = _spiral_advance(pegs_per_segment, peg_angle_step_deg)
    body = _column_with_pegs(height, roots, column_diameter, core_diameter, peg_length,
                             peg_width, peg_fin_thickness, peg_angle_deg,
                             peg_tip_upturn_length, advance)
    body = _check_print(body, "segment")
    _check_stack(body, height, pegs_per_segment * peg_angle_step_deg, "segment")
    return body


def build_coupon(
    coupon_height: float = COUPON_HEIGHT,
    peg_angle_step_deg: float = PEG_STEP,
    peg_angle_deg: float = PEG_ANGLE,
    peg_length: float = PEG_LENGTH,
    peg_width: float = PEG_WIDTH,
    peg_fin_thickness: float = PEG_FIN,
    peg_tip_upturn_length: float = PEG_UPTURN_LENGTH,
    column_diameter: float = COLUMN_DIAMETER,
    core_diameter: float = CORE_DIAMETER,
) -> cq.Workplane:
    """One peg on a short stub with the full joint at both ends. Print two:
    they stack, the key turns the second by one spiral step, and a bottle
    hangs on each."""
    _check_joint(column_diameter, core_diameter)
    _check_peg(peg_width, peg_fin_thickness, BOTTLE_BORE_DIAMETER, peg_angle_deg,
               peg_length, peg_tip_upturn_length)
    z0 = _first_peg_height(peg_width, peg_angle_deg, PEG_ROOT_MARGIN)
    needed = z0 + _root_half_height(peg_width, peg_angle_deg) + PEG_ROOT_MARGIN
    if coupon_height < needed:
        raise ValueError(f"coupon_height {coupon_height} is below the {needed:.1f} the peg root needs")
    body = _column_with_pegs(coupon_height, [(0.0, z0)], column_diameter, core_diameter,
                             peg_length, peg_width, peg_fin_thickness, peg_angle_deg,
                             peg_tip_upturn_length, _spiral_advance(1, peg_angle_step_deg))
    body = _check_print(body, "coupon")
    _check_stack(body, coupon_height, peg_angle_step_deg, "coupon")
    return body


def _rib_height(r: float, boss_r: float, pool_r: float) -> float:
    """Height of a tray rib's crown above the floor, at radius r: just under
    the boss's top where it starts, tapering to the rim."""
    h_boss = BASE_BOSS_HEIGHT - BASE_RIB_BELOW_BOSS
    return h_boss + (BASE_RIB_RIM_HEIGHT - h_boss) * (r - boss_r) / (pool_r - boss_r)


def _rib_section(x: float, y: float, direction: float, top: float,
                 thickness: float) -> cq.Wire:
    """Upright cross-section of a tray rib at (x, y), for a rib running along
    `direction` (radians): its foot just inside the floor, its crown at
    height `top`, and its two top corners rounded."""
    if not 0 <= BASE_RIB_TOP_ROUNDNESS <= 1:
        raise ValueError(f"base_rib_top_roundness {BASE_RIB_TOP_ROUNDNESS} must be "
                         "between 0 (square) and 1 (full half-round)")
    half = thickness / 2
    rho = half * BASE_RIB_TOP_ROUNDNESS
    nx, ny = -math.sin(direction), math.cos(direction)
    foot = BASE_FLOOR - 0.5

    def at(s: float, z: float) -> cq.Vector:
        return cq.Vector(x + s * nx, y + s * ny, z)

    flat = half - rho                      # half-width of what is left flat on top
    mid = rho * (1 - math.sqrt(0.5))       # a corner arc's midpoint, in from the corner
    edges = [cq.Edge.makeLine(at(-half, foot), at(half, foot)),
             cq.Edge.makeLine(at(half, foot), at(half, top - rho))]
    if rho > 1e-6:
        edges.append(cq.Edge.makeThreePointArc(at(half, top - rho), at(half - mid, top - mid),
                                               at(flat, top)))
    if flat > 1e-6:
        edges.append(cq.Edge.makeLine(at(flat, top), at(-flat, top)))
    if rho > 1e-6:
        edges.append(cq.Edge.makeThreePointArc(at(-flat, top), at(-half + mid, top - mid),
                                               at(-half, top - rho)))
    edges.append(cq.Edge.makeLine(at(-half, top - rho), at(-half, foot)))
    return cq.Wire.assembleEdges(edges)


def _rib_along(stations: Sequence[Tuple[float, float, float]], boss_r: float,
               pool_r: float, thickness: float) -> cq.Workplane:
    """One tray rib, whatever its path: a skin through upright sections at
    the given (x, y, direction) stations. Every rib on the tray is made
    here, so its section, its rounded top and its taper are set in one
    place. The skin runs straight from each section to the next. A smooth
    skin looks the same at this spacing, but crossing smooth-skinned ribs
    fused into a valid solid at some thicknesses and not at others."""
    wires = [_rib_section(x, y, d, BASE_FLOOR + _rib_height(math.hypot(x, y), boss_r, pool_r),
                          thickness)
             for x, y, d in stations]
    rib = cq.Solid.makeLoft(wires, True)
    if not rib.isValid():
        raise ValueError("base: a tray rib did not build as a valid solid")
    return cq.Workplane("XY", obj=rib)


def _base_rib(boss_r: float, pool_r: float,
              slots: Sequence[float] = BASE_RIB_SLOTS) -> cq.Workplane:
    """One rib along +X on the tray floor, from the boss to the rim wall:
    tall at the boss, tapering outward, with slots at floor level so water
    can pass from one bay to the next."""
    h_boss = BASE_BOSS_HEIGHT - BASE_RIB_BELOW_BOSS
    h_rim = BASE_RIB_RIM_HEIGHT
    if not 0 < h_rim <= min(h_boss, BASE_RIM_HEIGHT):
        raise ValueError(
            f"base_rib_height_at_rim {h_rim} must be above 0 and no more than the rib's "
            f"height at the boss ({h_boss}) or base_rim_height ({BASE_RIM_HEIGHT})")

    def height(r: float) -> float:
        return _rib_height(r, boss_r, pool_r)

    rib = _rib_along([(boss_r - 1.0, 0.0, 0.0), (pool_r + 0.5, 0.0, 0.0)], boss_r, pool_r,
                     BASE_RIB_THICKNESS)
    half = BASE_RIB_SLOT_WIDTH / 2
    for centre in slots:
        if centre - half < boss_r + 1.0 or centre + half > pool_r - 1.0:
            raise ValueError(
                f"a rib slot centred {centre} from the axis runs off the rib, which spans "
                f"{boss_r} to {pool_r}")
        above = height(centre + half) - BASE_RIB_SLOT_HEIGHT
        if above < 2.0:
            raise ValueError(
                f"the rib is {height(centre + half):.1f} mm tall over the slot at {centre}, "
                f"leaving {above:.1f} mm above a {BASE_RIB_SLOT_HEIGHT} mm slot; needs 2")
        rib = rib.cut(_radial_box(centre - half, centre + half, BASE_RIB_THICKNESS + 2,
                                  BASE_FLOOR, BASE_FLOOR + BASE_RIB_SLOT_HEIGHT, 0.0))
    return rib


HUB_PROUD = 0.4   # the sunflower hub's top stands this far above the ribs' crowns
SPIRAL_STATIONS = 32   # sections along each spiral rib; straight runs between them


def _sunflower_ribs(boss_r: float, pool_r: float) -> List[cq.Workplane]:
    """Two sets of logarithmic spiral ribs on the tray floor, crossing at
    right angles. Put a point every peg_angle_step_deg round the axis, each
    a fixed ratio further out than the last: that is the trunk's spiral of
    arms flattened onto the tray. Joining every a-th point gives one set of
    spirals and every b-th the other; for neighbouring Fibonacci numbers
    they turn opposite ways, and the ratio is chosen so they cross square.
    Each stretch of rib between two crossings gets a slot at floor level.
    Returns the solid hub the spirals start from, then the spirals."""
    a, b = SUNFLOWER_SPIRALS
    hub_r = SUNFLOWER_HUB_DIAMETER / 2
    if hub_r < boss_r + 5.0:
        raise ValueError(f"base_sunflower_hub_diameter {SUNFLOWER_HUB_DIAMETER} has to be at "
                         f"least 10 more than the column's {2 * boss_r}")

    def turn(n: int) -> float:
        return math.radians((n * PEG_STEP + 180.0) % 360.0 - 180.0)

    if turn(a) * turn(b) >= 0:
        raise ValueError(
            f"base_sunflower_spirals {a} and {b} turn the same way at a peg step of "
            f"{PEG_STEP}; use neighbouring Fibonacci numbers such as 8 and 13")
    growth = math.sqrt(-turn(a) * turn(b) / (a * b))   # ln(radius ratio) point to point
    t = SUNFLOWER_RIB_THICKNESS
    # The spirals are built from well inside the boss to past the rim and
    # then trimmed to the hub and the rim. Ends that stop where spirals
    # cross, or that only graze a surface, leave an invalid solid.
    u_in, u_out = math.log((boss_r - 4.0) / boss_r), math.log((pool_r + 6.0) / boss_r)
    u_hub, u_pool = math.log(hub_r / boss_r), math.log(pool_r / boss_r)

    walls = []
    slots = []
    for count in (a, b):
        k = turn(count) / (count * growth)   # radians turned per unit of ln(radius)
        lean = math.atan(k)
        step = count * growth
        for j in range(count):
            theta0 = math.radians(j * PEG_STEP) - k * j * growth

            def at(u: float, theta0: float = theta0) -> Tuple[float, float, float]:
                """Point on this spiral and the direction it runs there."""
                r, th = boss_r * math.exp(u), theta0 + k * u
                return r * math.cos(th), r * math.sin(th), th + lean

            walls.append(_rib_along(
                [at(u_in + (u_out - u_in) * i / (SPIRAL_STATIONS - 1))
                 for i in range(SPIRAL_STATIONS)], boss_r, pool_r, t).val())

            # Crossings along this spiral are `step` apart in u, starting at
            # its own point j; a slot goes halfway along each stretch, the
            # two end stretches included.
            first = j * growth - math.floor(j * growth / step) * step
            nodes = [u_hub] + [first + i * step for i in range(int(u_pool / step) + 2)
                               if u_hub < first + i * step < u_pool] + [u_pool]
            for lo, hi in zip(nodes, nodes[1:]):
                u = (lo + hi) / 2
                r = boss_r * math.exp(u)
                stretch = r * math.sqrt(1 + k * k) * (hi - lo)
                width = min(BASE_RIB_SLOT_WIDTH, 0.4 * (stretch - t))
                if width < 1.5:
                    continue
                x, y, along = at(u)
                slots.append(cq.Workplane("XY")
                             .box(width, t + 2.0, BASE_RIB_SLOT_HEIGHT, centered=(True, True, False))
                             .rotate((0, 0, 0), (0, 0, 1), math.degrees(along))
                             .translate((x, y, BASE_FLOOR)).val())

    # All the spirals are fused in one operation. Adding them one at a time
    # came out invalid or empty as often as not.
    ribs = cq.Workplane("XY", obj=walls[0].fuse(*walls[1:]))

    def sound(stage: str) -> None:
        if len(ribs.solids().vals()) != 1 or not ribs.val().isValid():
            raise ValueError(f"base: the spiral ribs are not one valid solid after {stage}")

    sound("joining the spirals")
    ribs = ribs.intersect(cq.Workplane("XY").circle(pool_r + BASE_RIM_WALL - 0.5)
                          .circle(hub_r - 0.8).extrude(BASE_FLOOR + BASE_BOSS_HEIGHT + 1.0))
    sound("trimming them to the hub and the rim")
    ribs = ribs.cut(cq.Workplane("XY", obj=cq.Compound.makeCompound(slots)))
    sound("cutting the slots")

    # The hub stands a little proud of the ribs' crowns. Level with them, a
    # rounded crown would only touch the hub's top along a line, and the
    # join comes out wrong.
    def top(r: float) -> float:
        return BASE_FLOOR + _rib_height(r, boss_r, pool_r) + HUB_PROUD

    hub = (cq.Workplane("XZ").polyline([
        (boss_r - 2.0, BASE_FLOOR - 0.5), (hub_r, BASE_FLOOR - 0.5), (hub_r, top(hub_r)),
        (boss_r - 2.0, top(boss_r - 2.0))]).close().revolve(360, (0, 0, 0), (0, 1, 0)))
    return [hub, ribs]


def _check_tray_drains(body: cq.Workplane, boss_r: float, pool_r: float) -> None:
    """A thin sheet of water on the tray floor has to be one connected
    piece: if the ribs cut it into several, some bay has no way out."""
    water = (cq.Workplane("XY").circle(pool_r - 0.2).circle(boss_r + 0.2).extrude(1.0)
             .translate((0, 0, BASE_FLOOR + 0.5)).cut(body))
    # Pockets under 4 mm^2 are where a rib meets the boss or rim at a shallow
    # angle; they are narrower than a bead of plastic and print shut.
    pools = len([s for s in water.solids().vals() if s.Volume() > 4.0])
    if pools != 1:
        raise ValueError(f"base: the ribs shut water into {pools} separate bays; "
                         "every bay needs a slot")


def build_base(
    base_diameter: float = BASE_DIAMETER,
    base_rim_height: float = BASE_RIM_HEIGHT,
    base_rib_style: str = BASE_RIB_STYLE,
    column_diameter: float = COLUMN_DIAMETER,
    core_diameter: float = CORE_DIAMETER,
) -> cq.Workplane:
    """Drip dish with a central boss carrying the first plug."""
    _check_joint(column_diameter, core_diameter)
    r = base_diameter / 2
    dish = cq.Workplane("XY").circle(r).extrude(BASE_FLOOR + base_rim_height)
    pool = (cq.Workplane("XY").circle(r - BASE_RIM_WALL)
            .extrude(base_rim_height + 1).translate((0, 0, BASE_FLOOR)))
    dish = dish.cut(pool)
    try:
        dish = dish.faces(">Z").edges().fillet(min(1.0, BASE_RIM_WALL / 2 - 0.05))
    except Exception:  # noqa: BLE001 - a fillet is cosmetic
        pass

    boss_top = BASE_FLOOR + BASE_BOSS_HEIGHT
    boss = (cq.Workplane("XY").circle(column_diameter / 2)
            .extrude(BASE_BOSS_HEIGHT).translate((0, 0, BASE_FLOOR)))
    body = dish.union(boss).union(_plug(boss_top, SLOT_ANGLE + 0.0))
    bare = body
    if base_rib_style == "sunflower":
        ribs = _sunflower_ribs(column_diameter / 2, r - BASE_RIM_WALL)
    elif base_rib_style == "spokes":
        # The lowest peg or arm of the first segment points along angle 0;
        # the ribs straddle it.
        rib = _base_rib(column_diameter / 2, r - BASE_RIM_WALL)
        ribs = [rib.rotate((0, 0, 0), (0, 0, 1), (k + 0.5) * 360.0 / BASE_RIBS)
                for k in range(BASE_RIBS)]
    else:
        raise ValueError(f"base_rib_style {base_rib_style!r} is not spokes or sunflower")
    for rib in ribs:
        body = body.union(rib)
    # A join can go wrong without an error: it has handed back the tray with
    # no ribs, and a tray with its middle hollowed out, both "valid". So
    # everything that went in has to be wholly inside what came out.
    for name, piece in [("the tray", bare)] + [("a rib piece", rib) for rib in ribs]:
        lost = piece.cut(body)
        missing = lost.val().Volume() if lost.vals() else 0.0
        if missing > 1.0:
            raise ValueError(f"base: joining the ribs lost {missing:.0f} mm^3 of {name}; "
                             "the join failed")

    # The wide bore stops at the top of the boss. It used to run on up
    # through the plug, which left the plug the whole tree stands on a
    # shell 2.75 mm thick at its root and nothing at its tip.
    core = _core_cutter(BASE_FLOOR, boss_top, core_diameter / 2)
    plug_bore = (cq.Workplane("XY").circle(PLUG_BORE_DIAMETER / 2)
                 .extrude(PLUG_LENGTH + 2).translate((0, 0, boss_top - 1)))
    body = body.cut(core).cut(plug_bore).clean()
    if len(body.solids().vals()) != 1 or not body.val().isValid():
        raise ValueError("base: the ribs did not fuse into one valid solid")
    _check_tray_drains(body, column_diameter / 2, r - BASE_RIM_WALL)
    return _check_print(body, "base")


def _rounded_square(side: float, corner: float, height: float, z: float) -> cq.Workplane:
    body = cq.Workplane("XY").rect(side, side).extrude(height)
    if corner > 0.05:
        body = body.edges("|Z").fillet(corner)
    return body.translate((0, 0, z))


def build_square_base(
    base_square_side: float = SQUARE_SIDE,
    base_rim_height: float = BASE_RIM_HEIGHT,
    column_diameter: float = COLUMN_DIAMETER,
    core_diameter: float = CORE_DIAMETER,
) -> cq.Workplane:
    """The plain drip tray as a square: the round dish's floor, rim, boss
    and plug, with four ribs from the boss to the corners."""
    _check_joint(column_diameter, core_diameter)
    side = base_square_side
    inner_side = side - 2 * BASE_RIM_WALL
    inner_corner = SQUARE_CORNER - BASE_RIM_WALL
    if inner_corner <= 0.5:
        raise ValueError(f"base_square_corner_radius {SQUARE_CORNER} leaves no round inside a "
                         f"{BASE_RIM_WALL} mm rim wall")
    tray = _rounded_square(side, SQUARE_CORNER, BASE_FLOOR + base_rim_height, 0.0)
    tray = tray.cut(_rounded_square(inner_side, inner_corner, base_rim_height + 1, BASE_FLOOR))
    try:
        tray = tray.faces(">Z").edges().fillet(min(1.0, BASE_RIM_WALL / 2 - 0.05))
    except Exception:  # noqa: BLE001 - a fillet is cosmetic
        pass

    boss_r = column_diameter / 2
    boss_top = BASE_FLOOR + BASE_BOSS_HEIGHT
    boss = cq.Workplane("XY").circle(boss_r).extrude(BASE_BOSS_HEIGHT).translate((0, 0, BASE_FLOOR))
    bare = tray.union(boss).union(_plug(boss_top, SLOT_ANGLE + 0.0))

    # From the axis to the inside of a corner, along the diagonal.
    to_corner = (inner_side / 2 - inner_corner) * math.sqrt(2) + inner_corner
    rib = _base_rib(boss_r, to_corner, SQUARE_RIB_SLOTS)
    ribs = [rib.rotate((0, 0, 0), (0, 0, 1), 45.0 + 90.0 * k) for k in range(4)]
    body = bare
    for piece in ribs:
        body = body.union(piece)
    for name, piece in [("the tray", bare)] + [("a rib", piece) for piece in ribs]:
        lost = piece.cut(body)
        missing = lost.val().Volume() if lost.vals() else 0.0
        if missing > 1.0:
            raise ValueError(f"square base: joining the ribs lost {missing:.0f} mm^3 of {name}")

    core = _core_cutter(BASE_FLOOR, boss_top, core_diameter / 2)
    plug_bore = (cq.Workplane("XY").circle(PLUG_BORE_DIAMETER / 2)
                 .extrude(PLUG_LENGTH + 2).translate((0, 0, boss_top - 1)))
    body = body.cut(core).cut(plug_bore).clean()
    if len(body.solids().vals()) != 1 or not body.val().isValid():
        raise ValueError("square base: the ribs did not fuse into one valid solid")

    # A thin sheet of water on the floor has to be one piece, or some bay
    # between two ribs has no way out.
    water = (_rounded_square(inner_side - 0.4, inner_corner - 0.2, 1.0, BASE_FLOOR + 0.5)
             .cut(cq.Workplane("XY").circle(boss_r + 0.2).extrude(3.0).translate((0, 0, BASE_FLOOR)))
             .cut(body))
    pools = len([piece for piece in water.solids().vals() if piece.Volume() > 4.0])
    if pools != 1:
        raise ValueError(f"square base: the ribs shut water into {pools} separate bays")
    return _check_print(body, "square base")


def _tapered_block(length: float, width: float, height: float, grow: float,
                   z: float) -> cq.Workplane:
    """A block whose bottom face is `grow` bigger all round than its top
    face: 45 degree sides when grow equals height."""
    return (cq.Workplane("XY").rect(length + 2 * grow, width + 2 * grow)
            .workplane(offset=height).rect(length, width).loft(combine=True)
            .translate((0, 0, z)))


def _weight_channel_size(side: float) -> Tuple[float, float, float]:
    """One channel's length, width, and depth from the slab's bottom face."""
    width = WEIGHT_WIDTH + WEIGHT_CHANNEL_CLEARANCE
    depth = WEIGHT_COVER_SET_BACK + WEIGHT_COVER + WEIGHT_HEADROOM + WEIGHT_THICKNESS
    field = WEIGHT_CHANNELS * width + (WEIGHT_CHANNELS - 1) * WEIGHT_LAND
    usable = side - 2 * WEIGHT_EDGE_MARGIN
    return usable - field - WEIGHT_LAND, width, depth


def _weight_channel_places(side: float) -> List[Tuple[float, float, float]]:
    """Centre and turn of every channel. One field of parallel channels
    fills a corner and runs along an edge; the other three are the same
    field turned a quarter turn each, which leaves a solid square in the
    middle under the boss."""
    length, width, _ = _weight_channel_size(side)
    usable = side - 2 * WEIGHT_EDGE_MARGIN
    places = []
    for turn in range(4):
        a = math.radians(90.0 * turn)
        for k in range(WEIGHT_CHANNELS):
            x = -usable / 2 + length / 2
            y = -usable / 2 + width / 2 + k * (width + WEIGHT_LAND)
            places.append((x * math.cos(a) - y * math.sin(a),
                           x * math.sin(a) + y * math.cos(a), 90.0 * turn))
    return places


def _weight_channel_cutter(length: float, width: float, depth: float) -> cq.Workplane:
    """One channel, centred on the origin and cut up from z=0: a plain slot
    with its mouth chamfered at 45 degrees as the seat for a cover."""
    seat = WEIGHT_COVER_SET_BACK + WEIGHT_COVER
    # The mouth's taper carries on 0.5 mm below the bottom face so the cut
    # leaves no skin there.
    return (cq.Workplane("XY").box(length, width, depth + 0.5)
            .translate((0, 0, depth / 2 - 0.25))
            .union(_tapered_block(length, width, seat + 0.5, seat + 0.5, -0.5)))


def _weight_channels(side: float) -> cq.Workplane:
    """Cutter for the wheel-weight channels on the underside of the weighted
    base: each a plain slot with its mouth chamfered at 45 degrees as the
    seat for a cover."""
    length, width, depth = _weight_channel_size(side)
    usable = side - 2 * WEIGHT_EDGE_MARGIN
    field = WEIGHT_CHANNELS * width + (WEIGHT_CHANNELS - 1) * WEIGHT_LAND
    middle = usable - 2 * field - 2 * WEIGHT_LAND
    seat = WEIGHT_COVER_SET_BACK + WEIGHT_COVER
    ceiling = WEIGHTED_SLAB - depth
    if ceiling < 3.0:
        raise ValueError(
            f"weighted base: channels {depth:.1f} mm deep (a {WEIGHT_THICKNESS} mm weight, "
            f"{WEIGHT_HEADROOM} of headroom and a {WEIGHT_COVER} mm cover set back "
            f"{WEIGHT_COVER_SET_BACK}) in a {WEIGHTED_SLAB} mm slab leave {ceiling:.1f} mm "
            f"above them; 3 is the least")
    if WEIGHT_LAND - 2 * seat < 2.0:
        raise ValueError(
            f"weighted base: the chamfered mouths take {seat:.1f} mm off each side of a "
            f"{WEIGHT_LAND} mm land, leaving {WEIGHT_LAND - 2 * seat:.1f} on the bed; 2 is "
            f"the least")
    foot_d = COLUMN_DIAMETER + 2 * WEIGHTED_FOOT
    if middle < foot_d:
        raise ValueError(
            f"weighted base: {WEIGHT_CHANNELS} channels per field leave a solid middle "
            f"{middle:.1f} mm square, less than the boss's foot at {foot_d:.1f}")
    channel = _weight_channel_cutter(length, width, depth)
    cutter = None
    for x, y, turn in _weight_channel_places(side):
        piece = channel.rotate((0, 0, 0), (0, 0, 1), turn).translate((x, y, 0))
        cutter = piece if cutter is None else cutter.union(piece)
    return cutter


def _weight_cover(side: float) -> cq.Workplane:
    """One channel's cover, as it prints: outside face down on the bed, its
    edges sloping in at 45 degrees to the width of the channel."""
    length, width, _ = _weight_channel_size(side)
    return _tapered_block(length, width, WEIGHT_COVER, WEIGHT_COVER, 0.0)


def build_weighted_base_cover(weighted_base_side: float = WEIGHTED_SIDE) -> cq.Workplane:
    """Cover strip for one weight channel of the weighted base. Print one
    per channel, flat as exported; glue in."""
    cover = _weight_cover(weighted_base_side)
    bb = cover.val().BoundingBox()
    print(f"weighted base cover: {bb.xlen:.1f} x {bb.ylen:.1f} x {bb.zlen:.1f} mm, "
          f"{4 * WEIGHT_CHANNELS} needed", file=sys.stderr)
    return _check_print(cover, "weighted base cover")


def build_weighted_base_coupon() -> cq.Workplane:
    """Test piece for the weighted base: a small block of its slab with two
    real channels side by side, and their two covers beside it on the
    plate. One file, three pieces."""
    _, width, depth = _weight_channel_size(WEIGHTED_SIDE)
    length = WEIGHT_COUPON_LENGTH
    pitch = width + WEIGHT_LAND
    block_x = length + 2 * WEIGHT_EDGE_MARGIN
    block_y = 2 * width + WEIGHT_LAND + 2 * WEIGHT_EDGE_MARGIN
    block = (cq.Workplane("XY").box(block_x, block_y, WEIGHTED_SLAB)
             .translate((0, 0, WEIGHTED_SLAB / 2)))
    channel = _weight_channel_cutter(length, width, depth)
    cover = _tapered_block(length, width, WEIGHT_COVER, WEIGHT_COVER, 0.0)
    for y in (-pitch / 2, pitch / 2):
        block = block.cut(channel.translate((0, y, 0)))
    if len(block.solids().vals()) != 1 or not block.val().isValid():
        raise ValueError("weighted base coupon: the block is not a single valid solid")
    for y in (-pitch / 2, pitch / 2):
        if _overlap(block, cover.translate((0, y, WEIGHT_COVER_SET_BACK))) > 1.0:
            raise ValueError("weighted base coupon: a cover does not fit its channel's mouth")
        if _overlap(block, cover.translate((0, y, WEIGHT_COVER_SET_BACK + 0.3))) < 1.0:
            raise ValueError("weighted base coupon: nothing stops a cover past its seat")
    cover_y = width + 2 * WEIGHT_COVER
    pieces = [block.val()]
    for k in range(2):
        pieces.append(cover.translate(
            (0, block_y / 2 + 4.0 + cover_y / 2 + k * (cover_y + 4.0), 0)).val())
    plate = cq.Workplane("XY").newObject([cq.Compound.makeCompound(pieces)])
    bb = plate.val().BoundingBox()
    print(f"weighted base coupon: block {block_x:.1f} x {block_y:.1f} x {WEIGHTED_SLAB} mm with "
          f"two channels {length:.0f} long, plus two covers; {bb.xlen:.0f} x {bb.ylen:.0f} mm "
          f"on the plate", file=sys.stderr)
    return plate


def build_weighted_base(
    weighted_base_side: float = WEIGHTED_SIDE,
    column_diameter: float = COLUMN_DIAMETER,
    core_diameter: float = CORE_DIAMETER,
) -> cq.Workplane:
    """Square slab with a low rim, the first plug on a boss, and channels
    underneath for stick-on wheel weights."""
    _check_joint(column_diameter, core_diameter)
    side = weighted_base_side
    body = _rounded_square(side, WEIGHTED_CORNER, WEIGHTED_SLAB + WEIGHTED_RIM_HEIGHT, 0.0)
    pool = _rounded_square(side - 2 * BASE_RIM_WALL, WEIGHTED_CORNER - BASE_RIM_WALL,
                           WEIGHTED_RIM_HEIGHT + 1, WEIGHTED_SLAB)
    body = body.cut(pool)
    try:
        body = body.faces(">Z").edges().fillet(min(1.0, BASE_RIM_WALL / 2 - 0.05))
    except Exception:  # noqa: BLE001 - a fillet is cosmetic
        pass

    boss_r = column_diameter / 2
    boss_top = WEIGHTED_SLAB + BASE_BOSS_HEIGHT
    if WEIGHTED_FOOT >= BASE_BOSS_HEIGHT:
        raise ValueError(f"weighted base: a foot {WEIGHTED_FOOT} mm high does not fit under "
                         f"a boss {BASE_BOSS_HEIGHT} mm high")
    boss = (cq.Workplane("XY").circle(boss_r).extrude(BASE_BOSS_HEIGHT)
            .translate((0, 0, WEIGHTED_SLAB)))
    foot = _frustum(boss_r + WEIGHTED_FOOT, boss_r, WEIGHTED_FOOT, WEIGHTED_SLAB)
    body = body.union(boss).union(foot).union(_plug(boss_top, SLOT_ANGLE + 0.0))

    channels = _weight_channels(side)
    length, width, depth = _weight_channel_size(side)
    core = _core_cutter(WEIGHTED_SLAB, boss_top, core_diameter / 2)
    plug_bore = (cq.Workplane("XY").circle(PLUG_BORE_DIAMETER / 2)
                 .extrude(PLUG_LENGTH + 2).translate((0, 0, boss_top - 1)))
    body = body.cut(channels).cut(core).cut(plug_bore).clean()
    # Every cover, dropped into its channel, has to stop on the chamfers
    # with its outside face set back from the slab's bottom face.
    cover = _weight_cover(side)
    for x, y, turn in _weight_channel_places(side):
        def seated(dz: float) -> cq.Workplane:
            return (cover.rotate((0, 0, 0), (0, 0, 1), turn)
                    .translate((x, y, WEIGHT_COVER_SET_BACK + dz)))
        if _overlap(body, seated(0.0)) > 1.0:
            raise ValueError("weighted base: a cover does not fit its channel's mouth")
        if _overlap(body, seated(0.3)) < 1.0:
            raise ValueError("weighted base: nothing stops a cover being pushed in past its seat")
    count = 4 * WEIGHT_CHANNELS
    room = depth - WEIGHT_COVER_SET_BACK - WEIGHT_COVER
    print(f"weighted base: {side:.0f} mm square, {count} channels each {length:.1f} long and "
          f"{width:.1f} wide ({count * length / 1000:.2f} m of strip), {room:.1f} mm between "
          f"ceiling and cover for a {WEIGHT_THICKNESS} mm weight, "
          f"{WEIGHTED_SLAB - depth:.1f} mm of slab above", file=sys.stderr)
    return _check_print(body, "weighted base")


def build_cap(
    column_diameter: float = COLUMN_DIAMETER,
    core_diameter: float = CORE_DIAMETER,
) -> cq.Workplane:
    """Closes the top plug: a short column with the socket and a rounded top."""
    _check_joint(column_diameter, core_diameter)
    height = _socket_depth() + CAP_DOME
    body = cq.Workplane("XY").circle(column_diameter / 2).extrude(height)
    body = body.faces(">Z").edges().fillet(min(CAP_DOME - 0.5, column_diameter / 2 - 1))
    body = body.cut(_socket_cutter())
    return _check_print(body, "cap")


def build_tree(with_bottles: int, tree_segments: int = TREE_SEGMENTS) -> cq.Workplane:
    """Preview of the assembled tree on its base, not a print: every segment
    seated on the one below with the spiral rotation the key enforces, and
    optionally a bottle hung on every peg."""
    segment = build_segment()
    base = build_base()
    cap = build_cap()
    height = _segment_height(PEGS_PER_SEGMENT, RISE, PEG_WIDTH, PEG_ANGLE, PEG_ROOT_MARGIN)
    pitch = _segment_pitch(height)
    advance = PEGS_PER_SEGMENT * PEG_STEP
    z_first = BASE_FLOOR + BASE_BOSS_HEIGHT

    tree = base
    for j in range(tree_segments):
        seg = segment.rotate((0, 0, 0), (0, 0, 1), j * advance).translate((0, 0, z_first + j * pitch))
        tree = tree.union(seg)
    tree = tree.union(cap.translate((0, 0, z_first + tree_segments * pitch)))

    if with_bottles:
        z0 = _first_peg_height(PEG_WIDTH, PEG_ANGLE, PEG_ROOT_MARGIN)
        roots = _peg_layout(tree_segments, PEGS_PER_SEGMENT, RISE, z0, pitch, PEG_STEP)
        s0 = (BOTTLE_NECK_DIAMETER / 2) * math.tan(math.radians(PEG_ANGLE))
        bottle = _bottle_along_x(BOTTLE_NECK_DIAMETER, BOTTLE_BODY_DIAMETER,
                                 BOTTLE_SHOULDER, BOTTLE_LENGTH, 0.0)
        # Hang below the peg by the droop, pivoting at the mouth.
        bottle = bottle.rotate((0, 0, 0), (0, 1, 0), BOTTLE_DROOP)
        a = math.radians(PEG_ANGLE)
        for theta, z in roots:
            placed = _place_on_peg(bottle, 0.0, 0.0, 0.0, PEG_ANGLE)
            placed = placed.translate((COLUMN_DIAMETER / 2 + s0 * math.cos(a), 0,
                                       z_first + z + s0 * math.sin(a)))
            tree = tree.union(placed.rotate((0, 0, 0), (0, 0, 1), theta))

    bb = tree.val().BoundingBox()
    print(f"tree: {bb.zmax:.0f} mm tall, {max(bb.xmax - bb.xmin, bb.ymax - bb.ymin):.0f} mm across, "
          f"{tree_segments * PEGS_PER_SEGMENT} bottles", file=sys.stderr)
    return tree


STAGES = {
    "coupon": build_coupon,
    "segment": build_segment,
    "base": build_base,
    "base_square": build_square_base,
    "base_weighted": build_weighted_base,
    "base_weighted_cover": build_weighted_base_cover,
    "base_weighted_coupon": build_weighted_base_coupon,
    "cap": build_cap,
    "tree": functools.partial(build_tree, 0),
    "tree_bottles": functools.partial(build_tree, 1),
}

PARAMS = {
    "pegs_per_segment": (PEGS_PER_SEGMENT, "Bottles per segment", int),
    "rise_per_peg": (RISE, "Height from one peg to the next"),
    "peg_angle_step_deg": (PEG_STEP, "Rotation from one peg to the next (137.508 = golden angle)"),
    "peg_angle_deg": (PEG_ANGLE, "Peg rise above horizontal"),
    "peg_length": (PEG_LENGTH, "Peg length from the wall to the tip, along its path"),
    "peg_tip_upturn_length": (PEG_UPTURN_LENGTH, "Length of the upturned tip; 0 = straight peg"),
    "peg_width": (PEG_WIDTH, "Tip-to-tip width of the cruciform peg"),
    "peg_fin_thickness": (PEG_FIN, "Thickness of each fin of the cross"),
    "column_diameter": (COLUMN_DIAMETER, "Outside diameter of the column"),
    "core_diameter": (CORE_DIAMETER, "Bore of the column"),
    "bottle_clearance": (BOTTLE_CLEARANCE, "Least gap allowed between hung bottles"),
    "coupon_height": (COUPON_HEIGHT, "Column height of the test coupon"),
    "base_diameter": (BASE_DIAMETER, "Dish diameter"),
    "base_rim_height": (BASE_RIM_HEIGHT, "Dish rim height above the floor"),
    "base_square_side": (SQUARE_SIDE, "Side of the plain square base"),
    "weighted_base_side": (WEIGHTED_SIDE, "Side of the square weighted base"),
    "base_rib_style": (BASE_RIB_STYLE, "Tray floor ribs: spokes or sunflower", str),
    "tree_segments": (TREE_SEGMENTS, "Segments in the preview stack", int),
}


if __name__ == "__main__":
    run(__file__, STAGES, PARAMS)
