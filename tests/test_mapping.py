"""Projection and image-mapping orientation tests."""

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
    equirect_directions,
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
