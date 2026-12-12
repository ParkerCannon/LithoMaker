"""Adaptive mesh resolution for export.

The mesh is sampled from the prepared photo map, so the STL can only show the
detail that survives that map.  The user's ``texel`` setting is treated as a
maximum spacing: for export it is refined down to the effective photo pixel
pitch, then clamped again so the STL stays a manageable size.

Effective photo pitch is the coarser of:

* the source photo's pixel pitch once placed on the surface, and
* the prepared map's pixel pitch.

Going finer than either cannot add detail, but going coarser than both throws
some away.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .config import Settings
from .imaging import ImageMap
from .mesh import mesh_counts

#: Never build a mesh finer than this, even if the photo map allows it.
MIN_EXPORT_TEXEL = 0.02

#: Upper bound on exported triangles (~200 MB binary STL).  This keeps huge
#: phone photos from turning into multi-gigabyte exports.
MAX_EXPORT_TRIANGLES = 4_000_000


@dataclass(frozen=True)
class ResolutionPlan:
    """Settings and diagnostics for one export-resolution decision."""

    settings: Settings
    texel: float
    photo_texel: float | None
    map_texel: float | None
    requested_texel: float
    matched: bool
    capped: bool
    triangles: int
    stl_mb: float


def _patch_mm(settings: Settings) -> tuple[float, float]:
    """Physical width/height covered by the photo map, in millimetres."""
    if settings.is_panel:
        return settings.panel_inner_width, settings.panel_inner_height
    radius = settings.outer_radius
    return (
        math.radians(settings.picture_width) * radius,
        math.radians(settings.picture_height) * radius,
    )


def _source_pitch(settings: Settings, source) -> float:
    """Millimetres per source pixel at its placed size."""
    patch_w, patch_h = _patch_mm(settings)
    width = max(1, int(source.width))
    height = max(1, int(source.height))
    fit = source.fit or settings.fit
    scale = settings.zoom if source.scale is None else source.scale
    scale = max(0.01, float(scale))

    if fit == "stretch":
        return min(patch_w / width, patch_h / height) * scale
    if fit == "cover":
        base = max(patch_w / width, patch_h / height)
    else:
        base = min(patch_w / width, patch_h / height)
    return base * scale


def photo_texel(settings: Settings, image_map: ImageMap) -> float | None:
    """Effective photo detail in mm per pixel, or ``None`` without a photo."""
    sources = getattr(image_map, "sources", ())
    if not sources:
        return None
    patch_w, patch_h = _patch_mm(settings)
    map_w, map_h = image_map.size
    map_pitch = min(patch_w / max(1, map_w), patch_h / max(1, map_h))
    return min(max(_source_pitch(settings, source), map_pitch) for source in sources)


def _fit_budget(settings: Settings, texel: float) -> tuple[float, int]:
    """Coarsen ``texel`` until ``mesh_counts`` fits the triangle budget."""
    texel = max(MIN_EXPORT_TEXEL, texel)
    triangles = 0
    for _ in range(8):
        trial = settings.model_copy(update={"texel": texel})
        triangles = mesh_counts(trial)["triangles"]
        if triangles <= MAX_EXPORT_TRIANGLES:
            return texel, triangles
        texel *= math.sqrt(triangles / MAX_EXPORT_TRIANGLES) * 1.01
    trial = settings.model_copy(update={"texel": texel})
    return texel, mesh_counts(trial)["triangles"]


def plan_export_resolution(settings: Settings, image_map: ImageMap) -> ResolutionPlan:
    """Pick the export mesh spacing for this photo, within a size budget."""
    requested = max(MIN_EXPORT_TEXEL, float(settings.texel))
    detail = photo_texel(settings, image_map)

    map_w, map_h = image_map.size
    patch_w, patch_h = _patch_mm(settings)
    map_texel = (
        min(patch_w / max(1, map_w), patch_h / max(1, map_h))
        if detail is not None
        else None
    )

    target = requested if detail is None else min(requested, detail)
    texel, triangles = _fit_budget(settings, target)
    texel = min(requested, round(texel, 4))
    effective = settings.model_copy(update={"texel": texel})
    triangles = mesh_counts(effective)["triangles"]

    capped = detail is not None and texel > detail * 1.02
    matched = detail is not None and not capped
    return ResolutionPlan(
        settings=effective,
        texel=texel,
        photo_texel=detail,
        map_texel=map_texel,
        requested_texel=requested,
        matched=matched,
        capped=capped,
        triangles=triangles,
        stl_mb=round(triangles * 50 / 1_000_000, 1),
    )
