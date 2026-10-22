# Agent Guide — text2cad

You are working in a repo that generates parametric 3D-printable parts as
STL files using Python and cadquery. The human designs parts conversationally
with you: they provide reference photos, measurements, and intent; you write
bespoke parametric Python scripts that produce the geometry.

A **project** is a self-contained directory for a design effort — it may
produce multiple related parts (e.g. a top half, bottom half, and alignment
pegs). All parts in a project share a single `config.json` so they stay
self-consistent when parameters change.

This file is the always-loaded core: layout, conventions, hard rules. The
procedures live in skills under `.agents/skills/` — see **Skills** at the end.

## Environment

- **Python virtual environment:** `.venv/` in the repo root.
  Activate with `source .venv/bin/activate` before running anything.
- **CAD library:** [cadquery 2.5.2](https://cadquery.readthedocs.io/).
  All geometry is built with `cadquery.Workplane` objects.
- **Python version:** 3.9. Use `from __future__ import annotations` and
  `typing` module types (not `X | Y` syntax).
- **Units:** Everything is in **millimeters**.
- **Printer:** Bambu Lab X1C, 256 x 256 x 256 mm build volume, 0.4 mm
  nozzle, 0.2 mm layers. PLA by default (simpler to print); PETG when a
  part sees sustained load or warmth. Say which one a project assumes in
  its AGENTS.md, and keep any single part's footprint under 250 mm so it
  fits with a brim.

## Repo layout

```
text2cad/
├── cad/                    Shared toolkit — import from any project script
│   ├── cli.py              load_config() + run() — the script entry point
│   ├── geometry.py         Shared geometry helpers
│   └── export.py           to_stl() — writes Workplane → STL file
│
├── viewer/
│   ├── server.py           STL viewer in the browser (for the human)
│   └── render.py           STL → PNG renders (for you)
│
├── build.py                Builds every stage of every project; regression check
├── build_baseline.json     Geometry baseline that build.py --check compares against
│
├── _template/              Skeleton for new projects — copy, don't edit
│
├── projects/               All projects live here
│   └── <project_name>/     One directory per project (self-contained)
│       ├── config.json     Shared parameters for all parts in this project
│       ├── *.py            One or more scripts — each produces part STLs
│       ├── AGENTS.md       Project description, build stages, references
│       ├── reference/      Reference photos from the human
│       ├── output/         Generated STL files (gitignored)
│       └── renders/        PNG renders (gitignored)
│
├── .agents/skills/         Procedures: new-project, design-iteration
└── requirements.txt
```

## Script conventions

Look at `projects/desk_organizer/part.py` as the canonical example (staged
builds, a `STAGES` registry, argparse CLI overrides) and
`projects/mini_rack/rack.py` for a larger multi-part project.

### Imports and path setup
Every script starts with:
```python
from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import cadquery as cq  # noqa: E402
from cad.cli import load_config, run  # noqa: E402
```
This lets it import from `cad/` regardless of working directory (project
scripts live two levels below the repo root: `projects/<project_name>/`).

### Parameters via config.json
Each project has a single `config.json` — the single source of truth for all
dimensions across every part in the project. Scripts load it at startup and
expose module-level constants:
```python
CFG = load_config(__file__)

PORT_WIDTH = CFG["port_width"]     # mm
PORT_HEIGHT = CFG["port_height"]   # mm
```
When a parameter changes, edit `config.json` once — all scripts in the
project pick it up. CLI flags still override config values for one-off tweaks.

Read config values with `CFG["key"]`, not `CFG.get("key", fallback)`. A
fallback is a second place the value lives, and the two drift apart — when
that happened here the code said 2.0 while the config said 5.0. If a key is
missing, the script should fail loudly. The same goes for geometric
constraints: if a floor must be at least as thick as a notch, or a device
must be able to lift over a lip, check it and raise with a message that says
which two numbers disagree.

**`config.json` is self-documenting** — use clear, descriptive key names so
the file speaks for itself. Do not duplicate parameter names, descriptions,
or values in AGENTS.md or anywhere else. That just creates multiple places
to update every time a parameter changes.

For keys where the name alone isn't enough, add a `_key` comment entry
directly above it in the JSON:
```json
{
    "_ab_bulge": "Inward curvature (sagitta) of the A-B edge. 0 = straight.",
    "ab_bulge": 3.0
}
```
Use `_comment` for section-level context. Only comment what isn't obvious
from the key name — don't over-annotate. If a script iterates over a config
dict (a table of devices, say), skip keys starting with `_` — they are
comments, not entries.

Values that are derived from others (a tray depth that is the deepest
device plus its stops) belong in code, not in config. A derived value stored
in config is another thing that drifts.

### Staged build functions
Design parts in testable stages — each stage is a function that returns a
`cq.Workplane` solid. Stages build on each other so the human can print
cheap test pieces early:

1. **Flat profile test** — a thin plate with the outline. Print it, hold it
   up to the real thing, check if the shape matches.
2. **Fit features** — add clips, lips, snap-fits. Print and test engagement.
3. **Mounting** — add screw holes, arms, brackets. Print and test alignment.
4. **Full part** — the complete geometry.

A stage can also be a small test coupon that exercises one interface (two
wall stubs with a key and a pocket) — far cheaper to print than the part.

### Stage registry and CLI
Scripts do not write their own `main()`. Declare a stage registry and a params
dict, and hand both to `run()`:
```python
STAGES = {
    "plate": test_plate,
    "collar": test_collar,
}

PARAMS = {
    "port_width": (PORT_WIDTH, "Width of the port opening"),
    "slot_count": (SLOT_COUNT, "Number of slots", int),
    "floor_style": (FLOOR_STYLE, "plate or beams", str),
}

if __name__ == "__main__":
    run(__file__, STAGES, PARAMS)
```
Each params entry becomes a `--flag` so the human (or you) can override a
dimension without editing the file:
```bash
python part.py plate --port-width 45
```
Entries take one of three forms — `DEFAULT`, `(DEFAULT, "help")`, or
`(DEFAULT, "help", type)`. Numbers are parsed as `float` unless you say
otherwise, because config.json often stores a dimension as a bare int and
`--port-width 45.5` must still work. Counts should pass `int` explicitly;
enumerated choices pass `str`.

`run()` passes each stage builder only the parameters its signature declares,
so a builder can take just the arguments it cares about. When several stages
share one builder, register `functools.partial(build_tray, "dgx_spark")` —
partial keeps the signature visible. A `def stage(**kw)` wrapper does not,
and `run()` will pass it every flag.

Output is always written to `output/<project_name>_<stage>.stl`. Don't
hand-name STL files — two scripts in a project that pick the same name will
overwrite each other, and `build.py` treats that as an error.

### Multiple scripts per project
A project can have more than one script when it makes sense — for example,
`dust_port_adapter` has `profile_test.py` (test piece) and `faceplate.py`
(the actual adapter). All scripts in a project share the same `config.json`.

### Running scripts
Scripts work from anywhere — run them by path or from inside the project:
```bash
python projects/dust_port_adapter/profile_test.py
```
STL files go into the project's `output/` directory; `-o DIR` sends them
elsewhere (a scratch directory for a variant you don't want in the viewer).

## Building and checking (`build.py`)

```bash
python build.py                  # rebuild everything into each project's output/
python build.py mini_rack        # just one project (repeatable)
python build.py mini_rack --check     # verify nothing changed geometrically
python build.py mini_rack --snapshot  # record the current geometry as the baseline
```

`--check` compares triangle count, volume, surface area, and absolute
bounding box against `build_baseline.json`, so it catches both a changed
shape and a part that has drifted off the build plate.

**Run `--check` across every project after touching anything in `cad/`.**
Those modules are imported by every project, so a change can break geometry
in a project you weren't thinking about.

When you change a part *on purpose*, `--check` will report it — confirm the
reported deltas are the ones you intended, then `--snapshot` to accept them.
Commit the updated baseline with the change.

**Scope the baseline to your project.** With a project name, `--snapshot`
rewrites only that project's entries. The human may have another session
working on a different project at the same time, with its own uncommitted
snapshot in the same file. Never snapshot the whole repo unless you changed
the whole repo, and when committing, stage only your project's baseline
entries (see **Git**).

## Shared toolkit (`cad/`)

### `cad/cli.py`
- `load_config(__file__)` — load the project's `config.json`.
- `run(__file__, STAGES, PARAMS)` — the whole CLI. See above.

### `cad/export.py`
- `to_stl(body, name, output_dir)` — export a Workplane to STL. `run()` calls
  this for you; call it directly only if you need a second output from one stage.

### `cad/geometry.py`
- `filleted_box(width, depth, height, fillet)` — rectangular prism with
  filleted vertical edges, centered in XY with its base on Z=0.
- `on_build_plate(body)` — translate a body so its lowest point sits on Z=0.
  A no-op if it already does, so it's safe to apply at the end of any stage.
- `safe_fillet_radius(radius, *spans)` — clamp a fillet to what the geometry
  can accept. Returns a value that may be <= 0, meaning "skip the fillet".

**Only add to `cad/` once something is genuinely duplicated.** This directory
previously held two modules of plausible-looking helpers that no project ever
imported, while the same three helpers were copy-pasted across ten scripts.
Write it inline first; promote it when the second project needs it. The same
rule made `viewer/render.py`: it was pasted inline nine times in one session
before it became a script.

## Designing printed parts that hold real objects

Lessons from projects here, each of which cost a print or a round trip:

- **Real objects have feet, ports, and plugs.** A box on 3 mm rubber feet
  sits 3 mm above your floor; a lip that is 3 mm tall retains nothing. Ports
  near a corner get shaded by anything you put in that corner. Cables need
  room to bend. Ask what's on the bottom and the back, not just the outline.
- **Anything the object lifts over needs headroom above it.** To lift a box
  over an 8 mm lip, the bay above the box must be at least 8 mm clear.
- **Spec-sheet dimensions are a start, not a fit.** Put them in config
  marked as such, and ask for calipers before the final print.
- **Print flat, and design so nothing hangs below the base.** Features that
  rise from the bed print cleanly; a skirt below the floor or a bar bridging
  150 mm does not. Ribs, gussets, keys, standoffs and chamfered lead-ins all
  print fine floor-down with no supports.
- **Layer lines are the weak direction.** A joint that gets pulled apart
  across layers (a wall levered off a floor) wants a wide footprint, a
  gusset, or a thicker plate, not just more perimeters.
- **Don't carve the joint.** A notch cut into a wall right where it meets
  the floor leaves a neck. If a nesting feature has to go there, make the
  floor at least as thick as the notch so the wall grows out of solid plate.
- **Clearances:** 0.3–0.5 mm per side for a sliding or nesting fit in
  PLA/PETG; a 45° chamfer on the lead-in makes the fit forgiving of warp.
- **Look at it, then measure it.** A render shows shape; a fit needs
  numbers. Both are described in the design-iteration skill.

## cadquery tips

- Fillet radius must be strictly less than half the smallest dimension of the
  face being filleted. Use `min(radius, dimension / 2 - 0.01)` to be safe.
- `edges("|Z")` selects edges parallel to Z — useful for filleting vertical
  edges of an extruded rectangle.
- Build solids by extruding 2D sketches and combining with `.union()` / `.cut()`.
  A feature that could land inside a cut-out (a standoff over a vent slot)
  needs a foot wide enough to reach solid material, or `union` leaves it
  floating as a second solid.
- Negative extrude values go in the -Z direction. The `"XZ"` workplane's
  normal points -Y, so a positive extrude on it runs toward -Y.
- `Workplane("XY", origin=(0, 0, z))` starts a sketch at height z; a
  `pushPoints(...).circle(r).extrude(h)` after it makes a batch of posts.
- After any boolean, check `len(body.solids().vals()) == 1` and
  `body.val().isValid()` before believing the STL.
- When in doubt, test your script by running it and checking that it produces
  a valid STL before telling the human it's ready.

## Looking at parts

### STL viewer (for the human)
Run `python viewer/server.py` and open http://localhost:8321. It lists every
`.stl` in each project's `output/` on every request, so new files appear on
refresh.

### PNG renders (for you)
You can't see the browser. `viewer/render.py` renders an STL to PNG from
named viewpoints, shaded with feature edges drawn so ribs, lips and holes
read. Look at the PNG with your image reading tool.

```bash
python viewer/render.py mini_rack tray_dgx_spark            # iso view of one stage
python viewer/render.py mini_rack tray_dgx_spark cap --all  # every view, several stages
python viewer/render.py mini_rack cap --view under top      # chosen views
python viewer/render.py mini_rack cap --focus 80,60,40 --zoom 4 --az 150 --el 30   # close-up
python viewer/render.py path/to/any.stl                     # a bare STL path
```

PNGs land in `projects/<project>/renders/` (gitignored, regenerable).
Views: `iso`, `iso-rear`, `front`, `rear`, `side`, `top`, `under`.

## Git

STL, 3MF and PNG renders are gitignored. Project scripts, `config.json`,
AGENTS.md files, reference images, and `build_baseline.json` are the
important artifacts.

Commit when the human asks, not on your own schedule. Keep design-iteration
commits separate from review/bugfix commits, each with a consistent
baseline. Stage your project's files by path — never `git add -A` — and if
`build_baseline.json` also carries another project's uncommitted snapshot,
stage a version of it with only your project's entries changed.

## Skills

Procedures live in `.agents/skills/<name>/SKILL.md` (`.claude/skills` is a
symlink to the same directory). Load the one that fits the moment:

- **new-project** — starting a project from the template: what to ask the
  human, placeholders, the first cheap test stage, registering the baseline.
- **design-iteration** — changing geometry with the human in the loop:
  variants in the viewer, renders, numeric fit checks, locking a choice into
  config and the baseline.
