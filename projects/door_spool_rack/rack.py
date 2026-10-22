#!/usr/bin/env python3
"""
Door Spool Rack — over-the-door filament spool holder.

Description:
    Two part types. The *anchor* clips over the top of the door: the same
    U-channel as the door_hook project, but its front wall ends in a foot
    that steps forward off the door with an upright tongue on its end. A
    *link* starts at its top with a hook, a small inverted U, that drops
    over that tongue exactly the way the anchor drops over the door. The
    link lies flat against the door as a plate, carries one spool on a peg
    that stands out at an upward tilt, and ends in the same foot and tongue
    so the next link hangs off it. Print one anchor and one link per spool.

    Side-view cross-section (door is to the right of x=0):

              bridge (sits on door top)
         ┌────────────────────────┐
         │ front wall             │ back wall (leans in slightly)
         │                        └──
         │
        ┌┴┐                          anchor ends here:
        │ ├──┐  <- tongue on a foot
        └─┴──┘
      ┌──────┐  <- hook bridge       link starts here:
      │ ┌┐ ┌─┘  <- tail in the slot behind the tongue
      │ ││
      └─┘│  <- arm under the foot, back to the plate
         │ plate (against the door)
     ────┘─ ─ ─ peg, tilted up
         ...
        ┌┴┐
        │ ├──┐  <- same tongue on a foot   link ends here
        └─┴──┘

    Loads: the weight of every link below goes hook bridge -> tongue top,
    like a chain of hooks. Each spool's lever arm pulls the top of its
    link away from the door; the tail behind the tongue bears on the
    tongue's back face, and the bottom of the link presses on the door.
    A link comes off only by lifting it clear of the tongue.

    The profile is drawn in the XY plane and extruded in +Z for the width,
    so every stage lies flat on the build plate with the layers running
    along the profile: the foot, the hook bridge and the peg root are all
    loaded in the strong direction.

Usage:
    python rack.py coupon_tongue  # bottom of a link: plate stub, foot, tongue
    python rack.py coupon_hook    # top of a link: hook and plate stub
    python rack.py anchor         # the door clip
    python rack.py link           # one spool link
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import cadquery as cq  # noqa: E402
from cad.cli import load_config, run  # noqa: E402
from cad.geometry import on_build_plate, safe_fillet_radius  # noqa: E402

CFG = load_config(__file__)

DOOR_THICKNESS = CFG["door_thickness"]
GAP_CLEARANCE = CFG["gap_clearance"]
WALL = CFG["wall"]
BRIDGE_THICKNESS = CFG["bridge_thickness"]
BACK_DROP = CFG["back_drop"]
BACK_WALL_GRIP = CFG["back_wall_grip"]
BACK_WALL_CHAMFER = CFG["back_wall_chamfer"]
ANCHOR_DROP = CFG["anchor_drop"]
WIDTH = CFG["width"]

PLATE_THICKNESS = CFG["plate_thickness"]
JOINT_CLEARANCE = CFG["joint_clearance"]
TONGUE_THICKNESS = CFG["tongue_thickness"]
TONGUE_HEIGHT = CFG["tongue_height"]
FOOT_THICKNESS = CFG["foot_thickness"]
HOOK_WALL_THICKNESS = CFG["hook_wall_thickness"]
HOOK_BRIDGE_THICKNESS = CFG["hook_bridge_thickness"]
HOOK_TAIL_THICKNESS = CFG["hook_tail_thickness"]
HOOK_TAIL_LENGTH = CFG["hook_tail_length"]
HOOK_ARM_THICKNESS = CFG["hook_arm_thickness"]
HOOK_BARB = CFG["hook_barb"]
TONGUE_HEAD_HEIGHT = CFG["tongue_head_height"]
HOOK_TOE_THICKNESS = CFG["hook_toe_thickness"]
DETENT_RIB_HEIGHT = CFG["detent_rib_height"]
DETENT_RIB_WIDTH = CFG["detent_rib_width"]
DETENT_GROOVE_EXTRA_DEPTH = CFG["detent_groove_extra_depth"]
JOINT_CHAMFER = CFG["joint_chamfer"]

LINK_PITCH = CFG["link_pitch"]
SPOOL_DIAMETER = CFG["spool_diameter"]
SPOOL_WIDTH = CFG["spool_width"]
SPOOL_BORE = CFG["spool_bore"]
SPOOL_MASS_KG = CFG["spool_mass_kg"]
SPOOL_GAP = CFG["spool_gap"]
SPOOL_COUNT = CFG["spool_count"]
PEG_LENGTH = CFG["peg_length"]
PEG_HEIGHT = CFG["peg_height"]
PEG_TILT_DEG = CFG["peg_tilt_deg"]
PEG_TIP_STOP_HEIGHT = CFG["peg_tip_stop_height"]
PEG_TIP_STOP_LENGTH = CFG["peg_tip_stop_length"]
PEG_GUSSET = CFG["peg_gusset"]

COUPON_WIDTH = CFG["coupon_width"]
COUPON_STUB = CFG["coupon_stub"]
CORNER_FILLET = CFG["corner_fillet"]
EDGE_ROUND = CFG["edge_round"]
BED_CHAMFER = CFG["bed_chamfer"]

# Profile coordinate frame (2D, before extrusion):
#   x = horizontal, +x goes into the door. The door's front face is x = 0.
#   y = vertical, +y up. For the anchor, the top of the door is y = 0.
#   For a link, y = 0 is the top of the tongue it hangs from, which is
#   also the underside of its own hook bridge.

# PLA creeps under sustained stress, so every part of the load path that
# is bent for as long as the rack is on the door is kept well below yield
# (~50 MPa). Young's modulus is only used for the grip check.
PLA_MODULUS_MPA = 3500.0
MAX_SUSTAINED_STRESS_MPA = 10.0
GRAVITY = 9.81


# ---------------------------------------------------------------------------
# The joint
# ---------------------------------------------------------------------------

class Joint:
    """
    The tongue-and-hook joint's cross-section numbers, shared by the
    anchor, the links and the coupons so they can't disagree.

    Male half (bottom of any part): a foot leaving the door face at x=0
    and running forward, with a tongue standing up from its far end. The
    slot between the tongue and the door is for the tail of the hook.

    Female half (top of a link): a bridge resting on the tongue top, a
    tail dropping into the slot behind the tongue, a front wall in front
    of the tongue running down past the foot, and an arm running back
    under the foot to the plate.

    With `barb` > 0 the two halves hook into each other: the tongue's head
    overhangs toward the door by `barb`, and the tail ends in a toe that
    tucks into the pocket under the head. The link then cannot lift off;
    it slides on and off sideways, along the door. The arm no longer needs
    lifting room under the foot, so the joint is shorter.

    With `rib_h` > 0 a detent locates the link sideways: a rib with 45
    degree ramps runs across the bridge underside at mid-width and drops
    into a groove across the tongue top. The toe's pocket is given room
    for the link to rise by the rib height so it can click over.

    x positions are negative (out from the door). y positions are in the
    link frame: 0 = tongue top of the part above = underside of the bridge.
    """

    def __init__(self, plate: float, clearance: float, tongue_t: float,
                 tongue_h: float, foot_t: float, wall_t: float, bridge_t: float,
                 tail_t: float, tail_len: float, arm_t: float, chamfer: float,
                 barb: float = 0.0, head_h: float = 0.0, toe_t: float = 0.0,
                 rib_h: float = 0.0, rib_w: float = 0.0, groove_extra: float = 0.0):
        if barb < 0:
            raise ValueError(f"hook_barb ({barb}) cannot be negative")
        if rib_h < 0:
            raise ValueError(f"detent_rib_height ({rib_h}) cannot be negative")
        self.barbed = barb > 0
        self.rib_h = rib_h
        self.rib_w = rib_w
        self.groove_d = rib_h + groove_extra
        # How far the toe can rise under the head: clearance, plus the rib
        # height when there is a detent to click over.
        self.toe_gap = clearance + rib_h
        if self.barbed:
            tail_len = head_h + self.toe_gap + toe_t
            pocket = tongue_h - head_h
            need = toe_t + self.toe_gap + clearance
            if pocket < need:
                raise ValueError(
                    f"tongue_height ({tongue_h}) minus tongue_head_height ({head_h}) "
                    f"leaves a {pocket} mm pocket; the {toe_t} mm toe plus "
                    f"{self.toe_gap} mm rise plus {clearance} mm clearance needs {need}")
        elif rib_h > 0 and rib_h + clearance >= tail_len:
            raise ValueError(
                f"detent_rib_height ({rib_h}) is taller than the tail is long "
                f"({tail_len}); the hook would ride off the tongue to slide")
            if barb <= clearance + chamfer:
                raise ValueError(
                    f"hook_barb ({barb}) is no bigger than clearance plus chamfer; "
                    f"the toe would not reach under the head")
        elif tail_len + clearance >= tongue_h:
            raise ValueError(
                f"hook_tail_length ({tail_len}) plus clearance ({clearance}) must be "
                f"less than tongue_height ({tongue_h}) or the tail bottoms on the foot "
                f"before the bridge reaches the tongue")
        if chamfer >= min(tongue_t, tail_t) / 2:
            raise ValueError(
                f"joint_chamfer ({chamfer}) is too big for a {tongue_t} tongue and "
                f"{tail_t} tail")
        self.plate = plate
        self.c = clearance
        self.tongue_t = tongue_t
        self.tongue_h = tongue_h
        self.foot_t = foot_t
        self.wall_t = wall_t
        self.bridge_t = bridge_t
        self.tail_t = tail_t
        self.tail_len = tail_len
        self.arm_t = arm_t
        self.ch = chamfer
        self.barb = barb
        self.head_h = head_h
        self.toe_t = toe_t
        # x, from the door outward
        self.tail_back = -(plate + clearance)
        self.tail_front = self.tail_back - tail_t
        self.head_back = self.tail_front - clearance      # tongue's rearmost face
        self.tongue_back = self.head_back - barb          # stem's rear face
        self.tongue_front = self.tongue_back - tongue_t
        self.wall_back = self.tongue_front - clearance
        self.wall_front = self.wall_back - wall_t
        # y, link frame
        self.foot_top = -tongue_h
        self.foot_bottom = -tongue_h - foot_t
        if self.barbed:
            # Slides on sideways. The arm under the foot needs the same room
            # to rise as the toe, so the link can click over the detent rib.
            self.lift = 0.0
            self.arm_top = self.foot_bottom - self.toe_gap
        else:
            # To unhook, the tail must rise clear of the tongue top. The arm
            # passes under the foot, so it needs that much room plus clearance.
            self.lift = tail_len + clearance
            self.arm_top = self.foot_bottom - self.lift - clearance
        self.arm_bottom = self.arm_top - arm_t

    @property
    def reach(self) -> float:
        """How far the joint stands out from the door face."""
        return -self.wall_front

    def male(self, y_tongue_top: float, width: float) -> cq.Workplane:
        """Foot and tongue, with the tongue top at y_tongue_top."""
        dy = y_tongue_top
        ch = self.ch
        foot = _box(self.tongue_front, 0.0, dy + self.foot_bottom, dy + self.foot_top, width)
        pts = [
            (self.tongue_front, dy + self.foot_top),
            (self.tongue_front, dy - ch),
            (self.tongue_front + ch, dy),
            (self.head_back - ch, dy),
            (self.head_back, dy - ch),
        ]
        if self.barbed:
            pts += [
                (self.head_back, dy - self.head_h),
                (self.tongue_back, dy - self.head_h),
            ]
        pts.append((self.tongue_back, dy + self.foot_top))
        body = foot.union(cq.Workplane("XY").polyline(pts).close().extrude(width))
        if self.rib_h > 0:
            # The ramps flare the rib's base to rib_w + 2 rib_h at the bridge.
            half = self.rib_w / 2.0 + self.rib_h + self.c
            groove = (
                cq.Workplane("XY")
                .box(self.head_back - self.tongue_front + 2.0, self.groove_d + 1.0, 2 * half,
                     centered=False)
                .translate((self.tongue_front - 1.0, dy - self.groove_d, width / 2.0 - half))
            )
            body = body.cut(groove)
        return body

    def female(self, y0: float, width: float) -> cq.Workplane:
        """Bridge, tail, front wall and arm, with the bridge underside at y0."""
        ch = self.ch
        bridge = _box(self.wall_front, self.tail_back, y0, y0 + self.bridge_t, width)
        y_toe = y0 - self.tail_len
        if self.barbed:
            toe_front = self.tongue_back + self.c
            pts = [
                (self.tail_back, y0),
                (self.tail_back, y_toe + ch),
                (self.tail_back - ch, y_toe),
                (toe_front + ch, y_toe),
                (toe_front, y_toe + ch),
                (toe_front, y_toe + self.toe_t),
                (self.tail_front, y_toe + self.toe_t),
                (self.tail_front, y0),
            ]
        else:
            pts = [
                (self.tail_front, y0),
                (self.tail_front, y_toe + ch),
                (self.tail_front + ch, y_toe),
                (self.tail_back - ch, y_toe),
                (self.tail_back, y_toe + ch),
                (self.tail_back, y0),
            ]
        tail = cq.Workplane("XY").polyline(pts).close().extrude(width)
        wall = _box(self.wall_front, self.wall_back, y0 + self.arm_bottom, y0 + self.bridge_t, width)
        arm = _box(self.wall_front, 0.0, y0 + self.arm_bottom, y0 + self.arm_top, width)
        body = bridge.union(tail).union(wall).union(arm)
        if self.rib_h > 0:
            body = body.union(self.rib(y0, width))
        return body

    def rib(self, y0: float, width: float) -> cq.Workplane:
        """
        The detent rib under the bridge: a trapezoid in the YZ plane (45
        degree ramps toward both ends of the width) extruded along X over
        the tongue top. It starts 0.5 inside the bridge so the union is clean.
        """
        h, half = self.rib_h, self.rib_w / 2.0
        zc = width / 2.0
        pts = [
            (y0 + 0.5, zc - half - h - 0.5),
            (y0 - h, zc - half),
            (y0 - h, zc + half),
            (y0 + 0.5, zc + half + h + 0.5),
        ]
        # Workplane("YZ") has normal +X; sketch (y, z) then extrude along X.
        return (
            cq.Workplane("YZ", origin=(self.tongue_front, 0, 0))
            .polyline(pts).close()
            .extrude(self.head_back - self.tongue_front)
        )

    def foot_stress(self, load_n: float, width: float) -> float:
        """
        Root bending stress in the foot carrying `load_n` at the tongue:
        a cantilever from the door face to the tongue centre.
        """
        arm = -(self.tongue_back + self.tongue_front) / 2.0
        z = width * self.foot_t ** 2 / 6.0
        return load_n * arm / z

    def arm_stress(self, load_n: float, width: float) -> float:
        """
        Root bending stress in the hook's arm carrying `load_n` from the
        plate face out to the front wall: the link's weight and everything
        below it goes plate -> arm -> front wall -> bridge -> tongue.
        """
        lever = -(self.wall_front + self.wall_back) / 2.0 - self.plate
        z = width * self.arm_t ** 2 / 6.0
        return load_n * lever / z


def _box(x0: float, x1: float, y0: float, y1: float, width: float) -> cq.Workplane:
    return (
        cq.Workplane("XY")
        .box(x1 - x0, y1 - y0, width, centered=False)
        .translate((x0, y0, 0))
    )


def _make_joint(plate_thickness, joint_clearance, tongue_thickness, tongue_height,
                foot_thickness, hook_wall_thickness, hook_bridge_thickness,
                hook_tail_thickness, hook_tail_length, hook_arm_thickness,
                joint_chamfer, hook_barb, tongue_head_height, hook_toe_thickness,
                detent_rib_height, detent_rib_width, detent_groove_extra_depth) -> Joint:
    return Joint(plate_thickness, joint_clearance, tongue_thickness, tongue_height,
                 foot_thickness, hook_wall_thickness, hook_bridge_thickness,
                 hook_tail_thickness, hook_tail_length, hook_arm_thickness,
                 joint_chamfer, hook_barb, tongue_head_height, hook_toe_thickness,
                 detent_rib_height, detent_rib_width, detent_groove_extra_depth)


# ---------------------------------------------------------------------------
# Load checks
# ---------------------------------------------------------------------------

def _check_grip(wall: float, back_drop: float, grip: float) -> None:
    """
    The back wall is a cantilever of length back_drop bent sideways by
    `grip` when the door is in:  sigma = 3 E t d / (2 L^2).
    """
    if grip <= 0:
        return
    stress = 3.0 * PLA_MODULUS_MPA * wall * grip / (2.0 * back_drop ** 2)
    if stress > MAX_SUSTAINED_STRESS_MPA:
        raise ValueError(
            f"back_wall_grip {grip} bends a {wall} mm wall over {back_drop} mm "
            f"to {stress:.1f} MPa at the root, above the {MAX_SUSTAINED_STRESS_MPA} "
            f"MPa creep limit; reduce the grip, thin the wall or lengthen back_drop")


def _check_chain_load(joint: Joint, width: float, spool_count: int,
                      spool_mass_kg: float, link_mass_kg: float) -> None:
    """
    The anchor's foot carries every link and spool below it. Refuse to
    build if that would creep.
    """
    load = spool_count * (spool_mass_kg + link_mass_kg) * GRAVITY
    stress = joint.foot_stress(load, width)
    if stress > MAX_SUSTAINED_STRESS_MPA:
        raise ValueError(
            f"{spool_count} spools of {spool_mass_kg} kg hang {load:.0f} N on a "
            f"{joint.foot_t} mm foot: {stress:.1f} MPa at its root, above the "
            f"{MAX_SUSTAINED_STRESS_MPA} MPa creep limit; thicken foot_thickness, "
            f"widen width or hang fewer spools")
    stress = joint.arm_stress(load, width)
    if stress > MAX_SUSTAINED_STRESS_MPA:
        raise ValueError(
            f"{spool_count} spools of {spool_mass_kg} kg hang {load:.0f} N on the top "
            f"link's {joint.arm_t} mm hook arm: {stress:.1f} MPa at its root, above the "
            f"{MAX_SUSTAINED_STRESS_MPA} MPa creep limit; thicken hook_arm_thickness, "
            f"widen width or hang fewer spools")


def _overlap(a: cq.Workplane, b: cq.Workplane) -> float:
    """Volume shared by two bodies, in mm^3. Zero when they don't touch."""
    i = a.intersect(b)
    return i.val().Volume() if i.solids().vals() else 0.0


def _check_hang(anchor: cq.Workplane, link: cq.Workplane, joint: Joint) -> None:
    """
    Prove the joint captures the link by trying to move it. `link` must be
    positioned as hung, its hook seated on the anchor's tongue. Moving it
    down or away from the door has to collide with the anchor; lifting it
    clear of the tongue and pulling it forward must not.
    """
    probe = joint.c + 0.2
    if _overlap(anchor, link.translate((0, -0.3, 0))) <= 0:
        raise ValueError("hang check: the link can move down; nothing is holding it up")
    if _overlap(anchor, link.translate((-probe, 0, 0))) <= 0:
        raise ValueError("hang check: the link's top can pull away from the door")
    if joint.barbed:
        if _overlap(anchor, link.translate((0, joint.toe_gap + 0.2, 0))) <= 0:
            raise ValueError("hang check: barbed tongue, but the link can still lift off")
    elif _overlap(anchor, link.translate((-2.0, joint.lift + 0.2, 0))) > 0:
        raise ValueError(
            f"hang check: lifting {joint.lift + 0.2:.1f} mm does not free the link")
    if joint.rib_h > 0:
        # Seated, a sideways push past the groove clearance must hit the rib.
        if _overlap(anchor, link.translate((0, 0, joint.c + 0.3))) <= 0:
            raise ValueError("hang check: detent rib does not engage the groove")
        # Risen by the rib height it must be free to slide the whole way off.
        if _overlap(anchor, link.translate((0, joint.rib_h + 0.1, joint.rib_w + 2))) > 0:
            raise ValueError("hang check: link cannot slide once risen over the rib")


def _link_mass_kg(link: cq.Workplane) -> float:
    """Grams at 100% PLA, as a rough upper bound on the printed mass."""
    return link.val().Volume() / 1000.0 * 1.24 / 1000.0


# ---------------------------------------------------------------------------
# Pieces
# ---------------------------------------------------------------------------

def _back_wall_outline(channel: float, wall: float, back_drop: float,
                       lean: float, chamfer: float) -> cq.Workplane:
    """
    The back wall as a parallelogram whose bottom is shifted `lean` toward
    the door, with a 45-degree chamfer on the inside bottom corner.
    """
    if chamfer >= wall:
        raise ValueError(
            f"back_wall_chamfer ({chamfer}) must be smaller than wall ({wall})")
    x_bot = channel - lean
    pts = [
        (channel, 0.0),
        (channel + wall, 0.0),
        (channel + wall - lean, -back_drop),
        (x_bot + chamfer, -back_drop),
        (x_bot + lean * chamfer / back_drop, -back_drop + chamfer),
    ]
    return cq.Workplane("XY").polyline(pts).close()


def _peg_seat_drop(bore: float, peg_width: float) -> float:
    """
    How far below the peg's top edge the spool's centre sits. The peg is
    a flat blade as wide as the part, so the round bore rests on the
    blade's two top corners, not on the middle of its top edge: the
    centre is at the chord height sqrt(r^2 - (w/2)^2), not at r.
    """
    r, half = bore / 2.0, peg_width / 2.0
    if half >= r - 1.0:
        raise ValueError(
            f"width ({peg_width}) is too wide a blade for a {bore} mm spool bore; "
            f"the bore would sit on the corners with no room")
    return math.sqrt(r * r - half * half)


def _peg_outline(plate: float, y_top: float, length: float, height: float,
                 tilt_deg: float, gusset: float,
                 stop_h: float = 0.0, stop_len: float = 0.0) -> cq.Workplane:
    """
    The peg as a blade leaving the plate's front face at `tilt_deg`, with a
    brace under its root. `y_top` is the top edge at the plate face. With
    `stop_h` > 0 the top edge ends in a nub at the tip: a 45 degree ramp
    facing the tip, a flat crest, and a square face toward the plate. The
    tip is rounded when there is no stop, square-cornered when there is.
    """
    if stop_h > 0 and stop_h + stop_len + 2.0 > length:
        raise ValueError(
            f"peg_tip_stop_height ({stop_h}) plus peg_tip_stop_length ({stop_len}) "
            f"do not fit on a {length} mm peg")
    t = math.radians(tilt_deg)
    u = (-math.cos(t), math.sin(t))        # along the peg, outward and up
    v = (math.sin(t), math.cos(t))         # across the peg, "up"
    half = height / 2.0
    # Root centre on the plate face, then pushed into the plate far enough
    # that the tilted root end is buried.
    bury = half * math.sin(t) + 1.0
    c0 = (-plate + bury * math.cos(t), y_top - half - bury * math.sin(t))
    c1 = (c0[0] + u[0] * length, c0[1] + u[1] * length)

    def off(c, s):
        return (c[0] + v[0] * s, c[1] + v[1] * s)

    root_top = off(c0, half)
    tip_top, tip_bot = off(c1, half), off(c1, -half)
    tip_mid = (c1[0] + u[0] * half, c1[1] + u[1] * half)

    def along(p, s):
        return (p[0] + u[0] * s, p[1] + u[1] * s)

    # Underside meets the plate face at y_under; the brace hangs from there.
    y_under = y_top - half - half / math.cos(t)
    under_out = (-plate - gusset, y_under + gusset * math.tan(t))
    brace_bot = (-plate, y_under - gusset)

    wp = cq.Workplane("XY").moveTo(*root_top)
    if stop_h > 0:
        # Square inner face, flat crest, 45 degree ramp down to the tip.
        crest_in = along(tip_top, -(stop_len + stop_h))
        wp = (
            wp.lineTo(*crest_in)
            .lineTo(*off(crest_in, stop_h))
            .lineTo(*off(along(tip_top, -stop_h), stop_h))
            .lineTo(*tip_top)
            .lineTo(*tip_bot)
        )
    else:
        wp = wp.lineTo(*tip_top).threePointArc(tip_mid, tip_bot)
    return (
        wp.lineTo(*under_out)
        .lineTo(*brace_bot)
        .lineTo(-plate + 1.0, brace_bot[1])
        .lineTo(-plate + 1.0, root_top[1])
        .close()
    )


def _soften(body: cq.Workplane, narrowest: float, edge_round: float,
            bed_chamfer: float) -> cq.Workplane:
    """Round the top face's edges, chamfer the bed face's edges."""
    radius = safe_fillet_radius(edge_round, narrowest)
    if radius > 0.05:
        body = body.faces(">Z").edges().fillet(radius)
    chamfer = safe_fillet_radius(bed_chamfer, narrowest)
    if chamfer > 0.05:
        body = body.faces("<Z").edges().chamfer(chamfer)
    return body


# ---------------------------------------------------------------------------
# Stage builders
# ---------------------------------------------------------------------------

def build_anchor(
    door_thickness: float = DOOR_THICKNESS,
    gap_clearance: float = GAP_CLEARANCE,
    wall: float = WALL,
    bridge_thickness: float = BRIDGE_THICKNESS,
    back_drop: float = BACK_DROP,
    back_wall_grip: float = BACK_WALL_GRIP,
    back_wall_chamfer: float = BACK_WALL_CHAMFER,
    anchor_drop: float = ANCHOR_DROP,
    width: float = WIDTH,
    plate_thickness: float = PLATE_THICKNESS,
    joint_clearance: float = JOINT_CLEARANCE,
    tongue_thickness: float = TONGUE_THICKNESS,
    tongue_height: float = TONGUE_HEIGHT,
    foot_thickness: float = FOOT_THICKNESS,
    hook_wall_thickness: float = HOOK_WALL_THICKNESS,
    hook_bridge_thickness: float = HOOK_BRIDGE_THICKNESS,
    hook_tail_thickness: float = HOOK_TAIL_THICKNESS,
    hook_tail_length: float = HOOK_TAIL_LENGTH,
    hook_arm_thickness: float = HOOK_ARM_THICKNESS,
    joint_chamfer: float = JOINT_CHAMFER,
    hook_barb: float = HOOK_BARB,
    tongue_head_height: float = TONGUE_HEAD_HEIGHT,
    hook_toe_thickness: float = HOOK_TOE_THICKNESS,
    detent_rib_height: float = DETENT_RIB_HEIGHT,
    detent_rib_width: float = DETENT_RIB_WIDTH,
    detent_groove_extra_depth: float = DETENT_GROOVE_EXTRA_DEPTH,
    spool_count: int = SPOOL_COUNT,
    spool_mass_kg: float = SPOOL_MASS_KG,
    corner_fillet: float = CORNER_FILLET,
    edge_round: float = EDGE_ROUND,
    bed_chamfer: float = BED_CHAMFER,
) -> cq.Workplane:
    """Stage: the door clip. Channel over the door, tongue at the bottom."""
    joint = _make_joint(plate_thickness, joint_clearance, tongue_thickness, tongue_height,
                        foot_thickness, hook_wall_thickness, hook_bridge_thickness,
                        hook_tail_thickness, hook_tail_length, hook_arm_thickness,
                        joint_chamfer, hook_barb, tongue_head_height, hook_toe_thickness,
                        detent_rib_height, detent_rib_width, detent_groove_extra_depth)
    _check_grip(wall, back_drop, back_wall_grip)
    link = build_link(
        width=width, plate_thickness=plate_thickness, joint_clearance=joint_clearance,
        tongue_thickness=tongue_thickness, tongue_height=tongue_height,
        foot_thickness=foot_thickness, hook_wall_thickness=hook_wall_thickness,
        hook_bridge_thickness=hook_bridge_thickness, hook_tail_thickness=hook_tail_thickness,
        hook_tail_length=hook_tail_length, hook_arm_thickness=hook_arm_thickness,
        joint_chamfer=joint_chamfer, hook_barb=hook_barb,
        tongue_head_height=tongue_head_height, hook_toe_thickness=hook_toe_thickness,
        detent_rib_height=detent_rib_height, detent_rib_width=detent_rib_width,
        detent_groove_extra_depth=detent_groove_extra_depth,
        edge_round=0.0, bed_chamfer=0.0,
    )
    _check_chain_load(joint, width, int(spool_count), spool_mass_kg, _link_mass_kg(link))
    if wall > plate_thickness:
        raise ValueError(
            f"wall ({wall}) is thicker than plate_thickness ({plate_thickness}); "
            f"the hook's tail would not fit behind the anchor's tongue")

    channel = door_thickness + gap_clearance
    foot_bottom = -anchor_drop + joint.foot_bottom
    if -anchor_drop >= 0:
        raise ValueError(f"anchor_drop ({anchor_drop}) must put the tongue below the door top")

    bridge = _box(-wall, channel + wall, 0.0, bridge_thickness, width)
    front_wall = _box(-wall, 0.0, foot_bottom, 0.0, width)
    back_wall = _back_wall_outline(
        channel, wall, back_drop, gap_clearance + back_wall_grip, back_wall_chamfer
    ).extrude(width)
    body = bridge.union(front_wall).union(back_wall).union(joint.male(-anchor_drop, width))
    _check_hang(body, link.translate((0, -anchor_drop, 0)), joint)

    radius = safe_fillet_radius(corner_fillet, wall, bridge_thickness)
    if radius > 0.05:
        body = body.edges("|Z").edges(">Y").fillet(radius)

    narrowest = min(wall - back_wall_chamfer, tongue_thickness - 2 * joint_chamfer,
                    foot_thickness)
    if hook_barb > 0:
        narrowest = min(narrowest, tongue_head_height)
    body = _soften(body, narrowest, edge_round, bed_chamfer)
    return on_build_plate(body)


def build_link(
    width: float = WIDTH,
    plate_thickness: float = PLATE_THICKNESS,
    joint_clearance: float = JOINT_CLEARANCE,
    tongue_thickness: float = TONGUE_THICKNESS,
    tongue_height: float = TONGUE_HEIGHT,
    foot_thickness: float = FOOT_THICKNESS,
    hook_wall_thickness: float = HOOK_WALL_THICKNESS,
    hook_bridge_thickness: float = HOOK_BRIDGE_THICKNESS,
    hook_tail_thickness: float = HOOK_TAIL_THICKNESS,
    hook_tail_length: float = HOOK_TAIL_LENGTH,
    hook_arm_thickness: float = HOOK_ARM_THICKNESS,
    joint_chamfer: float = JOINT_CHAMFER,
    hook_barb: float = HOOK_BARB,
    tongue_head_height: float = TONGUE_HEAD_HEIGHT,
    hook_toe_thickness: float = HOOK_TOE_THICKNESS,
    detent_rib_height: float = DETENT_RIB_HEIGHT,
    detent_rib_width: float = DETENT_RIB_WIDTH,
    detent_groove_extra_depth: float = DETENT_GROOVE_EXTRA_DEPTH,
    link_pitch: float = LINK_PITCH,
    spool_diameter: float = SPOOL_DIAMETER,
    spool_width: float = SPOOL_WIDTH,
    spool_bore: float = SPOOL_BORE,
    spool_gap: float = SPOOL_GAP,
    peg_length: float = PEG_LENGTH,
    peg_height: float = PEG_HEIGHT,
    peg_tilt_deg: float = PEG_TILT_DEG,
    peg_tip_stop_height: float = PEG_TIP_STOP_HEIGHT,
    peg_tip_stop_length: float = PEG_TIP_STOP_LENGTH,
    peg_gusset: float = PEG_GUSSET,
    edge_round: float = EDGE_ROUND,
    bed_chamfer: float = BED_CHAMFER,
) -> cq.Workplane:
    """Stage: one spool link. Hook at the top, peg, foot and tongue at the bottom."""
    joint = _make_joint(plate_thickness, joint_clearance, tongue_thickness, tongue_height,
                        foot_thickness, hook_wall_thickness, hook_bridge_thickness,
                        hook_tail_thickness, hook_tail_length, hook_arm_thickness,
                        joint_chamfer, hook_barb, tongue_head_height, hook_toe_thickness,
                        detent_rib_height, detent_rib_width, detent_groove_extra_depth)

    # y = 0 is the top of the tongue above (the underside of the bridge).
    plate_top = joint.arm_top            # the plate runs up into the arm
    own_tongue_top = -link_pitch
    own_foot_bottom = own_tongue_top + joint.foot_bottom

    # The spool hangs centred in the free span between the hook arm above
    # it and its own tongue below it.
    # Above the spool: this link's hook arm. The bore rides the blade's top
    # corners at the spool's OUTER face, the highest point of a tilted peg
    # inside the spool, and the spool is highest of all where its inner
    # face first comes within the hook's reach sliding in. It must clear
    # the arm there, not just at rest.
    approach_rise = ((joint.reach - plate_thickness + spool_width)
                     * math.tan(math.radians(peg_tilt_deg)))
    span_top = joint.arm_bottom - spool_gap - approach_rise
    # Below the spool: the next link's hook bridge, which sits on this
    # link's tongue and reaches out as far as the hook does.
    span_bottom = own_tongue_top + hook_bridge_thickness + spool_gap
    span = span_top - span_bottom
    if span < spool_diameter:
        raise ValueError(
            f"link_pitch ({link_pitch}) leaves {span:.1f} mm for a {spool_diameter} mm "
            f"spool between the hook arm above (less {approach_rise:.1f} mm rise sliding "
            f"in along the {peg_tilt_deg} degree peg) and the next link's bridge below, "
            f"with {spool_gap} mm gaps; lengthen link_pitch by {spool_diameter - span:.1f}")
    spool_centre = (span_top + span_bottom) / 2.0
    peg_top = spool_centre + _peg_seat_drop(spool_bore, width)
    if peg_top - peg_height - peg_gusset < own_tongue_top:
        raise ValueError(
            f"peg_height ({peg_height}) plus peg_gusset ({peg_gusset}) reaches "
            f"below the tongue; the spool bore ({spool_bore}) puts the peg too low")

    plate = _box(-plate_thickness, 0.0, own_foot_bottom, plate_top, width)
    peg = _peg_outline(plate_thickness, peg_top, peg_length, peg_height,
                       peg_tilt_deg, peg_gusset,
                       peg_tip_stop_height, peg_tip_stop_length).extrude(width)
    body = (
        plate
        .union(joint.female(0.0, width))
        .union(joint.male(own_tongue_top, width))
        .union(peg)
    )

    narrowest = min(hook_wall_thickness, hook_tail_thickness - 2 * joint_chamfer,
                    tongue_thickness - 2 * joint_chamfer, foot_thickness,
                    hook_bridge_thickness, hook_arm_thickness)
    if hook_barb > 0:
        narrowest = min(narrowest, hook_toe_thickness - joint_chamfer, tongue_head_height)
    body = _soften(body, narrowest, edge_round, bed_chamfer)
    return on_build_plate(body)


def build_coupon_tongue(
    coupon_width: float = COUPON_WIDTH,
    coupon_stub: float = COUPON_STUB,
    plate_thickness: float = PLATE_THICKNESS,
    joint_clearance: float = JOINT_CLEARANCE,
    tongue_thickness: float = TONGUE_THICKNESS,
    tongue_height: float = TONGUE_HEIGHT,
    foot_thickness: float = FOOT_THICKNESS,
    hook_wall_thickness: float = HOOK_WALL_THICKNESS,
    hook_bridge_thickness: float = HOOK_BRIDGE_THICKNESS,
    hook_tail_thickness: float = HOOK_TAIL_THICKNESS,
    hook_tail_length: float = HOOK_TAIL_LENGTH,
    hook_arm_thickness: float = HOOK_ARM_THICKNESS,
    joint_chamfer: float = JOINT_CHAMFER,
    hook_barb: float = HOOK_BARB,
    tongue_head_height: float = TONGUE_HEAD_HEIGHT,
    hook_toe_thickness: float = HOOK_TOE_THICKNESS,
    detent_rib_height: float = DETENT_RIB_HEIGHT,
    detent_rib_width: float = DETENT_RIB_WIDTH,
    detent_groove_extra_depth: float = DETENT_GROOVE_EXTRA_DEPTH,
) -> cq.Workplane:
    """Stage: the bottom of a link. A plate stub with the foot and tongue."""
    joint = _make_joint(plate_thickness, joint_clearance, tongue_thickness, tongue_height,
                        foot_thickness, hook_wall_thickness, hook_bridge_thickness,
                        hook_tail_thickness, hook_tail_length, hook_arm_thickness,
                        joint_chamfer, hook_barb, tongue_head_height, hook_toe_thickness,
                        detent_rib_height, detent_rib_width, detent_groove_extra_depth)
    plate = _box(-plate_thickness, 0.0, joint.foot_bottom, coupon_stub, coupon_width)
    return on_build_plate(plate.union(joint.male(0.0, coupon_width)))


def build_coupon_hook(
    coupon_width: float = COUPON_WIDTH,
    coupon_stub: float = COUPON_STUB,
    plate_thickness: float = PLATE_THICKNESS,
    joint_clearance: float = JOINT_CLEARANCE,
    tongue_thickness: float = TONGUE_THICKNESS,
    tongue_height: float = TONGUE_HEIGHT,
    foot_thickness: float = FOOT_THICKNESS,
    hook_wall_thickness: float = HOOK_WALL_THICKNESS,
    hook_bridge_thickness: float = HOOK_BRIDGE_THICKNESS,
    hook_tail_thickness: float = HOOK_TAIL_THICKNESS,
    hook_tail_length: float = HOOK_TAIL_LENGTH,
    hook_arm_thickness: float = HOOK_ARM_THICKNESS,
    joint_chamfer: float = JOINT_CHAMFER,
    hook_barb: float = HOOK_BARB,
    tongue_head_height: float = TONGUE_HEAD_HEIGHT,
    hook_toe_thickness: float = HOOK_TOE_THICKNESS,
    detent_rib_height: float = DETENT_RIB_HEIGHT,
    detent_rib_width: float = DETENT_RIB_WIDTH,
    detent_groove_extra_depth: float = DETENT_GROOVE_EXTRA_DEPTH,
) -> cq.Workplane:
    """Stage: the top of a link. The hook with a plate stub below it."""
    joint = _make_joint(plate_thickness, joint_clearance, tongue_thickness, tongue_height,
                        foot_thickness, hook_wall_thickness, hook_bridge_thickness,
                        hook_tail_thickness, hook_tail_length, hook_arm_thickness,
                        joint_chamfer, hook_barb, tongue_head_height, hook_toe_thickness,
                        detent_rib_height, detent_rib_width, detent_groove_extra_depth)
    plate = _box(-plate_thickness, 0.0, joint.arm_bottom - coupon_stub, joint.arm_top,
                 coupon_width)
    return on_build_plate(plate.union(joint.female(0.0, coupon_width)))


STAGES = {
    "coupon_tongue": build_coupon_tongue,
    "coupon_hook": build_coupon_hook,
    "anchor": build_anchor,
    "link": build_link,
}

PARAMS = {
    "door_thickness": (DOOR_THICKNESS, "Door thickness"),
    "gap_clearance": (GAP_CLEARANCE, "Extra channel width beyond the door"),
    "wall": (WALL, "Anchor front/back wall thickness"),
    "bridge_thickness": (BRIDGE_THICKNESS, "Thickness of the strip on the door top"),
    "back_drop": (BACK_DROP, "Back wall drop below the door top"),
    "back_wall_grip": (BACK_WALL_GRIP, "Back wall lean past the door face (spring preload)"),
    "back_wall_chamfer": (BACK_WALL_CHAMFER, "Lead-in chamfer at the back wall's inner bottom corner"),
    "anchor_drop": (ANCHOR_DROP, "Door top to the top of the anchor's tongue"),
    "width": (WIDTH, "Part width (extrusion)"),
    "plate_thickness": (PLATE_THICKNESS, "Link plate thickness"),
    "joint_clearance": (JOINT_CLEARANCE, "Per-side horizontal clearance in the joint"),
    "tongue_thickness": (TONGUE_THICKNESS, "Tongue size out from the door"),
    "tongue_height": (TONGUE_HEIGHT, "Tongue height above the foot"),
    "foot_thickness": (FOOT_THICKNESS, "Foot carrying the tongue"),
    "hook_wall_thickness": (HOOK_WALL_THICKNESS, "Hook front wall thickness"),
    "hook_bridge_thickness": (HOOK_BRIDGE_THICKNESS, "Hook bridge over the tongue"),
    "hook_tail_thickness": (HOOK_TAIL_THICKNESS, "Hook tail thickness"),
    "hook_tail_length": (HOOK_TAIL_LENGTH, "Hook tail drop behind the tongue"),
    "hook_arm_thickness": (HOOK_ARM_THICKNESS, "Arm from the plate out to the hook"),
    "hook_barb": (HOOK_BARB, "Head overhang toward the door; 0 = plain tongue"),
    "tongue_head_height": (TONGUE_HEAD_HEIGHT, "Barbed tongue: head thickness"),
    "hook_toe_thickness": (HOOK_TOE_THICKNESS, "Barbed tongue: toe under the head"),
    "detent_rib_height": (DETENT_RIB_HEIGHT, "Sideways detent rib height; 0 = none"),
    "detent_rib_width": (DETENT_RIB_WIDTH, "Detent rib crest width along the door"),
    "detent_groove_extra_depth": (DETENT_GROOVE_EXTRA_DEPTH, "Groove depth beyond rib height"),
    "joint_chamfer": (JOINT_CHAMFER, "Lead-in chamfer on the tongue and tail"),
    "link_pitch": (LINK_PITCH, "Tongue-to-tongue spacing of consecutive links"),
    "spool_diameter": (SPOOL_DIAMETER, "Spool outer diameter"),
    "spool_bore": (SPOOL_BORE, "Spool bore diameter"),
    "spool_mass_kg": (SPOOL_MASS_KG, "Mass of one full spool, kg"),
    "spool_gap": (SPOOL_GAP, "Least gap between a spool rim and a joint"),
    "spool_count": (SPOOL_COUNT, "Spools the anchor is checked for", int),
    "peg_length": (PEG_LENGTH, "Peg length from the plate face"),
    "peg_height": (PEG_HEIGHT, "Peg blade height"),
    "peg_tilt_deg": (PEG_TILT_DEG, "Peg upward tilt, degrees"),
    "peg_tip_stop_height": (PEG_TIP_STOP_HEIGHT, "Nub at the peg tip; 0 = none"),
    "peg_tip_stop_length": (PEG_TIP_STOP_LENGTH, "Crest length of the tip nub"),
    "peg_gusset": (PEG_GUSSET, "Brace under the peg root"),
    "coupon_width": (COUPON_WIDTH, "Coupon width (extrusion)"),
    "coupon_stub": (COUPON_STUB, "Plate left on each coupon"),
    "corner_fillet": (CORNER_FILLET, "Rounding on the channel's outer top corners"),
    "edge_round": (EDGE_ROUND, "Rounding along the top face edges"),
    "bed_chamfer": (BED_CHAMFER, "Chamfer along the bottom face edges"),
}


if __name__ == "__main__":
    run(__file__, STAGES, PARAMS)
