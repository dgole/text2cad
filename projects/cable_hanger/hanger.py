#!/usr/bin/env python3
"""
Cable Hanger — wall-mounted keyhole bar

Description:
    An L bracket stuck to a wall or bench edge with adhesive strips. The
    shelf has a row of keyhole slots open to the front edge: push a cable
    in from the front, let go, and it hangs from its plug resting on top
    of the shelf. Two keyhole sizes — small for USB, large for Ethernet
    and HDMI — repeat along the bar.

    Geometry is built in the PRINT orientation: the keyhole face is on the
    bed (Z=0), the mounting plate rises along the back edge (Y=0), and
    triangular gusset ribs stand in every web between keyholes. Flip it
    over to mount: plate below the shelf, ribs underneath, plugs on top.
    Layers then run along the shelf, the direction the cable load pulls.

Usage:
    python hanger.py coupon     # short section, four keyholes, two slot widths per size
    python hanger.py bar        # the full-length bar
"""

from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import List, Sequence, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import cadquery as cq  # noqa: E402
from cad.cli import load_config, run  # noqa: E402
from cad.geometry import safe_fillet_radius  # noqa: E402

CFG = load_config(__file__)

BAR_LENGTH = CFG["bar_length"]
SHELF_DEPTH = CFG["shelf_depth"]
SHELF_T = CFG["shelf_thickness"]
PLATE_H = CFG["plate_height"]
PLATE_T = CFG["plate_thickness"]
WEB = CFG["web"]
RIB_PERIODS = CFG["rib_wave_periods"]
RIB_H_MIN = CFG["rib_height_min"]
RIB_T_MAX = CFG["rib_thickness_max"]
RIB_T_MIN = CFG["rib_thickness_min"]
RIB_SETBACK = CFG["rib_setback"]
EDGE_FILLET = CFG["edge_fillet"]
BED_CHAMFER = CFG["bed_chamfer"]
SLOT_FLARE = CFG["slot_mouth_flare"]
HOLE_FROM_FRONT = CFG["hole_center_from_front"]
SIZES = {k: v for k, v in CFG["keyhole_sizes"].items() if not k.startswith("_")}
COUPON_KEYHOLES = [tuple(k) for k in CFG["coupon_keyholes"]]
BAR_PATTERN = CFG["bar_pattern"]

Keyhole = Tuple[float, float]  # (hole_diameter, slot_width)


# ---------------------------------------------------------------------------
# Checks — fail loudly when two config numbers disagree
# ---------------------------------------------------------------------------

def _check_keyhole(hole_d: float, slot_w: float) -> None:
    if slot_w >= hole_d:
        raise ValueError(
            f"slot_width {slot_w} must be narrower than hole_diameter {hole_d}"
        )
    free_depth = SHELF_DEPTH - PLATE_T
    back_edge = HOLE_FROM_FRONT + hole_d / 2
    if back_edge + WEB > free_depth:
        raise ValueError(
            f"keyhole d={hole_d} reaches {back_edge:.2f} from the front but the shelf "
            f"only has {free_depth:.2f} free depth minus a {WEB} web"
        )
    if HOLE_FROM_FRONT - hole_d / 2 < WEB + SLOT_FLARE:
        raise ValueError(
            f"keyhole d={hole_d} leaves less than a {WEB} web at the front edge once the "
            f"slot mouth flares {SLOT_FLARE}"
        )
    if slot_w + 2 * SLOT_FLARE > hole_d + 2 * WEB - RIB_T_MIN:
        raise ValueError(
            f"slot {slot_w} flared by {SLOT_FLARE} per side eats into the web beside a d={hole_d} keyhole"
        )


# The tallest rib reaches just under the plate's rounded far edge so its
# apex lands on flat plate.
RIB_H_MAX = PLATE_H - SHELF_T - EDGE_FILLET - 0.5

if RIB_H_MIN > RIB_H_MAX:
    raise ValueError(
        f"rib_height_min {RIB_H_MIN} exceeds the tallest rib the plate allows, {RIB_H_MAX:.2f}"
    )
if RIB_T_MIN > RIB_T_MAX:
    raise ValueError(f"rib_thickness_min {RIB_T_MIN} exceeds rib_thickness_max {RIB_T_MAX}")
if RIB_T_MAX > WEB:
    raise ValueError(f"rib_thickness_max {RIB_T_MAX} is wider than the web {WEB}")
if RIB_SETBACK < EDGE_FILLET:
    raise ValueError(
        f"rib_setback {RIB_SETBACK} is less than edge_fillet {EDGE_FILLET}: the rib would overhang the rounded front edge"
    )
if EDGE_FILLET + BED_CHAMFER >= SHELF_T:
    raise ValueError(
        f"edge_fillet {EDGE_FILLET} + bed_chamfer {BED_CHAMFER} leaves no flat on a {SHELF_T} shelf front edge"
    )


# ---------------------------------------------------------------------------
# Layout
# ---------------------------------------------------------------------------

def layout(keyholes: Sequence[Keyhole], web: float) -> List[float]:
    """X centres for a row of keyholes packed with `web` between them and at each end."""
    centers: List[float] = []
    x = web
    for hole_d, _ in keyholes:
        x += hole_d / 2
        centers.append(x)
        x += hole_d / 2 + web
    return centers


def row_length(keyholes: Sequence[Keyhole], web: float) -> float:
    return sum(d for d, _ in keyholes) + web * (len(keyholes) + 1)


def pattern_for_length(length: float, web: float) -> List[Keyhole]:
    """Repeat bar_pattern along `length` for as long as it fits."""
    keyholes: List[Keyhole] = []
    i = 0
    while True:
        size = SIZES[BAR_PATTERN[i % len(BAR_PATTERN)]]
        candidate = keyholes + [(size["hole_diameter"], size["slot_width"])]
        if row_length(candidate, web) > length:
            break
        keyholes = candidate
        i += 1
    # Trim so the row ends on the same size it starts with.
    while len(keyholes) > 1 and (i - 1) % len(BAR_PATTERN) != 0:
        keyholes.pop()
        i -= 1
    return keyholes


# ---------------------------------------------------------------------------
# Geometry
# ---------------------------------------------------------------------------

def build_hanger(
    keyholes: Sequence[Keyhole],
    length: float,
    web: float = WEB,
    shelf_depth: float = SHELF_DEPTH,
    shelf_thickness: float = SHELF_T,
    plate_height: float = PLATE_H,
    plate_thickness: float = PLATE_T,
    rib_wave_periods: int = RIB_PERIODS,
    rib_height_min: float = RIB_H_MIN,
    rib_thickness_max: float = RIB_T_MAX,
    rib_thickness_min: float = RIB_T_MIN,
    hole_center_from_front: float = HOLE_FROM_FRONT,
) -> cq.Workplane:
    for hole_d, slot_w in keyholes:
        _check_keyhole(hole_d, slot_w)

    centers = layout(keyholes, web)
    needed = row_length(keyholes, web)
    if needed > length + 1e-6:
        raise ValueError(f"{len(keyholes)} keyholes need {needed:.2f} but length is {length}")
    # Centre the row along the bar so both end margins match.
    shift = (length - needed) / 2
    centers = [c + shift for c in centers]

    # Shelf: keyhole face on the bed. Plate: rises along the back edge.
    shelf = cq.Workplane("XY").box(length, shelf_depth, shelf_thickness, centered=False)
    plate = cq.Workplane("XY").box(length, plate_thickness, plate_height, centered=False)
    body = shelf.union(plate)

    # Round the outer edges: the four vertical corners of the L, the plate's
    # far edge, and the shelf's front edge on the print-top side. Ribs are
    # added afterwards and stay sharp.
    corners = body.edges("|Z").filter(
        lambda e: e.Center().y < 0.01 or e.Center().y > shelf_depth - 0.01
    )
    body = corners.fillet(EDGE_FILLET)
    body = body.edges(">Z").fillet(safe_fillet_radius(EDGE_FILLET, plate_thickness))
    body = body.edges(">Y").edges(">Z").fillet(EDGE_FILLET)

    # Gusset ribs: one per web, including the two end margins. Triangle in
    # the YZ plane from the plate toward the front edge, all the same depth.
    # Height follows a cosine wave from the first rib to the last: full at
    # both ends and at every peak between (the centre, for two periods),
    # rib_height_min at the troughs. Thickness scales with height.
    depth = shelf_depth - plate_thickness - RIB_SETBACK
    edges = [0.0]
    for c, (hole_d, _) in zip(centers, keyholes):
        edges += [c - hole_d / 2, c + hole_d / 2]
    edges.append(length)
    ribs = list(zip(edges[0::2], edges[1::2]))
    n = len(ribs)
    mids = [(x0 + x1) / 2 for x0, x1 in ribs]
    span = mids[-1] - mids[0]
    for i, (x0, x1) in enumerate(ribs):
        u = (mids[i] - mids[0]) / span if span > 0 else 0.0
        wave = (1 + math.cos(2 * math.pi * rib_wave_periods * u)) / 2   # 1 at peaks, 0 at troughs
        height = rib_height_min + (RIB_H_MAX - rib_height_min) * wave
        thickness = rib_thickness_min + (rib_thickness_max - rib_thickness_min) * wave
        if i == 0:
            x1 = x0 + thickness
        elif i == n - 1:
            x0 = x1 - thickness
        else:
            x0, x1 = mids[i] - thickness / 2, mids[i] + thickness / 2
        tri = [
            (plate_thickness, shelf_thickness),
            (plate_thickness + depth, shelf_thickness),
            (plate_thickness, shelf_thickness + height),
        ]
        rib = (
            cq.Workplane("YZ", origin=(x0, 0, 0))
            .polyline(tri).close()
            .extrude(x1 - x0)
        )
        body = body.union(rib)

    # Keyholes: a through-hole plus a slot from its centre out past the front
    # edge, with the mouth flared at 45 deg as a lead-in.
    hole_y = shelf_depth - hole_center_from_front
    over = 1.0
    for c, (hole_d, slot_w) in zip(centers, keyholes):
        cutter = (
            cq.Workplane("XY", origin=(0, 0, -1))
            .center(c, hole_y).circle(hole_d / 2)
            .extrude(shelf_thickness + 2)
        )
        w = slot_w / 2
        f = SLOT_FLARE
        outline = [
            (c - w, hole_y),
            (c + w, hole_y),
            (c + w, shelf_depth - f),
            (c + w + f + over, shelf_depth + over),
            (c - w - f - over, shelf_depth + over),
            (c - w, shelf_depth - f),
        ]
        slot = (
            cq.Workplane("XY", origin=(0, 0, -1))
            .polyline(outline).close()
            .extrude(shelf_thickness + 2)
        )
        body = body.cut(cutter).cut(slot)

    # Chamfer every edge of the keyhole face: outline, keyhole rims and slot
    # mouths. It sits on the bed, where a fillet would print as an overhang.
    body = body.faces("<Z").edges().chamfer(BED_CHAMFER)

    assert len(body.solids().vals()) == 1, "hanger is not a single solid"
    assert body.val().isValid(), "hanger solid is invalid"
    return body


def coupon(web: float = WEB) -> cq.Workplane:
    """
    Short section with the coupon keyholes: two slot widths per size. Its five
    ribs sample the wave at its extremes: full, thin, full, thin, full.
    """
    return build_hanger(COUPON_KEYHOLES, row_length(COUPON_KEYHOLES, web), web=web)


def bar(bar_length: float = BAR_LENGTH, web: float = WEB) -> cq.Workplane:
    """The full bar, bar_pattern repeated as many times as fits."""
    return build_hanger(pattern_for_length(bar_length, web), bar_length, web=web)


STAGES = {
    "coupon": coupon,
    "bar": bar,
}

PARAMS = {
    "bar_length": (BAR_LENGTH, "Length of the full bar (X)"),
    "web": (WEB, "Wall between keyholes"),
    "rib_wave_periods": (RIB_PERIODS, "Cosine periods of rib height along the bar", int),
    "rib_height_min": (RIB_H_MIN, "Rib height at the wave troughs"),
}


if __name__ == "__main__":
    run(__file__, STAGES, PARAMS)
