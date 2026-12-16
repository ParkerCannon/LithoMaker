"""Spherical projection and thickness sampling.

Two projection families are used:

* Front / front+back: azimuthal equidistant patches.  Angular distance from the
  view centre is preserved, so a photo keeps its proportions near the edges
  (no polar stretching like a naive lat/lon map).
* Full 360: equirectangular, with the seam at the back of the ornament.

The mapping is evaluated directly from 3D directions, so the same code feeds
the mesh, the preview textures and the exported images.
"""

from __future__ import annotations

import io
import math

import numpy as np
from PIL import Image

from .config import Settings
from .imaging import ImageMap

FRONT = np.array([0.0, -1.0, 0.0])
FRONT_RIGHT = np.array([1.0, 0.0, 0.0])
UP = np.array([0.0, 0.0, 1.0])
BACK = np.array([0.0, 1.0, 0.0])
BACK_RIGHT = np.array([-1.0, 0.0, 0.0])

FRONT_LON = math.atan2(FRONT[1], FRONT[0])


# --------------------------------------------------------------------------
# Direction grids
# --------------------------------------------------------------------------
def direction_grid(theta: np.ndarray, phi: np.ndarray) -> np.ndarray:
    """Unit vectors for broadcastable theta (from +Z) / phi (from +X)."""
    st = np.sin(theta)
    x = st * np.cos(phi)
    y = st * np.sin(phi)
    shape = np.broadcast_shapes(np.shape(x), np.shape(theta))
    return np.stack(
        [
            np.broadcast_to(x, shape),
            np.broadcast_to(y, shape),
            np.broadcast_to(np.cos(theta), shape),
        ],
        axis=-1,
    )


def equirect_directions(width: int, height: int) -> tuple[np.ndarray, np.ndarray]:
    """Pixel-centre directions for an equirectangular image, top row = north."""
    v = (np.arange(height, dtype=np.float64) + 0.5) / height
    u = (np.arange(width, dtype=np.float64) + 0.5) / width
    theta = v * math.pi
    lon = FRONT_LON + (u - 0.5) * 2.0 * math.pi
    tt, ll = np.meshgrid(theta, lon, indexing="ij")
    dirs = np.stack(
        [np.sin(tt) * np.cos(ll), np.sin(tt) * np.sin(ll), np.cos(tt)], axis=-1
    )
    return dirs, tt


# --------------------------------------------------------------------------
# Image sampling
# --------------------------------------------------------------------------
def _bilinear(arr: np.ndarray, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Sample arr at normalised coords x,y in [-1, 1] (y up)."""
    h, w = arr.shape
    px = np.clip((x * 0.5 + 0.5) * (w - 1), 0.0, w - 1.0)
    py = np.clip((0.5 - y * 0.5) * (h - 1), 0.0, h - 1.0)
    x0 = np.floor(px).astype(np.int32)
    y0 = np.floor(py).astype(np.int32)
    x1 = np.minimum(x0 + 1, w - 1)
    y1 = np.minimum(y0 + 1, h - 1)
    fx = px - x0
    fy = py - y0

    top = arr[y0, x0] * (1.0 - fx) + arr[y0, x1] * fx
    bottom = arr[y1, x0] * (1.0 - fx) + arr[y1, x1] * fx
    return top * (1.0 - fy) + bottom * fy


def _smoothstep(edge0: float, edge1: float, value: np.ndarray) -> np.ndarray:
    if edge1 <= edge0 + 1e-12:
        return (value > edge0).astype(np.float64)
    t = np.clip((value - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _patch_sample(
    dirs: np.ndarray,
    center: np.ndarray,
    right: np.ndarray,
    up: np.ndarray,
    settings: Settings,
    image_map: ImageMap,
) -> tuple[np.ndarray, np.ndarray]:
    """Sample one azimuthal-equidistant patch; returns (luminance, coverage)."""
    flat = dirs.reshape(-1, 3)
    cos_d = np.clip(flat @ center, -1.0, 1.0)
    rho = np.arccos(cos_d)
    sin_rho = np.sin(rho)
    safe = np.abs(sin_rho) < 1e-9
    k = np.where(safe, 1.0, rho / np.where(safe, 1.0, sin_rho))

    alpha = k * (flat @ right)
    beta = k * (flat @ up)
    half_w = math.radians(settings.picture_width / 2.0)
    half_h = math.radians(settings.picture_height / 2.0)
    x = alpha / half_w
    y = beta / half_h

    if settings.roll:
        r = math.radians(settings.roll)
        cr, sr = math.cos(r), math.sin(r)
        x, y = x * cr - y * sr, x * sr + y * cr
    if settings.mirror:
        x = -x

    inside = (np.abs(x) <= 1.0) & (np.abs(y) <= 1.0) & (rho < math.pi - 1e-6)
    x = np.where(inside, x, 0.0)
    y = np.where(inside, y, 0.0)

    lum = _bilinear(image_map.gray, x, y)
    cover = _bilinear(image_map.alpha, x, y)

    if settings.edge_feather > 0.01:
        d_x = (1.0 - np.abs(x)) * half_w
        d_y = (1.0 - np.abs(y)) * half_h
        d = np.minimum(d_x, d_y)
        feather = _smoothstep(0.0, math.radians(settings.edge_feather), d)
    else:
        feather = inside.astype(np.float64)

    cover = cover * feather * inside
    lum = lum * inside
    return lum.reshape(dirs.shape[:-1]), cover.reshape(dirs.shape[:-1])


def _equirect_sample(
    dirs: np.ndarray, settings: Settings, image_map: ImageMap
) -> tuple[np.ndarray, np.ndarray]:
    flat = dirs.reshape(-1, 3)
    theta = np.arccos(np.clip(flat[:, 2], -1.0, 1.0))
    lon = np.arctan2(flat[:, 1], flat[:, 0])
    delta = (lon - FRONT_LON - math.radians(settings.roll) + math.pi) % (2.0 * math.pi) - math.pi

    half_w = math.radians(settings.picture_width / 2.0)
    half_h = math.radians(settings.picture_height / 2.0)
    x = delta / half_w
    y = (math.pi / 2.0 - theta) / half_h
    if settings.mirror:
        x = -x

    inside = (np.abs(x) <= 1.0) & (np.abs(y) <= 1.0)
    x = np.where(inside, x, 0.0)
    y = np.where(inside, y, 0.0)

    lum = _bilinear(image_map.gray, x, y)
    cover = _bilinear(image_map.alpha, x, y)

    if settings.edge_feather > 0.01:
        d_x = (1.0 - np.abs(x)) * half_w
        d_y = (1.0 - np.abs(y)) * half_h
        d = np.minimum(d_x, d_y)
        feather = _smoothstep(0.0, math.radians(settings.edge_feather), d)
        if settings.picture_width >= 359.5:
            feather = np.where(np.abs(y) < 1.0, 1.0, feather)
        if settings.picture_height >= 179.5:
            feather = np.where(np.abs(x) < 1.0, 1.0, feather)
    else:
        feather = inside.astype(np.float64)

    cover = cover * feather * inside
    lum = lum * inside
    return lum.reshape(dirs.shape[:-1]), cover.reshape(dirs.shape[:-1])


def sample_photo(
    dirs: np.ndarray, settings: Settings, image_map: ImageMap
) -> tuple[np.ndarray, np.ndarray]:
    """Return luminance and photo coverage for each direction."""
    if settings.placement == "full":
        return _equirect_sample(dirs, settings, image_map)

    lum, cover = _patch_sample(dirs, FRONT, FRONT_RIGHT, UP, settings, image_map)
    if settings.placement == "front_back":
        lum2, cover2 = _patch_sample(dirs, BACK, BACK_RIGHT, UP, settings, image_map)
        lum = lum * (1.0 - cover2) + lum2 * cover2
        cover = cover + cover2 * (1.0 - cover)
    return lum, cover


# --------------------------------------------------------------------------
# Thickness
# --------------------------------------------------------------------------
def hole_bands(settings: Settings) -> tuple[float, float]:
    """Theta of the outer collar rims (radians from +Z)."""
    outer_r = settings.outer_radius
    top = math.asin(min(0.999999, (settings.top_hole / 2.0 + settings.collar_wall) / outer_r))
    bottom = math.pi - math.asin(
        min(0.999999, (settings.bottom_hole / 2.0 + settings.collar_wall) / outer_r)
    )
    return top, bottom


def thickness_map(
    theta: np.ndarray,
    dirs: np.ndarray,
    settings: Settings,
    image_map: ImageMap,
    top_rim: float | None = None,
    bottom_rim: float | None = None,
) -> np.ndarray:
    """Wall thickness for every direction, with solid reinforcement at rims."""
    lum, cover = sample_photo(dirs, settings, image_map)

    photo_t = settings.max_thickness - (
        settings.max_thickness - settings.min_thickness
    ) * lum
    thickness = settings.base_thickness * (1.0 - cover) + photo_t * cover

    # Fade to full thickness around openings/rims so the collars meet a
    # perfect surface and the rims stay strong.
    margin = math.radians(settings.hole_margin)
    if top_rim is not None:
        near_top = theta < top_rim + margin
        if np.any(near_top):
            w_top = 1.0 - _smoothstep(top_rim, top_rim + margin, theta)
            thickness = np.where(
                near_top,
                thickness * (1.0 - w_top) + settings.max_thickness * w_top,
                thickness,
            )
    if bottom_rim is not None:
        near_bottom = theta > bottom_rim - margin
        if np.any(near_bottom):
            w_bot = _smoothstep(bottom_rim - margin, bottom_rim, theta)
            thickness = np.where(
                near_bottom,
                thickness * (1.0 - w_bot) + settings.max_thickness * w_bot,
                thickness,
            )

    return np.clip(thickness, settings.min_thickness, settings.max_thickness)


def sphere_rims(settings: Settings) -> tuple[float, float]:
    return hole_bands(settings)


def dome_rims(settings: Settings) -> tuple[float, float]:
    rb = settings.outer_radius
    top_out = settings.top_hole / 2.0 + settings.collar_wall
    top = math.asin(min(0.999999, top_out / rb))
    return top, math.pi / 2.0


# --------------------------------------------------------------------------
# Flat / curved plaque sampling
# --------------------------------------------------------------------------
def _panel_sample(
    px: np.ndarray, py: np.ndarray, settings: Settings, image_map: ImageMap
) -> tuple[np.ndarray, np.ndarray]:
    """Sample the photo at panel-normalised coords (x right, y up)."""
    if settings.roll:
        r = math.radians(settings.roll)
        cr, sr = math.cos(r), math.sin(r)
        px, py = px * cr - py * sr, px * sr + py * cr
    if settings.mirror:
        px = -px

    inside = (np.abs(px) <= 1.0) & (np.abs(py) <= 1.0)
    sx = np.where(inside, px, 0.0)
    sy = np.where(inside, py, 0.0)

    lum = _bilinear(image_map.gray, sx, sy)
    cover = _bilinear(image_map.alpha, sx, sy)

    feather_mm = settings.panel_edge_feather
    if feather_mm > 0.01:
        half_w = settings.panel_inner_width / 2.0
        half_h = settings.panel_inner_height / 2.0
        d = np.minimum((1.0 - np.abs(px)) * half_w, (1.0 - np.abs(py)) * half_h)
        feather = _smoothstep(0.0, feather_mm, d)
    else:
        feather = inside.astype(np.float64)

    cover = cover * feather * inside
    lum = lum * inside
    return lum, cover


def panel_thickness(
    x: np.ndarray, z: np.ndarray, settings: Settings, image_map: ImageMap
) -> np.ndarray:
    """Wall thickness at plaque coordinates x (mm) and z (mm from the bed)."""
    inner_w = settings.panel_inner_width
    inner_h = settings.panel_inner_height
    z_center = settings.stand_height + settings.panel_margin + inner_h / 2.0
    px = np.asarray(x, dtype=np.float64) / max(1e-6, inner_w / 2.0)
    py = (np.asarray(z, dtype=np.float64) - z_center) / max(1e-6, inner_h / 2.0)
    lum, cover = _panel_sample(px, py, settings, image_map)

    photo_t = settings.max_thickness - (
        settings.max_thickness - settings.min_thickness
    ) * lum
    thickness = settings.base_thickness * (1.0 - cover) + photo_t * cover
    return np.clip(thickness, settings.min_thickness, settings.max_thickness)


def _texture_pair(thickness: np.ndarray, settings: Settings) -> tuple[bytes, bytes]:
    relief = (thickness - settings.min_thickness) / max(
        1e-6, settings.max_thickness - settings.min_thickness
    )
    relief_img = Image.fromarray((np.clip(relief, 0, 1) * 255).astype(np.uint8), "L")
    glow = _transmission(thickness, settings)
    glow_img = Image.fromarray((glow * 255).astype(np.uint8), "L")

    out = []
    for img in (relief_img, glow_img):
        buf = io.BytesIO()
        img.save(buf, format="PNG", optimize=True)
        out.append(buf.getvalue())
    return out[0], out[1]


# --------------------------------------------------------------------------
# Preview textures
# --------------------------------------------------------------------------
def _transmission(thickness: np.ndarray, settings: Settings) -> np.ndarray:
    k = 1.6
    lo = math.exp(-k * settings.min_thickness)
    hi = math.exp(-k * settings.max_thickness)
    return np.clip((np.exp(-k * thickness) - hi) / max(1e-6, lo - hi), 0.0, 1.0)


def sphere_textures(
    settings: Settings, image_map: ImageMap, width: int = 1024
) -> tuple[bytes, bytes]:
    """Build equirectangular relief and glow textures for the spherical preview."""
    height = max(64, width // 2)
    dirs, theta = equirect_directions(width, height)
    thickness = thickness_map(
        theta, dirs, settings, image_map, *sphere_rims(settings)
    )
    return _texture_pair(thickness, settings)


def dome_textures(
    settings: Settings, image_map: ImageMap, width: int = 1024
) -> tuple[bytes, bytes]:
    """Equirectangular textures for the dome; the lower half is unused."""
    height = max(64, width // 2)
    dirs, theta = equirect_directions(width, height)
    thickness = thickness_map(
        theta, dirs, settings, image_map, *dome_rims(settings)
    )
    return _texture_pair(thickness, settings)


def panel_textures(
    settings: Settings, image_map: ImageMap, width: int = 1024
) -> tuple[bytes, bytes]:
    """Relief and glow for the full plaque face (u across, v up)."""
    height = max(64, int(round(width * settings.panel_total_height / settings.panel_width)))
    u = (np.arange(width, dtype=np.float64) + 0.5) / width
    v = (np.arange(height, dtype=np.float64) + 0.5) / height
    x = (u - 0.5) * settings.panel_width
    z = v * settings.panel_total_height
    xx, zz = np.meshgrid(x, z, indexing="xy")
    thickness = panel_thickness(xx, zz, settings, image_map)
    return _texture_pair(thickness, settings)


def body_textures(
    settings: Settings, image_map: ImageMap, width: int = 1024
) -> tuple[bytes, bytes]:
    """Preview textures in the parameterisation used by the 3D viewer."""
    if settings.is_panel:
        return panel_textures(settings, image_map, width=width)
    if settings.body == "dome":
        return dome_textures(settings, image_map, width=width)
    return sphere_textures(settings, image_map, width=width)
