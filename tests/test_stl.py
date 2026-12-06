"""Binary STL and calibration coupon tests."""

import struct

import numpy as np
import pytest
from PIL import Image

from litho.config import Settings
from litho.imaging import prepare_map
from litho.mesh import Mesh, build_mesh, mesh_report
from litho.stl import CALIBRATION_THICKNESSES, calibration_stl_bytes, mesh_to_stl_bytes

RECORD = np.dtype(
    [
        ("normal", "<f4", (3,)),
        ("v0", "<f4", (3,)),
        ("v1", "<f4", (3,)),
        ("v2", "<f4", (3,)),
        ("attr", "<u2"),
    ]
)


def stl_triangles(data: bytes) -> np.ndarray:
    count = struct.unpack("<I", data[80:84])[0]
    assert len(data) == 84 + 50 * count
    return np.frombuffer(data[84:], dtype=RECORD, count=count)


def all_vertices(tris: np.ndarray) -> np.ndarray:
    return np.stack([tris["v0"], tris["v1"], tris["v2"]], axis=1).reshape(-1, 3)


def test_binary_stl_header_count_and_size():
    settings = Settings(
        diameter=30.0,
        texel=2.0,
        min_thickness=0.8,
        max_thickness=2.4,
        base_thickness=1.2,
        top_hole=4.0,
        bottom_hole=8.0,
    )
    image_map = prepare_map(Image.new("L", (64, 64), 128), settings)
    mesh = build_mesh(settings, image_map)
    data = mesh_to_stl_bytes(mesh)

    assert data[:8] == b"LithoOrb"
    assert struct.unpack("<I", data[80:84])[0] == mesh.triangle_count
    assert len(data) == 84 + 50 * mesh.triangle_count

    tris = stl_triangles(data)
    lengths = np.linalg.norm(tris["normal"], axis=1)
    assert np.allclose(lengths, 1.0, atol=1e-5)


def test_calibration_has_eight_tiles():
    data = calibration_stl_bytes()
    tris = stl_triangles(data)
    assert data[:8] == b"LithoOrb"
    assert len(tris) == 8 * 12

    z = all_vertices(tris)[:, 2]
    tops = sorted({round(float(v), 3) for v in np.unique(z) if v > 1e-6})
    assert tops == pytest.approx(CALIBRATION_THICKNESSES)
    assert min(z) == pytest.approx(0.0)


def test_calibration_is_watertight():
    tris = stl_triangles(calibration_stl_bytes())
    verts = all_vertices(tris)
    width = max(
        float(verts[:, 0].max() - verts[:, 0].min()),
        float(verts[:, 1].max() - verts[:, 1].min()),
    )
    # Each tile is 12 mm wide; every coordinate is within a single tile row.
    assert width < 8 * (12 + 4)
    faces = np.arange(len(verts), dtype=np.int32).reshape(-1, 3)
    report = mesh_report(Mesh(positions=verts.astype(np.float64), faces=faces))
    assert report["open_edges"] == 0
    assert report["nonmanifold_edges"] == 0
