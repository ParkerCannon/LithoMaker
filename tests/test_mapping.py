"""Projection and image-mapping orientation tests."""

import io
import math

import numpy as np
import pytest
from PIL import Image, ImageDraw

from litho.config import Settings
from litho.imaging import prepare_map
from litho.mapping import (
    FRONT,
    FRONT_RIGHT,
    UP,
    body_textures,
    equirect_directions,
    panel_thickness,
    sample_photo,
    thickness_map,
)

HALF = math.radians(55.0)


def direction_at(x: float, y: float) -> np.ndarray:
    """Direction for normalised photo coords (x right, y up) in front mode."""
    a = x * HALF
    b = y * HALF
    rho = math.hypot(a, b)
    if rho < 1e-12:
        return FRONT.copy()
    tangent = (FRONT_RIGHT * a + UP * b) / rho
    return FRONT * math.cos(rho) + tangent * math.sin(rho)


def quadrant_image() -> Image.Image:
    """Black TL, dark-grey TR, light-grey BL, white BR."""
    img = Image.new("L", (200, 200), 255)
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, 99, 99], fill=0)
    draw.rectangle([100, 0, 199, 99], fill=64)
    draw.rectangle([0, 100, 99, 199], fill=192)
    # BR stays white.
    return img


def thickness_at(settings: Settings, image_map, x: float, y: float) -> float:
    d = direction_at(x, y)
    theta = np.array([math.acos(float(np.clip(d[2], -1.0, 1.0)))])
    return float(thickness_map(theta, d[None, :], settings, image_map)[0])


def test_photo_orientation_is_upright_and_not_mirrored():
    s = Settings()
    image_map = prepare_map(quadrant_image(), s)

    tl = thickness_at(s, image_map, -0.5, 0.5)
    tr = thickness_at(s, image_map, 0.5, 0.5)
    bl = thickness_at(s, image_map, -0.5, -0.5)
    br = thickness_at(s, image_map, 0.5, -0.5)

    # Black means thick, white means thin.
    assert tl == pytest.approx(s.max_thickness, abs=0.02)
    assert br == pytest.approx(s.min_thickness, abs=0.02)
    assert tl > tr > bl > br > s.min_thickness - 1e-6


def test_front_only_ignores_the_back():
    s = Settings(placement="front", edge_softness=0.0)
    image_map = prepare_map(quadrant_image(), s)
    back = np.array([[0.0, 1.0, 0.0]])
    lum, cover = sample_photo(back, s, image_map)
    assert cover[0] == 0.0
    assert lum[0] == 0.0


def test_front_back_covers_the_back():
    s = Settings(placement="front_back", edge_softness=0.0)
    image_map = prepare_map(quadrant_image(), s)
    back = np.array([[0.0, 1.0, 0.0]])
    _, cover = sample_photo(back, s, image_map)
    assert cover[0] == pytest.approx(1.0, abs=1e-6)


def test_mirror_swaps_left_and_right():
    img = Image.new("L", (200, 200), 255)
    ImageDraw.Draw(img).rectangle([0, 0, 99, 199], fill=0)  # left half black

    plain = Settings(mirror=False)
    mirrored = Settings(mirror=True)
    map_plain = prepare_map(img, plain)
    map_mirrored = prepare_map(img, mirrored)

    left_plain = thickness_at(plain, map_plain, -0.6, 0.0)
    left_mirror = thickness_at(mirrored, map_mirrored, -0.6, 0.0)
    assert left_plain > left_mirror


def test_roll_rotates_the_photo():
    img = Image.new("L", (200, 200), 255)
    ImageDraw.Draw(img).rectangle([0, 0, 199, 99], fill=0)  # top half black

    plain = Settings(roll=0, edge_softness=0.0)
    rolled = Settings(roll=90, edge_softness=0.0)
    map_plain = prepare_map(img, plain)
    map_rolled = prepare_map(img, rolled)

    top_plain = thickness_at(plain, map_plain, 0.0, 0.6)
    top_rolled = thickness_at(rolled, map_rolled, 0.0, 0.6)
    assert top_plain > top_rolled


def test_full_360_equirect_covers_every_longitude():
    s = Settings(
        placement="full",
        picture_width=360,
        picture_height=180,
        edge_softness=0.0,
    )
    image_map = prepare_map(Image.new("L", (360, 180), 128), s)
    dirs, _ = equirect_directions(48, 24)
    _, cover = sample_photo(dirs, s, image_map)
    # Ignore the exact poles, where longitude is undefined.
    assert cover[1:-1].min() > 0.99


def test_contain_letterboxes_and_alpha_follows_photo():
    s = Settings(picture_width=110, picture_height=110)
    image_map = prepare_map(Image.new("L", (400, 200), 255), s)
    h, w = image_map.alpha.shape
    assert image_map.alpha[0].max() == 0.0  # transparent top margin
    assert image_map.alpha[h // 2].min() == 1.0  # filled middle row
    assert image_map.gray.shape == image_map.alpha.shape


def plaque_settings(**overrides) -> Settings:
    base = dict(
        body="flat",
        panel_width=80.0,
        panel_height=100.0,
        panel_margin=6.0,
        base_height=14.0,
        foot_depth=28.0,
        edge_softness=0.0,
    )
    base.update(overrides)
    return Settings(**base)


def panel_thickness_at(settings: Settings, image_map, fx: float, fy: float) -> float:
    """Sample the plaque face at normalised photo coords (fx, fy)."""
    z_center = (
        settings.base_height
        + settings.panel_margin
        + settings.panel_inner_height / 2.0
    )
    x = fx * settings.panel_inner_width / 2.0
    z = z_center + fy * settings.panel_inner_height / 2.0
    return float(panel_thickness(np.array([x]), np.array([z]), settings, image_map)[0])


def test_panel_photo_orientation_is_upright_and_not_mirrored():
    s = plaque_settings()
    image_map = prepare_map(quadrant_image(), s)

    tl = panel_thickness_at(s, image_map, -0.5, 0.5)
    tr = panel_thickness_at(s, image_map, 0.5, 0.5)
    bl = panel_thickness_at(s, image_map, -0.5, -0.5)
    br = panel_thickness_at(s, image_map, 0.5, -0.5)

    assert tl == pytest.approx(s.max_thickness, abs=0.02)
    assert br == pytest.approx(s.min_thickness, abs=0.02)
    assert tl > tr > bl > br


def test_panel_mirror_swaps_left_and_right():
    s_plain = plaque_settings(mirror=False)
    s_mirror = plaque_settings(mirror=True)
    source = prepare_map(quadrant_image(), s_plain)
    left_plain = panel_thickness_at(s_plain, source, -0.6, 0.0)
    left_mirror = panel_thickness_at(s_mirror, source, -0.6, 0.0)
    assert left_plain > left_mirror


def test_curved_panel_accepts_the_same_photo_map():
    s = plaque_settings(body="curved", curve_depth=16.0)
    image_map = prepare_map(quadrant_image(), s)
    tl = panel_thickness_at(s, image_map, -0.5, 0.5)
    br = panel_thickness_at(s, image_map, 0.5, -0.5)
    assert tl > br


@pytest.mark.parametrize("body", ["sphere", "dome"])
def test_revolution_bodies_use_equirectangular_textures(body):
    s = Settings(body=body)
    image_map = prepare_map(Image.new("L", (64, 64), 128), s)
    relief, glow = body_textures(s, image_map, width=120)
    expected = (120, max(64, 120 // 2))
    assert Image.open(io.BytesIO(relief)).size == expected
    assert Image.open(io.BytesIO(glow)).size == expected


def test_panel_textures_cover_the_full_plaque_face():
    s = plaque_settings()
    image_map = prepare_map(Image.new("L", (64, 64), 128), s)
    relief, glow = body_textures(s, image_map, width=100)
    expected_height = int(round(100 * s.panel_total_height / s.panel_width))
    assert Image.open(io.BytesIO(relief)).size == (100, expected_height)
    assert Image.open(io.BytesIO(glow)).size == (100, expected_height)
