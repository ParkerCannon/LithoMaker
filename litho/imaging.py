"""Image loading, fitting and tone adjustment.

The processed map is a grayscale canvas whose pixel coordinates correspond
directly to the projected photo patch: x in [-1, 1] left-to-right and
y in [-1, 1] bottom-to-top.  Pixels outside the photo are transparent so the
mesh builder can fall back to the base wall thickness.
"""

from __future__ import annotations

import io
import math
from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageOps

from .config import LayerSpec, Settings

CANVAS_LONG_SIDE = 1400
MAX_CANVAS_LONG_SIDE = 4096
MAX_CANVAS_PIXELS = 8_000_000


@dataclass(frozen=True)
class PhotoSource:
    """Original pixel size and placement of one photo on the map."""

    width: int
    height: int
    fit: str | None = None
    scale: float | None = None


@dataclass
class ImageMap:
    gray: np.ndarray  # float32 (h, w), 0..1, bright = thin
    alpha: np.ndarray  # float32 (h, w), 0..1, photo coverage
    sources: tuple[PhotoSource, ...] = ()

    @property
    def size(self) -> tuple[int, int]:
        return self.gray.shape[1], self.gray.shape[0]


@dataclass
class LayerImage:
    """A source image plus its placement on the shared photo map."""

    image: Image.Image
    spec: LayerSpec


def load_source(data: bytes) -> Image.Image:
    """Decode an uploaded image, honour EXIF rotation and flatten alpha."""
    img = Image.open(io.BytesIO(data))
    img = ImageOps.exif_transpose(img)
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        background = Image.new("RGBA", img.size, (255, 255, 255, 255))
        img = Image.alpha_composite(background, img)
    return img.convert("L")


def patch_mm(settings: Settings) -> tuple[float, float]:
    """Physical width/height covered by the photo map, in millimetres."""
    if settings.is_panel:
        return settings.panel_inner_width, settings.panel_inner_height
    radius = settings.diameter / 2.0
    return (
        math.radians(settings.picture_width) * radius,
        math.radians(settings.picture_height) * radius,
    )


def placed_pixel_pitch(
    settings: Settings,
    width: int,
    height: int,
    fit: str | None = None,
    scale: float | None = None,
) -> float:
    """Millimetres per source pixel at the photo's placed size."""
    patch_w, patch_h = patch_mm(settings)
    width = max(1, int(width))
    height = max(1, int(height))
    fit = fit or settings.fit
    scale = max(0.01, float(settings.zoom if scale is None else scale))
    if fit == "stretch":
        return min(patch_w / width, patch_h / height) * scale
    if fit == "cover":
        base = max(patch_w / width, patch_h / height)
    else:
        base = min(patch_w / width, patch_h / height)
    return base * scale


def source_pitch(settings: Settings, source: PhotoSource) -> float:
    """Millimetres per pixel for one recorded photo source."""
    return placed_pixel_pitch(
        settings, source.width, source.height, source.fit, source.scale
    )


def _canvas_size(
    settings: Settings, source_pitches: tuple[float, ...] | list[float] = ()
) -> tuple[int, int]:
    """Pick a map canvas that does not throw away the requested detail."""
    aspect = settings.map_aspect
    patch_w, patch_h = patch_mm(settings)
    long_mm = max(patch_w, patch_h)

    if settings.detail_mode == "fixed":
        target = settings.fixed_spacing
    else:
        target = settings.texel
        if source_pitches:
            target = min(target, min(source_pitches))
    # Sample a little finer than the mesh so bilinear lookups keep their
    # contrast between mesh points.
    target = max(0.005, float(target) * 0.75)
    long_px = int(round(long_mm / target)) if long_mm > 0.0 else CANVAS_LONG_SIDE
    long_px = max(CANVAS_LONG_SIDE, min(MAX_CANVAS_LONG_SIDE, long_px))

    if aspect >= 1.0:
        w = long_px
        h = max(240, int(round(w / aspect)))
    else:
        h = long_px
        w = max(240, int(round(h * aspect)))

    # Keep the total pixel count sane for very wide / tall patches.
    if w * h > MAX_CANVAS_PIXELS:
        k = math.sqrt(MAX_CANVAS_PIXELS / (w * h))
        w, h = max(240, int(w * k)), max(240, int(h * k))
    return w, h


def prepare_map(source: Image.Image | bytes, settings: Settings) -> ImageMap:
    """Fit the source photo to the patch canvas and apply tone controls."""
    img = load_source(source) if isinstance(source, bytes) else source.convert("L")
    width, height = _canvas_size(
        settings, (placed_pixel_pitch(settings, img.width, img.height),)
    )

    sw, sh = img.size
    if settings.fit == "stretch":
        sx = width / sw * settings.zoom
        sy = height / sh * settings.zoom
    else:
        base = min(width / sw, height / sh) if settings.fit == "contain" else max(width / sw, height / sh)
        sx = sy = base * settings.zoom

    nw = max(1, int(round(sw * sx)))
    nh = max(1, int(round(sh * sy)))
    scaled = img.resize((nw, nh), Image.Resampling.LANCZOS)

    # Positive pan_y moves the picture up on screen.
    cx = width / 2.0 + settings.pan_x * width / 2.0
    cy = height / 2.0 - settings.pan_y * height / 2.0
    x0 = int(round(cx - nw / 2.0))
    y0 = int(round(cy - nh / 2.0))

    canvas = Image.new("L", (width, height), 0)
    canvas.paste(scaled, (x0, y0))

    mask = Image.new("L", (width, height), 0)
    stamp = Image.new("L", (nw, nh), 255)
    mask.paste(stamp, (x0, y0))

    gray = np.asarray(canvas, dtype=np.float32) / 255.0
    alpha = np.asarray(mask, dtype=np.float32) / 255.0

    # Tone controls operate on the photo only.
    value = gray
    value = (value - 0.5) * (1.0 + settings.contrast) + 0.5 + settings.brightness
    value = np.clip(value, 0.0, 1.0)
    if settings.gamma != 1.0:
        value = np.power(value, settings.gamma)
    if settings.invert:
        value = 1.0 - value
    value = np.clip(value, 0.0, 1.0)

    return ImageMap(
        gray=value.astype(np.float32),
        alpha=np.clip(alpha, 0.0, 1.0),
        sources=(
            PhotoSource(img.width, img.height, settings.fit, settings.zoom),
        ),
    )


def _apply_tone(gray: np.ndarray, settings: Settings) -> np.ndarray:
    value = (gray - 0.5) * (1.0 + settings.contrast) + 0.5 + settings.brightness
    value = np.clip(value, 0.0, 1.0)
    if settings.gamma != 1.0:
        value = np.power(value, settings.gamma)
    if settings.invert:
        value = 1.0 - value
    return np.clip(value, 0.0, 1.0).astype(np.float32)


def compose_map(layers: list[LayerImage], settings: Settings) -> ImageMap:
    """Composite one or more placed photos into the shared photo map.

    Each layer is fitted to the canvas, then scaled, rotated and offset.  The
    first layer is at the bottom of the stack; later layers paint over it.
    """
    source_pitches = [
        placed_pixel_pitch(
            settings,
            layer.image.width,
            layer.image.height,
            layer.spec.fit,
            layer.spec.scale,
        )
        for layer in layers
    ]
    width, height = _canvas_size(settings, source_pitches)
    if not layers:
        return ImageMap(
            gray=np.zeros((8, 8), np.float32), alpha=np.zeros((8, 8), np.float32)
        )

    sources: list[PhotoSource] = []
    gray_canvas = np.zeros((height, width), np.float32)
    alpha_canvas = np.zeros((height, width), np.float32)

    for layer in layers:
        img = layer.image.convert("L")
        spec = layer.spec
        sw, sh = img.size
        sources.append(PhotoSource(sw, sh, spec.fit, spec.scale))
        if spec.fit == "stretch":
            sx = width / sw * spec.scale
            sy = height / sh * spec.scale
        else:
            base = (
                min(width / sw, height / sh)
                if spec.fit == "contain"
                else max(width / sw, height / sh)
            )
            sx = sy = base * spec.scale

        nw = max(1, int(round(sw * sx)))
        nh = max(1, int(round(sh * sy)))
        scaled = img.resize((nw, nh), Image.Resampling.LANCZOS)
        if spec.flip_x:
            scaled = ImageOps.mirror(scaled)
        if spec.flip_y:
            scaled = ImageOps.flip(scaled)
        if abs(spec.rotation) > 0.01:
            scaled = scaled.rotate(
                spec.rotation, resample=Image.Resampling.BICUBIC, expand=True
            )
        lw, lh = scaled.size

        cx = width / 2.0 + spec.x * width / 2.0
        cy = height / 2.0 - spec.y * height / 2.0
        x0 = int(round(cx - lw / 2.0))
        y0 = int(round(cy - lh / 2.0))

        layer_gray = Image.new("L", (width, height), 0)
        layer_mask = Image.new("L", (width, height), 0)
        layer_gray.paste(scaled, (x0, y0))
        layer_mask.paste(Image.new("L", (lw, lh), 255), (x0, y0))

        g = np.asarray(layer_gray, dtype=np.float32) / 255.0
        a = np.asarray(layer_mask, dtype=np.float32) / 255.0 * spec.opacity
        # Per-image edge feather (% of min placed-image dimension)
        if spec.edge_feather > 0.01:
            feather_px = max(1.0, min(lw, lh) * (spec.edge_feather / 100.0))
            # distance to edge inside the placed rectangle
            ys = np.arange(height, dtype=np.float32)[:, None]
            xs = np.arange(width, dtype=np.float32)[None, :]
            # rect bounds in canvas coords
            x1r = x0 + lw
            y1r = y0 + lh
            dx = np.minimum(xs - x0, (x1r - 1) - xs)
            dy = np.minimum(ys - y0, (y1r - 1) - ys)
            d = np.minimum(dx, dy)
            # only inside rect
            inside = (xs >= x0) & (xs < x1r) & (ys >= y0) & (ys < y1r)
            t = np.clip(d / feather_px, 0.0, 1.0)
            # smoothstep
            t = t * t * (3.0 - 2.0 * t)
            feather = np.where(inside, t, 0.0).astype(np.float32)
            a = a * feather
        gray_canvas = gray_canvas * (1.0 - a) + g * a
        alpha_canvas = alpha_canvas + a * (1.0 - alpha_canvas)

    value = _apply_tone(gray_canvas, settings)
    return ImageMap(
        gray=value, alpha=np.clip(alpha_canvas, 0.0, 1.0), sources=tuple(sources)
    )


def map_preview_png(image_map: ImageMap, max_width: int = 900) -> bytes:
    """Return the fitted photo (transparent background) as a PNG."""
    value = (image_map.gray * 255.0).astype(np.uint8)
    alpha = (image_map.alpha * 255.0).astype(np.uint8)
    rgba = np.dstack([value, value, value, alpha])
    image = Image.fromarray(rgba, "RGBA")
    if image.width > max_width:
        height = max(1, round(image.height * max_width / image.width))
        image = image.resize((max_width, height), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    image.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def backlit_preview_png(image_map: ImageMap, settings: Settings, width: int = 560) -> bytes:
    """A simple transmission simulation used for the downloadable preview."""
    photo = settings.max_thickness - (settings.max_thickness - settings.min_thickness) * image_map.gray
    thickness = image_map.alpha * photo + (1.0 - image_map.alpha) * settings.base_thickness

    # Beer-Lambert style attenuation, normalised to the configured wall range.
    k = 1.6
    lo = math.exp(-k * settings.min_thickness)
    hi = math.exp(-k * settings.max_thickness)
    trans = (np.exp(-k * thickness) - hi) / max(1e-6, (lo - hi))
    trans = np.clip(trans, 0.0, 1.0)

    h, w = trans.shape
    out_w = max(64, width)
    out_h = max(1, int(round(out_w * h / w)))

    if settings.is_panel:
        # Show the plaque's actual transmission without a lighting falloff.
        glow = trans
    else:
        # Gentle vignette to suggest a point light behind the ornament.
        yy, xx = np.mgrid[0:h, 0:w]
        nx = (xx / max(1, w - 1)) * 2.0 - 1.0
        ny = (yy / max(1, h - 1)) * 2.0 - 1.0
        vignette = np.clip(1.0 - 0.35 * (nx * nx + ny * ny), 0.0, 1.0)
        glow = np.clip(trans * vignette, 0.0, 1.0)
    glow_img = Image.fromarray((glow * 255).astype(np.uint8), "L")
    glow_img = glow_img.resize((out_w, out_h), Image.Resampling.LANCZOS)

    # Warm white LED tint.
    tint = Image.merge(
        "RGB",
        (
            glow_img.point(lambda v: min(255, int(v * 1.0))),
            glow_img.point(lambda v: min(255, int(v * 0.92))),
            glow_img.point(lambda v: min(255, int(v * 0.74))),
        ),
    )
    buf = io.BytesIO()
    tint.save(buf, format="PNG", optimize=True)
    return buf.getvalue()
