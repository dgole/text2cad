#!/usr/bin/env python3
"""
Tolerance coupons — measure this printer's fits instead of guessing them.

Description:
    A suite of small labelled test strips. Print, measure, try the mating
    parts by hand, and record the results in results.json so future projects
    design against measured clearances instead of a rule of thumb.

    Every strip runs along X. Steps sit at a fixed pitch with a debossed
    label under each one, and a title at the left end so the strip is still
    identifiable a week later. Nothing hangs below Z=0; no supports needed.

    Female strips (holes, slots, windows) step the clearance. One male part
    per fit type (a peg, a tab) is tried in every step, so a real printed
    pair is tested, not a hole against a drill bit.

Usage:
    python coupons.py peg_holes            # stage 1: vertical hole strip
    python coupons.py peg                  # the peg that goes in it
    python coupons.py peg_holes_horizontal # holes with axis parallel to the bed
    python coupons.py press_holes          # interference series, thicker strip
    python coupons.py tab                  # rectangular tab
    python coupons.py tab_slots            # slots, square mouth
    python coupons.py tab_slots_chamfered  # slots, 45 degree lead-in
    python coupons.py walls                # minimum wall comb
    python coupons.py gaps                 # minimum gap comb
    python coupons.py snap_beams           # cantilever snap beams, stepped thickness
    python coupons.py snap_receiver        # single window the beams click into
    python coupons.py peg_holes --peg-diameter 5
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import cadquery as cq  # noqa: E402
from cad.cli import load_config, run  # noqa: E402
from cad.geometry import filleted_box, on_build_plate  # noqa: E402

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

CFG = load_config(__file__)

STRIP = CFG["strip"]
STRIP_WALL = STRIP["wall"]
STRIP_THICKNESS = STRIP["thickness"]
STRIP_LABEL_BAND = STRIP["label_band"]
STRIP_GAP = STRIP["gap_between_steps"]
STRIP_END_MARGIN = STRIP["end_margin"]
STRIP_FILLET = STRIP["corner_fillet"]

LABEL = CFG["label"]
LABEL_HEIGHT = LABEL["height"]
LABEL_DEPTH = LABEL["depth"]
LABEL_FONT = LABEL["font"]
LABEL_KIND = LABEL["font_kind"]
TITLE_HEIGHT = LABEL["title_height"]

CLEAR = CFG["clearance_steps"]
CLEAR_MIN, CLEAR_MAX, CLEAR_STEP = CLEAR["min"], CLEAR["max"], CLEAR["step"]
PRESS = CFG["press_steps"]
PRESS_MIN, PRESS_MAX, PRESS_STEP = PRESS["min"], PRESS["max"], PRESS["step"]

PEG = CFG["peg"]
PEG_DIAMETER = PEG["diameter"]
PEG_LENGTH = PEG["length"]
PAD_THICKNESS = PEG["pad_thickness"]

PRESS_STRIP_THICKNESS = CFG["press"]["strip_thickness"]
PRESS_WALL = CFG["press"]["wall"]

HORIZ = CFG["horizontal"]
BAR_DEPTH = HORIZ["bar_depth"]
BAR_WALL_BELOW = HORIZ["wall_below_hole"]
BAR_WALL_ABOVE = HORIZ["wall_above_hole"]

TAB = CFG["tab"]
TAB_WIDTH = TAB["width"]
TAB_THICKNESS = TAB["thickness"]
TAB_LENGTH = TAB["length"]
TAB_CHAMFER = TAB["lead_in_chamfer"]

COMB = CFG["comb"]
WALL_MIN, WALL_MAX, WALL_STEP = COMB["wall_min"], COMB["wall_max"], COMB["wall_step"]
WALL_HEIGHT = COMB["wall_height"]
WALL_LENGTH = COMB["wall_length"]
WALL_BASE_THICKNESS = COMB["wall_base_thickness"]
GAP_MIN, GAP_MAX, GAP_STEP = COMB["gap_min"], COMB["gap_max"], COMB["gap_step"]
GAP_LENGTH = COMB["gap_length"]
GAP_STRIP_THICKNESS = COMB["gap_strip_thickness"]

SNAP = CFG["snap"]
SNAP_T_MIN, SNAP_T_MAX, SNAP_T_STEP = (
    SNAP["thickness_min"], SNAP["thickness_max"], SNAP["thickness_step"])
BEAM_LENGTH = SNAP["beam_length"]
BEAM_HEIGHT = SNAP["beam_height"]
CATCH_DEPTH = SNAP["catch_depth"]
CATCH_LENGTH = SNAP["catch_length"]
BEAM_PITCH = SNAP["beam_pitch"]
SPINE_WIDTH = SNAP["spine_width"]
RECEIVER_THICKNESS = SNAP["receiver_thickness"]
RECEIVER_MARGIN = SNAP["receiver_margin"]
RECEIVER_CLEARANCE = SNAP["receiver_clearance"]


# ---------------------------------------------------------------------------
# Step series and labels
# ---------------------------------------------------------------------------

def series(lo: float, hi: float, step: float) -> List[float]:
    """Inclusive arithmetic series lo, lo+step, ..., hi (step may be negative)."""
    if step == 0 or (hi - lo) * step < 0:
        raise ValueError(f"step {step} does not run from {lo} to {hi}")
    n = int(round((hi - lo) / step)) + 1
    return [round(lo + i * step, 4) for i in range(n)]


def label_for(value: float, signed: bool) -> str:
    """'+0.3', '-0.1', '0.0' for clearances; '1.2' for plain dimensions."""
    decimals = 2 if abs(value * 10 - round(value * 10)) > 1e-6 else 1
    if abs(value) < 1e-9:
        return f"{0:.{decimals}f}"
    return f"{value:+.{decimals}f}" if signed else f"{value:.{decimals}f}"


def series_labels(values: Sequence[float], signed: bool) -> List[str]:
    """Labels for a series, all with the same number of decimals."""
    decimals = max(2 if abs(v * 10 - round(v * 10)) > 1e-6 else 1 for v in values)
    out = []
    for v in values:
        if abs(v) < 1e-9:
            out.append(f"{0:.{decimals}f}")
        else:
            out.append(f"{v:+.{decimals}f}" if signed else f"{v:.{decimals}f}")
    return out


# ---------------------------------------------------------------------------
# Text
# ---------------------------------------------------------------------------

def text_solid(text: str, height: float, depth: float,
               font: str = LABEL_FONT, kind: str = LABEL_KIND) -> cq.Workplane:
    """
    Text as a solid, base on Z=0, extruded +depth, centred on the origin by
    its ink so a label sits where it is put regardless of glyph advance.
    """
    body = cq.Workplane("XY").text(
        text, height, depth, font=font, kind=kind,
        halign="center", valign="center", combine=True,
    )
    bb = body.val().BoundingBox()
    return body.translate((-bb.center.x, -bb.center.y, -bb.zmin))


def text_width(text: str, height: float) -> float:
    return text_solid(text, height, 1.0).val().BoundingBox().xlen


def deboss(body: cq.Workplane, text: str, x: float, y: float, top: float,
           height: float = LABEL_HEIGHT, depth: float = LABEL_DEPTH,
           rotate: float = 0.0) -> cq.Workplane:
    """Cut `text` into the face at z=top, centred at (x, y), rotated about Z."""
    t = text_solid(text, height, depth)
    if rotate:
        t = t.rotate((0, 0, 0), (0, 0, 1), rotate)
    return body.cut(t.translate((x, y, top - depth)))


# ---------------------------------------------------------------------------
# The generic strip
# ---------------------------------------------------------------------------

class Strip:
    """
    Layout of a step strip: a base plate, n feature stations along X at a
    fixed pitch, a label band along the -Y edge, an optional title standing
    on end at the left.

        y = feature_y : centreline of the features
        y = label_y   : centreline of the labels
    """

    def __init__(self, n: int, span_x: float, span_y: float, labels: Sequence[str],
                 title: Optional[str], thickness: float = STRIP_THICKNESS,
                 wall: float = STRIP_WALL, label_band: float = STRIP_LABEL_BAND,
                 gap: float = STRIP_GAP, end_margin: float = STRIP_END_MARGIN,
                 label_height: float = LABEL_HEIGHT):
        if len(labels) != n:
            raise ValueError(f"{n} stations but {len(labels)} labels")
        self.n = n
        self.thickness = thickness
        self.labels = list(labels)
        self.title = title
        self.label_height = label_height

        label_w = max(text_width(s, label_height) for s in labels)
        self.pitch = max(span_x + gap, label_w + 2.0)

        title_x = TITLE_HEIGHT + end_margin if title else 0.0
        left = end_margin + title_x
        self.length = left + (n - 1) * self.pitch + max(span_x, label_w) + end_margin
        if title:
            title_w = text_width(title, TITLE_HEIGHT)
            self.width = max(wall + span_y + wall + label_band, title_w + 2 * wall)
        else:
            self.width = wall + span_y + wall + label_band
        self.length = max(self.length, label_w + 2 * end_margin)

        self.x0 = -self.length / 2
        self.xs = [self.x0 + left + max(span_x, label_w) / 2 + i * self.pitch
                   for i in range(n)]
        self.feature_y = self.width / 2 - wall - span_y / 2
        self.label_y = -self.width / 2 + label_band / 2
        self.title_x = self.x0 + end_margin + TITLE_HEIGHT / 2

    def base(self) -> cq.Workplane:
        body = filleted_box(self.length, self.width, self.thickness, STRIP_FILLET)
        return self.engrave(body, self.thickness)

    def engrave(self, body: cq.Workplane, top: float) -> cq.Workplane:
        for x, s in zip(self.xs, self.labels):
            body = deboss(body, s, x, self.label_y, top, height=self.label_height)
        if self.title:
            body = deboss(body, self.title, self.title_x, 0.0, top,
                          height=TITLE_HEIGHT, rotate=90)
        return body


def check_solid(body: cq.Workplane, what: str) -> cq.Workplane:
    n = len(body.solids().vals())
    if n != 1 or not body.val().isValid():
        raise RuntimeError(f"{what}: {n} solids, valid={body.val().isValid()}")
    return on_build_plate(body)


# ---------------------------------------------------------------------------
# Round peg and holes
# ---------------------------------------------------------------------------

def peg(peg_diameter: float = PEG_DIAMETER, peg_length: float = PEG_LENGTH,
        pad_thickness: float = PAD_THICKNESS) -> cq.Workplane:
    """The one male peg, standing on a labelled pad."""
    label = f"PEG {label_for(peg_diameter, signed=False)}"
    s = Strip(1, peg_diameter, peg_diameter, [label], None, thickness=pad_thickness)
    body = s.base()
    post = (cq.Workplane("XY", origin=(s.xs[0], s.feature_y, pad_thickness))
            .circle(peg_diameter / 2).extrude(peg_length))
    return check_solid(body.union(post), "peg")


def hole_strip(title: str, diameters: Sequence[float], labels: Sequence[str],
               thickness: float, wall: float) -> cq.Workplane:
    s = Strip(len(diameters), max(diameters), max(diameters), labels, title,
              thickness=thickness, wall=wall)
    body = s.base()
    for x, d in zip(s.xs, diameters):
        cutter = (cq.Workplane("XY", origin=(x, s.feature_y, -1))
                  .circle(d / 2).extrude(thickness + 2))
        body = body.cut(cutter)
    return check_solid(body, title)


def peg_holes(peg_diameter: float = PEG_DIAMETER,
              clearance_min: float = CLEAR_MIN, clearance_max: float = CLEAR_MAX,
              clearance_step: float = CLEAR_STEP,
              strip_thickness: float = STRIP_THICKNESS) -> cq.Workplane:
    """Vertical through-holes, clearance stepped per side."""
    cs = series(clearance_min, clearance_max, clearance_step)
    return hole_strip("PEG V", [peg_diameter + 2 * c for c in cs],
                      series_labels(cs, signed=True), strip_thickness, STRIP_WALL)


def press_holes(peg_diameter: float = PEG_DIAMETER,
                press_min: float = PRESS_MIN, press_max: float = PRESS_MAX,
                press_step: float = PRESS_STEP,
                press_strip_thickness: float = PRESS_STRIP_THICKNESS) -> cq.Workplane:
    """Interference series in a thicker strip with more wall around each hole."""
    cs = series(press_min, press_max, press_step)
    return hole_strip("PRESS", [peg_diameter + 2 * c for c in cs],
                      series_labels(cs, signed=True), press_strip_thickness, PRESS_WALL)


def peg_holes_horizontal(peg_diameter: float = PEG_DIAMETER,
                         clearance_min: float = CLEAR_MIN, clearance_max: float = CLEAR_MAX,
                         clearance_step: float = CLEAR_STEP,
                         bar_depth: float = BAR_DEPTH) -> cq.Workplane:
    """
    A bar lying on the bed with holes running through it along Y. The roof
    of each hole is a bridge, so these print oval; labels sit on the top face
    above each hole.
    """
    cs = series(clearance_min, clearance_max, clearance_step)
    ds = [peg_diameter + 2 * c for c in cs]
    labels = series_labels(cs, signed=True)
    d_max = max(ds)

    label_w = max(text_width(s, LABEL_HEIGHT) for s in labels)
    pitch = max(d_max + STRIP_GAP, label_w + 2.0)
    title_w = text_width("PEG H", TITLE_HEIGHT)
    left = STRIP_END_MARGIN + title_w + STRIP_END_MARGIN
    length = left + (len(ds) - 1) * pitch + max(d_max, label_w) + STRIP_END_MARGIN
    height = BAR_WALL_BELOW + d_max + BAR_WALL_ABOVE
    z_hole = BAR_WALL_BELOW + d_max / 2
    if bar_depth < LABEL_HEIGHT + 2 * 0.8:
        raise ValueError(f"bar_depth {bar_depth} too narrow for {LABEL_HEIGHT} mm labels")

    body = filleted_box(length, bar_depth, height, STRIP_FILLET)
    x0 = -length / 2
    xs = [x0 + left + max(d_max, label_w) / 2 + i * pitch for i in range(len(ds))]
    for x, d, s in zip(xs, ds, labels):
        cutter = (cq.Workplane("XZ", origin=(x, bar_depth / 2 + 1, z_hole))
                  .circle(d / 2).extrude(bar_depth + 2))   # XZ normal is -Y
        body = body.cut(cutter)
        body = deboss(body, s, x, 0.0, height)
    body = deboss(body, "PEG H", x0 + STRIP_END_MARGIN + title_w / 2, 0.0, height,
                  height=TITLE_HEIGHT)
    return check_solid(body, "peg_holes_horizontal")


# ---------------------------------------------------------------------------
# Rectangular tab and slots
# ---------------------------------------------------------------------------

def tab(tab_width: float = TAB_WIDTH, tab_thickness: float = TAB_THICKNESS,
        tab_length: float = TAB_LENGTH, pad_thickness: float = PAD_THICKNESS) -> cq.Workplane:
    """The male tab: thickness along X, width along Y, standing on a pad."""
    label = f"TAB {label_for(tab_width, False)}x{label_for(tab_thickness, False)}"
    s = Strip(1, tab_thickness, tab_width, [label], None, thickness=pad_thickness)
    body = s.base()
    blade = (cq.Workplane("XY", origin=(s.xs[0], s.feature_y, pad_thickness))
             .rect(tab_thickness, tab_width).extrude(tab_length))
    return check_solid(body.union(blade), "tab")


def slot_strip(title: str, chamfer: float, tab_width: float, tab_thickness: float,
               cs: Sequence[float], thickness: float) -> cq.Workplane:
    sizes = [(tab_thickness + 2 * c, tab_width + 2 * c) for c in cs]
    labels = series_labels(cs, signed=True)
    span_x = max(w for w, _ in sizes) + 2 * chamfer
    span_y = max(d for _, d in sizes) + 2 * chamfer
    s = Strip(len(cs), span_x, span_y, labels, title, thickness=thickness)
    body = s.base()
    for x, (w, d) in zip(s.xs, sizes):
        cutter = (cq.Workplane("XY", origin=(x, s.feature_y, -1))
                  .rect(w, d).extrude(thickness + 2))
        if chamfer > 0:
            lead_in = (cq.Workplane("XY", origin=(x, s.feature_y, thickness - chamfer))
                       .rect(w, d)
                       .workplane(offset=chamfer + 0.01)
                       .rect(w + 2 * chamfer + 0.02, d + 2 * chamfer + 0.02)
                       .loft())
            cutter = cutter.union(lead_in)
        body = body.cut(cutter)
    return check_solid(body, title)


def tab_slots(tab_width: float = TAB_WIDTH, tab_thickness: float = TAB_THICKNESS,
              clearance_min: float = CLEAR_MIN, clearance_max: float = CLEAR_MAX,
              clearance_step: float = CLEAR_STEP,
              strip_thickness: float = STRIP_THICKNESS) -> cq.Workplane:
    """Through-slots with a square mouth."""
    cs = series(clearance_min, clearance_max, clearance_step)
    return slot_strip("TAB", 0.0, tab_width, tab_thickness, cs, strip_thickness)


def tab_slots_chamfered(tab_width: float = TAB_WIDTH, tab_thickness: float = TAB_THICKNESS,
                        clearance_min: float = CLEAR_MIN, clearance_max: float = CLEAR_MAX,
                        clearance_step: float = CLEAR_STEP,
                        lead_in_chamfer: float = TAB_CHAMFER,
                        strip_thickness: float = STRIP_THICKNESS) -> cq.Workplane:
    """The same slots with a 45 degree lead-in chamfer around each mouth."""
    if lead_in_chamfer >= strip_thickness / 2:
        raise ValueError(f"lead_in_chamfer {lead_in_chamfer} must be under half the "
                         f"strip thickness {strip_thickness}")
    cs = series(clearance_min, clearance_max, clearance_step)
    return slot_strip("TAB C", lead_in_chamfer, tab_width, tab_thickness, cs, strip_thickness)


# ---------------------------------------------------------------------------
# Minimum wall and minimum gap
# ---------------------------------------------------------------------------

def walls(wall_min: float = WALL_MIN, wall_max: float = WALL_MAX,
          wall_step: float = WALL_STEP, wall_height: float = WALL_HEIGHT,
          wall_length: float = WALL_LENGTH) -> cq.Workplane:
    """Free-standing walls of stepped thickness on a thin base."""
    ts = series(wall_min, wall_max, wall_step)
    s = Strip(len(ts), max(ts), wall_length, series_labels(ts, signed=False), "WALL",
              thickness=WALL_BASE_THICKNESS)
    body = s.base()
    for x, t in zip(s.xs, ts):
        fin = (cq.Workplane("XY", origin=(x, s.feature_y, WALL_BASE_THICKNESS))
               .rect(t, wall_length).extrude(wall_height))
        body = body.union(fin)
    return check_solid(body, "walls")


def gaps(gap_min: float = GAP_MIN, gap_max: float = GAP_MAX, gap_step: float = GAP_STEP,
         gap_length: float = GAP_LENGTH,
         gap_strip_thickness: float = GAP_STRIP_THICKNESS) -> cq.Workplane:
    """Through-slots of stepped width in a solid strip."""
    gs = series(gap_min, gap_max, gap_step)
    s = Strip(len(gs), max(gs), gap_length, series_labels(gs, signed=False), "GAP",
              thickness=gap_strip_thickness)
    body = s.base()
    for x, g in zip(s.xs, gs):
        cutter = (cq.Workplane("XY", origin=(x, s.feature_y, -1))
                  .rect(g, gap_length).extrude(gap_strip_thickness + 2))
        body = body.cut(cutter)
    return check_solid(body, "gaps")


# ---------------------------------------------------------------------------
# Cantilever snap-fit
# ---------------------------------------------------------------------------

def snap_head_width(thickness_max: float) -> float:
    """Every beam ends in the same head so one window fits them all."""
    return thickness_max


def snap_beams(snap_thickness_min: float = SNAP_T_MIN, snap_thickness_max: float = SNAP_T_MAX,
               snap_thickness_step: float = SNAP_T_STEP,
               beam_length: float = BEAM_LENGTH, beam_height: float = BEAM_HEIGHT,
               catch_depth: float = CATCH_DEPTH) -> cq.Workplane:
    """
    A spine along X with cantilever beams sticking out in +Y. Each beam is a
    vertical plate of stepped thickness (along X) that deflects in X. Every
    beam ends in the same head: thickness_max wide, with a hook of
    catch_depth on its +X face, so one window fits them all and each beam
    has to deflect by the same amount to click in.
    """
    ts = series(snap_thickness_min, snap_thickness_max, snap_thickness_step)
    labels = series_labels(ts, signed=False)
    head_w = snap_head_width(snap_thickness_max)
    label_w = max(text_width(s, LABEL_HEIGHT) for s in labels)
    pitch = max(BEAM_PITCH, label_w + 2.0, head_w + catch_depth + STRIP_GAP)
    title_w = text_width("SNAP", TITLE_HEIGHT)
    left = STRIP_END_MARGIN + title_w + STRIP_END_MARGIN
    length = left + (len(ts) - 1) * pitch + max(head_w + catch_depth, label_w) + STRIP_END_MARGIN
    if SPINE_WIDTH < LABEL_HEIGHT + 2.0:
        raise ValueError(f"spine_width {SPINE_WIDTH} too narrow for {LABEL_HEIGHT} mm labels")
    if catch_depth >= CATCH_LENGTH:
        raise ValueError(f"catch_depth {catch_depth} leaves no crest in catch_length {CATCH_LENGTH}")

    spine = filleted_box(length, SPINE_WIDTH, beam_height, STRIP_FILLET)
    body = spine
    x0 = -length / 2
    xs = [x0 + left + max(head_w + catch_depth, label_w) / 2 + i * pitch for i in range(len(ts))]
    y_root = SPINE_WIDTH / 2
    for x, t, s in zip(xs, ts, labels):
        beam = (cq.Workplane("XY", origin=(x, y_root + beam_length / 2, 0))
                .rect(t, beam_length + 0.01).extrude(beam_height))
        # Head profile in XY, hook on +X: ramp up over catch_depth at 45 degrees
        # then a flat crest, square retention face back at the beam.
        y_h = y_root + beam_length
        hx = head_w / 2
        head = (cq.Workplane("XY")
                .polyline([
                    (x - hx, y_h),
                    (x + hx + catch_depth, y_h),
                    (x + hx + catch_depth, y_h + CATCH_LENGTH - catch_depth),
                    (x + hx, y_h + CATCH_LENGTH),
                    (x - hx, y_h + CATCH_LENGTH),
                ]).close().extrude(beam_height))
        body = body.union(beam).union(head)
        body = deboss(body, s, x, 0.0, beam_height)
    body = deboss(body, "SNAP", x0 + STRIP_END_MARGIN + title_w / 2, 0.0, beam_height,
                  height=TITLE_HEIGHT)
    return check_solid(body, "snap_beams")


def snap_receiver(snap_thickness_max: float = SNAP_T_MAX, beam_height: float = BEAM_HEIGHT,
                  receiver_thickness: float = RECEIVER_THICKNESS,
                  receiver_clearance: float = RECEIVER_CLEARANCE) -> cq.Workplane:
    """
    A small plate with one window that any beam's head passes through, so
    beams are tested one at a time: hold the plate, push a beam in until it
    clicks, pull. The hook catches on the underside of the plate.
    """
    win_x = snap_head_width(snap_thickness_max) + 2 * receiver_clearance
    win_y = beam_height + 2 * receiver_clearance
    label = f"SNAP W{label_for(win_x, False)}"
    s = Strip(1, win_x, win_y, [label], None, thickness=receiver_thickness,
              wall=RECEIVER_MARGIN, end_margin=RECEIVER_MARGIN)
    body = s.base()
    cutter = (cq.Workplane("XY", origin=(s.xs[0], s.feature_y, -1))
              .rect(win_x, win_y).extrude(receiver_thickness + 2))
    return check_solid(body.cut(cutter), "snap_receiver")


# ---------------------------------------------------------------------------
# Registry and CLI
# ---------------------------------------------------------------------------

STAGES = {
    "peg_holes": peg_holes,
    "peg": peg,
    "peg_holes_horizontal": peg_holes_horizontal,
    "press_holes": press_holes,
    "tab": tab,
    "tab_slots": tab_slots,
    "tab_slots_chamfered": tab_slots_chamfered,
    "walls": walls,
    "gaps": gaps,
    "snap_beams": snap_beams,
    "snap_receiver": snap_receiver,
}

PARAMS = {
    "peg_diameter": (PEG_DIAMETER, "Nominal peg diameter"),
    "peg_length": (PEG_LENGTH, "Peg length above its pad"),
    "clearance_min": (CLEAR_MIN, "First per-side clearance step"),
    "clearance_max": (CLEAR_MAX, "Last per-side clearance step"),
    "clearance_step": (CLEAR_STEP, "Clearance step size"),
    "press_min": (PRESS_MIN, "First press-fit step (0 or negative)"),
    "press_max": (PRESS_MAX, "Last press-fit step (negative)"),
    "press_step": (PRESS_STEP, "Press-fit step size (negative)"),
    "strip_thickness": (STRIP_THICKNESS, "Plate thickness of the clearance strips"),
    "press_strip_thickness": (PRESS_STRIP_THICKNESS, "Plate thickness of the press strip"),
    "bar_depth": (BAR_DEPTH, "Length of each horizontal hole"),
    "tab_width": (TAB_WIDTH, "Tab width (along Y)"),
    "tab_thickness": (TAB_THICKNESS, "Tab thickness (along X)"),
    "tab_length": (TAB_LENGTH, "Tab length above its pad"),
    "lead_in_chamfer": (TAB_CHAMFER, "45 degree chamfer at each slot mouth"),
    "wall_min": (WALL_MIN, "Thinnest wall in the comb"),
    "wall_max": (WALL_MAX, "Thickest wall in the comb"),
    "wall_step": (WALL_STEP, "Wall step"),
    "gap_min": (GAP_MIN, "Narrowest gap in the comb"),
    "gap_max": (GAP_MAX, "Widest gap in the comb"),
    "gap_step": (GAP_STEP, "Gap step"),
    "snap_thickness_min": (SNAP_T_MIN, "Thinnest snap beam"),
    "snap_thickness_max": (SNAP_T_MAX, "Thickest snap beam (also the head width)"),
    "snap_thickness_step": (SNAP_T_STEP, "Beam thickness step"),
    "beam_length": (BEAM_LENGTH, "Beam length from spine to catch"),
    "catch_depth": (CATCH_DEPTH, "Hook height = tip deflection to click"),
    "receiver_clearance": (RECEIVER_CLEARANCE, "Window clearance per side"),
}

if __name__ == "__main__":
    run(__file__, STAGES, PARAMS)
