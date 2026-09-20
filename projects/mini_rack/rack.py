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
    over the lip and slide it in or out. The device rests on wall-to-wall ribs
    on top of the floor, which stiffen the floor and leave an air gap under a
    flat-bottomed box. Narrower devices (Mac mini) get guide rails on the
    floor so they sit centred.

    Every tray prints floor-down with no supports. Footprint ~165 x 159 mm.

Usage:
    python rack.py tray_dgx_spark
    python rack.py tray_mac_mini
    python rack.py cap
    python rack.py stack            # assembled preview, not for printing
    python rack.py tray_dgx_spark --headroom 10
"""

from __future__ import annotations

import functools
import sys
from pathlib import Path
from typing import List, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import cadquery as cq  # noqa: E402
from cad.cli import load_config, run  # noqa: E402
from cad.geometry import on_build_plate  # noqa: E402

CFG = load_config(__file__)

DEVICES = CFG["devices"]
BAYS = CFG["bays"]

DEPTH_SLACK = CFG["depth_slack"]
WALL = CFG["wall_thickness"]
FLOOR = CFG["floor_thickness"]
SIDE_CLEARANCE = CFG["side_clearance"]
HEADROOM = CFG["headroom"]

LIP_HEIGHT = CFG["lip_height"]
LIP_WIDTH = CFG["lip_width"]
LIP_CLEAR_H = CFG["lip_clearance_horizontal"]
LIP_CLEAR_V = CFG["lip_clearance_vertical"]

VENT_SLOT = CFG["vent_slot_width"]
VENT_RIB = CFG["vent_rib_width"]
VENT_MARGIN = CFG["vent_margin"]

RIB_COUNT = CFG["floor_rib_count"]
RIB_H = CFG["floor_rib_height"]
RIB_W = CFG["floor_rib_width"]
RIB_END_INSET = CFG["floor_rib_end_inset"]

RAIL_T = CFG["guide_rail_thickness"]
RAIL_H = CFG["guide_rail_height"]
GUSSET_T = CFG["rear_gusset_thickness"]
GUSSET_REACH = CFG["rear_gusset_reach"]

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


def bay_height(device: str, headroom: float = HEADROOM) -> float:
    """Clear height inside a tray, rib top to the underside of the tray above."""
    return DEVICES[device]["height"] + headroom


def tray_pitch(device: str, floor: float = FLOOR, floor_rib_height: float = RIB_H,
               headroom: float = HEADROOM) -> float:
    """Vertical distance from one tray's base to the base of the tray above."""
    return floor + floor_rib_height + bay_height(device, headroom)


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
               slot_width: float, rib_width: float) -> cq.Workplane:
    """Front-to-back slots filling a centred field, as a cutter tool."""
    pitch = slot_width + rib_width
    count = int((field_width + rib_width) // pitch)
    if count < 1 or field_depth <= slot_width:
        return None
    span = count * pitch - rib_width
    xs = [-span / 2 + slot_width / 2 + i * pitch for i in range(count)]
    return (
        cq.Workplane("XY")
        .pushPoints([(x, 0) for x in xs])
        .slot2D(field_depth, slot_width, angle=90)
        .extrude(thickness)
    )


# ---------------------------------------------------------------------------
# Build stages
# ---------------------------------------------------------------------------

def build_tray(
    device: str,
    tray_depth: float = TRAY_DEPTH,
    wall: float = WALL,
    floor: float = FLOOR,
    side_clearance: float = SIDE_CLEARANCE,
    headroom: float = HEADROOM,
    lip_height: float = LIP_HEIGHT,
    lip_width: float = LIP_WIDTH,
    lip_clearance_horizontal: float = LIP_CLEAR_H,
    lip_clearance_vertical: float = LIP_CLEAR_V,
    vent_slot_width: float = VENT_SLOT,
    vent_rib_width: float = VENT_RIB,
    vent_margin: float = VENT_MARGIN,
    floor_rib_count: int = RIB_COUNT,
    floor_rib_height: float = RIB_H,
    floor_rib_width: float = RIB_W,
    floor_rib_end_inset: float = RIB_END_INSET,
    guide_rail_thickness: float = RAIL_T,
    guide_rail_height: float = RAIL_H,
    rear_gusset_thickness: float = GUSSET_T,
    rear_gusset_reach: float = GUSSET_REACH,
    front_lip_height: float = LIP_H,
    front_lip_thickness: float = LIP_T,
    front_notch_radius: float = NOTCH_R,
) -> cq.Workplane:
    """One bay: vented ribbed floor, side walls, rear gussets, front lip, nesting lip on top, notch below."""
    dev = DEVICES[device]
    width = tray_width(wall, side_clearance)
    half_w = width / 2
    inner_half = half_w - wall
    bay_h = bay_height(device, headroom)

    notch_h = lip_height + lip_clearance_vertical          # notch around the base
    notch_x = half_w - lip_width - lip_clearance_horizontal
    device_z = floor + floor_rib_height                     # the device rests on the rib tops
    ledge_z = device_z + bay_h                              # inner wall top: next tray sits here
    top_z = ledge_z + lip_height                            # outer lip top

    profile = _mirror_x([
        (notch_x, 0),
        (notch_x, notch_h),
        (half_w, notch_h),
        (half_w, top_z),
        (half_w - lip_width, top_z),
        (half_w - lip_width, ledge_z),
        (inner_half, ledge_z),
        (inner_half, floor),
    ])
    body = _extrude_profile(profile, tray_depth)

    # Vents under the device footprint only.
    dev_half = dev["width"] / 2
    vents = _vent_cuts(
        field_width=dev["width"] - 2 * vent_margin,
        field_depth=tray_depth - 2 * vent_margin,
        thickness=floor,
        slot_width=vent_slot_width,
        rib_width=vent_rib_width,
    )
    if vents is not None:
        body = body.cut(vents)

    # Wall-to-wall ribs on top of the floor. The device sits on these, so the
    # floor works as a T-beam across the span instead of a ladder of vent bars.
    if floor_rib_count > 0 and floor_rib_height > 0:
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
    # floor and stand guide_rail_height above the rib tops.
    rail_inner = dev_half + side_clearance
    rail_outer = rail_inner + guide_rail_thickness
    if rail_outer <= inner_half - 0.5:
        rail_x = (rail_inner + rail_outer) / 2
        for sign in (-1, 1):
            rail = (
                cq.Workplane("XY")
                .center(sign * rail_x, 0)
                .rect(guide_rail_thickness, tray_depth)
                .extrude(floor_rib_height + guide_rail_height)
                .translate((0, 0, floor))
            )
            body = body.union(rail)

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


def cap(
    tray_depth: float = TRAY_DEPTH,
    wall: float = WALL,
    side_clearance: float = SIDE_CLEARANCE,
    lip_height: float = LIP_HEIGHT,
    lip_width: float = LIP_WIDTH,
    lip_clearance_horizontal: float = LIP_CLEAR_H,
    lip_clearance_vertical: float = LIP_CLEAR_V,
    vent_slot_width: float = VENT_SLOT,
    vent_rib_width: float = VENT_RIB,
    vent_margin: float = VENT_MARGIN,
    cap_top_thickness: float = CAP_TOP,
) -> cq.Workplane:
    """Flat vented plate that nests into the lips of the topmost tray."""
    width = tray_width(wall, side_clearance)
    half_w = width / 2
    notch_h = lip_height + lip_clearance_vertical
    notch_x = half_w - lip_width - lip_clearance_horizontal
    thickness = notch_h + cap_top_thickness

    profile = _mirror_x([
        (notch_x, 0),
        (notch_x, notch_h),
        (half_w, notch_h),
        (half_w, thickness),
    ])
    body = _extrude_profile(profile, tray_depth)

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


def stack(floor: float = FLOOR, floor_rib_height: float = RIB_H,
          headroom: float = HEADROOM) -> cq.Workplane:
    """Assembled preview of every bay plus the cap. Not a print file."""
    body = None
    z = 0.0
    for device in BAYS:
        tray = build_tray(device, floor=floor, floor_rib_height=floor_rib_height,
                          headroom=headroom).translate((0, 0, z))
        body = tray if body is None else body.union(tray)
        z += tray_pitch(device, floor, floor_rib_height, headroom)
    return body.union(cap().translate((0, 0, z)))


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

STAGES = {
    "tray_dgx_spark": tray_dgx_spark,
    "tray_mac_mini": tray_mac_mini,
    "cap": cap,
    "stack": stack,
}

PARAMS = {
    "tray_depth": (TRAY_DEPTH, "Front-to-back length of every tray (derived from the deepest device)"),
    "wall": (WALL, "Side wall thickness"),
    "floor": (FLOOR, "Floor plate thickness"),
    "side_clearance": (SIDE_CLEARANCE, "Gap each side between device and wall/rail"),
    "headroom": (HEADROOM, "Air gap above a device"),
    "lip_height": (LIP_HEIGHT, "Height of the nesting lip on the wall tops"),
    "lip_width": (LIP_WIDTH, "Width of the nesting lip (outer part of the wall)"),
    "lip_clearance_horizontal": (LIP_CLEAR_H, "Side gap between lip and notch"),
    "lip_clearance_vertical": (LIP_CLEAR_V, "Gap above the lip inside the notch"),
    "vent_slot_width": (VENT_SLOT, "Width of each floor vent slot"),
    "vent_rib_width": (VENT_RIB, "Rib between vent slots"),
    "vent_margin": (VENT_MARGIN, "Solid border around the vent field"),
    "floor_rib_count": (RIB_COUNT, "Number of wall-to-wall ribs on the floor", int),
    "floor_rib_height": (RIB_H, "Height of the floor ribs (device sits on top)"),
    "floor_rib_width": (RIB_W, "Front-to-back width of each floor rib"),
    "floor_rib_end_inset": (RIB_END_INSET, "Outermost rib centre distance from the tray ends"),
    "guide_rail_thickness": (RAIL_T, "Guide rail thickness for narrow devices"),
    "guide_rail_height": (RAIL_H, "Guide rail height above the rib tops"),
    "rear_gusset_thickness": (GUSSET_T, "Front-to-back thickness of the rear gussets"),
    "rear_gusset_reach": (GUSSET_REACH, "How far the gusset floor leg extends past the device edge"),
    "front_lip_height": (LIP_H, "Front lip height above the rib tops (0 = none)"),
    "front_lip_thickness": (LIP_T, "Front-to-back thickness of the front lip"),
    "front_notch_radius": (NOTCH_R, "Finger notch radius in the front floor edge"),
    "cap_top_thickness": (CAP_TOP, "Cap thickness above its notch"),
}

if __name__ == "__main__":
    run(__file__, STAGES, PARAMS)
