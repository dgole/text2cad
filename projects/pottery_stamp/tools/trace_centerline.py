#!/usr/bin/env python3
"""
Trace a photo of a hand-drawn line mark into centreline artwork.

A signature or monogram drawn with a marker is a path the pen took; the
line weight is the marker, not the design. This tool recovers the path:

    photo -> ink mask -> skeleton -> strokes joined through crossings
          -> smoothed centrelines -> SVG of open, stroked paths

The SVG holds only centrelines (fill="none"), so the line width becomes a
free parameter chosen later, in millimetres, whatever size the mark is
scaled to. The stroke-width written into the SVG is the width as drawn, so
the file previews like the original in any viewer.

It is a one-off tool, run by hand when a new drawing arrives, and lives in
tools/ so build.py does not mistake it for a part script. Photo decoding
uses macOS's built-in `sips`; everything else is numpy.

Usage:
    python tools/trace_centerline.py reference/photo.jpg artwork/mark.svg
    python tools/trace_centerline.py reference/photo.jpg artwork/mark.svg --check-dir renders

Take the photo square-on, dark ink on plain paper, nothing else in frame.
"""

from __future__ import annotations

import argparse
import collections
import math
import struct
import subprocess
import tempfile
import zlib
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

NEIGHBOURS_8 = [(-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)]
NEIGHBOURS_4 = NEIGHBOURS_8[:4]


# ---------------------------------------------------------------------------
# Image in, image out
# ---------------------------------------------------------------------------

def load_gray(path: Path) -> np.ndarray:
    """Any image macOS can read -> float grayscale array, row 0 at the top."""
    with tempfile.TemporaryDirectory() as tmp:
        bmp = Path(tmp) / "in.bmp"
        subprocess.run(["sips", "-s", "format", "bmp", str(path), "--out", str(bmp)],
                       check=True, capture_output=True)
        raw = bmp.read_bytes()
    offset = struct.unpack_from("<I", raw, 10)[0]
    width, height = struct.unpack_from("<ii", raw, 18)
    channels = struct.unpack_from("<H", raw, 28)[0] // 8
    if channels not in (3, 4):
        raise ValueError(f"{path}: expected a 24- or 32-bit image, got {channels * 8}-bit")
    stride = (width * channels + 3) // 4 * 4
    rows = np.frombuffer(raw, np.uint8, offset=offset, count=stride * abs(height))
    img = rows.reshape(abs(height), stride)[:, :width * channels].reshape(abs(height), width, channels)
    if height > 0:  # BMP rows run bottom-up unless the height is negative
        img = img[::-1]
    return img[..., :3].astype(float).mean(axis=2)


def write_png(path: Path, pixels: np.ndarray) -> None:
    """Write an (H, W) grayscale or (H, W, 3) RGB uint8 array as a PNG."""
    pixels = np.ascontiguousarray(pixels, np.uint8)
    colour_type = 0 if pixels.ndim == 2 else 2
    raw = b"".join(b"\x00" + pixels[r].tobytes() for r in range(pixels.shape[0]))

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    header = struct.pack(">IIBBBBB", pixels.shape[1], pixels.shape[0], 8, colour_type, 0, 0, 0)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
                     + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


# ---------------------------------------------------------------------------
# Mask
# ---------------------------------------------------------------------------

def label(mask: np.ndarray, neighbours: Sequence[Tuple[int, int]]) -> Tuple[np.ndarray, List[int]]:
    """Connected components. Returns (labels starting at 1, size of each)."""
    labels = np.zeros(mask.shape, np.int32)
    sizes: List[int] = []
    h, w = mask.shape
    for sy, sx in zip(*np.nonzero(mask)):
        if labels[sy, sx]:
            continue
        n = len(sizes) + 1
        labels[sy, sx] = n
        queue = collections.deque([(sy, sx)])
        count = 0
        while queue:
            y, x = queue.popleft()
            count += 1
            for dy, dx in neighbours:
                yy, xx = y + dy, x + dx
                if 0 <= yy < h and 0 <= xx < w and mask[yy, xx] and not labels[yy, xx]:
                    labels[yy, xx] = n
                    queue.append((yy, xx))
        sizes.append(count)
    return labels, sizes


def box_blur(a: np.ndarray, k: int) -> np.ndarray:
    """Mean filter of odd width k along both axes, edges replicated."""
    r = k // 2
    for axis in (0, 1):
        pad = [(r + 1, r) if ax == axis else (0, 0) for ax in (0, 1)]
        c = np.cumsum(np.pad(a, pad, mode="edge"), axis=axis)
        a = (np.take(c, range(k, c.shape[axis]), axis=axis)
             - np.take(c, range(0, c.shape[axis] - k), axis=axis)) / k
    return a


def ink_mask(gray: np.ndarray, threshold: float, pad: int) -> Tuple[np.ndarray, Tuple[int, int]]:
    """
    The drawing as a clean boolean mask, cropped to the mark.

    Keeps the largest dark blob (stray specks go), smooths the ragged marker
    edge so it does not sprout skeleton spurs, and fills pinholes in the ink.
    Returns the mask and the (x, y) of its top-left corner in the photo.
    """
    dark = gray < np.median(gray) * threshold
    labels, sizes = label(dark, NEIGHBOURS_8)
    if not sizes:
        raise ValueError("no ink found; lower --threshold or check the photo")
    main = labels == int(np.argmax(sizes)) + 1
    ys, xs = np.nonzero(main)
    y0, x0 = max(ys.min() - pad, 0), max(xs.min() - pad, 0)
    crop = main[y0:ys.max() + pad + 1, x0:xs.max() + pad + 1].astype(float)
    for _ in range(3):  # three box passes approximate a Gaussian, sigma about 2.4 px
        crop = box_blur(crop, 5)
    mask = crop > 0.5
    holes, hole_sizes = label(~mask, NEIGHBOURS_4)
    for i, size in enumerate(hole_sizes, 1):
        if size < 60:
            mask[holes == i] = True
    labels, sizes = label(mask, NEIGHBOURS_8)
    return labels == int(np.argmax(sizes)) + 1, (int(x0), int(y0))


# ---------------------------------------------------------------------------
# Skeleton
# ---------------------------------------------------------------------------

def _ring(img: np.ndarray) -> List[np.ndarray]:
    """The eight neighbours of every pixel, clockwise from north."""
    p = np.pad(img, 1)
    return [p[:-2, 1:-1], p[:-2, 2:], p[1:-1, 2:], p[2:, 2:],
            p[2:, 1:-1], p[2:, :-2], p[1:-1, :-2], p[:-2, :-2]]


def thin(mask: np.ndarray) -> np.ndarray:
    """Zhang-Suen thinning: erode the mask to a one-pixel-wide skeleton."""
    img = mask.astype(np.uint8)
    changed = True
    while changed:
        changed = False
        for step in (0, 1):
            n = _ring(img)
            count = sum(n)
            transitions = sum((n[i] == 0) & (n[(i + 1) % 8] == 1) for i in range(8))
            if step == 0:
                side = (n[0] * n[2] * n[4] == 0) & (n[2] * n[4] * n[6] == 0)
            else:
                side = (n[0] * n[2] * n[6] == 0) & (n[0] * n[4] * n[6] == 0)
            remove = (img == 1) & (count >= 2) & (count <= 6) & (transitions == 1) & side
            if remove.any():
                img[remove] = 0
                changed = True
    return img.astype(bool)


def crossing_number(skel: np.ndarray) -> np.ndarray:
    """How many separate arms leave each skeleton pixel: 1 end, 2 line, 3+ junction."""
    n = _ring(skel.astype(np.uint8))
    return sum((n[i] == 0) & (n[(i + 1) % 8] == 1) for i in range(8)) * skel


def stroke_widths(mask: np.ndarray, skel: np.ndarray) -> np.ndarray:
    """Ink width at every skeleton pixel: twice its distance to the nearest edge."""
    p = np.pad(mask, 1)
    edge = mask & ~(p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:])
    e = np.argwhere(edge).astype(float)
    s = np.argwhere(skel).astype(float)
    out = np.empty(len(s))
    for i in range(0, len(s), 500):
        d = np.hypot(s[i:i + 500, None, 0] - e[None, :, 0], s[i:i + 500, None, 1] - e[None, :, 1])
        out[i:i + 500] = d.min(axis=1)
    return 2 * out + 1  # edge pixel centres sit half a pixel inside the ink


# ---------------------------------------------------------------------------
# Skeleton -> graph of branches and nodes
# ---------------------------------------------------------------------------

def _dilate(mask: np.ndarray) -> np.ndarray:
    return sum(_ring(mask.astype(np.uint8))) + mask > 0


def _order_path(pixels: np.ndarray) -> np.ndarray:
    """Order the pixels of one thin branch end to end. Returns (N, 2) x, y floats."""
    index = {(int(y), int(x)): i for i, (y, x) in enumerate(pixels)}

    def bfs(start: int) -> np.ndarray:
        dist = np.full(len(pixels), -1)
        dist[start] = 0
        queue = collections.deque([start])
        while queue:
            i = queue.popleft()
            y, x = pixels[i]
            for dy, dx in NEIGHBOURS_8:
                j = index.get((int(y + dy), int(x + dx)))
                if j is not None and dist[j] < 0:
                    dist[j] = dist[i] + 1
                    queue.append(j)
        return dist

    far = int(np.argmax(bfs(0)))
    dist = bfs(far)
    # Thinning leaves the odd two-pixel step; average each distance level.
    return np.array([pixels[dist == d].mean(axis=0)[::-1] for d in range(dist.max() + 1)])


def path_length(points: np.ndarray) -> float:
    return float(np.hypot(*np.diff(points, axis=0).T).sum()) if len(points) > 1 else 0.0


class Graph:
    """Branches (ordered point lists) and the nodes their ends attach to."""

    def __init__(self, skel: np.ndarray, width: float):
        junction = crossing_number(skel) >= 3
        node_labels, node_sizes = label(junction, NEIGHBOURS_8)
        branch_labels, branch_sizes = label(skel & ~_dilate(junction), NEIGHBOURS_8)

        self.branches: Dict[int, np.ndarray] = {}
        self.ends: Dict[Tuple[int, int], Optional[int]] = {}  # (branch, 0 or 1) -> node or None
        for b in range(1, len(branch_sizes) + 1):
            pts = _order_path(np.argwhere(branch_labels == b))
            self.branches[b] = pts
            for end, (x, y) in enumerate((pts[0], pts[-1])):
                yy, xx = int(round(y)), int(round(x))
                window = node_labels[max(yy - 3, 0):yy + 4, max(xx - 3, 0):xx + 4]
                found = window[window > 0]
                self.ends[(b, end)] = int(found[0]) if len(found) else None

        # Union-find over junction clusters, so a crossing that thinning split
        # into two T-junctions with a short bridge becomes one node again.
        parent = list(range(len(node_sizes) + 1))

        def find(i: int) -> int:
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i

        for b, pts in list(self.branches.items()):
            n0, n1 = self.ends[(b, 0)], self.ends[(b, 1)]
            if n0 and n1 and find(n0) != find(n1) and path_length(pts) < 0.9 * width:
                parent[find(n0)] = find(n1)
                self._drop(b)
        # Short side shoots off the skeleton are noise, not pen strokes.
        for b, pts in list(self.branches.items()):
            free = [self.ends[(b, e)] is None for e in (0, 1)]
            if any(free) and not all(free) and path_length(pts) < 1.0 * width:
                self._drop(b)

        self.ends = {k: (find(v) if v else None) for k, v in self.ends.items()}
        self.node_xy: Dict[int, np.ndarray] = {}
        for n in set(v for v in self.ends.values() if v):
            members = [i for i in range(1, len(node_sizes) + 1) if find(i) == n]
            self.node_xy[n] = np.argwhere(np.isin(node_labels, members)).mean(axis=0)[::-1]

    def _drop(self, b: int) -> None:
        del self.branches[b]
        del self.ends[(b, 0)]
        del self.ends[(b, 1)]

    def outward(self, b: int, end: int, reach: float) -> np.ndarray:
        """Unit direction a branch leaves its node in, judged `reach` px along it."""
        pts = self.branches[b] if end == 0 else self.branches[b][::-1]
        k = min(len(pts) - 1, max(2, int(round(reach))))
        d = pts[k] - self.node_xy[self.ends[(b, end)]]
        return d / np.hypot(*d)

    def pair_through_nodes(self, width: float) -> Dict[Tuple[int, int], Tuple[int, int]]:
        """
        At each node, join the branch ends that continue each other most
        nearly straight. A crossing gives two pairs; a T leaves one end over.
        """
        partner: Dict[Tuple[int, int], Tuple[int, int]] = {}
        for n in self.node_xy:
            ends = [k for k, v in self.ends.items() if v == n]
            dirs = {k: self.outward(*k, reach=1.5 * width) for k in ends}
            while len(ends) >= 2:
                score, a, b = max((-float(dirs[a] @ dirs[b]), a, b)
                                  for i, a in enumerate(ends) for b in ends[i + 1:])
                if score < 0.5:  # more than 60 degrees off straight: not one stroke
                    break
                partner[a], partner[b] = b, a
                ends = [k for k in ends if k not in (a, b)]
        return partner


# ---------------------------------------------------------------------------
# Graph -> strokes
# ---------------------------------------------------------------------------

def assemble_strokes(graph: Graph, width: float) -> List[dict]:
    """
    Walk branches through their paired ends into continuous pen strokes.

    Thinning bends a skeleton toward its junctions, so each branch is cut
    back a little from a node and the gap bridged straight; smoothing then
    rounds it. Returns dicts with `points`, and `open_ends`: which of the two
    stroke ends stopped at a node (a T-join) rather than in free space.
    """
    partner = graph.pair_through_nodes(width)
    trim = 0.6 * width
    used: set = set()
    strokes: List[dict] = []

    def trimmed(b: int, entry: int) -> np.ndarray:
        pts = graph.branches[b] if entry == 0 else graph.branches[b][::-1]
        steps = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(pts, axis=0).T))])
        lo = trim if graph.ends[(b, entry)] else 0.0
        hi = steps[-1] - (trim if graph.ends[(b, 1 - entry)] else 0.0)
        keep = (steps >= lo) & (steps <= hi)
        return pts[keep] if keep.sum() >= 2 else pts[[len(pts) // 2]]

    def walk(b: int, entry: int) -> dict:
        pts: List[np.ndarray] = []
        start_node = graph.ends[(b, entry)]
        while True:
            used.add(b)
            pts.append(trimmed(b, entry))
            exit_end = (b, 1 - entry)
            if exit_end not in partner or partner[exit_end][0] in used:
                end_node = graph.ends[exit_end]
                closed = exit_end in partner
                break
            b, entry = partner[exit_end]
        points = np.vstack(pts)
        t_ends = []
        if closed:
            points = np.vstack([points, points[:1]])
        else:
            if start_node:
                points = np.vstack([graph.node_xy[start_node], points])
                t_ends.append(0)
            if end_node:
                points = np.vstack([points, graph.node_xy[end_node]])
                t_ends.append(1)
        return {"points": points, "t_ends": t_ends, "closed": closed}

    starts = [k for k in graph.ends if k not in partner]
    for b, entry in starts:
        if b not in used:
            strokes.append(walk(b, entry))
    for b in graph.branches:  # anything left is a closed loop with no loose end
        if b not in used:
            strokes.append(walk(b, 0))
    return strokes


def resample(points: np.ndarray, spacing: float) -> np.ndarray:
    steps = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(points, axis=0).T))])
    n = max(2, int(round(steps[-1] / spacing)) + 1)
    at = np.linspace(0, steps[-1], n)
    return np.stack([np.interp(at, steps, points[:, 0]), np.interp(at, steps, points[:, 1])], axis=1)


def smooth(points: np.ndarray, sigma: float, closed: bool) -> np.ndarray:
    """Gaussian-smooth a polyline sampled at 1 px spacing; open ends stay put."""
    r = int(math.ceil(3 * sigma))
    kernel = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    kernel /= kernel.sum()
    if closed:
        padded = np.vstack([points[-r - 1:-1], points, points[1:r + 1]])
    else:  # reflect through each endpoint, which pins it
        head = 2 * points[0] - points[1:r + 1][::-1]
        tail = 2 * points[-1] - points[-r - 1:-1][::-1]
        if len(head) < r or len(tail) < r:
            return points
        padded = np.vstack([head, points, tail])
    return np.stack([np.convolve(padded[:, i], kernel, mode="valid") for i in (0, 1)], axis=1)


def nearest_on(polyline: np.ndarray, p: np.ndarray) -> Tuple[float, np.ndarray]:
    a, b = polyline[:-1], polyline[1:]
    ab = b - a
    t = np.clip(((p - a) * ab).sum(axis=1) / np.maximum((ab * ab).sum(axis=1), 1e-12), 0, 1)
    q = a + ab * t[:, None]
    d = np.hypot(*(q - p).T)
    i = int(np.argmin(d))
    return float(d[i]), q[i]


def extend_to_tip(points: np.ndarray, end: int, mask: np.ndarray, width: float) -> np.ndarray:
    """
    Lengthen a free stroke end until a round cap there reaches the ink's tip.

    A skeleton stops short of where the pen stopped, by about half the line
    width and more where the marker left a blunt end. March along the end's
    tangent to the last inked pixel, then stop half a width before it.
    """
    pts = points if end == 1 else points[::-1]
    back = pts[max(len(pts) - 1 - int(round(0.6 * width)), 0)]
    direction = pts[-1] - back
    direction = direction / max(float(np.hypot(*direction)), 1e-9)
    inked = 0.0
    for t in np.arange(0.0, 3.0 * width, 0.5):
        x, y = np.round(pts[-1] + t * direction).astype(int)
        if not (0 <= y < mask.shape[0] and 0 <= x < mask.shape[1] and mask[y, x]):
            break
        inked = t
    extra = inked + 0.5 - width / 2
    if extra > 0.5:
        pts = np.vstack([pts, pts[-1] + extra * direction])
    return pts if end == 1 else pts[::-1]


def finish_strokes(strokes: List[dict], mask: np.ndarray, width: float, sigma: float,
                   spacing: float) -> List[dict]:
    """Smooth every stroke, reach its free ends to the ink tips, land each T-join."""
    for s in strokes:
        s["points"] = smooth(resample(s["points"], 1.0), sigma, s["closed"])
        if not s["closed"]:
            for end in (0, 1):
                if end not in s["t_ends"]:
                    s["points"] = extend_to_tip(s["points"], end, mask, width)
    for i, s in enumerate(strokes):
        for end in s["t_ends"]:
            p = s["points"][0 if end == 0 else -1]
            best = min((nearest_on(o["points"], p) for j, o in enumerate(strokes) if j != i),
                       key=lambda hit: hit[0], default=(math.inf, p))
            if best[0] < 1.5 * width:
                s["points"][0 if end == 0 else -1] = best[1]
    for s in strokes:
        s["points"] = resample(s["points"], spacing)
    return strokes


# ---------------------------------------------------------------------------
# Re-stroking (for checking) and SVG out
# ---------------------------------------------------------------------------

def distance_field(polylines: Sequence[np.ndarray], shape: Tuple[int, int], reach: float) -> np.ndarray:
    """Distance from every pixel centre to the nearest polyline, capped at `reach`."""
    field = np.full(shape, reach, float)
    for pts in polylines:
        for a, b in zip(pts[:-1], pts[1:]):
            x0 = max(int(min(a[0], b[0]) - reach), 0)
            x1 = min(int(max(a[0], b[0]) + reach) + 2, shape[1])
            y0 = max(int(min(a[1], b[1]) - reach), 0)
            y1 = min(int(max(a[1], b[1]) + reach) + 2, shape[0])
            if x0 >= x1 or y0 >= y1:
                continue
            ys, xs = np.mgrid[y0:y1, x0:x1]
            ab = b - a
            t = np.clip(((xs - a[0]) * ab[0] + (ys - a[1]) * ab[1]) / max(float(ab @ ab), 1e-12), 0, 1)
            d = np.hypot(xs - (a[0] + t * ab[0]), ys - (a[1] + t * ab[1]))
            field[y0:y1, x0:x1] = np.minimum(field[y0:y1, x0:x1], d)
    return field


def svg_path(points: np.ndarray, closed: bool) -> str:
    """A uniform Catmull-Rom spline through the points, written as cubic beziers."""
    p = points[:-1] if closed else points
    n = len(p)

    def at(i: int) -> np.ndarray:
        return p[i % n] if closed else p[min(max(i, 0), n - 1)]

    d = [f"M {p[0][0]:.2f} {p[0][1]:.2f}"]
    for i in range(n if closed else n - 1):
        c1 = at(i) + (at(i + 1) - at(i - 1)) / 6
        c2 = at(i + 1) - (at(i + 2) - at(i)) / 6
        e = at(i + 1)
        d.append(f"C {c1[0]:.2f} {c1[1]:.2f} {c2[0]:.2f} {c2[1]:.2f} {e[0]:.2f} {e[1]:.2f}")
    return " ".join(d) + (" Z" if closed else "")


def write_svg(path: Path, strokes: List[dict], size: Tuple[int, int], width: float, source: str) -> None:
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f"<!-- Centreline trace of {source}, made by tools/trace_centerline.py.",
        "     Each path is a pen stroke: open, unfilled. Units are photo pixels.",
        f"     stroke-width is the line as drawn ({width:.1f} px); the stamp sets its own. -->",
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size[0]} {size[1]}">',
        f'  <g fill="none" stroke="#000" stroke-width="{width:.1f}" stroke-linecap="round" stroke-linejoin="round">',
    ]
    lines += [f'    <path d="{svg_path(s["points"], s["closed"])}"/>' for s in strokes]
    lines += ["  </g>", "</svg>", ""]
    path.write_text("\n".join(lines))


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("photo", type=Path)
    ap.add_argument("svg", type=Path, help="Where to write the centreline SVG.")
    ap.add_argument("--threshold", type=float, default=0.55,
                    help="Ink is anything darker than this fraction of the paper's brightness.")
    ap.add_argument("--smoothing", type=float, default=0.35,
                    help="Centreline smoothing, as a fraction of the stroke width.")
    ap.add_argument("--check-dir", type=Path,
                    help="Write PNGs comparing the trace with the photo into this directory.")
    args = ap.parse_args()

    mask, origin = ink_mask(load_gray(args.photo), args.threshold, pad=30)
    skel = thin(mask)
    widths = stroke_widths(mask, skel)
    width = float(np.median(widths))
    graph = Graph(skel, width)
    strokes = finish_strokes(assemble_strokes(graph, width), mask, width,
                             sigma=args.smoothing * width, spacing=width / 3)
    size = (mask.shape[1], mask.shape[0])
    write_svg(args.svg, strokes, size, width, args.photo.name)

    lines = [s["points"] for s in strokes]
    redrawn = distance_field(lines, mask.shape, width) <= width / 2
    overlap = (redrawn & mask).sum() / (redrawn | mask).sum()
    print(f"mark        {size[0] - 60} x {size[1] - 60} px at photo offset {origin}")
    print(f"line width  median {width:.1f} px, middle 80% of the line {np.percentile(widths, 10):.1f}"
          f" to {np.percentile(widths, 90):.1f} px")
    print(f"strokes     {len(strokes)}: " + ", ".join(
        f"{path_length(s['points']):.0f} px{' (closed)' if s['closed'] else ''}" for s in strokes))
    print(f"joins       {len(graph.node_xy)} crossings or T-joins")
    print(f"fidelity    redrawn at the measured width it overlaps the ink {overlap:.1%}")
    print(f"wrote       {args.svg}")

    if args.check_dir:
        args.check_dir.mkdir(parents=True, exist_ok=True)
        stem = args.svg.stem
        # Photo ink in grey, the redrawn line's extra in blue, missed ink in red, centreline in black.
        rgb = np.full(mask.shape + (3,), 255, np.uint8)
        rgb[mask & redrawn] = (185, 185, 185)
        rgb[redrawn & ~mask] = (70, 130, 230)
        rgb[mask & ~redrawn] = (230, 80, 70)
        rgb[distance_field(lines, mask.shape, 3.0) <= 1.2] = (0, 0, 0)
        write_png(args.check_dir / f"{stem}_trace_check.png", rgb)
        tiles = [np.where(distance_field(lines, mask.shape, width * f) <= width * f / 2, 30, 245)
                 for f in (0.6, 1.0, 1.6)]
        write_png(args.check_dir / f"{stem}_line_widths.png", np.hstack(tiles).astype(np.uint8))
        print(f"wrote       check images in {args.check_dir}")


if __name__ == "__main__":
    main()
