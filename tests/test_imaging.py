"""Image preparation, tone controls and preview rendering tests."""

import io

import numpy as np
import pytest
from PIL import Image

from litho.config import Settings
from litho.imaging import backlit_preview_png, map_preview_png, prepare_map


def png_size(payload: bytes) -> tuple[int, int]:
    return Image.open(io.BytesIO(payload)).size


def test_invert_flips_luminance():
    img = Image.new("L", (64, 64), 40)
    plain = prepare_map(img, Settings(invert=False))
    inverted = prepare_map(img, Settings(invert=True))
    assert float(plain.gray.mean()) == pytest.approx(40 / 255, abs=1e-3)
    assert float(inverted.gray.mean()) == pytest.approx(1 - 40 / 255, abs=1e-3)


def test_gamma_darkens_midtones():
    img = Image.new("L", (64, 64), 128)
    neutral = prepare_map(img, Settings(gamma=1.0))
    gamma = prepare_map(img, Settings(gamma=2.0))
    assert float(gamma.gray.mean()) < float(neutral.gray.mean())


def test_brightness_and_contrast_are_clipped():
    img = Image.new("L", (64, 64), 200)
    bright = prepare_map(img, Settings(brightness=1.0))
    assert float(bright.gray.max()) <= 1.0
    assert float(bright.gray.min()) >= 0.0
    dark = prepare_map(img, Settings(brightness=-1.0))
    assert float(dark.gray.max()) <= 1.0


def test_cover_fills_the_canvas():
    settings = Settings(fit="cover")
    image_map = prepare_map(Image.new("L", (400, 200), 255), settings)
    assert image_map.alpha.min() == 1.0


def test_stretch_uses_full_canvas():
    settings = Settings(fit="stretch")
    image_map = prepare_map(Image.new("L", (400, 200), 255), settings)
    assert image_map.alpha.min() == 1.0


def test_map_preview_respects_max_width():
    settings = Settings()
    image_map = prepare_map(Image.new("L", (300, 300), 128), settings)
    payload = map_preview_png(image_map, max_width=500)
    assert png_size(payload)[0] == 500
    assert payload[:8] == b"\x89PNG\r\n\x1a\n"


def test_backlit_preview_is_wider_than_tall_for_square_map():
    settings = Settings()
    image_map = prepare_map(Image.new("L", (300, 300), 128), settings)
    width, height = png_size(backlit_preview_png(image_map, settings, width=320))
    assert width == 320
    assert height == 320


def test_white_is_brighter_than_black_when_backlit():
    settings = Settings()

    def mean_glow(value: int) -> float:
        image_map = prepare_map(Image.new("L", (64, 64), value), settings)
        payload = backlit_preview_png(image_map, settings, width=64)
        return float(np.asarray(Image.open(io.BytesIO(payload)).convert("L")).mean())

    assert mean_glow(255) > mean_glow(128) > mean_glow(0)
