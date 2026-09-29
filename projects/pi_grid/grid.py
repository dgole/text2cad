#!/usr/bin/env python3
"""
pi_grid — the decimal digits of pi as a relief grid

Description:
    A flat plate with the first N*N decimals of pi (1 4 1 5 9 ...) laid out
    in an N x N grid. Each digit's glyph rises straight out of the plate to
    a height proportional to its value; zeros are engraved into the plate.
    The digits are computed at runtime, so changing grid_size re-plans the
    whole piece.

Usage:
    python grid.py ladder                  # 0-9 coupon: every glyph, every height
    python grid.py panel                   # the full grid
    python grid.py panel --grid-size 12    # 144 digits
    python grid.py panel --font Impact --font-kind regular
    python grid.py panel --raised-from 5 --plate-thickness 6 --engrave-depth-max 4.5
"""

from __future__ import annotations

import sys
from decimal import Decimal, getcontext
from pathlib import Path
from typing import List, Sequence

# Add repo root to path so we can import cad.*
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import cadquery as cq  # noqa: E402
from cad.cli import load_config, run  # noqa: E402
from cad.geometry import filleted_box  # noqa: E402

# ---------------------------------------------------------------------------
# Load config — single source of truth for all parts in this project
# ---------------------------------------------------------------------------

CFG = load_config(__file__)

GRID_SIZE = CFG["grid_size"]
CELL_PITCH = CFG["cell_pitch"]
PLATE_MARGIN = CFG["plate_margin"]
PLATE_THICKNESS = CFG["plate_thickness"]
PLATE_CORNER_FILLET = CFG["plate_corner_fillet"]

FONT = CFG["font"]
FONT_KIND = CFG["font_kind"]
GLYPH_SIZE = CFG["glyph_size"]
GLYPH_CLEARANCE = CFG["glyph_clearance"]

DIGIT_HEIGHT_MAX = CFG["digit_height_max"]
HEIGHT_CURVE_EXPONENT = CFG["height_curve_exponent"]
RAISED_FROM = CFG["raised_from"]
ENGRAVE_DEPTH_MAX = CFG["engrave_depth_max"]
ENGRAVE_FLOOR_MIN = CFG["engrave_floor_min"]

LADDER_COLUMNS = CFG["ladder_columns"]


# ---------------------------------------------------------------------------
# The digits
# ---------------------------------------------------------------------------

def pi_decimals(count: int) -> str:
    """
    The first `count` digits of pi after the decimal point, computed with
    Machin's formula: pi = 16 atan(1/5) - 4 atan(1/239).

    Computed rather than typed so the grid can be any size and no digit can
    be mistyped.
    """
    getcontext().prec = count + 20  # guard digits against rounding at the tail

    def atan_inv(n: int) -> Decimal:
        x = Decimal(1) / n
        x2 = x * x
        total, term, k, sign = Decimal(0), x, 1, 1
        while term:  # terms shrink to exactly 0 at the working precision
            total += sign * term / k
            term *= x2
            k += 2
            sign = -sign
        return total

    pi = 16 * atan_inv(5) - 4 * atan_inv(239)
    digits = str(pi).replace(".", "")
    assert digits.startswith("314159"), digits[:6]
    return digits[1:count + 1]


def digit_level(d: int, raised_from: int = RAISED_FROM,
                height_max: float = DIGIT_HEIGHT_MAX,
                depth_max: float = ENGRAVE_DEPTH_MAX,
                exponent: float = HEIGHT_CURVE_EXPONENT) -> float:
    """
    Height of digit d relative to the plate top: positive is raised,
    negative is engraved.

    Digits from `raised_from` to 9 are raised in equal steps up to
    height_max at 9. Digits below it are engraved in equal steps down to
    depth_max at 0. With raised_from = 1 that is the classic layout (only
    zeros engraved); with raised_from = 5 the plate top splits the digits
    in half. The exponent bends both ladders the same way.
    """
    if d >= raised_from:
        return height_max * ((d - raised_from + 1) / (10 - raised_from)) ** exponent
    return -depth_max * ((raised_from - d) / raised_from) ** exponent


# ---------------------------------------------------------------------------
# Geometry
# ---------------------------------------------------------------------------

def glyph(d: int, size: float, height: float, font: str, kind: str) -> cq.Workplane:
    """
    One digit's glyph as a solid of the given height with its base on Z=0,
    centred on the origin by its ink (bounding box), not its advance width,
    so a narrow 1 sits in the middle of its cell like an 8 does.
    """
    body = cq.Workplane("XY").text(
        str(d), size, height, font=font, kind=kind,
        halign="center", valign="center",
    )
    bb = body.val().BoundingBox()
    return body.translate((-bb.center.x, -bb.center.y, -bb.zmin))


def check_glyph_fits(size: float, pitch: float, clearance: float,
                     font: str, kind: str) -> None:
    """Every digit's ink must stay `clearance` inside its cell boundary."""
    room = pitch - 2 * clearance
    for d in range(10):
        bb = glyph(d, size, 1.0, font, kind).val().BoundingBox()
        if bb.xlen > room or bb.ylen > room:
            raise ValueError(
                f"digit {d} in {font} {kind} at glyph_size {size} is "
                f"{bb.xlen:.1f} x {bb.ylen:.1f} mm of ink but only {room:.1f} mm "
                f"fits in a {pitch} mm cell with {clearance} mm clearance"
            )


def digit_grid(
    digits: str,
    columns: int,
    pitch: float,
    margin: float,
    plate_thickness: float,
    corner_fillet: float,
    glyph_size: float,
    clearance: float,
    font: str,
    kind: str,
    raised_from: int,
    height_max: float,
    depth_max: float,
    exponent: float,
    floor_min: float,
) -> cq.Workplane:
    """
    Lay `digits` out in rows of `columns` on a filleted plate. Digits at or
    above `raised_from` are raised, the rest engraved. Cell (0, 0) is the
    top-left.
    """
    if not 1 <= raised_from <= 9:
        raise ValueError(f"raised_from must be 1..9, got {raised_from}")
    if plate_thickness - depth_max < floor_min:
        raise ValueError(
            f"engrave_depth_max {depth_max} leaves "
            f"{plate_thickness - depth_max:.2f} mm of plate under a zero, "
            f"less than engrave_floor_min {floor_min}"
        )
    check_glyph_fits(glyph_size, pitch, clearance, font, kind)

    rows = -(-len(digits) // columns)
    width = columns * pitch + 2 * margin
    depth = rows * pitch + 2 * margin
    plate = filleted_box(width, depth, plate_thickness, fillet=corner_fillet)

    # Cell centres: column 0 at the left (-X), row 0 at the top (+Y).
    x0 = -(columns - 1) * pitch / 2
    y0 = (rows - 1) * pitch / 2

    raised: List[cq.Workplane] = []
    engraved: List[cq.Workplane] = []
    for i, ch in enumerate(digits):
        d = int(ch)
        x = x0 + (i % columns) * pitch
        y = y0 - (i // columns) * pitch
        level = digit_level(d, raised_from, height_max, depth_max, exponent)
        if level < 0:
            g = glyph(d, glyph_size, -level, font, kind)
            engraved.append(g.translate((x, y, plate_thickness + level)))
        else:
            g = glyph(d, glyph_size, level, font, kind)
            raised.append(g.translate((x, y, plate_thickness)))

    # One boolean each way, not one per digit: fusing a hundred glyphs one at
    # a time against an ever more complex plate took two minutes; two
    # booleans take seconds. Engrave first while the plate is still simple.
    # The glyphs never overlap each other, so the fuse can be glued.
    body = plate
    if engraved:
        body = body.cut(cq.Workplane("XY").add([g.val() for g in engraved]))
    if raised:
        body = body.union(cq.Workplane("XY").add([g.val() for g in raised]), glue=True)

    assert len(body.solids().vals()) == 1, "grid is not a single solid"
    assert body.val().isValid(), "grid is not a valid solid"
    return body


# ---------------------------------------------------------------------------
# Build stages
# ---------------------------------------------------------------------------

def _grid_kwargs(cell_pitch, plate_margin, plate_thickness, plate_corner_fillet,
                 glyph_size, glyph_clearance, font, font_kind, raised_from,
                 digit_height_max, engrave_depth_max, height_curve_exponent,
                 engrave_floor_min) -> dict:
    return dict(
        pitch=cell_pitch, margin=plate_margin, plate_thickness=plate_thickness,
        corner_fillet=plate_corner_fillet, glyph_size=glyph_size,
        clearance=glyph_clearance, font=font, kind=font_kind,
        raised_from=int(raised_from), height_max=digit_height_max,
        depth_max=engrave_depth_max, exponent=height_curve_exponent,
        floor_min=engrave_floor_min,
    )


def ladder(
    ladder_columns=LADDER_COLUMNS,
    cell_pitch=CELL_PITCH,
    plate_margin=PLATE_MARGIN,
    plate_thickness=PLATE_THICKNESS,
    plate_corner_fillet=PLATE_CORNER_FILLET,
    glyph_size=GLYPH_SIZE,
    glyph_clearance=GLYPH_CLEARANCE,
    font=FONT,
    font_kind=FONT_KIND,
    raised_from=RAISED_FROM,
    digit_height_max=DIGIT_HEIGHT_MAX,
    engrave_depth_max=ENGRAVE_DEPTH_MAX,
    height_curve_exponent=HEIGHT_CURVE_EXPONENT,
    engrave_floor_min=ENGRAVE_FLOOR_MIN,
) -> cq.Workplane:
    """Test coupon: the digits 0-9 in order, so every glyph is seen at its height."""
    return digit_grid("0123456789", int(ladder_columns), **_grid_kwargs(
        cell_pitch, plate_margin, plate_thickness, plate_corner_fillet,
        glyph_size, glyph_clearance, font, font_kind, raised_from,
        digit_height_max, engrave_depth_max, height_curve_exponent,
        engrave_floor_min))


def panel(
    grid_size=GRID_SIZE,
    cell_pitch=CELL_PITCH,
    plate_margin=PLATE_MARGIN,
    plate_thickness=PLATE_THICKNESS,
    plate_corner_fillet=PLATE_CORNER_FILLET,
    glyph_size=GLYPH_SIZE,
    glyph_clearance=GLYPH_CLEARANCE,
    font=FONT,
    font_kind=FONT_KIND,
    raised_from=RAISED_FROM,
    digit_height_max=DIGIT_HEIGHT_MAX,
    engrave_depth_max=ENGRAVE_DEPTH_MAX,
    height_curve_exponent=HEIGHT_CURVE_EXPONENT,
    engrave_floor_min=ENGRAVE_FLOOR_MIN,
) -> cq.Workplane:
    """The full grid: the first grid_size^2 decimals of pi."""
    n = int(grid_size)
    return digit_grid(pi_decimals(n * n), n, **_grid_kwargs(
        cell_pitch, plate_margin, plate_thickness, plate_corner_fillet,
        glyph_size, glyph_clearance, font, font_kind, raised_from,
        digit_height_max, engrave_depth_max, height_curve_exponent,
        engrave_floor_min))


# ---------------------------------------------------------------------------
# Stage registry and CLI parameters
# ---------------------------------------------------------------------------

STAGES = {
    "ladder": ladder,
    "panel": panel,
}

PARAMS = {
    "grid_size": (GRID_SIZE, "Digits per side of the panel", int),
    "ladder_columns": (LADDER_COLUMNS, "Digits per row of the ladder coupon", int),
    "cell_pitch": (CELL_PITCH, "Digit spacing, centre to centre"),
    "plate_margin": (PLATE_MARGIN, "Outer cell edge to plate edge"),
    "plate_thickness": (PLATE_THICKNESS, "Plate thickness"),
    "plate_corner_fillet": (PLATE_CORNER_FILLET, "Plate corner radius"),
    "font": (FONT, "Font family name", str),
    "font_kind": (FONT_KIND, "regular, bold or italic", str),
    "glyph_size": (GLYPH_SIZE, "Font em size"),
    "glyph_clearance": (GLYPH_CLEARANCE, "Min gap between ink and cell edge"),
    "raised_from": (RAISED_FROM, "Lowest digit that is raised; below it, engraved", int),
    "digit_height_max": (DIGIT_HEIGHT_MAX, "Height of a 9 above the plate"),
    "engrave_depth_max": (ENGRAVE_DEPTH_MAX, "Depth of a 0 below the plate"),
    "height_curve_exponent": (HEIGHT_CURVE_EXPONENT, "Height curve; 1 = linear"),
    "engrave_floor_min": (ENGRAVE_FLOOR_MIN, "Min plate left under a zero"),
}


if __name__ == "__main__":
    run(__file__, STAGES, PARAMS)
