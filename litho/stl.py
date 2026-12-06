"""Binary STL output and the thickness calibration coupon."""

from __future__ import annotations

import struct

import numpy as np

from .mesh import Mesh

_HEADER = b"LithoOrb binary STL - units: mm".ljust(80, b" ")
_STL_DTYPE = np.dtype(
    [
        ("normal", "<f4", (3,)),
        ("v0", "<f4", (3,)),
        ("v1", "<f4", (3,)),
        ("v2", "<f4", (3,)),
        ("attr", "<u2"),
    ]
)


def mesh_to_stl_bytes(mesh: Mesh) -> bytes:
    v0 = mesh.positions[mesh.faces[:, 0]]
    v1 = mesh.positions[mesh.faces[:, 1]]
    v2 = mesh.positions[mesh.faces[:, 2]]

    normals = np.cross(v1 - v0, v2 - v0)
    lengths = np.linalg.norm(normals, axis=1)
    good = lengths > 1e-12
    normals[good] /= lengths[good, None]
    normals[~good] = (0.0, 0.0, 1.0)

    record = np.zeros(mesh.triangle_count, dtype=_STL_DTYPE)
    record["normal"] = normals
    record["v0"] = v0
    record["v1"] = v1
    record["v2"] = v2

    return _HEADER + struct.pack("<I", mesh.triangle_count) + record.tobytes()


def _box(
    x0: float, x1: float, y0: float, y1: float, z0: float, z1: float
) -> tuple[np.ndarray, np.ndarray]:
    verts = np.array(
        [
            [x0, y0, z0],
            [x1, y0, z0],
            [x1, y1, z0],
            [x0, y1, z0],
            [x0, y0, z1],
            [x1, y0, z1],
            [x1, y1, z1],
            [x0, y1, z1],
        ],
        dtype=np.float64,
    )
    faces = np.array(
        [
            [0, 2, 1], [0, 3, 2],  # bottom (-Z)
            [4, 5, 6], [4, 6, 7],  # top (+Z)
            [0, 1, 5], [0, 5, 4],  # front (-Y)
            [1, 2, 6], [1, 6, 5],  # right (+X)
            [2, 3, 7], [2, 7, 6],  # back (+Y)
            [3, 0, 4], [3, 4, 7],  # left (-X)
        ],
        dtype=np.int32,
    )
    return verts, faces


def calibration_stl_bytes(tile: float = 12.0, gap: float = 4.0) -> bytes:
    """A row of tiles from 0.4 to 3.2 mm thick, for picking wall settings."""
    thicknesses = [round(0.4 + 0.4 * i, 1) for i in range(8)]
    positions = []
    faces = []
    offset = 0
    for index, thickness in enumerate(thicknesses):
        x0 = index * (tile + gap)
        verts, box_faces = _box(x0, x0 + tile, -tile / 2.0, tile / 2.0, 0.0, thickness)
        positions.append(verts)
        faces.append(box_faces + offset)
        offset += verts.shape[0]

    mesh = Mesh(positions=np.concatenate(positions), faces=np.concatenate(faces))
    return mesh_to_stl_bytes(mesh)


CALIBRATION_THICKNESSES = [round(0.4 + 0.4 * i, 1) for i in range(8)]
