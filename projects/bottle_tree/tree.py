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
BASE_NOTCH_WIDTH = CFG["base_drain_notch_width"]
BASE_NOTCH_HEIGHT = CFG["base_drain_notch_height"]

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
    core = cq.Workplane("XY").circle(core_r).extrude(height + 0.002).translate((0, 0, -0.001))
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


def build_base(
    base_diameter: float = BASE_DIAMETER,
    base_rim_height: float = BASE_RIM_HEIGHT,
    column_diameter: float = COLUMN_DIAMETER,
    core_diameter: float = CORE_DIAMETER,
) -> cq.Workplane:
    """Drip dish with a central boss carrying the first plug. Notches at the
    boss foot let the core drain into the dish."""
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

    core = (cq.Workplane("XY").circle(core_diameter / 2)
            .extrude(BASE_BOSS_HEIGHT + PLUG_LENGTH + 1).translate((0, 0, BASE_FLOOR)))
    plug_bore = (cq.Workplane("XY").circle(PLUG_BORE_DIAMETER / 2)
                 .extrude(PLUG_LENGTH + 2).translate((0, 0, boss_top - 1)))
    body = body.cut(core).cut(plug_bore)
    for i in range(3):
        notch = _radial_box(0.0, column_diameter / 2 + 1, BASE_NOTCH_WIDTH,
                            BASE_FLOOR, BASE_FLOOR + BASE_NOTCH_HEIGHT, i * 120.0)
        body = body.cut(notch)
    return _check_print(body, "base")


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
    "tree_segments": (TREE_SEGMENTS, "Segments in the preview stack", int),
}


if __name__ == "__main__":
    run(__file__, STAGES, PARAMS)
