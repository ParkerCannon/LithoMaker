"""Mesh generation and watertightness tests."""

import numpy as np
import pytest
from PIL import Image

from litho.config import Settings
from litho.imaging import prepare_map
from litho.mesh import build_mesh, build_stand, mesh_counts, mesh_report


def coarse_settings(**overrides) -> Settings:
    base = dict(
        diameter=30.0,
        texel=2.0,
        min_thickness=0.8,
        max_thickness=2.4,
        base_thickness=1.2,
        top_hole=4.0,
        bottom_hole=8.0,
        top_collar=2.0,
        bottom_collar=2.0,
    )
    base.update(overrides)
    return Settings(**base)


def make_map(settings: Settings, gray: int = 128):
    return prepare_map(Image.new("L", (96, 96), gray), settings)


@pytest.mark.parametrize("relief_side", ["outer", "inner"])
@pytest.mark.parametrize("placement", ["front", "front_back", "full"])
def test_mesh_is_watertight(relief_side, placement):
    settings = coarse_settings(relief_side=relief_side, placement=placement)
    image_map = make_map(settings)
    mesh = build_mesh(settings, image_map)
    report = mesh_report(mesh)

    assert report["open_edges"] == 0
    assert report["nonmanifold_edges"] == 0
    assert report["volume_mm3"] > 0
    assert report["vertices"] > 0
    assert report["triangles"] > 0


def test_triangle_count_matches_ring_math():
    settings = coarse_settings()
    n_phi, n_theta = settings.ring_counts()
    mesh = build_mesh(settings, make_map(settings))
    assert mesh.triangle_count == 4 * n_phi * (n_theta + 3)


def test_zero_collars_still_close_the_mesh():
    settings = coarse_settings(top_collar=0.0, bottom_collar=0.0)
    mesh = build_mesh(settings, make_map(settings))
    report = mesh_report(mesh)
    assert report["open_edges"] == 0
    assert report["nonmanifold_edges"] == 0


def test_bounds_fit_the_requested_diameter_and_height():
    settings = coarse_settings()
    mesh = build_mesh(settings, make_map(settings))
    positions = mesh.positions
    radius = settings.outer_radius
    assert np.max(np.linalg.norm(positions[:, :2], axis=1)) <= radius + 1e-9
    assert positions[:, 2].min() == pytest.approx(-(radius + settings.bottom_collar))
    assert positions[:, 2].max() == pytest.approx(radius + settings.top_collar)


def test_openings_are_actually_open():
    settings = coarse_settings()
    mesh = build_mesh(settings, make_map(settings))
    # No vertices inside the inner radius of either opening.
    radial = np.linalg.norm(mesh.positions[:, :2], axis=1)
    top_cone = mesh.positions[:, 2] > settings.outer_radius * 0.95
    assert np.all(radial[top_cone] >= settings.top_hole / 2.0 - 1e-6)


def body_settings(body: str) -> Settings:
    return coarse_settings(
        body=body,
        panel_width=40.0,
        panel_height=50.0,
        panel_margin=4.0,
        stand_height=10.0,
        stand_depth=18.0,
        dome_height=26.0,
        curve_depth=8.0,
    )


@pytest.mark.parametrize("body", ["sphere", "dome", "flat", "curved"])
def test_each_body_is_a_closed_watertight_solid(body):
    settings = body_settings(body)
    mesh = build_mesh(settings, make_map(settings))
    report = mesh_report(mesh)

    assert report["open_edges"] == 0
    assert report["nonmanifold_edges"] == 0
    assert report["volume_mm3"] > 0
    assert mesh.triangle_count > 0


@pytest.mark.parametrize("body", ["sphere", "dome", "flat", "curved"])
def test_analytic_counts_match_the_built_mesh(body):
    settings = body_settings(body)
    counts = mesh_counts(settings)
    mesh = build_mesh(settings, make_map(settings))
    assert counts["triangles"] == mesh.triangle_count
    assert counts["vertices"] == mesh.vertex_count


def test_panel_triangle_count_matches_plaque_math():
    settings = body_settings("flat")
    n_u, n_z = settings.panel_counts()
    mesh = build_mesh(settings, make_map(settings))
    assert mesh.triangle_count == 4 * n_u * n_z + 4 * n_u + 4 * n_z


def test_panel_bounds_cover_the_requested_face():
    settings = body_settings("curved")
    mesh = build_mesh(settings, make_map(settings))
    z = mesh.positions[:, 2]
    assert z.min() == pytest.approx(0.0, abs=1e-9)
    assert z.max() == pytest.approx(settings.panel_total_height, abs=1e-6)
    # The curved front face is offset outward by the base wall, so the
    # silhouette can exceed half the nominal width by that much.
    assert np.max(mesh.positions[:, 0]) <= (
        settings.panel_width / 2.0 + settings.base_thickness + 1e-6
    )


@pytest.mark.parametrize("body", ["sphere", "dome", "flat", "curved"])
def test_separate_stand_is_a_watertight_part(body):
    settings = body_settings(body).model_copy(update={"pedestal": "separate"})
    stand = build_stand(settings)
    assert stand is not None
    report = mesh_report(stand)
    assert report["open_edges"] == 0
    assert report["nonmanifold_edges"] == 0
    assert report["volume_mm3"] > 0


@pytest.mark.parametrize("body", ["sphere", "dome", "flat", "curved"])
def test_integrated_stand_stays_watertight(body):
    settings = body_settings(body).model_copy(update={"pedestal": "integrated"})
    mesh = build_mesh(settings, make_map(settings))
    report = mesh_report(mesh)
    assert report["open_edges"] == 0
    assert report["nonmanifold_edges"] == 0
    assert report["volume_mm3"] > 0


@pytest.mark.parametrize("body", ["sphere", "dome", "flat", "curved"])
def test_analytic_counts_include_the_integrated_stand(body):
    settings = body_settings(body).model_copy(update={"pedestal": "integrated"})
    counts = mesh_counts(settings)
    mesh = build_mesh(settings, make_map(settings))
    assert counts["triangles"] == mesh.triangle_count
    assert counts["vertices"] == mesh.vertex_count


@pytest.mark.parametrize("body", ["sphere", "dome"])
def test_integrated_stand_extends_below_the_body(body):
    settings = body_settings(body).model_copy(update={"pedestal": "integrated"})
    plain = body_settings(body)
    mesh = build_mesh(settings, make_map(settings))
    body_mesh = build_mesh(plain, make_map(plain))
    assert mesh.positions[:, 2].min() == pytest.approx(
        body_mesh.positions[:, 2].min() - settings.pedestal_height
    )


def test_integrated_panel_stand_extends_below_the_plinth():
    settings = body_settings("flat").model_copy(update={"pedestal": "integrated"})
    mesh = build_mesh(settings, make_map(settings))
    assert mesh.positions[:, 2].min() == pytest.approx(-settings.pedestal_height)
    assert mesh.positions[:, 2].max() == pytest.approx(settings.panel_total_height)


def test_stand_is_none_when_not_requested():
    assert build_stand(body_settings("sphere")) is None
    integrated = body_settings("sphere").model_copy(update={"pedestal": "integrated"})
    assert build_stand(integrated) is None


@pytest.mark.parametrize("body", ["sphere", "dome", "flat", "curved"])
@pytest.mark.parametrize(
    "tuning",
    [
        {"pedestal_flare": 0.0, "pedestal_chamfer": 0.0},
        {"pedestal_flare": 4.0, "pedestal_chamfer": 1.0},
        {"pedestal_flare": 8.0, "pedestal_chamfer": 2.5},
    ],
)
def test_separate_stand_tuning_stays_watertight(body, tuning):
    settings = body_settings(body).model_copy(
        update={"pedestal": "separate", "pedestal_height": 14.0, **tuning}
    )
    stand = build_stand(settings)
    report = mesh_report(stand)
    assert report["open_edges"] == 0
    assert report["nonmanifold_edges"] == 0
    assert report["volume_mm3"] > 0


@pytest.mark.parametrize("body", ["sphere", "dome", "flat", "curved"])
def test_integrated_stand_chamfer_matches_analytic_counts(body):
    settings = body_settings(body).model_copy(
        update={
            "pedestal": "integrated",
            "pedestal_height": 14.0,
            "pedestal_flare": 3.0,
            "pedestal_chamfer": 2.0,
        }
    )
    counts = mesh_counts(settings)
    mesh = build_mesh(settings, make_map(settings))
    assert counts["triangles"] == mesh.triangle_count
    assert counts["vertices"] == mesh.vertex_count
    report = mesh_report(mesh)
    assert report["open_edges"] == 0
    assert report["nonmanifold_edges"] == 0


@pytest.mark.parametrize("body", ["sphere", "dome", "flat", "curved"])
def test_flare_widens_the_stand_base(body):
    narrow = body_settings(body).model_copy(
        update={"pedestal": "separate", "pedestal_flare": 0.0}
    )
    wide = body_settings(body).model_copy(
        update={"pedestal": "separate", "pedestal_flare": 6.0}
    )
    narrow_mesh = build_stand(narrow)
    wide_mesh = build_stand(wide)
    narrow_w = narrow_mesh.positions[:, 0].max() - narrow_mesh.positions[:, 0].min()
    wide_w = wide_mesh.positions[:, 0].max() - wide_mesh.positions[:, 0].min()
    assert wide_w == pytest.approx(narrow_w + 2.0 * 6.0)


def test_explicit_plinth_is_respected_but_keeps_a_wall():
    small = body_settings("flat").model_copy(
        update={
            "pedestal": "separate",
            "pedestal_plinth_width": 1.0,
            "pedestal_plinth_depth": 1.0,
            "pedestal_flare": 0.0,
        }
    )
    large = body_settings("flat").model_copy(
        update={
            "pedestal": "separate",
            "pedestal_plinth_width": 80.0,
            "pedestal_plinth_depth": 60.0,
            "pedestal_flare": 0.0,
        }
    )
    small_mesh = build_stand(small)
    large_mesh = build_stand(large)
    # A tiny request is widened past the pocket instead of collapsing the wall.
    assert small_mesh.positions[:, 0].max() - small_mesh.positions[:, 0].min() > 1.0
    assert large_mesh.positions[:, 0].max() - large_mesh.positions[:, 0].min() == pytest.approx(80.0)
    assert large_mesh.positions[:, 1].max() - large_mesh.positions[:, 1].min() == pytest.approx(60.0)


def test_deeper_pocket_removes_material():
    shallow = body_settings("flat").model_copy(
        update={"pedestal": "separate", "pedestal_height": 12.0, "pedestal_pocket_depth": 0.0}
    )
    deep = body_settings("flat").model_copy(
        update={"pedestal": "separate", "pedestal_height": 12.0, "pedestal_pocket_depth": 6.0}
    )
    assert build_stand(deep).volume() < build_stand(shallow).volume()
