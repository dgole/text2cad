#!/usr/bin/env python3
"""
pottery_stamp — holder: an open tray the stamp set stands in.

The stamps go in face down. Each one already carries a readable copy of the
mark engraved in its base, so a full tray shows the mark the right way round
on every stamp, and the relief is out of harm's way underneath.

Each pocket holds only the full-diameter band below the grip waist, so the
waist stays clear to pick the stamp up by. A stamp rests on its rim on a
ledge; a raised mark hangs free in a well below the ledge.

The stamps lock in with a quarter turn. Each has two nubs on its side, and
each pocket wall two L-shaped slots: a mouth at the front and one at the
back, open at the top, each leading into a run that goes a quarter of the
way round clockwise. The run's roof slopes at 45 degrees like the nub it
holds down, and comes down along the turn like a jar lid's thread, so the
last few degrees clamp the stamp onto its ledge. The stop at the end of the
run is where the mark sits upright.

Pockets are sized and ordered from stamp_set in config.json, so the holder
follows the set. Prints flat, pockets up, no supports.

Two more stages make a fit coupon for the lock: one pocket on its own, and
the face end of a stamp with its nubs. Print those before the set.

Usage:
    python holder.py holder
    python holder.py holder --pocket-clearance 0.3
    python holder.py lock_coupon_ring
    python holder.py lock_coupon_plug
    python holder.py lock_coupon_ring --coupon-stamp medium
"""

from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import List

# Add repo root to path so we can import cad.*
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import cadquery as cq  # noqa: E402

from cad.cli import load_config, run  # noqa: E402
from cad.geometry import filleted_box  # noqa: E402

from stamp import ring_sector, stamp_blank  # noqa: E402  (the sibling script; same directory)

CFG = load_config(__file__)

STAMP_SET = {name: row for name, row in CFG["stamp_set"].items() if not name.startswith("_")}

FACE_SHAPE = CFG["face_shape"]
FACE_EDGE_CHAMFER = CFG["face_edge_chamfer"]
BODY_HEIGHT = CFG["body_height"]
WAIST_TOP = CFG["waist_top"]
ORIENTATION_GROOVE_RADIUS = CFG["orientation_groove_radius"]
DESIGN_MARGIN = CFG["design_margin"]
LABEL_FONT = CFG["design"]["font"]
LABEL_FONT_KIND = CFG["design"]["font_kind"]

POCKET_DEPTH = CFG["holder_pocket_depth"]
POCKET_CLEARANCE = CFG["holder_pocket_clearance"]
POCKET_LEAD_IN = CFG["holder_pocket_lead_in"]
WELL_CLEARANCE = CFG["holder_well_clearance"]
FLOOR = CFG["holder_floor"]
GAP = CFG["holder_gap"]
MARGIN = CFG["holder_margin"]
LABEL_STRIP = CFG["holder_label_strip"]
LABEL_SIZE = CFG["holder_label_size"]
LABEL_DEPTH = CFG["holder_label_depth"]
CORNER_FILLET = CFG["holder_corner_fillet"]
TOP_EDGE_CHAMFER = CFG["holder_top_edge_chamfer"]

NUB_PROTRUSION = CFG["lock_nub_protrusion"]
NUB_WIDTH = CFG["lock_nub_width"]
NUB_THICKNESS = CFG["lock_nub_thickness"]
NUB_SETBACK = CFG["lock_nub_setback"]
SLOT_CLEARANCE = CFG["lock_slot_clearance"]
RAMP_DROP = CFG["lock_ramp_drop"]
PRELOAD = CFG["lock_preload"]
COUPON_STAMP = CFG["lock_coupon_stamp"]
COUPON_PLUG_HEIGHT = CFG["lock_coupon_plug_height"]
COUPON_RING_WALL = CFG["lock_coupon_ring_wall"]

# Least width of ledge a stamp's rim must land on to sit steadily.
MIN_SEAT = 0.6
# Least material left over a slot run, and between the slots of neighbouring pockets.
MIN_LIP = 1.5
MIN_WALL = 2.0
# The ramped roof is built from this many flat-topped steps; each is far finer than a layer.
RAMP_STEPS = 18


def pocket_layout(pocket_clearance: float = POCKET_CLEARANCE) -> dict:
    """
    Where everything goes, derived from the stamp set.

    Returns the tray's width, depth and the heights of its ledge and top,
    plus one entry per stamp: its pocket centre and radius, the radius of
    its well (0 for a recessed mark, which needs none) and its label.
    The tray is centred on the origin; +Y is the back.
    """
    if FACE_SHAPE != "round":
        raise ValueError("the holder has round pockets; face_shape must be round")
    band = BODY_HEIGHT - WAIST_TOP
    if POCKET_DEPTH > band:
        raise ValueError(
            f"holder_pocket_depth {POCKET_DEPTH} reaches past the {band} mm band below the "
            f"waist (body_height {BODY_HEIGHT} minus waist_top {WAIST_TOP})"
        )
    seat = DESIGN_MARGIN - FACE_EDGE_CHAMFER - WELL_CLEARANCE
    if seat < MIN_SEAT:
        raise ValueError(
            f"a stamp's rim would have {seat:.2f} mm of ledge to sit on: design_margin "
            f"{DESIGN_MARGIN} minus face_edge_chamfer {FACE_EDGE_CHAMFER} minus "
            f"holder_well_clearance {WELL_CLEARANCE} must leave at least {MIN_SEAT}"
        )

    if NUB_PROTRUSION > 0:
        if GAP - 2 * NUB_PROTRUSION < MIN_WALL or MARGIN - NUB_PROTRUSION < MIN_WALL:
            raise ValueError(
                f"the lock slots leave less than {MIN_WALL} mm of wall: holder_gap {GAP} must "
                f"exceed twice lock_nub_protrusion {NUB_PROTRUSION} by that much, and "
                f"holder_margin {MARGIN} must exceed it once"
            )
        roof_top = (NUB_SETBACK + NUB_THICKNESS + NUB_PROTRUSION + RAMP_DROP - PRELOAD
                    - pocket_clearance)
        if POCKET_DEPTH - roof_top < MIN_LIP:
            raise ValueError(
                f"only {POCKET_DEPTH - roof_top:.2f} mm of pocket wall is left over the lock "
                f"slot; holder_pocket_depth {POCKET_DEPTH} must clear lock_nub_setback + "
                f"lock_nub_thickness + lock_nub_protrusion + lock_ramp_drop by {MIN_LIP}"
            )

    raised = [row["relief_height"] for row in STAMP_SET.values() if row["relief_mode"] == "raised"]
    well_depth = (max(raised) + WELL_CLEARANCE) if raised else 0.0
    ledge_z = FLOOR + well_depth
    top_z = ledge_z + POCKET_DEPTH

    radii = [row["face_size"] / 2 + pocket_clearance for row in STAMP_SET.values()]
    width = 2 * MARGIN + 2 * sum(radii) + GAP * (len(radii) - 1)
    depth = MARGIN + 2 * max(radii) + LABEL_STRIP
    front = -depth / 2
    centre_y = front + LABEL_STRIP + max(radii)

    pockets: List[dict] = []
    x = -width / 2 + MARGIN
    for (name, row), radius in zip(STAMP_SET.items(), radii):
        x += radius
        pockets.append({
            "name": name,
            "x": x,
            "y": centre_y,
            "face_radius": row["face_size"] / 2,
            "radius": radius,
            "well_radius": (row["face_size"] / 2 - DESIGN_MARGIN + WELL_CLEARANCE
                            if row["relief_mode"] == "raised" else 0.0),
            "label": row["label"],
        })
        x += radius + GAP
    return {"width": width, "depth": depth, "ledge_z": ledge_z, "top_z": top_z,
            "well_depth": well_depth, "label_y": front + LABEL_STRIP / 2, "pockets": pockets}


def lock_slots(face_radius: float, pocket_radius: float, ledge_z: float, top_z: float) -> cq.Workplane:
    """
    Both L-shaped slots of one pocket, as a solid to cut away, centred on the
    Z axis. Mouths at the back (+Y) and front; each run goes a quarter turn
    clockwise, as seen from above, to a stop.

    Angles below are travel: degrees clockwise from the middle of a mouth.
    A nub whose middle has travelled `phi` needs the roof `gap` above it,
    which falls from loose at 0 to an interference of lock_preload at 90.
    """
    back = pocket_radius + NUB_PROTRUSION          # slot depth leaves the pocket's own clearance round the nub
    inner = pocket_radius - 0.2                    # overlap the pocket so the cut is clean
    floor = ledge_z + NUB_SETBACK - SLOT_CLEARANCE
    tip_top = ledge_z + NUB_SETBACK + NUB_THICKNESS  # top of a seated nub, at its tip
    tip_radius = face_radius + NUB_PROTRUSION
    nub_half = math.degrees(NUB_WIDTH / 2 / face_radius)
    mouth_half = math.degrees((NUB_WIDTH / 2 + SLOT_CLEARANCE) / face_radius)

    slot = ring_sector([(inner, floor), (back, floor), (back, top_z + 0.1), (inner, top_z + 0.1)],
                       90 - mouth_half, 90 + mouth_half)
    stop = 90 + nub_half  # where the nub's leading edge comes to rest
    for i in range(RAMP_STEPS):
        start = mouth_half + (stop - mouth_half) * i / RAMP_STEPS
        end = mouth_half + (stop - mouth_half) * (i + 1) / RAMP_STEPS
        # The first nub to reach this step is the one whose leading edge is at `start`.
        phi = min(max(start - nub_half, 0.0), 90.0)
        gap = RAMP_DROP * (1 - phi / 90) - PRELOAD
        z_back = tip_top + gap - (back - tip_radius)
        roofed = [(inner, floor), (back, floor), (back, z_back), (inner, z_back + (back - inner))]
        slot = slot.union(ring_sector(roofed, 90 - end, 90 - start + 0.01))
    return slot.union(slot.rotate((0, 0, 0), (0, 0, 1), 180))


def cut_pocket(body: cq.Workplane, p: dict, lay: dict) -> cq.Workplane:
    """Cut one stamp's pocket, well and lock slots (or orientation notch) into a slab."""
    top, ledge = lay["top_z"], lay["ledge_z"]
    at = (p["x"], p["y"])
    pocket = cq.Workplane("XY", origin=(0, 0, ledge)).center(*at).circle(p["radius"]).extrude(top - ledge)
    body = body.cut(pocket)
    if POCKET_LEAD_IN > 0:
        mouth = cq.Solid.makeCone(p["radius"], p["radius"] + POCKET_LEAD_IN, POCKET_LEAD_IN,
                                  pnt=cq.Vector(*at, top - POCKET_LEAD_IN))
        body = body.cut(mouth)
    if p["well_radius"] > 0:
        well = (cq.Workplane("XY", origin=(0, 0, ledge - lay["well_depth"]))
                .center(*at).circle(p["well_radius"]).extrude(lay["well_depth"]))
        body = body.cut(well)
    if NUB_PROTRUSION > 0:
        slots = lock_slots(p["face_radius"], p["radius"], ledge, top)
        body = body.cut(slots.translate((p["x"], p["y"], 0)))
    else:
        # No lock: a half-round notch at the back pairs with the stamp's
        # orientation groove, as a cue for which way round the mark is.
        notch = (cq.Workplane("XY", origin=(0, 0, ledge))
                 .center(p["x"], p["y"] + p["face_radius"])
                 .circle(ORIENTATION_GROOVE_RADIUS).extrude(top - ledge))
        body = body.cut(notch)
    return body


def _one_valid_solid(body: cq.Workplane, what: str) -> cq.Workplane:
    if len(body.solids().vals()) != 1 or not body.val().isValid():
        raise RuntimeError(f"{what}: expected one valid solid")
    return body


def build_holder(pocket_clearance: float = POCKET_CLEARANCE) -> cq.Workplane:
    lay = pocket_layout(pocket_clearance)
    top = lay["top_z"]

    body = filleted_box(lay["width"], lay["depth"], top, CORNER_FILLET)
    if TOP_EDGE_CHAMFER > 0:
        body = body.faces(">Z").edges().chamfer(TOP_EDGE_CHAMFER)

    for p in lay["pockets"]:
        body = cut_pocket(body, p, lay)
        if LABEL_DEPTH > 0:
            label = (cq.Workplane("XY", origin=(p["x"], lay["label_y"], top - LABEL_DEPTH))
                     .text(p["label"], LABEL_SIZE, LABEL_DEPTH, font=LABEL_FONT,
                           kind=LABEL_FONT_KIND, halign="center", valign="center"))
            body = body.cut(label)
    return _one_valid_solid(body, "holder")


def coupon_pocket(coupon_stamp: str, pocket_clearance: float) -> tuple:
    """The tray's layout and the named stamp's pocket from it, moved to the origin."""
    lay = pocket_layout(pocket_clearance)
    found = [p for p in lay["pockets"] if p["name"] == coupon_stamp]
    if not found:
        raise ValueError(f"lock_coupon_stamp '{coupon_stamp}' is not in stamp_set {sorted(STAMP_SET)}")
    return lay, dict(found[0], x=0.0, y=0.0)


def build_lock_coupon_ring(coupon_stamp: str = COUPON_STAMP,
                           pocket_clearance: float = POCKET_CLEARANCE) -> cq.Workplane:
    """One pocket of the tray on its own: same ledge, well, slots and heights."""
    lay, p = coupon_pocket(coupon_stamp, pocket_clearance)
    if COUPON_RING_WALL - NUB_PROTRUSION < MIN_WALL:
        raise ValueError(
            f"lock_coupon_ring_wall {COUPON_RING_WALL} leaves less than {MIN_WALL} mm behind "
            f"the slots (lock_nub_protrusion {NUB_PROTRUSION})"
        )
    side = 2 * (p["radius"] + COUPON_RING_WALL)
    body = filleted_box(side, side, lay["top_z"], COUPON_RING_WALL)  # square, so it can be held against the twist
    return _one_valid_solid(cut_pocket(body, p, lay), "lock coupon ring")


def build_lock_coupon_plug(coupon_stamp: str = COUPON_STAMP) -> cq.Workplane:
    """The face end of the named stamp, without its mark: band, nubs, flare and a stub of waist."""
    if coupon_stamp not in STAMP_SET:
        raise ValueError(f"lock_coupon_stamp '{coupon_stamp}' is not in stamp_set {sorted(STAMP_SET)}")
    band = BODY_HEIGHT - WAIST_TOP
    if COUPON_PLUG_HEIGHT <= band or COUPON_PLUG_HEIGHT >= BODY_HEIGHT - CFG["waist_bottom"]:
        raise ValueError(
            f"lock_coupon_plug_height {COUPON_PLUG_HEIGHT} must be more than the {band} mm band "
            f"and stop within the waist"
        )
    size = STAMP_SET[coupon_stamp]["face_size"]
    keep = (cq.Workplane("XY", origin=(0, 0, BODY_HEIGHT - COUPON_PLUG_HEIGHT))
            .circle(size).extrude(COUPON_PLUG_HEIGHT + 1))
    plug = stamp_blank(FACE_SHAPE, size).intersect(keep)
    return _one_valid_solid(plug.translate((0, 0, COUPON_PLUG_HEIGHT - BODY_HEIGHT)), "lock coupon plug")


STAGES = {
    "holder": build_holder,
    "lock_coupon_ring": build_lock_coupon_ring,
    "lock_coupon_plug": build_lock_coupon_plug,
}

PARAMS = {
    "pocket_clearance": (POCKET_CLEARANCE, "Gap per side between a stamp and its pocket wall"),
    "coupon_stamp": (COUPON_STAMP, "Which stamp_set row the lock coupons are sized for", str),
}


if __name__ == "__main__":
    run(__file__, STAGES, PARAMS)
