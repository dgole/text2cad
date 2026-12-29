"""
Snowman figurine with a name engraved on the back.

Three stacked balls, coal-dimple eyes and buttons, a carrot nose. Front is
-Y, back is +Y. Prints standing on the flat under the base ball.

    python snowman.py snowman                 # the figurine, name from config.json
    python snowman.py snowman --name "MAYA"   # same snowman, another name
    python snowman.py name_test --name "MAYA" # small tile to check the engraving
"""

from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import cadquery as cq  # noqa: E402
from cad.cli import load_config, run  # noqa: E402
from cad.geometry import on_build_plate  # noqa: E402

CFG = load_config(__file__)

BASE_BALL_DIAMETER = CFG["base_ball_diameter"]
TORSO_BALL_DIAMETER = CFG["torso_ball_diameter"]
HEAD_BALL_DIAMETER = CFG["head_ball_diameter"]
MAX_OVERHANG_DEG = CFG["max_overhang_deg"]

NAME = CFG["name"]
NAME_FONT = CFG["name_font"]
NAME_FONT_KIND = CFG["name_font_kind"]
NAME_ENGRAVE_DEPTH = CFG["name_engrave_depth"]
NAME_MAX_LETTER_HEIGHT = CFG["name_max_letter_height"]
NAME_MIN_LETTER_HEIGHT = CFG["name_min_letter_height"]
NAME_MAX_WIDTH_FRACTION = CFG["name_max_width_fraction"]

EYE_DIAMETER = CFG["eye_diameter"]
EYE_ELEVATION_DEG = CFG["eye_elevation_deg"]
EYE_SPACING_DEG = CFG["eye_spacing_deg"]
BUTTON_DIAMETER = CFG["button_diameter"]
BUTTON_ELEVATIONS_DEG = CFG["button_elevations_deg"]

MOUTH_STONE_COUNT = CFG["mouth_stone_count"]
MOUTH_STONE_DIAMETER = CFG["mouth_stone_diameter"]
MOUTH_HALF_WIDTH_DEG = CFG["mouth_half_width_deg"]
MOUTH_CORNER_ELEVATION_DEG = CFG["mouth_corner_elevation_deg"]
MOUTH_SMILE_DROP_DEG = CFG["mouth_smile_drop_deg"]

NOSE_BASE_DIAMETER = CFG["nose_base_diameter"]
NOSE_TIP_DIAMETER = CFG["nose_tip_diameter"]
NOSE_LENGTH = CFG["nose_length"]
NOSE_ELEVATION_DEG = CFG["nose_elevation_deg"]
NOSE_TILT_UP_DEG = CFG["nose_tilt_up_deg"]
NOSE_BULGE = CFG["nose_bulge"]
NOSE_GROOVE_COUNT = CFG["nose_groove_count"]
NOSE_GROOVE_DEPTH = CFG["nose_groove_depth"]

PIPE_MOUTH_STONE = CFG["pipe_mouth_stone"]
PIPE_HEADING_DEG = CFG["pipe_heading_deg"]
PIPE_STEM_LEAN_DEG = CFG["pipe_stem_lean_deg"]
PIPE_STEM_LENGTH = CFG["pipe_stem_length"]
PIPE_STEM_DIAMETER = CFG["pipe_stem_diameter"]
PIPE_BOWL_DIAMETER = CFG["pipe_bowl_diameter"]
PIPE_BOWL_HEIGHT = CFG["pipe_bowl_height"]
PIPE_BOWL_HOLLOW_DIAMETER = CFG["pipe_bowl_hollow_diameter"]
PIPE_BOWL_HOLLOW_DEPTH = CFG["pipe_bowl_hollow_depth"]
PIPE_BOWL_SHOULDER_FILLET = CFG["pipe_bowl_shoulder_fillet"]
PIPE_BOWL_RIM_FILLET = CFG["pipe_bowl_rim_fillet"]

HAT_CROWN_DIAMETER = CFG["hat_crown_diameter"]
HAT_CROWN_HEIGHT = CFG["hat_crown_height"]
HAT_BRIM_DIAMETER = CFG["hat_brim_diameter"]
HAT_BRIM_EDGE_THICKNESS = CFG["hat_brim_edge_thickness"]
HAT_TOP_EDGE_FILLET = CFG["hat_top_edge_fillet"]
HAT_BRIM_EDGE_FILLET = CFG["hat_brim_edge_fillet"]
HAT_CROWN_BASE_FILLET = CFG["hat_crown_base_fillet"]

SCARF_THICKNESS = CFG["scarf_thickness"]
SCARF_TAIL_WIDTH = CFG["scarf_tail_width"]
SCARF_TAIL_THICKNESS = CFG["scarf_tail_thickness"]
SCARF_TAIL_SIDE_DEG = CFG["scarf_tail_side_deg"]
SCARF_TAIL_END_ELEVATION_DEG = CFG["scarf_tail_end_elevation_deg"]
SCARF_TAIL_BLEND_RADIUS = CFG["scarf_tail_blend_radius"]
SCARF_TAIL_EDGE_RADIUS = CFG["scarf_tail_edge_radius"]
SCARF_FRINGE_COUNT = CFG["scarf_fringe_count"]
SCARF_FRINGE_LENGTH = CFG["scarf_fringe_length"]
SCARF_FRINGE_GAP = CFG["scarf_fringe_gap"]

# Narrowest strip this printer lays down cleanly: two passes of the 0.4 mm nozzle.
MIN_PRINTED_WIDTH = 0.8

ARM_STICK_DIAMETER = CFG["arm_stick_diameter"]
SHOULDER_ELEVATION_DEG = CFG["shoulder_elevation_deg"]
WAVING_ARM_SIDE = CFG["waving_arm_side"]
WAVING_ARM_LENGTH = CFG["waving_arm_length"]
WAVING_ARM_BASE_DIAMETER = CFG["waving_arm_base_diameter"]
WAVING_ARM_TIP_DIAMETER = CFG["waving_arm_tip_diameter"]
WAVING_ARM_LEAN_START_DEG = CFG["waving_arm_lean_start_deg"]
WAVING_ARM_LEAN_END_DEG = CFG["waving_arm_lean_end_deg"]
WAVING_ARM_CROOK_DEG = CFG["waving_arm_crook_deg"]
WAVING_ARM_FORWARD_DEG = CFG["waving_arm_forward_deg"]
WAVING_ARM_TWIGS = CFG["waving_arm_twigs"]
TWIG_BASE_DIAMETER = CFG["twig_base_diameter"]
TWIG_TIP_DIAMETER = CFG["twig_tip_diameter"]
HIP_HAND_ELEVATION_DEG = CFG["hip_hand_elevation_deg"]
HIP_ELBOW_REACH = CFG["hip_elbow_reach"]

NAME_TEST_THICKNESS = CFG["name_test_thickness"]

Point = Tuple[float, float, float]


# ---------------------------------------------------------------------------
# Ball stack
# ---------------------------------------------------------------------------

def ball_centers(radii: List[float], max_overhang_deg: float) -> List[float]:
    """
    Height of each ball's centre above the bed, bottom ball first.

    The underside of a ball leans out further the lower you go: at an angle
    phi below its equator the surface overhangs by phi from vertical. So the
    base ball is sliced flat at phi = max_overhang, and every other ball is
    sunk into the one below until the seam between them sits at that same
    angle. Nothing on any ball then overhangs more than max_overhang.
    """
    if not 0 < max_overhang_deg < 90:
        raise ValueError(f"max_overhang_deg must be between 0 and 90, got {max_overhang_deg}")
    t = math.radians(max_overhang_deg)

    z = radii[0] * math.sin(t)
    centers = [z]
    for below, above in zip(radii, radii[1:]):
        seam_radius = above * math.cos(t)
        if seam_radius >= below:
            raise ValueError(
                f"a ball of radius {above} needs a seam {seam_radius:.1f} mm in radius at "
                f"max_overhang_deg {max_overhang_deg}, wider than the ball below it "
                f"(radius {below}); make the upper ball smaller or the lower one larger"
            )
        z += above * math.sin(t) + math.sqrt(below ** 2 - seam_radius ** 2)
        centers.append(z)
    return centers


def ball(radius: float, z: float) -> cq.Workplane:
    return cq.Workplane("XY").sphere(radius).translate((0, 0, z))


def on_ball(radius: float, z: float, elevation_deg: float, side_deg: float = 0.0) -> Point:
    """Point on the front of a ball: elevation above its equator, side_deg toward +X."""
    el, az = math.radians(elevation_deg), math.radians(side_deg)
    return (
        radius * math.cos(el) * math.sin(az),
        -radius * math.cos(el) * math.cos(az),
        z + radius * math.sin(el),
    )


def mouth_stones(head_r: float, head_z: float, corner_elevation_deg: float,
                 seam_elevation_deg: float) -> List[Point]:
    """
    Centres of the mouth stones: a parabolic smile on the front of the head,
    symmetric about the centreline, lowest in the middle.
    """
    count = MOUTH_STONE_COUNT
    if count == 0:
        return []
    if count < 2:
        raise ValueError(f"mouth_stone_count must be 0 or at least 2, got {count}")

    def smile(t: float) -> Point:
        # t runs from -1 at one corner to +1 at the other.
        elevation = corner_elevation_deg - MOUTH_SMILE_DROP_DEG * (1.0 - t * t)
        return on_ball(head_r, head_z, elevation, t * MOUTH_HALF_WIDTH_DEG)

    # Equal steps in t bunch the stones up in the middle, where the smile is
    # flat, so walk the curve and set them at equal distances along it.
    samples = 400
    ts = [2.0 * i / samples - 1.0 for i in range(samples + 1)]
    walked = [0.0]
    for a, b in zip(ts, ts[1:]):
        walked.append(walked[-1] + math.dist(smile(a), smile(b)))

    points = []
    for i in range(count):
        target = walked[-1] * i / (count - 1)
        j = min(range(samples + 1), key=lambda k: abs(walked[k] - target))
        points.append(smile(ts[j]))

    spacing = min(math.dist(a, b) for a, b in zip(points, points[1:]))
    if spacing <= MOUTH_STONE_DIAMETER:
        raise ValueError(
            f"mouth stones are {spacing:.2f} mm apart, not more than mouth_stone_diameter "
            f"{MOUTH_STONE_DIAMETER}; use fewer stones, smaller ones, or a wider mouth"
        )
    lowest_deg = corner_elevation_deg - MOUTH_SMILE_DROP_DEG
    stone_deg = math.degrees(MOUTH_STONE_DIAMETER / 2 / head_r)
    if lowest_deg - stone_deg <= seam_elevation_deg:
        raise ValueError(
            f"the middle of the mouth reaches {lowest_deg - stone_deg:.1f} deg on the head, "
            f"into the seam with the torso at {seam_elevation_deg:.1f} deg; raise "
            f"mouth_corner_elevation_deg or reduce mouth_smile_drop_deg"
        )
    return points


def ring_edges(body: cq.Workplane, radius: float, heights: List[float]) -> List[cq.Edge]:
    """The horizontal circular edges of a solid with this radius at these heights."""
    found = []
    for z in heights:
        # A ring can come out of a union split into more than one arc.
        arcs = [
            e for e in body.val().Edges()
            if e.geomType() == "CIRCLE" and abs(e.radius() - radius) < 1e-6
            and abs(e.Center().z - z) < 1e-6
        ]
        if not arcs:
            raise RuntimeError(f"found no edge of radius {radius} at z={z:.2f} to round")
        found += arcs
    return found


# ---------------------------------------------------------------------------
# Hat
# ---------------------------------------------------------------------------

def top_hat(head_r: float, head_z: float, max_overhang_deg: float) -> cq.Workplane:
    """
    Top hat to union onto the head: a crown, a brim, and under the brim a
    cone that carries it down onto the head at max_overhang_deg, so the brim
    is never a ledge hanging in the air.

    The hat is pulled down until the wall of the crown meets the head, which
    puts the top of the brim at the height where the head is as wide as the
    crown.
    """
    crown_r, brim_r = HAT_CROWN_DIAMETER / 2, HAT_BRIM_DIAMETER / 2
    if not crown_r < head_r:
        raise ValueError(
            f"hat_crown_diameter {HAT_CROWN_DIAMETER} must be smaller than the head "
            f"({2 * head_r}) for the hat to sit down onto it"
        )
    if not brim_r > crown_r:
        raise ValueError(
            f"hat_brim_diameter {HAT_BRIM_DIAMETER} must be larger than "
            f"hat_crown_diameter {HAT_CROWN_DIAMETER}"
        )
    seat_above_centre = math.sqrt(head_r ** 2 - crown_r ** 2)
    seat = head_z + seat_above_centre  # top face of the brim
    dome = head_r - seat_above_centre  # how far the head rises inside the crown
    if HAT_CROWN_HEIGHT <= dome:
        raise ValueError(
            f"hat_crown_height {HAT_CROWN_HEIGHT} does not cover the {dome:.1f} mm of head "
            f"inside the crown; the head would poke through the top of the hat"
        )

    # The cone under the brim, as the line z = apex + r * rise in a section
    # through the axis. Its apex must be buried in the head.
    rise = 1.0 / math.tan(math.radians(max_overhang_deg))
    cone_top = seat - HAT_BRIM_EDGE_THICKNESS
    apex = cone_top - brim_r * rise
    if abs(apex - head_z) >= head_r:
        raise ValueError(
            f"hat_brim_diameter {HAT_BRIM_DIAMETER} is too wide: at max_overhang_deg "
            f"{max_overhang_deg} the cone under the brim comes out through the bottom of the head"
        )

    # Where that cone lands on the head: it must stop short of the eyes.
    k = apex - head_z
    lands_r = (-k * rise + math.sqrt(head_r ** 2 * (1 + rise ** 2) - k ** 2)) / (1 + rise ** 2)
    lands_deg = math.degrees(math.asin((k + lands_r * rise) / head_r))
    eye_top_deg = EYE_ELEVATION_DEG + math.degrees(EYE_DIAMETER / 2 / head_r)
    if lands_deg <= eye_top_deg:
        raise ValueError(
            f"the underside of the hat brim lands on the head at {lands_deg:.1f} deg, over the "
            f"eyes (their tops are at {eye_top_deg:.1f} deg); narrow hat_brim_diameter, "
            f"widen hat_crown_diameter, or lower eye_elevation_deg"
        )

    # The crown starts below the seat so its end is buried, not resting on
    # the exact circle where it meets the head.
    sink = min(3.0, seat_above_centre)
    crown = (
        cq.Workplane("XY", origin=(0, 0, seat - sink))
        .circle(crown_r).extrude(HAT_CROWN_HEIGHT + sink)
    )
    if HAT_TOP_EDGE_FILLET > 0:
        crown = crown.faces(">Z").edges().fillet(HAT_TOP_EDGE_FILLET)
    brim = (
        cq.Workplane("XY", origin=(0, 0, cone_top))
        .circle(brim_r).extrude(HAT_BRIM_EDGE_THICKNESS)
    )
    under = cq.Solid.makeCone(
        brim_r, 0.0, cone_top - apex, pnt=cq.Vector(0, 0, cone_top), dir=cq.Vector(0, 0, -1),
    )
    hat = crown.union(brim).union(cq.Workplane("XY").add(under))

    if HAT_BRIM_EDGE_FILLET > 0:
        # The top fillet uses its full radius of the rim's height; the bottom
        # one only turns from vertical to the cone, so it uses less.
        used = HAT_BRIM_EDGE_FILLET * (1 + math.tan(math.radians(max_overhang_deg) / 2))
        if used >= HAT_BRIM_EDGE_THICKNESS:
            raise ValueError(
                f"hat_brim_edge_fillet {HAT_BRIM_EDGE_FILLET} needs {used:.2f} mm of rim, more than "
                f"hat_brim_edge_thickness {HAT_BRIM_EDGE_THICKNESS}"
            )
    if HAT_BRIM_EDGE_FILLET + HAT_CROWN_BASE_FILLET >= brim_r - crown_r:
        raise ValueError(
            f"hat_brim_edge_fillet {HAT_BRIM_EDGE_FILLET} and hat_crown_base_fillet "
            f"{HAT_CROWN_BASE_FILLET} do not both fit on a brim {brim_r - crown_r:.1f} mm wide"
        )
    if HAT_BRIM_EDGE_FILLET > 0:
        hat = cq.Workplane("XY").add(
            hat.val().fillet(HAT_BRIM_EDGE_FILLET, ring_edges(hat, brim_r, [seat, cone_top]))
        )
    if HAT_CROWN_BASE_FILLET > 0:
        hat = cq.Workplane("XY").add(
            hat.val().fillet(HAT_CROWN_BASE_FILLET, ring_edges(hat, crown_r, [seat]))
        )
    return hat


# ---------------------------------------------------------------------------
# Nose
# ---------------------------------------------------------------------------

def carrot_nose(root: Point) -> cq.Workplane:
    """
    Carrot to union onto the head, leaving it at `root` and pointing forward.

    It is a solid of revolution. Its outline swells out from a straight cone
    (fat near the face, tapering late), runs tangent onto a ball at the tip,
    and is nicked by a few shallow rings at uneven spacings.
    """
    root_r, tip_r, length = NOSE_BASE_DIAMETER / 2, NOSE_TIP_DIAMETER / 2, NOSE_LENGTH
    if tip_r >= root_r or length <= NOSE_TIP_DIAMETER:
        raise ValueError(
            f"nose_tip_diameter {NOSE_TIP_DIAMETER} must be smaller than both "
            f"nose_base_diameter {NOSE_BASE_DIAMETER} and nose_length {NOSE_LENGTH}"
        )
    if not 0 <= NOSE_BULGE < 1:
        raise ValueError(f"nose_bulge must be at least 0 and below 1, got {NOSE_BULGE}")

    # Radius along the nose, s = distance from the face:
    #   r(s) = end_r + (root_r - end_r) * (1 - u) * (1 + bulge * u),   u = s / end_s
    # It stops at (end_s, end_r), where it has to meet the tip ball tangentially.
    # The ball fixes that point given the outline's slope there, and the slope
    # depends on the point, so settle the two against each other.
    slope_angle = 0.0
    for _ in range(30):
        end_r = tip_r * math.cos(slope_angle)
        end_s = length - tip_r + tip_r * math.sin(slope_angle)
        slope_angle = math.atan((1 + NOSE_BULGE) * (root_r - end_r) / end_s)

    grooves = []
    for i in range(NOSE_GROOVE_COUNT):
        # Evenly spread over the middle of the nose, then pushed off the beat.
        at = 0.12 + 0.68 * (i + 0.5 + 0.3 * math.sin(2.4 * i + 1.0)) / NOSE_GROOVE_COUNT
        grooves.append((at * end_s, NOSE_GROOVE_DEPTH * (0.65 + 0.35 * math.cos(1.9 * i))))
    groove_width = 0.45

    def radius(s: float) -> float:
        u = s / end_s
        if u < 0:  # buried in the head: carry on straight back
            r = root_r - (1 - NOSE_BULGE) * (root_r - end_r) * u
        else:
            r = end_r + (root_r - end_r) * (1 - u) * (1 + NOSE_BULGE * u)
        return r - sum(depth * math.exp(-((s - at) / groove_width) ** 2) for at, depth in grooves)

    bury = NOSE_BASE_DIAMETER
    steps = int(round((end_s + bury) / 0.1))
    outline = [(-bury + (end_s + bury) * i / steps) for i in range(steps + 1)]
    outline = [(radius(s), s) for s in outline]
    nose = (
        cq.Workplane("XZ")
        .moveTo(0, -bury).lineTo(*outline[0])
        .spline(outline[1:], includeCurrent=True)
        .lineTo(0, end_s).close()
        .revolve(360, (0, 0, 0), (0, 1, 0))
        .union(cq.Workplane("XY").sphere(tip_r).translate((0, 0, length - tip_r)))
    )
    # Built pointing up; tip it forward (-Y), leaving it tilted up by the tilt.
    return nose.rotate((0, 0, 0), (1, 0, 0), 90 - NOSE_TILT_UP_DEG).translate(root)


# ---------------------------------------------------------------------------
# Pipe
# ---------------------------------------------------------------------------

def pipe(mouth: Point, max_overhang_deg: float) -> cq.Workplane:
    """
    Corncob pipe to union onto the head, its stem starting at `mouth`.

    A pipe that droops would start printing in mid-air at the bottom of its
    bowl. This one climbs: the stem rises from the face, and the bowl stands
    on the end of it with a cone for an underside, the point of the cone
    buried in the rounded end of the stem.
    """
    heading, lean = math.radians(PIPE_HEADING_DEG), math.radians(PIPE_STEM_LEAN_DEG)
    reach = PIPE_STEM_LENGTH
    foot = (
        mouth[0] + reach * math.sin(lean) * math.sin(heading),
        mouth[1] - reach * math.sin(lean) * math.cos(heading),
        mouth[2] + reach * math.cos(lean),
    )
    stem = stick(mouth, foot, PIPE_STEM_DIAMETER, max_overhang_deg, "pipe stem",
                 bury_lower=PIPE_STEM_DIAMETER)

    bowl_r = PIPE_BOWL_DIAMETER / 2
    wall = (PIPE_BOWL_DIAMETER - PIPE_BOWL_HOLLOW_DIAMETER) / 2
    if wall < MIN_PRINTED_WIDTH:
        raise ValueError(
            f"the pipe bowl's wall is {wall:.2f} mm (pipe_bowl_diameter {PIPE_BOWL_DIAMETER} around "
            f"pipe_bowl_hollow_diameter {PIPE_BOWL_HOLLOW_DIAMETER}); it needs {MIN_PRINTED_WIDTH} mm to print"
        )
    if PIPE_BOWL_RIM_FILLET >= wall:
        raise ValueError(
            f"pipe_bowl_rim_fillet {PIPE_BOWL_RIM_FILLET} must be less than the bowl's {wall:.2f} mm wall"
        )
    if PIPE_BOWL_HOLLOW_DEPTH >= PIPE_BOWL_HEIGHT:
        raise ValueError(
            f"pipe_bowl_hollow_depth {PIPE_BOWL_HOLLOW_DEPTH} must be less than "
            f"pipe_bowl_height {PIPE_BOWL_HEIGHT}"
        )

    # Bowl with its point at the origin: cone up to the shoulder, then straight.
    shoulder = bowl_r / math.tan(math.radians(max_overhang_deg))
    top = shoulder + PIPE_BOWL_HEIGHT
    bowl = (
        cq.Workplane("XZ")
        .polyline([(0, 0), (bowl_r, shoulder), (bowl_r, top), (0, top)])
        .close()
        .revolve(360, (0, 0, 0), (0, 1, 0))
    )
    if PIPE_BOWL_SHOULDER_FILLET > 0:
        bowl = cq.Workplane("XY").add(
            bowl.val().fillet(PIPE_BOWL_SHOULDER_FILLET, ring_edges(bowl, bowl_r, [shoulder]))
        )
    if PIPE_BOWL_RIM_FILLET > 0:
        bowl = cq.Workplane("XY").add(
            bowl.val().fillet(PIPE_BOWL_RIM_FILLET, ring_edges(bowl, bowl_r, [top]))
        )
    hollow = (
        cq.Workplane("XY", origin=(0, 0, top - PIPE_BOWL_HOLLOW_DEPTH))
        .circle(PIPE_BOWL_HOLLOW_DIAMETER / 2).extrude(PIPE_BOWL_HOLLOW_DEPTH)
    )
    return stem.union(bowl.cut(hollow).translate(foot))


# ---------------------------------------------------------------------------
# Scarf
# ---------------------------------------------------------------------------

def round_between(body: cq.Workplane, radius: float, is_face, is_wall) -> cq.Workplane:
    """
    Fillet every edge of a solid where a face matching `is_face` meets one
    matching `is_wall`. Edges are picked by the two surfaces they join, not
    by position, so the selection follows the shape wherever it goes.
    """
    solid = body.val()
    neighbours = {}
    for face in solid.Faces():
        for edge in face.Edges():
            neighbours.setdefault(edge.hashCode(), (edge, []))[1].append(face)
    edges = [
        edge for edge, faces in neighbours.values()
        if len(faces) == 2 and (
            (is_face(faces[0]) and is_wall(faces[1])) or (is_face(faces[1]) and is_wall(faces[0]))
        )
    ]
    if not edges:
        raise RuntimeError("found no edges to round")
    return cq.Workplane("XY").add(solid.fillet(radius, edges))


def scarf(torso_r: float, torso_z: float, head_r: float, head_z: float,
          max_overhang_deg: float, mouth_bottom_deg: float) -> cq.Workplane:
    """
    Scarf to union onto the body: a roll around the neck and a tail down the
    front of the torso.

    The roll is a torus level with the seam between head and torso. Its
    underside curls under further than max_overhang allows, so it is pushed
    in toward the axis until the point on its section that sits exactly at
    max_overhang touches the torso; everything steeper is then buried.

    `mouth_bottom_deg` is the lowest the mouth reaches on the head, which
    the roll must stay below.
    """
    t = math.radians(max_overhang_deg)
    roll_r = SCARF_THICKNESS / 2
    seam_z = head_z - head_r * math.sin(t)

    # Section of the roll: a circle of radius roll_r centred at (ring_r, seam_z).
    touch_height = seam_z - roll_r * math.sin(t) - torso_z
    if abs(touch_height) >= torso_r:
        raise ValueError(f"scarf_thickness {SCARF_THICKNESS} is too thick to rest on the torso")
    ring_r = math.sqrt(torso_r ** 2 - touch_height ** 2) - roll_r * math.cos(t)
    if ring_r <= roll_r:
        raise ValueError(f"scarf_thickness {SCARF_THICKNESS} is too thick for this neck")

    def on_section(angle_deg: float) -> Tuple[float, float]:
        a = math.radians(angle_deg)
        return ring_r + roll_r * math.cos(a), seam_z + roll_r * math.sin(a)

    # Everything on the underside steeper than max_overhang must be inside the torso.
    for angle in range(int(max_overhang_deg) + 1, 91):
        r, z = on_section(-angle)
        if math.hypot(r, z - torso_z) > torso_r + 1e-6:
            raise ValueError(
                f"the underside of the scarf roll hangs clear of the torso {angle} deg round "
                f"its section; reduce scarf_thickness"
            )

    # Where the top of the roll meets the head, which must be below the mouth.
    meets_head_deg = -90.0
    for angle in range(0, 91):
        r, z = on_section(angle)
        if math.hypot(r, z - head_z) <= head_r:
            meets_head_deg = math.degrees(math.asin((z - head_z) / head_r))
            break
    if meets_head_deg >= mouth_bottom_deg:
        raise ValueError(
            f"the scarf roll reaches {meets_head_deg:.1f} deg on the head, into the mouth "
            f"(which comes down to {mouth_bottom_deg:.1f} deg); reduce scarf_thickness or raise the mouth"
        )

    roll = cq.Workplane("XY").add(
        cq.Solid.makeTorus(ring_r, roll_r, pnt=cq.Vector(0, 0, seam_z), dir=cq.Vector(0, 0, 1))
    )

    # Tail: a strip cut from a skin over the torso. Whatever hangs lowest
    # (the cloth, or the fringe below it) is undercut by a cone at
    # max_overhang, so its end is a slope the printer can climb, not a ledge.
    fringed = SCARF_FRINGE_COUNT > 1
    fringe_deg = math.degrees(SCARF_FRINGE_LENGTH / torso_r) if fringed else 0.0
    bottom_deg = SCARF_TAIL_END_ELEVATION_DEG - fringe_deg
    if not -max_overhang_deg < bottom_deg < SCARF_TAIL_END_ELEVATION_DEG + 1e-9 < max_overhang_deg:
        raise ValueError(
            f"the scarf tail runs from {SCARF_TAIL_END_ELEVATION_DEG} deg down to {bottom_deg:.1f} deg "
            f"on the torso; both must be within max_overhang_deg {max_overhang_deg} of its equator"
        )
    rise = 1.0 / math.tan(t)
    skin_r = torso_r + SCARF_TAIL_THICKNESS
    blend = SCARF_TAIL_BLEND_RADIUS
    reach = skin_r + blend + 2.0  # how far out from the axis the cutters run

    def above_undercut(elevation_deg: float) -> cq.Workplane:
        """Everything above the max_overhang cone through the torso at this elevation."""
        el = math.radians(elevation_deg)
        apex = torso_z + torso_r * math.sin(el) - torso_r * math.cos(el) * rise
        return cq.Workplane("XY").add(cq.Solid.makeCone(
            0.0, (seam_z - apex) / rise, seam_z - apex,
            pnt=cq.Vector(0, 0, apex), dir=cq.Vector(0, 0, 1),
        ))

    def slab(width: float, z_low: float, z_high: float, x: float = 0.0) -> cq.Workplane:
        """A slab of the front half-space, `width` across, centred on x."""
        return cq.Workplane("XY").box(
            width, reach, z_high - z_low, centered=(True, False, False),
        ).translate((x, -reach, z_low))

    tail = ball(skin_r, torso_z).intersect(above_undercut(bottom_deg))

    if fringed:
        strand = (SCARF_TAIL_WIDTH - (SCARF_FRINGE_COUNT - 1) * SCARF_FRINGE_GAP) / SCARF_FRINGE_COUNT
        if strand < MIN_PRINTED_WIDTH or SCARF_FRINGE_GAP < MIN_PRINTED_WIDTH:
            raise ValueError(
                f"{SCARF_FRINGE_COUNT} fringe strands with {SCARF_FRINGE_GAP} mm gaps across a "
                f"{SCARF_TAIL_WIDTH} mm tail are {strand:.2f} mm wide; strands and gaps both need "
                f"at least {MIN_PRINTED_WIDTH} mm to print"
            )
        # Slots between the strands: open at the bottom, and roofed by the
        # same undercut cone where the cloth ends.
        cloth = above_undercut(SCARF_TAIL_END_ELEVATION_DEG)
        for i in range(1, SCARF_FRINGE_COUNT):
            x = -SCARF_TAIL_WIDTH / 2 + i * strand + (i - 0.5) * SCARF_FRINGE_GAP
            slot = slab(SCARF_FRINGE_GAP, torso_z - torso_r, seam_z, x).cut(cloth)
            tail = tail.cut(slot)

    outline = slab(SCARF_TAIL_WIDTH, torso_z - torso_r, seam_z)

    if blend > 0:
        # Fillet in the crease where the tail runs in under the roll. In a
        # section through the axis the skin and the roll are two circles; the
        # fillet is a third, tangent to both from outside. The wedge between
        # the three is the triangle (skin centre side, fillet centre, roll
        # centre) with the fillet circle taken out of it.
        to_roll = math.hypot(ring_r, seam_z - torso_z)
        along = (to_roll ** 2 + (skin_r + blend) ** 2 - (roll_r + blend) ** 2) / (2 * to_roll)
        if (skin_r + blend) ** 2 <= along ** 2:
            raise ValueError(
                f"scarf_tail_blend_radius {blend} cannot touch both the roll and the tail; reduce it"
            )
        across = math.sqrt((skin_r + blend) ** 2 - along ** 2)
        ux, uz = ring_r / to_roll, (seam_z - torso_z) / to_roll
        fillet_r, fillet_z = along * ux + across * uz, torso_z + along * uz - across * ux
        inside = (torso_r - 1.0) / (skin_r + blend)
        wedge = (
            cq.Workplane("XZ")
            .polyline([
                (fillet_r * inside, torso_z + (fillet_z - torso_z) * inside),
                (fillet_r, fillet_z),
                (ring_r, seam_z),
            ])
            .close()
            .revolve(360, (0, 0, 0), (0, 1, 0))
        )
        wedge = wedge.cut(cq.Workplane("XY").add(cq.Solid.makeTorus(
            fillet_r, blend, pnt=cq.Vector(0, 0, fillet_z), dir=cq.Vector(0, 0, 1),
        )))
        tail = tail.union(wedge)

        # Flare the sides of the tail out into the roll with the same radius.
        # The flare stops turning at max_overhang, so its edge never becomes
        # a ledge, and it finishes level with the middle of the roll, inside it.
        flare_low = seam_z - blend * math.sin(t)
        half = SCARF_TAIL_WIDTH / 2 + blend * (1 - math.cos(t))
        flare = slab(2 * half, flare_low, seam_z)
        for side in (-1.0, 1.0):
            flare = flare.cut(
                cq.Workplane("XZ").center(side * (SCARF_TAIL_WIDTH / 2 + blend), flare_low)
                .circle(blend).extrude(reach)
            )
        outline = outline.union(flare)

    tail = tail.intersect(outline)

    edge_r = SCARF_TAIL_EDGE_RADIUS
    if edge_r > 0:
        if edge_r >= SCARF_TAIL_THICKNESS:
            raise ValueError(
                f"scarf_tail_edge_radius {edge_r} must be less than scarf_tail_thickness "
                f"{SCARF_TAIL_THICKNESS}"
            )

        # The tail's face is the skin over the torso plus the fillet under
        # the roll. Its walls are flat sides square to X (the strip and the
        # slots) and the cylinders of the flare.
        def is_face(f: cq.Face) -> bool:
            return f.geomType() in ("SPHERE", "TORUS")

        def is_flat_wall(f: cq.Face) -> bool:
            return f.geomType() == "PLANE" and abs(abs(f.normalAt().x) - 1.0) < 1e-6

        def is_side(f: cq.Face) -> bool:
            if f.geomType() == "CYLINDER":
                return True
            return is_flat_wall(f) and abs(abs(f.Center().x) - SCARF_TAIL_WIDTH / 2) < 1e-6

        # Long sides first. After that the only flat walls still meeting the
        # face are the slots, whose strands are too narrow for the full radius:
        # an outer strand already has one rounded edge, an inner one needs two.
        tail = round_between(tail, edge_r, is_face, is_side)
        if fringed:
            strand_r = min(edge_r, strand - edge_r - 0.1, strand / 2 - 0.05)
            if strand_r < 0.2:
                raise ValueError(
                    f"scarf_tail_edge_radius {edge_r} leaves no room to round the {strand:.2f} mm "
                    f"fringe strands; reduce it or use fewer strands"
                )
            tail = round_between(tail, strand_r, is_face, is_flat_wall)

    tail = tail.rotate((0, 0, 0), (0, 0, 1), SCARF_TAIL_SIDE_DEG)
    return roll.union(tail)


# ---------------------------------------------------------------------------
# Arms
# ---------------------------------------------------------------------------

def stick(lower: Point, upper: Point, diameter: float, max_overhang_deg: float,
          what: str, bury_lower: float = 0.0, bury_upper: float = 0.0,
          upper_diameter: Optional[float] = None) -> cq.Workplane:
    """
    A round-ended stick between two points. `bury_*` runs that end on past
    its point, along the stick, to sink it into the body. With
    `upper_diameter` it tapers from `diameter` at the lower end.

    A stick prints without supports only if it climbs steeply enough, so one
    that leans further from vertical than max_overhang_deg is refused.
    """
    a, b = cq.Vector(*lower), cq.Vector(*upper)
    along = (b - a).normalized()
    lean = math.degrees(math.acos(min(1.0, abs(along.z))))
    if lean > max_overhang_deg + 1e-6:
        raise ValueError(
            f"{what} leans {lean:.1f} deg from vertical, more than max_overhang_deg "
            f"{max_overhang_deg}; it would need supports"
        )
    a, b = a - along * bury_lower, b + along * bury_upper
    r_a = diameter / 2
    r_b = r_a if upper_diameter is None else upper_diameter / 2
    if r_a == r_b:
        shaft = cq.Solid.makeCylinder(r_a, (b - a).Length, pnt=a, dir=along)
    else:
        shaft = cq.Solid.makeCone(r_a, r_b, (b - a).Length, pnt=a, dir=along)
    body = cq.Workplane("XY").add(shaft)
    for end, r in ((a, r_a), (b, r_b)):
        body = body.union(cq.Workplane("XY").sphere(r).translate(end.toTuple()))
    return body


def waving_branch(shoulder: Point, side: float, max_overhang_deg: float) -> cq.Workplane:
    """
    The waving arm: a crooked, tapering branch with twigs forking off it.

    The branch is a chain of short tapering sticks. Each one's direction
    comes from two angles that drift along the branch: the lean from vertical
    eases from its starting value to its ending one, and a slow wander is
    added to it and to the swing toward the front. Every piece still passes
    through stick(), so every piece is checked against max_overhang.
    """
    pieces = 9

    def heading(lean_deg: float, forward_deg: float) -> cq.Vector:
        lean, forward = math.radians(lean_deg), math.radians(forward_deg)
        return cq.Vector(
            side * math.sin(lean) * math.cos(forward),
            -abs(math.sin(lean)) * math.sin(forward),
            math.cos(lean),
        )

    # Joints of the branch, and its diameter at each.
    joints = [cq.Vector(*shoulder)]
    for i in range(pieces):
        u = (i + 0.5) / pieces
        ease = u * u * (3 - 2 * u)
        lean = (
            WAVING_ARM_LEAN_START_DEG
            + (WAVING_ARM_LEAN_END_DEG - WAVING_ARM_LEAN_START_DEG) * ease
            - WAVING_ARM_CROOK_DEG * math.sin(2 * math.pi * 1.25 * u)
        )
        forward = WAVING_ARM_FORWARD_DEG + 2 * WAVING_ARM_CROOK_DEG * math.sin(2 * math.pi * 0.8 * u + 0.6)
        joints.append(joints[-1] + heading(lean, forward) * (WAVING_ARM_LENGTH / pieces))

    def diameter_at(along: float) -> float:
        return WAVING_ARM_BASE_DIAMETER + (WAVING_ARM_TIP_DIAMETER - WAVING_ARM_BASE_DIAMETER) * along

    branch = None
    for i in range(pieces):
        piece = stick(
            joints[i].toTuple(), joints[i + 1].toTuple(), diameter_at(i / pieces),
            max_overhang_deg, f"waving arm piece {i + 1}",
            bury_lower=WAVING_ARM_BASE_DIAMETER if i == 0 else 0.0,
            upper_diameter=diameter_at((i + 1) / pieces),
        )
        branch = piece if branch is None else branch.union(piece)

    for n, twig in enumerate(WAVING_ARM_TWIGS, start=1):
        at = twig["at"]
        if not 0 < at <= 1:
            raise ValueError(f"twig {n}: at must be above 0 and at most 1, got {at}")
        i = min(int(at * pieces), pieces - 1)
        start = joints[i] + (joints[i + 1] - joints[i]) * (at * pieces - i)
        base_d = min(TWIG_BASE_DIAMETER, diameter_at(at))
        mid_d = (base_d + TWIG_TIP_DIAMETER) / 2
        # Two pieces, the second curling a little more upright.
        mid = start + heading(twig["lean_deg"], twig["forward_deg"]) * (twig["length"] / 2)
        tip = mid + heading(0.6 * twig["lean_deg"], twig["forward_deg"]) * (twig["length"] / 2)
        branch = branch.union(stick(
            start.toTuple(), mid.toTuple(), base_d, max_overhang_deg, f"twig {n}", upper_diameter=mid_d,
        ))
        branch = branch.union(stick(
            mid.toTuple(), tip.toTuple(), mid_d, max_overhang_deg, f"twig {n} tip",
            upper_diameter=TWIG_TIP_DIAMETER,
        ))
    return branch


def stick_arms(base_r: float, base_z: float, torso_r: float, torso_z: float,
               max_overhang_deg: float) -> cq.Workplane:
    """
    Both arms, to be unioned onto the body. Each stick starts where the one
    below it ends, so the arms grow upward out of the body and nothing
    begins in mid-air.
    """
    if WAVING_ARM_SIDE not in ("left", "right"):
        raise ValueError(f"waving_arm_side must be left or right, got {WAVING_ARM_SIDE!r}")
    wave = -1.0 if WAVING_ARM_SIDE == "right" else 1.0  # the snowman faces -Y, so its right is -X
    hip = -wave
    d, bury = ARM_STICK_DIAMETER, ARM_STICK_DIAMETER

    def on_side(side: float, radius: float, z: float, elevation_deg: float) -> Point:
        el = math.radians(elevation_deg)
        return (side * radius * math.cos(el), 0.0, z + radius * math.sin(el))

    arms = waving_branch(
        on_side(wave, torso_r, torso_z, SHOULDER_ELEVATION_DEG), wave, max_overhang_deg,
    )

    # Hip arm: hand on the base ball up and out to the elbow, then up and
    # back in to the shoulder.
    hand = on_side(hip, base_r, base_z, HIP_HAND_ELEVATION_DEG)
    shoulder = on_side(hip, torso_r, torso_z, SHOULDER_ELEVATION_DEG)
    if hand[2] >= shoulder[2]:
        raise ValueError(
            f"the hip hand at z={hand[2]:.1f} is not below the shoulder at z={shoulder[2]:.1f}; "
            f"lower hip_hand_elevation_deg or raise shoulder_elevation_deg"
        )
    elbow = (hip * (torso_r + HIP_ELBOW_REACH), 0.0, (hand[2] + shoulder[2]) / 2)
    arms = arms.union(stick(hand, elbow, d, max_overhang_deg, "hip forearm", bury_lower=bury))
    arms = arms.union(stick(elbow, shoulder, d, max_overhang_deg, "hip upper arm", bury_upper=bury))
    return arms


# ---------------------------------------------------------------------------
# Name
# ---------------------------------------------------------------------------

def name_cutter(
    name: str,
    ball_radius: float,
    ball_z: float,
    depth: float,
    max_width: float,
    font: str = NAME_FONT,
    kind: str = NAME_FONT_KIND,
    max_letter_height: float = NAME_MAX_LETTER_HEIGHT,
    min_letter_height: float = NAME_MIN_LETTER_HEIGHT,
) -> cq.Workplane:
    """
    The name as a cutter for the back (+Y) of a ball: the letters, read from
    behind, pushed through a shell `depth` thick at the ball's surface. The
    engraving is therefore the same depth all the way round the curve.

    The letters are as tall as max_letter_height allows, then shrunk until
    the name fits max_width.
    """
    def letters(size: float) -> cq.Workplane:
        # Text on XZ reads from the front and extrudes toward -Y.
        t = cq.Workplane("XZ").text(
            name, size, ball_radius + 1.0, font=font, kind=kind,
            halign="center", valign="center", combine=True,
        )
        bb = t.val().BoundingBox()
        return t.translate((-bb.center.x, 0, -bb.center.z))

    trial_size = 10.0
    bb = letters(trial_size).val().BoundingBox()
    scale = min(max_width / bb.xlen, max_letter_height / bb.zlen)
    letter_height = bb.zlen * scale
    if letter_height < min_letter_height:
        raise ValueError(
            f"name {name!r} only fits {max_width:.1f} mm at {letter_height:.1f} mm tall, "
            f"below name_min_letter_height {min_letter_height}; shorten the name, "
            f"enlarge the base ball, or raise name_max_width_fraction"
        )

    # Turn the letters to face the back, then keep only the skin of the ball.
    prism = (
        letters(trial_size * scale)
        .rotate((0, 0, 0), (0, 0, 1), 180)
        .translate((0, 0, ball_z))
    )
    skin = ball(ball_radius + 0.5, ball_z).cut(ball(ball_radius - depth, ball_z))
    return prism.intersect(skin)


# ---------------------------------------------------------------------------
# Stages
# ---------------------------------------------------------------------------

def build_snowman(
    name: str = NAME,
    base_ball_diameter: float = BASE_BALL_DIAMETER,
    torso_ball_diameter: float = TORSO_BALL_DIAMETER,
    head_ball_diameter: float = HEAD_BALL_DIAMETER,
    max_overhang_deg: float = MAX_OVERHANG_DEG,
    name_engrave_depth: float = NAME_ENGRAVE_DEPTH,
    nose_elevation_deg: float = NOSE_ELEVATION_DEG,
    mouth_corner_elevation_deg: float = MOUTH_CORNER_ELEVATION_DEG,
) -> cq.Workplane:
    radii = [base_ball_diameter / 2, torso_ball_diameter / 2, head_ball_diameter / 2]
    base_z, torso_z, head_z = ball_centers(radii, max_overhang_deg)
    base_r, torso_r, head_r = radii

    body = ball(base_r, base_z).union(ball(torso_r, torso_z)).union(ball(head_r, head_z))

    # Flat to stand on: everything below the bed goes.
    below_bed = cq.Workplane("XY").box(
        4 * base_r, 4 * base_r, 2 * base_r, centered=(True, True, False),
    ).translate((0, 0, -2 * base_r))
    body = body.cut(below_bed)

    body = body.union(carrot_nose(on_ball(head_r, head_z, nose_elevation_deg)))

    body = body.union(stick_arms(base_r, base_z, torso_r, torso_z, max_overhang_deg))
    body = body.union(top_hat(head_r, head_z, max_overhang_deg))

    mouth_bottom_deg = (
        mouth_corner_elevation_deg - MOUTH_SMILE_DROP_DEG
        - math.degrees(MOUTH_STONE_DIAMETER / 2 / head_r)
    ) if MOUTH_STONE_COUNT else 90.0
    body = body.union(scarf(torso_r, torso_z, head_r, head_z, max_overhang_deg, mouth_bottom_deg))

    # Coal and stones: eyes and mouth on the head, buttons down the torso.
    # The head's seam with the torso sits at -max_overhang on the head.
    # The pipe, if there is one, takes the place of one mouth stone.
    stones = mouth_stones(head_r, head_z, mouth_corner_elevation_deg, -max_overhang_deg)
    if PIPE_MOUTH_STONE:
        if not 1 <= PIPE_MOUTH_STONE <= len(stones):
            raise ValueError(
                f"pipe_mouth_stone {PIPE_MOUTH_STONE} must be 0 (no pipe) or one of the "
                f"{len(stones)} mouth stones"
            )
        body = body.union(pipe(stones.pop(PIPE_MOUTH_STONE - 1), max_overhang_deg))

    coal = [
        (on_ball(head_r, head_z, EYE_ELEVATION_DEG, side), EYE_DIAMETER)
        for side in (-EYE_SPACING_DEG, EYE_SPACING_DEG)
    ] + [
        (point, MOUTH_STONE_DIAMETER) for point in stones
    ] + [
        (on_ball(torso_r, torso_z, elevation), BUTTON_DIAMETER)
        for elevation in BUTTON_ELEVATIONS_DEG
    ]
    for point, diameter in coal:
        body = body.cut(cq.Workplane("XY").sphere(diameter / 2).translate(point))

    if name.strip():
        body = body.cut(name_cutter(
            name, base_r, base_z, name_engrave_depth,
            max_width=NAME_MAX_WIDTH_FRACTION * base_ball_diameter,
        ))

    if len(body.solids().vals()) != 1 or not body.val().isValid():
        raise RuntimeError("snowman is not a single valid solid")
    return body


def build_name_test(
    name: str = NAME,
    base_ball_diameter: float = BASE_BALL_DIAMETER,
    name_engrave_depth: float = NAME_ENGRAVE_DEPTH,
) -> cq.Workplane:
    """
    A curved tile cut from the back of the base ball, with the name on it.
    It stands the same way up as the snowman, so the letters print exactly
    as they will on the real thing, in a few minutes instead of a few hours.
    """
    if not name.strip():
        raise ValueError("name_test needs a name to engrave")
    r = base_ball_diameter / 2
    max_width = NAME_MAX_WIDTH_FRACTION * base_ball_diameter
    margin = 3.0

    window = cq.Workplane("XY").box(
        max_width + 2 * margin, r + 1.0, NAME_MAX_LETTER_HEIGHT + 2 * margin,
        centered=(True, False, True),
    )
    tile = ball(r, 0).cut(ball(r - NAME_TEST_THICKNESS, 0)).intersect(window)
    tile = tile.cut(name_cutter(name, r, 0, name_engrave_depth, max_width=max_width))

    if len(tile.solids().vals()) != 1 or not tile.val().isValid():
        raise RuntimeError("name_test tile is not a single valid solid")
    return on_build_plate(tile)


STAGES = {
    "name_test": build_name_test,
    "snowman": build_snowman,
}

PARAMS = {
    "name": (NAME, "Name engraved on the back (empty = none)", str),
    "base_ball_diameter": (BASE_BALL_DIAMETER, "Bottom ball diameter"),
    "torso_ball_diameter": (TORSO_BALL_DIAMETER, "Middle ball diameter"),
    "head_ball_diameter": (HEAD_BALL_DIAMETER, "Head diameter"),
    "max_overhang_deg": (MAX_OVERHANG_DEG, "Steepest ball overhang from vertical; sets the flat and the seams"),
    "name_engrave_depth": (NAME_ENGRAVE_DEPTH, "Radial depth of the engraved name"),
    "nose_elevation_deg": (NOSE_ELEVATION_DEG, "Where the nose leaves the head, degrees above its equator"),
    "mouth_corner_elevation_deg": (MOUTH_CORNER_ELEVATION_DEG, "Height of the mouth corners, degrees above the head's equator"),
}

if __name__ == "__main__":
    run(__file__, STAGES, PARAMS)
