#!/usr/bin/env python3
"""
Door Hook — over-the-door J hook for a towel.

Description:
    A clip that slides down over the top of a door. The front wall drops
    below the door top and curls outward into a J-shaped hook. The hook
    thickness eases from the wall thickness at the root to a thinner tip,
    so the material sits where the bending load is. The back wall leans
    inward a fraction of a millimetre so it springs against the door and
    the hook can't rattle.

    Side-view cross-section (door is to the right of x=0):

              bridge (sits on door top)
         ┌────────────────────────┐
         │                        │ back wall (leans in slightly)
         │ front wall             └──
         │
         │
      ┌──┘  <- hook tip
      │  │
      └──┘  <- inside bottom of hook

    The profile is drawn in the XY plane and extruded in +Z for the width,
    so every stage already lies flat on the build plate and the layers run
    along the J, which is the strong direction for the hook root.

Usage:
    python part.py profile     # Thin slice — check the channel fits the door
    python part.py full        # Complete hook at full width
"""

from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import List, Tuple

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
HOOK_DROP = CFG["hook_drop"]
HOOK_THROAT = CFG["hook_throat"]
HOOK_TIP_RISE = CFG["hook_tip_rise"]
HOOK_TIP_THICKNESS = CFG["hook_tip_thickness"]
WIDTH = CFG["width"]
CORNER_FILLET = CFG["corner_fillet"]
EDGE_ROUND = CFG["edge_round"]
BED_CHAMFER = CFG["bed_chamfer"]

# Profile coordinate frame (2D, before extrusion):
#   x = horizontal, +x goes into the door. The door's front face is x = 0.
#   y = vertical, +y up. The top of the door is y = 0.
# The front wall is x in [-wall, 0]; the hook curls further into -x.

ARC_STEP_DEG = 3.0   # sampling of the tapered outer curve along the arc
TAPER_STEPS = 12     # sampling of the tapered outer curve along the straight tip run

# The back wall is a spring that is bent for as long as the hook is on the
# door. PLA creeps under sustained stress, so keep the preload well below
# yield (~50 MPa). Young's modulus is only used for this check.
PLA_MODULUS_MPA = 3500.0
MAX_GRIP_STRESS_MPA = 10.0


def _hook_thickness(s: float, root: float, tip: float) -> float:
    """
    Hook thickness at normalised path position s (0 = root, 1 = tip).

    A cosine ease from the root thickness to the tip thickness: flat at
    both ends so it blends into the wall without a kink and ends in a
    parallel-sided tip.
    """
    return tip + (root - tip) * (1.0 + math.cos(math.pi * s)) / 2.0


def _hook_outline(
    wall: float,
    hook_drop: float,
    hook_throat: float,
    hook_tip_rise: float,
    hook_tip_thickness: float,
) -> cq.Workplane:
    """
    Closed 2D outline of the hook on the XY workplane, from the root at the
    front wall around to the tip and back.

    The inner face is a true semicircle of radius throat/2 plus a straight
    vertical run, so it stays a handful of edges. The outer face is the
    inner face pushed outward by the thickness function, drawn as one
    spline through sampled points.
    """
    r_in = hook_throat / 2.0
    straight = hook_tip_rise - r_in
    if straight < 0:
        raise ValueError(
            f"hook_tip_rise ({hook_tip_rise}) must be at least half of "
            f"hook_throat ({hook_throat}); the arc alone rises {r_in}"
        )
    if hook_drop <= r_in:
        raise ValueError(
            f"hook_drop ({hook_drop}) must exceed half of hook_throat "
            f"({r_in}) or the hook's arc centre sits above the door top"
        )

    cx = -wall - r_in                 # arc centre
    cy = -hook_drop + r_in
    arc_len = math.pi * r_in
    total_len = arc_len + straight
    x_in = cx - r_in                  # inner face of the tip
    tip_y = cy + straight             # top of the straight run
    tip_r = hook_tip_thickness / 2.0

    # Outer curve, sampled from the tip (s=1) back to the root (s=0).
    outer: List[Tuple[float, float]] = []
    if straight > 0:
        for i in range(TAPER_STEPS, 0, -1):
            y = cy + straight * i / TAPER_STEPS
            t = _hook_thickness((arc_len + straight * i / TAPER_STEPS) / total_len,
                                wall, hook_tip_thickness)
            outer.append((x_in - t, y))
    n_arc = max(4, int(round(180.0 / ARC_STEP_DEG)))
    for i in range(n_arc, -1, -1):
        ang = -math.pi * i / n_arc    # -180 at the tip side, 0 at the root
        t = _hook_thickness((r_in * math.pi * i / n_arc) / total_len,
                            wall, hook_tip_thickness)
        outer.append((cx + (r_in + t) * math.cos(ang), cy + (r_in + t) * math.sin(ang)))

    wp = (
        cq.Workplane("XY")
        .moveTo(-wall, cy)                                    # inner root
        .threePointArc((cx, cy - r_in), (x_in, cy))           # inner semicircle
    )
    if straight > 0:
        wp = wp.lineTo(x_in, tip_y)                           # inner tip run
    wp = wp.threePointArc((x_in - tip_r, tip_y + tip_r), (x_in - hook_tip_thickness, tip_y))
    # Outer curve down the tip and around to the root. Vertical tangents at
    # both ends: the taper has zero slope there, so it meets the tip cap and
    # the front wall's inner face without a kink.
    # outer[0] is the point the tip cap already ended on, so skip it.
    wp = wp.spline(outer[1:], tangents=[(0, -1), (0, 1)], includeCurrent=True)
    return wp.close()


def _back_wall_outline(
    channel: float,
    wall: float,
    back_drop: float,
    lean: float,
    chamfer: float,
) -> cq.Workplane:
    """
    The back wall as a parallelogram whose bottom is shifted `lean` toward
    the door, with a 45-degree chamfer on the inside bottom corner.
    """
    if chamfer >= wall:
        raise ValueError(
            f"back_wall_chamfer ({chamfer}) must be smaller than wall ({wall})"
        )
    x_bot = channel - lean
    pts = [
        (channel, 0.0),
        (channel + wall, 0.0),
        (channel + wall - lean, -back_drop),
        (x_bot + chamfer, -back_drop),
        # Point `chamfer` up the (slanted) inner face.
        (x_bot + lean * chamfer / back_drop, -back_drop + chamfer),
    ]
    return cq.Workplane("XY").polyline(pts).close()


def _check_grip(wall: float, back_drop: float, grip: float) -> None:
    """
    The back wall is a cantilever of length back_drop bent sideways by
    `grip` when the door is in. Root bending stress for a rectangular
    section is independent of width:  sigma = 3 E t d / (2 L^2).
    """
    if grip <= 0:
        return
    stress = 3.0 * PLA_MODULUS_MPA * wall * grip / (2.0 * back_drop ** 2)
    if stress > MAX_GRIP_STRESS_MPA:
        raise ValueError(
            f"back_wall_grip {grip} bends a {wall} mm wall over {back_drop} mm "
            f"to {stress:.1f} MPa at the root, above the {MAX_GRIP_STRESS_MPA} MPa "
            f"creep limit; reduce the grip, thin the wall or lengthen back_drop"
        )


def _build_hook(
    door_thickness: float,
    gap_clearance: float,
    wall: float,
    bridge_thickness: float,
    back_drop: float,
    back_wall_grip: float,
    back_wall_chamfer: float,
    hook_drop: float,
    hook_throat: float,
    hook_tip_rise: float,
    hook_tip_thickness: float,
    width: float,
    corner_fillet: float,
    edge_round: float,
    bed_chamfer: float,
) -> cq.Workplane:
    channel = door_thickness + gap_clearance
    r_in = hook_throat / 2.0
    hook_root_y = -hook_drop + r_in   # where the front wall hands over to the arc
    _check_grip(wall, back_drop, back_wall_grip)

    def box(x0: float, x1: float, y0: float, y1: float) -> cq.Workplane:
        return (
            cq.Workplane("XY")
            .box(x1 - x0, y1 - y0, width, centered=False)
            .translate((x0, y0, 0))
        )

    bridge = box(-wall, channel + wall, 0, bridge_thickness)
    front_wall = box(-wall, 0, hook_root_y, 0)
    # The back wall's bottom sits `grip` past the door's back face, i.e.
    # it leans in by the clearance plus the grip.
    back_wall = _back_wall_outline(
        channel, wall, back_drop, gap_clearance + back_wall_grip, back_wall_chamfer
    ).extrude(width)
    hook = _hook_outline(
        wall, hook_drop, hook_throat, hook_tip_rise, hook_tip_thickness
    ).extrude(width)

    body = bridge.union(front_wall).union(back_wall).union(hook)

    # Round the two outer top corners of the channel.
    radius = safe_fillet_radius(corner_fillet, wall, bridge_thickness)
    if radius > 0.05:
        body = body.edges("|Z").edges(">Y").fillet(radius)

    # Soften the width edges: rounded on top, chamfered on the bed side.
    # Both must fit the narrowest flats they cross: the tip, and the flat
    # left at the bottom of the back wall beside the chamfer.
    narrowest = min(hook_tip_thickness, wall - back_wall_chamfer)
    radius = safe_fillet_radius(edge_round, narrowest)
    if radius > 0.05:
        body = body.faces(">Z").edges().fillet(radius)
    chamfer = safe_fillet_radius(bed_chamfer, narrowest)
    if chamfer > 0.05:
        body = body.faces("<Z").edges().chamfer(chamfer)

    return on_build_plate(body)


def build_profile(
    door_thickness: float = DOOR_THICKNESS,
    gap_clearance: float = GAP_CLEARANCE,
    wall: float = WALL,
    bridge_thickness: float = BRIDGE_THICKNESS,
    back_drop: float = BACK_DROP,
    back_wall_grip: float = BACK_WALL_GRIP,
    back_wall_chamfer: float = BACK_WALL_CHAMFER,
    hook_drop: float = HOOK_DROP,
    hook_throat: float = HOOK_THROAT,
    hook_tip_rise: float = HOOK_TIP_RISE,
    hook_tip_thickness: float = HOOK_TIP_THICKNESS,
    corner_fillet: float = CORNER_FILLET,
) -> cq.Workplane:
    """
    Stage: 2 mm slice of the profile. Print it to check the door fit.
    No edge cosmetics: they'd eat most of a 2 mm slice and don't affect fit.
    """
    return _build_hook(
        door_thickness, gap_clearance, wall, bridge_thickness, back_drop,
        back_wall_grip, back_wall_chamfer,
        hook_drop, hook_throat, hook_tip_rise, hook_tip_thickness,
        width=2.0, corner_fillet=corner_fillet, edge_round=0.0, bed_chamfer=0.0,
    )


def build_full(
    door_thickness: float = DOOR_THICKNESS,
    gap_clearance: float = GAP_CLEARANCE,
    wall: float = WALL,
    bridge_thickness: float = BRIDGE_THICKNESS,
    back_drop: float = BACK_DROP,
    back_wall_grip: float = BACK_WALL_GRIP,
    back_wall_chamfer: float = BACK_WALL_CHAMFER,
    hook_drop: float = HOOK_DROP,
    hook_throat: float = HOOK_THROAT,
    hook_tip_rise: float = HOOK_TIP_RISE,
    hook_tip_thickness: float = HOOK_TIP_THICKNESS,
    width: float = WIDTH,
    corner_fillet: float = CORNER_FILLET,
    edge_round: float = EDGE_ROUND,
    bed_chamfer: float = BED_CHAMFER,
) -> cq.Workplane:
    """Stage: the full-width hook."""
    return _build_hook(
        door_thickness, gap_clearance, wall, bridge_thickness, back_drop,
        back_wall_grip, back_wall_chamfer,
        hook_drop, hook_throat, hook_tip_rise, hook_tip_thickness,
        width=width, corner_fillet=corner_fillet,
        edge_round=edge_round, bed_chamfer=bed_chamfer,
    )


STAGES = {
    "profile": build_profile,
    "full": build_full,
}

PARAMS = {
    "door_thickness": (DOOR_THICKNESS, "Door thickness"),
    "gap_clearance": (GAP_CLEARANCE, "Extra channel width beyond the door"),
    "wall": (WALL, "Front/back wall thickness; hook root thickness"),
    "bridge_thickness": (BRIDGE_THICKNESS, "Thickness of the strip on the door top"),
    "back_drop": (BACK_DROP, "Back wall drop below the door top"),
    "back_wall_grip": (BACK_WALL_GRIP, "Back wall lean past the door face (spring preload)"),
    "back_wall_chamfer": (BACK_WALL_CHAMFER, "Lead-in chamfer at the back wall's inner bottom corner"),
    "hook_drop": (HOOK_DROP, "Door top to inside bottom of hook"),
    "hook_throat": (HOOK_THROAT, "Gap between front wall and hook tip"),
    "hook_tip_rise": (HOOK_TIP_RISE, "Tip height above inside bottom of hook"),
    "hook_tip_thickness": (HOOK_TIP_THICKNESS, "Hook thickness at the tip"),
    "width": (WIDTH, "Hook width (extrusion)"),
    "corner_fillet": (CORNER_FILLET, "Rounding on the channel's outer top corners"),
    "edge_round": (EDGE_ROUND, "Rounding along the top face edges"),
    "bed_chamfer": (BED_CHAMFER, "Chamfer along the bottom face edges"),
}


if __name__ == "__main__":
    run(__file__, STAGES, PARAMS)
