"""
Export utilities — write cadquery solids, or plain triangle meshes, to STL.
"""

from __future__ import annotations

import os
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Union

import cadquery as cq
import numpy as np


@dataclass
class TriMesh:
    """
    A triangle mesh a stage can return instead of a cadquery solid.

    Some geometry is a function sampled on a grid (a relief from a simulation,
    a heightmap) and has thousands of facets; building that as a B-rep is
    hopeless, so it goes straight to STL. `vertices` is (n, 3) float, `faces`
    is (m, 3) int with outward-facing counter-clockwise winding.
    """
    vertices: np.ndarray
    faces: np.ndarray

    def signed_volume(self) -> float:
        a, b, c = (self.vertices[self.faces[:, i]] for i in range(3))
        return float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum() / 6.0)


def _write_binary_stl(mesh: TriMesh, filepath: Path) -> None:
    v = np.asarray(mesh.vertices, dtype=np.float32)
    f = np.asarray(mesh.faces, dtype=np.int64)
    tri = v[f]                                   # (m, 3, 3)
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    length = np.linalg.norm(n, axis=1, keepdims=True)
    n = np.divide(n, length, out=np.zeros_like(n), where=length > 0)
    record = np.zeros(len(f), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("attr", "<u2")])
    record["n"] = n
    record["v"] = tri
    with open(filepath, "wb") as fh:
        fh.write(b"text2cad".ljust(80, b"\0"))
        fh.write(struct.pack("<I", len(f)))
        fh.write(record.tobytes())


def to_stl(
    body: Union[cq.Workplane, TriMesh],
    name: str,
    output_dir: Union[str, Path],
    tolerance: float = 0.01,
    angular_tolerance: float = 0.1,
) -> Path:
    """
    Export a cadquery solid or a TriMesh to an STL file.

    output_dir is required — it previously defaulted to a repo-root `output/`
    that does not exist, so a caller that forgot it would silently create a
    stray directory instead of writing next to its project.

    Returns the path to the written file.
    """
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    if not name.endswith(".stl"):
        name += ".stl"

    filepath = out / name
    if isinstance(body, TriMesh):
        _write_binary_stl(body, filepath)
    else:
        cq.exporters.export(
            body,
            str(filepath),
            exportType="STL",
            tolerance=tolerance,
            angularTolerance=angular_tolerance,
        )
    print(f"Exported: {filepath}  ({os.path.getsize(filepath) / 1024:.1f} KB)")
    return filepath
