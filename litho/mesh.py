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


def _revolution_stand_radii(
    settings: Settings, integrated: bool
) -> tuple[float, float, float, float]:
    """Return (hole, socket, top, bottom) radii for a round stand.

    ``socket`` is the locating recess that catches the ornament collar.  An
    integrated stand has no recess, so ``socket`` equals ``top``.
    """
    hole = settings.bottom_hole / 2.0
    collar = hole + settings.collar_wall
    if integrated:
        contact = settings.outer_radius if settings.body == "dome" else collar
        lip = max(settings.stand_margin, 2.0)
        top = contact + lip
        bottom = top + settings.stand_margin * 0.35
        return hole, top, top, bottom

    socket = collar + settings.stand_clearance
    contact = settings.outer_radius if settings.body == "dome" else socket
    top = max(contact + settings.stand_margin, socket + 1.2)
    bottom = top + settings.stand_margin * 0.35
    return hole, socket, top, bottom


def _revolution_stand_rings(
    settings: Settings, z_top: float, n_phi: int, integrated: bool = False
) -> list[np.ndarray]:
    """Rings for a round stand, built downward from its top face."""
    hole, socket, top, bottom = _revolution_stand_radii(settings, integrated)
    if integrated:
        return [
            _ring(top, z_top, n_phi),
            _ring(bottom, z_top - settings.stand_height, n_phi),
            _ring(hole, z_top - settings.stand_height, n_phi),
        ]

    seat = settings.stand_seat_depth
    rings = [_ring(top, z_top, n_phi)]
    if seat > 0.0:
        rings.append(_ring(socket, z_top, n_phi))
        rings.append(_ring(socket, z_top - seat, n_phi))
        rings.append(_ring(hole, z_top - seat, n_phi))
    else:
        rings.append(_ring(hole, z_top, n_phi))
    rings.append(_ring(hole, z_top - settings.stand_height, n_phi))
    rings.append(_ring(bottom, z_top - settings.stand_height, n_phi))
    return rings


def _integrated_revolution_stand(
    settings: Settings, n_phi: int, z_low: float, outer_max: float
) -> list[np.ndarray]:
    """Extra rings that fuse a skirt below a round body.

    The skirt shares the body's bottom bore, so no separate bottom cap is
    needed: its inner wall continues straight up into the ornament.
    """
    top = outer_max + max(settings.stand_margin, 2.0)
    bottom = top + settings.stand_margin * 0.35
    z_base = z_low - settings.stand_height
    hole = settings.bottom_hole / 2.0
    return [
        _ring(top, z_low, n_phi),
        _ring(bottom, z_base, n_phi),
        _ring(hole, z_base, n_phi),
    ]


def _integrated_revolution_faces(
    outer_idx: np.ndarray,
    inner_idx: np.ndarray,
    top_idx: np.ndarray,
    base_idx: np.ndarray,
    hole_idx: np.ndarray,
    n_phi: int,
) -> list[np.ndarray]:
    """Faces that join a round body's bottom rim to its fused skirt."""
    return [
        _annulus_faces(top_idx, outer_idx, n_phi, top=True),
        _tube_faces(top_idx, base_idx, n_phi, False),
        _annulus_faces(base_idx, hole_idx, n_phi, top=False),
        _tube_faces(hole_idx, inner_idx, n_phi, False),
    ]


def _build_revolution_stand(settings: Settings) -> Mesh:
    """Standalone round pedestal with a locating recess and light hole."""
    n_phi = (
        settings.dome_counts()[0]
        if settings.body == "dome"
        else settings.ring_counts()[0]
    )
    top_z = settings.stand_height
    rings = _revolution_stand_rings(settings, top_z, n_phi)
    positions = np.concatenate(rings, axis=0)

    index_rings = []
    offset = 0
    for ring in rings:
        index_rings.append(np.arange(offset, offset + ring.shape[0], dtype=np.int32))
        offset += ring.shape[0]

    hole, socket, top, bottom = _revolution_stand_radii(settings, False)
    seat = settings.stand_seat_depth
    faces: list[np.ndarray] = []

    outer_top = index_rings[0]
    if seat > 0.0:
        socket_top = index_rings[1]
        socket_floor = index_rings[2]
        hole_floor = index_rings[3]
        hole_bottom = index_rings[4]
        bottom_ring = index_rings[5]
        faces.append(_annulus_faces(outer_top, socket_top, n_phi, top=True))
        faces.append(_tube_faces(socket_top, socket_floor, n_phi, True))
        faces.append(_annulus_faces(socket_floor, hole_floor, n_phi, top=True))
    else:
        hole_floor = None
        hole_bottom = index_rings[1]
        bottom_ring = index_rings[2]
        faces.append(_annulus_faces(outer_top, hole_bottom, n_phi, top=True))

    faces.append(_tube_faces(outer_top, bottom_ring, n_phi, False))
    faces.append(_annulus_faces(bottom_ring, hole_bottom, n_phi, top=False))
    top_of_hole = index_rings[3] if seat > 0.0 else index_rings[1]
    faces.append(_tube_faces(hole_bottom, top_of_hole, n_phi, False))

    mesh = Mesh(positions=positions, faces=np.concatenate(faces, axis=0))
    if mesh.volume() < 0:
        mesh.faces = mesh.faces[:, ::-1]
    return mesh


def _panel_footprint(settings: Settings) -> tuple[float, float, float, float]:
    """Return (cx, cy, width, depth) of the plaque's print-bed footprint."""
    width = settings.panel_width
    curve = settings.curve_depth if settings.body == "curved" else 0.0
    n = 64
    xs: list[float] = []
    ys: list[float] = []
    for i in range(n + 1):
        u = i / n
        if curve > 1e-6:
            radius = (width * width / 4.0 + curve * curve) / (2.0 * curve)
            half_angle = math.asin(min(0.999999, width / (2.0 * radius)))
            angle = (u - 0.5) * 2.0 * half_angle
            px = radius * math.sin(angle)
            py = radius - radius * math.cos(angle)
            nx = math.sin(angle)
            ny = -math.cos(angle)
        else:
            px = (u - 0.5) * width
            py = 0.0
            nx = 0.0
            ny = -1.0
        flare = settings.foot_depth if settings.base_height > 0.0 else 0.0
        xs.extend([px + nx * settings.max_thickness, px - nx * flare])
        ys.extend([py + ny * settings.max_thickness, py - ny * flare])
    return (
        (min(xs) + max(xs)) / 2.0,
        (min(ys) + max(ys)) / 2.0,
        max(xs) - min(xs),
        max(ys) - min(ys),
    )


def _build_panel_stand(settings: Settings) -> Mesh:
    """Rectangular plinth with a shallow pocket for the plaque foot."""
    cx, cy, width, depth = _panel_footprint(settings)
    clearance = settings.stand_clearance
    pocket_w = width + 2.0 * clearance
    pocket_d = depth + 2.0 * clearance
    outer_w = max(pocket_w + 2.0 * settings.stand_margin, pocket_w + 3.0)
    outer_d = max(pocket_d + 2.0 * settings.stand_margin, pocket_d + 3.0)
    height = settings.stand_height
    seat = settings.stand_seat_depth

    x0, x1 = cx - outer_w / 2.0, cx + outer_w / 2.0
    y0, y1 = cy - outer_d / 2.0, cy + outer_d / 2.0
    px0, px1 = cx - pocket_w / 2.0, cx + pocket_w / 2.0
    py0, py1 = cy - pocket_d / 2.0, cy + pocket_d / 2.0

    points = [
        (x0, y0, 0.0), (x1, y0, 0.0), (x1, y1, 0.0), (x0, y1, 0.0),
        (x0, y0, height), (x1, y0, height), (x1, y1, height), (x0, y1, height),
    ]
    faces: list[np.ndarray] = []

    def quad(ids: list[int], outward: np.ndarray) -> None:
        _push_quad(faces, ids, np.asarray(points, dtype=np.float64), outward)

    quad([0, 1, 2, 3], np.array([0.0, 0.0, -1.0]))
    quad([0, 1, 5, 4], np.array([0.0, -1.0, 0.0]))
    quad([1, 2, 6, 5], np.array([1.0, 0.0, 0.0]))
    quad([2, 3, 7, 6], np.array([0.0, 1.0, 0.0]))
    quad([3, 0, 4, 7], np.array([-1.0, 0.0, 0.0]))

    if seat > 0.0:
        floor_z = height - seat
        points += [
            (px0, py0, height), (px1, py0, height),
            (px1, py1, height), (px0, py1, height),
            (px0, py0, floor_z), (px1, py0, floor_z),
            (px1, py1, floor_z), (px0, py1, floor_z),
        ]
        top = [4, 5, 6, 7]
        pk_top = [8, 9, 10, 11]
        pk_floor = [12, 13, 14, 15]
        quad([top[0], top[1], pk_top[1], pk_top[0]], np.array([0.0, 0.0, 1.0]))
        quad([top[1], top[2], pk_top[2], pk_top[1]], np.array([0.0, 0.0, 1.0]))
        quad([top[2], top[3], pk_top[3], pk_top[2]], np.array([0.0, 0.0, 1.0]))
        quad([top[3], top[0], pk_top[0], pk_top[3]], np.array([0.0, 0.0, 1.0]))
        quad([pk_top[0], pk_top[1], pk_floor[1], pk_floor[0]], np.array([0.0, 1.0, 0.0]))
        quad([pk_top[1], pk_top[2], pk_floor[2], pk_floor[1]], np.array([-1.0, 0.0, 0.0]))
        quad([pk_top[2], pk_top[3], pk_floor[3], pk_floor[2]], np.array([0.0, -1.0, 0.0]))
        quad([pk_top[3], pk_top[0], pk_floor[0], pk_floor[3]], np.array([1.0, 0.0, 0.0]))
        quad([pk_floor[0], pk_floor[1], pk_floor[2], pk_floor[3]], np.array([0.0, 0.0, 1.0]))
    else:
        quad([4, 5, 6, 7], np.array([0.0, 0.0, 1.0]))

    mesh = Mesh(positions=np.array(points, dtype=np.float64), faces=np.concatenate(faces, axis=0))
    if mesh.volume() < 0:
        mesh.faces = mesh.faces[:, ::-1]
    return mesh


def build_stand(settings: Settings) -> Mesh | None:
    """Return the separate stand mesh, or ``None`` when not requested."""
    if settings.stand != "separate":
        return None
    if settings.is_panel:
        return _build_panel_stand(settings)
    return _build_revolution_stand(settings)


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
    n_outer = len(outer_rings)
    n_inner = len(inner_rings)
    integrated = settings.stand == "integrated"
    stand_start = len(rings)
    if integrated:
        rings += _integrated_revolution_stand(
            settings, n_phi, z_bottom, bot_out
        )

    positions = np.concatenate(rings, axis=0)

    index_rings = []
    offset = 0
    for ring in rings:
        index_rings.append(np.arange(offset, offset + ring.shape[0], dtype=np.int32))
        offset += ring.shape[0]

    faces = []
    for i in range(n_outer - 1):
        faces.append(_tube_faces(index_rings[i], index_rings[i + 1], n_phi, False))
    for i in range(n_inner - 1):
        idx = n_outer + i
        faces.append(_tube_faces(index_rings[idx], index_rings[idx + 1], n_phi, True))
    faces.append(_annulus_faces(index_rings[0], index_rings[n_outer], n_phi, top=True))

    body_outer = index_rings[n_outer - 1]
    body_inner = index_rings[n_outer + n_inner - 1]
    if integrated:
        faces.extend(
            _integrated_revolution_faces(
                body_outer,
                body_inner,
                index_rings[stand_start],
                index_rings[stand_start + 1],
                index_rings[stand_start + 2],
                n_phi,
            )
        )
    else:
        faces.append(_annulus_faces(body_outer, body_inner, n_phi, top=False))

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

    integrated = settings.stand == "integrated"
    if settings.bottom_collar > 0:
        base_inner = add_ring(_ring(bottom_out, 0.0, n_phi))
        boss_bottom = add_ring(_ring(bottom_out, -settings.bottom_collar, n_phi))
        hole_bottom = add_ring(_ring(bottom_in, -settings.bottom_collar, n_phi))
        faces.append(_annulus_faces(outer_bottom, base_inner, n_phi, False))
        faces.append(_tube_faces(base_inner, boss_bottom, n_phi, False))
        body_outer = boss_bottom
        body_inner = hole_bottom
        z_low = -settings.bottom_collar
        outer_max = bottom_out
    else:
        hole_bottom = add_ring(_ring(bottom_in, 0.0, n_phi))
        body_outer = outer_bottom
        body_inner = hole_bottom
        z_low = 0.0
        outer_max = float(np.max(r_out_o[-1]))

    if integrated:
        stand_rings = _integrated_revolution_stand(
            settings, n_phi, z_low, outer_max
        )
        stand_top = add_ring(stand_rings[0])
        stand_base = add_ring(stand_rings[1])
        stand_hole = add_ring(stand_rings[2])
        faces.extend(
            _integrated_revolution_faces(
                body_outer, body_inner, stand_top, stand_base, stand_hole, n_phi
            )
        )
    else:
        faces.append(_annulus_faces(body_outer, body_inner, n_phi, top=False))
    faces.append(_tube_faces(body_inner, hole_top, n_phi, False))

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

    integrated = settings.stand == "integrated"
    plinth_offset = positions.shape[0]
    if integrated:
        base_front = front[0].copy()
        base_back = back[0].copy()
        base_front[:, 2] = -settings.stand_height
        base_back[:, 2] = -settings.stand_height
        positions = np.concatenate([positions, base_front, base_back], axis=0)

    def pfi(j: int) -> int:
        return plinth_offset + j

    def pbi(j: int) -> int:
        return plinth_offset + (n_u + 1) + j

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
        bottom = (
            [pfi(j), pbi(j), pbi(j + 1), pfi(j + 1)]
            if integrated
            else [fi(0, j), bi(0, j), bi(0, j + 1), fi(0, j + 1)]
        )
        _push_quad(
            faces,
            bottom,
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

    if integrated:
        for j in range(n_u):
            front_out = np.array([nx[0, j], ny[0, j], 0.0])
            _push_quad(
                faces,
                [fi(0, j), pfi(j), pfi(j + 1), fi(0, j + 1)],
                positions,
                front_out,
            )
            _push_quad(
                faces,
                [bi(0, j), bi(0, j + 1), pbi(j + 1), pbi(j)],
                positions,
                -front_out,
            )
        _push_quad(
            faces,
            [fi(0, 0), bi(0, 0), pbi(0), pfi(0)],
            positions,
            left_out,
        )
        _push_quad(
            faces,
            [fi(0, n_u), pfi(n_u), pbi(n_u), bi(0, n_u)],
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
        tri = 4 * n_phi * (n_theta + (4 if has_collar else 3))
        vert = n_phi * (2 * n_theta + (8 if has_collar else 6))
        if settings.stand == "integrated":
            tri += 6 * n_phi
            vert += 3 * n_phi
        return {"vertices": vert, "triangles": tri}
    if settings.is_panel:
        n_u, n_z = settings.panel_counts()
        tri = 4 * n_u * n_z + 4 * n_u + 4 * n_z
        vert = 2 * (n_u + 1) * (n_z + 1)
        if settings.stand == "integrated":
            tri += 4 * n_u + 4
            vert += 2 * (n_u + 1)
        return {"vertices": vert, "triangles": tri}
    n_phi, n_theta = settings.ring_counts()
    tri = 4 * n_phi * (n_theta + 3)
    vert = n_phi * (2 * n_theta + 6)
    if settings.stand == "integrated":
        tri += 6 * n_phi
        vert += 3 * n_phi
    return {"vertices": vert, "triangles": tri}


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
