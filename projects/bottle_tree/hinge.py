#!/usr/bin/env python3
"""
Bottle Tree — folding-arm hinge coupon (experiment)

Description:
    Tests whether the tree's arms can fold up against the column. Two parts:

    hinge_arm   A full-length arm as a separate part. Its root has three
                prongs side by side: a rigid centre tongue that runs back to
                the heel, and a spring blade either side of it with a hole
                near its free end. It prints lying down with its tip turned
                up, so the layers run along the prongs and the blades flex
                along the layers.
    hinge_stub  A short piece of column with a pair of ears. A stub axle
                stands out from the inside of each ear, and a flat stop face
                sits below. Prints upright.

    Hold the arm upright above the stub and push its root down between the
    ears. The tongue passes between the stubs. Each blade's end meets the
    ramp on top of its stub, then the wedge on the blade rides over the
    stub and presses the blade in toward the tongue, and the blades spring
    out when the holes reach the stubs. Swung down to the peg angle, the
    heel on the tongue lands on the stop face.

    The first print of this root let go under a light load: its stubs stood
    1.6 mm out with a chamfer all round and its blades were 2 mm thick. This
    version takes the same idea as far as it goes. The stubs are longer
    than the blades are thick: the extra bears on nothing, but it is
    further a blade has to travel before it can come off. The fork stays
    short enough to leave the arm to the bottle, so getting the blades on
    bends them harder than PLA is reckoned to like.

    The stubs are also tapered the wrong way round for getting on: each is
    a cone, widest at its tip, and the holes widen inward to match. A
    loaded blade sits hooked under the wide tip and would have to climb the
    cone against the load to come off, so load holds the arm on. A hole has
    to pass the wide tip to get on, so an unloaded arm is loose on its
    stubs by the size of the lip. Only a slice off the top of each tip is
    there to help the arm on, and the load bears well round from it.

    The root prints wider than the gap between the ears (negative
    clearance), so the seated blades never quite spring all the way back:
    each stays pressed in a little and leans on its ear. That takes out the
    side-to-side play, and the spring is always pushing each blade out
    along its stub, toward the ear, which is the way it has to stay. The
    ears stand tall above the stubs so that they, not the stubs, press the
    blades in first on the way in. It does nothing for the play round the
    stubs themselves, which is the price of the lip.

    The spring is at right angles to the load: the blades are thin side to
    side, which is the way they are pressed in, and deep top to bottom,
    which is the way a bottle bends them. The holes are closed, so load in
    any direction lands on solid plastic. The heel is on the tongue, not on
    the blades, so the blades end just behind their holes and have nothing
    hanging off them to collide when they flex.

    What is not yet solved: a sideways push on the arm's tip is carried by
    the blades against the ears, and an ear pressing on a blade is pressing
    it off its own stub. Thicker blades and longer stubs raise the push that
    takes (roughly 1 N at the tip on the first print, 4 N on the first
    reverse-taper print); they do not remove it.

    Each build proves the hinge before anything is printed: the bending
    stress in the tongue, in the blades and across the solid root under a
    bottle's load, measured on slices of the built solid; the strain in the
    blades when pressed in; a free swing from the peg angle to upright; a
    hard stop at the peg angle; the root's path in between the ears; and
    that the seated arm is captive.

Usage:
    python hinge.py hinge_arm
    python hinge.py hinge_stub
    python hinge.py hinge_arm --hinge-fork-length 24
"""

from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import List, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import cadquery as cq  # noqa: E402
from cad.cli import load_config, run  # noqa: E402
from cad.geometry import on_build_plate  # noqa: E402
import tree as T  # noqa: E402  - the peg builder and print checks are shared

CFG = load_config(__file__)

STANDOFF = CFG["hinge_pivot_standoff"]
STOP_PROUD = CFG["hinge_stop_face_proud"]
AXLE_DIAMETER = CFG["hinge_axle_diameter"]
AXLE_CLEARANCE = CFG["hinge_axle_clearance"]
AXLE_LIP = CFG["hinge_axle_lip"]
AXLE_STUB = CFG["hinge_axle_stub_length"]
SIDE_PRELOAD = CFG["hinge_side_preload"]
EAR_THICKNESS = CFG["hinge_ear_thickness"]
EAR_WALL = CFG["hinge_ear_wall"]
BLADE = CFG["hinge_blade_thickness"]
FORK_LENGTH = CFG["hinge_fork_length"]
TONGUE = CFG["hinge_tongue_width"]
SLOT_WIDTH = CFG["hinge_slot_width"]
ROOT_ABOVE = CFG["hinge_root_above_pivot"]
HEEL_FACE = CFG["hinge_heel_face_length"]
FOOT_TRIM = CFG["hinge_arm_foot_trim"]
TIP_LOAD = CFG["hinge_design_tip_load_n"]
STUB_HEIGHT = CFG["hinge_stub_height"]
STUB_FOOT_DIAMETER = CFG["hinge_stub_foot_diameter"]
STUB_FOOT_THICKNESS = CFG["hinge_stub_foot_thickness"]

PLA_MODULUS = 3000.0        # MPa
MAX_SQUEEZE_STRAIN = 0.035  # in the blades, once, at assembly. PLA is reckoned to yield near 0.02; the coupon at 0.019 went on with room to spare and the human asked for longer stubs on the same fork, so this is being found out by printing
MAX_BENDING_STRESS = 10.0   # MPa under the design load, held for hours: about a fifth of PLA's strength
FORK_NECK = 5.0             # mm of solid root between the slots' closed ends and the root's front face
HOLE_WALL = 2.5             # least mm of blade behind its axle hole
BLADE_END = 0.8             # mm of blade left at its free end beside the lead-in wedge
LEAD_IN_SLOPE = 2.0         # the wedge on each blade's end runs this far along per mm it is deep
RAMP_MARGIN = 0.15          # mm the stub's ramp starts outside the blade's end, blade riding down its ear
RAMP_KEEP_OFF_DEG = 15.0    # within this far round from where the load bears, a blade's thickness of stub keeps its lip
ASSEMBLY_FRICTION = 0.3     # PLA on PLA, for the push-in estimate
SEAT_GAP = 0.02             # mm left in the model between faces that bear on each other, so they touch but do not overlap

# The arm is drawn in its own frame with the pivot at the origin: u along the
# arm toward the tip, v toward the arm's upper side, w along the hinge axis.
# It is built with u, v, w on X, Y, Z and turned v-up to print.

Point = Tuple[float, float]


# ---------------------------------------------------------------------------
# Derived geometry
# ---------------------------------------------------------------------------

def _root_below() -> float:
    """How far the root reaches below the pivot: down to the print bed, which
    is where the X section's two lower fin tips are sliced off into feet."""
    reach = (T.PEG_WIDTH / 2 + T.PEG_FIN / 2) / math.sqrt(2)
    return reach - FOOT_TRIM


def _squeeze(stub_length: float) -> float:
    """How far each blade moves inward at its hole, from the shape it
    printed in, to clear its stub: the stub's length and the preload it
    already carries when seated."""
    return stub_length + SIDE_PRELOAD


def _lead_in(blade: float) -> float:
    """Depth of the wedge on the outside of each blade's free end: all of
    the blade but the little left standing at the end."""
    return blade - BLADE_END


def _stub_ramp(blade: float, stub_length: float) -> float:
    """Depth of the ramp on top of each stub's tip. The blade's wedge cannot
    cover the whole stub, so the stub carries the rest: enough that a
    blade's end lands on the ramp, not on top of the stub. The ears stand
    tall enough over the stubs (_ear_top_above_axle) that a blade is
    already riding flat down its ear by the time its end gets there."""
    reach = max(0.0, stub_length - _lead_in(blade) + RAMP_MARGIN)
    # The stub's upper side falls away toward the ear, so the slice has to
    # be that much deeper to start where it is meant to.
    return reach * (1 + AXLE_LIP / stub_length)


def _hole_radii(blade: float, stub_length: float) -> Tuple[float, float]:
    """Radius of each blade's hole at the blade's outer and inner faces. The
    stubs are widest at their tips, so the outer end of the hole has to
    pass over the tip, and the hole widens inward at the stubs' own taper."""
    outer = AXLE_DIAMETER / 2 + AXLE_CLEARANCE
    return outer, outer + AXLE_LIP * blade / stub_length


def _seat_play(stub_length: float) -> float:
    """Gap all round between a stub and its hole with the two centred. It is
    the price of the lip: the hole has to pass the stub's wide tip, so it is
    loose on the narrower part it ends up around, hard against the ear,
    where the stub is narrowest. Under load the arm shifts this far and the
    hole's wall settles under the lip."""
    return AXLE_LIP + AXLE_CLEARANCE


def _blade_tail(blade: float) -> float:
    """How far each blade runs on behind the pivot: far enough that the
    wedge on its end stops short of the hole."""
    behind_hole = max(HOLE_WALL, LEAD_IN_SLOPE * _lead_in(blade) + 0.1)
    return AXLE_DIAMETER / 2 + AXLE_CLEARANCE + behind_hole


def _slot_width(blade: float, fork_length: float, stub_length: float) -> float:
    """Width of the slot between the tongue and each blade: a number from
    config, set from the print in hand. It used to be worked out from the
    stub length, which made the root grow whenever the stubs did."""
    return SLOT_WIDTH


def _root_width(blade: float, fork_length: float, stub_length: float) -> float:
    """Width of the root across all three prongs, along the hinge axis."""
    return TONGUE + 2 * _slot_width(blade, fork_length, stub_length) + 2 * blade


def _ear_gap(blade: float, fork_length: float, stub_length: float) -> float:
    """Clear width between the ears. Narrower than the root as printed, by
    the preload each side, so the blades are always sprung against the ears:
    no side play, and the spring holds each blade out on its stub."""
    return _root_width(blade, fork_length, stub_length) - 2 * SIDE_PRELOAD


def _ear_top_above_axle(blade: float) -> float:
    """How far the ears' flat tops stand above the top of the stubs. The arm
    goes in end first, and its blades stand wider than the gap, so the ears
    have to press each blade in before its end reaches its stub: the whole
    wedge on the blade's end has to be down past the ear's top by then."""
    return max(EAR_WALL, LEAD_IN_SLOPE * _lead_in(blade) + 0.2)


def _pivot_from_wall() -> float:
    """Pivot centre out from the column's outer wall."""
    return STOP_PROUD + STANDOFF


def _arm_length() -> float:
    """Arm length along its path from the pivot. The pivot sits on the line
    the fixed peg's axis takes from the wall, so this puts the tip of a
    folding arm where the fixed peg's tip is."""
    return T.PEG_LENGTH - _pivot_from_wall() / math.cos(math.radians(T.PEG_ANGLE))


def _heel_face() -> Tuple[Point, Point]:
    """Bottom and top of the heel flat in the arm frame. With the arm down at
    the peg angle the flat lies on the stop face, STANDOFF behind the pivot."""
    a = math.radians(T.PEG_ANGLE)

    def arm_frame(z_world: float) -> Point:
        return (-STANDOFF * math.cos(a) + z_world * math.sin(a),
                STANDOFF * math.sin(a) + z_world * math.cos(a))

    z_low = (-_root_below() - STANDOFF * math.sin(a)) / math.cos(a)
    return arm_frame(z_low), arm_frame(z_low + HEEL_FACE)


def _statics() -> Tuple[Point, float, float, Point, Point, Point]:
    """Forces on the arm, in its own frame, with the design load hung where
    the tip turns up and the arm down on its stop. The stop pushes the heel
    straight out from the column; the axles supply whatever balances that
    and the load. Returns the heel's centre, where the load hangs along the
    arm, the stop's push, and the heel, load and axle forces."""
    a = math.radians(T.PEG_ANGLE)
    u_load = _arm_length() - T.PEG_UPTURN_LENGTH
    heel_low, heel_high = _heel_face()
    heel = ((heel_low[0] + heel_high[0]) / 2, (heel_low[1] + heel_high[1]) / 2)
    heel_lever = -(heel[0] * math.sin(a) + heel[1] * math.cos(a))  # heel below pivot, in world z
    push = TIP_LOAD * u_load * math.cos(a) / heel_lever
    heel_force = (push * math.cos(a), -push * math.sin(a))
    load = (-TIP_LOAD * math.sin(a), -TIP_LOAD * math.cos(a))
    axle_force = (-heel_force[0] - load[0], -heel_force[1] - load[1])
    return heel, u_load, push, heel_force, load, axle_force


def _bearing() -> Tuple[float, float, float]:
    """Where the stubs bear on the holes under the design load: the unit
    direction of the stubs' push on the arm, as (out from the column, up),
    and its angle round from the top of a stub."""
    a = math.radians(T.PEG_ANGLE)
    axle_force = _statics()[5]
    out = axle_force[0] * math.cos(a) - axle_force[1] * math.sin(a)
    up = axle_force[0] * math.sin(a) + axle_force[1] * math.cos(a)
    size = math.hypot(out, up)
    return out / size, up / size, math.degrees(math.acos(up / size))


def _check_hinge(blade: float, fork_length: float, stub_length: float) -> None:
    if SIDE_PRELOAD < 0 or SIDE_PRELOAD > 0.25 * stub_length:
        raise ValueError(f"hinge_side_preload {SIDE_PRELOAD} should be between 0 and a quarter "
                         f"of hinge_axle_stub_length ({stub_length})")
    squeeze = _squeeze(stub_length)
    strain = 1.5 * blade * squeeze / fork_length ** 2
    if strain > MAX_SQUEEZE_STRAIN:
        raise ValueError(
            f"pressing a blade {squeeze:.1f} mm in to clear its stub strains it {strain * 100:.1f}% "
            f"(limit {MAX_SQUEEZE_STRAIN * 100:.1f}% for PLA); lengthen hinge_fork_length "
            f"({fork_length}), thin hinge_blade_thickness ({blade}), shorten "
            f"hinge_axle_stub_length ({stub_length}) or ease hinge_side_preload ({SIDE_PRELOAD})")
    if _lead_in(blade) < 0.4:
        raise ValueError(f"hinge_blade_thickness {blade} leaves no room for a wedge on the "
                         f"blade's end beside the {BLADE_END} mm left standing")

    # The stubs are square-edged except for a ramp on top of the tip, which
    # the blades' ends ride down on the way in. Keep it away from where the
    # stubs bear on the holes under load, or the load would work the blades
    # inward along it.
    bearing = _bearing()[2]
    ramp = _stub_ramp(blade, stub_length)
    if AXLE_LIP < 0 or AXLE_DIAMETER / 2 - AXLE_LIP < 1.5:
        raise ValueError(f"hinge_axle_lip {AXLE_LIP} leaves a stub {AXLE_DIAMETER} across at its "
                         f"tip under 3 mm across at the ear")
    if ramp >= AXLE_DIAMETER / 2 or ramp >= stub_length:
        raise ValueError(
            f"the ramp on the stubs would be {ramp:.2f} mm deep, too much of a stub "
            f"{AXLE_DIAMETER} across and {stub_length} long; thicken hinge_blade_thickness "
            f"({blade}) so the wedge on the blade covers more of it")
    ramp_reach = math.degrees(math.acos(1 - ramp / (AXLE_DIAMETER / 2)))
    # The ramp is a 45 degree slice, so it reaches furthest round at the very
    # tip and less further back. What matters is how much of the stub's
    # length still has its lip near where the load bears.
    near = math.radians(max(0.0, bearing - RAMP_KEEP_OFF_DEG))
    hooked = stub_length - max(0.0, ramp - AXLE_DIAMETER / 2 * (1 - math.cos(near)))
    if hooked < min(blade, stub_length) - 0.01:
        raise ValueError(
            f"the ramp on the stubs leaves only {hooked:.1f} mm of their length with a lip near "
            f"where the load bears ({bearing:.0f} degrees round); need {min(blade, stub_length)}")

    # For information only. Taking each blade as a stiff beam bent at its
    # hole, its free end swings further than the hole does and would reach
    # the tongue first. The print in hand goes on with room to spare, so
    # this is reported and nothing is resized to satisfy it.
    reach = SLOT_WIDTH / (1 + 1.5 * _blade_tail(blade) / fork_length)
    if reach < squeeze:
        print(f"hinge: note: as stiff beams the blade ends would touch the tongue "
              f"{squeeze - reach:.1f} mm of travel before the holes clear the stubs "
              f"(hinge_slot_width {SLOT_WIDTH}, hinge_axle_stub_length {stub_length}); "
              f"not enforced", file=sys.stderr)

    depth = ROOT_ABOVE + _root_below()
    force = 3 * PLA_MODULUS * (depth * blade ** 3 / 12) * squeeze / fork_length ** 3
    seated = force * SIDE_PRELOAD / squeeze
    wedge = math.atan(1 / LEAD_IN_SLOPE) + math.atan(ASSEMBLY_FRICTION)
    print(f"hinge: each blade presses in {squeeze:.1f} mm at {strain * 100:.2f}% strain and "
          f"springs back with {force:.0f} N, so pushing the root in peaks near "
          f"{2 * force * math.tan(wedge):.0f} N; seated, each blade stays pressed in "
          f"{SIDE_PRELOAD} mm and leans on its ear with {seated:.1f} N; "
          f"the load bears {bearing:.0f} degrees round from the top of the stubs and their "
          f"ramp stops at {ramp_reach:.0f} at the tip, leaving {hooked:.1f} mm hooked; the stubs are {AXLE_DIAMETER - 2 * AXLE_LIP:.1f} mm "
          f"across at the ear and {AXLE_DIAMETER:.1f} at the tip, so the arm has "
          f"{_seat_play(stub_length):.2f} mm of play until it is loaded", file=sys.stderr)


# ---------------------------------------------------------------------------
# Arm
# ---------------------------------------------------------------------------

def _prism(points: List[Point], thickness: float) -> cq.Workplane:
    """A polygon in the arm's u-v plane, extruded symmetrically along w."""
    return (cq.Workplane("XY").polyline(points).close().extrude(thickness)
            .translate((0, 0, -thickness / 2)))


def _plan(points: List[Point]) -> cq.Workplane:
    """A polygon in the arm's u-w plane (seen from above), through all of v."""
    return (cq.Workplane("XZ").polyline(points).close()
            .extrude(2 * T.PEG_LENGTH, both=True))


def _arm_at_pivot(blade: float = BLADE, fork_length: float = FORK_LENGTH,
                  stub_length: float = AXLE_STUB, pressed: float = 0.0) -> cq.Workplane:
    """The arm in its own frame, pivot at the origin. `pressed` draws each
    blade moved that far in toward the tongue, which is how it sits between
    the ears; the checks on the stub use that. The printed arm is pressed=0."""
    below = _root_below()
    slot = _slot_width(blade, fork_length, stub_length) - pressed
    width = _root_width(blade, fork_length, stub_length) - 2 * pressed
    hole_out, hole_in = _hole_radii(blade, stub_length)
    hole_slope = AXLE_LIP / stub_length
    tail = _blade_tail(blade)
    lead_in = _lead_in(blade)
    front = fork_length + FORK_NECK
    cross_reach = (T.PEG_WIDTH / 2 + T.PEG_FIN / 2) / math.sqrt(2)
    big = 4 * T.PEG_LENGTH

    # The bottle presses the top and back of each hole onto its stub, so the
    # strip under the hole only has to print: four layers at its thinnest,
    # which is at the wide inner end of the hole.
    if below - hole_in < 0.8:
        raise ValueError(
            f"only {below - hole_in:.2f} mm of blade under the axle hole: the bed is {below:.2f} "
            f"below the pivot and the hole's radius is {hole_in:.2f} at its wide end "
            f"(hinge_axle_diameter {AXLE_DIAMETER}, hinge_axle_lip {AXLE_LIP})")
    if ROOT_ABOVE - hole_in < 2.0:
        raise ValueError(f"hinge_root_above_pivot {ROOT_ABOVE} leaves under 2 mm over the axle hole")

    heel_low, heel_high = _heel_face()
    back_top = (-tail, ROOT_ABOVE)
    if math.hypot(*back_top) > STANDOFF - 0.5:
        raise ValueError("the root's upper corner would scrape the stop face as it swings")
    shoulder = ROOT_ABOVE - 0.8 * cross_reach
    root = _prism([
        heel_low,
        (front, -below),
        (front, 0.8 * cross_reach),
        (front - shoulder, ROOT_ABOVE),
        back_top,
        heel_high,
    ], width)

    behind = heel_low[0] - 1.0
    run_in = LEAD_IN_SLOPE * lead_in
    for side in (1, -1):
        inner = side * TONGUE / 2            # the tongue's face
        outer = side * (TONGUE / 2 + slot)   # the blade's inner face
        edge = side * width / 2              # the blade's outer face
        beyond = side * (width / 2 + 1.0)
        # The slot between tongue and blade, with a round closed end.
        root = root.cut(_plan([(behind, inner), (fork_length - slot / 2, inner),
                               (fork_length - slot / 2, outer), (behind, outer)]))
        root = root.cut(cq.Workplane("XZ").center(fork_length - slot / 2, (inner + outer) / 2)
                        .circle(slot / 2).extrude(big / 2, both=True))
        # The blade ends just behind its hole; the tongue alone runs on to the heel.
        root = root.cut(_plan([(behind, outer), (-tail, outer), (-tail, beyond), (behind, beyond)]))
        # The wedge on the blade's outer rear corner, stopping short of the hole.
        root = root.cut(_plan([
            (-tail + run_in, edge),
            (-tail - 1.0, side * (width / 2 - lead_in * (run_in + 1.0) / run_in)),
            (-tail - 1.0, beyond),
            (-tail + run_in, beyond),
        ]))
        # The axle hole, through the blade only: a cone, narrow at the
        # blade's outer face and widening inward to match the stub.
        outside, inside = 1.0, blade + slot / 2
        ends = sorted([(side * (width / 2 + outside), hole_out - hole_slope * outside),
                       (side * (width / 2 - inside), hole_out + hole_slope * inside)])
        root = root.cut(cq.Workplane("XY", origin=(0, 0, ends[0][0])).circle(ends[0][1])
                        .workplane(offset=ends[1][0] - ends[0][0]).circle(ends[1][1]).loft())

    # The cruciform arm, its upturned tip bending toward +v, with the two
    # lower fin tips sliced off level with the underside of the root.
    peg = (T._peg_along_x(_arm_length(), T.PEG_WIDTH, T.PEG_FIN, fork_length + 1.0,
                          T.PEG_UPTURN_LENGTH, T.PEG_UPTURN_ANGLE - T.PEG_ANGLE)
           .rotate((0, 0, 0), (1, 0, 0), -90))
    peg = peg.intersect(cq.Workplane("XY").box(big, big, big).translate((0, big / 2 - below, 0)))
    needs = T._threading_diameter(peg.rotate((0, 0, 0), (1, 0, 0), 90))
    if needs > T.BOTTLE_BORE_DIAMETER - 2.0:
        raise ValueError(f"the arm needs a {needs:.2f} mm bore; the bottle bore is "
                         f"{T.BOTTLE_BORE_DIAMETER}")
    return root.union(peg).clean()


def _section(shapes: List[cq.Shape], thickness: float) -> Tuple[float, float, float]:
    """For a thin slice of a member: second moment of area about the hinge
    axis, distance from the neutral axis to the farthest fibre, and the
    neutral axis's height v."""
    shape = shapes[0] if len(shapes) == 1 else cq.Compound.makeCompound(shapes)
    inertia = cq.Shape.matrixOfInertia(shape)[2][2] / thickness
    centre = cq.Shape.centerOfMass(shape)
    box = shape.BoundingBox()
    return inertia, max(box.ymax - centre.y, centre.y - box.ymin), centre.y


def _check_strength(arm: cq.Workplane, blade: float, fork_length: float,
                    stub_length: float) -> None:
    """Bending stress under the design load, hung where the tip turns up,
    with the arm down on its stop. Three members carry it and each is
    measured on thin slices of the built solid: the solid root in front of
    the slots, the tongue between the slots' ends and the heel, and the pair
    of blades between the slots' ends and the axles."""
    slot = _slot_width(blade, fork_length, stub_length)
    heel, u_load, push, heel_force, load, axle_force = _statics()

    def moment(at: Point, force: Point, u: float, v: float) -> float:
        return abs((at[0] - u) * force[1] - (at[1] - v) * force[0])

    thickness = 0.05
    worst = {"solid root": (0.0, 0.0), "tongue": (0.0, 0.0), "blades": (0.0, 0.0)}

    def note(member: str, stress: float, u: float) -> None:
        if stress > worst[member][0]:
            worst[member] = (stress, u)

    u = heel[0] + 1.0
    while u <= fork_length + FORK_NECK + 10.0:
        piece = arm.intersect(cq.Workplane("XY").box(thickness, 1000, 1000).translate((u, 0, 0)))
        solids = piece.solids().vals()
        if solids:
            if u < fork_length - slot:
                tongue = [s for s in solids if abs(cq.Shape.centerOfMass(s).z) < TONGUE / 2]
                blades = [s for s in solids if abs(cq.Shape.centerOfMass(s).z) >= TONGUE / 2]
                if tongue:
                    inertia, fibre, v = _section(tongue, thickness)
                    note("tongue", moment(heel, heel_force, u, v) * fibre / inertia, u)
                if blades:
                    inertia, fibre, v = _section(blades, thickness)
                    note("blades", moment((0.0, 0.0), axle_force, u, v) * fibre / inertia, u)
            else:
                inertia, fibre, v = _section(solids, thickness)
                note("solid root", moment((u_load, 0.0), load, u, v) * fibre / inertia, u)
        u += 0.5

    # Seated, the blades stay bent sideways by the preload for good. That
    # bends them about the other axis, and the two add at a corner of the
    # blade's root.
    preload = PLA_MODULUS * 1.5 * blade * SIDE_PRELOAD / fork_length ** 2
    for member, (stress, at) in list(worst.items()):
        if stress <= 0:
            raise ValueError(f"hinge: the strength check found no {member} to measure")
        if member == "blades":
            stress += preload
            worst[member] = (stress, at)
        if stress > MAX_BENDING_STRESS:
            raise ValueError(
                f"hinge: {TIP_LOAD} N at the tip bends the {member} to {stress:.1f} MPa, "
                f"{at:.1f} mm from the pivot; the limit is {MAX_BENDING_STRESS}")
    print(f"hinge: {TIP_LOAD} N at the tip puts {push:.0f} N on the heel and "
          f"{math.hypot(*axle_force):.0f} N on the axles; bending stress "
          + ", ".join(f"{member} {stress:.1f} MPa" for member, (stress, _) in worst.items())
          + f" (limit {MAX_BENDING_STRESS}; the blades' figure includes {preload:.1f} MPa "
          f"of standing preload)", file=sys.stderr)


def build_hinge_arm(
    hinge_blade_thickness: float = BLADE,
    hinge_fork_length: float = FORK_LENGTH,
    hinge_axle_stub_length: float = AXLE_STUB,
) -> cq.Workplane:
    """The folding arm, lying down with its tip turned up, as it prints."""
    _check_hinge(hinge_blade_thickness, hinge_fork_length, hinge_axle_stub_length)
    arm = _arm_at_pivot(hinge_blade_thickness, hinge_fork_length, hinge_axle_stub_length)
    _check_strength(arm, hinge_blade_thickness, hinge_fork_length, hinge_axle_stub_length)
    lying = arm.rotate((0, 0, 0), (1, 0, 0), 90)  # v up
    return T._check_print(on_build_plate(lying), "hinge arm")


# ---------------------------------------------------------------------------
# Stub
# ---------------------------------------------------------------------------

def _plate(points: List[Point], thickness: float, y_centre: float) -> cq.Workplane:
    """A polygon in the stub's X-Z plane, `thickness` wide about y_centre."""
    return (cq.Workplane("XZ").polyline(points).close().extrude(thickness)
            .translate((0, y_centre + thickness / 2, 0)))


def _pivot() -> Point:
    """Pivot centre (x, z) in the stub. Its height is derived: the ears are
    braced down to the column at 45 degrees so they print without supports,
    and both that brace and the folded arm's heel have to stay above the
    foot."""
    wall_r = T.COLUMN_DIAMETER / 2
    x = wall_r + _pivot_from_wall()
    ear_r = AXLE_DIAMETER / 2 + EAR_WALL
    brace = x + ear_r - (wall_r - 4.0)
    heel_low, _ = _heel_face()
    return x, STUB_FOOT_THICKNESS + 1.5 + max(brace, math.hypot(*heel_low))


def _axle_centre(stub_length: float) -> Point:
    """Centre (x, z) of the stub axles. Not the pivot: a loaded arm sits with
    its holes pulled hard against one side of the stubs, so the stubs are
    set over to that side by the play. The loaded arm then turns about the
    pivot the rest of the hinge is drawn round, and lands on its stop at
    the peg angle and not below it."""
    pivot_x, pivot_z = _pivot()
    out, up, _ = _bearing()
    shift = _seat_play(stub_length) - SEAT_GAP
    return pivot_x + shift * out, pivot_z + shift * up


def _axle(blade: float, fork_length: float, stub_length: float) -> cq.Workplane:
    """The stub axle on the +Y ear. A cone, widest at its tip: the reverse
    of the taper that would make it easy to get on. A loaded blade would
    have to climb the cone against the load to come off, so the harder the
    arm is loaded the harder it is held. The tip is sliced off at 45 degrees
    on top, like a door latch, for the blades' ends to come down onto; the
    load bears well round from there (_check_hinge).

    The stub prints sideways out of its ear, so a full cone would not
    print: its underside hangs lower at the tip than at the ear, and those
    layers would start in mid-air. Underneath, the stub is therefore a
    plain cylinder of the size it is at the ear, and the cone only begins
    where a 45 degree slope up from that cylinder reaches it, just below
    the stub's widest line. The lip is whole from there over the top,
    which is where every load bears."""
    face = _ear_gap(blade, fork_length, stub_length) / 2
    x, z = _axle_centre(stub_length)
    tip_r = AXLE_DIAMETER / 2
    base_r = tip_r - AXLE_LIP
    bury = 0.5
    axle = (cq.Workplane("XZ", origin=(x, face, z)).circle(base_r)
            .workplane(offset=stub_length).circle(tip_r).loft())
    if AXLE_LIP > 0:
        t = base_r / math.sqrt(2)  # where a 45 degree slope leaves the plain cylinder
        far = 2 * AXLE_DIAMETER
        printable = (cq.Workplane("XZ", origin=(x, face + bury, z))
                     .polyline([(-t, -t), (t, -t), (t + far, -t + far), (-t - far, -t + far)])
                     .close().extrude(stub_length + bury + 1.0))
        printable = printable.union(cq.Workplane("XZ", origin=(x, face + bury, z))
                                    .circle(base_r).extrude(stub_length + bury + 1.0))
        axle = axle.intersect(printable)
    axle = axle.union(cq.Workplane("XZ", origin=(x, face + bury, z)).circle(base_r)
                      .extrude(bury + 0.1))
    ramp = _stub_ramp(blade, stub_length)
    if ramp > 0:
        tip = face - stub_length
        crest = z + tip_r
        axle = axle.cut(cq.Workplane("YZ").polyline([
            (tip - 0.5 * ramp, crest - 1.5 * ramp),
            (tip + 1.5 * ramp, crest + 0.5 * ramp),
            (tip - 0.5 * ramp, crest + 0.5 * ramp),
        ]).close().extrude(AXLE_DIAMETER, both=True).translate((x, 0, 0)))
    return axle


def _check_axle_prints(axle: cq.Workplane, blade: float, fork_length: float,
                       stub_length: float) -> None:
    """The stub prints sideways out of its ear with nothing under it. Up to
    its centre every layer has to reach the ear, and no layer may reach
    further out sideways than the one below it by more than a 45 degree
    slope allows, except at the very bottom, where a plain round peg starts
    on a line like any other."""
    face = _ear_gap(blade, fork_length, stub_length) / 2
    x, z = _axle_centre(stub_length)
    base_r = AXLE_DIAMETER / 2 - AXLE_LIP
    layer = 0.2
    below = None
    height = z - AXLE_DIAMETER / 2 - layer
    while height < z + AXLE_DIAMETER / 2:
        cut = axle.intersect(cq.Workplane("XY").box(100, 100, 0.02)
                             .translate((x, face - stub_length / 2, height)))
        if cut.solids().vals():
            box = cut.val().BoundingBox()
            # Above the centre every layer sits on the one below, so only
            # the underside is in question.
            if height < z and box.ymax < face - 0.05:
                raise ValueError(f"hinge: the stub's layer {height - z:+.1f} mm from its centre "
                                 f"does not reach the ear; it would print in mid-air")
            half = (box.xmax - box.xmin) / 2
            if below is not None and height < z and half - below > layer + 0.05 \
                    and height - z > -base_r / math.sqrt(2):
                raise ValueError(f"hinge: the stub's underside overhangs past 45 degrees "
                                 f"{height - z:+.1f} mm from its centre")
            below = half
        height += layer


def _stub_solid(blade: float = BLADE, fork_length: float = FORK_LENGTH,
                stub_length: float = AXLE_STUB, axles: bool = True) -> cq.Workplane:
    wall_r = T.COLUMN_DIAMETER / 2
    inner = wall_r - 4.0  # how far the bracket is buried in the column wall
    stop_x = wall_r + STOP_PROUD
    pivot_x, pivot_z = _pivot()
    ear_r = AXLE_DIAMETER / 2 + EAR_WALL
    gap = _ear_gap(blade, fork_length, stub_length)
    width = gap + 2 * EAR_THICKNESS
    top = (_axle_centre(stub_length)[1] + AXLE_DIAMETER / 2
           + _ear_top_above_axle(blade))

    if STUB_HEIGHT < top + 0.5:
        raise ValueError(f"hinge_stub_height {STUB_HEIGHT} is below the ears' top at {top:.1f}")

    body = cq.Workplane("XY").circle(wall_r).extrude(STUB_HEIGHT)
    body = body.union(cq.Workplane("XY").circle(STUB_FOOT_DIAMETER / 2)
                      .extrude(STUB_FOOT_THICKNESS))

    # Ears: flat on top, round the axle with a chamfered nose, and braced
    # back to the column at 45 degrees underneath. The tops stand well above
    # the stubs so the ears press the blades in before the stubs have to.
    ear = [
        (inner, top),
        (pivot_x, top),
        (pivot_x + ear_r, pivot_z),
        (pivot_x + ear_r, pivot_z - 1.0),
        (inner, pivot_z - 1.0 - (pivot_x + ear_r - inner)),
    ]
    for side in (1, -1):
        body = body.union(_plate(ear, EAR_THICKNESS, side * (gap + EAR_THICKNESS) / 2))

    # Stop face between the ears, chamfered underneath for the same reason.
    a = math.radians(T.PEG_ANGLE)
    heel_bottom_z = pivot_z + (-_root_below() - STANDOFF * math.sin(a)) / math.cos(a)
    block_bottom = heel_bottom_z - 2.0
    body = body.union(_plate([
        (inner, top),
        (stop_x, top),
        (stop_x, block_bottom),
        (inner, block_bottom - (stop_x - inner)),
    ], width, 0.0))

    if axles:
        axle = _axle(blade, fork_length, stub_length)
        body = body.union(axle).union(axle.mirror("XZ"))

    core = (cq.Workplane("XY").circle(T.CORE_DIAMETER / 2).extrude(STUB_HEIGHT + 2)
            .translate((0, 0, -1)))
    return body.cut(core).clean()


def _arm_in_stub(arm: cq.Workplane, angle_deg: float, dx: float = 0.0,
                 dz: float = 0.0) -> cq.Workplane:
    """The arm on the stub's pivot at angle_deg above horizontal, optionally
    slid off its seat by (dx, dz)."""
    pivot_x, pivot_z = _pivot()
    return (arm.rotate((0, 0, 0), (1, 0, 0), 90)          # v up, w along the hinge
            .rotate((0, 0, 0), (0, 1, 0), -angle_deg)      # swing up from horizontal
            .translate((pivot_x + dx, 0, pivot_z + dz)))


def _check_swing(stub: cq.Workplane, bare_stub: cq.Workplane, arm: cq.Workplane,
                 axle: cq.Workplane, stub_length: float, rigid: cq.Workplane) -> None:
    """Prove the hinge on the built solids. arm is the arm as it sits between
    the ears, its blades pressed in by the preload. bare_stub is the stub
    without its axles, for the path the root takes on its way in with its
    blades pressed in; axle is one stub axle on its own; rigid is the part
    of the printed arm in front of the slots, which cannot be pressed in."""
    down = T.PEG_ANGLE
    play = _seat_play(stub_length)
    slip = 2 * play + 0.5  # further than the play in any direction

    def clash(angle: float, dx: float = 0.0, dz: float = 0.0,
              against: cq.Workplane = stub) -> float:
        return T._overlap(against, _arm_in_stub(arm, angle, dx, dz))

    for angle in (down + 1.0, 55.0, 65.0, 75.0, 85.0, 90.0):
        volume = clash(angle)
        if volume > 0.5:
            raise ValueError(f"hinge: the arm fouls the stub by {volume:.1f} mm^3 at {angle} degrees")
    # The solid root is wider than the gap between the ears and does not
    # give, so it must never come between them.
    for angle in (down, 65.0, 90.0):
        volume = T._overlap(stub, _arm_in_stub(rigid, angle))
        if volume > 0.01:
            raise ValueError(f"hinge: at {angle} degrees the solid root, which is wider than the "
                             f"gap between the ears, runs {volume:.2f} mm^3 into them")
    if clash(down - 2.0) < 1.0:
        raise ValueError("hinge: nothing stops the arm swinging below the peg angle")
    for lift in (4.0, 12.0, 20.0, 30.0):
        volume = clash(90.0, dz=lift, against=bare_stub)
        if volume > 0.5:
            raise ValueError(f"hinge: the upright root fouls the ears {lift} mm above its "
                             f"seat on the way in ({volume:.1f} mm^3)")
    for angle in (down + 1.0, 90.0):
        for dx, dz in ((slip, 0.0), (-slip, 0.0), (0.0, slip), (0.0, -slip)):
            if clash(angle, dx, dz) < 1.0:
                raise ValueError(f"hinge: at {angle} degrees the arm slides off its axles "
                                 f"toward ({dx:.1f}, {dz:.1f})")

    # The lip. One blade pressed inward is the whole arm slid along the hinge
    # axis as far as that blade and its stub are concerned.
    pivot_x, pivot_z = _pivot()
    axle_x, axle_z = _axle_centre(stub_length)

    def on_stub(angle: float, inward: float, centred: bool) -> float:
        dx, dz = (axle_x - pivot_x, axle_z - pivot_z) if centred else (0.0, 0.0)
        return T._overlap(axle, _arm_in_stub(arm, angle, dx, dz).translate((0, -inward, 0)))

    # Unloaded and centred on its stubs, a blade passes over the tip freely.
    for inward in (0.0, 1.0, 2.0, stub_length):
        volume = on_stub(90.0, inward, centred=True)
        if volume > 0.01:
            raise ValueError(f"hinge: a blade cannot get over its stub's tip: pressed in "
                             f"{inward:.1f} mm it fouls the stub by {volume:.2f} mm^3")
    # Loaded, it is seated against the stub, and pressing it in runs it into the cone.
    if on_stub(down, 0.0, centred=False) > 0.01:
        raise ValueError("hinge: the loaded arm's holes overlap the stubs where they should touch")
    held = on_stub(down, 1.0, centred=False)
    if held < 0.05:
        raise ValueError(f"hinge: nothing holds a loaded blade on its stub: pressed in 1 mm "
                         f"it meets only {held:.3f} mm^3 of the cone (hinge_axle_lip {AXLE_LIP})")

    # The stub is too short to show it, so fold the arm against a column of
    # full height: the upturned tip points in at the column when folded.
    column = (cq.Workplane("XY").circle(T.COLUMN_DIAMETER / 2).extrude(2 * T.PEG_LENGTH)
              .translate((0, 0, pivot_z)))
    folded = _arm_in_stub(arm, 90.0)
    if T._overlap(column, folded) > 0.5:
        raise ValueError("hinge: the folded arm's tip runs into the column")
    box = folded.val().BoundingBox()
    print(f"hinge: swings free from {down:.0f} to 90 degrees, stops at {down:.0f}, the root "
          f"slides in upright, and the seated arm is captive in every direction; a loaded "
          f"blade pressed in 1 mm runs {held:.2f} mm^3 into its stub's cone; folded, "
          f"the tip clears the column by {box.xmin - T.COLUMN_DIAMETER / 2:.1f} mm and the "
          f"arm's outside is {box.xmax:.1f} mm from the axis", file=sys.stderr)


def build_hinge_stub(
    hinge_blade_thickness: float = BLADE,
    hinge_fork_length: float = FORK_LENGTH,
    hinge_axle_stub_length: float = AXLE_STUB,
) -> cq.Workplane:
    """A short piece of column with the ears, stub axles and stop face."""
    _check_hinge(hinge_blade_thickness, hinge_fork_length, hinge_axle_stub_length)
    stub = T._check_print(
        _stub_solid(hinge_blade_thickness, hinge_fork_length, hinge_axle_stub_length),
        "hinge stub")
    arm = _arm_at_pivot(hinge_blade_thickness, hinge_fork_length, hinge_axle_stub_length,
                        pressed=SIDE_PRELOAD + SEAT_GAP)
    slot = _slot_width(hinge_blade_thickness, hinge_fork_length, hinge_axle_stub_length)
    rigid = (_arm_at_pivot(hinge_blade_thickness, hinge_fork_length, hinge_axle_stub_length)
             .intersect(cq.Workplane("XY").box(1000, 1000, 1000)
                        .translate((500 + hinge_fork_length - slot, 0, 0))))
    bare = _stub_solid(hinge_blade_thickness, hinge_fork_length, hinge_axle_stub_length,
                       axles=False)
    axle = _axle(hinge_blade_thickness, hinge_fork_length, hinge_axle_stub_length)
    _check_axle_prints(axle, hinge_blade_thickness, hinge_fork_length, hinge_axle_stub_length)
    _check_swing(stub, bare, arm, axle, hinge_axle_stub_length, rigid)
    return stub


STAGES = {
    "hinge_arm": build_hinge_arm,
    "hinge_stub": build_hinge_stub,
}

PARAMS = {
    "hinge_blade_thickness": (BLADE, "Thickness of each spring blade"),
    "hinge_fork_length": (FORK_LENGTH, "Pivot to the closed end of the slots"),
    "hinge_axle_stub_length": (AXLE_STUB, "How far each stub axle stands out from its ear"),
}


if __name__ == "__main__":
    run(__file__, STAGES, PARAMS)
