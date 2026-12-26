"""Watertight mesh construction for the ornament shell.

The shell is built as two open tubes (outer and inner surfaces) joined by a
flat annulus at the top rim and another at the flat bottom base ring.
Both tubes share the same angular sampling so every edge is used exactly twice.
"""

from __future__ import annotations

import math
import struct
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


def _stand_chamfer_size(
    settings: Settings,
    top: float,
    bottom: float,
    hole: float,
    inner_top: float,
    integrated: bool = False,
) -> float:
    """Clamp the requested chamfer so every face keeps some material."""
    chamfer = settings.pedestal_chamfer
    if chamfer <= 1e-6:
        return 0.0
    limit = 0.3 * settings.pedestal_height
    if not integrated:
        limit = min(limit, 0.4 * max(0.0, top - inner_top))
    limit = min(limit, 0.4 * max(0.0, bottom - hole))
    chamfer = min(chamfer, limit)
    return chamfer if chamfer >= 0.05 else 0.0


def _revolution_stand_radii(
    settings: Settings, integrated: bool
) -> tuple[float, float, float, float]:
    """Return (hole, socket, top, bottom) radii for a round stand.

    ``socket`` is the locating recess that catches the ornament collar.  An
    integrated stand has no recess, so ``socket`` equals ``top``.  ``bottom``
    is widened by ``stand_flare`` for a stable, tapered pedestal.
    """
    hole = settings.bottom_hole / 2.0
    collar = hole + settings.collar_wall
    if integrated:
        contact = settings.outer_radius if settings.body == "dome" else collar
        lip = max(settings.pedestal_lip, 2.0)
        top = contact + lip
        bottom = top + settings.pedestal_flare
        return hole, top, top, bottom

    socket = collar + settings.pedestal_clearance
    contact = settings.outer_radius if settings.body == "dome" else socket
    top = max(contact + settings.pedestal_lip, socket + 1.2)
    bottom = top + settings.pedestal_flare
    return hole, socket, top, bottom


def _revolution_stand_rings(
    settings: Settings, z_top: float, n_phi: int
) -> list[np.ndarray]:
    """Rings for a round stand, built downward from its top face.

    The outer edge is optionally chamfered top and bottom.  When a chamfer is
    active two extra rings are inserted so the bevel is real geometry.
    """
    hole, socket, top, bottom = _revolution_stand_radii(settings, False)
    seat = settings.pedestal_seat_depth
    inner_top = socket if seat > 0.0 else hole
    chamfer = _stand_chamfer_size(settings, top, bottom, hole, inner_top)
    z_base = z_top - settings.pedestal_height

    rings: list[np.ndarray] = [_ring(top - chamfer, z_top, n_phi)]
    if chamfer > 0.0:
        rings.append(_ring(top, z_top - chamfer, n_phi))
        rings.append(_ring(bottom, z_base + chamfer, n_phi))
        rings.append(_ring(bottom - chamfer, z_base, n_phi))
    else:
        rings.append(_ring(bottom, z_base, n_phi))

    if seat > 0.0:
        rings.append(_ring(socket, z_top, n_phi))
        rings.append(_ring(socket, z_top - seat, n_phi))
        rings.append(_ring(hole, z_top - seat, n_phi))
    else:
        rings.append(_ring(hole, z_top, n_phi))
    rings.append(_ring(hole, z_base, n_phi))
    return rings


def _integrated_revolution_stand(
    settings: Settings, n_phi: int, z_low: float, outer_max: float
) -> list[np.ndarray]:
    """Extra rings that fuse a skirt below a round body.

    The skirt shares the body's bottom bore, so no separate bottom cap is
    needed: its inner wall continues straight up into the ornament.  A
    chamfer on the bottom edge adds two extra rings.
    """
    top = outer_max + max(settings.pedestal_lip, 2.0)
    bottom = top + settings.pedestal_flare
    z_base = z_low - settings.pedestal_height
    hole = settings.bottom_hole / 2.0
    chamfer = _stand_chamfer_size(
        settings, top, bottom, hole, top, integrated=True
    )
    rings = [_ring(top, z_low, n_phi)]
    if chamfer > 0.0:
        rings.append(_ring(bottom, z_base + chamfer, n_phi))
        rings.append(_ring(bottom - chamfer, z_base, n_phi))
    else:
        rings.append(_ring(bottom, z_base, n_phi))
    rings.append(_ring(hole, z_base, n_phi))
    return rings


def _integrated_revolution_faces(
    outer_idx: np.ndarray,
    inner_idx: np.ndarray,
    top_idx: np.ndarray,
    base_idx: np.ndarray,
    bottom_idx: np.ndarray,
    hole_idx: np.ndarray,
    n_phi: int,
    has_chamfer: bool,
) -> list[np.ndarray]:
    """Faces that join a round body's bottom rim to its fused skirt."""
    faces = [
        _annulus_faces(top_idx, outer_idx, n_phi, top=True),
        _tube_faces(top_idx, base_idx, n_phi, False),
    ]
    if has_chamfer:
        faces.append(_tube_faces(base_idx, bottom_idx, n_phi, False))
    faces += [
        _annulus_faces(bottom_idx, hole_idx, n_phi, top=False),
        _tube_faces(hole_idx, inner_idx, n_phi, False),
    ]
    return faces


def _build_revolution_stand(settings: Settings) -> Mesh:
    """Standalone round pedestal with a locating recess and light hole."""
    n_phi = (
        settings.dome_counts()[0]
        if settings.body == "dome"
        else settings.ring_counts()[0]
    )
    top_z = settings.pedestal_height
    rings = _revolution_stand_rings(settings, top_z, n_phi)
    positions = np.concatenate(rings, axis=0)

    index_rings = []
    offset = 0
    for ring in rings:
        index_rings.append(np.arange(offset, offset + ring.shape[0], dtype=np.int32))
        offset += ring.shape[0]

    hole, socket, top, bottom = _revolution_stand_radii(settings, False)
    seat = settings.pedestal_seat_depth
    inner_top = socket if seat > 0.0 else hole
    chamfer = _stand_chamfer_size(settings, top, bottom, hole, inner_top)
    faces: list[np.ndarray] = []

    outer_top = index_rings[0]
    cursor = 1
    if chamfer > 0.0:
        outer_shoulder = index_rings[cursor]
        outer_base = index_rings[cursor + 1]
        outer_bottom = index_rings[cursor + 2]
        cursor += 3
    else:
        outer_shoulder = outer_top
        outer_base = index_rings[cursor]
        outer_bottom = outer_base
        cursor += 1

    if seat > 0.0:
        top_inner = index_rings[cursor]
        floor_outer = index_rings[cursor + 1]
        floor_inner = index_rings[cursor + 2]
        cursor += 3
    else:
        top_inner = index_rings[cursor]
        floor_outer = None
        floor_inner = None
        cursor += 1
    hole_bottom = index_rings[cursor]

    faces.append(_annulus_faces(outer_top, top_inner, n_phi, top=True))
    if chamfer > 0.0:
        faces.append(_tube_faces(outer_top, outer_shoulder, n_phi, False))
    faces.append(_tube_faces(outer_shoulder, outer_base, n_phi, False))
    if chamfer > 0.0:
        faces.append(_tube_faces(outer_base, outer_bottom, n_phi, False))
    faces.append(_annulus_faces(outer_bottom, hole_bottom, n_phi, top=False))
    if seat > 0.0:
        faces.append(_tube_faces(top_inner, floor_outer, n_phi, True))
        faces.append(_annulus_faces(floor_outer, floor_inner, n_phi, top=True))
        faces.append(_tube_faces(hole_bottom, floor_inner, n_phi, False))
    else:
        faces.append(_tube_faces(hole_bottom, top_inner, n_phi, False))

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
        flare = settings.stand_depth
        if getattr(settings, 'stand_centered', False):
            half = flare / 2.0
            xs.extend([px + nx * (settings.max_thickness + half), px - nx * half])
            ys.extend([py + ny * (settings.max_thickness + half), py - ny * half])
        else:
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
    clearance = settings.pedestal_clearance
    pocket_w = width + 2.0 * clearance
    pocket_d = depth + 2.0 * clearance

    auto_w = pocket_w + 2.0 * settings.pedestal_lip
    auto_d = pocket_d + 2.0 * settings.pedestal_lip
    outer_w = (
        settings.pedestal_plinth_width
        if settings.pedestal_plinth_width > 0.0
        else auto_w
    )
    outer_d = (
        settings.pedestal_plinth_depth
        if settings.pedestal_plinth_depth > 0.0
        else auto_d
    )
    # An explicit plinth still needs a printable wall around the pocket.
    outer_w = max(outer_w, pocket_w + 3.0)
    outer_d = max(outer_d, pocket_d + 3.0)

    height = settings.pedestal_height
    seat = settings.pedestal_seat_depth
    flare = settings.pedestal_flare
    bottom_w = outer_w + 2.0 * flare
    bottom_d = outer_d + 2.0 * flare

    chamfer = settings.pedestal_chamfer
    if chamfer > 0.0:
        room_x = (outer_w - pocket_w) / 2.0
        room_y = (outer_d - pocket_d) / 2.0
        chamfer = min(
            chamfer,
            0.6 * room_x,
            0.6 * room_y,
            0.3 * height,
            0.4 * bottom_w,
            0.4 * bottom_d,
        )
        if chamfer < 0.05:
            chamfer = 0.0

    points: list[tuple[float, float, float]] = []

    def add_rect(w: float, d: float, z: float) -> list[int]:
        start = len(points)
        points.extend(
            [
                (cx - w / 2.0, cy - d / 2.0, z),
                (cx + w / 2.0, cy - d / 2.0, z),
                (cx + w / 2.0, cy + d / 2.0, z),
                (cx - w / 2.0, cy + d / 2.0, z),
            ]
        )
        return list(range(start, start + 4))

    outward = [
        np.array([0.0, -1.0, 0.0]),
        np.array([1.0, 0.0, 0.0]),
        np.array([0.0, 1.0, 0.0]),
        np.array([-1.0, 0.0, 0.0]),
    ]
    inward = [-normal for normal in outward]
    up = np.array([0.0, 0.0, 1.0])
    down = np.array([0.0, 0.0, -1.0])
    faces: list[np.ndarray] = []

    def band(a: list[int], b: list[int], normals: list[np.ndarray]) -> None:
        arr = np.asarray(points, dtype=np.float64)
        for j in range(4):
            j2 = (j + 1) % 4
            _push_quad(faces, [a[j], a[j2], b[j2], b[j]], arr, normals[j])

    def quad(ring: list[int], normal: np.ndarray) -> None:
        _push_quad(faces, ring, np.asarray(points, dtype=np.float64), normal)

    if chamfer > 0.0:
        bottom_face = add_rect(bottom_w - 2.0 * chamfer, bottom_d - 2.0 * chamfer, 0.0)
        bottom_outer = add_rect(bottom_w, bottom_d, chamfer)
        top_outer = add_rect(outer_w, outer_d, height - chamfer)
        top_face = add_rect(outer_w - 2.0 * chamfer, outer_d - 2.0 * chamfer, height)
        band(bottom_face, bottom_outer, outward)
        band(bottom_outer, top_outer, outward)
        band(top_outer, top_face, outward)
    else:
        bottom_face = add_rect(bottom_w, bottom_d, 0.0)
        top_face = add_rect(outer_w, outer_d, height)
        band(bottom_face, top_face, outward)

    quad(bottom_face, down)

    if seat > 0.0:
        pocket_top = add_rect(pocket_w, pocket_d, height)
        pocket_floor = add_rect(pocket_w, pocket_d, height - seat)
        band(top_face, pocket_top, [up, up, up, up])
        band(pocket_floor, pocket_top, inward)
        quad(pocket_floor, up)
    else:
        quad(top_face, up)

    mesh = Mesh(positions=np.asarray(points, dtype=np.float64), faces=np.concatenate(faces, axis=0))
    if mesh.volume() < 0:
        mesh.faces = mesh.faces[:, ::-1]
    return mesh


def build_stand(settings: Settings) -> Mesh | None:
    """Return the separate stand mesh, or ``None`` when not requested."""
    if settings.pedestal != "separate":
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
    integrated = settings.pedestal == "integrated"
    stand_start = len(rings)
    has_stand_chamfer = False
    if integrated:
        stand_rings = _integrated_revolution_stand(
            settings, n_phi, z_bottom, bot_out
        )
        has_stand_chamfer = len(stand_rings) == 4
        rings += stand_rings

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
        stand_top = index_rings[stand_start]
        stand_base = index_rings[stand_start + 1]
        if has_stand_chamfer:
            stand_bottom = index_rings[stand_start + 2]
            stand_hole = index_rings[stand_start + 3]
        else:
            stand_bottom = stand_base
            stand_hole = index_rings[stand_start + 2]
        faces.extend(
            _integrated_revolution_faces(
                body_outer,
                body_inner,
                stand_top,
                stand_base,
                stand_bottom,
                stand_hole,
                n_phi,
                has_stand_chamfer,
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

    integrated = settings.pedestal == "integrated"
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
        has_stand_chamfer = len(stand_rings) == 4
        stand_top = add_ring(stand_rings[0])
        stand_base = add_ring(stand_rings[1])
        if has_stand_chamfer:
            stand_bottom = add_ring(stand_rings[2])
            stand_hole = add_ring(stand_rings[3])
        else:
            stand_bottom = stand_base
            stand_hole = add_ring(stand_rings[2])
        faces.extend(
            _integrated_revolution_faces(
                body_outer,
                body_inner,
                stand_top,
                stand_base,
                stand_bottom,
                stand_hole,
                n_phi,
                has_stand_chamfer,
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


def _panel_plinth_chamfer(settings: Settings) -> float:
    """Chamfer used by the fused panel plinth (parts-count helper too)."""
    chamfer = settings.pedestal_chamfer
    if chamfer <= 0.0:
        return 0.0
    half_x = settings.panel_width / 2.0 + settings.max_thickness
    foot = settings.stand_depth if settings.pedestal_height > 0.0 else 0.0
    half_y = max(foot / 2.0, settings.max_thickness / 2.0)
    base_x = half_x + settings.pedestal_flare
    base_y = half_y + settings.pedestal_flare
    chamfer = min(
        chamfer,
        0.3 * settings.pedestal_height,
        0.4 * min(base_x, base_y),
    )
    return chamfer if chamfer >= 0.05 else 0.0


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

    if settings.is_panel:
        # Stand depth applies to the plaque base/stand region (not the full photo face).
        # Taper it out just above the base so the image area stays at normal thickness.
        stand_h = max(settings.stand_height, 0.0)
        stand_region = np.clip((stand_h + 1.5 - zz) / 1.5, 0.0, 1.0)
        base_flare = settings.stand_depth * stand_region
        if getattr(settings, 'stand_centered', False):
            flare_front = base_flare / 2.0
            flare_back = base_flare / 2.0
        else:
            flare_front = np.zeros_like(zz)
            flare_back = base_flare
        # Integrated/separate pedestal taper is additional base support below/at the stand.
        if settings.has_pedestal and settings.pedestal_height > 0.0:
            taper = settings.stand_depth * np.clip(
                1.0 - zz / settings.pedestal_height, 0.0, 1.0
            )
            if getattr(settings, 'stand_centered', False):
                flare_front = flare_front + taper / 2.0
                flare_back = flare_back + taper / 2.0
            else:
                flare_back = flare_back + taper
    else:
        if settings.has_pedestal and settings.pedestal_height > 0.0:
            flare = settings.stand_depth * np.clip(
                1.0 - zz / settings.pedestal_height, 0.0, 1.0
            )
        else:
            flare = np.zeros_like(zz)
        if getattr(settings, 'stand_centered', False):
            flare_front = flare / 2.0
            flare_back = flare / 2.0
        else:
            flare_front = np.zeros_like(flare)
            flare_back = flare

    thickness = panel_thickness(px, zz, settings, image_map)
    if settings.relief_side == "outer":
        t_front = thickness
        t_back = np.zeros_like(thickness)
    else:
        t_front = np.full_like(thickness, settings.max_thickness)
        t_back = settings.max_thickness - thickness

    front = np.stack(
        [px + nx * (t_front + flare_front), py + ny * (t_front + flare_front), zz],
        axis=-1,
    )
    back = np.stack(
        [px - nx * (flare_back + t_back), py - ny * (flare_back + t_back), zz],
        axis=-1,
    )

    front_count = front.reshape(-1, 3).shape[0]
    positions = np.concatenate([front.reshape(-1, 3), back.reshape(-1, 3)], axis=0)
    faces: list[np.ndarray] = []

    def fi(i: int, j: int) -> int:
        return i * (n_u + 1) + j

    def bi(i: int, j: int) -> int:
        return front_count + i * (n_u + 1) + j

    integrated = settings.pedestal == "integrated"
    plinth_offset = positions.shape[0]
    plinth_chamfer = 0.0
    q_offset = plinth_offset
    p_offset = plinth_offset
    if integrated:
        front_0 = front[0]
        back_0 = back[0]
        combined = np.concatenate([front_0, back_0], axis=0)
        cx = (combined[:, 0].min() + combined[:, 0].max()) / 2.0
        cy = (combined[:, 1].min() + combined[:, 1].max()) / 2.0
        half_x = max(1e-6, (combined[:, 0].max() - combined[:, 0].min()) / 2.0)
        half_y = max(1e-6, (combined[:, 1].max() - combined[:, 1].min()) / 2.0)
        flare = settings.pedestal_flare
        base_x = half_x + flare
        base_y = half_y + flare
        plinth_chamfer = _panel_plinth_chamfer(settings)

        def scale_ring(points: np.ndarray, target_x: float, target_y: float, z: float) -> np.ndarray:
            scaled = points.copy()
            scaled[:, 0] = cx + (points[:, 0] - cx) * (target_x / half_x)
            scaled[:, 1] = cy + (points[:, 1] - cy) * (target_y / half_y)
            scaled[:, 2] = z
            return scaled

        if plinth_chamfer > 0.0:
            upper_front = scale_ring(
                front_0, base_x, base_y, -settings.pedestal_height + plinth_chamfer
            )
            upper_back = scale_ring(
                back_0, base_x, base_y, -settings.pedestal_height + plinth_chamfer
            )
            floor_front = scale_ring(
                front_0,
                base_x - plinth_chamfer,
                base_y - plinth_chamfer,
                -settings.pedestal_height,
            )
            floor_back = scale_ring(
                back_0,
                base_x - plinth_chamfer,
                base_y - plinth_chamfer,
                -settings.pedestal_height,
            )
            positions = np.concatenate(
                [positions, upper_front, upper_back, floor_front, floor_back],
                axis=0,
            )
            q_offset = plinth_offset
            p_offset = plinth_offset + 2 * (n_u + 1)
        else:
            base_front = scale_ring(front_0, base_x, base_y, -settings.pedestal_height)
            base_back = scale_ring(back_0, base_x, base_y, -settings.pedestal_height)
            positions = np.concatenate([positions, base_front, base_back], axis=0)
            q_offset = p_offset = plinth_offset

    def pfi(j: int) -> int:
        return p_offset + j

    def pbi(j: int) -> int:
        return p_offset + (n_u + 1) + j

    def qfi(j: int) -> int:
        return q_offset + j

    def qbi(j: int) -> int:
        return q_offset + (n_u + 1) + j

    # Front and back grids are regular, so build their quads with NumPy
    # instead of a per-face Python loop.  At photo-matched resolution this is
    # the difference between seconds and tens of seconds.
    row = n_u + 1
    i_idx = np.arange(n_z, dtype=np.int32)[:, None]
    j_idx = np.arange(n_u, dtype=np.int32)[None, :]
    fa = i_idx * row + j_idx
    fb = fa + 1
    fc = fa + row + 1
    fd = fa + row
    front_quads = np.concatenate(
        [
            np.stack([fa, fb, fc], axis=-1),
            np.stack([fa, fc, fd], axis=-1),
        ],
        axis=0,
    ).reshape(-1, 3)
    ba = fa + front_count
    bb = fb + front_count
    bc = fc + front_count
    bd = fd + front_count
    back_quads = np.concatenate(
        [
            np.stack([ba, bd, bc], axis=-1),
            np.stack([ba, bc, bb], axis=-1),
        ],
        axis=0,
    ).reshape(-1, 3)
    faces.extend([front_quads, back_quads])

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
                [fi(0, j), qfi(j), qfi(j + 1), fi(0, j + 1)],
                positions,
                front_out,
            )
            _push_quad(
                faces,
                [bi(0, j), bi(0, j + 1), qbi(j + 1), qbi(j)],
                positions,
                -front_out,
            )
            if plinth_chamfer > 0.0:
                _push_quad(
                    faces,
                    [qfi(j), pfi(j), pfi(j + 1), qfi(j + 1)],
                    positions,
                    front_out,
                )
                _push_quad(
                    faces,
                    [qbi(j), qbi(j + 1), pbi(j + 1), pbi(j)],
                    positions,
                    -front_out,
                )
        _push_quad(
            faces,
            [fi(0, 0), bi(0, 0), qbi(0), qfi(0)],
            positions,
            left_out,
        )
        _push_quad(
            faces,
            [fi(0, n_u), qfi(n_u), qbi(n_u), bi(0, n_u)],
            positions,
            right_out,
        )
        if plinth_chamfer > 0.0:
            _push_quad(
                faces,
                [qfi(0), qbi(0), pbi(0), pfi(0)],
                positions,
                left_out,
            )
            _push_quad(
                faces,
                [qfi(n_u), pfi(n_u), pbi(n_u), qbi(n_u)],
                positions,
                right_out,
            )

    mesh = Mesh(positions=positions, faces=np.concatenate(faces, axis=0))
    if mesh.volume() < 0:
        mesh.faces = mesh.faces[:, ::-1]
    return mesh


def load_custom_mesh_bytes(name: str, data: bytes) -> tuple[np.ndarray, np.ndarray]:
    """Load STL (binary/ascii) or OBJ mesh as (vertices Nx3, faces Mx3 int32)."""
    lower = (name or "").lower()
    if lower.endswith('.obj') or data.lstrip().startswith(b'#') or data.lstrip().startswith(b'v '):
        return _load_obj_bytes(data)
    return _load_stl_bytes(data)


def _load_stl_bytes(data: bytes) -> tuple[np.ndarray, np.ndarray]:
    # Try binary STL first (unless it clearly looks like ASCII)
    text = None
    head = data[:1024].lstrip().lower()
    if head.startswith(b'solid') and b'facet' in data[:4096].lower():
        try:
            text = data.decode('utf-8', errors='ignore')
        except Exception:
            text = None
    if text is not None and 'vertex' in text.lower():
        try:
            return _load_stl_ascii(text)
        except Exception:
            pass
    # binary
    if len(data) < 84:
        raise ValueError('STL file is too small')
    tri_count = struct.unpack('<I', data[80:84])[0]
    expected = 84 + tri_count * 50
    if expected != len(data):
        # sometimes mismatch; still try if plausible
        if len(data) < 84 + 50:
            raise ValueError('Invalid binary STL')
        tri_count = (len(data) - 84) // 50
    verts = np.empty((tri_count * 3, 3), dtype=np.float64)
    faces = np.empty((tri_count, 3), dtype=np.int32)
    off = 84
    for i in range(tri_count):
        # normal(3f) + 3 vertices(9f) + attr(2b)
        chunk = data[off:off+50]
        if len(chunk) < 50:
            tri_count = i
            verts = verts[:i*3]
            faces = faces[:i]
            break
        vals = struct.unpack('<12fH', chunk)
        v1 = vals[3:6]; v2 = vals[6:9]; v3 = vals[9:12]
        b = i * 3
        verts[b] = v1; verts[b+1] = v2; verts[b+2] = v3
        faces[i] = (b, b+1, b+2)
        off += 50
    return _merge_vertices(verts, faces)


def _load_stl_ascii(text: str) -> tuple[np.ndarray, np.ndarray]:
    verts = []
    for line in text.splitlines():
        line = line.strip()
        if line.lower().startswith('vertex'):
            parts = line.split()
            if len(parts) >= 4:
                verts.append((float(parts[1]), float(parts[2]), float(parts[3])))
    if len(verts) < 3:
        raise ValueError('No vertices found in ASCII STL')
    tri_count = len(verts) // 3
    verts_arr = np.array(verts[:tri_count*3], dtype=np.float64)
    faces = np.arange(tri_count*3, dtype=np.int32).reshape(-1, 3)
    return _merge_vertices(verts_arr, faces)


def _load_obj_bytes(data: bytes) -> tuple[np.ndarray, np.ndarray]:
    text = data.decode('utf-8', errors='ignore')
    v = []
    faces = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        if line.startswith('v '):
            p = line.split()
            v.append((float(p[1]), float(p[2]), float(p[3])))
        elif line.startswith('f '):
            parts = line.split()[1:]
            idx = []
            for part in parts:
                s = part.split('/')[0]
                if not s:
                    continue
                i = int(s)
                if i < 0:
                    i = len(v) + 1 + i
                idx.append(i - 1)
            # fan triangulate
            for k in range(1, len(idx)-1):
                faces.append((idx[0], idx[k], idx[k+1]))
    if not v or not faces:
        raise ValueError('No mesh geometry found in OBJ')
    verts = np.array(v, dtype=np.float64)
    faces_arr = np.array(faces, dtype=np.int32)
    # keep only valid faces
    good = (faces_arr >= 0).all(axis=1) & (faces_arr < len(verts)).all(axis=1)
    faces_arr = faces_arr[good]
    return _merge_vertices(verts, faces_arr)


def _merge_vertices(verts: np.ndarray, faces: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    # quantized merge for watertightness
    if len(verts) == 0 or len(faces) == 0:
        raise ValueError('Mesh is empty')
    q = np.round(verts / 1e-5).astype(np.int64)
    # unique rows
    keys, inv = np.unique(q, axis=0, return_inverse=True)
    new_verts = np.zeros((len(keys), 3), dtype=np.float64)
    # average original verts per key
    counts = np.zeros(len(keys), dtype=np.float64)
    for i, k in enumerate(inv):
        new_verts[k] += verts[i]
        counts[k] += 1
    new_verts /= counts[:, None]
    new_faces = inv[faces].astype(np.int32)
    # drop degenerate
    v0 = new_verts[new_faces[:,0]]
    v1 = new_verts[new_faces[:,1]]
    v2 = new_verts[new_faces[:,2]]
    area2 = np.linalg.norm(np.cross(v1-v0, v2-v0), axis=1)
    new_faces = new_faces[area2 > 1e-9]
    if len(new_faces) == 0:
        raise ValueError('Mesh has no valid triangles after cleanup')
    return new_verts.astype(np.float64), new_faces.astype(np.int32)


def _build_custom(settings: Settings, image_map: ImageMap, custom_mesh: tuple[np.ndarray, np.ndarray] | None) -> Mesh:
    if custom_mesh is None:
        raise ValueError('Upload a 3D model (.stl or .obj) for the Custom 3D shape profile')
    verts, faces = custom_mesh
    verts = np.asarray(verts, dtype=np.float64).copy()
    faces = np.asarray(faces, dtype=np.int32).copy()
    if len(verts) == 0 or len(faces) == 0:
        raise ValueError('Custom mesh is empty')

    # center and normalize
    center = (verts.min(axis=0) + verts.max(axis=0)) / 2.0
    verts -= center
    size = verts.max(axis=0) - verts.min(axis=0)
    max_dim = float(np.max(size))
    if max_dim < 1e-9:
        raise ValueError('Custom mesh has zero size')
    # Scale to fit within panel_width/height/depth-ish target. Use panel_width as target width.
    target = max(settings.panel_width, settings.panel_height)
    scale = (target / max_dim) * float(settings.custom_scale)
    verts *= scale

    # rotations
    rx, ry, rz = np.radians(settings.custom_rot_x), np.radians(settings.custom_rot_y), np.radians(settings.custom_rot_z)
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    Rx = np.array([[1,0,0],[0,cx,-sx],[0,sx,cx]])
    Ry = np.array([[cy,0,sy],[0,1,0],[-sy,0,cy]])
    Rz = np.array([[cz,-sz,0],[sz,cz,0],[0,0,1]])
    R = Rz @ Ry @ Rx
    verts = (R @ verts.T).T

    # compute vertex normals
    v0 = verts[faces[:,0]]; v1 = verts[faces[:,1]]; v2 = verts[faces[:,2]]
    fn = np.cross(v1-v0, v2-v0)
    vn = np.zeros_like(verts)
    for k in range(3):
        np.add.at(vn, faces[:,k], fn)
    nlen = np.linalg.norm(vn, axis=1)
    nlen = np.where(nlen < 1e-9, 1.0, nlen)
    vn = vn / nlen[:,None]

    # planar projection UV from front (Y axis) onto X/Z by default
    minv = verts.min(axis=0); maxv = verts.max(axis=0)
    span = np.maximum(maxv - minv, 1e-6)
    # use custom_projection
    if settings.custom_projection == 'cylindrical':
        theta = np.arctan2(verts[:,1], verts[:,0])
        u = (theta / (2*math.pi)) + 0.5
        v = (verts[:,2] - minv[2]) / span[2]
    elif settings.custom_projection == 'spherical':
        r = np.linalg.norm(verts, axis=1)
        r = np.where(r < 1e-9, 1.0, r)
        theta = np.arctan2(verts[:,1], verts[:,0])
        phi = np.arccos(np.clip(verts[:,2]/r, -1.0, 1.0))
        u = (theta / (2*math.pi)) + 0.5
        v = 1.0 - (phi / math.pi)
    else:
        # planar: project onto XZ (front view)
        u = (verts[:,0] - minv[0]) / span[0]
        v = (verts[:,2] - minv[2]) / span[2]

    # sample image map
    # image_map.gray is [h,w] in 0..1
    g = image_map.gray
    h, w = g.shape
    uu = np.clip(u, 0.0, 1.0) * (w - 1)
    vv = (1.0 - np.clip(v, 0.0, 1.0)) * (h - 1)
    x0 = np.floor(uu).astype(np.int32); x1 = np.minimum(x0+1, w-1)
    y0 = np.floor(vv).astype(np.int32); y1 = np.minimum(y0+1, h-1)
    fx = uu-x0; fy = vv-y0
    lum = (g[y0,x0]*(1-fx)*(1-fy) + g[y0,x1]*fx*(1-fy) + g[y1,x0]*(1-fx)*fy + g[y1,x1]*fx*fy).astype(np.float64)
    if image_map.alpha is not None:
        a = image_map.alpha
        alpha = (a[y0,x0]*(1-fx)*(1-fy) + a[y0,x1]*fx*(1-fy) + a[y1,x0]*(1-fx)*fy + a[y1,x1]*fx*fy).astype(np.float64)
    else:
        alpha = np.ones_like(lum)
    lum = np.where(alpha > 0.001, lum, 1.0)

    # thickness mapping: white=thin(min), black=thick(max)
    t = settings.min_thickness + (1.0 - lum) * (settings.max_thickness - settings.min_thickness)
    t = t * np.clip(alpha, 0.0, 1.0) + settings.min_thickness * (1.0 - np.clip(alpha, 0.0, 1.0))

    # create lithophane shell: outer = original displaced outward by t, inner = original displaced inward by base_thickness
    outer = verts + vn * t[:,None]
    inner = verts - vn * float(settings.base_thickness) * 0.3
    n = len(verts)
    positions = np.vstack([outer, inner]).astype(np.float64)
    faces_out = faces.astype(np.int32)
    faces_in = (faces[:, ::-1] + n).astype(np.int32)
    # stitch boundary edges? for a closed mesh, no boundary. For open mesh, stitch. find boundary edges
    edge_count = {}
    for f in faces:
        for a,b in ((f[0],f[1]),(f[1],f[2]),(f[2],f[0])):
            key = (a,b) if a<b else (b,a)
            edge_count[key] = edge_count.get(key, 0) + 1
    boundary = [(a,b) for (a,b),c in edge_count.items() if c == 1]
    side_faces = []
    # need oriented boundary edges
    if boundary:
        # build directed boundary
        dir_edges = []
        edge_set = set(boundary)
        for f in faces:
            for a,b in ((f[0],f[1]),(f[1],f[2]),(f[2],f[0])):
                key = (a,b) if a<b else (b,a)
                if key in edge_set:
                    dir_edges.append((a,b))
        for a,b in dir_edges:
            a2,b2 = a+n, b+n
            side_faces.append([a,b,b2])
            side_faces.append([a,b2,a2])
    if side_faces:
        side = np.array(side_faces, dtype=np.int32)
        all_faces = np.vstack([faces_out, faces_in, side])
    else:
        all_faces = np.vstack([faces_out, faces_in])
    # center z on base
    positions[:,2] -= positions[:,2].min()
    return Mesh(positions=positions, faces=all_faces)


def build_mesh(settings: Settings, image_map: ImageMap, custom_mesh: tuple[np.ndarray, np.ndarray] | None = None) -> Mesh:
    """Dispatch to the mesh builder for the selected body."""
    if settings.body == "dome":
        return _build_dome(settings, image_map)
    if settings.is_panel:
        return _build_panel(settings, image_map)
    if settings.body == "custom":
        return _build_custom(settings, image_map, custom_mesh)
    return _build_sphere(settings, image_map)


def empty_image_map() -> ImageMap:
    return ImageMap(gray=np.zeros((8, 8), np.float32), alpha=np.zeros((8, 8), np.float32))


def _revolution_outer_max(settings: Settings) -> float:
    """Radius where an integrated round skirt meets the body."""
    if settings.body == "dome" and settings.bottom_collar <= 0:
        return settings.outer_radius
    return settings.bottom_hole / 2.0 + settings.collar_wall


def _integrated_revolution_chamfer(settings: Settings) -> float:
    outer_max = _revolution_outer_max(settings)
    top = outer_max + max(settings.pedestal_lip, 2.0)
    bottom = top + settings.pedestal_flare
    hole = settings.bottom_hole / 2.0
    return _stand_chamfer_size(settings, top, bottom, hole, top, integrated=True)


def mesh_counts(settings: Settings) -> dict:
    """Triangle/vertex counts without building geometry (fast for the stats panel)."""
    if settings.body == "dome":
        n_phi, n_theta = settings.dome_counts()
        has_collar = settings.bottom_collar > 0
        tri = 4 * n_phi * (n_theta + (4 if has_collar else 3))
        vert = n_phi * (2 * n_theta + (8 if has_collar else 6))
        if settings.pedestal == "integrated":
            if _integrated_revolution_chamfer(settings) > 0.0:
                tri += 8 * n_phi
                vert += 4 * n_phi
            else:
                tri += 6 * n_phi
                vert += 3 * n_phi
        return {"vertices": vert, "triangles": tri}
    if settings.is_panel:
        n_u, n_z = settings.panel_counts()
        tri = 4 * n_u * n_z + 4 * n_u + 4 * n_z
        vert = 2 * (n_u + 1) * (n_z + 1)
        if settings.pedestal == "integrated":
            if _panel_plinth_chamfer(settings) > 0.0:
                tri += 8 * n_u + 8
                vert += 4 * (n_u + 1)
            else:
                tri += 4 * n_u + 4
                vert += 2 * (n_u + 1)
        return {"vertices": vert, "triangles": tri}
    n_phi, n_theta = settings.ring_counts()
    tri = 4 * n_phi * (n_theta + 3)
    vert = n_phi * (2 * n_theta + 6)
    if settings.pedestal == "integrated":
        if _integrated_revolution_chamfer(settings) > 0.0:
            tri += 8 * n_phi
            vert += 4 * n_phi
        else:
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
