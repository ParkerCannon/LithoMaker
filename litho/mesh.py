"""Watertight mesh construction for the ornament shell.

The shell is built as two open tubes (outer and inner surfaces) joined by a
flat annulus at the top rim and another at the flat bottom base ring.
Both tubes share the same angular sampling so every edge is used exactly twice.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .config import Settings
from .imaging import ImageMap
from .mapping import direction_grid, thickness_map


@dataclass
class Mesh:
    positions: np.ndarray  # float64 (n, 3)
    faces: np.ndarray  # int32 (m, 3)

    @property
    def triangle_count(self) -> int:
        return int(self.faces.shape[0])

    @property
    def vertex_count(self) -> int:
        return int(self.positions.shape[0])

    def volume(self) -> float:
        v = self.positions
        a = v[self.faces[:, 0]]
        b = v[self.faces[:, 1]]
        c = v[self.faces[:, 2]]
        return float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum() / 6.0)


def _ring(radius: float, z: float, n_phi: int) -> np.ndarray:
    phi = 2.0 * math.pi * np.arange(n_phi, dtype=np.float64) / n_phi
    return np.stack(
        [radius * np.cos(phi), radius * np.sin(phi), np.full(n_phi, z)], axis=1
    )


def _sphere_rows(
    theta_lo: float,
    theta_hi: float,
    n_theta: int,
    n_phi: int,
    settings: Settings,
    image_map: ImageMap,
    inner: bool,
) -> np.ndarray:
    """One family of sphere rings (shape n_theta+1, n_phi, 3)."""
    theta = np.linspace(theta_lo, theta_hi, n_theta + 1)
    phi = 2.0 * math.pi * np.arange(n_phi, dtype=np.float64) / n_phi
    tt = theta[:, None]
    pp = phi[None, :]
    dirs = direction_grid(tt, pp)
    thickness = thickness_map(tt, dirs, settings, image_map)

    if inner:
        radii = (
            np.full_like(thickness, settings.inner_radius)
            if settings.relief_side == "outer"
            else settings.outer_radius - thickness
        )
    else:
        radii = (
            settings.inner_radius + thickness
            if settings.relief_side == "outer"
            else np.full_like(thickness, settings.outer_radius)
        )

    return dirs * radii[..., None]


def _tube_faces(a: np.ndarray, b: np.ndarray, n_phi: int, reverse: bool) -> np.ndarray:
    j = np.arange(n_phi)
    j2 = (j + 1) % n_phi
    if reverse:
        f1 = np.stack([a[j], b[j2], b[j]], axis=1)
        f2 = np.stack([a[j], a[j2], b[j2]], axis=1)
    else:
        f1 = np.stack([a[j], b[j], b[j2]], axis=1)
        f2 = np.stack([a[j], b[j2], a[j2]], axis=1)
    return np.concatenate([f1, f2], axis=0)


def _annulus_faces(
    outer: np.ndarray, inner: np.ndarray, n_phi: int, top: bool
) -> np.ndarray:
    j = np.arange(n_phi)
    j2 = (j + 1) % n_phi
    if top:
        f1 = np.stack([outer[j], outer[j2], inner[j2]], axis=1)
        f2 = np.stack([outer[j], inner[j2], inner[j]], axis=1)
    else:
        f1 = np.stack([outer[j], inner[j], inner[j2]], axis=1)
        f2 = np.stack([outer[j], inner[j2], outer[j2]], axis=1)
    return np.concatenate([f1, f2], axis=0)


def build_mesh(settings: Settings, image_map: ImageMap) -> Mesh:
    ro = settings.outer_radius
    ri = settings.inner_radius
    n_phi, n_theta = settings.ring_counts()

    top_in = settings.top_hole / 2.0
    bot_in = settings.bottom_hole / 2.0
    top_out = top_in + settings.collar_wall
    bot_out = bot_in + settings.collar_wall

    theta_o_top = math.asin(min(0.999999, top_out / ro))
    theta_o_bot = math.pi - math.asin(min(0.999999, bot_out / ro))
    theta_i_top = math.asin(min(0.999999, top_in / ri))
    theta_i_bot = math.pi - math.asin(min(0.999999, bot_in / ri))

    z_o_top = math.sqrt(max(0.0, ro * ro - top_out * top_out))
    z_o_bot = -math.sqrt(max(0.0, ro * ro - bot_out * bot_out))
    z_i_top = math.sqrt(max(0.0, ri * ri - top_in * top_in))
    z_i_bot = -math.sqrt(max(0.0, ri * ri - bot_in * bot_in))

    z_top = ro + settings.top_collar
    z_bottom = -(ro + settings.bottom_collar)

    outer_rows = _sphere_rows(
        theta_o_top, theta_o_bot, n_theta, n_phi, settings, image_map, inner=False
    )
    inner_rows = _sphere_rows(
        theta_i_top, theta_i_bot, n_theta, n_phi, settings, image_map, inner=True
    )

    outer_rings = [
        _ring(top_out, z_top, n_phi),
        *outer_rows,
        _ring(bot_out, z_bottom, n_phi),
    ]
    inner_rings = [
        _ring(top_in, z_top, n_phi),
        *inner_rows,
        _ring(bot_in, z_bottom, n_phi),
    ]

    rings = outer_rings + inner_rings
    positions = np.concatenate(rings, axis=0)

    index_rings = []
    offset = 0
    for ring in rings:
        index_rings.append(np.arange(offset, offset + ring.shape[0], dtype=np.int32))
        offset += ring.shape[0]

    faces = []
    n_outer = len(outer_rings)
    n_inner = len(inner_rings)
    for i in range(n_outer - 1):
        faces.append(_tube_faces(index_rings[i], index_rings[i + 1], n_phi, False))
    for i in range(n_inner - 1):
        idx = n_outer + i
        faces.append(_tube_faces(index_rings[idx], index_rings[idx + 1], n_phi, True))
    faces.append(_annulus_faces(index_rings[0], index_rings[n_outer], n_phi, top=True))
    faces.append(
        _annulus_faces(
            index_rings[n_outer - 1],
            index_rings[n_outer + n_inner - 1],
            n_phi,
            top=False,
        )
    )

    return Mesh(positions=positions, faces=np.concatenate(faces, axis=0))


# --------------------------------------------------------------------------
# Diagnostics (used by tests and the API)
# --------------------------------------------------------------------------
def mesh_report(mesh: Mesh, weld_decimals: int = 5) -> dict:
    welded = np.round(mesh.positions, weld_decimals)
    _, inverse = np.unique(welded, axis=0, return_inverse=True)
    tri = inverse[mesh.faces]
    edges = np.concatenate(
        [
            tri[:, [0, 1]],
            tri[:, [1, 2]],
            tri[:, [2, 0]],
        ],
        axis=0,
    )
    edges = np.sort(edges, axis=1)
    _, counts = np.unique(edges, axis=0, return_counts=True)
    return {
        "vertices": mesh.vertex_count,
        "triangles": mesh.triangle_count,
        "open_edges": int(np.count_nonzero(counts == 1)),
        "nonmanifold_edges": int(np.count_nonzero(counts > 2)),
        "volume_mm3": round(mesh.volume(), 3),
    }
