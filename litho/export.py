"""ZIP packaging and human-readable print notes."""

from __future__ import annotations

import io
import zipfile
from datetime import datetime

from .config import Settings
from .imaging import ImageMap, backlit_preview_png, map_preview_png
from .mesh import build_mesh, build_stand
from .resolution import plan_export_resolution
from .stl import CALIBRATION_THICKNESSES, calibration_stl_bytes, mesh_to_stl_bytes


def stand_notes(settings: Settings) -> list[str]:
    """Human-readable stand description, empty when no stand is selected."""
    if settings.pedestal == "none":
        return []
    lines = [
        "Stand",
        "-----",
        f"Mode:                {settings.pedestal}",
        f"Pedestal height:        {settings.pedestal_height:.1f} mm",
        f"Pedestal lip:        {settings.pedestal_lip:.1f} mm",
        f"Fit clearance:       {settings.pedestal_clearance:.1f} mm",
        f"Pedestal flare:      {settings.pedestal_flare:.1f} mm",
        f"Pedestal chamfer:        {settings.pedestal_chamfer:.1f} mm",
        f"Seat depth:          {settings.pedestal_seat_depth:.1f} mm",
    ]
    if settings.pedestal == "separate" and settings.is_panel:
        width = (
            f"{settings.pedestal_plinth_width:.1f} mm"
            if settings.pedestal_plinth_width > 0.0
            else "auto"
        )
        depth = (
            f"{settings.pedestal_plinth_depth:.1f} mm"
            if settings.pedestal_plinth_depth > 0.0
            else "auto"
        )
        lines.append(f"Plinth footprint:    {width} x {depth}")
    lines.append("")
    if settings.is_panel:
        lines += [
            "The stand is a rectangular plinth with a locating pocket sized to",
            f"the foot. Drop the plaque {settings.pedestal_seat_depth:.1f} mm into the pocket;",
            "the pocket walls keep it upright.",
        ]
    else:
        lines += [
            "The stand is a round ring cradle with a locating recess for the",
            "bottom collar and a central light hole. The recess catches the",
            "ornament so the light opening stays aligned.",
        ]
    lines += [
        "",
        "The stand is a separate part (stand.stl); print it flat on its base."
        if settings.pedestal == "separate"
        else "The stand is fused into ornament.stl; no separate part is needed.",
    ]
    return lines


def print_notes(settings: Settings) -> str:
    nozzle = settings.nozzle
    layer = settings.layer_height
    body = settings.body

    if settings.is_panel:
        has_foot = settings.has_pedestal and settings.stand_height > 0.0
        if has_foot:
            orientation = [
                "Print orientation:   flat foot on the bed, photo facing forward.",
                "",
                "The plaque stands on a low foot and needs no supports. The",
                "photo relief is on the front face; keep the foot solid so the",
                "ornament does not tip forward.",
            ]
            dimensions = [
                f"Panel width:         {settings.panel_width:.1f} mm",
                f"Ornament height:     {settings.ornament_height:.1f} mm",
                f"Photo opening:       {settings.panel_inner_width:.1f} x {settings.panel_inner_height:.1f} mm",
                f"Stand depth:          {settings.stand_depth:.1f} mm",
                f"Stand height:         {settings.stand_height:.1f} mm",
                f"Curve sagitta:       {settings.curve_depth:.1f} mm",
            ]
        else:
            orientation = [
                "Print orientation:   flat bottom edge on the bed, photo facing forward.",
                "",
                "The plaque is a plain upright panel with no built-in base, so",
                "it needs no supports. The photo relief is on the front face.",
                "Choose a stand or print a separate holder if it must stand up.",
            ]
            dimensions = [
                f"Panel width:         {settings.panel_width:.1f} mm",
                f"Ornament height:     {settings.ornament_height:.1f} mm",
                f"Photo opening:       {settings.panel_inner_width:.1f} x {settings.panel_inner_height:.1f} mm",
                f"Panel depth:         {settings.max_thickness:.1f} mm",
                f"Curve sagitta:       {settings.curve_depth:.1f} mm",
            ]
        if settings.has_pedestal:
            dimensions.append(
                f"Assembled height:    {settings.assembled_height:.1f} mm"
            )
        geometry = [
            "The plaque is a closed solid with a front relief surface and a",
            "flat back. If your slicer warns about the internal relief,",
            "enable 'detect thin walls' and reduce the minimum wall slightly.",
        ]
    elif body == "dome":
        orientation = [
            "Print orientation:   bottom opening on the bed, top collar up.",
            "",
            "The dome is a body of revolution with a solid base plate and a",
            "small top collar. No supports are needed; the base plate rests",
            "flat on the print bed.",
        ]
        dimensions = [
            f"Base diameter:       {settings.diameter:.1f} mm",
            f"Dome height:         {settings.dome_height:.1f} mm",
            f"Ornament height:     {settings.ornament_height:.1f} mm",
            f"Top opening:         {settings.top_hole:.1f} mm",
            f"Bottom opening:      {settings.bottom_hole:.1f} mm",
        ]
        if settings.has_pedestal:
            dimensions.append(
                f"Assembled height:    {settings.assembled_height:.1f} mm"
            )
        geometry = [
            "The shell is a closed solid with a bottom light opening and an",
            "optional top collar. The base ring is planar, so no supports are",
            "needed. If your slicer warns about the internal relief, enable",
            "'detect thin walls' and reduce the minimum wall thickness slightly.",
        ]
    else:
        orientation = [
            "Print orientation:   flat bottom ring on the bed, top ribbon/LED",
            "                     collar pointing up.",
            "",
            "The shell is a closed solid with two openings. The bottom ring is",
            "planar, so no supports are needed. If your slicer warns about the",
            "internal relief, enable 'detect thin walls' and reduce the minimum",
            "wall thickness slightly.",
        ]
        dimensions = [
            f"Outer diameter:      {settings.diameter:.1f} mm",
            f"Ornament height:     {settings.ornament_height:.1f} mm",
            f"Top opening:         {settings.top_hole:.1f} mm",
            f"Bottom opening:      {settings.bottom_hole:.1f} mm",
        ]
        if settings.has_pedestal:
            dimensions.append(
                f"Assembled height:    {settings.assembled_height:.1f} mm"
            )
        geometry = []

    lines = [
        "LithoOrb print notes",
        "===================",
        "",
        f"Body:                {body}",
        f"Nozzle:              {nozzle:.2f} mm",
        f"Layer height:        {layer:.2f} mm",
        "Wall generator:      Arachne (or 'detect thin walls')",
        "Perimeters/walls:    7 or more (all walls, no gaps)",
        "Infill:              10-15% (gyroid or grid)",
        "Top/bottom shells:   4-6",
        "Brim:                10-20 mm",
        "Supports:            none",
        "",
        *orientation,
        *([""] + geometry if geometry else []),
        "",
        f"Wall range:          {settings.min_thickness:.2f} - {settings.max_thickness:.2f} mm",
        f"Base wall:           {settings.base_thickness:.2f} mm",
        f"Mesh point spacing:  {settings.texel:.3f} mm",
        *dimensions,
        "",
        *([*stand_notes(settings), ""] if settings.has_pedestal else []),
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
    plan = plan_export_resolution(settings, image_map)
    mesh_settings = plan.settings
    mesh = build_mesh(mesh_settings, image_map)
    stl = mesh_to_stl_bytes(mesh)
    stand = build_stand(mesh_settings)

    text = settings_text(mesh_settings)
    text += (
        "\nMesh resolution\n"
        "---------------\n"
        f"Detail mode:         {plan.mode}\n"
        f"Requested spacing:   {plan.requested_texel:.3f} mm\n"
        f"Export spacing:      {plan.texel:.3f} mm\n"
    )
    if plan.photo_texel is not None:
        text += f"Photo detail:        {plan.photo_texel:.3f} mm/px\n"
    status = "matched"
    if plan.budget_capped:
        status = "capped to keep the STL manageable"
    elif plan.map_capped:
        status = "limited by the photo map resolution"
    text += f"Status:              {status}\n"

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        zf.writestr("ornament.stl", stl)
        if stand is not None:
            zf.writestr("stand.stl", mesh_to_stl_bytes(stand))
        zf.writestr("settings.txt", text)
        zf.writestr("preview.png", backlit_preview_png(image_map, settings, width=700))
        zf.writestr("photo_map.png", map_preview_png(image_map))
        zf.writestr("calibration.stl", calibration_stl_bytes())
        if source_name:
            zf.writestr("source.txt", f"Source image: {source_name}\n")
    return buffer.getvalue()


def build_export_stl(settings: Settings, image_map: ImageMap) -> bytes:
    """Build just the main ornament STL."""
    plan = plan_export_resolution(settings, image_map)
    mesh = build_mesh(plan.settings, image_map)
    return mesh_to_stl_bytes(mesh)
