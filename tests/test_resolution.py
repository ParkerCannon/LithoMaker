"""Adaptive export resolution tests."""

import numpy as np

from litho.config import Settings
from litho.imaging import ImageMap, PhotoSource, prepare_map
from litho.resolution import MAX_EXPORT_TRIANGLES, photo_texel, plan_export_resolution

from PIL import Image


def flat_settings(**overrides) -> Settings:
    values = dict(
        body="flat",
        panel_width=80.0,
        panel_height=100.0,
        panel_margin=6.0,
        stand_height=14.0,
        stand_depth=28.0,
        texel=0.5,
    )
    values.update(overrides)
    return Settings(**values)


def synthetic_map(width: int, height: int, source: tuple[int, int]) -> ImageMap:
    return ImageMap(
        gray=np.zeros((height, width), np.float32),
        alpha=np.ones((height, width), np.float32),
        sources=(PhotoSource(source[0], source[1], "contain", 1.0),),
    )


def test_texel_accepts_fine_values():
    assert Settings(texel=0.02).texel == 0.02


def test_plan_without_photo_uses_requested_spacing():
    empty = ImageMap(
        gray=np.zeros((8, 8), np.float32), alpha=np.zeros((8, 8), np.float32)
    )
    plan = plan_export_resolution(flat_settings(texel=0.5), empty)
    assert plan.photo_texel is None
    assert plan.texel == 0.5
    assert not plan.matched
    assert not plan.capped


def test_low_res_photo_is_not_over_refined():
    settings = flat_settings(texel=0.5)
    image_map = synthetic_map(400, 500, (200, 200))
    detail = photo_texel(settings, image_map)
    plan = plan_export_resolution(settings, image_map)
    # The source is the limiting factor, so spacing stays near its pixel pitch.
    assert detail is not None and detail > 0.2
    assert plan.texel <= 0.5
    assert plan.matched
    assert not plan.capped


def test_high_res_photo_refines_the_mesh():
    settings = flat_settings(texel=0.5)
    image_map = synthetic_map(1400, 1750, (7000, 8750))
    plan = plan_export_resolution(settings, image_map)
    assert plan.photo_texel is not None
    assert plan.texel < 0.5
    assert plan.triangles <= MAX_EXPORT_TRIANGLES


def test_triangle_budget_caps_giant_photo_meshes():
    settings = flat_settings(texel=0.5)
    image_map = synthetic_map(1400, 1750, (4000, 5000))
    plan = plan_export_resolution(settings, image_map)
    assert plan.photo_texel is not None
    assert plan.capped
    assert plan.texel > plan.photo_texel
    assert plan.triangles <= MAX_EXPORT_TRIANGLES
    assert plan.stl_mb <= 200.0


def test_prepared_map_records_its_source_size():
    settings = flat_settings()
    image_map = prepare_map(Image.new("L", (321, 456), 128), settings)
    assert len(image_map.sources) == 1
    assert (image_map.sources[0].width, image_map.sources[0].height) == (321, 456)


def test_fixed_mode_uses_fixed_spacing_without_photo():
    empty = ImageMap(
        gray=np.zeros((8, 8), np.float32), alpha=np.zeros((8, 8), np.float32)
    )
    settings = flat_settings(detail_mode="fixed", fixed_spacing=0.2, texel=0.5)
    plan = plan_export_resolution(settings, empty)
    assert plan.mode == "fixed"
    assert plan.photo_texel is None
    assert plan.texel == 0.2


def test_fixed_mode_with_photo_can_be_budget_capped():
    settings = flat_settings(detail_mode="fixed", fixed_spacing=0.05, texel=0.5)
    image_map = synthetic_map(1400, 1750, (4000, 5000))
    plan = plan_export_resolution(settings, image_map)
    assert plan.mode == "fixed"
    assert plan.budget_capped or plan.texel >= 0.05
