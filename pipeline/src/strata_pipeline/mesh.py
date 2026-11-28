"""Loading and measuring source meshes."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import trimesh

from .schema import Vec3

_TO_MM = {
    "micron": 0.001,
    "millimeter": 1.0,
    "centimeter": 10.0,
    "meter": 1000.0,
    "inch": 25.4,
    "foot": 304.8,
}


@dataclass(frozen=True)
class MeshStats:
    triangles: int
    bodies: int
    watertight: bool
    volume_cm3: float
    area_cm2: float
    dimensions_mm: tuple[float, float, float]


def load_mesh_mm(path: Path) -> trimesh.Trimesh:
    """Load a 3MF/STL as a single mesh in millimetres, in print orientation (Z up)."""
    loaded = trimesh.load(path)
    units = getattr(loaded, "units", None)
    if isinstance(loaded, trimesh.Scene):
        if not loaded.geometry:
            raise ValueError("the file contains no geometry")
        mesh = loaded.to_mesh()
    else:
        mesh = loaded
    if not isinstance(mesh, trimesh.Trimesh) or len(mesh.faces) == 0:
        raise ValueError("the file contains no triangles")
    if units and units not in _TO_MM:
        raise ValueError(f"unsupported unit '{units}'")
    factor = _TO_MM.get(units or "millimeter", 1.0)
    if factor != 1.0:
        mesh.apply_scale(factor)
    mesh.merge_vertices()
    return mesh


def measure(mesh: trimesh.Trimesh) -> MeshStats:
    extents = mesh.extents
    return MeshStats(
        triangles=len(mesh.faces),
        bodies=int(mesh.body_count),
        watertight=bool(mesh.is_watertight),
        volume_cm3=round(float(abs(mesh.volume)) / 1000.0, 3),
        area_cm2=round(float(mesh.area) / 100.0, 3),
        dimensions_mm=tuple(round(float(v), 2) for v in extents),
    )


def fits_build_volume(dimensions_mm: tuple[float, float, float], volume: Vec3) -> bool:
    """True if the piece fits the bed as designed or turned 90 degrees about Z."""
    x, y, z = dimensions_mm
    footprint = sorted((x, y))
    bed = sorted((volume.x, volume.y))
    return footprint[0] <= bed[0] and footprint[1] <= bed[1] and z <= volume.z


def scaled(mesh: trimesh.Trimesh, scale: float) -> trimesh.Trimesh:
    copy = mesh.copy()
    if scale != 1.0:
        copy.apply_scale(scale)
    # Sit on the bed, centred on the origin in X/Y.
    bounds = copy.bounds
    centre = (bounds[0] + bounds[1]) / 2.0
    copy.apply_translation(np.array([-centre[0], -centre[1], -bounds[0][2]]))
    return copy
