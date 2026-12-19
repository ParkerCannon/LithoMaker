"""Settings validation and preset tests."""

import math

import pytest
from pydantic import ValidationError

from litho.config import PRESETS, Settings, preset_settings


def test_defaults_are_consistent():
    s = Settings()
    assert s.outer_radius == 30.0
    assert s.inner_radius == pytest.approx(27.079)
    assert s.min_thickness < s.base_thickness < s.max_thickness
    assert s.placement == "front"
    assert s.relief_side == "outer"
    assert s.nozzle == 0.4


def test_rejects_inverted_thickness_range():
    with pytest.raises(ValidationError):
        Settings(min_thickness=2.0, max_thickness=1.5)


def test_exposure_thickness_is_capped_at_3_1_mm():
    assert Settings(max_thickness=3.1).max_thickness == pytest.approx(3.1)
    with pytest.raises(ValidationError):
        Settings(max_thickness=3.2)


def test_base_thickness_is_clamped_into_range():
    s = Settings(min_thickness=1.0, max_thickness=2.0, base_thickness=0.4)
    assert s.base_thickness == 1.0
    s = Settings(min_thickness=1.0, max_thickness=2.0, base_thickness=5.0)
    assert s.base_thickness == 2.0


def test_rejects_hole_larger_than_sphere():
    with pytest.raises(ValidationError):
        Settings(diameter=30.0, max_thickness=1.0, top_hole=29.0)


def test_rejects_wall_thicker_than_radius():
    with pytest.raises(ValidationError):
        Settings(diameter=30.0, max_thickness=20.0)


def test_ring_counts_are_even_and_bounded():
    n_phi, n_theta = Settings().ring_counts()
    assert n_phi % 2 == 0
    assert 96 <= n_phi <= 1440
    assert 48 <= n_theta <= 720
    # Tighter spacing must not produce fewer rings.
    coarse = Settings(texel=2.0).ring_counts()
    fine = Settings(texel=0.25).ring_counts()
    assert fine[0] >= coarse[0]
    assert fine[1] >= coarse[1]


@pytest.mark.parametrize("name", sorted(PRESETS))
def test_presets_are_valid_settings(name):
    merged = Settings(**preset_settings(name))
    assert merged.diameter > 0
    assert merged.top_hole != merged.bottom_hole


def test_unknown_preset_raises_key_error():
    with pytest.raises(KeyError):
        preset_settings("does-not-exist")


def test_preset_settings_are_copies():
    first = preset_settings("ornament_ribbon")
    first["top_hole"] = 999
    assert preset_settings("ornament_ribbon")["top_hole"] == 8.0


def test_hole_bands_match_openings():
    from litho.mapping import hole_bands

    s = Settings()
    top, bottom = hole_bands(s)
    assert 0.0 < top < math.pi / 2
    assert math.pi / 2 < bottom < math.pi
    # The band sits outside the hole radius by exactly the collar wall.
    assert s.outer_radius * math.sin(top) == pytest.approx(
        s.top_hole / 2.0 + s.collar_wall
    )


def test_panel_derived_dimensions():
    s = Settings(
        body="flat",
        panel_width=80.0,
        panel_height=100.0,
        panel_margin=6.0,
        stand_height=14.0,
        pedestal="integrated",
    )
    assert s.is_panel
    assert s.panel_total_height == pytest.approx(114.0)
    assert s.panel_inner_width == pytest.approx(68.0)
    assert s.panel_inner_height == pytest.approx(88.0)
    assert s.map_aspect == pytest.approx(68.0 / 88.0)


def test_panel_without_a_stand_has_no_hidden_foot():
    s = Settings(body="flat", panel_height=100.0, stand_height=14.0, pedestal="none")
    assert s.panel_total_height == pytest.approx(114.0)
    assert s.ornament_height == pytest.approx(114.0)


def test_rejects_panel_that_is_too_small_for_the_margin():
    with pytest.raises(ValidationError):
        Settings(
            body="flat",
            panel_width=30.0,
            panel_height=30.0,
            panel_margin=12.0,
            stand_depth=10.0,
        )


def test_rejects_panel_with_a_shallow_foot():
    with pytest.raises(ValidationError):
        Settings(body="flat", pedestal="separate", stand_depth=1.0)


def test_rejects_excessive_panel_curve():
    with pytest.raises(ValidationError):
        Settings(body="curved", panel_width=40.0, curve_depth=100.0)


def test_panel_counts_scale_with_resolution():
    coarse = Settings(body="flat", texel=2.0).panel_counts()
    fine = Settings(body="flat", texel=0.25).panel_counts()
    assert fine[0] >= coarse[0]
    assert fine[1] >= coarse[1]
    assert coarse[0] >= 24 and coarse[1] >= 24


def test_stand_defaults_are_off():
    s = Settings()
    assert s.pedestal == "none"
    assert not s.has_pedestal
    assert s.pedestal_height == pytest.approx(8.0)
    assert s.assembled_height == pytest.approx(s.ornament_height)


def test_stand_seat_depth_uses_the_bottom_collar():
    s = Settings(pedestal="separate", pedestal_height=8.0, bottom_collar=3.0)
    assert s.pedestal_seat_depth == pytest.approx(3.0)

    no_collar = Settings(pedestal="separate", bottom_collar=0.0)
    assert no_collar.pedestal_seat_depth == 0.0

    short = Settings(pedestal="separate", pedestal_height=3.0, bottom_collar=3.0)
    assert short.pedestal_seat_depth == pytest.approx(1.5)


def test_panel_stand_always_has_a_shallow_seat():
    for body in ("flat", "curved"):
        s = Settings(body=body, pedestal="separate", bottom_collar=0.0)
        assert s.pedestal_seat_depth == pytest.approx(1.2)


def test_assembled_height_accounts_for_the_stand():
    sphere = Settings(pedestal="separate", pedestal_height=8.0, bottom_collar=3.0)
    assert sphere.assembled_height == pytest.approx(
        sphere.ornament_height + 8.0 - sphere.pedestal_seat_depth
    )
    fused = Settings(pedestal="integrated", pedestal_height=8.0)
    assert fused.assembled_height == pytest.approx(fused.ornament_height + 8.0)


def test_rejects_unknown_stand_mode():
    with pytest.raises(ValidationError):
        Settings(pedestal="floating")


def test_auto_size_and_stand_tuning_defaults():
    s = Settings()
    assert s.auto_size is False
    assert s.pedestal_flare == pytest.approx(0.0)
    assert s.pedestal_plinth_width == 0.0
    assert s.pedestal_plinth_depth == 0.0
    assert s.pedestal_pocket_depth == 0.0
    assert s.pedestal_chamfer == 0.0


def test_panel_pocket_depth_overrides_the_seat():
    s = Settings(body="flat", pedestal="separate", pedestal_height=10.0, pedestal_pocket_depth=4.0)
    assert s.pedestal_seat_depth == pytest.approx(4.0)
    # Never eat through the stand floor.
    clamped = Settings(
        body="flat", pedestal="separate", pedestal_height=10.0, pedestal_pocket_depth=9.9
    )
    assert clamped.pedestal_seat_depth == pytest.approx(9.0)


def test_round_stand_ignores_the_pocket_override():
    s = Settings(
        body="sphere",
        pedestal="separate",
        pedestal_height=10.0,
        bottom_collar=3.0,
        pedestal_pocket_depth=5.0,
    )
    assert s.pedestal_seat_depth == pytest.approx(3.0)


def test_rejects_pocket_deeper_than_the_stand():
    with pytest.raises(ValidationError):
        Settings(body="flat", pedestal="separate", pedestal_height=8.0, pedestal_pocket_depth=8.0)


def test_rejects_chamfer_taller_than_the_stand():
    with pytest.raises(ValidationError):
        Settings(pedestal="separate", pedestal_height=4.0, pedestal_chamfer=4.0)
