"""FastAPI server for LithoOrb."""

from __future__ import annotations

import base64
import hashlib
import io
import logging
import math
import re
from collections import OrderedDict
from pathlib import Path

import numpy as np
from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from PIL import Image
from pydantic import BaseModel, Field

from . import __version__
from .config import PRESETS, Settings, preset_settings
from .export import build_export_zip
from .imaging import ImageMap, backlit_preview_png, load_source, map_preview_png, prepare_map
from .mapping import sphere_textures
from .stl import calibration_stl_bytes

log = logging.getLogger("litho")

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
MAX_UPLOAD = 30 * 1024 * 1024
PREVIEW_WIDTH = 900

app = FastAPI(title="LithoOrb", version=__version__)
app.mount("/static", StaticFiles(directory=str(WEB)), name="static")


@app.middleware("http")
async def revalidate_static(request: Request, call_next):
    """Let browsers cache assets but always revalidate, so updates show up."""
    response = await call_next(request)
    if request.url.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-cache"
    return response


class StoredImage(BaseModel):
    id: str
    name: str
    width: int
    height: int
    data: bytes = Field(exclude=True)


_IMAGES: "OrderedDict[str, StoredImage]" = OrderedDict()
_MAX_IMAGES = 24


class PreviewRequest(BaseModel):
    image_id: str | None = None
    settings: Settings = Field(default_factory=Settings)


class ExportRequest(BaseModel):
    image_id: str
    settings: Settings = Field(default_factory=Settings)


class CalibrationRequest(BaseModel):
    settings: Settings = Field(default_factory=Settings)


def _store_image(name: str, data: bytes) -> StoredImage:
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "Image is larger than 30 MB")
    try:
        img = load_source(data)
    except Exception as exc:  # noqa: BLE001 - surface a friendly error
        raise HTTPException(400, f"Could not read that image: {exc}") from exc
    if img.width < 32 or img.height < 32:
        raise HTTPException(400, "Image must be at least 32 x 32 pixels")

    image_id = hashlib.sha1(data).hexdigest()[:16]
    stored = StoredImage(id=image_id, name=name or "image", width=img.width, height=img.height, data=data)
    _IMAGES[image_id] = stored
    _IMAGES.move_to_end(image_id)
    while len(_IMAGES) > _MAX_IMAGES:
        _IMAGES.popitem(last=False)
    return stored


def _get_image(image_id: str) -> StoredImage:
    try:
        return _IMAGES[image_id]
    except KeyError as exc:
        raise HTTPException(404, "That image is no longer loaded. Please upload it again.") from exc


def _image_map(request: PreviewRequest | ExportRequest | CalibrationRequest) -> ImageMap:
    image_id = getattr(request, "image_id", None)
    if not image_id:
        return ImageMap(gray=np.zeros((8, 8), np.float32), alpha=np.zeros((8, 8), np.float32))
    return prepare_map(_get_image(image_id).data, request.settings)


def _data_url(png: bytes) -> str:
    return "data:image/png;base64," + base64.b64encode(png).decode("ascii")


def _stats(settings: Settings) -> dict:
    n_phi, n_theta = settings.ring_counts()
    triangles = 4 * n_phi * (n_theta + 3)
    height = settings.diameter + settings.top_collar + settings.bottom_collar
    return {
        "outer_diameter": round(settings.diameter, 2),
        "overall_height": round(height, 2),
        "inner_diameter": round(settings.inner_radius * 2, 2),
        "top_opening": round(settings.top_hole, 2),
        "bottom_opening": round(settings.bottom_hole, 2),
        "wall_min": settings.min_thickness,
        "wall_max": settings.max_thickness,
        "texel": round(math.pi * settings.diameter / n_phi, 3),
        "segments": [n_phi, n_theta],
        "triangles": triangles,
        "stl_mb": round(triangles * 50 / 1_000_000, 1),
    }


def _warnings(settings: Settings) -> list[str]:
    notes: list[str] = []
    n_phi, _ = settings.ring_counts()
    actual = math.pi * settings.diameter / n_phi
    if actual > settings.nozzle * 1.6:
        notes.append(
            f"Mesh resolution is {actual:.2f} mm per point; at 0.4 mm nozzle this is coarse. "
            "Lower 'Detail spacing' for smoother shading."
        )
    if settings.min_thickness < settings.nozzle * 1.6:
        notes.append(
            f"{settings.min_thickness:.2f} mm minimum wall is very thin for a {settings.nozzle:.1f} mm nozzle. "
            "It can print, but expect a delicate surface."
        )
    contrast = settings.max_thickness - settings.min_thickness
    if contrast < 1.2:
        notes.append("Thickness range is narrow; the photo will look flat when backlit.")
    if settings.placement == "front" and settings.picture_width > 200:
        notes.append("Photo width above 200 degrees wraps around the sides in front-only mode.")
    if settings.placement == "front" and settings.picture_height > 170:
        notes.append("Photo height above 170 degrees reaches the openings; its corners may be cut off.")
    if settings.base_thickness >= settings.max_thickness - 0.01:
        notes.append("Base wall equals maximum thickness, so the area outside the photo will be dark.")
    return notes


def _filename(name: str) -> str:
    stem = Path(name or "ornament").stem
    stem = re.sub(r"[^A-Za-z0-9._-]+", "-", stem).strip("-._") or "ornament"
    return f"{stem[:48]}-litho.zip"


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(WEB / "index.html")


@app.get("/api/health")
def health() -> dict:
    return {"ok": True, "version": __version__}


@app.get("/api/presets")
def presets() -> dict:
    return {
        "defaults": Settings().model_dump(),
        "presets": [
            {"id": key, **value} for key, value in PRESETS.items()
        ],
    }


@app.post("/api/images")
async def upload_image(file: UploadFile = File(...)) -> dict:
    data = await file.read()
    stored = _store_image(file.filename or "image", data)
    img = load_source(stored.data)
    thumb = img.copy()
    thumb.thumbnail((640, 640), Image.Resampling.LANCZOS)
    buffer = io.BytesIO()
    thumb.convert("RGB").save(buffer, format="JPEG", quality=88, optimize=True)
    return {
        "id": stored.id,
        "name": stored.name,
        "width": stored.width,
        "height": stored.height,
        "thumbnail": _data_url(buffer.getvalue()),
    }


@app.post("/api/preview")
def preview(request: PreviewRequest) -> dict:
    settings = request.settings
    image_map = _image_map(request)
    try:
        relief, glow = sphere_textures(settings, image_map, width=PREVIEW_WIDTH)
        result = {
            "relief": _data_url(relief),
            "glow": _data_url(glow),
            "map": _data_url(map_preview_png(image_map, max_width=900)) if request.image_id else None,
            "stats": _stats(settings),
            "warnings": _warnings(settings),
        }
        if request.image_id:
            result["backlit"] = _data_url(backlit_preview_png(image_map, settings, width=620))
        return result
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.post("/api/export")
def export(request: ExportRequest) -> Response:
    settings = request.settings
    image_map = _image_map(request)
    try:
        payload = build_export_zip(settings, image_map, _get_image(request.image_id).name)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    filename = _filename(_get_image(request.image_id).name)
    return Response(
        content=payload,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.post("/api/calibration")
def calibration(request: CalibrationRequest) -> Response:
    return Response(
        content=calibration_stl_bytes(),
        media_type="model/stl",
        headers={"Content-Disposition": 'attachment; filename="thickness-calibration.stl"'},
    )


@app.get("/api/preset/{name}")
def preset(name: str) -> dict:
    try:
        return {"settings": preset_settings(name)}
    except KeyError as exc:
        raise HTTPException(404, "Unknown preset") from exc
