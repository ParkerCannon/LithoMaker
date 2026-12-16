"""ZIP export contents and print-note tests."""

import io
import struct
import zipfile

from PIL import Image

from litho.config import Settings
from litho.export import build_export_zip, print_notes, settings_text
from litho.imaging import prepare_map
from litho.mesh import build_stand
from litho.resolution import plan_export_resolution


def demo_export() -> tuple[bytes, Settings]:
    settings = Settings(
        diameter=30.0,
        texel=2.0,
        min_thickness=0.8,
        max_thickness=2.4,
        base_thickness=1.2,
        top_hole=4.0,
        bottom_hole=8.0,
    )
    image_map = prepare_map(Image.new("L", (96, 96), 128), settings)
    return build_export_zip(settings, image_map, "snowman.png"), settings


def test_zip_contains_every_expected_file():
    payload, _ = demo_export()
    with zipfile.ZipFile(io.BytesIO(payload)) as zf:
        names = set(zf.namelist())
        assert names == {
            "ornament.stl",
            "settings.txt",
            "preview.png",
            "photo_map.png",
            "calibration.stl",
            "source.txt",
        }
        assert zf.read("ornament.stl")[:8] == b"LithoOrb"
        assert zf.read("calibration.stl")[:8] == b"LithoOrb"
        assert zf.read("preview.png")[:8] == b"\x89PNG\r\n\x1a\n"
        assert zf.read("photo_map.png")[:8] == b"\x89PNG\r\n\x1a\n"
        assert "snowman.png" in zf.read("source.txt").decode()
        text = zf.read("settings.txt").decode()
        assert "Mesh point spacing:" in text
        assert "Mesh resolution" in text
        assert "Status:" in text


def test_zip_omits_source_txt_when_name_is_missing():
    settings = Settings(diameter=30.0, texel=2.0)
    image_map = prepare_map(Image.new("L", (64, 64), 128), settings)
    with zipfile.ZipFile(io.BytesIO(build_export_zip(settings, image_map))) as zf:
        assert "source.txt" not in zf.namelist()


def test_settings_text_round_trips_values():
    settings = Settings(diameter=48.0, placement="full", relief_side="inner")
    text = settings_text(settings)
    assert "diameter = 48.0" in text
    assert "placement = full" in text
    assert "relief_side = inner" in text
    assert "Eight 12 x 12 mm tiles" in text


def test_print_notes_mention_nozzle_and_layer_height():
    notes = print_notes(Settings(nozzle=0.4, layer_height=0.12))
    assert "0.40 mm" in notes
    assert "0.12 mm" in notes
    assert "Arachne" in notes


def test_ornament_stl_triangle_count_matches_mesh():
    payload, settings = demo_export()
    with zipfile.ZipFile(io.BytesIO(payload)) as zf:
        data = zf.read("ornament.stl")
    assert data[:8] == b"LithoOrb"
    count = struct.unpack("<I", data[80:84])[0]
    assert len(data) == 84 + 50 * count
    assert count > 1000


def plaque_settings() -> Settings:
    return Settings(
        body="flat",
        texel=2.0,
        min_thickness=0.8,
        max_thickness=2.4,
        base_thickness=1.2,
        panel_width=40.0,
        panel_height=50.0,
        panel_margin=4.0,
        stand_height=10.0,
        stand_depth=18.0,
    )


def test_print_notes_describe_each_body():
    panel = print_notes(plaque_settings())
    assert "Body:                flat" in panel
    assert "Panel width:" in panel
    assert "Panel depth:" in panel
    assert "Stand depth:" not in panel
    assert "Dome height:" not in panel

    footed = print_notes(plaque_settings().model_copy(update={"pedestal": "integrated"}))
    assert "Stand depth:" in footed
    assert "Stand height:" in footed

    dome = print_notes(Settings(body="dome", texel=2.0))
    assert "Body:                dome" in dome
    assert "Dome height:" in dome
    assert "Base diameter:" in dome

    curved = print_notes(plaque_settings().model_copy(update={"body": "curved"}))
    assert "Curve sagitta:" in curved


def test_curved_plaque_export_is_a_complete_zip():
    settings = plaque_settings().model_copy(update={"body": "curved", "curve_depth": 8.0})
    image_map = prepare_map(Image.new("L", (96, 96), 128), settings)
    payload = build_export_zip(settings, image_map, "plaque.png")
    with zipfile.ZipFile(io.BytesIO(payload)) as zf:
        names = set(zf.namelist())
        assert "ornament.stl" in names
        settings_text_data = zf.read("settings.txt").decode()
        assert "body = curved" in settings_text_data
        assert "Curve sagitta:" in settings_text_data
        data = zf.read("ornament.stl")
        assert data[:8] == b"LithoOrb"
        assert struct.unpack("<I", data[80:84])[0] > 1000


def test_separate_stand_adds_stand_stl():
    settings = Settings(pedestal="separate", diameter=30.0, texel=2.0)
    image_map = prepare_map(Image.new("L", (64, 64), 128), settings)
    payload = build_export_zip(settings, image_map)
    with zipfile.ZipFile(io.BytesIO(payload)) as zf:
        names = set(zf.namelist())
        assert "stand.stl" in names
        data = zf.read("stand.stl")
        assert data[:8] == b"LithoOrb"
        count = struct.unpack("<I", data[80:84])[0]
        export_settings = plan_export_resolution(settings, image_map).settings
        assert count == build_stand(export_settings).triangle_count
        assert "Stand" in zf.read("settings.txt").decode()


def test_integrated_stand_is_fused_into_the_ornament():
    settings = Settings(pedestal="integrated", diameter=30.0, texel=2.0)
    image_map = prepare_map(Image.new("L", (64, 64), 128), settings)
    payload = build_export_zip(settings, image_map)
    with zipfile.ZipFile(io.BytesIO(payload)) as zf:
        names = set(zf.namelist())
        assert "stand.stl" not in names
        text = zf.read("settings.txt").decode()
        assert "fused into ornament.stl" in text


def test_print_notes_describe_each_stand_mode():
    separate = print_notes(Settings(pedestal="separate"))
    assert "Stand" in separate
    assert "separate part (stand.stl)" in separate
    assert "Seat depth:" in separate

    integrated = print_notes(Settings(pedestal="integrated"))
    assert "fused into ornament.stl" in integrated
    assert "Assembled height:" in integrated

    assert "Stand\n" not in print_notes(Settings(pedestal="none"))


def test_stand_notes_describe_tuning():
    settings = plaque_settings().model_copy(
        update={
            "pedestal": "separate",
            "pedestal_flare": 3.0,
            "pedestal_chamfer": 1.5,
            "pedestal_plinth_width": 60.0,
        }
    )
    notes = print_notes(settings)
    assert "Pedestal flare:      3.0 mm" in notes
    assert "Pedestal chamfer:        1.5 mm" in notes
    assert "Plinth footprint:    60.0 mm x auto" in notes
