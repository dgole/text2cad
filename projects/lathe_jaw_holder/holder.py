#!/usr/bin/env python3
"""
Lathe jaw holder — wall-mounted zigzag ledges for midi-lathe chuck jaws.

Description:
    A flat plate with two rows of 45-degree zigzag walls. Screwed to a wall,
    the walls become horizontal V-shaped ledges; a chuck jaw rests in each V.
    Triangular cutouts lighten the plate between the ledges. Parametric
    rebuild of reference/midi_lathe_jaw_holder_v2.stl — the point of the
    rebuild is to make ledge_projection (how far the ledges stick out) a knob.

    Printed flat, plate down, walls up. Nothing hangs below the plate.

Usage:
    python holder.py holder                        # full part, reference dims
    python holder.py holder --ledge-projection 38  # longer ledges
    python holder.py cradle                        # one V test coupon
"""

from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import List, Sequence, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import cadquery as cq  # noqa: E402
from cad.cli import load_config, run  # noqa: E402
from cad.geometry import on_build_plate  # noqa: E402

CFG = load_config(__file__)

LEDGE_PROJECTION = CFG["ledge_projection"]
LEDGE_THICKNESS = CFG["ledge_thickness"]
LEG_LENGTH = CFG["leg_length"]
V_ANGLE = CFG["v_included_angle_deg"]
CRADLES_PER_ROW = CFG["cradles_per_row"]
ROWS = CFG["rows"]
ROW_PITCH = CFG["row_pitch"]

PLATE_THICKNESS = CFG["plate_thickness"]
PLATE_HEIGHT = CFG["plate_height"]
CUTOUT_MARGIN = CFG["cutout_margin"]
BASE_FILLET = CFG["base_fillet"]

HOLE_DIAMETER = CFG["mount_hole_diameter"]
HOLE_INSET = CFG["mount_hole_inset"]

Point = Tuple[float, float]


# ---------------------------------------------------------------------------
# 2D helpers
# ---------------------------------------------------------------------------

def inset_convex(poly: Sequence[Point], margin: float) -> List[Point]:
    """Shrink a convex, counter-clockwise polygon by `margin` on every edge.

    Returns [] if the polygon collapses (margin larger than the shape)."""
    n = len(poly)
    lines = []  # (nx, ny, c): inward-offset edge line  nx*x + ny*y = c
    for i in range(n):
        (x0, y0), (x1, y1) = poly[i], poly[(i + 1) % n]
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy)
        nx, ny = dy / length, -dx / length          # outward normal for CCW
        lines.append((nx, ny, nx * x0 + ny * y0 - margin))
    out: List[Point] = []
    for i in range(n):
        a1, b1, c1 = lines[i - 1]
        a2, b2, c2 = lines[i]
        det = a1 * b2 - a2 * b1
        if abs(det) < 1e-9:
            return []
        out.append(((c1 * b2 - c2 * b1) / det, (a1 * c2 - a2 * c1) / det))
    # collapsed polygons come out with the wrong winding
    area = sum(out[i][0] * out[(i + 1) % n][1] - out[(i + 1) % n][0] * out[i][1]
               for i in range(n)) / 2
    return out if area > 1e-6 else []


def dist_point_polyline(p: Point, pts: Sequence[Point]) -> float:
    """Distance from a point to an open polyline."""
    best = float("inf")
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        dx, dy = x1 - x0, y1 - y0
        t = max(0.0, min(1.0, ((p[0] - x0) * dx + (p[1] - y0) * dy) / (dx * dx + dy * dy)))
        best = min(best, math.hypot(p[0] - (x0 + t * dx), p[1] - (y0 + t * dy)))
    return best


def dist_point_polygon(p: Point, poly: Sequence[Point]) -> float:
    """Distance from a point to a convex CCW polygon; 0 if inside."""
    n = len(poly)
    inside = True
    best = float("inf")
    for i in range(n):
        (x0, y0), (x1, y1) = poly[i], poly[(i + 1) % n]
        dx, dy = x1 - x0, y1 - y0
        cross = dx * (p[1] - y0) - dy * (p[0] - x0)
        if cross < 0:
            inside = False
        t = max(0.0, min(1.0, ((p[0] - x0) * dx + (p[1] - y0) * dy) / (dx * dx + dy * dy)))
        best = min(best, math.hypot(p[0] - (x0 + t * dx), p[1] - (y0 + t * dy)))
    return 0.0 if inside else best


# ---------------------------------------------------------------------------
# Layout
# ---------------------------------------------------------------------------

class Layout:
    """Everything derived from config, in one place.

    Plate corner at the origin, plate in +X/+Y, plate top at z = plate_thickness.
    Each row is a zigzag whose *upper* face (the V cradle side, toward +Y)
    runs peak, valley, peak, ... starting at x = 0. The lower face is the
    same polyline shifted down by the wall's vertical thickness."""

    def __init__(self, cradles: int, rows: int, plate_height: float,
                 leg_length: float = LEG_LENGTH, v_angle: float = V_ANGLE,
                 thickness: float = LEDGE_THICKNESS, row_pitch: float = ROW_PITCH):
        half = math.radians(v_angle) / 2
        self.run = leg_length * math.sin(half)    # x travel per leg
        self.rise = leg_length * math.cos(half)   # y travel per leg
        self.t_y = thickness / math.sin(half)     # wall thickness measured along Y
        self.cradles = int(cradles)
        self.rows = int(rows)
        self.row_pitch = row_pitch
        self.plate_width = 2 * self.cradles * self.run
        self.plate_height = plate_height

        top_of_walls = self.t_y + (self.rows - 1) * row_pitch + self.rise
        if top_of_walls > plate_height + 1e-6:
            raise ValueError(
                f"walls reach y={top_of_walls:.2f} but plate_height is {plate_height:.2f}")
        if self.rows > 1 and row_pitch < self.rise + self.t_y:
            raise ValueError(
                f"row_pitch {row_pitch:.2f} < one row's height {self.rise + self.t_y:.2f}: rows overlap")

    def upper_face(self, row: int) -> List[Point]:
        base = self.t_y + row * self.row_pitch
        return [(i * self.run, base + (self.rise if i % 2 == 0 else 0.0))
                for i in range(2 * self.cradles + 1)]

    def wall_polygon(self, row: int) -> List[Point]:
        upper = self.upper_face(row)
        lower = [(x, y - self.t_y) for x, y in upper]
        return upper + lower[::-1]

    def cutout_triangles(self) -> List[List[Point]]:
        """Triangles (CCW) enclosed between a row's faces and the horizontal
        through its peaks/valleys, before any inset: the V above each valley
        and the ^ below each peak, clipped to the plate."""
        tris: List[List[Point]] = []
        w = self.plate_width
        for row in range(self.rows):
            up = self.upper_face(row)
            y_valley, y_peak = up[1][1], up[0][1]
            for i in range(1, 2 * self.cradles, 2):          # V cradles
                xv = up[i][0]
                tris.append([(xv, y_valley), (xv + self.run, y_peak), (xv - self.run, y_peak)])
            lo_valley, lo_peak = y_valley - self.t_y, y_peak - self.t_y
            for i in range(0, 2 * self.cradles + 1, 2):      # ^ under peaks
                xp = up[i][0]
                x0, x1 = max(0.0, xp - self.run), min(w, xp + self.run)
                if xp <= 0:
                    tri = [(0.0, lo_valley), (x1, lo_valley), (0.0, lo_peak)]
                elif xp >= w:
                    tri = [(x0, lo_valley), (w, lo_valley), (w, lo_peak)]
                else:
                    tri = [(x0, lo_valley), (x1, lo_valley), (xp, lo_peak)]
                tris.append(tri)
        return tris

    def hole_centres(self) -> List[Point]:
        w, h, d = self.plate_width, self.plate_height, HOLE_INSET
        return [(d, d), (w - d, d), (d, h - d), (w - d, h - d)]


# ---------------------------------------------------------------------------
# Solid builder
# ---------------------------------------------------------------------------

def build(layout: Layout, projection: float, holes: bool, cutouts: bool,
          plate_thickness: float = PLATE_THICKNESS, margin: float = CUTOUT_MARGIN,
          fillet: float = BASE_FILLET, hole_diameter: float = HOLE_DIAMETER) -> cq.Workplane:
    w, h = layout.plate_width, layout.plate_height
    body = cq.Workplane("XY").box(w, h, plate_thickness, centered=False)

    for row in range(layout.rows):
        wall = (cq.Workplane("XY", origin=(0, 0, plate_thickness))
                .polyline(layout.wall_polygon(row)).close().extrude(projection))
        body = body.union(wall)

    if fillet > 0:
        # Fillet only where a ledge's *lower* face meets the plate: wall-mounted,
        # that face is the underside of the ledge and the fillet is its gusset.
        # The cradle face stays sharp so a jaw sits flush in the corner.
        # Done before cutting so cutout rims are untouched.
        eps = 0.01
        lower_faces = [[(x, y - layout.t_y) for x, y in layout.upper_face(r)]
                       for r in range(layout.rows)]

        def on_lower_face(edge: cq.Edge) -> bool:
            c = edge.Center()
            return any(dist_point_polyline((c.x, c.y), face) < eps for face in lower_faces)

        base_edges = body.edges(cq.selectors.BoxSelector(
            (eps, eps, plate_thickness - eps), (w - eps, h - eps, plate_thickness + eps)))
        body = body.newObject([e for e in base_edges.vals() if on_lower_face(e)]).fillet(fillet)
        # A fillet ending on the plate's side face bulges a fraction past it.
        body = body.intersect(cq.Workplane("XY").box(w, h, plate_thickness + projection, centered=False))

    hole_r = hole_diameter / 2
    centres = layout.hole_centres()
    if holes:
        for c in centres:
            _check_hole_clear(layout, c, hole_r)
        body = body.cut(cq.Workplane("XY").pushPoints(centres).circle(hole_r)
                        .extrude(plate_thickness))

    if cutouts:
        for tri in layout.cutout_triangles():
            shrunk = inset_convex(tri, margin)
            if not shrunk:
                continue
            if holes and any(dist_point_polygon(c, shrunk) < hole_r + margin for c in centres):
                continue
            body = body.cut(cq.Workplane("XY").polyline(shrunk).close().extrude(plate_thickness))

    return on_build_plate(body)


def _check_hole_clear(layout: Layout, c: Point, hole_r: float) -> None:
    """Raise if a mounting hole would break into a ledge wall."""
    for row in range(layout.rows):
        up = layout.upper_face(row)
        lo = [(x, y - layout.t_y) for x, y in up]
        for i in range(len(up) - 1):
            quad = [up[i], lo[i], lo[i + 1], up[i + 1]]
            # orient CCW
            area = sum(quad[k][0] * quad[(k + 1) % 4][1] - quad[(k + 1) % 4][0] * quad[k][1]
                       for k in range(4))
            if area < 0:
                quad = quad[::-1]
            gap = dist_point_polygon(c, quad)
            if gap < hole_r:
                raise ValueError(
                    f"mount hole at {c} (r={hole_r:.2f}) is {gap:.2f} from a row {row + 1} ledge wall; "
                    f"raise plate_height or mount_hole_inset")


# ---------------------------------------------------------------------------
# Build stages
# ---------------------------------------------------------------------------

def holder(ledge_projection: float = LEDGE_PROJECTION,
           cradles_per_row: int = CRADLES_PER_ROW, rows: int = ROWS,
           plate_height: float = PLATE_HEIGHT) -> cq.Workplane:
    """The full holder: plate, all rows of ledges, cutouts, mounting holes."""
    layout = Layout(cradles_per_row, rows, plate_height)
    return build(layout, ledge_projection, holes=True, cutouts=True)


def cradle(ledge_projection: float = LEDGE_PROJECTION) -> cq.Workplane:
    """Test coupon: a single V cradle on a minimal plate. Hang one jaw on it."""
    layout = Layout(1, 1, LEDGE_THICKNESS / math.sin(math.radians(V_ANGLE) / 2)
                    + LEG_LENGTH * math.cos(math.radians(V_ANGLE) / 2) + CUTOUT_MARGIN)
    return build(layout, ledge_projection, holes=False, cutouts=True)


STAGES = {
    "cradle": cradle,
    "holder": holder,
}

PARAMS = {
    "ledge_projection": (LEDGE_PROJECTION, "How far the ledges stick out from the plate"),
    "cradles_per_row": (CRADLES_PER_ROW, "V cradles per zigzag row", int),
    "rows": (ROWS, "Number of zigzag rows", int),
    "plate_height": (PLATE_HEIGHT, "Plate size across the rows"),
}

if __name__ == "__main__":
    run(__file__, STAGES, PARAMS)
