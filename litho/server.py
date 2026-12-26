"""FastAPI server for LithoOrb."""

from __future__ import annotations

import base64
import hashlib
import io
import logging
import math
import re
import subprocess
import sys
from collections import OrderedDict
from pathlib import Path

import numpy as np
from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from PIL import Image
from pydantic import BaseModel, Field

from . import __version__
from .config import PRESETS, LayerSpec, Settings, preset_settings
from .export import build_export_zip
from .imaging import (
    ImageMap,
    LayerImage,
    backlit_preview_png,
    compose_map,
    load_source,
    map_preview_png,
    prepare_map,
)
from .mapping import body_textures
from .mesh import mesh_counts
from .resolution import plan_export_resolution
from .stl import calibration_stl_bytes

log = logging.getLogger("litho")

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
MAX_UPLOAD = 30 * 1024 * 1024
MAX_MESH_UPLOAD = 80 * 1024 * 1024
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


class StoredMesh(BaseModel):
    id: str
    name: str
    size: int
    data: bytes = Field(exclude=True)


_MESHES: "OrderedDict[str, StoredMesh]" = OrderedDict()
_MAX_MESHES = 12


class PreviewRequest(BaseModel):
    image_id: str | None = None
    layers: list[LayerSpec] = Field(default_factory=list)
    settings: Settings = Field(default_factory=Settings)
    paint_mask: str | None = None


class ExportRequest(BaseModel):
    image_id: str | None = None
    layers: list[LayerSpec] = Field(default_factory=list)
    settings: Settings = Field(default_factory=Settings)
    paint_mask: str | None = None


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


def _store_mesh(name: str, data: bytes) -> StoredMesh:
    if len(data) > MAX_MESH_UPLOAD:
        raise HTTPException(413, "3D model is larger than 80 MB")
    lower = (name or "").lower()
    if not (lower.endswith(".stl") or lower.endswith(".obj")):
        # allow by content too, but keep simple
        pass
    mesh_id = hashlib.sha1(data).hexdigest()[:16]
    stored = StoredMesh(id=mesh_id, name=name or "model.stl", size=len(data), data=data)
    _MESHES[mesh_id] = stored
    _MESHES.move_to_end(mesh_id)
    while len(_MESHES) > _MAX_MESHES:
        _MESHES.popitem(last=False)
    return stored


def _get_mesh(mesh_id: str) -> StoredMesh:
    try:
        return _MESHES[mesh_id]
    except KeyError as exc:
        raise HTTPException(404, "That 3D model is no longer loaded. Please upload it again.") from exc


def _request_layers(request: PreviewRequest | ExportRequest) -> list[LayerSpec]:
    return list(getattr(request, "layers", None) or [])


def _resolve_layers(request: PreviewRequest | ExportRequest) -> list[LayerImage]:
    layers: list[LayerImage] = []
    for spec in _request_layers(request):
        stored = _get_image(spec.image_id)
        layers.append(LayerImage(image=load_source(stored.data), spec=spec))
    return layers


def _has_photo(request: PreviewRequest | ExportRequest) -> bool:
    return bool(_request_layers(request)) or bool(getattr(request, "image_id", None))


def _custom_mesh(request: PreviewRequest | ExportRequest | CalibrationRequest):
    settings = request.settings
    if getattr(settings, 'body', '') != 'custom':
        return None
    mesh_id = getattr(settings, 'custom_mesh_id', '')
    if not mesh_id:
        return None
    stored = _get_mesh(mesh_id)
    from .mesh import load_custom_mesh_bytes
    return load_custom_mesh_bytes(stored.name, stored.data)


def _apply_paint_mask(image_map: ImageMap, paint_mask: str | None) -> ImageMap:
    if not paint_mask:
        return image_map
    try:
        import base64, io as _io
        from PIL import Image as _Image
        if ',' in paint_mask:
            paint_mask = paint_mask.split(',',1)[1]
        raw = base64.b64decode(paint_mask)
        img = _Image.open(_io.BytesIO(raw)).convert('RGBA').resize((image_map.gray.shape[1], image_map.gray.shape[0]), _Image.Resampling.LANCZOS)
        arr = np.asarray(img, dtype=np.float32) / 255.0
        # RGB encodes target gray, A encodes paint amount
        paint_gray = arr[...,0]
        paint_a = arr[...,3]
        gray = image_map.gray * (1.0 - paint_a) + paint_gray * paint_a
        return ImageMap(gray=np.clip(gray,0,1).astype(np.float32), alpha=image_map.alpha, sources=image_map.sources)
    except Exception:
        return image_map


def _image_map(request: PreviewRequest | ExportRequest | CalibrationRequest) -> ImageMap:
    layers = _request_layers(request)
    if layers:
        im = compose_map(_resolve_layers(request), request.settings)
    else:
        image_id = getattr(request, "image_id", None)
        if not image_id:
            im = ImageMap(gray=np.zeros((8, 8), np.float32), alpha=np.zeros((8, 8), np.float32))
        else:
            im = prepare_map(_get_image(image_id).data, request.settings)
    return _apply_paint_mask(im, getattr(request, 'paint_mask', None))


def _source_name(request: PreviewRequest | ExportRequest) -> str:
    layers = _request_layers(request)
    if layers:
        first = _get_image(layers[0].image_id).name
        if len(layers) == 1:
            return first
        return f"{first} + {len(layers) - 1} more"
    image_id = getattr(request, "image_id", None)
    if image_id:
        return _get_image(image_id).name
    return ""


def _data_url(png: bytes) -> str:
    return "data:image/png;base64," + base64.b64encode(png).decode("ascii")


def _stats(settings: Settings) -> dict:
    counts = mesh_counts(settings)
    if settings.is_panel:
        n_u, n_z = settings.panel_counts()
        outer = settings.panel_width
        inner = None
        top_opening = None
        bottom_opening = None
        foot = (
            settings.stand_depth
            if settings.has_pedestal and settings.stand_height > 0.0
            else 0.0
        )
        depth = foot + settings.max_thickness
        texel = settings.panel_width / n_u
    elif settings.body == "dome":
        n_phi, n_theta = settings.dome_counts()
        outer = settings.diameter
        inner = max(0.0, 2.0 * (settings.outer_radius - settings.max_thickness))
        top_opening = settings.top_hole
        bottom_opening = settings.bottom_hole
        depth = None
        texel = math.pi * settings.diameter / n_phi
    else:
        n_phi, n_theta = settings.ring_counts()
        outer = settings.diameter
        inner = settings.inner_radius * 2.0
        top_opening = settings.top_hole
        bottom_opening = settings.bottom_hole
        depth = None
        texel = math.pi * settings.diameter / n_phi

    return {
        "body": settings.body,
        "outer_diameter": round(outer, 2),
        "overall_height": round(settings.ornament_height, 2),
        "assembled_height": round(settings.assembled_height, 2),
        "inner_diameter": None if inner is None else round(inner, 2),
        "depth": None if depth is None else round(depth, 2),
        "top_opening": None if top_opening is None else round(top_opening, 2),
        "bottom_opening": None if bottom_opening is None else round(bottom_opening, 2),
        "wall_min": settings.min_thickness,
        "wall_max": settings.max_thickness,
        "texel": round(texel, 3),
        "segments": [n_u, n_z] if settings.is_panel else [n_phi, n_theta],
        "triangles": counts["triangles"],
        "stl_mb": round(counts["triangles"] * 50 / 1_000_000, 1),
        "stand": settings.pedestal,
        "has_stand": settings.has_pedestal,
        "stand_height": settings.pedestal_height,
        "stand_seat_depth": round(settings.pedestal_seat_depth, 2),
        "stand_flare": settings.pedestal_flare,
        "stand_chamfer": settings.pedestal_chamfer,
        "stand_plinth_width": settings.pedestal_plinth_width,
        "stand_plinth_depth": settings.pedestal_plinth_depth,
        "stand_pocket_depth": settings.pedestal_pocket_depth,
    }


def _warnings(settings: Settings) -> list[str]:
    notes: list[str] = []
    if settings.is_panel:
        n_u, _ = settings.panel_counts()
        actual = settings.panel_width / n_u
        if actual > settings.nozzle * 1.6:
            notes.append(
                f"Mesh resolution is {actual:.2f} mm per point; at {settings.nozzle:.1f} mm nozzle this is coarse. "
                "Lower 'Detail spacing' for smoother shading."
            )
        if (
            settings.has_pedestal
            and settings.stand_height < 6.0
            and settings.stand_depth < settings.panel_width * 0.3
        ):
            notes.append("The foot is small for a free-standing plaque; increase foot height or depth for stability.")
        if settings.body == "flat" and settings.panel_height > settings.panel_width * 1.8:
            if settings.has_pedestal:
                notes.append("This plaque is very tall and narrow; it may tip forward. Widen it or add a deeper foot.")
            else:
                notes.append("This plaque is very tall and narrow; add a stand or widen the face for stability.")
        if settings.curve_depth > 0 and settings.body == "curved" and settings.curve_depth > settings.panel_width * 0.5:
            notes.append("A strong curve wraps the photo edges away from the viewer; check the preview.")
    else:
        if settings.body == "dome":
            n_phi, _ = settings.dome_counts()
            actual = math.pi * settings.diameter / n_phi
            if settings.dome_height < settings.diameter * 0.45:
                notes.append("This dome is quite shallow; increase dome height for more photo area.")
        else:
            n_phi, _ = settings.ring_counts()
            actual = math.pi * settings.diameter / n_phi
        if actual > settings.nozzle * 1.6:
            notes.append(
                f"Mesh resolution is {actual:.2f} mm per point; at {settings.nozzle:.1f} mm nozzle this is coarse. "
                "Lower 'Detail spacing' for smoother shading."
            )
        if settings.placement == "front" and settings.picture_width > 200:
            notes.append("Photo width above 200 degrees wraps around the sides in front-only mode.")
        if settings.placement == "front" and settings.picture_height > 170:
            notes.append("Photo height above 170 degrees reaches the openings; its corners may be cut off.")

    if settings.min_thickness < settings.nozzle * 1.6:
        notes.append(
            f"{settings.min_thickness:.2f} mm minimum wall is very thin for a {settings.nozzle:.1f} mm nozzle. "
            "It can print, but expect a delicate surface."
        )
    contrast = settings.max_thickness - settings.min_thickness
    if contrast < 1.2:
        notes.append("Thickness range is narrow; the photo will look flat when backlit.")
    if settings.base_thickness >= settings.max_thickness - 0.01:
        notes.append("Base wall equals maximum thickness, so the area outside the photo will be dark.")

    if settings.has_pedestal:
        if settings.pedestal_height < 4.0:
            notes.append("The stand is short; raise stand height for a more stable base.")
        if settings.is_panel:
            if settings.pedestal_lip < 3.0:
                notes.append("The stand lip is narrow; increase stand margin for a sturdier plinth.")
            if settings.pedestal == "separate":
                min_w = settings.panel_width + 2.0 * settings.pedestal_clearance + 3.0
                if 0.0 < settings.pedestal_plinth_width < min_w:
                    notes.append(
                        "The explicit plinth width is smaller than the plaque pocket; "
                        "it will be widened to keep a printable wall."
                    )
                min_d = settings.stand_depth + 2.0 * settings.pedestal_clearance + 3.0
                if 0.0 < settings.pedestal_plinth_depth < min_d:
                    notes.append(
                        "The explicit plinth depth is smaller than the plaque pocket; "
                        "it will be widened to keep a printable wall."
                    )
        elif settings.pedestal_seat_depth <= 0.0:
            notes.append(
                "This ornament has no bottom collar, so its stand is a flat platform without a locating recess."
            )
        if settings.pedestal == "integrated" and settings.is_panel:
            notes.append(
                "The fused plinth matches the foot footprint; keep the foot wide so the taller part stays upright."
            )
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


@app.post("/api/meshes")
async def upload_mesh(file: UploadFile = File(...)) -> dict:
    data = await file.read()
    stored = _store_mesh(file.filename or "model.stl", data)
    # basic validation by trying to parse
    try:
        from .mesh import load_custom_mesh_bytes
        verts, faces = load_custom_mesh_bytes(stored.name, stored.data)
    except Exception as exc:
        # remove bad upload
        _MESHES.pop(stored.id, None)
        raise HTTPException(400, f"Could not read that 3D model: {exc}") from exc
    return {
        "id": stored.id,
        "name": stored.name,
        "triangles": int(faces.shape[0]),
        "vertices": int(verts.shape[0]),
    }


@app.post("/api/preview")
def preview(request: PreviewRequest) -> dict:
    settings = request.settings
    image_map = _image_map(request)
    has_photo = _has_photo(request)
    try:
        custom = _custom_mesh(request)
        if settings.body == 'custom':
            from .mesh import build_mesh as _build_mesh
            mesh = _build_mesh(settings, image_map, custom_mesh=custom)
            relief = None
            glow = None
            stats = {
                "vertices": int(mesh.positions.shape[0]),
                "triangles": int(mesh.faces.shape[0]),
                "body": "custom",
                "parts": 1,
                "thickness_min": settings.min_thickness,
                "thickness_max": settings.max_thickness,
                "requested_texel": 0.0,
                "effective_texel": 0.0,
                "photo_texel": None,
                "detail_mode": settings.detail_mode,
                "photo_matched": False,
                "resolution_capped": False,
                "budget_capped": False,
                "map_capped": False,
            }
            plan = None
        else:
            plan = plan_export_resolution(settings, image_map)
            relief, glow = body_textures(settings, image_map, width=PREVIEW_WIDTH)
            stats = _stats(plan.settings)
            stats.update(
                {
                    "requested_texel": round(plan.requested_texel, 3),
                    "effective_texel": round(plan.texel, 3),
                    "photo_texel": None
                    if plan.photo_texel is None
                    else round(plan.photo_texel, 3),
                    "detail_mode": plan.mode,
                    "photo_matched": plan.matched,
                    "resolution_capped": plan.capped,
                    "budget_capped": plan.budget_capped,
                    "map_capped": plan.map_capped,
                }
            )
        if plan is not None:
            warnings = _warnings(plan.settings)
            if plan.budget_capped:
                if plan.mode == "fixed":
                    warnings.append(
                        f"Fixed detail spacing was increased from "
                        f"{plan.requested_texel:.2f} mm to {plan.texel:.2f} mm to "
                        f"keep the STL around {plan.stl_mb:.0f} MB. Reduce the "
                        "plaque size for the finer spacing."
                    )
                else:
                    warnings.append(
                        f"Export is capped at {plan.texel:.2f} mm point spacing "
                        f"(photo detail is {plan.photo_texel:.2f} mm/px) to keep the STL "
                        f"around {plan.stl_mb:.0f} MB. Use a smaller photo or ornament "
                        "for an exact match."
                    )
            if plan.map_capped:
                warnings.append(
                    f"The photo map is limited to {plan.map_texel:.2f} mm/px at "
                    "this size; the export cannot add finer photo detail."
                )
        else:
            warnings = _warnings(settings)
            if not custom:
                warnings.append("Upload a 3D model (.stl or .obj) for the Custom 3D shape profile.")
        result = {
            "body": settings.body,
            "relief": _data_url(relief) if relief else None,
            "glow": _data_url(glow) if glow else None,
            "map": _data_url(map_preview_png(image_map, max_width=900)) if has_photo else None,
            "stats": stats,
            "warnings": warnings,
        }
        if has_photo and settings.body != 'custom':
            result["backlit"] = _data_url(backlit_preview_png(image_map, settings, width=620))
        return result
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.post("/api/export")
def export(request: ExportRequest) -> Response:
    settings = request.settings
    image_map = _image_map(request)
    try:
        if settings.body == 'custom':
            from .mesh import build_mesh as _build_mesh
            from .stl import mesh_to_stl_bytes
            custom = _custom_mesh(request)
            mesh = _build_mesh(settings, image_map, custom_mesh=custom)
            payload = mesh_to_stl_bytes(mesh)
        else:
            from .export import build_export_stl
            payload = build_export_stl(settings, image_map)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    filename = _filename(_source_name(request) or "ornament").replace(".zip", ".stl")
    if not filename.endswith(".stl"):
        filename = filename + ".stl"
    return Response(
        content=payload,
        media_type="model/stl",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.post("/api/calibration")
def calibration(request: CalibrationRequest) -> Response:
    return Response(
        content=calibration_stl_bytes(),
        media_type="model/stl",
        headers={"Content-Disposition": 'attachment; filename="thickness-calibration.stl"'},
    )


@app.post("/api/update")
def update_app() -> dict:
    """Pull latest git changes and reinstall dependencies.

    This runs in the server process. On success, restart the app to load changes.
    """
    if not (ROOT / ".git").exists():
        raise HTTPException(
            400,
            "This folder is not a git repository. Use update.bat, or download the latest release manually.",
        )

    def run_cmd(cmd: list[str], step: str) -> tuple[bool, str]:
        try:
            proc = subprocess.run(
                cmd,
                cwd=str(ROOT),
                capture_output=True,
                text=True,
                timeout=300,
            )
        except FileNotFoundError:
            return False, f"{step}: command not found"
        except subprocess.TimeoutExpired:
            return False, f"{step}: timed out after 300s"
        out = ((proc.stdout or "") + (proc.stderr or "")).strip()
        if len(out) > 8000:
            out = out[-8000:]
        return proc.returncode == 0, out

    ok, out = run_cmd(["git", "pull"], "git pull")
    if not ok:
        return {"ok": False, "step": "git pull", "output": out, "message": "git pull failed. Fix conflicts or network issues, then try again."}

    pip_cmd = [sys.executable, "-m", "pip", "install", "-r", "requirements.txt"]
    ok, out2 = run_cmd(pip_cmd, "pip install")
    if not ok:
        return {
            "ok": False,
            "step": "pip install",
            "output": (out + "\n\n" + out2).strip(),
            "message": "Dependency install failed. Check the output and your Python/pip setup.",
        }

    combined = (out + "\n\n" + out2).strip()
    if len(combined) > 8000:
        combined = combined[-8000:]
    return {
        "ok": True,
        "step": "done",
        "output": combined,
        "message": "Updated successfully. Restart LithoOrb (stop and run run.bat) to use the new version.",
    }


@app.get("/api/preset/{name}")
def preset(name: str) -> dict:
    try:
        return {"settings": preset_settings(name)}
    except KeyError as exc:
        raise HTTPException(404, "Unknown preset") from exc
