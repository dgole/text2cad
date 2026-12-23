#!/usr/bin/env python3
"""
pottery_stamp — a potter's mark stamp with a parametric body and a
pluggable mark: text in any installed font, or artwork from an SVG or DXF.

The mark is mirrored on the stamping face so the impression in clay reads
correctly. The base carries an engraved preview that reads the way the
impression will. Prints face-up, handle on the bed, no supports.

The stamps come as a set, one per row of stamp_set in config.json, each
with a thin face coupon for testing the mark in clay before the full print.

Usage:
    python stamp.py face_small                # face coupon of the small stamp
    python stamp.py stamp_medium              # the full medium stamp
    python stamp.py sample_art                # face coupon built from artwork/sample_mark.svg
    python stamp.py sample_vase               # face coupon built from artwork/sample_vase.svg
    python stamp.py face_medium --stroke-width 0.8
    python stamp.py face_medium --design-source text --text "JM" --font Rockwell --font-kind bold
    python stamp.py stamp_large --face-shape square --face-size 36
"""

from __future__ import annotations

import functools
import math
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

# Add repo root to path so we can import cad.*
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import cadquery as cq  # noqa: E402
import numpy as np  # noqa: E402
from OCP.BRepClass import BRepClass_FaceClassifier  # noqa: E402
from OCP.gp import gp_Pnt  # noqa: E402
from OCP.TopAbs import TopAbs_IN, TopAbs_ON  # noqa: E402

from cad.cli import load_config, run  # noqa: E402

PROJECT_DIR = Path(__file__).resolve().parent

# ---------------------------------------------------------------------------
# Load config — single source of truth for all parts in this project
# ---------------------------------------------------------------------------

CFG = load_config(__file__)

STAMP_SET = {name: row for name, row in CFG["stamp_set"].items() if not name.startswith("_")}

FACE_SHAPE = CFG["face_shape"]
FACE_CORNER_FILLET = CFG["face_corner_fillet"]
FACE_EDGE_CHAMFER = CFG["face_edge_chamfer"]

BODY_HEIGHT = CFG["body_height"]
WAIST_DEPTH = CFG["waist_depth"]
WAIST_BOTTOM = CFG["waist_bottom"]
WAIST_TOP = CFG["waist_top"]
BASE_EDGE_FILLET = CFG["base_edge_fillet"]
ORIENTATION_GROOVE_RADIUS = CFG["orientation_groove_radius"]

RELIEF_EDGE_CHAMFER = CFG["relief_edge_chamfer"]
MIRROR_DESIGN = CFG["mirror_design"]

DESIGN_MARGIN = CFG["design_margin"]
DESIGN_SCALE = CFG["design_scale"]
DESIGN_EMBOLDEN = CFG["design_embolden"]
BASE_PREVIEW_DEPTH = CFG["base_preview_depth"]

LOCK_NUB_PROTRUSION = CFG["lock_nub_protrusion"]
LOCK_NUB_WIDTH = CFG["lock_nub_width"]
LOCK_NUB_THICKNESS = CFG["lock_nub_thickness"]
LOCK_NUB_SETBACK = CFG["lock_nub_setback"]

DESIGN = CFG["design"]
DESIGN_SOURCE = DESIGN["source"]
DESIGN_TEXT = DESIGN["text"]
DESIGN_FONT = DESIGN["font"]
DESIGN_FONT_KIND = DESIGN["font_kind"]
DESIGN_FONT_PATH = DESIGN["font_path"]
DESIGN_FILE = DESIGN["file"]

SAMPLE_ART_FILE = CFG["sample_art_file"]
SAMPLE_VASE_FILE = CFG["sample_vase_file"]
FACE_COUPON_THICKNESS = CFG["face_coupon_thickness"]

# Text is generated at this em size and then scaled to fit the face. Large
# enough that OCC's glyph tolerances are negligible after scaling.
TEXT_NOMINAL_SIZE = 20.0

# The two demo marks are built on this stamp's face.
SAMPLE_VARIANT = "medium"

# Centreline artwork is thickened on a grid of this pitch (mm) and the
# outline read off it to this tolerance (mm). Both are far below what a
# 0.4 mm nozzle can show.
STROKE_GRID = 0.02
STROKE_TOLERANCE = 0.004



# ---------------------------------------------------------------------------
# SVG import — a small parser for the subset a mark needs
# ---------------------------------------------------------------------------
#
# Supported: <path>, <rect> (with rx/ry), <circle>, <ellipse>, <polygon>,
# <polyline>, nested <g>, and transform= with translate/scale/rotate/
# skewX/skewY/matrix. Every subpath is treated as closed. Strokes, fills,
# <use>, <text> and clipping are ignored: export the mark as plain filled
# outlines (Inkscape: Path > Object to Path, then Path > Stroke to Path).
#
# Curves come through as real curves (lines, circular arcs, beziers), not
# polylines, so the relief has as few faces as a font glyph and its edges
# can be chamfered. Elliptical arcs, and circular ones under a non-uniform
# scale or skew, become splines through sampled points.

_SVG_NS = "{http://www.w3.org/2000/svg}"
_NUM = r"[-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?"
_PATH_TOKEN = re.compile(r"[MmLlHhVvCcSsQqTtAaZz]|" + _NUM)
_ARGC = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "S": 4, "Q": 4, "T": 2, "A": 7, "Z": 0}
_ARC_SPLINE_SAMPLES = 8

Point = Tuple[float, float]
Matrix = Tuple[float, float, float, float, float, float]  # a b c d e f, SVG order
# A path segment: ("L", p0, p1), ("C", p0, c1, c2, p1), or
# ("A", p0, rx, ry, rotation_deg, large_arc, sweep, p1).
Segment = tuple

_IDENTITY: Matrix = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
_FLIP_Y: Matrix = (1.0, 0.0, 0.0, -1.0, 0.0, 0.0)


def _mat_mul(m: Matrix, n: Matrix) -> Matrix:
    """m * n: apply n first, then m (SVG's nesting order)."""
    a, b, c, d, e, f = m
    a2, b2, c2, d2, e2, f2 = n
    return (
        a * a2 + c * b2, b * a2 + d * b2,
        a * c2 + c * d2, b * c2 + d * d2,
        a * e2 + c * f2 + e, b * e2 + d * f2 + f,
    )


def _mat_apply(m: Matrix, p: Point) -> Point:
    a, b, c, d, e, f = m
    x, y = p
    return (a * x + c * y + e, b * x + d * y + f)


def _is_similarity(m: Matrix) -> bool:
    """Rotation, uniform scale, reflection and translation only: circles stay circles."""
    a, b, c, d, _, _ = m
    return (abs(a * c + b * d) < 1e-9
            and abs((a * a + b * b) - (c * c + d * d)) < 1e-9 * max(1.0, a * a + b * b))


def _parse_transform(text: Optional[str]) -> Matrix:
    m = _IDENTITY
    if not text:
        return m
    for name, body in re.findall(r"(\w+)\s*\(([^)]*)\)", text):
        v = [float(x) for x in re.findall(_NUM, body)]
        if name == "translate":
            t: Matrix = (1, 0, 0, 1, v[0], v[1] if len(v) > 1 else 0.0)
        elif name == "scale":
            t = (v[0], 0, 0, v[1] if len(v) > 1 else v[0], 0, 0)
        elif name == "rotate":
            r = math.radians(v[0])
            t = (math.cos(r), math.sin(r), -math.sin(r), math.cos(r), 0, 0)
            if len(v) == 3:  # rotate about a point
                cx, cy = v[1], v[2]
                t = _mat_mul(_mat_mul((1, 0, 0, 1, cx, cy), t), (1, 0, 0, 1, -cx, -cy))
        elif name == "skewX":
            t = (1, 0, math.tan(math.radians(v[0])), 1, 0, 0)
        elif name == "skewY":
            t = (1, math.tan(math.radians(v[0])), 0, 1, 0, 0)
        elif name == "matrix":
            t = tuple(v[:6])  # type: ignore[assignment]
        else:
            raise ValueError(f"SVG transform '{name}' is not supported")
        m = _mat_mul(m, t)
    return m


def _arc_points(p0: Point, rx: float, ry: float, rot_deg: float, large: bool, sweep: bool,
                p1: Point, n: int) -> List[Point]:
    """Sample an SVG elliptical arc (W3C SVG 1.1 appendix F.6.5), excluding its start."""
    if p0 == p1:
        return []
    if rx == 0 or ry == 0:
        return [p1]
    rx, ry = abs(rx), abs(ry)
    phi = math.radians(rot_deg)
    cos_p, sin_p = math.cos(phi), math.sin(phi)
    dx, dy = (p0[0] - p1[0]) / 2, (p0[1] - p1[1]) / 2
    x1p = cos_p * dx + sin_p * dy
    y1p = -sin_p * dx + cos_p * dy
    lam = (x1p / rx) ** 2 + (y1p / ry) ** 2
    if lam > 1:  # radii too small: scale up to the smallest that fits
        s = math.sqrt(lam)
        rx, ry = rx * s, ry * s
    num = rx * rx * ry * ry - rx * rx * y1p * y1p - ry * ry * x1p * x1p
    den = rx * rx * y1p * y1p + ry * ry * x1p * x1p
    coef = math.sqrt(max(num / den, 0.0)) * (-1 if large == sweep else 1)
    cxp = coef * rx * y1p / ry
    cyp = -coef * ry * x1p / rx
    cx = cos_p * cxp - sin_p * cyp + (p0[0] + p1[0]) / 2
    cy = sin_p * cxp + cos_p * cyp + (p0[1] + p1[1]) / 2

    def angle(ux: float, uy: float, vx: float, vy: float) -> float:
        dot = ux * vx + uy * vy
        mag = math.hypot(ux, uy) * math.hypot(vx, vy)
        a = math.acos(max(-1.0, min(1.0, dot / mag)))
        return -a if ux * vy - uy * vx < 0 else a

    theta1 = angle(1, 0, (x1p - cxp) / rx, (y1p - cyp) / ry)
    dtheta = angle((x1p - cxp) / rx, (y1p - cyp) / ry, (-x1p - cxp) / rx, (-y1p - cyp) / ry)
    if not sweep and dtheta > 0:
        dtheta -= 2 * math.pi
    elif sweep and dtheta < 0:
        dtheta += 2 * math.pi

    out = []
    for i in range(1, n + 1):
        t = theta1 + dtheta * i / n
        x = cos_p * rx * math.cos(t) - sin_p * ry * math.sin(t) + cx
        y = sin_p * rx * math.cos(t) + cos_p * ry * math.sin(t) + cy
        out.append((x, y))
    return out


def _parse_path(d: str, close_open: bool = True) -> List[List[Segment]]:
    """
    Path data -> list of subpaths, each a list of segments.

    Filled shapes are closed whether or not the path says Z, as a renderer
    would fill them. With close_open False a subpath stays open unless it
    ends in Z, which is what a centreline needs.
    """
    tokens = _PATH_TOKEN.findall(d)
    paths: List[List[Segment]] = []
    cur: List[Segment] = []
    pos: Point = (0.0, 0.0)
    start: Point = (0.0, 0.0)
    last_ctrl: Optional[Point] = None
    cmd = ""
    i = 0

    def close(explicit: bool) -> None:
        nonlocal cur
        if cur:
            if (explicit or close_open) and math.hypot(pos[0] - start[0], pos[1] - start[1]) > 1e-9:
                cur.append(("L", pos, start))
            paths.append(cur)
        cur = []

    def reflect(ctrl: Optional[Point]) -> Point:
        return (2 * pos[0] - ctrl[0], 2 * pos[1] - ctrl[1]) if ctrl else pos

    while i < len(tokens):
        tok = tokens[i]
        if tok.isalpha():
            cmd = tok
            i += 1
            if cmd in "Zz":
                close(True)
                pos = start
                last_ctrl = None
                continue
        elif not cmd:
            raise ValueError("SVG path data must start with a command")
        upper = cmd.upper()
        argc = _ARGC[upper]
        args = [float(t) for t in tokens[i:i + argc]]
        if len(args) < argc:
            raise ValueError(f"SVG path: '{cmd}' is short of arguments")
        i += argc
        ox, oy = pos if cmd.islower() else (0.0, 0.0)

        if upper == "M":
            close(False)
            pos = start = (ox + args[0], oy + args[1])
            cmd = "l" if cmd.islower() else "L"  # further pairs are implicit linetos
            last_ctrl = None
        elif upper in ("L", "H", "V"):
            end = {"L": lambda: (ox + args[0], oy + args[1]),
                   "H": lambda: (ox + args[0], pos[1]),
                   "V": lambda: (pos[0], oy + args[0])}[upper]()
            cur.append(("L", pos, end))
            pos, last_ctrl = end, None
        elif upper in ("C", "S"):
            if upper == "C":
                c1, c2 = (ox + args[0], oy + args[1]), (ox + args[2], oy + args[3])
                end = (ox + args[4], oy + args[5])
            else:
                c1, c2 = reflect(last_ctrl), (ox + args[0], oy + args[1])
                end = (ox + args[2], oy + args[3])
            cur.append(("C", pos, c1, c2, end))
            pos, last_ctrl = end, c2
        elif upper in ("Q", "T"):
            if upper == "Q":
                q = (ox + args[0], oy + args[1])
                end = (ox + args[2], oy + args[3])
            else:
                q = reflect(last_ctrl)
                end = (ox + args[0], oy + args[1])
            # Degree-elevate the quadratic to an exact cubic.
            c1 = (pos[0] + 2 / 3 * (q[0] - pos[0]), pos[1] + 2 / 3 * (q[1] - pos[1]))
            c2 = (end[0] + 2 / 3 * (q[0] - end[0]), end[1] + 2 / 3 * (q[1] - end[1]))
            cur.append(("C", pos, c1, c2, end))
            pos, last_ctrl = end, q
        elif upper == "A":
            end = (ox + args[5], oy + args[6])
            cur.append(("A", pos, args[0], args[1], args[2], bool(args[3]), bool(args[4]), end))
            pos, last_ctrl = end, None
    close(False)
    return paths


def _rect_segments(x: float, y: float, w: float, h: float, rx: float, ry: float) -> List[Segment]:
    if rx <= 0 and ry <= 0:
        return [("L", (x, y), (x + w, y)), ("L", (x + w, y), (x + w, y + h)),
                ("L", (x + w, y + h), (x, y + h)), ("L", (x, y + h), (x, y))]
    rx = min(rx if rx > 0 else ry, w / 2)
    ry = min(ry if ry > 0 else rx, h / 2)
    corners = [  # (line end, arc end) going clockwise in SVG coordinates
        ((x + w - rx, y), (x + w, y + ry)),
        ((x + w, y + h - ry), (x + w - rx, y + h)),
        ((x + rx, y + h), (x, y + h - ry)),
        ((x, y + ry), (x + rx, y)),
    ]
    segs: List[Segment] = []
    pos: Point = (x + rx, y)
    for line_end, arc_end in corners:
        if math.hypot(line_end[0] - pos[0], line_end[1] - pos[1]) > 1e-9:
            segs.append(("L", pos, line_end))
        segs.append(("A", line_end, rx, ry, 0.0, False, True, arc_end))
        pos = arc_end
    return segs


def _polygon_segments(points_attr: str, closed: bool = True) -> List[Segment]:
    nums = [float(x) for x in re.findall(_NUM, points_attr)]
    pts = list(zip(nums[0::2], nums[1::2]))
    return [("L", pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts) if closed else len(pts) - 1)]


def _flatten(segments: Sequence[Segment], m: Matrix, samples: int = 8) -> np.ndarray:
    """A run of segments as one polyline, (N, 2), in the transformed plane."""
    pts: List[Point] = [segments[0][1]]
    for seg in segments:
        if seg[0] == "L":
            pts.append(seg[2])
        elif seg[0] == "C":
            (x0, y0), (x1, y1), (x2, y2), (x3, y3) = seg[1:]
            for i in range(1, samples + 1):
                t = i / samples
                u = 1 - t
                pts.append((u ** 3 * x0 + 3 * u * u * t * x1 + 3 * u * t * t * x2 + t ** 3 * x3,
                            u ** 3 * y0 + 3 * u * u * t * y1 + 3 * u * t * t * y2 + t ** 3 * y3))
        else:
            p0, rx, ry, rot, large, sweep, p1 = seg[1:]
            pts.extend(_arc_points(p0, rx, ry, rot, large, sweep, p1, 2 * samples))
    return np.array([_mat_apply(m, q) for q in pts])


def _edge(seg: Segment, m: Matrix) -> Optional[cq.Edge]:
    """One segment -> one cq.Edge in the transformed plane, or None if degenerate."""
    kind = seg[0]
    if kind == "L":
        p0, p1 = _mat_apply(m, seg[1]), _mat_apply(m, seg[2])
        if math.hypot(p1[0] - p0[0], p1[1] - p0[1]) <= 1e-9:
            return None
        return cq.Edge.makeLine(cq.Vector(*p0, 0), cq.Vector(*p1, 0))
    if kind == "C":
        pts = [cq.Vector(*_mat_apply(m, p), 0) for p in seg[1:]]
        if (pts[0] - pts[3]).Length <= 1e-9 and (pts[0] - pts[1]).Length <= 1e-9:
            return None
        return cq.Edge.makeBezier(pts)
    if kind == "A":
        p0, rx, ry, rot, large, sweep, p1 = seg[1:]
        if math.hypot(p1[0] - p0[0], p1[1] - p0[1]) <= 1e-9:
            return None
        if abs(rx - ry) < 1e-9 and _is_similarity(m):
            mid, end = _arc_points(p0, rx, ry, rot, large, sweep, p1, 2)
            return cq.Edge.makeThreePointArc(
                cq.Vector(*_mat_apply(m, p0), 0), cq.Vector(*_mat_apply(m, mid), 0),
                cq.Vector(*_mat_apply(m, end), 0))
        samples = [p0] + _arc_points(p0, rx, ry, rot, large, sweep, p1, _ARC_SPLINE_SAMPLES)
        return cq.Edge.makeSpline([cq.Vector(*_mat_apply(m, p), 0) for p in samples])
    raise ValueError(f"unknown segment kind {kind!r}")


def _wire(segments: Sequence[Segment], m: Matrix) -> Optional[cq.Wire]:
    edges = [e for e in (_edge(s, m) for s in segments) if e is not None]
    if not edges:
        return None
    wire = cq.Wire.assembleEdges(edges)
    if not wire.IsClosed():
        raise ValueError("an SVG outline did not close; every shape must be a closed region")
    return wire


def _ellipse_wire(cx: float, cy: float, rx: float, ry: float, m: Matrix) -> cq.Wire:
    if abs(rx - ry) < 1e-9 and _is_similarity(m):
        c = _mat_apply(m, (cx, cy))
        r = rx * math.hypot(m[0], m[1])
        return cq.Wire.makeCircle(r, cq.Vector(*c, 0), cq.Vector(0, 0, 1))
    n = 4 * _ARC_SPLINE_SAMPLES
    pts = [cq.Vector(*_mat_apply(m, (cx + rx * math.cos(2 * math.pi * i / n),
                                      cy + ry * math.sin(2 * math.pi * i / n))), 0)
           for i in range(n)]
    return cq.Wire.assembleEdges([cq.Edge.makeSpline(pts, periodic=True)])


def _fill(el: ET.Element, inherited: str) -> str:
    """An element's fill: its style, else its attribute, else its parent's."""
    for part in el.get("style", "").split(";"):
        name, _, value = part.partition(":")
        if name.strip() == "fill" and value.strip():
            return value.strip()
    return el.get("fill", inherited).strip()


def svg_artwork(path: Path) -> Tuple[List[cq.Wire], List[np.ndarray]]:
    """
    Everything drawn in an SVG file, y flipped so the mark reads as drawn.

    Filled shapes come back as closed wires. Shapes with fill="none" are
    centrelines: polylines to be given a width later, open unless the path
    closes itself. The stroke-width in the file is ignored; the stamp sets
    its own in millimetres.
    """
    root = ET.parse(str(path)).getroot()
    wires: List[cq.Wire] = []
    lines: List[np.ndarray] = []

    def num(el: ET.Element, name: str, default: float = 0.0) -> float:
        v = el.get(name)
        return float(re.match(_NUM, v).group(0)) if v else default

    def visit(el: ET.Element, m: Matrix, fill: str) -> None:
        tag = el.tag.replace(_SVG_NS, "")
        if tag in ("defs", "clipPath", "mask", "metadata", "title", "desc", "style"):
            return
        m = _mat_mul(m, _parse_transform(el.get("transform")))
        fill = _fill(el, fill)
        unfilled = fill == "none"
        outlines: List[List[Segment]] = []
        ellipse: Optional[Tuple[float, float, float, float]] = None
        if tag == "path":
            outlines = _parse_path(el.get("d", ""), close_open=not unfilled)
        elif tag == "rect":
            outlines = [_rect_segments(num(el, "x"), num(el, "y"), num(el, "width"),
                                       num(el, "height"), num(el, "rx"), num(el, "ry"))]
        elif tag == "circle":
            ellipse = (num(el, "cx"), num(el, "cy"), num(el, "r"), num(el, "r"))
        elif tag == "ellipse":
            ellipse = (num(el, "cx"), num(el, "cy"), num(el, "rx"), num(el, "ry"))
        elif tag in ("polygon", "polyline"):
            outlines = [_polygon_segments(el.get("points", ""),
                                          closed=tag == "polygon" or not unfilled)]
        if ellipse and unfilled:
            cx, cy, rx, ry = ellipse
            ring = [(cx + rx * math.cos(2 * math.pi * i / 96), cy + ry * math.sin(2 * math.pi * i / 96))
                    for i in range(97)]
            lines.append(np.array([_mat_apply(m, q) for q in ring]))
        elif ellipse:
            wires.append(_ellipse_wire(*ellipse, m))
        for segs in outlines:
            if not segs:
                continue
            if unfilled:
                lines.append(_flatten(segs, m))
            else:
                w = _wire(segs, m)
                if w is not None:
                    wires.append(w)
        for child in el:
            visit(child, m, fill)

    visit(root, _FLIP_Y, "black")
    if not wires and not lines:
        raise ValueError(f"{path}: nothing drawn in it that the importer can read")
    return wires, lines


def dxf_wires(path: Path) -> List[cq.Wire]:
    wires = cq.importers.importDXF(str(path)).wires().vals()
    if not wires:
        raise ValueError(f"{path}: no closed outlines found")
    return wires


# ---------------------------------------------------------------------------
# Wires -> faces, with even-odd nesting (a shape inside a shape is a hole)
# ---------------------------------------------------------------------------

def _point_in_face(face: cq.Face, p: cq.Vector) -> bool:
    c = BRepClass_FaceClassifier(face.wrapped, gp_Pnt(p.x, p.y, p.z), 1e-6)
    return c.State() in (TopAbs_IN, TopAbs_ON)


def nest_wires(wires: Sequence[cq.Wire]) -> List[cq.Face]:
    """
    Group closed wires into faces by containment depth: a wire at even depth
    is an outer boundary, the wires directly inside it are its holes, and a
    wire inside a hole starts a new face. This is the even-odd rule, which is
    what a drawing tool produces for a ring, a letter O, or a dot in a leaf.
    """
    solo = [cq.Face.makeFromWires(w) for w in wires]
    order = sorted(range(len(wires)), key=lambda i: -abs(solo[i].Area()))
    parent: Dict[int, Optional[int]] = {}
    depth: Dict[int, int] = {}
    for rank, i in enumerate(order):
        probe = wires[i].startPoint()
        parent[i] = None
        for j in order[:rank]:  # bigger wires only; the smallest container wins
            if _point_in_face(solo[j], probe):
                parent[i] = j
        depth[i] = 0 if parent[i] is None else depth[parent[i]] + 1

    faces = []
    for i in order:
        if depth[i] % 2 == 0:
            holes = [wires[k] for k in order if parent[k] == i]
            faces.append(cq.Face.makeFromWires(wires[i], holes))
    return faces


# ---------------------------------------------------------------------------
# The mark: faces in the XY plane, scaled and centred to fit the face
# ---------------------------------------------------------------------------

def design_artwork(source: str, text: str, font: str, font_kind: str, font_path: str,
                   design_file: str) -> Tuple[List[cq.Face], List[np.ndarray]]:
    """
    The mark at native size, reading correctly from +Z: filled shapes as flat
    faces at z=0, and centrelines as (N, 2) polylines still waiting for a width.
    """
    if source == "text":
        if not text:
            raise ValueError("design.text is empty")
        body = cq.Workplane("XY").text(
            text, TEXT_NOMINAL_SIZE, 1.0, font=font, kind=font_kind,
            fontPath=font_path or None, halign="center", valign="center",
        )
        return [f.translate(cq.Vector(0, 0, -1.0)) for f in body.faces(">Z").vals()], []

    path = Path(design_file)
    if not path.is_absolute():
        path = PROJECT_DIR / path
    if not path.exists():
        raise FileNotFoundError(f"design file not found: {path}")
    if source == "svg":
        wires, lines = svg_artwork(path)
        return nest_wires(wires), lines
    if source == "dxf":
        return nest_wires(dxf_wires(path)), []
    raise ValueError(f"design.source must be text, svg or dxf, not '{source}'")


def fit_artwork(faces: Sequence[cq.Face], lines: Sequence[np.ndarray], face_shape: str,
                face_size: float, margin: float, scale: float, embolden: float = 0.0,
                stroke_width: float = 0.0) -> Tuple[List[cq.Face], List[np.ndarray]]:
    """
    Centre the artwork on the origin and scale it to fill the available face.

    Faces are left `embolden` of room on every side to grow into, and
    centrelines half a `stroke_width`, so the finished mark still clears
    the margin once it has been thickened.
    """
    half = face_size / 2 - margin
    boxes = []
    if faces:
        bb = cq.Compound.makeCompound(faces).BoundingBox()
        boxes.append((bb.xmin, bb.ymin, bb.xmax, bb.ymax))
    if lines:
        pts = np.vstack(lines)
        boxes.append((pts[:, 0].min(), pts[:, 1].min(), pts[:, 0].max(), pts[:, 1].max()))
    cx = (min(b[0] for b in boxes) + max(b[2] for b in boxes)) / 2
    cy = (min(b[1] for b in boxes) + max(b[3] for b in boxes)) / 2
    centred_faces = [f.translate(cq.Vector(-cx, -cy, 0)) for f in faces]
    centred_lines = [ln - (cx, cy) for ln in lines]

    # Each kind of artwork: (room it needs, half extents in x and y, farthest point).
    groups = []
    if faces:
        reach = 0.0
        for f in centred_faces:  # tessellate so curves count, not just their ends
            verts, _ = f.tessellate(0.01)
            reach = max(reach, max(math.hypot(v.x, v.y) for v in verts))
        groups.append((embolden, max(boxes[0][2] - cx, cx - boxes[0][0]),
                       max(boxes[0][3] - cy, cy - boxes[0][1]), reach))
    if lines:
        pts = np.vstack(centred_lines)
        groups.append((stroke_width / 2, np.abs(pts[:, 0]).max(), np.abs(pts[:, 1]).max(),
                       np.hypot(pts[:, 0], pts[:, 1]).max()))

    k = math.inf
    for room, half_x, half_y, reach in groups:
        if half - room <= 0:
            raise ValueError(f"design_margin {margin} leaves no room on a {face_size} face")
        if face_shape == "square":
            k = min(k, (half - room) / half_x, (half - room) / half_y)
        elif face_shape == "round":
            # Largest scale at which every point sits inside the margin circle.
            k = min(k, (half - room) / reach)
        else:
            raise ValueError(f"face_shape must be round or square, not '{face_shape}'")
    k *= scale
    return [f.scale(k) for f in centred_faces], [ln * k for ln in centred_lines]


def _offset_wire(wire: cq.Wire, distance: float, grow: bool) -> List[cq.Wire]:
    """Offset a closed planar wire outward (grow) or inward by `distance`.

    The sign offset2D wants depends on which way the wire runs, so try one
    and flip if the area moved the wrong way. An inward offset that
    swallows the whole shape returns nothing.
    """
    before = abs(cq.Face.makeFromWires(wire).Area())
    for sign in (1.0, -1.0):
        try:
            result = wire.offset2D(sign * distance, "arc")
        except Exception:  # OCC raises when an inward offset collapses the wire
            continue
        if not result:
            continue
        after = sum(abs(cq.Face.makeFromWires(w).Area()) for w in result)
        if (after > before) == grow:
            return list(result)
    if grow:
        raise ValueError(f"design_embolden {distance}: OCC could not offset part of this mark")
    return []


def embolden_faces(faces: Sequence[cq.Face], distance: float) -> List[cq.Face]:
    """Thicken every stroke by `distance` per side; holes shrink by the same and may close."""
    if distance <= 0:
        return list(faces)
    out: List[cq.Face] = []
    for f in faces:
        holes: List[cq.Wire] = []
        for w in f.innerWires():
            holes.extend(_offset_wire(w, distance, grow=False))
        for outer in _offset_wire(f.outerWire(), distance, grow=True):
            shell = cq.Face.makeFromWires(outer)
            inside = [h for h in holes if _point_in_face(shell, h.startPoint())]
            out.append(cq.Face.makeFromWires(outer, inside))
    return out


def _contour_loops(v: np.ndarray) -> List[np.ndarray]:
    """
    Marching squares: the closed curves where a grid of values crosses zero,
    as (N, 2) arrays of x, y in grid units. Inside is v < 0. The grid's rim
    must be outside, so every curve closes.
    """
    inside = v < 0
    crossing: Dict[tuple, Tuple[float, float]] = {}
    for j, i in zip(*np.nonzero(inside[:, :-1] != inside[:, 1:])):  # along a row
        crossing[("h", int(j), int(i))] = (i + v[j, i] / (v[j, i] - v[j, i + 1]), float(j))
    for j, i in zip(*np.nonzero(inside[:-1, :] != inside[1:, :])):  # along a column
        crossing[("v", int(j), int(i))] = (float(i), j + v[j, i] / (v[j, i] - v[j + 1, i]))

    cells = set()
    for kind, j, i in crossing:
        cells.add((j, i))
        cells.add((j - 1, i) if kind == "h" else (j, i - 1))
    links: Dict[tuple, List[tuple]] = {k: [] for k in crossing}
    for j, i in cells:
        top, bottom, left, right = ("h", j, i), ("h", j + 1, i), ("v", j, i), ("v", j, i + 1)
        cut = [e for e in (top, right, bottom, left) if e in crossing]
        if len(cut) == 2:
            pairs = [(cut[0], cut[1])]
        elif len(cut) == 4:  # a saddle: the cell's centre says which corners join
            centre_in = v[j:j + 2, i:i + 2].mean() < 0
            pairs = ([(top, right), (bottom, left)] if centre_in == inside[j, i]
                     else [(top, left), (bottom, right)])
        else:
            continue
        for a, b in pairs:
            links[a].append(b)
            links[b].append(a)

    loops: List[np.ndarray] = []
    seen = set()
    for start in crossing:
        if start in seen or len(links[start]) != 2:
            continue
        loop, prev, cur = [], None, start
        while cur not in seen:
            seen.add(cur)
            loop.append(crossing[cur])
            nxt = links[cur][0] if links[cur][0] != prev else links[cur][1]
            prev, cur = cur, nxt
        loops.append(np.array(loop))
    return loops


def _simplify(points: np.ndarray, tolerance: float) -> np.ndarray:
    """Ramer-Douglas-Peucker on an open polyline."""
    keep = np.zeros(len(points), bool)
    keep[[0, -1]] = True
    stack = [(0, len(points) - 1)]
    while stack:
        i, j = stack.pop()
        if j - i < 2:
            continue
        a, b = points[i], points[j]
        ab = b - a
        rel = points[i + 1:j] - a
        length = math.hypot(*ab)
        d = (np.abs(rel[:, 0] * ab[1] - rel[:, 1] * ab[0]) / length if length > 1e-12
             else np.hypot(rel[:, 0], rel[:, 1]))
        m = int(np.argmax(d))
        if d[m] > tolerance:
            keep[i + 1 + m] = True
            stack += [(i, i + 1 + m), (i + 1 + m, j)]
    return points[keep]


def stroke_faces(lines: Sequence[np.ndarray], width: float) -> List[cq.Face]:
    """
    Centrelines drawn `width` wide with round ends and joins, as faces.

    The lines cross and touch themselves, which no CAD offset survives, so
    the thickening is done on a grid: the distance from every grid point to
    the nearest line, and the outline is where that distance equals half
    the width. Overlaps merge and loops stay open with no special cases.
    """
    if width < 4 * STROKE_GRID:
        raise ValueError(
            f"this artwork has centreline paths and stroke_width is {width}; "
            f"set it to the line width wanted on the stamp, in mm"
        )
    g = STROKE_GRID
    level = width / 2 / g
    reach = level + 3
    pts = np.vstack(lines)
    x0, y0 = pts.min(axis=0) - (reach + 1) * g
    nx, ny = (np.ceil((pts.max(axis=0) - (x0, y0)) / g + reach + 2)).astype(int)
    field = np.full((ny, nx), reach, float)
    for line in lines:
        q = (line - (x0, y0)) / g
        q = q[np.r_[True, np.hypot(*np.diff(q, axis=0).T) > 1e-9]]
        for a, b in zip(q[:-1], q[1:]):
            i0, i1 = int(min(a[0], b[0]) - reach), int(max(a[0], b[0]) + reach) + 2
            j0, j1 = int(min(a[1], b[1]) - reach), int(max(a[1], b[1]) + reach) + 2
            jj, ii = np.mgrid[j0:j1, i0:i1]
            ab = b - a
            t = np.clip(((ii - a[0]) * ab[0] + (jj - a[1]) * ab[1]) / float(ab @ ab), 0, 1)
            d = np.hypot(ii - (a[0] + t * ab[0]), jj - (a[1] + t * ab[1]))
            field[j0:j1, i0:i1] = np.minimum(field[j0:j1, i0:i1], d)

    wires = []
    for loop in _contour_loops(field - level):
        loop = loop * g + (x0, y0)
        far = int(np.argmax(np.hypot(*(loop - loop[0]).T)))
        first = _simplify(loop[:far + 1], STROKE_TOLERANCE)
        second = _simplify(np.vstack([loop[far:], loop[:1]]), STROKE_TOLERANCE)
        outline = np.vstack([first[:-1], second[:-1]])
        if len(outline) >= 3:
            wires.append(cq.Wire.makePolygon([cq.Vector(x, y, 0) for x, y in outline], close=True))
    return nest_wires(wires)


def relief_solid(faces: Sequence[cq.Face], height: float, edge_chamfer: float,
                 chamfer_at_top: bool) -> cq.Shape:
    """Extrude the mark straight up from z=0 to z=height, then break the edges."""
    solids = [cq.Solid.extrudeLinear(f, cq.Vector(0, 0, height)) for f in faces]
    shape: cq.Shape = solids[0] if len(solids) == 1 else solids[0].fuse(*solids[1:]).clean()
    if edge_chamfer > 0:
        selector = ">Z" if chamfer_at_top else "<Z"
        try:
            shape = cq.Workplane("XY").add(shape).edges(selector).chamfer(edge_chamfer).val()
        except Exception as exc:  # OCC raises Standard_Failure, not ValueError
            raise ValueError(
                f"relief_edge_chamfer {edge_chamfer} cannot be cut on this mark: a stroke "
                f"is thinner than two chamfers, or the outline is too intricate for OCC "
                f"(script fonts). Lower it, set it to 0 for sharp edges, or pick a bolder design"
            ) from exc
    return shape


def build_mark(face_shape: str, face_size: float, design_scale: float,
               design_source: str, text: str, font: str, font_kind: str,
               font_path: str, design_file: str,
               design_embolden: float = 0.0, stroke_width: float = 0.0) -> List[cq.Face]:
    """The fitted, mirrored mark as faces at z=0 — what the stamping face shows."""
    faces, lines = design_artwork(design_source, text, font, font_kind, font_path, design_file)
    faces, lines = fit_artwork(faces, lines, face_shape, face_size, DESIGN_MARGIN, design_scale,
                               design_embolden, stroke_width)
    faces = embolden_faces(faces, design_embolden)
    if lines:
        faces = faces + stroke_faces(lines, stroke_width)
    if MIRROR_DESIGN:
        faces = [f.mirror("YZ") for f in faces]
    return faces


# ---------------------------------------------------------------------------
# The body
# ---------------------------------------------------------------------------

def outline_sketch(face_shape: str, size: float, fillet: float) -> cq.Sketch:
    if face_shape == "round":
        return cq.Sketch().circle(size / 2)
    if face_shape == "square":
        sk = cq.Sketch().rect(size, size)
        if fillet > 0:
            sk = sk.vertices().fillet(min(fillet, size / 2 - 0.01))
        return sk
    raise ValueError(f"face_shape must be round or square, not '{face_shape}'")


def outline_slab(face_shape: str, size: float, fillet: float, z0: float, height: float) -> cq.Workplane:
    return (cq.Workplane("XY", origin=(0, 0, z0))
            .placeSketch(outline_sketch(face_shape, size, fillet))
            .extrude(height))


def body_solid(face_shape: str, face_size: float, body_height: float,
               waist_depth: float) -> cq.Workplane:
    """The handle: the face outline extruded, pinched into a grip waist."""
    if waist_depth <= 0:
        return outline_slab(face_shape, face_size, FACE_CORNER_FILLET, 0, body_height)
    if face_shape == "square" and waist_depth >= FACE_CORNER_FILLET:
        raise ValueError(
            f"waist_depth {waist_depth} must be smaller than face_corner_fillet "
            f"{FACE_CORNER_FILLET} so the waist keeps rounded corners to loft to"
        )
    if WAIST_TOP - WAIST_BOTTOM < 2 * waist_depth:
        raise ValueError(
            f"waist span {WAIST_TOP - WAIST_BOTTOM} is shorter than the two 45-degree "
            f"transitions ({2 * waist_depth}) need"
        )
    if WAIST_TOP + FACE_EDGE_CHAMFER >= body_height:
        raise ValueError(
            f"waist_top {WAIST_TOP} plus face_edge_chamfer {FACE_EDGE_CHAMFER} "
            f"reaches past body_height {body_height}"
        )
    if WAIST_BOTTOM <= BASE_EDGE_FILLET:
        raise ValueError(
            f"waist_bottom {WAIST_BOTTOM} must sit above base_edge_fillet {BASE_EDGE_FILLET}"
        )

    full = outline_sketch(face_shape, face_size, FACE_CORNER_FILLET)
    waist = outline_sketch(face_shape, face_size - 2 * waist_depth, FACE_CORNER_FILLET - waist_depth)
    levels = [
        (full, 0.0),
        (full, WAIST_BOTTOM),
        (waist, WAIST_BOTTOM + waist_depth),
        (waist, WAIST_TOP - waist_depth),
        (full, WAIST_TOP),
        (full, body_height),
    ]
    sketches = [sk.moved(cq.Location(cq.Vector(0, 0, z))) for sk, z in levels]
    return cq.Workplane("XY").placeSketch(*sketches).loft(ruled=True)


def cut_orientation_groove(body: cq.Workplane, face_size: float, z_top: float,
                           radius: float) -> cq.Workplane:
    """A vertical groove up the +Y side, stopping short of the face."""
    if radius <= 0:
        return body
    cutter = (cq.Workplane("XY", origin=(0, 0, -1.0))
              .center(0, face_size / 2)
              .circle(radius)
              .extrude(z_top + 1.0))
    return body.cut(cutter)


def ring_sector(profile: Sequence[Tuple[float, float]], start_deg: float, end_deg: float) -> cq.Workplane:
    """
    A (radius, z) profile swept about the Z axis from one angle to another,
    angles measured anticlockwise from +X as seen from above.
    """
    solid = (cq.Workplane("XZ").polyline(list(profile)).close()
             .revolve(end_deg - start_deg, (0, 0, 0), (0, 1, 0)))
    # The revolve starts on the +X side and runs anticlockwise from above.
    return solid.rotate((0, 0, 0), (0, 0, 1), start_deg)


def add_lock_nubs(body: cq.Workplane, face_size: float, body_height: float) -> cq.Workplane:
    """
    Two nubs on the stamp's side near the face, left and right of the mark,
    which turn into the holder's slots. The side toward the face is flat; the
    side toward the handle slopes at 45 degrees, so it prints unsupported
    with the stamp face up, and bears on the slot roof with the stamp face down.
    """
    p, th = LOCK_NUB_PROTRUSION, LOCK_NUB_THICKNESS
    flat_z = body_height - LOCK_NUB_SETBACK
    root_z = flat_z - th - p
    if LOCK_NUB_SETBACK < FACE_EDGE_CHAMFER:
        raise ValueError(
            f"lock_nub_setback {LOCK_NUB_SETBACK} puts the nub on the rim chamfer "
            f"(face_edge_chamfer {FACE_EDGE_CHAMFER})"
        )
    if root_z < WAIST_TOP:
        raise ValueError(
            f"the lock nub's root reaches {WAIST_TOP - root_z:.1f} mm into the grip waist: "
            f"lock_nub_setback {LOCK_NUB_SETBACK} + lock_nub_thickness {th} + lock_nub_protrusion "
            f"{p} must fit in the {body_height - WAIST_TOP} mm band above waist_top"
        )
    r = face_size / 2
    half = math.degrees(LOCK_NUB_WIDTH / 2 / r)
    bury = 0.5  # sink the nub into the body so the union is not a knife-edge
    profile = [(r - bury, flat_z), (r + p, flat_z), (r + p, flat_z - th), (r - bury, root_z - bury)]
    for centre in (0.0, 180.0):
        body = body.union(ring_sector(profile, centre - half, centre + half))
    return body


# ---------------------------------------------------------------------------
# Assembly
# ---------------------------------------------------------------------------

def apply_mark(body: cq.Workplane, mark: Sequence[cq.Face], z_face: float,
               relief_height: float, relief_mode: str,
               relief_edge_chamfer: float) -> cq.Workplane:
    """Put the mark on the face at z_face, raised above it or sunk into it."""
    if relief_mode == "raised":
        relief = relief_solid(mark, relief_height, relief_edge_chamfer, chamfer_at_top=True)
        return body.union(relief.translate(cq.Vector(0, 0, z_face)))
    if relief_mode == "recessed":
        cutter = relief_solid(mark, relief_height, relief_edge_chamfer, chamfer_at_top=False)
        return body.cut(cutter.translate(cq.Vector(0, 0, z_face - relief_height)))
    raise ValueError(f"relief_mode must be raised or recessed, not '{relief_mode}'")


def check_mark_on_face(mark: Sequence[cq.Face], face_shape: str, face_size: float) -> None:
    """Every bit of the mark must land on the face, inside the rim chamfer."""
    inner = face_size - 2 * FACE_EDGE_CHAMFER
    plate = outline_slab(face_shape, inner, FACE_CORNER_FILLET - FACE_EDGE_CHAMFER, -1, 2).val()
    for f in mark:
        area = f.Area()
        inside = f.intersect(plate).Area()
        if inside < area * (1 - 1e-4):
            raise ValueError(
                f"the mark overhangs the face: {area - inside:.2f} mm^2 falls outside the "
                f"{inner:.1f} mm {face_shape} inside the rim chamfer. Lower design_scale."
            )


def check_one_solid(body: cq.Workplane, what: str) -> cq.Workplane:
    n = len(body.solids().vals())
    if n != 1 or not body.val().isValid():
        raise RuntimeError(f"{what}: expected one valid solid, got {n}")
    return body


def variant_spec(variant: str, face_size: float = 0.0, stroke_width: float = 0.0,
                 relief_height: float = 0.0, relief_mode: str = "") -> dict:
    """One stamp_set row, with any command-line override laid over it."""
    if variant not in STAMP_SET:
        raise ValueError(f"no stamp called '{variant}' in stamp_set; it has {sorted(STAMP_SET)}")
    spec = dict(STAMP_SET[variant])
    if face_size > 0:
        spec["face_size"] = face_size
    if stroke_width > 0:
        spec["stroke_width"] = stroke_width
    if relief_height > 0:
        spec["relief_height"] = relief_height
    if relief_mode:
        spec["relief_mode"] = relief_mode
    return spec


def _checked_mark(face_shape, face_size, design_scale, design_source, text, font,
                  font_kind, font_path, design_file, design_embolden,
                  stroke_width) -> List[cq.Face]:
    mark = build_mark(face_shape, face_size, design_scale, design_source, text, font,
                      font_kind, font_path, design_file, design_embolden, stroke_width)
    check_mark_on_face(mark, face_shape, face_size)
    return mark


def build_face(
    variant: str,
    face_shape: str = FACE_SHAPE,
    face_size: float = 0.0,
    relief_height: float = 0.0,
    relief_mode: str = "",
    design_scale: float = DESIGN_SCALE,
    design_source: str = DESIGN_SOURCE,
    text: str = DESIGN_TEXT,
    font: str = DESIGN_FONT,
    font_kind: str = DESIGN_FONT_KIND,
    font_path: str = DESIGN_FONT_PATH,
    design_file: str = DESIGN_FILE,
    relief_edge_chamfer: float = RELIEF_EDGE_CHAMFER,
    design_embolden: float = DESIGN_EMBOLDEN,
    stroke_width: float = 0.0,
) -> cq.Workplane:
    """A thin plate with one stamp's finished face on top: cheap to print, presses into clay."""
    spec = variant_spec(variant, face_size, stroke_width, relief_height, relief_mode)
    mark = _checked_mark(face_shape, spec["face_size"], design_scale, design_source, text, font,
                         font_kind, font_path, design_file, design_embolden, spec["stroke_width"])
    t = FACE_COUPON_THICKNESS
    if spec["relief_mode"] == "recessed" and spec["relief_height"] >= t:
        raise ValueError(
            f"relief_height {spec['relief_height']} would cut through the "
            f"{t} mm face coupon (face_coupon_thickness)"
        )
    plate = outline_slab(face_shape, spec["face_size"], FACE_CORNER_FILLET, 0, t)
    if FACE_EDGE_CHAMFER > 0:
        plate = plate.faces(">Z").edges().chamfer(FACE_EDGE_CHAMFER)
    plate = apply_mark(plate, mark, t, spec["relief_height"], spec["relief_mode"], relief_edge_chamfer)
    return check_one_solid(plate, f"face coupon '{variant}'")


def stamp_blank(face_shape: str, face_size: float, body_height: float = BODY_HEIGHT,
                waist_depth: float = WAIST_DEPTH) -> cq.Workplane:
    """A stamp with everything but its mark: body, grip waist, edge breaks, groove, lock nubs."""
    body = body_solid(face_shape, face_size, body_height, waist_depth)
    if FACE_EDGE_CHAMFER > 0:
        body = body.faces(">Z").edges().chamfer(FACE_EDGE_CHAMFER)
    if BASE_EDGE_FILLET > 0:
        body = body.faces("<Z").edges().fillet(BASE_EDGE_FILLET)
    groove_top = body_height - FACE_EDGE_CHAMFER - 2 * ORIENTATION_GROOVE_RADIUS
    body = cut_orientation_groove(body, face_size, groove_top, ORIENTATION_GROOVE_RADIUS)
    if LOCK_NUB_PROTRUSION > 0 and face_shape == "round":
        body = add_lock_nubs(body, face_size, body_height)
    return body


def build_stamp(
    variant: str,
    face_shape: str = FACE_SHAPE,
    face_size: float = 0.0,
    body_height: float = BODY_HEIGHT,
    waist_depth: float = WAIST_DEPTH,
    relief_height: float = 0.0,
    relief_mode: str = "",
    design_scale: float = DESIGN_SCALE,
    design_source: str = DESIGN_SOURCE,
    text: str = DESIGN_TEXT,
    font: str = DESIGN_FONT,
    font_kind: str = DESIGN_FONT_KIND,
    font_path: str = DESIGN_FONT_PATH,
    design_file: str = DESIGN_FILE,
    relief_edge_chamfer: float = RELIEF_EDGE_CHAMFER,
    design_embolden: float = DESIGN_EMBOLDEN,
    stroke_width: float = 0.0,
) -> cq.Workplane:
    """One complete stamp: body, grip waist, orientation groove, lock nubs, mark, base preview."""
    spec = variant_spec(variant, face_size, stroke_width, relief_height, relief_mode)
    size = spec["face_size"]
    mark = _checked_mark(face_shape, size, design_scale, design_source, text, font,
                         font_kind, font_path, design_file, design_embolden, spec["stroke_width"])
    if spec["relief_mode"] == "recessed" and spec["relief_height"] + BASE_PREVIEW_DEPTH >= body_height:
        raise ValueError("relief_height plus base_preview_depth exceeds body_height")

    body = stamp_blank(face_shape, size, body_height, waist_depth)
    body = apply_mark(body, mark, body_height, spec["relief_height"], spec["relief_mode"],
                      relief_edge_chamfer)

    if BASE_PREVIEW_DEPTH > 0:
        # Seen from below the X axis appears flipped, so the same mirrored
        # geometry that sits on the face reads un-mirrored on the base — the
        # way the impression will.
        preview = relief_solid(mark, BASE_PREVIEW_DEPTH, 0.0, chamfer_at_top=True)
        body = body.cut(preview)

    return check_one_solid(body, f"stamp '{variant}'")


def build_sample_art(
    face_shape: str = FACE_SHAPE,
    face_size: float = 0.0,
    relief_height: float = 0.0,
    design_scale: float = DESIGN_SCALE,
    relief_edge_chamfer: float = RELIEF_EDGE_CHAMFER,
) -> cq.Workplane:
    """The face coupon built from the first demo mark, the leaf in a ring.

    It takes no design_file on purpose: --design-file belongs to the
    potter's own mark, and this stage always builds the bundled demo.
    """
    return build_face(SAMPLE_VARIANT, face_shape, face_size, relief_height, "raised", design_scale,
                      design_source="svg", design_file=SAMPLE_ART_FILE,
                      relief_edge_chamfer=relief_edge_chamfer)


def build_sample_vase(
    face_shape: str = FACE_SHAPE,
    face_size: float = 0.0,
    relief_height: float = 0.0,
    design_scale: float = DESIGN_SCALE,
    relief_edge_chamfer: float = RELIEF_EDGE_CHAMFER,
) -> cq.Workplane:
    """The face coupon built from the second demo mark, the vase."""
    return build_face(SAMPLE_VARIANT, face_shape, face_size, relief_height, "raised", design_scale,
                      design_source="svg", design_file=SAMPLE_VASE_FILE,
                      relief_edge_chamfer=relief_edge_chamfer)


# ---------------------------------------------------------------------------
# Stage registry — maps CLI names to builder functions
# ---------------------------------------------------------------------------

# build.py reads these names without running the script, so they are spelled
# out rather than generated from stamp_set; the check below keeps the two in step.
STAGES = {
    "face_small": functools.partial(build_face, "small"),
    "face_medium": functools.partial(build_face, "medium"),
    "face_large": functools.partial(build_face, "large"),
    "face_medium_recessed": functools.partial(build_face, "medium_recessed"),
    "stamp_small": functools.partial(build_stamp, "small"),
    "stamp_medium": functools.partial(build_stamp, "medium"),
    "stamp_large": functools.partial(build_stamp, "large"),
    "stamp_medium_recessed": functools.partial(build_stamp, "medium_recessed"),
    "sample_art": build_sample_art,
    "sample_vase": build_sample_vase,
}

for _prefix in ("face_", "stamp_"):
    _staged = {name[len(_prefix):] for name in STAGES if name.startswith(_prefix)}
    if _staged != set(STAMP_SET):
        raise ValueError(
            f"stamp_set in config.json names {sorted(STAMP_SET)} but the {_prefix}* stages "
            f"in stamp.py name {sorted(_staged)}; they must match"
        )


# ---------------------------------------------------------------------------
# CLI parameters — each becomes a --flag that overrides config for one run
# ---------------------------------------------------------------------------

PARAMS = {
    "face_shape": (FACE_SHAPE, "round or square", str),
    "face_size": (0.0, "Face diameter or side length; 0 = the stamp's own from stamp_set"),
    "body_height": (BODY_HEIGHT, "Base to face, excluding relief"),
    "waist_depth": (WAIST_DEPTH, "Grip waist recess per side; 0 = straight"),
    "relief_height": (0.0, "Height of a raised mark or depth of a recessed one; 0 = the stamp's own"),
    "relief_mode": ("", "raised or recessed; empty = the stamp's own", str),
    "relief_edge_chamfer": (RELIEF_EDGE_CHAMFER, "Chamfer on the relief's outer edges; 0 = sharp"),
    "design_scale": (DESIGN_SCALE, "Fraction of the available face the mark fills"),
    "design_embolden": (DESIGN_EMBOLDEN, "Thicken every stroke by this much per side; 0 = as drawn"),
    "stroke_width": (0.0, "Line width given to centreline artwork, mm; 0 = the stamp's own"),
    "design_source": (DESIGN_SOURCE, "text, svg or dxf", str),
    "text": (DESIGN_TEXT, "Text of the mark (design_source text)", str),
    "font": (DESIGN_FONT, "Installed font family (design_source text)", str),
    "font_kind": (DESIGN_FONT_KIND, "regular, bold or italic", str),
    "font_path": (DESIGN_FONT_PATH, "A .ttf/.otf/.ttc file; overrides --font when set", str),
    "design_file": (DESIGN_FILE, "SVG or DXF path, relative to the project", str),
}


if __name__ == "__main__":
    run(__file__, STAGES, PARAMS)
