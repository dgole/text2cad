#!/usr/bin/env python3
"""
Turing Panel — reaction-diffusion relief tiles for a wall

Description:
    A Gray-Scott reaction-diffusion simulation run once over a whole wall
    panel, with the feed rate F rising top to bottom and the kill rate k
    rising left to right. The v concentration becomes relief height on a
    flat base. Tiles are cut from the one field, so their edges continue
    across the joints; together they make a physical map of the model's
    parameter space: spots in one corner, stripes, labyrinths and holes
    on the way to the others.

    Prints flat, relief up, no supports. The mesh is a heightmap: a grid of
    vertices on top, a ring of vertices at the base, and a fan underneath.

Usage:
    python panel.py swatch          # 100 mm tile at one F/k point
    python panel.py panel           # whole panel as one coarse mesh, for the viewer
    python panel.py tile_0_0        # printable tile, row 0 column 0 (top left)
"""

from __future__ import annotations

import functools
import struct
import sys
import zlib
from pathlib import Path
from typing import Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import numpy as np  # noqa: E402
from cad.cli import load_config, run  # noqa: E402
from cad.export import TriMesh  # noqa: E402

CFG = load_config(__file__)

TILE = CFG["tile_size"]
ACROSS = CFG["tiles_across"]
DOWN = CFG["tiles_down"]
BASE_T = CFG["base_thickness"]
RELIEF = CFG["relief_depth"]
CELL = CFG["sim_cell_mm"]
UPSAMPLE = CFG["mesh_upsample"]
PREVIEW_CELL = CFG["panel_preview_cell_mm"]
STEPS = CFG["sim_steps"]
DU = CFG["diffusion_u"]
DV = CFG["diffusion_v"]
DT = CFG["dt"]
KILL_RANGE = tuple(CFG["kill_range"])
MAP_FEED = tuple(CFG["map_feed_range"])
MAP_KILL = tuple(CFG["map_kill_range"])
CAL_CELLS = CFG["calibration_cells"]
CAL_STEPS = CFG["calibration_steps"]
PATTERN_STD = CFG["pattern_std"]
PATTERN_WIN = CFG["pattern_window"]
BAND_INSET = tuple(CFG["band_inset"])
SEED = CFG["seed"]
SEED_SPACING = CFG["seed_spacing_mm"]
SEED_PATCH = CFG["seed_patch_mm"]
V_REF = CFG["v_reference"]
SWATCH = CFG["swatch_size"]
SWATCH_FEED = CFG["swatch_feed"]
SWATCH_KILL = CFG["swatch_kill"]

if max(DU, DV) * DT > 0.25:
    raise ValueError(
        f"diffusion {max(DU, DV)} x dt {DT} exceeds the explicit-scheme stability limit 0.25"
    )
if TILE % CELL:
    raise ValueError(f"tile_size {TILE} is not a whole number of sim cells of {CELL}")
if not (MAP_KILL[0] <= KILL_RANGE[0] < KILL_RANGE[1] <= MAP_KILL[1]):
    raise ValueError(f"kill_range {KILL_RANGE} must lie inside map_kill_range {MAP_KILL}")


# ---------------------------------------------------------------------------
# Simulation
# ---------------------------------------------------------------------------

def _laplacian(a: np.ndarray) -> np.ndarray:
    """Five-point Laplacian with zero-flux edges (no wrap-around seam)."""
    p = np.pad(a, 1, mode="edge")
    return p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:] - 4 * a


def simulate(
    f: np.ndarray,
    k: np.ndarray,
    steps: int = STEPS,
    seed: int = SEED,
    cell: float = CELL,
) -> np.ndarray:
    """
    Gray-Scott on a grid the shape of f and k (broadcast together), spaced
    `cell` mm apart. Returns v.
    """
    f = np.asarray(f, np.float32)
    k = np.asarray(k, np.float32)
    rows, cols = np.broadcast(f, k).shape
    fk = f + k
    height_mm, width_mm = (rows - 1) * cell, (cols - 1) * cell

    u = np.ones((rows, cols), np.float32)
    v = np.zeros((rows, cols), np.float32)

    rng = np.random.default_rng(seed)
    patch = max(1, int(round(SEED_PATCH / cell)))
    n_r = max(1, int(round(height_mm / SEED_SPACING)))
    n_c = max(1, int(round(width_mm / SEED_SPACING)))
    for r0 in np.linspace(0, rows - patch, n_r):
        for c0 in np.linspace(0, cols - patch, n_c):
            r = int(r0 + rng.uniform(-SEED_SPACING, SEED_SPACING) / cell / 2) % (rows - patch)
            c = int(c0 + rng.uniform(-SEED_SPACING, SEED_SPACING) / cell / 2) % (cols - patch)
            v[r:r + patch, c:c + patch] = 0.25
            u[r:r + patch, c:c + patch] = 0.5
    v += rng.uniform(0, 0.01, v.shape).astype(np.float32)

    for _ in range(steps):
        uvv = u * v * v
        u += (DU * _laplacian(u) - uvv + f * (1 - u)) * DT
        v += (DV * _laplacian(v) + uvv - fk * v) * DT
    return v


def field_to_height(v: np.ndarray) -> np.ndarray:
    """Relief height above the base: v normalised, clipped, and smoothstepped for contrast."""
    t = np.clip(v / V_REF, 0.0, 1.0)
    return RELIEF * t * t * (3 - 2 * t)


def _box_mean(a: np.ndarray, w: int) -> np.ndarray:
    """Mean over a w x w window, same shape as a (edges replicated)."""
    c = np.cumsum(np.cumsum(np.pad(a.astype(np.float64), ((1, 0), (1, 0))), 0), 1)
    m = (c[w:, w:] - c[:-w, w:] - c[w:, :-w] + c[:-w, :-w]) / (w * w)
    return np.pad(m, ((w // 2, w - 1 - w // 2), (w // 2, w - 1 - w // 2)), mode="edge")


@functools.lru_cache(maxsize=None)
def calibrate_band() -> Tuple[np.ndarray, np.ndarray]:
    """
    Find the patterned band of the F/k map from a coarse run over map_*.

    For each kill rate: the band starts at the lowest F with pattern (below
    that the field is empty) and ends where the uniform plateau begins (v
    high and smooth), or at the last patterned F if there is no plateau.
    Returns quadratic fits (F_low(k), F_high(k)) as polynomial coefficients.
    """
    n = CAL_CELLS + 1
    f = np.linspace(MAP_FEED[0], MAP_FEED[1], n)[:, None]
    k = np.linspace(MAP_KILL[0], MAP_KILL[1], n)[None, :]
    v = simulate(f, k, steps=CAL_STEPS, seed=SEED + 1).astype(np.float64)
    m = _box_mean(v, PATTERN_WIN)
    std = np.sqrt(np.clip(_box_mean(v * v, PATTERN_WIN) - m * m, 0, None))
    patterned = std > PATTERN_STD
    plateau = (std < PATTERN_STD) & (m > 0.15)

    margin = PATTERN_WIN
    ks, lo, hi = [], [], []
    for j in range(margin, n - margin):
        rows_p = np.where(patterned[margin:-margin, j])[0] + margin
        if len(rows_p) < 2 * PATTERN_WIN:
            continue
        first = rows_p.min()
        rows_plateau = np.where(plateau[first:, j])[0]
        last = first + rows_plateau.min() if len(rows_plateau) else rows_p.max()
        ks.append(k[0, j]); lo.append(f[first, 0]); hi.append(f[last, 0])
    ks, lo, hi = (np.array(x) for x in (ks, lo, hi))
    keep = (ks >= KILL_RANGE[0] - 0.002) & (ks <= KILL_RANGE[1] + 0.002)
    if keep.sum() < 5:
        raise RuntimeError("calibration found no patterned band over kill_range")
    return np.polyfit(ks[keep], lo[keep], 2), np.polyfit(ks[keep], hi[keep], 2)


def panel_parameters(rows: int, cols: int) -> Tuple[np.ndarray, np.ndarray]:
    """F and k arrays for the panel: k across the columns, F down each column across the band."""
    lo_fit, hi_fit = calibrate_band()
    k = np.linspace(KILL_RANGE[0], KILL_RANGE[1], cols)[None, :]
    lo = np.polyval(lo_fit, k)
    hi = np.polyval(hi_fit, k)
    w = np.linspace(BAND_INSET[0], 1 - BAND_INSET[1], rows)[:, None]
    f = lo + (hi - lo) * w
    return f, np.broadcast_to(k, f.shape)


@functools.lru_cache(maxsize=None)
def panel_field() -> np.ndarray:
    rows = int(round(TILE * DOWN / CELL)) + 1
    cols = int(round(TILE * ACROSS / CELL)) + 1
    f, k = panel_parameters(rows, cols)
    return simulate(f, k)


# ---------------------------------------------------------------------------
# Preview image (for reading the map before printing)
# ---------------------------------------------------------------------------

def write_png(path: Path, gray: np.ndarray) -> None:
    """Minimal 8-bit grayscale PNG writer (no image library in the venv)."""
    img = np.clip(gray, 0, 1)
    data = (img * 255).astype(np.uint8)
    raw = b"".join(b"\x00" + row.tobytes() for row in data)

    def chunk(tag: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + tag + body + struct.pack(">I", zlib.crc32(tag + body))

    h, w = data.shape
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 0, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(raw, 6))
    png += chunk(b"IEND", b"")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)


# ---------------------------------------------------------------------------
# Meshing
# ---------------------------------------------------------------------------

def _upsample(h: np.ndarray, factor: int) -> np.ndarray:
    """Bilinear interpolation to (factor x (rows-1) + 1, factor x (cols-1) + 1)."""
    if factor == 1:
        return h
    rows, cols = h.shape
    r = np.linspace(0, rows - 1, factor * (rows - 1) + 1)
    c = np.linspace(0, cols - 1, factor * (cols - 1) + 1)
    r0 = np.floor(r).astype(int).clip(0, rows - 2)
    c0 = np.floor(c).astype(int).clip(0, cols - 2)
    fr = (r - r0)[:, None]
    fc = (c - c0)[None, :]
    return (
        h[r0][:, c0] * (1 - fr) * (1 - fc)
        + h[r0 + 1][:, c0] * fr * (1 - fc)
        + h[r0][:, c0 + 1] * (1 - fr) * fc
        + h[r0 + 1][:, c0 + 1] * fr * fc
    )


def heightmap_mesh(height: np.ndarray, spacing: float, base: float) -> TriMesh:
    """
    Watertight solid from a height grid: top surface at base + height, flat
    underside at z=0. Row index runs along +Y (row 0 at the top of the
    panel, i.e. max Y), column index along +X.
    """
    rows, cols = height.shape
    xs = np.arange(cols) * spacing
    ys = (rows - 1 - np.arange(rows)) * spacing
    X, Y = np.meshgrid(xs, ys)
    top = np.column_stack([X.ravel(), Y.ravel(), (base + height).ravel()])

    # Ring of base vertices under the outer edge, in order around the perimeter.
    ring_idx = (
        [(0, c) for c in range(cols)]
        + [(r, cols - 1) for r in range(1, rows)]
        + [(rows - 1, c) for c in range(cols - 2, -1, -1)]
        + [(r, 0) for r in range(rows - 2, 0, -1)]
    )
    ring_top = np.array([r * cols + c for r, c in ring_idx])
    ring_bottom = np.arange(len(ring_idx)) + len(top)
    bottom = top[ring_top].copy()
    bottom[:, 2] = 0.0
    vertices = np.vstack([top, bottom])

    # Top: two triangles per cell, counter-clockwise seen from +Z.
    # Row 0 is max Y, so (r, c) -> (r+1, c) steps in -Y; wind accordingly.
    r, c = np.meshgrid(np.arange(rows - 1), np.arange(cols - 1), indexing="ij")
    a = (r * cols + c).ravel()
    b = a + 1
    d = a + cols
    e = d + 1
    faces = [np.column_stack([a, d, b]), np.column_stack([b, d, e])]

    # Sides: quads between consecutive ring vertices, outward facing.
    m = len(ring_idx)
    i = np.arange(m)
    j = (i + 1) % m
    faces.append(np.column_stack([ring_top[i], ring_top[j], ring_bottom[i]]))
    faces.append(np.column_stack([ring_top[j], ring_bottom[j], ring_bottom[i]]))

    # Underside: fan from the first ring vertex, facing -Z.
    fan = np.arange(1, m - 1)
    faces.append(np.column_stack([np.full(len(fan), ring_bottom[0]), ring_bottom[fan], ring_bottom[fan + 1]]))

    mesh = TriMesh(vertices, np.vstack(faces))
    if mesh.signed_volume() <= 0:
        raise RuntimeError("heightmap mesh is inside out")
    return mesh


# ---------------------------------------------------------------------------
# Stages
# ---------------------------------------------------------------------------

def swatch(swatch_feed: float = SWATCH_FEED, swatch_kill: float = SWATCH_KILL) -> TriMesh:
    """Small tile at one feed/kill point: the first print, for feature size and relief depth."""
    n = int(round(SWATCH / CELL)) + 1
    v = simulate(np.full((n, n), swatch_feed), np.full((n, n), swatch_kill))
    h = _upsample(field_to_height(v), UPSAMPLE)
    return heightmap_mesh(h, CELL / UPSAMPLE, BASE_T)


def panel() -> TriMesh:
    """The whole panel as one coarse mesh for the viewer, plus a PNG of the field in renders/."""
    v = panel_field()
    write_png(Path(__file__).resolve().parent / "renders" / "turing_panel_field.png", v / V_REF)
    step = max(1, int(round(PREVIEW_CELL / CELL)))
    h = field_to_height(v)[::step, ::step]
    return heightmap_mesh(h, CELL * step, BASE_T)


def tile(row: int, col: int) -> TriMesh:
    """One printable tile cut from the panel field. Row 0 is the top of the panel."""
    if not (0 <= row < DOWN and 0 <= col < ACROSS):
        raise ValueError(f"tile ({row}, {col}) outside a {DOWN} x {ACROSS} panel")
    n = int(round(TILE / CELL))
    v = panel_field()[row * n:(row + 1) * n + 1, col * n:(col + 1) * n + 1]
    h = _upsample(field_to_height(v), UPSAMPLE)
    return heightmap_mesh(h, CELL / UPSAMPLE, BASE_T)


# build.py reads this dict literally, so every tile is spelled out.
STAGES = {
    "swatch": swatch,
    "panel": panel,
    "tile_0_0": functools.partial(tile, 0, 0),
    "tile_0_1": functools.partial(tile, 0, 1),
    "tile_0_2": functools.partial(tile, 0, 2),
    "tile_1_0": functools.partial(tile, 1, 0),
    "tile_1_1": functools.partial(tile, 1, 1),
    "tile_1_2": functools.partial(tile, 1, 2),
    "tile_2_0": functools.partial(tile, 2, 0),
    "tile_2_1": functools.partial(tile, 2, 1),
    "tile_2_2": functools.partial(tile, 2, 2),
}

_tiles_registered = sum(1 for k in STAGES if k.startswith("tile_"))
if _tiles_registered != ACROSS * DOWN:
    raise ValueError(
        f"config says {DOWN} x {ACROSS} tiles but STAGES registers {_tiles_registered}; add or remove tile_r_c entries"
    )

PARAMS = {
    "swatch_feed": (SWATCH_FEED, "Feed rate F for the swatch"),
    "swatch_kill": (SWATCH_KILL, "Kill rate k for the swatch"),
}


if __name__ == "__main__":
    run(__file__, STAGES, PARAMS)
