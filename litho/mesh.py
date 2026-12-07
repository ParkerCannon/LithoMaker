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
from .mapping import (
    direction_grid,
    dome_rims,
    panel_thickness,
    sphere_rims,
    thickness_map,
)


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


def _radial_ring(radii: np.ndarray, z: float) -> np.ndarray:
    """Ring whose radius varies with phi."""
    radii = np.asarray(radii, dtype=np.float64)
    n_phi = radii.shape[0]
    phi = 2.0 * math.pi * np.arange(n_phi, dtype=np.float64) / n_phi
    return np.stack(
        [radii * np.cos(phi), radii * np.sin(phi), np.full(n_phi, z)], axis=1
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
    thickness = thickness_map(tt, dirs, settings, image_map, *sphere_rims(settings))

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


def _build_sphere(settings: Settings, image_map: ImageMap) -> Mesh:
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
# Dome body
# --------------------------------------------------------------------------
def _smoothstep(edge0: float, edge1: float, value: np.ndarray) -> np.ndarray:
    if edge1 <= edge0 + 1e-12:
        return (value > edge0).astype(np.float64)
    t = np.clip((value - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _build_dome(settings: Settings, image_map: ImageMap) -> Mesh:
    rb = settings.outer_radius
    h = settings.dome_height
    max_t = settings.max_thickness
    n_phi, n_theta = settings.dome_counts()

    top_out = settings.top_hole / 2.0 + settings.collar_wall
    top_in = settings.top_hole / 2.0
    bottom_out = settings.bottom_hole / 2.0 + settings.collar_wall
    bottom_in = settings.bottom_hole / 2.0

    theta_o_top = math.asin(min(0.999999, top_out / rb))
    theta_i_top = math.asin(min(0.999999, (top_in + max_t) / rb))
    theta_base = math.acos(min(0.999999, settings.base_thickness / h))
    theta_base = max(theta_base, theta_i_top + 1e-3)
    z_base = h * math.cos(theta_base)
    z_top = h * math.cos(theta_o_top) + settings.top_collar

    blend_mm = settings.base_thickness + max(
        1.5, math.radians(settings.hole_margin) * rb
    )

    def profile(theta: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        tt = theta[:, None]
        pp = (2.0 * math.pi * np.arange(n_phi) / n_phi)[None, :]
        dirs = direction_grid(tt, pp)
        t = thickness_map(tt, dirs, settings, image_map, *dome_rims(settings))
        z = h * np.cos(theta)
        # A solid band above the base plate keeps the foot strong and planar.
        w = (1.0 - _smoothstep(settings.base_thickness, blend_mm, z))[:, None]
        t = t * (1.0 - w) + max_t * w
        r = (rb * np.sin(theta))[:, None] + np.zeros_like(t)
        if settings.relief_side == "outer":
            r_out = r - max_t + t
            r_in = r - max_t
        else:
            r_out = r
            r_in = r - t
        return r_out, r_in, t

    theta_o = np.linspace(theta_o_top, math.pi / 2.0, n_theta + 1)
    r_out_o, _, _ = profile(theta_o)
    z_o = h * np.cos(theta_o)

    theta_i = np.linspace(theta_i_top, theta_base, n_theta + 1)
    _, r_in_i, _ = profile(theta_i)
    z_i = h * np.cos(theta_i)

    rings: list[np.ndarray] = []

    def add_ring(arr: np.ndarray) -> np.ndarray:
        rings.append(arr)
        return np.arange(
            sum(r.shape[0] for r in rings[:-1]),
            sum(r.shape[0] for r in rings),
            dtype=np.int32,
        )

    faces: list[np.ndarray] = []

    rim_out = add_ring(_ring(top_out, z_top, n_phi))
    outer_ids = [rim_out]
    for k in range(len(theta_o)):
        outer_ids.append(add_ring(_radial_ring(r_out_o[k], float(z_o[k]))))
    for a, b in zip(outer_ids[:-1], outer_ids[1:]):
        faces.append(_tube_faces(a, b, n_phi, False))

    rim_in = add_ring(_ring(top_in, z_top, n_phi))
    inner_ids = [rim_in]
    for k in range(len(theta_i)):
        inner_ids.append(add_ring(_radial_ring(r_in_i[k], float(z_i[k]))))
    for a, b in zip(inner_ids[:-1], inner_ids[1:]):
        faces.append(_tube_faces(a, b, n_phi, True))

    faces.append(_annulus_faces(rim_out, rim_in, n_phi, True))

    outer_bottom = outer_ids[-1]
    inner_base = inner_ids[-1]
    hole_top = add_ring(_ring(bottom_in, z_base, n_phi))
    faces.append(_annulus_faces(inner_base, hole_top, n_phi, True))

    if settings.bottom_collar > 0:
        base_inner = add_ring(_ring(bottom_out, 0.0, n_phi))
        boss_bottom = add_ring(_ring(bottom_out, -settings.bottom_collar, n_phi))
        hole_bottom = add_ring(_ring(bottom_in, -settings.bottom_collar, n_phi))
        faces.append(_annulus_faces(outer_bottom, base_inner, n_phi, False))
        faces.append(_tube_faces(base_inner, boss_bottom, n_phi, False))
        faces.append(_annulus_faces(boss_bottom, hole_bottom, n_phi, False))
        faces.append(_tube_faces(hole_bottom, hole_top, n_phi, False))
    else:
        hole_bottom = add_ring(_ring(bottom_in, 0.0, n_phi))
        faces.append(_annulus_faces(outer_bottom, hole_bottom, n_phi, False))
        faces.append(_tube_faces(hole_bottom, hole_top, n_phi, False))

    positions = np.concatenate(rings, axis=0)
    mesh = Mesh(positions=positions, faces=np.concatenate(faces, axis=0))
    if mesh.volume() < 0:
        mesh.faces = mesh.faces[:, ::-1]
    return mesh


# --------------------------------------------------------------------------
# Flat / curved plaque body
# --------------------------------------------------------------------------
def _push_quad(
    faces: list[np.ndarray],
    ring: list[int],
    positions: np.ndarray,
    outward: np.ndarray,
) -> None:
    a, b, c, d = ring
    normal = np.cross(positions[b] - positions[a], positions[c] - positions[a])
    if float(np.dot(normal, outward)) >= 0.0:
        faces.append(np.array([[a, b, c], [a, c, d]], dtype=np.int32))
    else:
        faces.append(np.array([[a, c, b], [a, d, c]], dtype=np.int32))


def _build_panel(settings: Settings, image_map: ImageMap) -> Mesh:
    width = settings.panel_width
    total_h = settings.panel_total_height
    n_u, n_z = settings.panel_counts()

    u = np.linspace(0.0, 1.0, n_u + 1)
    z = np.linspace(0.0, total_h, n_z + 1)
    uu, zz = np.meshgrid(u, z, indexing="xy")

    curve = settings.curve_depth if settings.body == "curved" else 0.0
    if curve > 1e-6:
        radius = (width * width / 4.0 + curve * curve) / (2.0 * curve)
        half_angle = math.asin(min(0.999999, width / (2.0 * radius)))
        angles = (uu - 0.5) * 2.0 * half_angle
        px = radius * np.sin(angles)
        py = radius - radius * np.cos(angles)
        nx = np.sin(angles)
        ny = -np.cos(angles)
    else:
        px = (uu - 0.5) * width
        py = np.zeros_like(uu)
        nx = np.zeros_like(uu)
        ny = -np.ones_like(uu)

    if settings.base_height > 0.0:
        flare = settings.foot_depth * np.clip(1.0 - zz / settings.base_height, 0.0, 1.0) ** 2
    else:
        flare = np.zeros_like(zz)

    thickness = panel_thickness(px, zz, settings, image_map)
    if settings.relief_side == "outer":
        t_front = thickness
        t_back = np.zeros_like(thickness)
    else:
        t_front = np.full_like(thickness, settings.max_thickness)
        t_back = settings.max_thickness - thickness

    front = np.stack(
        [px + nx * t_front, py + ny * t_front, zz],
        axis=-1,
    )
    back = np.stack(
        [px - nx * (flare + t_back), py - ny * (flare + t_back), zz],
        axis=-1,
    )

    front_count = front.reshape(-1, 3).shape[0]
    positions = np.concatenate([front.reshape(-1, 3), back.reshape(-1, 3)], axis=0)
    faces: list[np.ndarray] = []

    def fi(i: int, j: int) -> int:
        return i * (n_u + 1) + j

    def bi(i: int, j: int) -> int:
        return front_count + i * (n_u + 1) + j

    for i in range(n_z):
        for j in range(n_u):
            outward = np.array([nx[i, j], ny[i, j], 0.0])
            _push_quad(
                faces,
                [fi(i, j), fi(i, j + 1), fi(i + 1, j + 1), fi(i + 1, j)],
                positions,
                outward,
            )
            _push_quad(
                faces,
                [bi(i, j), bi(i + 1, j), bi(i + 1, j + 1), bi(i, j + 1)],
                positions,
                -outward,
            )

    for j in range(n_u):
        _push_quad(
            faces,
            [fi(0, j), bi(0, j), bi(0, j + 1), fi(0, j + 1)],
            positions,
            np.array([0.0, 0.0, -1.0]),
        )
        _push_quad(
            faces,
            [fi(n_z, j), fi(n_z, j + 1), bi(n_z, j + 1), bi(n_z, j)],
            positions,
            np.array([0.0, 0.0, 1.0]),
        )

    left_out = -np.array(
        [px[0, 1] - px[0, 0], py[0, 1] - py[0, 0], 0.0]
    )
    right_out = np.array(
        [px[0, n_u] - px[0, n_u - 1], py[0, n_u] - py[0, n_u - 1], 0.0]
    )
    for i in range(n_z):
        _push_quad(
            faces,
            [fi(i, 0), fi(i + 1, 0), bi(i + 1, 0), bi(i, 0)],
            positions,
            left_out,
        )
        _push_quad(
            faces,
            [fi(i, n_u), bi(i, n_u), bi(i + 1, n_u), fi(i + 1, n_u)],
            positions,
            right_out,
        )

    mesh = Mesh(positions=positions, faces=np.concatenate(faces, axis=0))
    if mesh.volume() < 0:
        mesh.faces = mesh.faces[:, ::-1]
    return mesh


def build_mesh(settings: Settings, image_map: ImageMap) -> Mesh:
    """Dispatch to the mesh builder for the selected body."""
    if settings.body == "dome":
        return _build_dome(settings, image_map)
    if settings.is_panel:
        return _build_panel(settings, image_map)
    return _build_sphere(settings, image_map)


def empty_image_map() -> ImageMap:
    return ImageMap(gray=np.zeros((8, 8), np.float32), alpha=np.zeros((8, 8), np.float32))


def mesh_counts(settings: Settings) -> dict:
    """Triangle/vertex counts without building geometry (fast for the stats panel)."""
    if settings.body == "dome":
        n_phi, n_theta = settings.dome_counts()
        has_collar = settings.bottom_collar > 0
        triangles = 4 * n_phi * (n_theta + (4 if has_collar else 3))
        vertices = n_phi * (2 * n_theta + (8 if has_collar else 6))
        return {"vertices": vertices, "triangles": triangles}
    if settings.is_panel:
        n_u, n_z = settings.panel_counts()
        triangles = 4 * n_u * n_z + 4 * n_u + 4 * n_z
        vertices = 2 * (n_u + 1) * (n_z + 1)
        return {"vertices": vertices, "triangles": triangles}
    n_phi, n_theta = settings.ring_counts()
    triangles = 4 * n_phi * (n_theta + 3)
    vertices = n_phi * (2 * n_theta + 6)
    return {"vertices": vertices, "triangles": triangles}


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
