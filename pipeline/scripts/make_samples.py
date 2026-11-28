"""Generates the three sample pieces that ship with the repository.

These are original, procedurally generated designs so the pipeline and storefront have
something real to work with. Replace them with your own items whenever you like.

Run from the pipeline folder:  uv run python scripts/make_samples.py
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import trimesh

ITEMS = Path(__file__).resolve().parents[2] / "catalog" / "items"


def ring(sides: int, radius: float, z: float, twist: float = 0.0) -> np.ndarray:
    angles = np.linspace(0.0, 2.0 * np.pi, sides, endpoint=False) + twist
    return np.column_stack([radius * np.cos(angles), radius * np.sin(angles), np.full(sides, z)])


def loft(rings: list[np.ndarray]) -> trimesh.Trimesh:
    """A closed solid through a stack of same-sized rings, capped at both ends."""
    sides = len(rings[0])
    vertices = np.vstack(rings)
    faces = []
    for level in range(len(rings) - 1):
        a, b = level * sides, (level + 1) * sides
        for i in range(sides):
            j = (i + 1) % sides
            faces += [[a + i, a + j, b + j], [a + i, b + j, b + i]]
    bottom = len(vertices)
    top = bottom + 1
    vertices = np.vstack([vertices, rings[0].mean(axis=0), rings[-1].mean(axis=0)])
    last = (len(rings) - 1) * sides
    for i in range(sides):
        j = (i + 1) % sides
        faces += [[bottom, j, i], [top, last + i, last + j]]
    mesh = trimesh.Trimesh(vertices=vertices, faces=np.array(faces), process=True)
    mesh.fix_normals()
    return mesh


def subtract(solid: trimesh.Trimesh, *cuts: trimesh.Trimesh) -> trimesh.Trimesh:
    result = trimesh.boolean.difference([solid, *cuts], engine="manifold")
    assert result.is_watertight, "sample mesh is not watertight"
    return result


def facet_vase() -> trimesh.Trimesh:
    """An eight-sided vase whose facets turn slowly as it rises."""
    height, sides, levels, wall, floor = 160.0, 8, 48, 2.4, 3.0

    def radius(t: float) -> float:
        return 27.0 + 15.0 * np.sin(np.pi * (0.12 + 0.78 * t)) ** 2 - 6.0 * t

    def twist(t: float) -> float:
        return np.radians(50.0) * t

    outer = loft([ring(sides, radius(t), t * height, twist(t)) for t in np.linspace(0, 1, levels)])
    inner_levels = np.linspace(floor / height, 1.02, levels)
    inner = loft([ring(sides, radius(t) - wall, t * height, twist(t)) for t in inner_levels])
    return subtract(outer, inner)


def contour_coaster() -> trimesh.Trimesh:
    """A round coaster with concentric contour lines, like a small topographic map."""
    disc = trimesh.creation.cylinder(radius=50.0, height=5.0, sections=160)
    disc.apply_translation([0, 0, 2.5])
    grooves = []
    for r in (12.0, 21.0, 30.0, 39.0):
        groove = trimesh.creation.annulus(r_min=r, r_max=r + 2.2, height=2.4, sections=160)
        groove.apply_translation([0, 0, 5.0])
        grooves.append(groove)
    return subtract(disc, *grooves)


def hex_tray() -> trimesh.Trimesh:
    """A shallow six-sided catch-all with gently flared walls."""
    height, wall, floor = 24.0, 3.0, 3.0
    outer = loft([ring(6, 68.0, 0.0), ring(6, 76.0, height)])
    slope = (76.0 - 68.0) / height
    inner = loft(
        [ring(6, 68.0 + slope * floor - wall, floor), ring(6, 76.0 + slope - wall, height + 1.0)]
    )
    return subtract(outer, inner)


def main() -> None:
    for item_id, make in (
        ("facet-vase", facet_vase),
        ("contour-coaster", contour_coaster),
        ("hex-tray", hex_tray),
    ):
        mesh = make()
        path = ITEMS / item_id / "source" / f"{item_id}.3mf"
        path.parent.mkdir(parents=True, exist_ok=True)
        mesh.export(path)
        x, y, z = mesh.extents
        print(f"{item_id}: {len(mesh.faces)} triangles, {x:.0f} x {y:.0f} x {z:.0f} mm -> {path}")


if __name__ == "__main__":
    main()
