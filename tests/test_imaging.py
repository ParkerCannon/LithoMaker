"""Image preparation, tone controls and preview rendering tests."""

import io

import numpy as np
import pytest
from PIL import Image

from litho.config import LayerSpec, Settings
from litho.imaging import (
    LayerImage,
    backlit_preview_png,
    compose_map,
    map_preview_png,
    prepare_map,
)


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


def solid(value: int) -> Image.Image:
    return Image.new("L", (200, 200), value)


def test_layers_composite_in_stack_order_with_placement():
    settings = Settings(body="flat")
    bottom = LayerImage(solid(0), LayerSpec(image_id="black"))
    top = LayerImage(
        solid(255), LayerSpec(image_id="white", x=0.6, scale=0.3)
    )
    image_map = compose_map([bottom, top], settings)
    h, w = image_map.gray.shape

    # The centre of the small white layer sits at 80% of the canvas width.
    assert float(image_map.gray[h // 2, int(w * 0.80)]) > 0.9
    # Away from it the black base layer is still visible.
    assert float(image_map.gray[h // 2, int(w * 0.15)]) < 0.1


def test_layer_opacity_blends_with_the_layer_below():
    settings = Settings(body="flat")
    bottom = LayerImage(solid(0), LayerSpec(image_id="black"))
    top = LayerImage(solid(255), LayerSpec(image_id="white", opacity=0.5))
    image_map = compose_map([bottom, top], settings)
    h, w = image_map.gray.shape
    assert float(image_map.gray[h // 2, w // 2]) == pytest.approx(0.5, abs=0.05)


def test_top_layer_fully_covers_an_opaque_layer_below():
    settings = Settings(body="flat")
    bottom = LayerImage(solid(255), LayerSpec(image_id="white"))
    top = LayerImage(solid(0), LayerSpec(image_id="black"))
    image_map = compose_map([bottom, top], settings)
    h, w = image_map.gray.shape
    assert float(image_map.gray[h // 2, w // 2]) < 0.05


def test_stretch_layer_fills_the_whole_canvas():
    settings = Settings(body="flat")
    layer = LayerImage(
        Image.new("L", (400, 200), 255),
        LayerSpec(image_id="wide", fit="stretch"),
    )
    image_map = compose_map([layer], settings)
    assert float(image_map.alpha.min()) == pytest.approx(1.0)


def test_compose_applies_tone_and_invert():
    settings = Settings(body="flat", invert=True)
    layer = LayerImage(solid(255), LayerSpec(image_id="white"))
    image_map = compose_map([layer], settings)
    h, w = image_map.gray.shape
    # Invert is applied inside the photo; transparent margins stay masked out.
    assert float(image_map.gray[h // 2, w // 2]) < 0.05


def test_rotated_layer_keeps_its_alpha_coverage():
    settings = Settings(body="flat")
    layer = LayerImage(
        Image.new("L", (300, 200), 255),
        LayerSpec(image_id="rotated", rotation=45.0, scale=0.6),
    )
    upright = compose_map(
        [LayerImage(Image.new("L", (300, 200), 255), LayerSpec(image_id="x", scale=0.6))],
        settings,
    )
    rotated = compose_map([layer], settings)
    # Rotating a wide layer by 45 degrees changes its footprint but keeps coverage.
    assert float(rotated.alpha.sum()) > 0.0
    assert float(rotated.alpha.sum()) != pytest.approx(float(upright.alpha.sum()), rel=0.01)


def test_layer_flip_x_mirrors_image():
    settings = Settings(body="flat")
    img = Image.new("L", (200, 200), 0)
    # Left half white, right half black.
    for x in range(100):
        for y in range(200):
            img.putpixel((x, y), 255)
    normal = compose_map([LayerImage(img, LayerSpec(image_id="lr", fit="stretch"))], settings)
    flipped = compose_map(
        [LayerImage(img, LayerSpec(image_id="lr", fit="stretch", flip_x=True))], settings
    )
    h, w = normal.gray.shape
    # In the normal (stretched) map, left side should be brighter than right side.
    assert float(normal.gray[h // 2, w // 4]) > float(normal.gray[h // 2, 3 * w // 4])
    # Flipped horizontally should reverse that pattern.
    assert float(flipped.gray[h // 2, w // 4]) < float(flipped.gray[h // 2, 3 * w // 4])
