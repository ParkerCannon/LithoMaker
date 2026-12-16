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
from .imaging import ImageMap, patch_mm, source_pitch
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
    mode: str
    matched: bool
    capped: bool
    budget_capped: bool
    map_capped: bool
    triangles: int
    stl_mb: float


def photo_texel(settings: Settings, image_map: ImageMap) -> float | None:
    """Effective photo detail in mm per pixel, or ``None`` without a photo."""
    sources = getattr(image_map, "sources", ())
    if not sources:
        return None
    patch_w, patch_h = patch_mm(settings)
    map_w, map_h = image_map.size
    map_pitch = min(patch_w / max(1, map_w), patch_h / max(1, map_h))
    return min(max(source_pitch(settings, source), map_pitch) for source in sources)


def _fit_budget(settings: Settings, texel: float) -> tuple[float, int, bool]:
    """Coarsen ``texel`` until ``mesh_counts`` fits the triangle budget."""
    requested = max(MIN_EXPORT_TEXEL, texel)
    texel = requested
    triangles = 0
    for _ in range(8):
        trial = settings.model_copy(update={"texel": texel})
        triangles = mesh_counts(trial)["triangles"]
        if triangles <= MAX_EXPORT_TRIANGLES:
            return texel, triangles, texel > requested * 1.02
        texel *= math.sqrt(triangles / MAX_EXPORT_TRIANGLES) * 1.01
    trial = settings.model_copy(update={"texel": texel})
    return texel, mesh_counts(trial)["triangles"], True


def plan_export_resolution(settings: Settings, image_map: ImageMap) -> ResolutionPlan:
    """Pick the export mesh spacing for this photo, within a size budget."""
    mode = settings.detail_mode
    requested = max(
        MIN_EXPORT_TEXEL,
        float(settings.fixed_spacing if mode == "fixed" else settings.texel),
    )
    detail = photo_texel(settings, image_map)

    map_w, map_h = image_map.size
    patch_w, patch_h = patch_mm(settings)
    map_texel = (
        min(patch_w / max(1, map_w), patch_h / max(1, map_h))
        if detail is not None
        else None
    )

    if mode == "fixed" or detail is None:
        target = requested
    else:
        target = min(requested, detail)
    texel, triangles, budget_capped = _fit_budget(settings, target)
    texel = round(texel, 4)
    effective = settings.model_copy(update={"texel": texel})
    triangles = mesh_counts(effective)["triangles"]

    capped = budget_capped
    map_capped = (
        detail is not None and map_texel is not None and map_texel > target * 1.02
    )
    matched = detail is not None and not budget_capped and not (
        mode == "fixed" and map_capped
    )
    return ResolutionPlan(
        settings=effective,
        texel=texel,
        photo_texel=detail,
        map_texel=map_texel,
        requested_texel=requested,
        mode=mode,
        matched=matched,
        capped=capped,
        budget_capped=budget_capped,
        map_capped=map_capped,
        triangles=triangles,
        stl_mb=round(triangles * 50 / 1_000_000, 1),
    )
