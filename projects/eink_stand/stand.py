#!/usr/bin/env python3
"""
E-ink stand — desk stand for a Pimoroni Inky Impression 7.3" (PIM773)

Description:
    A wedge that holds the 7.3" Spectra 6 screen, with a Raspberry Pi Zero 2 W
    plugged onto its back, leaning back on a desk. The screen sits behind a
    window in the sloped front face.

    Parts:
      shell        front face, both sides and the floor in one piece; prints
                   face-down
      back_panel   removable back; top edge tucks under the shell's top rail,
                   bottom edge takes two M2.5 screws; prints outside-face-down
      board_clamp  holds the board down at its edge; print four
    Plus seat_coupon (just the board seat from the shell, as a cheap test
    print), fit_plate (a thin plate that checks Pimoroni's drawing from the
    front) and assembly (everything put together, to look at).

Usage:
    python stand.py seat_coupon
    python stand.py shell
    python stand.py back_panel
    python stand.py board_clamp
    python stand.py assembly
    python stand.py assembly --back-slope-deg 30
    python stand.py fit_plate
"""

from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import List, NamedTuple, Tuple

# Add repo root to path so we can import cad.*
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import cadquery as cq  # noqa: E402
from cad.cli import load_config, run  # noqa: E402
from cad.geometry import safe_fillet_radius  # noqa: E402

# ---------------------------------------------------------------------------
# Load config — single source of truth for all parts in this project
# ---------------------------------------------------------------------------

CFG = load_config(__file__)

# ---------------------------------------------------------------------------
# Parameters from config — all dimensions in mm.
# ---------------------------------------------------------------------------

BOARD_WIDTH = CFG["board_width"]
BOARD_HEIGHT = CFG["board_height"]
BOARD_CORNER_RADIUS = CFG["board_corner_radius"]
PCB_THICKNESS = CFG["pcb_thickness"]

GLASS_WIDTH = CFG["glass_width"]
GLASS_HEIGHT = CFG["glass_height"]
GLASS_INSET_LEFT = CFG["glass_inset_left"]
GLASS_INSET_BOTTOM = CFG["glass_inset_bottom"]
GLASS_THICKNESS = CFG["glass_thickness"]

IMAGE_WIDTH = CFG["image_width"]
IMAGE_HEIGHT = CFG["image_height"]
IMAGE_MARGIN_RIGHT = CFG["image_margin_right"]
IMAGE_MARGIN_BOTTOM = CFG["image_margin_bottom"]

CORNER_HOLE_INSET = CFG["corner_hole_inset"]
BUTTON_HEIGHTS = CFG["button_heights"]

PI_BOSS_SPACING_X = CFG["pi_boss_spacing_x"]
PI_BOSS_SPACING_Y = CFG["pi_boss_spacing_y"]
PI_BOSS_RIGHT_FROM_RIGHT = CFG["pi_boss_right_pair_from_right_edge"]
PI_BOSS_LOWER_FROM_BOTTOM = CFG["pi_boss_lower_pair_from_bottom_edge"]
PI_ZERO_SHORT_SIDE = CFG["pi_zero_short_side"]
PI_ZERO_HOLE_TO_EDGE = CFG["pi_zero_hole_to_edge"]
PLUG_REACH_BELOW_PI = CFG["plug_reach_below_pi"]
STACK_DEPTH = CFG["stack_depth"]
STACK_CLEARANCE = CFG["stack_clearance"]

FACE_LEAN_DEG = CFG["face_lean_deg"]
BACK_SLOPE_DEG = CFG["back_slope_deg"]
BORDER = CFG["border"]
TOP_EDGE_FLAT = CFG["top_edge_flat"]
WALL_THICKNESS = CFG["wall_thickness"]

BEZEL_THICKNESS = CFG["bezel_thickness"]
GLASS_GAP = CFG["glass_gap"]
WINDOW_REVEAL = CFG["window_reveal"]
WINDOW_CHAMFER = CFG["window_chamfer"]

BOARD_CLEARANCE = CFG["board_clearance"]
CORNER_PAD_LENGTH = CFG["corner_pad_length"]
PAD_GAP_TO_GLASS = CFG["pad_gap_to_glass"]
FENCE_THICKNESS = CFG["fence_thickness"]
FENCE_RISE_ABOVE_BOARD = CFG["fence_rise_above_board"]
SIDE_FENCE_LENGTH = CFG["side_fence_length"]

CLAMP_HEIGHTS = CFG["clamp_heights"]
CLAMP_POST_OFFSET = CFG["clamp_post_offset"]
CLAMP_POST_DIAMETER = CFG["clamp_post_diameter"]
CLAMP_POST_RISE_ABOVE_BOARD = CFG["clamp_post_rise_above_board"]
CLAMP_THICKNESS = CFG["clamp_thickness"]
CLAMP_WIDTH = CFG["clamp_width"]
CLAMP_OVERLAP = CFG["clamp_overlap"]
CLAMP_TAIL = CFG["clamp_tail"]
SCREWDRIVER_RADIUS = CFG["screwdriver_radius"]
SEAT_COUPON_MARGIN = CFG["seat_coupon_margin"]

SCREW_PILOT_DIAMETER = CFG["screw_pilot_diameter"]
SCREW_CLEARANCE_DIAMETER = CFG["screw_clearance_diameter"]
BLIND_HOLE_FLOOR = CFG["blind_hole_floor"]

BACK_PANEL_THICKNESS = CFG["back_panel_thickness"]
BACK_RAIL_LENGTH = CFG["back_rail_length"]
BACK_SEAT_LENGTH = CFG["back_seat_length"]
BACK_PANEL_GAP = CFG["back_panel_gap"]
BACK_PANEL_DESK_CLEARANCE = CFG["back_panel_desk_clearance"]
BACK_POST_SPACING = CFG["back_post_spacing"]
BACK_POST_WIDTH = CFG["back_post_width"]
BACK_POST_SEAT_LENGTH = CFG["back_post_seat_length"]
BACK_SCREW_FROM_FLOOR = CFG["back_screw_from_floor"]
BACK_SCREW_HOLE_DEPTH = CFG["back_screw_hole_depth"]
BACK_TAB_LENGTH = CFG["back_tab_length"]
BACK_TAB_HEIGHT = CFG["back_tab_height"]
BACK_TAB_THICKNESS = CFG["back_tab_thickness"]
CABLE_NOTCH_WIDTH = CFG["cable_notch_width"]
CABLE_NOTCH_HEIGHT = CFG["cable_notch_height"]

FIT_PLATE_THICKNESS = CFG["fit_plate_thickness"]
FIT_HOLE_DIAMETER = CFG["fit_hole_diameter"]
FIT_BUTTON_NOTCH_RADIUS = CFG["fit_button_notch_radius"]

# Depths behind the outer front face, which is Z = 0 in the shell frame.
Z_GLASS_FRONT = BEZEL_THICKNESS + GLASS_GAP
Z_PCB_FRONT = Z_GLASS_FRONT + GLASS_THICKNESS
Z_PCB_BACK = Z_PCB_FRONT + PCB_THICKNESS
Z_CLAMP_POST_TOP = Z_PCB_BACK + CLAMP_POST_RISE_ABOVE_BOARD
Z_STACK_BACK = Z_GLASS_FRONT + STACK_DEPTH + STACK_CLEARANCE

Pt = Tuple[float, float]


# ---------------------------------------------------------------------------
# Fit-check plate (its own frame: origin at the board's bottom-left corner as
# seen from the display side, X to the right, Y up, buttons along X = 0)
# ---------------------------------------------------------------------------


def image_origin(board_width: float, board_height: float) -> Pt:
    """Bottom-left corner of the image area, checked to lie on the board."""
    left = board_width - IMAGE_MARGIN_RIGHT - IMAGE_WIDTH
    top_margin = board_height - IMAGE_MARGIN_BOTTOM - IMAGE_HEIGHT
    if left <= 0:
        raise ValueError(
            f"image_width {IMAGE_WIDTH} + image_margin_right {IMAGE_MARGIN_RIGHT} "
            f"does not fit in board_width {board_width}"
        )
    if top_margin <= 0:
        raise ValueError(
            f"image_height {IMAGE_HEIGHT} + image_margin_bottom {IMAGE_MARGIN_BOTTOM} "
            f"does not fit in board_height {board_height}"
        )
    return left, IMAGE_MARGIN_BOTTOM


def corner_hole_points(board_width: float, board_height: float) -> List[Pt]:
    inset = CORNER_HOLE_INSET
    return [
        (inset, inset),
        (board_width - inset, inset),
        (inset, board_height - inset),
        (board_width - inset, board_height - inset),
    ]


def fit_plate(
    board_width: float = BOARD_WIDTH,
    board_height: float = BOARD_HEIGHT,
    fit_plate_thickness: float = FIT_PLATE_THICKNESS,
    fit_hole_diameter: float = FIT_HOLE_DIAMETER,
) -> cq.Workplane:
    """
    Board-outline plate with the image window, corner holes and button marks.

    Laid on the front of the screen, buttons to the left: the edges should
    match the board, the window should frame exactly the live image, the four
    holes should sit over the M2 corner holes, and the notches in the left
    edge should be level with the buttons behind.
    """
    plate = cq.Workplane("XY").box(
        board_width, board_height, fit_plate_thickness, centered=False
    )
    radius = safe_fillet_radius(BOARD_CORNER_RADIUS, board_width, board_height)
    if radius > 0:
        plate = plate.edges("|Z").fillet(radius)

    image_left, image_bottom = image_origin(board_width, board_height)
    window = (
        cq.Workplane("XY")
        .box(IMAGE_WIDTH, IMAGE_HEIGHT, fit_plate_thickness, centered=False)
        .translate((image_left, image_bottom, 0))
    )
    plate = plate.cut(window)

    holes = (
        cq.Workplane("XY")
        .pushPoints(corner_hole_points(board_width, board_height))
        .circle(fit_hole_diameter / 2)
        .extrude(fit_plate_thickness)
    )
    plate = plate.cut(holes)

    notches = (
        cq.Workplane("XY")
        .pushPoints([(0, y) for y in BUTTON_HEIGHTS])
        .circle(FIT_BUTTON_NOTCH_RADIUS)
        .extrude(fit_plate_thickness)
    )
    plate = plate.cut(notches)

    _require_one_solid(plate, "fit_plate")
    return plate


# ---------------------------------------------------------------------------
# Wedge geometry
#
# The shell frame, which is also how the shell prints:
#   X  across the screen. X = 0 is the right-hand side as seen from the front,
#      because the frame is drawn looking at the back of the face.
#   Y  up the front face, from the toe (its bottom edge) to the top edge.
#   Z  from the outer front face (Z = 0, on the print bed) into the body.
# The wedge's cross-section is the same at every X, so it is worked out as 2D
# points (y, z) and extruded.
# ---------------------------------------------------------------------------


def _add(p: Pt, direction: Pt, k: float = 1.0) -> Pt:
    return (p[0] + k * direction[0], p[1] + k * direction[1])


def _hit(p: Pt, dp: Pt, q: Pt, dq: Pt) -> Tuple[float, Pt]:
    """Where the line p + a*dp meets the line q + b*dq. Returns (a, point)."""
    det = dq[0] * dp[1] - dp[0] * dq[1]
    a = (dq[0] * (q[1] - p[1]) - dq[1] * (q[0] - p[0])) / det
    return a, _add(p, dp, a)


class Wedge(NamedTuple):
    width: float
    face_length: float
    lean_deg: float
    apex: float  # angle between the front face and the back, radians
    toe: float  # angle between the front face and the floor, radians
    top: Pt  # where the back starts, at the rear of the top-edge flat
    back_foot: Pt  # where the back meets the desk
    back_length: float  # top to back_foot
    down_back: Pt  # unit vector along the back, from the top toward the desk
    into_back: Pt  # unit vector square to the back, pointing into the body
    along_floor: Pt  # unit vector along the floor, from the toe to the back
    into_floor: Pt  # unit vector square to the floor, pointing into the body
    floor_inner: Pt  # a point on the floor's inside surface
    seat_floor_u: float  # distance down the back to where the seat meets the floor
    seat_floor: Pt
    board_x: float  # X of the board's edge nearest X = 0
    board_y: float  # Y of the board's bottom edge


def wedge(face_lean_deg: float, back_slope_deg: float, border: float) -> Wedge:
    if border <= IMAGE_MARGIN_BOTTOM:
        raise ValueError(
            f"border {border} must exceed image_margin_bottom {IMAGE_MARGIN_BOTTOM}, "
            "or the bottom of the board sits below the desk"
        )
    width = IMAGE_WIDTH + 2 * border
    face_length = IMAGE_HEIGHT + 2 * border
    apex = math.radians(face_lean_deg + back_slope_deg)
    toe = math.radians(90 - face_lean_deg)

    top = (face_length, TOP_EDGE_FLAT)
    down_back = (-math.cos(apex), math.sin(apex))
    into_back = (-math.sin(apex), -math.cos(apex))
    along_floor = (math.cos(toe), math.sin(toe))
    into_floor = (math.sin(toe), -math.cos(toe))

    back_length, back_foot = _hit(top, down_back, (0.0, 0.0), along_floor)
    floor_inner = _add((0.0, 0.0), into_floor, WALL_THICKNESS)
    seat_start = _add(top, into_back, BACK_PANEL_THICKNESS)
    seat_floor_u, seat_floor = _hit(seat_start, down_back, floor_inner, along_floor)

    return Wedge(
        width=width,
        face_length=face_length,
        lean_deg=face_lean_deg,
        apex=apex,
        toe=toe,
        top=top,
        back_foot=back_foot,
        back_length=back_length,
        down_back=down_back,
        into_back=into_back,
        along_floor=along_floor,
        into_floor=into_floor,
        floor_inner=floor_inner,
        seat_floor_u=seat_floor_u,
        seat_floor=seat_floor,
        # The image is centred across the face; X runs right-to-left as seen
        # from the front, so the board's right-hand edge is its low-X edge.
        board_x=width / 2 - IMAGE_WIDTH / 2 - IMAGE_MARGIN_RIGHT,
        board_y=border - IMAGE_MARGIN_BOTTOM,
    )


def back_point(w: Wedge, u: float) -> Pt:
    """Point on the outer back surface, u down from the top."""
    return _add(w.top, w.down_back, u)


def seat_point(w: Wedge, u: float) -> Pt:
    """Point on the seat plane (the back panel's inside face), u down from the top."""
    return _add(back_point(w, u), w.into_back, BACK_PANEL_THICKNESS)


def _prism(points: List[Pt], x_from: float, x_to: float) -> cq.Workplane:
    """Extrude a (y, z) outline along X."""
    return (
        cq.Workplane("YZ")
        .polyline(points)
        .close()
        .extrude(x_to - x_from)
        .translate((x_from, 0, 0))
    )


def _box(x: Pt, y: Pt, z: Pt) -> cq.Workplane:
    """Axis-aligned box from (lo, hi) spans."""
    return (
        cq.Workplane("XY")
        .box(x[1] - x[0], y[1] - y[0], z[1] - z[0], centered=False)
        .translate((x[0], y[0], z[0]))
    )


def _require_one_solid(body: cq.Workplane, name: str) -> None:
    if len(body.solids().vals()) != 1 or not body.val().isValid():
        raise ValueError(f"{name} did not come out as one valid solid")


def _back_screw_xs(w: Wedge) -> List[float]:
    return [w.width / 2 - BACK_POST_SPACING / 2, w.width / 2 + BACK_POST_SPACING / 2]


def _back_screw_u(w: Wedge) -> float:
    """Distance down the back to the two back-panel screws."""
    return w.seat_floor_u - BACK_SCREW_FROM_FLOOR


def _clamp_post_points(w: Wedge) -> List[Pt]:
    xs = [w.board_x - CLAMP_POST_OFFSET, w.board_x + BOARD_WIDTH + CLAMP_POST_OFFSET]
    return [(x, w.board_y + h) for x in xs for h in CLAMP_HEIGHTS]


# ---------------------------------------------------------------------------
# Stand-ins for the hardware, in the shell frame, for clearance checks
# ---------------------------------------------------------------------------


def hardware(w: Wedge) -> cq.Workplane:
    """
    Boxes standing in for the glass, the board, the Pi and its power plug.

    The board is grown by board_clearance all round and the Pi by
    stack_clearance behind, so "no overlap" means the clearances are kept.
    """
    bx, by = w.board_x, w.board_y
    glass = _box(
        (bx + GLASS_INSET_LEFT, bx + GLASS_INSET_LEFT + GLASS_WIDTH),
        (by + GLASS_INSET_BOTTOM, by + GLASS_INSET_BOTTOM + GLASS_HEIGHT),
        (Z_GLASS_FRONT, Z_PCB_FRONT),
    )
    board = _box(
        (bx - BOARD_CLEARANCE, bx + BOARD_WIDTH + BOARD_CLEARANCE),
        (by - BOARD_CLEARANCE, by + BOARD_HEIGHT + BOARD_CLEARANCE),
        (Z_PCB_FRONT, Z_PCB_BACK),
    )
    pi_x = (
        bx + PI_BOSS_RIGHT_FROM_RIGHT - PI_ZERO_HOLE_TO_EDGE,
        bx + PI_BOSS_RIGHT_FROM_RIGHT + PI_BOSS_SPACING_X + PI_ZERO_HOLE_TO_EDGE,
    )
    pi_top = by + PI_BOSS_LOWER_FROM_BOTTOM + PI_BOSS_SPACING_Y + PI_ZERO_HOLE_TO_EDGE
    pi_bottom = pi_top - PI_ZERO_SHORT_SIDE
    pi_and_plug = _box(
        pi_x, (pi_bottom - PLUG_REACH_BELOW_PI, pi_top), (Z_PCB_BACK, Z_STACK_BACK)
    )
    return glass.union(board).union(pi_and_plug)


def _require_clear(part: cq.Workplane, w: Wedge, name: str) -> None:
    overlap = sum(s.Volume() for s in part.intersect(hardware(w)).solids().vals())
    if overlap > 0.5:
        raise ValueError(
            f"{name} overlaps the board, Pi or plug stand-in by {overlap:.0f} mm^3 "
            f"(face_lean_deg {w.lean_deg}, apex {math.degrees(w.apex):.0f} deg, "
            f"face_length {w.face_length}, stack_depth {STACK_DEPTH})"
        )


# ---------------------------------------------------------------------------
# Shell
# ---------------------------------------------------------------------------


def _shell_body(w: Wedge) -> cq.Workplane:
    """Outer wedge, hollowed, with the back panel's pocket cut away."""
    outer = [(0.0, 0.0), (w.face_length, 0.0), w.top, w.back_foot]

    # The top rail is everything above this line; the cavity stops here.
    rail_face = seat_point(w, BACK_RAIL_LENGTH + BACK_SEAT_LENGTH)
    fence_top_y = w.board_y + BOARD_HEIGHT + BOARD_CLEARANCE + FENCE_THICKNESS
    if rail_face[0] < fence_top_y + 0.5:
        raise ValueError(
            f"top rail comes down to {rail_face[0]:.1f} mm up the face, but the "
            f"board's top fence reaches {fence_top_y:.1f}: raise border or "
            "back_slope_deg, or shorten back_rail_length / back_seat_length"
        )
    _, cavity_toe = _hit(w.floor_inner, w.along_floor, (0.0, BEZEL_THICKNESS), (1.0, 0.0))
    cavity = [
        cavity_toe,
        (rail_face[0], BEZEL_THICKNESS),
        rail_face,
        w.seat_floor,
    ]

    # The back panel's pocket: from the rail down, the full width. Its top
    # face runs straight up from the bed, which undercuts the rail so the
    # panel's bevelled top edge tucks beneath it.
    far = w.back_length + 10
    pocket = [
        back_point(w, BACK_RAIL_LENGTH),
        back_point(w, far),
        seat_point(w, far),
        seat_point(w, BACK_RAIL_LENGTH - BACK_PANEL_THICKNESS * math.tan(w.apex)),
    ]

    body = _prism(outer, 0, w.width)
    body = body.cut(_prism(cavity, WALL_THICKNESS, w.width - WALL_THICKNESS))
    body = body.cut(_prism(pocket, -1, w.width + 1))
    return body


def _window_cutter(w: Wedge) -> cq.Workplane:
    wide = IMAGE_WIDTH + 2 * WINDOW_REVEAL
    tall = IMAGE_HEIGHT + 2 * WINDOW_REVEAL
    centre = (w.width / 2, w.face_length / 2, 0)
    if WINDOW_CHAMFER >= BEZEL_THICKNESS:
        raise ValueError(
            f"window_chamfer {WINDOW_CHAMFER} must be less than "
            f"bezel_thickness {BEZEL_THICKNESS}"
        )
    straight = (
        cq.Workplane("XY")
        .workplane(offset=-1)
        .rect(wide, tall)
        .extrude(BEZEL_THICKNESS + 2)
    )
    flare = (
        cq.Workplane("XY")
        .rect(wide + 2 * WINDOW_CHAMFER, tall + 2 * WINDOW_CHAMFER)
        .workplane(offset=WINDOW_CHAMFER)
        .rect(wide, tall)
        .loft(combine=True)
    )
    return straight.union(flare).translate(centre)


def _board_seat(w: Wedge) -> cq.Workplane:
    """Corner pads the board rests on, and the fences that locate it."""
    bx0, bx1 = w.board_x, w.board_x + BOARD_WIDTH
    by0, by1 = w.board_y, w.board_y + BOARD_HEIGHT
    out = BOARD_CLEARANCE + FENCE_THICKNESS
    glass_y0 = by0 + GLASS_INSET_BOTTOM
    glass_y1 = glass_y0 + GLASS_HEIGHT
    z_base = BEZEL_THICKNESS / 2  # start inside the face so everything fuses
    fence_top = Z_PCB_BACK + FENCE_RISE_ABOVE_BOARD

    corner_x = [(bx0 - out, bx0 + CORNER_PAD_LENGTH), (bx1 - CORNER_PAD_LENGTH, bx1 + out)]
    side_x = [(bx0 - out, bx0 - BOARD_CLEARANCE), (bx1 + BOARD_CLEARANCE, bx1 + out)]
    pad_y = [(by0 - out, glass_y0 - PAD_GAP_TO_GLASS), (glass_y1 + PAD_GAP_TO_GLASS, by1 + out)]
    fence_y = [(by0 - out, by0 - BOARD_CLEARANCE), (by1 + BOARD_CLEARANCE, by1 + out)]
    side_y = [(by0 - out, by0 + SIDE_FENCE_LENGTH), (by1 - SIDE_FENCE_LENGTH, by1 + out)]

    seat = None
    for cx, sx in zip(corner_x, side_x):
        for py, fy, sy in zip(pad_y, fence_y, side_y):
            for piece in (
                _box(cx, py, (z_base, Z_PCB_FRONT)),
                _box(cx, fy, (z_base, fence_top)),
                _box(sx, sy, (z_base, fence_top)),
            ):
                seat = piece if seat is None else seat.union(piece)
    return seat


def _clamp_posts(w: Wedge) -> Tuple[cq.Workplane, cq.Workplane]:
    """Posts beside the board for the clamp screws, and their pilot holes."""
    edge_room = w.board_x - CLAMP_POST_OFFSET - CLAMP_POST_DIAMETER / 2 - WALL_THICKNESS
    if edge_room < 0.4:
        raise ValueError(
            f"clamp post does not fit beside the board: {edge_room:.1f} mm left "
            f"between it and the side wall (clamp_post_offset {CLAMP_POST_OFFSET}, "
            f"clamp_post_diameter {CLAMP_POST_DIAMETER})"
        )
    points = _clamp_post_points(w)
    # A screwdriver comes in square to the face through the open back. The
    # floor leans over the lower part of the face, so a post too near the toe
    # has the floor in the way before the driver reaches the opening.
    for _, y in points:
        driver_edge = (y - SCREWDRIVER_RADIUS, 0.0)
        to_floor, _ = _hit(driver_edge, (0.0, 1.0), w.floor_inner, w.along_floor)
        to_opening, _ = _hit(driver_edge, (0.0, 1.0), seat_point(w, 0), w.down_back)
        if to_floor < to_opening:
            raise ValueError(
                f"clamp screw {y - w.board_y:.1f} mm up the board cannot be reached: "
                f"a screwdriver square to the face meets the floor {to_floor:.1f} mm "
                f"behind the face, before the back opening at {to_opening:.1f} "
                "(raise that entry in clamp_heights)"
            )
    z_base = BEZEL_THICKNESS / 2
    posts = (
        cq.Workplane("XY")
        .workplane(offset=z_base)
        .pushPoints(points)
        .circle(CLAMP_POST_DIAMETER / 2)
        .extrude(Z_CLAMP_POST_TOP - z_base)
    )
    holes = (
        cq.Workplane("XY")
        .workplane(offset=BLIND_HOLE_FLOOR)
        .pushPoints(points)
        .circle(SCREW_PILOT_DIAMETER / 2)
        .extrude(Z_CLAMP_POST_TOP - BLIND_HOLE_FLOOR + 1)
    )
    return posts, holes


def _back_hole(w: Wedge, x: float, start: Pt, diameter: float, depth: float) -> cq.Workplane:
    """Round hole square to the back, running into the body from `start`."""
    return (
        cq.Workplane("XY")
        .workplane(offset=-1)
        .circle(diameter / 2)
        .extrude(depth + 1)
        .rotate((0, 0, 0), (1, 0, 0), 180 - math.degrees(w.apex))
        .translate((x, start[0], start[1]))
    )


def _back_posts(w: Wedge) -> Tuple[cq.Workplane, cq.Workplane]:
    """Posts on the floor that the back panel's two screws thread into."""
    corner_angle = math.pi - w.toe - w.apex
    reach = BACK_SCREW_FROM_FLOOR * math.tan(corner_angle)
    if BACK_SCREW_HOLE_DEPTH > reach:
        raise ValueError(
            f"back_screw_hole_depth {BACK_SCREW_HOLE_DEPTH} runs out of the post "
            f"after {reach:.1f} mm: raise back_screw_from_floor {BACK_SCREW_FROM_FLOOR}"
        )
    if BACK_POST_SEAT_LENGTH <= BACK_SCREW_FROM_FLOOR + SCREW_PILOT_DIAMETER:
        raise ValueError(
            f"back_post_seat_length {BACK_POST_SEAT_LENGTH} leaves no plastic past "
            f"the screw at back_screw_from_floor {BACK_SCREW_FROM_FLOOR}"
        )
    up_back = (-w.down_back[0], -w.down_back[1])
    out_floor = (-w.into_floor[0], -w.into_floor[1])
    seat_end = _add(w.seat_floor, up_back, BACK_POST_SEAT_LENGTH)
    # The underside runs square to the back, which keeps it printable.
    _, under_end = _hit(seat_end, w.into_back, w.floor_inner, w.along_floor)
    outline = [
        _add(w.seat_floor, out_floor, 0.5),
        seat_end,
        _add(under_end, out_floor, 0.5),
    ]
    hole_start = _add(w.seat_floor, up_back, BACK_SCREW_FROM_FLOOR)

    posts = None
    holes = None
    for x in _back_screw_xs(w):
        post = _prism(outline, x - BACK_POST_WIDTH / 2, x + BACK_POST_WIDTH / 2)
        hole = _back_hole(w, x, hole_start, SCREW_PILOT_DIAMETER, BACK_SCREW_HOLE_DEPTH)
        posts = post if posts is None else posts.union(post)
        holes = hole if holes is None else holes.union(hole)
    return posts, holes


def _shell(w: Wedge) -> cq.Workplane:
    body = _shell_body(w).cut(_window_cutter(w))
    clamp_posts, clamp_holes = _clamp_posts(w)
    back_posts, back_holes = _back_posts(w)
    body = body.union(_board_seat(w)).union(clamp_posts).union(back_posts)
    body = body.cut(clamp_holes).cut(back_holes)
    _require_one_solid(body, "shell")
    _require_clear(body, w, "shell")
    return body


def shell(
    face_lean_deg: float = FACE_LEAN_DEG,
    back_slope_deg: float = BACK_SLOPE_DEG,
    border: float = BORDER,
) -> cq.Workplane:
    """
    Front face, both sides and the floor in one piece, as it prints: front
    face down on the bed, open back facing up.
    """
    return _shell(wedge(face_lean_deg, back_slope_deg, border))


def seat_coupon(border: float = BORDER) -> cq.Workplane:
    """
    Just the part of the shell the board touches: the bezel around the window,
    the corner pads and fences, and the four clamp posts. No sides, floor or
    back. Prints face-down like the shell and is built by the same code, so a
    board that fits this fits the shell.
    """
    w = wedge(FACE_LEAN_DEG, BACK_SLOPE_DEG, border)
    posts, holes = _clamp_posts(w)
    reach_x = CLAMP_POST_OFFSET + CLAMP_POST_DIAMETER / 2 + SEAT_COUPON_MARGIN
    reach_y = BOARD_CLEARANCE + FENCE_THICKNESS + SEAT_COUPON_MARGIN
    plate = _box(
        (w.board_x - reach_x, w.board_x + BOARD_WIDTH + reach_x),
        (w.board_y - reach_y, w.board_y + BOARD_HEIGHT + reach_y),
        (0, BEZEL_THICKNESS),
    )
    coupon = plate.cut(_window_cutter(w)).union(_board_seat(w)).union(posts).cut(holes)
    _require_one_solid(coupon, "seat_coupon")
    _require_clear(coupon, w, "seat_coupon")
    return coupon


# ---------------------------------------------------------------------------
# Back panel (its own frame, which is how it prints: outside face on the bed
# at Z = 0, X as in the shell frame, Y from just below the top rail downward)
# ---------------------------------------------------------------------------


def _back_panel_length(w: Wedge) -> float:
    """Y of the panel's bottom edge: just short of the desk."""
    corner = w.toe + w.apex
    stop_short = (
        BACK_PANEL_DESK_CLEARANCE + BACK_PANEL_THICKNESS * abs(math.cos(corner))
    ) / math.sin(corner)
    return w.back_length - BACK_RAIL_LENGTH - stop_short


def _back_panel(w: Wedge) -> cq.Workplane:
    t = BACK_PANEL_THICKNESS
    length = _back_panel_length(w)
    bevel = t * math.tan(w.apex)
    outline = [
        (BACK_PANEL_GAP, 0.0),
        (length, 0.0),
        (length, t),
        (BACK_PANEL_GAP - bevel, t),
    ]
    panel = _prism(outline, 0, w.width)

    screw_y = _back_screw_u(w) - BACK_RAIL_LENGTH
    holes = (
        cq.Workplane("XY")
        .workplane(offset=-1)
        .pushPoints([(x, screw_y) for x in _back_screw_xs(w)])
        .circle(SCREW_CLEARANCE_DIAMETER / 2)
        .extrude(t + 2)
    )
    notch = _box(
        (w.width / 2 - CABLE_NOTCH_WIDTH / 2, w.width / 2 + CABLE_NOTCH_WIDTH / 2),
        (length - CABLE_NOTCH_HEIGHT, length + 1),
        (-1, t + 1),
    )
    panel = panel.cut(holes).cut(notch)

    inside = WALL_THICKNESS + BOARD_CLEARANCE
    tab_x = [
        (inside, inside + BACK_TAB_THICKNESS),
        (w.width - inside - BACK_TAB_THICKNESS, w.width - inside),
    ]
    for x in tab_x:
        for where in (0.3, 0.7):
            y = where * length
            panel = panel.union(
                _box(
                    x,
                    (y - BACK_TAB_LENGTH / 2, y + BACK_TAB_LENGTH / 2),
                    (t / 2, t + BACK_TAB_HEIGHT),
                )
            )
    _require_one_solid(panel, "back_panel")
    return panel


def _in_shell_frame(w: Wedge, panel: cq.Workplane) -> cq.Workplane:
    """Move a back panel from its print frame to where it sits on the shell."""
    origin = back_point(w, BACK_RAIL_LENGTH)
    return panel.rotate((0, 0, 0), (1, 0, 0), 180 - math.degrees(w.apex)).translate(
        (0, origin[0], origin[1])
    )


def back_panel(
    face_lean_deg: float = FACE_LEAN_DEG,
    back_slope_deg: float = BACK_SLOPE_DEG,
    border: float = BORDER,
) -> cq.Workplane:
    """Removable back, as it prints: outside face down, locating tabs up."""
    w = wedge(face_lean_deg, back_slope_deg, border)
    panel = _back_panel(w)
    _require_clear(_in_shell_frame(w, panel), w, "back_panel")
    return panel


# ---------------------------------------------------------------------------
# Board clamp (its own frame, which is how it prints: the side that faces away
# from the board is on the bed; the screw hole is at the origin and the toe
# points along +X)
# ---------------------------------------------------------------------------

CLAMP_TOE_WIDTH = CLAMP_OVERLAP + BOARD_CLEARANCE + 0.5


def board_clamp() -> cq.Workplane:
    """
    One of four clamps. The flat bar screws to a post beside the board; the
    raised toe reaches down to the back of the board's edge.
    """
    tip = CLAMP_POST_OFFSET + CLAMP_OVERLAP
    toe_start = tip - CLAMP_TOE_WIDTH
    if toe_start < CLAMP_POST_DIAMETER / 2 + 0.3:
        raise ValueError(
            f"clamp toe would foul its post: toe starts {toe_start:.1f} mm from the "
            f"screw, post radius is {CLAMP_POST_DIAMETER / 2} (clamp_post_offset "
            f"{CLAMP_POST_OFFSET}, clamp_overlap {CLAMP_OVERLAP})"
        )
    half = CLAMP_WIDTH / 2
    bar = _box((-CLAMP_TAIL, tip), (-half, half), (0, CLAMP_THICKNESS))
    toe = _box(
        (toe_start, tip),
        (-half, half),
        (CLAMP_THICKNESS / 2, CLAMP_THICKNESS + CLAMP_POST_RISE_ABOVE_BOARD),
    )
    hole = (
        cq.Workplane("XY")
        .workplane(offset=-1)
        .circle(SCREW_CLEARANCE_DIAMETER / 2)
        .extrude(CLAMP_THICKNESS + 2)
    )
    clamp = bar.union(toe).cut(hole)
    _require_one_solid(clamp, "board_clamp")
    return clamp


def _clamps_in_shell_frame(w: Wedge) -> List[cq.Workplane]:
    placed = []
    seated = board_clamp().rotate((0, 0, 0), (1, 0, 0), 180).translate(
        (0, 0, Z_CLAMP_POST_TOP + CLAMP_THICKNESS)
    )
    for x, y in _clamp_post_points(w):
        toward_board = seated if x < w.width / 2 else seated.rotate((0, 0, 0), (0, 0, 1), 180)
        placed.append(toward_board.translate((x, y, 0)))
    return placed


# ---------------------------------------------------------------------------
# Assembly — everything together, standing on the desk, to look at
# ---------------------------------------------------------------------------


def _standing(w: Wedge, part: cq.Workplane) -> cq.Workplane:
    """Shell frame to the desk: floor on Z = 0, front toward -Y, X left to right."""
    return (
        part.rotate((0, 0, 0), (0, 0, 1), 180)
        .rotate((0, 0, 0), (1, 0, 0), -(90 + w.lean_deg))
        .translate((w.width, 0, 0))
    )


def assembly(
    face_lean_deg: float = FACE_LEAN_DEG,
    back_slope_deg: float = BACK_SLOPE_DEG,
    border: float = BORDER,
) -> cq.Workplane:
    """Shell, back panel and the four clamps in place. Not a print."""
    w = wedge(face_lean_deg, back_slope_deg, border)
    parts = [_shell(w), _in_shell_frame(w, _back_panel(w))] + _clamps_in_shell_frame(w)
    for part in parts[1:]:
        _require_clear(part, w, "assembly part")
    solids = [_standing(w, part).val() for part in parts]
    return cq.Workplane("XY").newObject([cq.Compound.makeCompound(solids)])


# ---------------------------------------------------------------------------
# Stage registry — maps CLI names to builder functions
# ---------------------------------------------------------------------------

STAGES = {
    "fit_plate": fit_plate,
    "seat_coupon": seat_coupon,
    "shell": shell,
    "back_panel": back_panel,
    "board_clamp": board_clamp,
    "assembly": assembly,
}


# ---------------------------------------------------------------------------
# CLI parameters — each becomes a --flag that overrides config for one run
# ---------------------------------------------------------------------------

PARAMS = {
    "board_width": (BOARD_WIDTH, "Board width (X)"),
    "board_height": (BOARD_HEIGHT, "Board height (Y)"),
    "fit_plate_thickness": (FIT_PLATE_THICKNESS, "Fit-check plate thickness"),
    "fit_hole_diameter": (FIT_HOLE_DIAMETER, "Sight hole over each M2 corner hole"),
    "face_lean_deg": (FACE_LEAN_DEG, "Front face lean back from vertical"),
    "back_slope_deg": (BACK_SLOPE_DEG, "Back lean in toward the top, from vertical"),
    "border": (BORDER, "Image to the outer edge of the front, all four sides"),
}


if __name__ == "__main__":
    run(__file__, STAGES, PARAMS)
