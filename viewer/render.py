#!/usr/bin/env python3
"""
Render STL files to PNG images from named viewpoints.

The STL viewer (server.py) is for humans with a browser. This is for anyone
without one — an agent checking its own geometry, or a quick image to drop
into a chat or a commit message. Shaded surface with feature edges drawn on
top, so ribs, lips and holes read clearly.

Usage:
    python viewer/render.py mini_rack tray_dgx_spark            # one stage, iso view
    python viewer/render.py mini_rack tray_dgx_spark cap        # several stages
    python viewer/render.py mini_rack tray_dgx_spark --all      # every named view
    python viewer/render.py path/to/part.stl --view under top   # any STL, chosen views
    python viewer/render.py mini_rack cap --az 150 --el 20      # custom angle
    python viewer/render.py mini_rack cap --focus 80,60,40 --zoom 4   # close-up

Views:
    iso        front-left, above          (default)
    iso-rear   rear-right, above
    front      straight on from the front
    rear       straight on from the rear
    side       from the right
    top        straight down
    under      from below, front-left

PNGs go to <project>/renders/ (or a renders/ directory beside a bare STL
path), named <stl-stem>_<view>.png. Renders are regenerable, like STLs, and
gitignored.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
PROJECTS_DIR = REPO_ROOT / "projects"

# name -> (azimuth, elevation). Azimuth turns about Z from a camera looking
# at the front (-Y) face; elevation tilts it up (+) or down (-).
VIEWS: Dict[str, Tuple[float, float]] = {
    "iso": (-30, 25),
    "iso-rear": (150, 25),
    "front": (0, 0),
    "rear": (180, 0),
    "side": (-90, 0),
    "top": (0, 89),
    "under": (-30, -40),
}

SURFACE_RGB = (0.85, 0.55, 0.2)
EDGE_RGB = (0.25, 0.15, 0.05)


# ---------------------------------------------------------------------------
# Target resolution
# ---------------------------------------------------------------------------

def resolve_targets(args: Sequence[str]) -> List[Tuple[Path, Path]]:
    """
    Turn positional args into (stl_path, out_dir) pairs.

    Either every arg is a path to an .stl, or the first is a project name and
    the rest are stage names resolved to projects/<project>/output/<project>_<stage>.stl.
    """
    if not args:
        raise SystemExit("give an STL path, or a project name followed by stage names")

    if all(a.lower().endswith(".stl") for a in args):
        pairs = []
        for a in args:
            p = Path(a).resolve()
            if not p.is_file():
                raise SystemExit(f"no such file: {a}")
            pairs.append((p, p.parent.parent / "renders" if p.parent.name == "output" else p.parent / "renders"))
        return pairs

    project, stages = args[0], args[1:]
    project_dir = PROJECTS_DIR / project
    if not project_dir.is_dir():
        raise SystemExit(f"no project named {project!r} under {PROJECTS_DIR}")
    if not stages:
        raise SystemExit(f"give one or more stage names for {project} "
                         f"(STLs in {project_dir / 'output'})")
    pairs = []
    for stage in stages:
        stl = project_dir / "output" / f"{project}_{stage}.stl"
        if not stl.is_file():
            have = sorted(p.stem[len(project) + 1:] for p in (project_dir / "output").glob(f"{project}_*.stl"))
            raise SystemExit(f"{stl.name} not built. Stages with STLs: {', '.join(have) or 'none'}")
        pairs.append((stl, project_dir / "renders"))
    return pairs


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------

def render(
    stl: Path,
    out_png: Path,
    azimuth: float,
    elevation: float,
    zoom: float = 1.0,
    focus: Optional[Tuple[float, float, float]] = None,
    size: Tuple[int, int] = (1200, 900),
    edges: bool = True,
) -> None:
    """Off-screen render of one STL to one PNG."""
    # Imported here so `--help` works without a working OpenGL stack.
    from vtkmodules.vtkFiltersCore import vtkFeatureEdges, vtkPolyDataNormals
    from vtkmodules.vtkIOGeometry import vtkSTLReader
    from vtkmodules.vtkIOImage import vtkPNGWriter
    from vtkmodules.vtkRenderingCore import (
        vtkActor, vtkPolyDataMapper, vtkRenderer, vtkRenderWindow, vtkWindowToImageFilter,
    )
    import vtkmodules.vtkRenderingOpenGL2  # noqa: F401  (registers the backend)

    reader = vtkSTLReader()
    reader.SetFileName(str(stl))
    reader.Update()

    normals = vtkPolyDataNormals()
    normals.SetInputConnection(reader.GetOutputPort())
    normals.SetFeatureAngle(30)

    surface_mapper = vtkPolyDataMapper()
    surface_mapper.SetInputConnection(normals.GetOutputPort())
    surface_mapper.ScalarVisibilityOff()
    surface = vtkActor()
    surface.SetMapper(surface_mapper)
    surface.GetProperty().SetColor(*SURFACE_RGB)
    surface.GetProperty().SetAmbient(0.25)
    surface.GetProperty().SetDiffuse(0.75)

    renderer = vtkRenderer()
    renderer.SetBackground(1, 1, 1)
    renderer.AddActor(surface)

    if edges:
        feature = vtkFeatureEdges()
        feature.SetInputConnection(reader.GetOutputPort())
        feature.BoundaryEdgesOn()
        feature.FeatureEdgesOn()
        feature.SetFeatureAngle(30)
        feature.ManifoldEdgesOff()
        feature.NonManifoldEdgesOff()
        edge_mapper = vtkPolyDataMapper()
        edge_mapper.SetInputConnection(feature.GetOutputPort())
        edge_mapper.ScalarVisibilityOff()   # else edges take a lookup-table colour, not ours
        edge_mapper.SetResolveCoincidentTopologyToPolygonOffset()
        edge_actor = vtkActor()
        edge_actor.SetMapper(edge_mapper)
        edge_actor.GetProperty().SetColor(*EDGE_RGB)
        edge_actor.GetProperty().SetLineWidth(1.2)
        renderer.AddActor(edge_actor)

    window = vtkRenderWindow()
    window.SetOffScreenRendering(1)
    window.AddRenderer(renderer)
    window.SetSize(*size)

    bounds = surface.GetBounds()
    center = [(bounds[0] + bounds[1]) / 2, (bounds[2] + bounds[3]) / 2, (bounds[4] + bounds[5]) / 2]
    camera = renderer.GetActiveCamera()
    camera.SetViewUp(0, 0, 1)
    camera.SetFocalPoint(*center)
    camera.SetPosition(center[0], center[1] - 1, center[2])  # looking at the front face
    camera.Azimuth(azimuth)
    camera.Elevation(elevation)
    camera.OrthogonalizeViewUp()
    renderer.ResetCamera()
    if focus is not None:
        camera.SetFocalPoint(*focus)
    camera.Zoom(zoom)

    window.Render()
    grab = vtkWindowToImageFilter()
    grab.SetInput(window)
    grab.Update()
    writer = vtkPNGWriter()
    writer.SetFileName(str(out_png))
    writer.SetInputConnection(grab.GetOutputPort())
    writer.Write()


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("target", nargs="+",
                        help="STL path(s), or a project name followed by stage names")
    parser.add_argument("--view", nargs="+", choices=sorted(VIEWS), default=["iso"],
                        help="Named viewpoint(s) to render (default: iso)")
    parser.add_argument("--all", action="store_true", help="Render every named view")
    parser.add_argument("--az", type=float, help="Custom azimuth in degrees (overrides --view)")
    parser.add_argument("--el", type=float, help="Custom elevation in degrees (with --az)")
    parser.add_argument("--zoom", type=float, default=1.0, help="Camera zoom factor (default 1.0)")
    parser.add_argument("--focus", type=str,
                        help="Point to aim at, as X,Y,Z in mm — pair with --zoom for a close-up")
    parser.add_argument("--size", type=str, default="1200x900", help="Image size WxH (default 1200x900)")
    parser.add_argument("--no-edges", action="store_true", help="Shaded surface only, no edge lines")
    parser.add_argument("-o", "--out", type=str, help="Directory for PNGs (default: <project>/renders/)")
    args = parser.parse_args(argv)

    try:
        width, height = (int(v) for v in args.size.lower().split("x"))
    except ValueError:
        raise SystemExit(f"--size must look like 1200x900, got {args.size!r}")
    focus = None
    if args.focus:
        try:
            focus = tuple(float(v) for v in args.focus.split(","))
            assert len(focus) == 3
        except (ValueError, AssertionError):
            raise SystemExit(f"--focus must be X,Y,Z, got {args.focus!r}")

    if args.az is not None:
        views = [("custom", (args.az, args.el if args.el is not None else 0.0))]
    elif args.all:
        views = list(VIEWS.items())
    else:
        views = [(name, VIEWS[name]) for name in args.view]

    for stl, default_out in resolve_targets(args.target):
        out_dir = Path(args.out).resolve() if args.out else default_out
        out_dir.mkdir(parents=True, exist_ok=True)
        for name, (az, el) in views:
            out_png = out_dir / f"{stl.stem}_{name}.png"
            render(stl, out_png, az, el, zoom=args.zoom, focus=focus,
                   size=(width, height), edges=not args.no_edges)
            print(f"Rendered: {out_png.relative_to(REPO_ROOT) if out_png.is_relative_to(REPO_ROOT) else out_png}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
