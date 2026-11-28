"""Storefront display assets: a compact GLB and a thumbnail."""

from __future__ import annotations

import hashlib
import shutil
import subprocess
from pathlib import Path

import numpy as np
import trimesh

RENDER_DIR = Path(__file__).resolve().parents[2] / "render"

# Print orientation is Z-up in millimetres; glTF is Y-up in metres.
_Z_UP_MM_TO_Y_UP_M = np.array(
    [
        [0.001, 0.0, 0.0, 0.0],
        [0.0, 0.0, 0.001, 0.0],
        [0.0, -0.001, 0.0, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]
)


class DisplayError(RuntimeError):
    pass


def node_tools_available() -> bool:
    return shutil.which("node") is not None and (RENDER_DIR / "node_modules").is_dir()


def short_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:10]


def build_glb(mesh_mm: trimesh.Trimesh, out: Path, max_triangles: int) -> int:
    """Write a neutral-coloured GLB (metres, Y-up, sitting on y=0). Returns the triangle count."""
    mesh = mesh_mm.copy()
    if len(mesh.faces) > max_triangles:
        mesh = mesh.simplify_quadric_decimation(face_count=max_triangles)
    mesh.apply_transform(_Z_UP_MM_TO_Y_UP_M)
    # Keep hard edges crisp while smoothing gentle curvature.
    mesh = trimesh.graph.smooth_shade(mesh, angle=np.radians(32))
    mesh.visual = trimesh.visual.TextureVisuals(
        material=trimesh.visual.material.PBRMaterial(
            name="print",
            baseColorFactor=[236, 232, 225, 255],
            metallicFactor=0.0,
            roughnessFactor=0.72,
        )
    )
    _ = mesh.vertex_normals  # computed so they are written to the file
    out.parent.mkdir(parents=True, exist_ok=True)
    scene = trimesh.Scene()
    scene.add_geometry(mesh, node_name="piece", geom_name="piece")
    out.write_bytes(scene.export(file_type="glb", include_normals=True))
    return len(mesh.faces)


def _run_node(args: list[str], what: str) -> None:
    try:
        result = subprocess.run(
            args, cwd=RENDER_DIR, capture_output=True, text=True, timeout=300, check=False
        )
    except subprocess.TimeoutExpired as error:
        raise DisplayError(f"{what} timed out") from error
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip().splitlines()[-4:]
        raise DisplayError(f"{what} failed: " + " | ".join(detail))


def compress_glb(source: Path, out: Path) -> None:
    """Meshopt-compress a GLB with gltf-transform."""
    cli = RENDER_DIR / "node_modules" / ".bin" / "gltf-transform"
    _run_node([str(cli), "meshopt", str(source), str(out), "--level", "medium"], "GLB compression")


def render_thumbnail(glb: Path, out: Path, colour_hex: str) -> None:
    _run_node(
        ["node", "thumbnail.mjs", str(glb), str(out), "--colour", colour_hex],
        "thumbnail rendering",
    )
