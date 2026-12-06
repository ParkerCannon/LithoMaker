# LithoOrb

**Spherical lithophane ornaments from a single photo — free, local, and printable on a 0.4 mm nozzle.**

LithoOrb is a small web app that runs on your own computer. Pick a photo, adjust how it wraps around a hollow sphere, watch the relief update in 3D, and export a watertight STL ready for your slicer.

> Everything runs locally. Photos are never uploaded anywhere.

## Features

- **One-piece, watertight ornament** with a flat bottom ring, a top mounting collar and a bottom light opening.
- **Three photo placements** — front only, front + back, or a full 360° wrap.
- **Azimuthal-equidistant projection** for front and front + back modes, so the photo keeps its proportions instead of stretching at the edges.
- **Fine control** over diameter, wall thickness, opening sizes, collar geometry, photo size and position, edge feathering, tone, mesh detail and print hints.
- **Hardware presets** for a ribbon loop with an LED underneath, or an LED inserted through the top.
- **Live 3D preview** with orbit, zoom, backlight simulation, and a separate unwrapped photo map.
- **Thickness calibration coupon** included with every export.
- **Offline after install** — Three.js is vendored, there are no CDNs or accounts.
- **Sensible defaults** for a 60 mm ornament with 0.8–2.8 mm walls and a 0.4 mm nozzle.

## Requirements

- Windows 10/11 for `run.bat`, or any OS for the manual start.
- Python 3.10 or newer (developed on 3.13).
- A modern browser with WebGL.

## Quick start (Windows)

1. Double-click `run.bat`.
2. The first run creates `.venv` and installs the few dependencies.
3. Your browser opens at <http://127.0.0.1:8765>.
4. Close the console window (or press `Ctrl+C`) to stop the server.

## Manual start

```bash
py -3 -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m uvicorn litho.server:app --host 127.0.0.1 --port 8765
```

Then open <http://127.0.0.1:8765>.

## Workflow

1. **Drop a photo** into the Photo card. JPG, PNG and WEBP up to 30 MB work; EXIF rotation is honoured.
2. **Choose a placement.** Front only is the easiest to print and the default.
3. **Fit the photo** with Contain, Cover or Stretch, then use Zoom and Pan. The Photo map tab shows exactly what will be embossed.
4. **Tune the ornament** — diameter, walls, openings and collars. Applying a hardware preset is a good starting point.
5. **Check the 3D relief and the Backlit tab**, then press **Export ZIP**.
6. Slice `ornament.stl`, print, and hold it up to a light.

Settings can be saved to and loaded from JSON with the **Save** and **Load** buttons.

## Photo placement modes

| Mode | Projection | Best for |
| --- | --- | --- |
| **Front only** | Azimuthal equidistant patch centred on the front | A portrait or scene on one side of a bauble. |
| **Front + back** | Two patches, one centred on each side | A photo on both faces, e.g. a name on the back. |
| **360° wrap** | Equirectangular, seam hidden at the back | A panorama that goes all the way around. |

`Photo width` and `Photo height` are angular sizes in degrees. In front-only mode a 110° patch leaves a generous solid border around the picture. Values above roughly 200° wide or 170° tall start to run into the sides or the openings; the app warns you when that happens.

## Key controls

| Group | Setting | What it does |
| --- | --- | --- |
| Photo | Placement, width, height, roll | Where and how large the photo appears. |
| Fit & crop | Fit, zoom, pan | Crops or scales the source image inside the patch. |
| Tone | Brightness, contrast, gamma, invert | Adjusts the grayscale used for thickness. |
| Ornament | Diameter | Outer sphere diameter. |
| Ornament | Wall at white / black | Thinnest and thickest parts of the photo relief. |
| Ornament | Base wall | Thickness outside the photo. |
| Openings | Top / bottom opening | Clear hole diameters. |
| Openings | Collar wall, collar height | Material around each opening. |
| Openings | Solid band at openings | Angle over which the wall blends to full thickness near a hole. |
| Relief | Outside / inside | Emboss the photo on the outer or inner surface. |
| Detail & print | Detail spacing | Approximate distance between mesh points. Smaller is smoother and larger. |
| Detail & print | Nozzle, layer height | Used for warnings and the print notes in the ZIP. |

Defaults: 60 mm sphere, 0.8 mm at white, 2.8 mm at black, 2.2 mm base wall, 8 mm top and 16 mm bottom openings, 1.6 mm collar wall, 3 mm collars, 0.5 mm detail spacing.

Inverting is useful for black-background artwork: a lithophane is thinnest where the photo is brightest, so a white subject on black may need `Invert photo`.

## Hardware presets

| Preset | Layout |
| --- | --- |
| **Ribbon on top + LED below** | Small 8 mm top hole for a ribbon, wide 16 mm bottom opening for an LED puck or fairy light. |
| **LED through the top** | Large 20 mm top opening for an LED module, small 5 mm vent at the bottom. |
| **Small 45 mm ornament** | Petite bauble with a ribbon hole and a 10 mm light opening. |
| **Large 100 mm ornament** | Statement piece for a lamp base or a large LED puck. |

Presets only change the listed values; your photo and tone settings stay as they are.

## Printing

The model is designed around a **0.4 mm nozzle**:

- 0.12 mm layers (0.10–0.16 mm also works)
- Arachne wall generator, or enable “detect thin walls”
- 7 or more perimeters, all walls, no gaps
- 10–15% gyroid or grid infill
- 4–6 top/bottom shells
- 10–20 mm brim
- No supports

Print it with the **flat bottom ring on the bed** and the top collar pointing up. White or natural PLA/PETG transmits light best. The thinnest walls are delicate, so remove the brim carefully.

If your slicer complains about the internal surface, lower the minimum wall slightly or increase mesh detail.

### Choosing wall thickness

Every export includes `calibration.stl`: eight 12 × 12 mm tiles from **0.4 to 3.2 mm** in 0.4 mm steps. Print it with the same filament, hold it against your light, and pick the thinnest tile that still blocks enough light. Use that value for “Wall at white” and a value roughly 2 mm higher for “Wall at black”.

## What's in the export

| File | Contents |
| --- | --- |
| `ornament.stl` | The watertight binary STL, in millimetres. |
| `settings.txt` | Every setting plus human-readable print notes. |
| `preview.png` | A backlit simulation of the finished ornament. |
| `photo_map.png` | The fitted, processed photo as it is projected. |
| `calibration.stl` | The eight-tile thickness coupon. |
| `source.txt` | The original file name, when available. |

## How it works

The mesh is built as a closed shell:

- An **outer surface** and an **inner surface** are sampled on the same angular grid, with the wall thickness taken from the photo at each direction.
- The two surfaces are joined by a **flat annulus** at each opening, so there are no open edges.
- Short cylindrical **collars** extend the openings and a flat **bottom ring** sits on the print bed.
- The relief is embossed on the outside by default; switching to inside keeps the outside spherical.

Front patches use the azimuthal equidistant formula `ρ = angular distance from the patch centre`, with `x = ρ · cos(angle)` and `y = ρ · sin(angle)` scaled by the requested angular width and height. This preserves shapes near the edge of the picture. Full 360° mode uses longitude/latitude sampling with the seam at the back.

Openings are reinforced by blending the wall to maximum thickness over the configured solid band, so the rims and collars stay strong. The inner surface stays smooth, which keeps the inside printable.

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest
```

The suite covers settings validation, projection orientation, mirroring and roll, watertightness in every placement and relief mode, STL headers and sizes, calibration tiles, ZIP contents and image tone controls.

## Project layout

```text
litho/
  config.py      settings model, validation, presets
  imaging.py     image loading, fitting, tone, preview PNGs
  mapping.py     azimuthal / equirectangular sampling, thickness, textures
  mesh.py        watertight shell construction and diagnostics
  stl.py         binary STL writer and calibration coupon
  export.py      ZIP packaging and print notes
  server.py      FastAPI endpoints
web/
  index.html     layout
  style.css      styling
  app.js         UI state and API calls
  js/viewer.js   Three.js preview
  vendor/        vendored Three.js and OrbitControls (offline)
tests/           pytest suite
run.bat          Windows launcher
```

## Limits and roadmap

LithoOrb v1 deliberately focuses on one thing: a single-photo, monochrome, spherical ornament.

- No colour or chromophane output.
- No flat, curved, light-box or lamp-shade generators.
- Split-half printing is planned but not implemented yet; v1 exports one piece.
- Photos are kept in memory only and disappear when the server stops.

## License

MIT. See [LICENSE](LICENSE).
