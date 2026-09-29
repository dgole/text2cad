#!/usr/bin/env python3
"""
Mini rack — stackable trays for two DGX Sparks and a Mac mini.

Description:
    Each device gets its own open-front tray: a vented floor with two side
    walls. Trays nest on each other — the outer half of every wall top rises
    into a lip, and the tray above has a matching notch around its base, so
    the stack self-aligns with flush outer faces. A flat cap closes the top.
    Front and rear are open for airflow and cables. Full-height gussets at the
    rear corners tie each wall to the floor and double as the rear stop. A low
    lip across the front keeps the device from sliding out: lift its front
    over the lip and slide it in or out. The floor is a thick plate whose
    vent slots run wall to wall, so the strips between them are beams
    spanning the walls, crossed by a few front-to-back beams to make a
    grid. Narrower devices (Mac mini) get guide rails on the
    floor so they sit centred; shallower devices (the switch) get low stop
    nubs behind them. The Pi tray carries two bare Raspberry Pi 5 boards on
    pegged standoffs instead: SD slots at the front, Ethernet and USB at the
    rear, power edges facing each other across a centre channel. A power
    tray at the bottom holds the strip and the bricks.

    Every tray prints floor-down with no supports. Footprint ~175 x 159 mm.

Usage:
    python rack.py tray_dgx_spark
    python rack.py tray_mac_mini
    python rack.py tray_pi_pair
    python rack.py tray_switch
    python rack.py tray_power
    python rack.py cap
    python rack.py stack            # assembled preview, not for printing
    python rack.py tray_dgx_spark --floor-rib-height 5
"""

from __future__ import annotations

import functools
import math
import sys
from pathlib import Path
from typing import List, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import cadquery as cq  # noqa: E402
from cad.cli import load_config, run  # noqa: E402
from cad.geometry import on_build_plate  # noqa: E402

CFG = load_config(__file__)

# "_name" entries are comments on the device below them, not devices.
DEVICES = {k: v for k, v in CFG["devices"].items() if not k.startswith("_")}
BAYS = CFG["bays"]
PI = CFG["pi"]

# Two Pi boards side by side, with the cable channel between them, present
# as one device so the tray machinery (width, pitch, gussets) applies as-is.
DEVICES["pi_pair"] = {
    "width": 2 * PI["board_width"] + PI["pair_gap"],
    "depth": PI["board_depth"],
    "height": PI["height"],
    "headroom": PI["headroom"],
}

DEPTH_SLACK = CFG["depth_slack"]
WALL = CFG["wall_thickness"]
FLOOR = CFG["floor_thickness"]
SKIRT_W = CFG["wall_skirt_width"]
SIDE_CLEARANCE = CFG["side_clearance"]

LIP_HEIGHT = CFG["lip_height"]
LIP_WIDTH = CFG["lip_width"]
LIP_CLEAR_H = CFG["lip_clearance_horizontal"]
LIP_CLEAR_V = CFG["lip_clearance_vertical"]
LIP_CHAMFER = CFG["lip_chamfer"]
STACK_PROFILE = CFG["stack_profile"]
ROOF_ANGLE = CFG["notch_roof_angle"]
COUPON_LEN = CFG["coupon_length"]
COUPON_BASE = CFG["coupon_base_height"]
KEY_LEN = CFG["stack_key_length"]
KEY_SETBACK = CFG["stack_key_setback"]
KEY_CLEAR = CFG["stack_key_clearance"]
KEY_RISE = CFG["stack_key_rise"]

VENT_SLOT = CFG["vent_slot_width"]
VENT_RIB = CFG["vent_rib_width"]
VENT_MARGIN = CFG["vent_margin"]

FLOOR_STYLE = CFG["floor_style"]
RIB_COUNT = CFG["floor_rib_count"]
RIB_H = CFG["floor_rib_height"]
RIB_W = CFG["floor_rib_width"]
RIB_END_INSET = CFG["floor_rib_end_inset"]
XBEAM_COUNT = CFG["floor_cross_beam_count"]
XBEAM_W = CFG["floor_cross_beam_width"]
SKIRT_H = CFG["wall_skirt_height"]

RAIL_T = CFG["guide_rail_thickness"]
RAIL_H = CFG["guide_rail_height"]
GUSSET_T = CFG["rear_gusset_thickness"]
GUSSET_REACH = CFG["rear_gusset_reach"]
STOP_LEN = CFG["device_rear_stop_length"]
STOP_T = CFG["device_rear_stop_thickness"]
STOP_H = CFG["device_rear_stop_height"]

# A guide rail this close to the wall is extended into it instead of leaving
# a useless sliver of a gap.
RAIL_MERGE_GAP = 2.0

LIP_H = CFG["front_lip_height"]
LIP_T = CFG["front_lip_thickness"]

NOTCH_R = CFG["front_notch_radius"]
CAP_TOP = CFG["cap_top_thickness"]

# Every tray shares one outer width and depth so any tray stacks on any other.
MAX_DEVICE_WIDTH = max(d["width"] for d in DEVICES.values())
MAX_DEVICE_DEPTH = max(d["depth"] for d in DEVICES.values())
# Deepest device sits between the rear gussets and the front lip, with slack.
TRAY_DEPTH = MAX_DEVICE_DEPTH + GUSSET_T + LIP_T + DEPTH_SLACK


# ---------------------------------------------------------------------------
# Derived dimensions
# ---------------------------------------------------------------------------

def tray_width(wall: float = WALL, side_clearance: float = SIDE_CLEARANCE) -> float:
    """Outer width of every tray (X)."""
    return MAX_DEVICE_WIDTH + 2 * side_clearance + 2 * wall


def bay_height(device: str) -> float:
    """Clear height inside a tray, rib top to the underside of the tray above."""
    return DEVICES[device]["height"] + DEVICES[device]["headroom"]


def device_lift(floor_style: str = FLOOR_STYLE, floor_rib_height: float = RIB_H) -> float:
    """How far above the floor top the device rests: on ribs (plate) or on the floor itself."""
    if floor_style not in ("plate", "beams"):
        raise ValueError(f"floor_style must be plate or beams, got {floor_style!r}")
    return floor_rib_height if floor_style == "plate" else 0.0


def tray_pitch(device: str, floor: float = FLOOR, floor_rib_height: float = RIB_H,
               floor_style: str = FLOOR_STYLE) -> float:
    """Vertical distance from one tray's base to the base of the tray above."""
    return floor + device_lift(floor_style, floor_rib_height) + bay_height(device)


# ---------------------------------------------------------------------------
# Geometry helpers
# ---------------------------------------------------------------------------

def _extrude_profile(points: List[Tuple[float, float]], depth: float) -> cq.Workplane:
    """
    Extrude a closed XZ profile along Y, centred on Y=0.

    cadquery's "XZ" plane has its normal pointing -Y, so a positive extrude
    runs toward -Y; translating by depth/2 recentres it.
    """
    body = cq.Workplane("XZ").polyline(points).close().extrude(depth)
    return body.translate((0, depth / 2, 0))


def _mirror_x(right: List[Tuple[float, float]]) -> List[Tuple[float, float]]:
    """Right-half profile (x >= 0, listed bottom to top) -> full closed outline."""
    left = [(-x, z) for x, z in reversed(right)]
    return right + left


def _vent_cuts(field_width: float, field_depth: float, thickness: float,
               slot_width: float, rib_width: float, across: bool = False) -> cq.Workplane:
    """
    Slots filling a centred field, as a cutter tool. Front-to-back by default;
    `across` turns them to run wall to wall (slots then step along Y).
    """
    run, step = (field_width, field_depth) if across else (field_depth, field_width)
    pitch = slot_width + rib_width
    count = int((step + rib_width) // pitch)
    if count < 1 or run <= slot_width:
        return None
    span = count * pitch - rib_width
    cs = [-span / 2 + slot_width / 2 + i * pitch for i in range(count)]
    pts = [(0, c) for c in cs] if across else [(c, 0) for c in cs]
    return (
        cq.Workplane("XY")
        .pushPoints(pts)
        .slot2D(run, slot_width, angle=0 if across else 90)
        .extrude(thickness)
    )


class Joint:
    """
    The stacking joint's cross-section numbers, shared by trays, cap and
    coupons so they can't disagree.

    Right-hand side only; callers mirror. `ledge_z` is where the tray above
    rests (the inner part of the wall top); the lip rises above it on the
    outer part of the wall, and the notch in the base of the tray above wraps
    that lip with clearance.
    """

    def __init__(self, half_w: float, wall: float, lip_height: float, lip_width: float,
                 clearance_h: float, clearance_v: float, chamfer: float,
                 profile: str, roof_angle: float):
        if profile not in ("rabbet", "wedge"):
            raise ValueError(f"stack_profile must be rabbet or wedge, got {profile!r}")
        self.half_w = half_w
        self.wall = wall
        self.inner_half = half_w - wall
        self.lip_h = lip_height
        self.lip_w = lip_width
        self.c_h = clearance_h
        self.c_v = clearance_v
        self.profile = profile
        self.notch_h = lip_height + clearance_v              # notch height at the outer face
        self.notch_x = half_w - lip_width - clearance_h      # notch's vertical face
        self.ch = min(chamfer, lip_width - 0.5, self.notch_h - 0.5)
        self.t = math.tan(math.radians(roof_angle)) if profile == "wedge" else 0.0
        if profile == "wedge":
            face = lip_height - lip_width * self.t
            if face < 1.5:
                raise ValueError(
                    f"wedge lip: lip_height {lip_height} minus lip_width {lip_width} x "
                    f"tan({roof_angle}) leaves a {face:.1f} mm inner face; need >= 1.5. "
                    "Lower the angle, narrow the lip, or raise the lip.")
            roof_in = self.notch_h - (lip_width + clearance_h) * self.t
            if roof_in < self.ch + 0.5:
                raise ValueError(
                    f"wedge notch: roof meets the notch face at {roof_in:.1f} mm, "
                    f"below the {self.ch} mm lead-in chamfer")

    # -- profile fragments (right half, listed bottom to top) --------------

    def notch_points(self) -> List[Tuple[float, float]]:
        """From the base's bottom edge up the notch to the outer face at notch_h."""
        pts = [(self.notch_x - self.ch, 0.0), (self.notch_x, self.ch)]
        if self.profile == "rabbet":
            pts += [(self.notch_x, self.notch_h), (self.half_w, self.notch_h)]
        else:
            roof_in = self.notch_h - (self.lip_w + self.c_h) * self.t
            pts += [(self.notch_x, roof_in), (self.half_w, self.notch_h)]
        return pts

    def lip_points(self, ledge_z: float) -> List[Tuple[float, float]]:
        """From the outer face at the lip top, over the lip, down to the ledge."""
        top_z = ledge_z + self.lip_h
        x_in = self.half_w - self.lip_w
        if self.profile == "rabbet":
            return [(self.half_w, top_z), (x_in + self.ch, top_z),
                    (x_in, top_z - self.ch), (x_in, ledge_z)]
        return [(self.half_w, top_z), (x_in, top_z - self.lip_w * self.t), (x_in, ledge_z)]

    # -- front-to-back lock ------------------------------------------------

    def _key_span(self, depth: float, key_length: float, key_setback: float) -> Tuple[float, float]:
        y_rear = depth / 2 - key_setback
        return y_rear - key_length, y_rear

    def keys(self, ledge_z: float, depth: float, key_length: float, key_setback: float,
             key_clearance: float, key_rise: float = 0.0, sides: str = "both") -> cq.Workplane:
        """
        One key per wall top near the rear: the lip continued inward across
        the wall. Rabbet: a block as tall as the lip, flush with it. Wedge: a
        block whose top is the lip's slope raised by key_rise, so it stands
        proud of the lip and the pocket's end walls have something to catch,
        while the pocket roof above it stays at the printable angle.
        """
        y0, y1 = self._key_span(depth, key_length, key_setback)
        x0 = self.inner_half + key_clearance
        if self.profile == "rabbet":
            top_z = ledge_z + self.lip_h
            pts = [(x0, ledge_z), (self.half_w, ledge_z), (self.half_w, top_z), (x0, top_z)]
        else:
            top_z = ledge_z + self.lip_h + key_rise
            x0 = max(x0, self.half_w - (self.lip_h + key_rise) / self.t)
            pts = [(x0, ledge_z), (self.half_w, ledge_z), (self.half_w, top_z)]
            z0 = top_z - (self.half_w - x0) * self.t
            if z0 > ledge_z + 0.01:
                pts.append((x0, z0))
        return self._extrude_sides(pts, y0, y1, sides)

    def pockets(self, depth: float, key_length: float, key_setback: float,
                key_clearance: float, key_rise: float = 0.0, sides: str = "both") -> cq.Workplane:
        """Cutter for the pockets in a base that receive the keys of the tray below."""
        y0, y1 = self._key_span(depth, key_length, key_setback)
        y0, y1 = y0 - key_clearance, y1 + key_clearance
        if self.profile == "rabbet":
            pts = [(self.inner_half, 0.0), (self.half_w, 0.0),
                   (self.half_w, self.notch_h), (self.inner_half, self.notch_h)]
        else:
            roof_out = self.notch_h + key_rise
            x0 = max(self.inner_half, self.half_w - roof_out / self.t)
            pts = [(x0, 0.0), (self.half_w, 0.0), (self.half_w, roof_out)]
            z0 = roof_out - (self.half_w - x0) * self.t
            if z0 > 0.01:
                pts.append((x0, z0))
        return self._extrude_sides(pts, y0, y1, sides)

    @staticmethod
    def _extrude_sides(pts: List[Tuple[float, float]], y0: float, y1: float,
                       sides: str) -> cq.Workplane:
        """Extrude an XZ polygon over y in [y0, y1], on the right side or both."""
        right = cq.Workplane("XZ").polyline(pts).close().extrude(y1 - y0).translate((0, y1, 0))
        if sides == "right":
            return right
        left = cq.Workplane("XZ").polyline([(-x, z) for x, z in pts]).close() \
            .extrude(y1 - y0).translate((0, y1, 0))
        return right.union(left)


# ---------------------------------------------------------------------------
# Build stages
# ---------------------------------------------------------------------------

def build_tray(
    device: str,
    tray_depth: float = TRAY_DEPTH,
    wall: float = WALL,
    floor: float = FLOOR,
    side_clearance: float = SIDE_CLEARANCE,
    lip_height: float = LIP_HEIGHT,
    lip_width: float = LIP_WIDTH,
    lip_clearance_horizontal: float = LIP_CLEAR_H,
    lip_clearance_vertical: float = LIP_CLEAR_V,
    lip_chamfer: float = LIP_CHAMFER,
    stack_profile: str = STACK_PROFILE,
    notch_roof_angle: float = ROOF_ANGLE,
    vent_slot_width: float = VENT_SLOT,
    vent_rib_width: float = VENT_RIB,
    vent_margin: float = VENT_MARGIN,
    floor_style: str = FLOOR_STYLE,
    floor_rib_count: int = RIB_COUNT,
    floor_rib_height: float = RIB_H,
    floor_rib_width: float = RIB_W,
    floor_rib_end_inset: float = RIB_END_INSET,
    floor_cross_beam_count: int = XBEAM_COUNT,
    floor_cross_beam_width: float = XBEAM_W,
    guide_rail_thickness: float = RAIL_T,
    guide_rail_height: float = RAIL_H,
    rear_gusset_thickness: float = GUSSET_T,
    rear_gusset_reach: float = GUSSET_REACH,
    device_rear_stop_length: float = STOP_LEN,
    device_rear_stop_thickness: float = STOP_T,
    device_rear_stop_height: float = STOP_H,
    front_lip_height: float = LIP_H,
    front_lip_thickness: float = LIP_T,
    front_notch_radius: float = NOTCH_R,
    stack_key_length: float = KEY_LEN,
    stack_key_setback: float = KEY_SETBACK,
    stack_key_clearance: float = KEY_CLEAR,
    stack_key_rise: float = KEY_RISE,
    wall_skirt_width: float = SKIRT_W,
    wall_skirt_height: float = SKIRT_H,
    with_guide_rails: bool = True,
    with_rear_stops: bool = True,
) -> cq.Workplane:
    """One bay: vented floor, side walls, rear gussets, front lip, nesting lip on top, notch below."""
    dev = DEVICES[device]
    width = tray_width(wall, side_clearance)
    half_w = width / 2
    inner_half = half_w - wall
    bay_h = bay_height(device)

    joint = Joint(half_w, wall, lip_height, lip_width, lip_clearance_horizontal,
                  lip_clearance_vertical, lip_chamfer, stack_profile, notch_roof_angle)
    notch_h = joint.notch_h
    if floor < notch_h:
        raise ValueError(
            f"floor_thickness {floor} is thinner than the base notch {notch_h}: "
            "the walls would hang off a strip instead of the floor plate")
    if 0 < dev["headroom"] < front_lip_height:
        raise ValueError(
            f"{device}: headroom {dev['headroom']} is less than front_lip_height "
            f"{front_lip_height}; the device could not lift over the lip")
    device_z = floor + device_lift(floor_style, floor_rib_height)   # where the device rests
    ledge_z = device_z + bay_h                              # inner wall top: next tray sits here
    top_z = ledge_z + lip_height                            # outer lip top

    profile = _mirror_x(
        joint.notch_points() + joint.lip_points(ledge_z)
        + [(inner_half, ledge_z), (inner_half, floor)]
    )
    body = _extrude_profile(profile, tray_depth)

    # Front-to-back lock: keys on the wall tops, pockets in the base.
    body = body.union(joint.keys(ledge_z, tray_depth, stack_key_length,
                                 stack_key_setback, stack_key_clearance, stack_key_rise))
    body = body.cut(joint.pockets(tray_depth, stack_key_length,
                                  stack_key_setback, stack_key_clearance, stack_key_rise))

    # Vents under the device footprint only. 'beams' turns them wall to wall so
    # the plate between slots spans the walls, then adds front-to-back cross
    # beams at full thickness so the floor is a grid.
    dev_half = dev["width"] / 2
    field_w = dev["width"] - 2 * vent_margin
    field_d = tray_depth - 2 * vent_margin
    vents = _vent_cuts(field_w, field_d, floor, vent_slot_width, vent_rib_width,
                       across=(floor_style == "beams"))
    if vents is not None:
        body = body.cut(vents)
        if floor_style == "beams" and floor_cross_beam_count > 0:
            n = floor_cross_beam_count
            xs = [-field_w / 2 + field_w * (i + 1) / (n + 1) for i in range(n)]
            cross = (
                cq.Workplane("XY")
                .pushPoints([(x, 0) for x in xs])
                .rect(floor_cross_beam_width, field_d)
                .extrude(floor)
            )
            body = body.union(cross)

    # Skirt along the inside base of each wall: widens the wall-to-floor joint
    # beyond the strip the notch leaves, and bridges the key pockets.
    if wall_skirt_width > 0:
        skirt = (
            cq.Workplane("XY")
            .pushPoints([(-(inner_half - wall_skirt_width / 2), 0),
                         (inner_half - wall_skirt_width / 2, 0)])
            .rect(wall_skirt_width, tray_depth)
            .extrude(wall_skirt_height)
            .translate((0, 0, floor))
        )
        body = body.union(skirt)

    # plate style: wall-to-wall ribs on top of the floor that the device sits on.
    if floor_style == "plate" and floor_rib_count > 0 and floor_rib_height > 0:
        if floor_rib_count == 1:
            ys = [0.0]
        else:
            first = -tray_depth / 2 + floor_rib_end_inset
            step = (tray_depth - 2 * floor_rib_end_inset) / (floor_rib_count - 1)
            ys = [first + i * step for i in range(floor_rib_count)]
        ribs = (
            cq.Workplane("XY")
            .pushPoints([(0, y) for y in ys])
            .rect(2 * inner_half, floor_rib_width)
            .extrude(floor_rib_height)
            .translate((0, 0, floor))
        )
        body = body.union(ribs)

    # Guide rails when the device is narrower than the bay. They rise from the
    # floor and stand guide_rail_height above the rib tops. A rail that would
    # nearly touch the wall is extended into it (a thickened wall base).
    rail_inner = dev_half + side_clearance
    rail_outer = rail_inner + guide_rail_thickness
    if with_guide_rails and rail_inner < inner_half - 0.5:
        if rail_outer > inner_half - RAIL_MERGE_GAP:
            rail_outer = inner_half
        rail_x = (rail_inner + rail_outer) / 2
        for sign in (-1, 1):
            rail = (
                cq.Workplane("XY")
                .center(sign * rail_x, 0)
                .rect(rail_outer - rail_inner, tray_depth)
                .extrude(device_z + guide_rail_height)
            )
            body = body.union(rail)

    # Rear stop nubs for a device shallower than the tray: low blocks at its
    # rear corners, rising from the floor so they stay attached over vents.
    device_rear = -tray_depth / 2 + front_lip_thickness + DEPTH_SLACK + dev["depth"]
    stop_rear = device_rear + device_rear_stop_thickness
    if with_rear_stops and stop_rear < tray_depth / 2 - rear_gusset_thickness - 0.5:
        stop_len = min(device_rear_stop_length, rail_inner)
        for sign in (-1, 1):
            nub = (
                cq.Workplane("XY")
                .center(sign * (rail_inner - stop_len / 2), (device_rear + stop_rear) / 2)
                .rect(stop_len, device_rear_stop_thickness)
                .extrude(device_z + device_rear_stop_height)
            )
            body = body.union(nub)

    # Rear gussets: full-height right triangles in the rear band, tying each
    # wall to the floor. Their floor leg reaches past the device edge so they
    # also catch the device's rear corners; the middle stays open for cables.
    gusset_w = (inner_half - rail_inner) + rear_gusset_reach
    for sign in (-1, 1):
        x_wall = sign * inner_half
        x_tip = sign * (inner_half - gusset_w)
        gusset = (
            cq.Workplane("XZ")
            .polyline([(x_wall, floor), (x_tip, floor), (x_wall, ledge_z)])
            .close()
            .extrude(rear_gusset_thickness)
            .translate((0, tray_depth / 2, 0))
        )
        body = body.union(gusset)

    # Front lip: a low bar across the front edge. The rear face is vertical to
    # hold the device; the top front edge is chamfered so a lifted device
    # rides over it easily.
    if front_lip_height > 0:
        y_front = -tray_depth / 2
        lip_top = device_z + front_lip_height
        chamfer = min(front_lip_height, front_lip_thickness - 1.0)
        lip = (
            cq.Workplane("YZ")
            .polyline([
                (y_front, floor),
                (y_front + front_lip_thickness, floor),
                (y_front + front_lip_thickness, lip_top),
                (y_front + chamfer, lip_top),
                (y_front, lip_top - chamfer),
            ])
            .close()
            .extrude(2 * inner_half)
            .translate((-inner_half, 0, 0))
        )
        body = body.union(lip)

    # Finger notch through the front lip and floor edge, to lift the device.
    if front_notch_radius > 0:
        notch = (
            cq.Workplane("XY")
            .center(0, -tray_depth / 2)
            .circle(front_notch_radius)
            .extrude(device_z + front_lip_height + 1.0)
        )
        body = body.cut(notch)

    return on_build_plate(body)


# partial() keeps build_tray's signature visible to run(), which only passes a
# builder the flags it declares.
tray_dgx_spark = functools.partial(build_tray, "dgx_spark")
tray_mac_mini = functools.partial(build_tray, "mac_mini")
tray_switch = functools.partial(build_tray, "switch")
tray_power = functools.partial(build_tray, "power")


def tray_pi_pair(
    tray_depth: float = TRAY_DEPTH,
    wall: float = WALL,
    floor: float = FLOOR,
    side_clearance: float = SIDE_CLEARANCE,
    floor_rib_height: float = RIB_H,
    floor_style: str = FLOOR_STYLE,
    pi_standoff_diameter: float = PI["standoff_diameter"],
    pi_standoff_height: float = PI["standoff_height"],
    pi_peg_diameter: float = PI["peg_diameter"],
    pi_peg_height: float = PI["peg_height"],
    pi_rear_screw_hole_diameter: float = PI["rear_screw_hole_diameter"],
    pi_screw_clearance_diameter: float = PI["screw_clearance_diameter"],
    pi_screw_head_diameter: float = PI["screw_head_diameter"],
    pi_screw_head_depth: float = PI["screw_head_depth"],
) -> cq.Workplane:
    """
    Tray for two bare Pi boards on standoffs.

    No guide rails or rear stop nubs (the standoffs locate the boards) and no
    front lip (it would sit level with the SD card slots). Standoffs rise from the tray
    bottom so they stay solid where they land over a vent slot.

    Mount modes (config `pi.mount`):
      screws — every standoff is drilled through, with a counterbore under
               the tray, so an M2.5 screw from below passes through the
               board into the female spacer of a HAT (the M.2 HAT+ case).
      pegs   — front standoffs carry push-fit pegs, rear ones a hole for a
               self-tapping screw from above (bare board, no HAT).
    """
    body = build_tray(
        "pi_pair", tray_depth=tray_depth, wall=wall, floor=floor,
        side_clearance=side_clearance, floor_rib_height=floor_rib_height,
        floor_style=floor_style, front_lip_height=0.0, front_notch_radius=0.0,
        with_guide_rails=False, with_rear_stops=False,
    )

    board_cx = PI["pair_gap"] / 2 + PI["board_width"] / 2
    board_front = -tray_depth / 2 + PI["front_setback"]
    hole_dx = PI["hole_span_width"] / 2
    y_front = board_front + PI["hole_inset"]
    y_rear = y_front + PI["hole_span_depth"]
    standoff_top = floor + pi_standoff_height

    front_pts, rear_pts = [], []
    for side in (-1, 1):
        for dx in (-hole_dx, hole_dx):
            x = side * board_cx + dx
            front_pts.append((x, y_front))
            rear_pts.append((x, y_rear))
    all_pts = front_pts + rear_pts

    # A standoff can land inside a vent slot, so each one stands on a foot
    # wide enough to reach the vent ribs on both sides of any slot.
    foot_diameter = VENT_SLOT + VENT_RIB + 2.0
    feet = (
        cq.Workplane("XY")
        .pushPoints(all_pts)
        .circle(foot_diameter / 2)
        .extrude(floor)
    )
    standoffs = (
        cq.Workplane("XY")
        .pushPoints(all_pts)
        .circle(pi_standoff_diameter / 2)
        .extrude(standoff_top)
    )
    body = body.union(feet).union(standoffs)

    if PI["mount"] == "screws":
        through = (
            cq.Workplane("XY")
            .pushPoints(all_pts)
            .circle(pi_screw_clearance_diameter / 2)
            .extrude(standoff_top)
        )
        heads = (
            cq.Workplane("XY")
            .pushPoints(all_pts)
            .circle(pi_screw_head_diameter / 2)
            .extrude(pi_screw_head_depth)
        )
        return on_build_plate(body.cut(through).cut(heads))
    if PI["mount"] != "pegs":
        raise ValueError(f"pi.mount must be 'screws' or 'pegs', got {PI['mount']!r}")

    peg_pts = all_pts if pi_rear_screw_hole_diameter <= 0 else front_pts
    pegs = (
        cq.Workplane("XY", origin=(0, 0, standoff_top))
        .pushPoints(peg_pts)
        .circle(pi_peg_diameter / 2)
        .extrude(pi_peg_height)
        .faces(">Z").chamfer(min(0.4, pi_peg_diameter / 4))
    )
    body = body.union(pegs)

    if pi_rear_screw_hole_diameter > 0:
        holes = (
            cq.Workplane("XY", origin=(0, 0, standoff_top))
            .pushPoints(rear_pts)
            .circle(pi_rear_screw_hole_diameter / 2)
            .extrude(-(pi_standoff_height + floor - 1.0))
        )
        body = body.cut(holes)

    return on_build_plate(body)


def cap(
    tray_depth: float = TRAY_DEPTH,
    wall: float = WALL,
    side_clearance: float = SIDE_CLEARANCE,
    lip_height: float = LIP_HEIGHT,
    lip_width: float = LIP_WIDTH,
    lip_clearance_horizontal: float = LIP_CLEAR_H,
    lip_clearance_vertical: float = LIP_CLEAR_V,
    lip_chamfer: float = LIP_CHAMFER,
    stack_profile: str = STACK_PROFILE,
    notch_roof_angle: float = ROOF_ANGLE,
    vent_slot_width: float = VENT_SLOT,
    vent_rib_width: float = VENT_RIB,
    vent_margin: float = VENT_MARGIN,
    cap_top_thickness: float = CAP_TOP,
    stack_key_length: float = KEY_LEN,
    stack_key_setback: float = KEY_SETBACK,
    stack_key_clearance: float = KEY_CLEAR,
    stack_key_rise: float = KEY_RISE,
) -> cq.Workplane:
    """Flat vented plate that nests into the lips of the topmost tray."""
    width = tray_width(wall, side_clearance)
    half_w = width / 2
    joint = Joint(half_w, wall, lip_height, lip_width, lip_clearance_horizontal,
                  lip_clearance_vertical, lip_chamfer, stack_profile, notch_roof_angle)
    thickness = joint.notch_h + (stack_key_rise if stack_profile == "wedge" else 0.0) + cap_top_thickness

    profile = _mirror_x(joint.notch_points() + [(half_w, thickness)])
    body = _extrude_profile(profile, tray_depth)
    body = body.cut(joint.pockets(tray_depth, stack_key_length,
                                  stack_key_setback, stack_key_clearance, stack_key_rise))

    vents = _vent_cuts(
        field_width=width - 2 * wall - 2 * vent_margin,
        field_depth=tray_depth - 2 * vent_margin,
        thickness=thickness,
        slot_width=vent_slot_width,
        rib_width=vent_rib_width,
    )
    if vents is not None:
        body = body.cut(vents)
    return on_build_plate(body)


def _coupon_joint(wall, side_clearance, lip_height, lip_width, lip_clearance_horizontal,
                  lip_clearance_vertical, lip_chamfer, stack_profile, notch_roof_angle) -> Joint:
    half_w = tray_width(wall, side_clearance) / 2
    return Joint(half_w, wall, lip_height, lip_width, lip_clearance_horizontal,
                 lip_clearance_vertical, lip_chamfer, stack_profile, notch_roof_angle)


def coupon_lower(
    wall: float = WALL,
    side_clearance: float = SIDE_CLEARANCE,
    lip_height: float = LIP_HEIGHT,
    lip_width: float = LIP_WIDTH,
    lip_clearance_horizontal: float = LIP_CLEAR_H,
    lip_clearance_vertical: float = LIP_CLEAR_V,
    lip_chamfer: float = LIP_CHAMFER,
    stack_profile: str = STACK_PROFILE,
    notch_roof_angle: float = ROOF_ANGLE,
    stack_key_length: float = KEY_LEN,
    stack_key_setback: float = KEY_SETBACK,
    stack_key_clearance: float = KEY_CLEAR,
    stack_key_rise: float = KEY_RISE,
    coupon_length: float = COUPON_LEN,
    coupon_base_height: float = COUPON_BASE,
) -> cq.Workplane:
    """
    Joint test piece, lower half: a stub of the right wall's top with the lip
    and the key, on a short base. Stack coupon_upper on it.
    """
    j = _coupon_joint(wall, side_clearance, lip_height, lip_width, lip_clearance_horizontal,
                      lip_clearance_vertical, lip_chamfer, stack_profile, notch_roof_angle)
    ledge_z = coupon_base_height
    pts = [(j.inner_half, 0.0), (j.half_w, 0.0)] + j.lip_points(ledge_z) + [(j.inner_half, ledge_z)]
    body = _extrude_profile(pts, coupon_length)
    body = body.union(j.keys(ledge_z, coupon_length, stack_key_length,
                             stack_key_setback, stack_key_clearance, stack_key_rise, sides="right"))
    return on_build_plate(body.translate((-j.inner_half, 0, 0)))


def coupon_upper(
    wall: float = WALL,
    side_clearance: float = SIDE_CLEARANCE,
    lip_height: float = LIP_HEIGHT,
    lip_width: float = LIP_WIDTH,
    lip_clearance_horizontal: float = LIP_CLEAR_H,
    lip_clearance_vertical: float = LIP_CLEAR_V,
    lip_chamfer: float = LIP_CHAMFER,
    stack_profile: str = STACK_PROFILE,
    notch_roof_angle: float = ROOF_ANGLE,
    stack_key_length: float = KEY_LEN,
    stack_key_setback: float = KEY_SETBACK,
    stack_key_clearance: float = KEY_CLEAR,
    stack_key_rise: float = KEY_RISE,
    coupon_length: float = COUPON_LEN,
    coupon_base_height: float = COUPON_BASE,
) -> cq.Workplane:
    """
    Joint test piece, upper half: a stub of the right wall's base with the
    notch and the pocket, plus a strip of floor to rest on the ledge. Prints
    base-down exactly as a tray does, so it shows what the tray's joint will
    look like.
    """
    j = _coupon_joint(wall, side_clearance, lip_height, lip_width, lip_clearance_horizontal,
                      lip_clearance_vertical, lip_chamfer, stack_profile, notch_roof_angle)
    flange = 10.0
    rise = stack_key_rise if stack_profile == "wedge" else 0.0
    top = j.notch_h + rise + coupon_base_height
    pts = [(j.inner_half - flange, 0.0)] + j.notch_points() + [(j.half_w, top), (j.inner_half - flange, top)]
    body = _extrude_profile(pts, coupon_length)
    body = body.cut(j.pockets(coupon_length, stack_key_length, stack_key_setback,
                              stack_key_clearance, stack_key_rise, sides="right"))
    return on_build_plate(body.translate((-j.inner_half, 0, 0)))


def stack(floor: float = FLOOR, floor_rib_height: float = RIB_H,
          floor_style: str = FLOOR_STYLE) -> cq.Workplane:
    """Assembled preview of every bay plus the cap. Not a print file."""
    body = None
    z = 0.0
    for device in BAYS:
        if device == "pi_pair":
            tray = tray_pi_pair(floor=floor, floor_rib_height=floor_rib_height,
                                floor_style=floor_style)
        else:
            tray = build_tray(device, floor=floor, floor_rib_height=floor_rib_height,
                              floor_style=floor_style)
        tray = tray.translate((0, 0, z))
        body = tray if body is None else body.union(tray)
        z += tray_pitch(device, floor, floor_rib_height, floor_style)
    return body.union(cap().translate((0, 0, z)))


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

STAGES = {
    "tray_dgx_spark": tray_dgx_spark,
    "tray_mac_mini": tray_mac_mini,
    "tray_pi_pair": tray_pi_pair,
    "tray_switch": tray_switch,
    "tray_power": tray_power,
    "cap": cap,
    "coupon_lower": coupon_lower,
    "coupon_upper": coupon_upper,
    "stack": stack,
}

PARAMS = {
    "tray_depth": (TRAY_DEPTH, "Front-to-back length of every tray (derived from the deepest device)"),
    "wall": (WALL, "Side wall thickness"),
    "floor": (FLOOR, "Floor plate thickness"),
    "side_clearance": (SIDE_CLEARANCE, "Gap each side between device and wall/rail"),
    "lip_height": (LIP_HEIGHT, "Height of the nesting lip on the wall tops"),
    "lip_width": (LIP_WIDTH, "Width of the nesting lip (outer part of the wall)"),
    "lip_clearance_horizontal": (LIP_CLEAR_H, "Side gap between lip and notch"),
    "lip_clearance_vertical": (LIP_CLEAR_V, "Gap above the lip inside the notch"),
    "lip_chamfer": (LIP_CHAMFER, "Lead-in chamfer on the notch bottom edge (and rabbet lip top edge)"),
    "stack_profile": (STACK_PROFILE, "Joint cross-section: rabbet or wedge", str),
    "notch_roof_angle": (ROOF_ANGLE, "wedge: slope of the lip top and notch roof, degrees from horizontal"),
    "coupon_length": (COUPON_LEN, "Length of the joint test coupons"),
    "coupon_base_height": (COUPON_BASE, "Height of the coupons' bases below the joint"),
    "vent_slot_width": (VENT_SLOT, "Width of each floor vent slot"),
    "vent_rib_width": (VENT_RIB, "Rib between vent slots"),
    "vent_margin": (VENT_MARGIN, "Solid border around the vent field"),
    "floor_style": (FLOOR_STYLE, "Floor construction: beams or plate", str),
    "floor_cross_beam_count": (XBEAM_COUNT, "beams: number of front-to-back cross beams", int),
    "floor_cross_beam_width": (XBEAM_W, "beams: width of each cross beam"),
    "wall_skirt_height": (SKIRT_H, "Height of the wall skirt above the floor top"),
    "floor_rib_count": (RIB_COUNT, "plate: number of wall-to-wall ribs on the floor", int),
    "floor_rib_height": (RIB_H, "Height of the floor ribs (device sits on top)"),
    "floor_rib_width": (RIB_W, "Front-to-back width of each floor rib"),
    "floor_rib_end_inset": (RIB_END_INSET, "Outermost rib centre distance from the tray ends"),
    "guide_rail_thickness": (RAIL_T, "Guide rail thickness for narrow devices"),
    "guide_rail_height": (RAIL_H, "Guide rail height above the rib tops"),
    "rear_gusset_thickness": (GUSSET_T, "Front-to-back thickness of the rear gussets"),
    "rear_gusset_reach": (GUSSET_REACH, "How far the gusset floor leg extends past the device edge"),
    "device_rear_stop_length": (STOP_LEN, "Length of each rear stop nub behind a shallow device"),
    "device_rear_stop_thickness": (STOP_T, "Front-to-back thickness of the rear stop nubs"),
    "device_rear_stop_height": (STOP_H, "Rear stop nub height above the rib tops"),
    "front_lip_height": (LIP_H, "Front lip height above the rib tops (0 = none)"),
    "front_lip_thickness": (LIP_T, "Front-to-back thickness of the front lip"),
    "stack_key_length": (KEY_LEN, "Length of the front-to-back locking keys on the wall tops"),
    "stack_key_setback": (KEY_SETBACK, "Key distance from the rear edge"),
    "stack_key_clearance": (KEY_CLEAR, "Gap around each key inside its pocket"),
    "stack_key_rise": (KEY_RISE, "wedge: how far the key's top stands above the lip's top"),
    "wall_skirt_width": (SKIRT_W, "Width of the strip along the inside base of each wall"),
    "pi_standoff_diameter": (PI["standoff_diameter"], "Pi standoff diameter"),
    "pi_standoff_height": (PI["standoff_height"], "Pi board underside above the floor top"),
    "pi_peg_diameter": (PI["peg_diameter"], "Push-fit peg diameter for the Pi mounting holes"),
    "pi_peg_height": (PI["peg_height"], "Peg height above the standoff top"),
    "pi_rear_screw_hole_diameter": (PI["rear_screw_hole_diameter"], "Rear standoff screw hole (0 = pegs instead)"),
    "front_notch_radius": (NOTCH_R, "Finger notch radius in the front floor edge"),
    "cap_top_thickness": (CAP_TOP, "Cap thickness above its notch"),
}

if __name__ == "__main__":
    run(__file__, STAGES, PARAMS)
