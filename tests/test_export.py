"""ZIP export contents and print-note tests."""

import io
import struct
import zipfile

from PIL import Image

from litho.config import Settings
from litho.export import build_export_zip, print_notes, settings_text
from litho.imaging import prepare_map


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
