"""ZIP packaging and human-readable print notes."""

from __future__ import annotations

import io
import zipfile
from datetime import datetime

from .config import Settings
from .imaging import ImageMap, backlit_preview_png, map_preview_png
from .mesh import build_mesh
from .stl import CALIBRATION_THICKNESSES, calibration_stl_bytes, mesh_to_stl_bytes


def print_notes(settings: Settings) -> str:
    nozzle = settings.nozzle
    layer = settings.layer_height
    lines = [
        "LithoOrb print notes",
        "===================",
        "",
        f"Nozzle:              {nozzle:.2f} mm",
        f"Layer height:        {layer:.2f} mm",
        "Wall generator:      Arachne (or 'detect thin walls')",
        "Perimeters/walls:    7 or more (all walls, no gaps)",
        "Infill:              10-15% (gyroid or grid)",
        "Top/bottom shells:   4-6",
        "Brim:                10-20 mm",
        "Supports:            none",
        "",
        "Print orientation:   flat bottom ring on the bed, top ribbon/LED",
        "                     collar pointing up.",
        "",
        "The shell is a closed solid with two openings. The bottom ring is",
        "planar, so no supports are needed. If your slicer warns about the",
        "internal relief, enable 'detect thin walls' and reduce the minimum",
        "wall thickness slightly.",
        "",
        f"Wall range:          {settings.min_thickness:.2f} - {settings.max_thickness:.2f} mm",
        f"Base wall:           {settings.base_thickness:.2f} mm",
        f"Outer diameter:      {settings.diameter:.1f} mm",
        f"Overall height:      {2 * settings.outer_radius + settings.top_collar + settings.bottom_collar:.1f} mm",
        f"Top opening:         {settings.top_hole:.1f} mm",
        f"Bottom opening:      {settings.bottom_hole:.1f} mm",
        "",
        "Thickness calibration coupon (separate file, optional):",
        "Eight 12 x 12 mm tiles, left to right, are",
        ", ".join(f"{t:.1f}" for t in CALIBRATION_THICKNESSES),
        "mm thick. Print it with the same filament and light, then choose the",
        "thinnest tile that is still opaque enough for your taste.",
    ]
    return "\n".join(lines) + "\n"


def settings_text(settings: Settings) -> str:
    data = settings.model_dump()
    lines = ["[LithoOrb settings]", f"generated = {datetime.now().isoformat(timespec='seconds')}", ""]
    for key, value in data.items():
        lines.append(f"{key} = {value}")
    lines += ["", print_notes(settings)]
    return "\n".join(lines)


def build_export_zip(settings: Settings, image_map: ImageMap, source_name: str = "") -> bytes:
    mesh = build_mesh(settings, image_map)
    stl = mesh_to_stl_bytes(mesh)

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        zf.writestr("ornament.stl", stl)
        zf.writestr("settings.txt", settings_text(settings))
        zf.writestr("preview.png", backlit_preview_png(image_map, settings, width=700))
        zf.writestr("photo_map.png", map_preview_png(image_map))
        zf.writestr("calibration.stl", calibration_stl_bytes())
        if source_name:
            zf.writestr("source.txt", f"Source image: {source_name}\n")
    return buffer.getvalue()
